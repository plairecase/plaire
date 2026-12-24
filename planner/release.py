"""Готовый гибрид вместо ролика дня (владелец 22.12 о трёх фильмах: «Да, выпусти их 24, 25 и 26 декабря»).

config.json → releases: {дата: фильм из render3d/hybrid_film.FILMS}. В этот день фильм кладёт в Done/<дата>/<номер>
запуск, который придёт первым: ночной (agents_evening.yml — по Таллину это уже тот самый день) или утренний (daily.yml).
Рендера и Claude нет: мастер копируется внутри Диска, рядом — описания. Память — как у обычного ролика: соседние дни не
повторяют его дубли, цвет, музыку, 3D-сцену и переходы. Сценарист на такой день не пишет (agents/evening). Фильма нет
или он не скопировался — выходит обычный ролик дня.

python -m planner.release            # положить фильм сегодняшнего дня, если он назначен и ещё не вышел
python -m planner.release --check    # заранее: проверить назначенные фильмы, сохранить копии, пробный выпуск мимо Done
Фильм пересобран, когда прежний уже лежит в папке дня, — файл там меняется на новый, если ролик ещё не публиковали.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from qc import captions as capqc, text_check
from render3d import hybrid_film as hf

ROOT = Path(__file__).resolve().parents[1]
MADE = "_film_TEST"                  # в Done: сюда фильм кладёт сборка (hybrid_film.yml)
KEPT = "film/release"                # в _autoedit_state: проверенная копия — папку MADE владелец может убрать
TRIAL = "film/trial"                 # в _autoedit_state: пробный выпуск
FORMAT, VIDEO = "hybrid_film", "video_music.mp4"
TEXTS = {"tiktok": "caption_tiktok.txt", "instagram": "caption_instagram.txt", "pinned_comment": "pinned_comment.txt"}
MAX_BPS = 25_000_000                 # Instagram принимает до 25 Мбит/с
LUFS = (-15.0, -13.0)                # громкость роликов дня — −14


def planned(cfg: dict) -> dict[str, str]:
    return {k: v for k, v in sorted((cfg.get("releases") or {}).items()) if v in hf.FILMS}


def due(cfg: dict, day: dt.date) -> str | None:
    """Какой фильм назначен роликом этого дня."""
    return planned(cfg).get(day.isoformat())


# ------------------------------------------------------------------ что пишем рядом с фильмом и в память
def captions(m: hf.Film) -> dict:
    """Описание как у роликов дня: хук + сайт + 3 хэштега (владелец 21.12)."""
    hook, tag, pinned = m.post
    text = text_check.short_caption(f"{hook} {text_check.brand()['product']['site']} #plaire #condomcase {tag}")
    return {"tiktok": text, "instagram": text, "pinned_comment": pinned}


def takes(m: hf.Film, index: dict, shots: list[dict]) -> list[dict]:
    """Настоящие дубли фильма: отрезок и план базы, на который он пришёлся, — чтобы соседние дни их не повторяли."""
    files = {f["name"]: f for f in (index.get("files") or {}).values() if not f.get("deleted")}
    out = []
    for c in hf.timing(m):
        if c["shot"].three_d:
            continue
        name, a, b = c["shot"].src, c["src"], c["src"] + c["take"] / hf.FPS

        def both(s: dict) -> float:
            return min(b, s["end"]) - max(a, s["start"])
        near = max((s["shot"] for s in shots if s["file"]["name"] == name), key=both, default=None)
        near = near if near and both(near) > 0 else {}
        file = files.get(name) or {}
        world = [(s.get("vision") or {}).get("world") for s in (near, *(file.get("shots") or []))]
        part = f"{file.get('id') or name}#{a:.2f}-{b:.2f}"
        out.append({"segment": part, "shot": near.get("id") or part, "world": next((w for w in world if w), "lifestyle_other")})
    return out


def _id(m: hf.Film, date: str) -> str:
    return f"{date}_film_{m.name}_{m.color}"                       # цвет в конце — по нему завтра берут другой (formats.last_color)


def _scenes(m: hf.Film) -> list[str]:
    return [hf.scene(s) for s in m.shots if s.three_d]


def _start(m: hf.Film) -> float:
    return round(m.drop + m.shots[0].beat * m.beat, 2)


def memory(m: hf.Film, date: str, got: list[dict], caps: dict) -> dict:
    """Запись used.json: ролик, который видел зритель (поля — как у scripts/make_videos)."""
    return {"date": date, "film": m.name, "hooks": [f"{_id(m, date)}:hook"], "texts": [], "captions": [], "caption_texts": [caps],
            "scenarios": [f"film|{m.name}"], "first_shots": [got[0]["shot"]], "shots": [x["shot"] for x in got],
            "templates": ["film"], "formats": [FORMAT], "worlds": [got[0]["world"]], "tracks": [m.track],
            "music": [{"track": m.track, "start": _start(m)}], "framings": [], "segments": [x["segment"] for x in got],
            "text_behind": [any(ln.behind for ln in m.text)], "sfx": [], "mid3d": ["scene"] if _scenes(m) else [], "scenes3d": _scenes(m),
            "tr3d": [k for k, _, _ in m.sweeps]}


def item(m: hf.Film, date: str, folder: str, got: list[dict], caps: dict) -> dict:
    """Ролик в манифесте дня: его читают архив, статистика и вечерние агенты."""
    cuts = hf.timing(m)
    role = ["scene_3d" if c["shot"].three_d else "hook" if not k else "close_click" if c["shot"].shut else
            "logo_end" if k == len(cuts) - 1 else "real_shot" for k, c in enumerate(cuts)]
    return {"id": f"{date}_{int(folder.rsplit('/', 1)[1]):02d}", "film": m.name, "type": "premium_product", "agent_type": "premium_product",
            "style": "premium", "template": "film", "purpose": "organic", "format": FORMAT, "script_id": _id(m, date),
            "hook_id": f"{_id(m, date)}:hook", "hook_text": m.post[0], "hook_mechanic": "question" if "?" in m.post[0] else "bold_claim",
            "on_screen": [ln.text for ln in m.text], "structure": " → ".join(role), "duration_s": round(hf.total(m) / hf.FPS, 3),
            "color": m.color, "world": got[0]["world"], "beat_grid_bpm": round(60 / m.beat, 1), "audio_mode": "music",
            "3d": {"transition": [k for k, _, _ in m.sweeps], "segment": _scenes(m)},
            "files": {"music": f"{folder}/{VIDEO}", **{f"caption_{k}": f"{folder}/{TEXTS[k]}" for k in ("tiktok", "instagram")}},
            "cover": {"status": "failed", "reason": "не собиралась"}, "recommended_version": "music",
            "music": {"title": Path(m.track).stem, "bpm": round(60 / m.beat, 1), "start_s": _start(m)},
            "captions": {k: caps[k] for k in ("tiktok", "instagram")}, "pinned_comment": caps["pinned_comment"],
            "platforms": ["tiktok", "instagram"], "status": "ready", "publish": True, "qc": {"passed": True, "errors": [], "vision_notes": []},
            "source_clips": [x["segment"] for x in got], "metrics": {"tiktok": None, "instagram": None},
            "beats_timeline": [{"role": r, "from_s": round(c["from"] / hf.FPS, 2), "dur_s": round(c["n"] / hf.FPS, 2),
                                "cut_s": round(c["from"] / hf.FPS, 2)} for r, c in zip(role, cuts)]}


def ahead(cfg: dict, days: list[dict], index: dict, shots: list[dict], day: dt.date) -> list[dict]:
    """Фильмы, которые выйдут до этого дня, но в памяти их ещё нет: сценарий, написанный заранее, уже знает, что покажут
    накануне, — и не повторит дубли, цвет и 3D-сцену."""
    have = {str(d.get("date")) for d in days}
    films = [(date, hf.FILMS[n]) for date, n in planned(cfg).items() if date < day.isoformat() and date not in have]
    return [memory(m, date, takes(m, index, shots), captions(m)) for date, m in films]


# ------------------------------------------------------------------ выпуск
def _why(e: Exception) -> str:
    """Причина сбоя для журнала: он открыт всем, номеров файлов Диска в нём быть не должно."""
    return f"{type(e).__name__}: " + re.sub(r"[\w-]{25,}", "…", str(e))[:200]


def _size(drive, folder: str, name: str) -> int | None:
    return next((int(f.get("Size") or 0) for f in drive.list_files(folder, missing_ok=True) if f["Name"] == name), None)


def master(drive, cfg: dict, name: str) -> tuple[str, int]:
    """Файл фильма на Диске и его размер: проверенная копия, а без неё — сборка в Done."""
    d = cfg["drive"]
    for folder, file in ((f"{d['state']}/{KEPT}", f"{name}.mp4"), (f"{d['done']}/{MADE}", f"hybrid_{name}.mp4")):
        size = _size(drive, folder, file)
        if size:
            return f"{folder}/{file}", size
    raise RuntimeError(f"фильма «{name}» нет ни в запасе, ни в {d['done']}/{MADE}")


def _arrived(drive, folder: str, name: str, size: int) -> bool:
    """Файл виден на Диске целиком: после копии список иногда обновляется не сразу."""
    for wait in (0, 3, 10, 20):
        time.sleep(wait)
        if _size(drive, folder, name) == size:
            return True
    return False


def _number(drive, day: str, size: int) -> int:
    """Номер папки в дне: та, что не закончил прошлый запуск (этот же фильм или пусто), или следующая свободная."""
    nums = sorted(int(n) for n in drive.list_dirs(day) if n.isdigit())
    mine = (n for n in nums if _size(drive, f"{day}/{n}", VIDEO) == size or not drive.list_files(f"{day}/{n}", missing_ok=True))
    return next(mine, nums[-1] + 1 if nums else 1)


def published(drive, folder: str) -> bool:
    """Ролик из этой папки Done уже публикуют: вкладка пишет задание и ответ под номером папки на Диске (`_publish`, только
    читаем). Не узнали — считаем, что да."""
    try:
        day, n = folder.rsplit("/", 1)
        jid = drive.folder_ids(day).get(n)
        return not jid or any(f["Name"] == f"{jid}.json" for q in ("queue", "done") for f in drive.list_files(f"_publish/{q}"))
    except Exception:                                              # noqa: BLE001
        return True


def _out(drive, cfg: dict, date: str, name: str) -> dict | None:
    """Этот фильм в манифесте дня; None — ещё не вышел."""
    man = drive.read_json(f"{cfg['drive']['state']}/manifests/{date}.json", None) or {}
    return next((i for i in man.get("items") or [] if i.get("film") == name), None)


def refresh(drive, cfg: dict, date: str, name: str, log=print) -> bool:
    """Фильм уже лежит в папке дня, а в запасе — новая проверенная сборка: меняется только файл видео, номер тот же. Лишь пока
    ролик не публиковали: потом в папке должно лежать то, что увидели люди."""
    d, it = cfg["drive"], _out(drive, cfg, date, name)
    if not it:
        return False
    folder, file = f"{d['done']}/{it['files']['music']}".rsplit("/", 1)
    here, size = _size(drive, folder, file), _size(drive, f"{d['state']}/{KEPT}", f"{name}.mp4")
    if not here or not size or here == size or published(drive, folder):
        return False
    drive.copy(f"{d['state']}/{KEPT}/{name}.mp4", f"{folder}/{file}")
    if not _arrived(drive, folder, file, size):
        raise RuntimeError(f"{file} скопировался не целиком")
    log(f"«{name}» → {folder}: новая сборка, {here / 1e6:.1f} → {size / 1e6:.1f} МБ")
    return True


def recall(drive, cfg: dict, date: str, name: str, log=print) -> bool:
    """В папке дня лежит новая сборка фильма → память и манифест дня рассказывают о ней: по ним соседние дни выбирают дубли
    и 3D-сцены. Прежнюю сборку уже публиковали — в папке осталась она, и запись о ней верна. Запись — не ролик: не
    далась — скажем и пойдём дальше."""
    try:
        from scripts.make_videos import load_shots
        d, m, it = cfg["drive"], hf.FILMS[name], _out(drive, cfg, date, name)
        folder, file = it["files"]["music"].rsplit("/", 1)
        kept = _size(drive, f"{d['state']}/{KEPT}", f"{name}.mp4")
        if not kept or _size(drive, f"{d['done']}/{folder}", file) != kept:
            return False
        at, mem = f"{d['state']}/manifests/{date}.json", f"{d['state']}/used.json"
        index, man, caps = drive.read_json(f"{d['state']}/clips_index.json", {"files": {}}), drive.read_json(at, {}), captions(m)
        got = takes(m, index, load_shots(index, cfg))
        new, items = memory(m, date, got, caps), man.get("items") or []
        said = [{**x, **item(m, date, folder, got, caps), "metrics": x.get("metrics")} if x.get("film") == name else x for x in items]
        if said != items:
            drive.write_json(at, {**man, "items": said})
        used = drive.read_json(mem, {"days": []})                  # перед самой записью: рядом может идти сборка ролика дня
        days = [new if (x.get("date"), x.get("film")) == (date, name) else x for x in used.get("days") or []]
        if days != used.get("days"):
            drive.write_json(mem, {**used, "days": days})
        elif said == items:
            return False
        log(f"«{name}» на {date}: память и манифест — о новой сборке")
        return True
    except Exception as e:                                         # noqa: BLE001
        log(f"запись о «{name}» не поправлена: {_why(e)}")
        return False


def put(drive, cfg: dict, day: dt.date, log=print) -> str | None:
    """Фильм этого дня → Done. → «дата/номер»; None — фильма на этот день нет или он уже вышел. Прерванный запуск повторить
    безопасно: манифест пишется последним, до него всё ложится на те же места."""
    name = due(cfg, day)
    if not name:
        return None
    from scripts.make_videos import load_shots
    m, d, date = hf.FILMS[name], cfg["drive"], day.isoformat()
    at, mem = f"{d['state']}/manifests/{date}.json", f"{d['state']}/used.json"
    man = drive.read_json(at, None) or {}
    if any(i.get("film") == name for i in man.get("items") or []):
        if not any([refresh(drive, cfg, date, name, log), recall(drive, cfg, date, name, log)]):
            log(f"«{name}» на {date} уже в Done")
        return None
    src, size = master(drive, cfg, name)
    folder = f"{date}/{_number(drive, f'{d['done']}/{date}', size)}"
    out = f"{d['done']}/{folder}"
    if _size(drive, out, VIDEO) not in (None, size):
        raise RuntimeError(f"в {out} уже лежит другой ролик")
    drive.copy(src, f"{out}/{VIDEO}")
    if not _arrived(drive, out, VIDEO, size):
        raise RuntimeError(f"{VIDEO} скопировался не целиком")
    caps = captions(m)
    with tempfile.TemporaryDirectory() as td:
        for k, text in caps.items():
            (Path(td) / TEXTS[k]).write_text(text + "\n", encoding="utf-8")
        drive.upload_dir(Path(td), out)
        for f in sorted(Path(td).iterdir()):
            if not drive.verify_remote(f, f"{out}/{f.name}"):
                raise RuntimeError(f"{f.name} на Диске не совпал")
    index = drive.read_json(f"{d['state']}/clips_index.json", {"files": {}})
    got = takes(m, index, load_shots(index, cfg))
    used = drive.read_json(mem, {"days": []})
    used["days"] = ([x for x in used.get("days") or [] if (x.get("date"), x.get("film")) != (date, name)]
                    + [memory(m, date, got, caps)])[-400:]
    drive.write_json(mem, used)
    drive.write_json(at, {"date": date, "mode": "daily", "run_id": os.environ.get("GITHUB_RUN_ID"),
                          "items": (man.get("items") or []) + [item(m, date, folder, got, caps)]})
    log(f"«{name}» → {out}: {size / 1e6:.1f} МБ; «{caps['tiktok']}»")
    return folder


def morning(drive, cfg: dict, day: dt.date, report: Path) -> bool:
    """Утренний запуск: на сегодня назначен фильм — он и есть ролик дня. False — собирать обычный."""
    name = due(cfg, day)
    if not name:
        return False
    for left in (1, 0):
        try:
            folder = put(drive, cfg, day)
            break
        except Exception as e:                                     # noqa: BLE001 — день без ролика хуже, чем день без фильма
            print(f"  готовый ролик «{name}»: {_why(e)} — " + ("ещё раз" if left else "собираю обычный ролик дня"), flush=True)
            if not left:
                return False
    if folder is None:
        return False
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(f"# Ролик дня {day} — готовый гибрид «{name}»\n\n- Done/{folder}: ролик и описания; монтажа и Claude нет\n"
                      f"- описание: {captions(hf.FILMS[name])['tiktok']}\n", encoding="utf-8")
    return True


# ------------------------------------------------------------------ проверка заранее
class Trial:
    """Диск для пробного выпуска: читает настоящее, пишет в папку root; что записано за этот раз — оттуда и читает."""

    def __init__(self, drive, root: str):
        self.d, self.root, self.wrote = drive, root, set()

    def _in(self, path: str) -> str:
        return f"{self.root}/{path}"

    def _fresh(self, path: str) -> bool:
        return any(w == path or w.startswith(path + "/") for w in self.wrote)

    def _at(self, path: str) -> str:
        return self._in(path) if self._fresh(path) else path

    def read_json(self, path: str, default):
        return self.d.read_json(self._at(path), default)

    def list_files(self, folder: str, missing_ok: bool = False) -> list[dict]:
        return self.d.list_files(self._at(folder), missing_ok=missing_ok)

    def list_dirs(self, folder: str) -> list[str]:
        return self.d.list_dirs(self._at(folder))

    def folder_ids(self, folder: str) -> dict:
        return self.d.folder_ids(self._at(folder))

    def verify_remote(self, local: Path, path: str) -> bool:
        return self.d.verify_remote(local, self._at(path))

    def copy(self, src: str, path: str) -> None:
        self.d.copy(src, self._in(path))
        self.wrote.add(path)

    def upload_dir(self, local: Path, path: str) -> None:
        self.d.upload_dir(local, self._in(path))
        self.wrote |= {f"{path}/{f.name}" for f in Path(local).iterdir()}

    def write_json(self, path: str, data) -> None:
        self.d.write_json(self._in(path), data)
        self.wrote.add(path)


def bad_file(path: Path, m: hf.Film) -> list[str]:
    """Файл фильма годится площадкам и не отличается по громкости от роликов дня."""
    from analyze import style_metrics
    from render import export
    from scripts.make_videos import audio_ok
    p, long = export.probe(path), hf.total(m) / hf.FPS
    errs = [] if (p["w"], p["h"], p["fps"], p["pix_fmt"], p["matrix"]) == (hf.W, hf.H, 30.0, "yuv420p", "bt709") else [f"не тот формат: {p}"]
    if abs(p["duration"] - long) > 0.1:
        errs.append(f"длина {p['duration']:.2f} с вместо {long:.2f}")
    if p["bitrate"] > MAX_BPS:
        errs.append(f"{p['bitrate'] / 1e6:.1f} Мбит/с — Instagram берёт до {MAX_BPS / 1e6:.0f}")
    loud = style_metrics.loudness(path)
    if loud is None or not LUFS[0] <= loud <= LUFS[1]:
        errs.append(f"громкость {loud} LUFS")
    print(f"  {path.name}: {p['duration']:.2f} с, {p['size'] / 1e6:.1f} МБ, {p['bitrate'] / 1e6:.1f} Мбит/с, {loud} LUFS", flush=True)
    return errs + audio_ok(path)


def bad_captions(caps: dict, m: hf.Film, others: list[dict]) -> list[str]:
    screens = [ln.text for ln in m.text]
    return [e for k in ("tiktok", "instagram") for e in text_check.check_caption(caps[k], k, screens)] \
        + capqc.too_long(caps) + capqc.repeats(caps, others)


def check(drive, cfg: dict, today: dt.date, work: Path) -> list[str]:
    """До срока: каждый назначенный фильм цел и годится, описания не повторяются → проверенная копия в запас (и в папку дня,
    если там прежняя сборка, которую ещё не публиковали). В конце — пробный выпуск ближайшего мимо Done: те же шаги, что в сам
    день."""
    d, errs = cfg["drive"], []
    left = {date: name for date, name in planned(cfg).items() if date >= today.isoformat()}
    if not left:
        print("готовых роликов впереди не назначено (config.releases)")
    used = drive.read_json(f"{d['state']}/used.json", {"days": []})
    said = [c for x in (used.get("days") or [])[-10:] if x.get("film") not in left.values() for c in x.get("caption_texts") or []]
    for date, name in left.items():
        m, caps = hf.FILMS[name], captions(hf.FILMS[name])
        new = f"{d['done']}/{MADE}/hybrid_{name}.mp4"
        try:
            size = _size(drive, *new.rsplit("/", 1))
            src = new if size else master(drive, cfg, name)[0]
            got = bad_file(drive.download(*src.rsplit("/", 1), work / f"{name}.mp4"), m)
            got += bad_captions(caps, m, said)
        except Exception as e:                                     # noqa: BLE001 — остальные фильмы проверяем всё равно
            got = [_why(e)]
        if not got and size:
            drive.copy(new, f"{d['state']}/{KEPT}/{name}.mp4")
            if _arrived(drive, f"{d['state']}/{KEPT}", f"{name}.mp4", size):
                refresh(drive, cfg, date, name)                    # ночной запуск успел положить прежнюю сборку
        if _out(drive, cfg, date, name):
            recall(drive, cfg, date, name)
        said.append(caps)
        print(f"{date} «{name}»: " + ("; ".join(got) or f"годится; «{caps['tiktok']}» · {caps['pinned_comment']}"), flush=True)
        errs += [f"{name}: {e}" for e in got]
    date = next((x for x, name in left.items() if not _out(drive, cfg, x, name)), None)
    if date and not errs:
        day, trial = dt.date.fromisoformat(date), Trial(drive, f"{d['state']}/{TRIAL}")
        folder = put(trial, cfg, day)
        names = sorted(f["Name"] for f in trial.list_files(f"{d['done']}/{folder}"))
        if names != sorted([VIDEO, *TEXTS.values()]) or put(trial, cfg, day) is not None:
            errs.append(f"пробный выпуск: в папке {names}")
        print("пробный выпуск: " + ("; ".join(errs) or f"{folder} — {', '.join(names)}; второй раз не кладётся"), flush=True)
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="проверить назначенные фильмы заранее; в Done ничего не кладёт")
    a = ap.parse_args(argv)
    from analyze import drive
    from scripts.make_videos import tallinn_now
    cfg, today = json.loads((ROOT / "config.json").read_text(encoding="utf-8")), tallinn_now().date()
    if a.check:
        return 1 if check(drive, cfg, today, ROOT / "work" / "release") else 0
    try:
        if not put(drive, cfg, today):
            print(f"{today}: готового ролика класть не нужно")
    except Exception as e:                                         # noqa: BLE001 — положит утренний запуск
        print(f"{today}: готовый ролик не вышел — {_why(e)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
