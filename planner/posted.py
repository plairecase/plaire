"""Что владелец уже выложил — и порядок в Done после этого (владелец 25.12: «отсортируй мне диск»).

Вкладка «Публикации» пишет ответ в _publish/done/<номер папки на Диске>.json (папку _publish только читаем). По этим ответам ночной
запуск (planner/release.main):
* ролик прошлого дня, который вышел, → Done/Опубликовано/<дата>/…: в Done остаётся то, что ещё выкладывать;
* ролик, выложенный раньше даты на папке, → туда же, под датой выхода, а его день свободен и получит другой (early): 28 и
  30 декабря владелец выложил ролики на 31 декабря и 2 января, и в эти дни выкладывать стало нечего;
* ролик, выложенный прямо из папки проб, → туда же, под датой выхода, и в память роликов: 24 и 25 декабря владелец выложил две
  пробы, память о них не знала, и план дней почти повторил обе.
Номер папки на Диске при переносе прежний — вкладка помнит, что ролик вышел. Удалять здесь нечего.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

from planner import shelf

TESTS = ("_agents_TEST", "_xmas_TEST")
TALLINN = ZoneInfo("Europe/Tallinn")


def when(drive, jid: str) -> dt.datetime | None:
    """Когда ролик из этой папки вышел хотя бы на одной площадке, по Таллину; None — не выходил."""
    j = drive.read_json(f"_publish/done/{jid}.json", None) or {}
    if not any((r or {}).get("ok") for r in (j.get("results") or {}).values()):
        return None
    return dt.datetime.fromisoformat(str(j["at"]).replace("Z", "+00:00")).astimezone(TALLINN)


def sent(drive, jid: str) -> bool:
    """Ролик из этой папки вышел или стоит в очереди на публикацию. Не вышел нигде (ошибка площадки) — ещё не выложен."""
    return any(f["Name"] == f"{jid}.json" for f in drive.list_files("_publish/queue", missing_ok=True)) or bool(when(drive, jid))


def found(drive, cfg: dict, until: dt.date) -> list[tuple[dt.datetime, str, str]]:
    """Вышедшие ролики, которые лежат не в «Опубликовано»: (когда, папка в Done, папка ролика), по времени. Ролики дней — только
    до дня until: сегодняшний до ночи остаётся на своём месте."""
    done, out = cfg["drive"]["done"], []
    said = {f["Name"][:-5] for f in drive.list_files("_publish/done", missing_ok=True) if f["Name"].endswith(".json")}
    for box in sorted(drive.list_dirs(done)):
        if box in TESTS or (shelf.DAY.fullmatch(box) and box < until.isoformat()):
            for folder, jid in sorted(drive.folder_ids(f"{done}/{box}").items()):
                if jid in said and shelf.number(folder) is not None and (at := when(drive, jid)):
                    out.append((at, box, folder))
    return sorted(out)


def remembered(it: dict, date: str, tracks: list[str] = ()) -> dict:
    """Запись used.json о ролике из его манифеста — для пробы, о которой записи нет (planner/release.keep пишет её только для
    превью будущих дней). tracks — имена файлов Music: в манифесте имя трека без расширения."""
    cast, clips = it.get("cast") or [], it.get("source_clips") or []
    shots = [c["shot"] for c in cast if c.get("shot")] or clips
    lib = [s.split(":", 1)[1] for s in shots if s.startswith("lib3d:sc_")]
    title = (it.get("music") or {}).get("title")
    track = next((t for t in tracks if Path(t).stem == title), title)
    caps = {**{k: (it.get("captions") or {}).get(k) for k in ("tiktok", "instagram")}, "pinned_comment": it.get("pinned_comment")}
    return {"date": date, "hooks": [it.get("hook_id")], "texts": [], "captions": [], "caption_texts": [caps],
            "scenarios": ["|".join(["script", str(it.get("script_id")), *shots])], "first_shots": shots[:1], "shots": shots,
            "templates": [it.get("template")], "formats": [it.get("format")], "worlds": [it.get("world")],
            "tracks": [track] if track else [], "music": [{"track": track, "start": (it.get("music") or {}).get("start_s")}] if track else [],
            "framings": [], "segments": clips, "text_behind": [False], "sfx": [], "mid3d": ["scene"] if lib else [],
            "scenes3d": [re.sub(r"_(cognac|black)$", "", x) for x in lib], "tr3d": [],
            **({"first": it["first"]} if it.get("first") else {})}


def _lines(p: dict) -> list[str]:
    return [" ".join(re.findall(r"[\w']+", str(x).lower())) for x in (p.get("item") or {}).get("on_screen") or []]


def _joke(p: dict) -> list[str]:
    """Чем начинается и чем кончается ролик: середина у сборок одной шутки бывает и короче («My condom case.»)."""
    said = _lines(p)
    return [said[0], said[-1]] if said else []


def _same(drive, cfg: dict, name: str, p: dict, date: str, log=print) -> None:
    """Другие сборки того же ролика — с теми же строками на экране — тоже вышли: 27.12 владелец выложил пробу 84, а на
    4 января стояла 87, она же с другой песней и концовкой. День такой сборки освободится (release.Off)."""
    from planner import release
    said, box = _joke(p), release.AtOnce(drive, cfg)
    for f in box.list_files(at := f"{cfg['drive']['state']}/{release.SEEN}", missing_ok=True) if said else []:
        x = box.read_json(f"{at}/{f['Name']}", None) or {}
        if _joke(x) == said and not x.get("posted") and not str(x.get("made", "")).endswith("/" + name):
            drive.write_json(f"{at}/{f['Name']}", {**x, "posted": date})
            log(f"{f['Name'][:-5]}: тот же ролик, что {name}, — второй раз не выйдет")


def settle(drive, cfg: dict, name: str, date: str, item: dict | None = None, log=print) -> None:
    """Проба name («_agents_TEST/53») вышла в день date: в память роликов — как обычный ролик дня, в запись о превью — когда
    вышла, чтобы planner/release не выпустил её ещё раз. item — её строка манифеста: записи о превью может и не быть."""
    from planner import release
    d = cfg["drive"]
    at = release._note_at(drive, cfg, name) if release.PREVIEW.fullmatch(name) else None
    p = drive.read_json(at, None) if at else None
    if p and p.get("posted") != date:
        drive.write_json(at, {**p, "posted": date})
    if p:
        _same(drive, cfg, name, p, date, log)
        new = p["memory"]
    elif item:
        new = remembered(item, date, [f["Name"] for f in drive.list_files(d.get("music", "Music"), missing_ok=True)])
    else:
        return
    mem = f"{d['state']}/used.json"
    used = drive.read_json(mem, {"days": []})
    days = used.get("days") or []
    if any((x.get("film"), x.get("date")) == (name, date) for x in days):
        return
    days = [x for x in days if x.get("film") != name]              # записан под днём с папки, а вышел раньше
    days = sorted([*days, {**new, "date": date, "film": name}], key=lambda x: str(x.get("date", "")))
    drive.write_json(mem, {**used, "days": days[-400:]})
    log(f"{name}: вышел {date} — теперь в памяти роликов")


def _repath(it: dict, where: dict[str, str]) -> dict | None:
    """Запись манифеста с новым путём ролика; None — это не он."""
    files = it.get("files") or {}
    src = next((a for a in where if any(isinstance(v, str) and v.startswith(a + "/") for v in files.values())), None)
    if not src:
        return None
    to = where[src]
    video = {shelf.TEST_VIDEO, shelf.video(src)}
    return {**it, "files": {k: (f"{to}/{shelf.video(to) if v[len(src) + 1:] in video else v[len(src) + 1:]}"
                                if isinstance(v, str) and v.startswith(src + "/") else v) for k, v in files.items()}}


def _manifests(drive, cfg: dict, where: dict[str, str]) -> dict[str, dict]:
    """Манифесты знают ролик по пути внутри Done: новый путь — и в них. → {прежний путь: запись ролика}."""
    at, got = f"{cfg['drive']['state']}/manifests", {}
    with tempfile.TemporaryDirectory(prefix="plaire_manifests_") as td:
        drive.download_dir(at, Path(td), "*.json")
        for f in sorted(Path(td).glob("*.json")):
            try:
                man = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            new = [_repath(it, where) for it in man.get("items") or []]
            if not any(new):
                continue
            for it, x in zip(man["items"], new):
                if x:
                    got[next(a for a in where if any(str(v).startswith(a + "/") for v in (it.get("files") or {}).values()))] = it
            drive.write_json(f"{at}/{f.name}", {**man, "items": [x or it for it, x in zip(man["items"], new)]})
    return got


def sweep(drive, cfg: dict, boxes=None) -> None:
    """Опустевшие папки дней и проб: пустая папка в Done только сбивает. boxes — какие смотреть (None — все). Папки уже нет —
    и хорошо: 25.12 на этом остановился весь порядок, хотя ролики уже переехали."""
    done = cfg["drive"]["done"]
    for x in drive.list_dirs(done):
        at = f"{done}/{x}"
        if (x in boxes if boxes is not None else shelf.DAY.fullmatch(x) or x in TESTS) and \
                not drive.list_dirs(at) and not drive.list_files(at, missing_ok=True):
            drive.remove_empty(at)


def early(drive, cfg: dict, today: dt.date, log=print) -> dict:
    """Ролик из папки сегодняшнего или будущего дня владелец выложил раньше этого дня: он — ролик того дня, когда вышел
    (память, «Опубликовано»), а день на папке свободен — ночью соберём другой. → настройки без него."""
    from planner import ahead, release
    done, now = cfg["drive"]["done"], today.isoformat()
    laid = {x["folder"]: (date, x["film"]) for date, x in release._shelf(drive, cfg).items() if date >= now}
    said = {f["Name"][:-5] for f in drive.list_files("_publish/done", missing_ok=True) if f["Name"].endswith(".json")} if laid else set()
    here = set(drive.list_dirs(done)) if said else set()
    boxes = sorted({f.split("/")[0] for f in laid} & here)
    with ThreadPoolExecutor(release.DAYS_AT_ONCE, thread_name_prefix="day") as pool:
        ids = dict(zip(boxes, pool.map(lambda b: drive.folder_ids(f"{done}/{b}"), boxes)))
    out = []
    for path, (date, film) in sorted(laid.items()):
        box, folder = path.split("/")
        jid = ids.get(box, {}).get(folder)
        if jid in said and (at := when(drive, jid)) and at.date().isoformat() < box:
            out.append((at, box, folder, date, film))
    for at, box, folder, date, film in sorted(out):
        settle(drive, cfg, film, at.date().isoformat(), log=log)         # память и запись о превью: второй раз не выйдет
        _away(drive, cfg, [(at, box, folder)], log, film)
        release.Laid(drive, cfg).put(date, None)
        if release.planned(cfg).get(date) == film:
            cfg = ahead.refuse(drive, cfg, date, film, today, log)
    return cfg


def put_away(drive, cfg: dict, until: dt.date, log=print) -> list[str]:
    """Вышедшие ролики → Done/Опубликовано/<дата>. until — до какого дня (сам он не входит). → что перенесено."""
    return _away(drive, cfg, found(drive, cfg, until), log)


def _away(drive, cfg: dict, got: list[tuple[dt.datetime, str, str]], log=print, film: str | None = None) -> list[str]:
    """got — как у found. Дата в «Опубликовано» — день папки, а вышел раньше — день, когда вышел: и на папке, и на файле. film —
    проба, из которой этот ролик: манифест знает его по ней, пока его день не настал."""
    done, plan, taken = cfg["drive"]["done"], [], {}
    for at, box, folder in got:
        day = box if shelf.DAY.fullmatch(box) and box <= at.date().isoformat() else at.date().isoformat()
        if day not in taken:
            taken[day] = {p: set(drive.list_dirs(f"{done}/{p}")) for p in shelf.places(day)}
        here, there = taken[day][day], taken[day][f"{shelf.PUBLIC}/{day}"]
        if box == day:
            here.discard(folder)
        busy = set(shelf.numbers(here | there).values())
        own = folder if shelf.LABEL.fullmatch(folder) and folder not in there and box == day else \
            shelf.label(day, next(n for n in range(1, 1000) if n not in busy))
        there.add(own)
        plan.append((box, folder, day, own))
    where = {f"{box}/{folder}": f"{day}/{own}" for box, folder, day, own in plan if (box, folder) != (day, own)}
    if film:
        where[film] = "/".join(plan[0][2:])
    items = _manifests(drive, cfg, where) if where else {}                # сначала записи: прервёмся — следующий запуск перенесёт папку
    for box, folder, day, own in plan:
        src, dst = f"{done}/{box}/{folder}", f"{done}/{shelf.PUBLIC}/{day}/{own}"
        if box in TESTS:
            settle(drive, cfg, f"{box}/{folder}", day, items.get(f"{box}/{folder}"), log)
        jid = drive.folder_ids(f"{done}/{box}").get(folder)
        if drive.has_dir(dst):
            raise RuntimeError(f"{shelf.PUBLIC}/{day}/{own} уже занята")
        drive.move_video_folder(src, dst)
        for old in ({shelf.TEST_VIDEO, shelf.video(folder)} - {shelf.video(own)}) & {f["Name"] for f in drive.list_files(dst, missing_ok=True)}:
            drive.rename_video(dst, old, shelf.video(own))
        same = drive.folder_ids(f"{done}/{shelf.PUBLIC}/{day}").get(own) == jid
        log(f"{box}/{folder} → {shelf.PUBLIC}/{day}/{own}" + ("" if same else " — номер папки сменился, вкладка сочтёт ролик новым"))
    sweep(drive, cfg, {box for box, *_ in plan})
    return [f"{day}/{own}" for _, _, day, own in plan]
