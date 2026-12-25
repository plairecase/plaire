"""Порядок на Диске (владелец 25.12: «отсортируй мне диск, поставь на каждое видео, которое я должен выложить дату, когда
выкладываю. Удали ненужные видео»).

    python -m scripts.tidy_drive list           # что где лежит → _autoedit_state/tidy/list.json; ничего не меняет
    python -m scripts.tidy_drive plan           # что убрать и что перенести → tidy/plan.json; ничего не меняет
    python -m scripts.tidy_drive apply <код>    # сделать ровно то, что в плане с этим кодом: его сначала читают глазами

Ненужные — ролики, которые выкладывать уже не будут: пробы, не назначенные ни на один день (config.releases), и невышедшие ролики
прошлых дней; ещё временные видео самой системы. Всё — в корзину Диска: 30 дней можно вернуть. Вышедшие ролики → «Опубликовано»
(planner/posted). Ролики с датой впереди раскладывает planner/release --check. Исходники, музыка, звуки, 3D, Reference и папки
других проектов — вне списка: удалять умеем только то, что разрешают маски analyze/drive (VIDEO_FOLDER, SPARE, SPARE_FILES).

В списках — номера файлов Диска, поэтому они только на Диске: журнал запуска открыт всем, в нём имена папок и количества.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from analyze import drive  # noqa: E402
from planner import ahead, posted, release, shelf  # noqa: E402

OUT, PLAN, DID = "tidy/list.json", "tidy/plan.json", "tidy/done_{:%Y-%m-%d_%H%M}.json"
LOOK = ("Done", "_publish", "_autoedit_state")          # что смотрим целиком; у остальных папок — только сколько в них всего


def tree(folder: str) -> list[dict]:
    """Папка вместе с подпапками: путь, папка ли, размер, время, ID."""
    raw = json.loads(drive._run("lsjson", f"{drive.REMOTE}{folder}", "-R", "--fast-list", missing_ok=True) or "[]")
    return [{"path": f"{folder}/{x['Path']}", "dir": bool(x.get("IsDir")), "size": max(0, int(x.get("Size") or 0)),
             "time": str(x.get("ModTime") or "")[:19], "id": x.get("ID")} for x in raw]


def listing() -> dict:
    top = json.loads(drive._run("lsjson", drive.REMOTE) or "[]")
    out = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "top": [], "files": []}
    for x in top:
        row = {"name": x["Name"], "dir": bool(x.get("IsDir")), "size": max(0, int(x.get("Size") or 0)), "id": x.get("ID")}
        if row["dir"]:
            if row["name"] in LOOK:
                got = tree(row["name"])
                out["files"] += got
                row.update(size=sum(g["size"] for g in got), count=sum(not g["dir"] for g in got))
            else:
                n = json.loads(drive._run("size", f"{drive.REMOTE}{x['Name']}", "--json", "--fast-list") or "{}")
                row.update(size=int(n.get("bytes") or 0), count=int(n.get("count") or 0))
        out["top"].append(row)
    try:
        out["about"] = json.loads(drive._run("about", drive.REMOTE, "--json") or "{}")
    except (drive.DriveError, ValueError):
        out["about"] = {}
    return out


def _in(files: list[dict], path: str) -> int:
    return sum(x["size"] for x in files if x["path"] == path or x["path"].startswith(path + "/"))


def unneeded(files: list[dict], cfg: dict, touched: set[str], today: dt.date) -> dict:
    """Что убрать, по списку Диска (tree). touched — номера папок, о которых знает вкладка «Публикации»: их не трогаем никогда."""
    ids = {x["path"]: x["id"] for x in files if x["dir"]}
    names = {x["path"] for x in files if not x["dir"]}
    due = {k: v for k, v in release.planned(cfg).items() if k >= today.isoformat()}
    kept = {v: f"{cfg['drive']['state']}/{release.KEPT}/" + (f"test{m[1]}.mp4" if (m := release.PREVIEW.fullmatch(v)) else f"{v}.mp4") for v in due.values()}
    videos = []
    for path in sorted(ids):
        if not drive.VIDEO_FOLDER.fullmatch(path) or ids[path] in touched:
            continue
        box, n = path.split("/")[1:]
        if f"{box}/{n}" in due.values() or (shelf.DAY.fullmatch(box) and box >= today.isoformat()):
            continue
        videos.append(path)
    films = f"{cfg['drive']['done']}/{release.MADE}"
    if ids.get(films) and ids[films] not in touched and all(kept[v] in names for v in due.values() if not release.PREVIEW.fullmatch(v)):
        videos.append(films)                                       # фильмы, которым ещё выходить, лежат проверенной копией
    spare = [p for p in sorted(ids) if p != films and drive.SPARE.fullmatch(p)]
    seen = {f"{cfg['drive']['state']}/peek/{cfg['drive']['done']}__{v.replace('/', '__')}__video_music_small.mp4" for v in due.values()}
    loose = [p for p in sorted(names - seen) if drive.SPARE_FILES.fullmatch(p) and p not in kept.values()]       # копии для просмотра — до дня ролика
    return {k: [{"path": p, "id": ids.get(p), "size": _in(files, p)} for p in v] for k, v in (("videos", videos), ("spare", spare), ("loose", loose))}


def sign(plan: dict) -> str:
    return hashlib.sha1(json.dumps({k: plan[k] for k in ("videos", "spare", "loose")}, sort_keys=True).encode()).hexdigest()[:10]


def touched_ids() -> set[str]:
    return {f["Name"][:-5] for q in ("queue", "done") for f in drive.list_files(f"_publish/{q}", missing_ok=True) if f["Name"].endswith(".json")}


def plan(cfg: dict, today: dt.date) -> dict:
    d = cfg["drive"]
    files = [x for at in (d["done"], f"{d['state']}/film", f"{d['state']}/peek") for x in tree(at)]
    got = unneeded(files, cfg, touched_ids(), today)
    got["moves"] = [[f"{at:%Y-%m-%d %H:%M}", f"{box}/{folder}"] for at, box, folder in posted.found(drive, cfg, today)]
    got.update(at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), sign=sign(got))
    return got


def show(p: dict) -> None:
    """План в журнал: папки и количества, без номеров файлов."""
    boxes: dict[str, list] = {}
    for x in p["videos"]:
        boxes.setdefault(x["path"].rsplit("/", 1)[0], []).append((x["path"].rsplit("/", 1)[1], x["size"]))
    for box, got in sorted(boxes.items()):
        print(f"в корзину {box}: {len(got)} — {', '.join(sorted((n for n, _ in got), key=lambda n: (shelf.number(n) or 0, n)))} ({sum(s for _, s in got) / 1e6:.0f} МБ)", flush=True)
    for k, name in (("spare", "временные папки системы"), ("loose", "временные файлы системы")):
        print(f"в корзину, {name}: {len(p[k])} ({sum(x['size'] for x in p[k]) / 1e6:.0f} МБ)", flush=True)
    for at, folder in p["moves"]:
        print(f"вышел {at} (Таллин): {folder} → {shelf.PUBLIC}", flush=True)
    print(f"код плана: {p['sign']}", flush=True)


def apply(cfg: dict, today: dt.date, code: str) -> dict:
    """Ровно по плану, который прочитали: папка та же (номер), вкладка о ней не знает, ни на какой день не назначена."""
    d = cfg["drive"]
    p = drive.read_json(f"{d['state']}/{PLAN}", None) or {}
    if not p or p.get("sign") != code or sign(p) != code:
        raise SystemExit(f"план с кодом {code} не найден — сначала plan, прочитать его и взять код оттуда")
    at = f"{d['state']}/{shelf.NUMBERS}"
    last = {**(drive.read_json(at, None) or {})}
    for box in posted.TESTS:                                       # сначала номера: пробы уйдут, а занятые номера не повторятся
        last[box] = shelf.next_number(drive, cfg, box) - 1
    drive.write_json(at, last)
    files = [x for a in (d["done"], f"{d['state']}/film", f"{d['state']}/peek") for x in tree(a)]
    now = {k: {x["path"]: x["id"] for x in v} for k, v in unneeded(files, cfg, touched_ids(), today).items()}
    did = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "trashed": [], "left": [], "moved": []}
    loose: dict[str, list] = {}
    for kind in ("videos", "spare", "loose"):
        for x in p[kind]:
            if x["path"] not in now[kind] or now[kind][x["path"]] != x["id"]:
                did["left"].append(x["path"])                      # за это время опубликован, назначен или его уже нет
                continue
            if kind == "loose":
                loose.setdefault(x["path"].rsplit("/", 1)[0], []).append(x["path"].rsplit("/", 1)[1])
            elif drive.SPARE.fullmatch(x["path"]):
                drive.remove_spare(x["path"])
            else:
                drive.remove_video_folder(x["path"])
            did["trashed"].append(x)
    for folder, names in loose.items():
        drive.remove_spare_files(folder, names)
    note = f"{d['state']}/{DID.format(dt.datetime.now(posted.TALLINN))}"
    drive.write_json(note, did)                                    # что убрано, видно и тогда, когда дальше не вышло
    did["moved"] = posted.put_away(drive, cfg, today)
    drive.write_json(note, did)
    posted.sweep(drive, cfg)
    print(f"в корзине {len(did['trashed'])} ({sum(x['size'] for x in did['trashed']) / 1e6:.0f} МБ), перенесено {len(did['moved'])}, "
          f"не тронуто {len(did['left'])}: {', '.join(did['left']) or '—'}", flush=True)
    return did


def main(argv: list[str]) -> int:
    mode = argv[0] if argv else ""
    cfg, today = json.loads((ROOT / "config.json").read_text(encoding="utf-8")), dt.datetime.now(posted.TALLINN).date()
    if mode in ("plan", "apply"):
        cfg = ahead.load(drive, cfg)                               # пробы, которые система назначила сама, тоже выйдут
    if mode == "list":
        got = listing()
        drive.write_json(f"_autoedit_state/{OUT}", got)
        for r in got["top"]:
            print(f"{r['name']}: {r.get('count', 1)} файлов, {r['size'] / 1e9:.2f} ГБ", flush=True)
    elif mode == "plan":
        got = plan(cfg, today)
        drive.write_json(f"{cfg['drive']['state']}/{PLAN}", got)
        show(got)
    elif mode == "apply" and len(argv) > 1 and argv[1]:
        apply(cfg, today, argv[1])
    else:
        raise SystemExit("что сделать: list, plan или apply <код плана>")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
