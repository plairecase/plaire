"""Готовый ролик вместо сборки дня: фильм (владелец 22.12: «Да, выпусти их 24, 25 и 26 декабря») или проверенное превью.

config.json → releases: {дата: фильм из render3d/hybrid_film.FILMS или папка превью «_agents_TEST/44»}. Превью — сам ролик
этого дня, собранный заранее (videos.yml, preview:agents:<дата>): его посмотрели по кадрам, и выходит тот же файл. 24.12
автоматические проверки пропустили надпись на краю чехла — её увидел только глаз. Что записать о превью в память и
манифест, лежит рядом с памятью: _autoedit_state/previews (keep). Проверенные ролики заранее лежат в папках своих дней —
Done/2026-12-27/27 декабря/27 декабря.mp4 (shelve; имена — planner/shelf, владелец 25.12: «поставь на каждое видео, которое я должен
выложить дату»). В сам день ролик выпускает запуск, который придёт первым: ночной (agents_evening.yml — по Таллину это уже
тот самый день) или утренний (daily.yml): кладёт папку заново, чтобы во вкладке она была первой, и пишет память и манифест.
Рендера и Claude нет: мастер копируется внутри Диска, рядом — описания. Память — как у обычного ролика: соседние дни не
повторяют его дубли, цвет, музыку, 3D-сцену и переходы. Сценарист на такой день не пишет (agents/evening). Фильма нет
или он не скопировался — выходит обычный ролик дня.

python -m planner.release            # ночь: новые сборки — в папки своих дней (planner/ahead), ролик сегодняшнего дня — в Done, прошлые
                                     # опубликованные — в «Опубликовано»
python -m planner.release --check    # заранее: проверить назначенные ролики, сохранить копии, разложить по дням, пробный выпуск
                                     # --days "2026-12-27 2026-12-30" — только эти дни: сменили один ролик
Фильм пересобран, когда прежний уже лежит в папке дня, — файл там меняется на новый, если ролик ещё не публиковали.
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from planner import shelf, voice
from qc import captions as capqc, text_check
from render3d import hybrid_film as hf

ROOT = Path(__file__).resolve().parents[1]
MADE = "_film_TEST"                  # в Done: сюда фильм кладёт сборка (hybrid_film.yml)
KEPT = "film/release"                # в _autoedit_state: проверенная копия — папку MADE владелец может убрать
PREVIEW = re.compile(r"_agents_TEST/(\d+)")                       # в Done: папка превью
SEEN = "previews"                    # в _autoedit_state: <дата>_<номер>.json — что записать о превью в день выхода
TRIAL = "film/trial"                 # в _autoedit_state: пробный выпуск
SHELF = "film/shelf.json"            # в _autoedit_state: {дата: что уже лежит в папке этого будущего дня} (shelve)
FORMAT, VIDEO = "hybrid_film", shelf.TEST_VIDEO
TEXTS = {"tiktok": "caption_tiktok.txt", "instagram": "caption_instagram.txt", "pinned_comment": "pinned_comment.txt",
         "ai_voice": voice.MARK}     # последнее — только у озвученного ролика: по нему вкладка напоминает про метку TikTok
MAX_BPS = 25_000_000                 # Instagram принимает до 25 Мбит/с
DAYS_AT_ONCE = 8                     # столько дней проверяем и раскладываем сразу: отказ Диска — это ожидание следующей минуты
LUFS = (-15.0, -13.0)                # громкость роликов дня — −14


def planned(cfg: dict) -> dict[str, str]:
    return {k: v for k, v in sorted((cfg.get("releases") or {}).items()) if v in hf.FILMS or PREVIEW.fullmatch(str(v))}


def due(cfg: dict, day: dt.date) -> str | None:
    """Какой готовый ролик назначен на этот день."""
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
    return {"id": f"{date}_{shelf.number(folder.rsplit('/', 1)[1]):02d}", "film": m.name, "type": "premium_product", "agent_type": "premium_product",
            "style": "premium", "template": "film", "purpose": "organic", "format": FORMAT, "script_id": _id(m, date),
            "hook_id": f"{_id(m, date)}:hook", "hook_text": m.post[0], "hook_mechanic": "question" if "?" in m.post[0] else "bold_claim",
            "on_screen": [ln.text for ln in m.text], "structure": " → ".join(role), "duration_s": round(hf.total(m) / hf.FPS, 3),
            "color": m.color, "world": got[0]["world"], "beat_grid_bpm": round(60 / m.beat, 1), "audio_mode": "music",
            "3d": {"transition": [k for k, _, _ in m.sweeps], "segment": _scenes(m)},
            "files": {"music": f"{folder}/{shelf.video(folder)}", **{f"caption_{k}": f"{folder}/{TEXTS[k]}" for k in ("tiktok", "instagram")}},
            "cover": {"status": "failed", "reason": "не собиралась"}, "recommended_version": "music",
            "music": {"title": Path(m.track).stem, "bpm": round(60 / m.beat, 1), "start_s": _start(m)},
            "captions": {k: caps[k] for k in ("tiktok", "instagram")}, "pinned_comment": caps["pinned_comment"],
            "platforms": ["tiktok", "instagram"], "status": "ready", "publish": True, "qc": {"passed": True, "errors": [], "vision_notes": []},
            "source_clips": [x["segment"] for x in got], "metrics": {"tiktok": None, "instagram": None},
            "beats_timeline": [{"role": r, "from_s": round(c["from"] / hf.FPS, 2), "dur_s": round(c["n"] / hf.FPS, 2),
                                "cut_s": round(c["from"] / hf.FPS, 2)} for r, c in zip(role, cuts)]}


def ahead(cfg: dict, days: list[dict], index: dict, shots: list[dict], day: dt.date, drive=None) -> list[dict]:
    """Готовые ролики рядом с этим днём, которых в памяти ещё нет: сценарий, написанный заранее, уже знает о них, как узнал бы
    накануне, — и не повторит дубли, цвет, музыку и 3D-сцену. Запись о превью лежит на Диске (drive). Ролик, который выйдет
    через N дней после этого, похож на него не меньше вышедшего за N дней до: он ложится в память на столько же дней раньше,
    с пометкой after — когда выйдет на самом деле (25.12: 5 января собиралось, когда 6–8 января уже стояли).
    На день собрали новый ролик, а в releases ещё прежний (26.12: новые тексты на две недели, сборки подряд) — выйти может
    любой из двух, учитываем оба."""
    have, out = {str(d.get("after") or d.get("date")) for d in days}, []
    names = functools.cache(lambda: _notes(drive, cfg))
    for date, name in planned(cfg).items():
        gap = (dt.date.fromisoformat(date) - day).days
        if date in have or not gap:
            continue
        try:
            if name in hf.FILMS:
                m = hf.FILMS[name]
                got = [memory(m, date, takes(m, index, shots), captions(m))]
            elif drive:
                got = [ready(drive, cfg, date, names()).memory(), *_rebuilt(drive, cfg, date, name, names())]
            else:
                continue
        except Exception as e:                                     # noqa: BLE001 — без этой записи запуск идёт дальше
            print(f"  ролик на {date} в памяти не учтён: {_why(e)}", flush=True)
            continue
        out += [{**one, "date": (day - dt.timedelta(days=gap)).isoformat(), "after": date} if gap > 0 else one for one in got]
    return out


def in_order(days: list[dict]) -> list[dict]:
    """Память по порядку дней; на один день — сначала тот, кто выйдет позже (after): последним стоит настоящий вчерашний."""
    return sorted(days, key=lambda d: (str(d.get("date", "")), not d.get("after")))


# ------------------------------------------------------------------ готовый ролик: фильм или превью
@dataclass
class Ready:
    """Всё о готовом ролике: файл сборки, длина, надписи, описания и две записи о нём — в память и в манифест дня."""
    name: str
    made: str
    long: float
    screens: list[str]
    caps: dict
    memory: Callable[[], dict]
    item: Callable[[str], dict]

    @property
    def kept(self) -> str:
        """Имя проверенной копии в KEPT: two.mp4, test44.mp4."""
        n = PREVIEW.fullmatch(self.name)
        return f"test{n[1]}.mp4" if n else f"{self.name}.mp4"


class Off(RuntimeError):
    """Ролик больше не выходит: владелец уже выложил его или убрал его папку с Диска. День получит другой."""


class AtOnce:
    """Диск, с которого записи о превью приходят одной командой: по одной — секунды на каждую, а соседей у дня больше
    десятка (26.12: 160 с в начале каждой сборки). Не вышло — читаем по одной. Остальное — тот же Диск."""

    def __init__(self, drive, cfg: dict):
        if isinstance(drive, AtOnce):                              # уже такой — и записи у них одни
            self.__dict__ = drive.__dict__
            return
        self.d, self.at = drive, f"{cfg['drive']['state']}/{SEEN}"

    def __getattr__(self, name: str):
        return getattr(self.d, name)

    def ready(self) -> "AtOnce":
        """Прочитать записи сейчас (в фоне: analyze/drive.later)."""
        self.got                                                   # noqa: B018
        return self

    @functools.cached_property
    def got(self) -> dict[str, str]:
        try:
            with tempfile.TemporaryDirectory(prefix="plaire_previews_") as td:
                self.d.download_dir(self.at, Path(td), "*.json")
                return {f.name: f.read_text(encoding="utf-8") for f in Path(td).glob("*.json")}
        except Exception as e:                                     # noqa: BLE001
            print(f"  записи о превью читаю по одной: {_why(e)}", flush=True)
            return {}

    def list_files(self, folder: str, missing_ok: bool = False) -> list[dict]:
        return [{"Name": x} for x in sorted(self.got)] if folder == self.at and self.got else self.d.list_files(folder, missing_ok=missing_ok)

    def read_json(self, path: str, default):
        folder, _, name = path.rpartition("/")
        return json.loads(self.got[name]) if folder == self.at and name in self.got else self.d.read_json(path, default)

    def write_json(self, path: str, data) -> None:
        self.d.write_json(path, data)
        folder, _, name = path.rpartition("/")
        if folder == self.at and self.got:                         # и прочитанное раньше — уже с этой правкой
            self.got[name] = json.dumps(data)


def _notes(drive, cfg: dict) -> list[str]:
    """Имена записей о превью: <дата>_<номер пробы>.json."""
    return [f["Name"] for f in drive.list_files(f"{cfg['drive']['state']}/{SEEN}", missing_ok=True)]


def _rebuilt(drive, cfg: dict, date: str, name: str, names: list[str]) -> list[dict]:
    """Запись о сборке новее той, что назначена на этот день. Не прочиталась — обойдёмся назначенной."""
    n = max((int(x[11:-5]) for x in names if re.fullmatch(rf"{date}_\d+\.json", x)), default=0)
    if n <= int(PREVIEW.fullmatch(name)[1]):
        return []
    try:
        return [{**drive.read_json(f"{cfg['drive']['state']}/{SEEN}/{date}_{n}.json", None)["memory"], "date": date}]
    except Exception as e:                                         # noqa: BLE001
        print(f"  новая сборка на {date} в памяти не учтена: {_why(e)}", flush=True)
        return []


def _note(drive, cfg: dict, name: str, date: str = "", names: list[str] | None = None) -> dict | None:
    """Запись о превью (keep) — и того, что собирали на другой день: 25.12 владелец выложил ролик, стоявший на 28-е, и план дней
    сдвинулся. Номера проб не повторяются (planner/shelf), так что ищем по номеру."""
    at = _note_at(drive, cfg, name, date, names)
    return drive.read_json(at, None) if at else None


def _note_at(drive, cfg: dict, name: str, date: str = "", names: list[str] | None = None) -> str | None:
    n = PREVIEW.fullmatch(name)[1]
    own = sorted((x for x in (_notes(drive, cfg) if names is None else names) if re.fullmatch(rf"[\d-]{{10}}_{n}\.json", x)),
                 key=lambda x: (x[:10] == date, x))
    return f"{cfg['drive']['state']}/{SEEN}/{own[-1]}" if own else None


def _laid_out(p: dict) -> dict:
    """Описание готового ролика в нынешнем виде: первая фраза, что это и где купить, хэштеги (владелец 26.12). Собранный
    раньше хранит его одной строкой — новое ложится рядом с роликом без пересборки; у шутки из запаса и слова берутся
    оттуда, какими они стоят сейчас (agents/bank.now)."""
    from agents import bank
    caps = {**p["memory"]["caption_texts"][0], **bank.now(p["memory"].get("hooks"), p["item"].get("on_screen") or [])}
    return {**caps, **{k: text_check.short_caption(caps[k]) for k in ("tiktok", "instagram") if caps.get(k)}}


def ready(drive, cfg: dict, date: str, names: list[str] | None = None) -> Ready:
    """Ролик, назначенный на этот день. names — список записей о превью, если он уже прочитан."""
    d, name = cfg["drive"], planned(cfg)[date]
    if name in hf.FILMS:
        m, caps = hf.FILMS[name], captions(hf.FILMS[name])

        @functools.cache
        def got() -> list[dict]:
            from scripts.make_videos import load_shots
            index = drive.read_json(f"{d['state']}/clips_index.json", {"files": {}})
            return takes(m, index, load_shots(index, cfg))
        return Ready(name, f"{d['done']}/{MADE}/hybrid_{name}.mp4", hf.total(m) / hf.FPS, [ln.text for ln in m.text], caps,
                     lambda: memory(m, date, got(), caps), lambda folder: item(m, date, folder, got(), caps))
    p = _note(drive, cfg, name, date, names)
    if not p:
        raise RuntimeError(f"записи о превью {name} нет")
    if p.get("posted", date) != date:
        raise Off(f"{name} владелец уже выложил {p['posted']}")
    it, caps = p["item"], _laid_out(p)
    if not it.get("publish"):
        raise RuntimeError(f"превью {name} не прошло ворота качества")

    def row(folder: str) -> dict:
        return {**it, "id": f"{date}_{shelf.number(folder.rsplit('/', 1)[1]):02d}", "film": name,
                **({"captions": {k: caps[k] for k in ("tiktok", "instagram")}} if it.get("captions") else {}),
                **({"pinned_comment": caps["pinned_comment"]} if it.get("pinned_comment") else {}),
                "files": {k: f"{folder}/{shelf.video(folder) if k == 'music' else v.rsplit('/', 1)[1]}" for k, v in it["files"].items()}}
    said = {"ai_voice": note} if (note := voice.label(cfg, it.get("voice"))) else {}
    return Ready(name, f"{d['done']}/{name}/{VIDEO}", it["duration_s"], list(it.get("on_screen") or []),
                 {**caps, **said}, lambda: {**p["memory"], "caption_texts": [caps], "date": date, "film": name}, row)


def keep(drive, cfg: dict, day: dt.date, folder: str, it: dict, mem: dict) -> None:
    """Превью будущего дня собрано: что записать о нём, когда оно выйдет роликом дня."""
    drive.write_json(f"{cfg['drive']['state']}/{SEEN}/{day}_{folder.rsplit('/', 1)[1]}.json",
                     {"made": folder, "item": it, "memory": {**mem, "date": day.isoformat()}})


def seen(drive, cfg: dict) -> Callable[[dt.date, str], dict | None]:
    """(день, сценарий) → что записало бы последнее превью этого дня. Так превью соседних дней не берут одну музыку, один
    3D-переход и одну сцену: у проб на 28 и 29 декабря была одна песня, у 29 и 30 — один переход."""
    at = f"{cfg['drive']['state']}/{SEEN}"

    names = functools.cache(lambda: _notes(drive, cfg))

    def last(day: dt.date, script_id: str) -> dict | None:
        try:
            for n in sorted((int(x[11:-5]) for x in names() if re.fullmatch(rf"{day}_\d+\.json", x)), reverse=True):
                p = drive.read_json(f"{at}/{day}_{n}.json", None) or {}
                if (p.get("item") or {}).get("script_id") == script_id:
                    return p["memory"]
        except Exception as e:                                     # noqa: BLE001 — без этой записи запуск идёт дальше
            print(f"  превью на {day} не прочиталось: {_why(e)}", flush=True)
        return None
    return last


# ------------------------------------------------------------------ выпуск
def _why(e: Exception) -> str:
    """Причина сбоя для журнала: он открыт всем, номеров файлов Диска в нём быть не должно."""
    return f"{type(e).__name__}: " + re.sub(r"[\w-]{25,}", "…", str(e))[:200]


def _size(drive, folder: str, name: str) -> int | None:
    return next((int(f.get("Size") or 0) for f in drive.list_files(folder, missing_ok=True) if f["Name"] == name), None)


def master(drive, cfg: dict, one: Ready) -> tuple[str, int]:
    """Файл ролика на Диске и его размер: проверенная копия, а без неё — сборка в Done."""
    for path in (f"{cfg['drive']['state']}/{KEPT}/{one.kept}", one.made):
        size = _size(drive, *path.rsplit("/", 1))
        if size:
            return path, size
    raise RuntimeError(f"ролика «{one.name}» нет ни в запасе, ни в {one.made.rsplit('/', 1)[0]}")


def _arrived(drive, folder: str, name: str, size: int) -> bool:
    """Файл виден на Диске целиком: после копии список иногда обновляется не сразу."""
    for wait in (0, 3, 10, 20):
        time.sleep(wait)
        if _size(drive, folder, name) == size:
            return True
    return False


def _spot(drive, cfg: dict, date: str, size: int) -> str:
    """Папка ролика в его дне: та, что не закончил прошлый запуск (этот же ролик или ролика ещё нет), или следующая свободная."""
    day = f"{cfg['drive']['done']}/{date}"
    busy = shelf.numbers(drive.list_dirs(day))
    mine = (x for x, n in sorted(busy.items(), key=lambda kv: kv[1]) if x == shelf.label(date, n) and
            _size(drive, f"{day}/{x}", shelf.video(x)) in (None, size))
    return f"{date}/{next(mine, None) or shelf.label(date, max(busy.values(), default=0) + 1)}"


def _fill(drive, src: str, size: int, out: str, caps: dict, made: Callable[[], None] = lambda: None) -> None:
    """Описания, затем ролик → папка out: во вкладке карточка появляется с роликом, и описание там уже есть. made — папка
    создана. Не долетели целиком — ошибка: следующий запуск доделает в той же папке."""
    file = shelf.video(out)
    if _size(drive, out, file) not in (None, size):
        raise RuntimeError(f"в {out} уже лежит другой ролик")
    with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as back:
        for k, text in caps.items():
            (Path(td) / TEXTS[k]).write_text(text + "\n", encoding="utf-8")
        drive.upload_dir(Path(td), out)
        made()
        drive.copy(src, f"{out}/{file}")
        if not _arrived(drive, out, file, size):
            raise RuntimeError(f"{file} скопировался не целиком")
        drive.download_dir(out, Path(back), "*.txt")               # все сразу: ночью одна команда Диску — 15–20 с
        for f in sorted(Path(td).iterdir()):
            got = Path(back) / f.name
            if not (got.exists() and got.read_bytes() == f.read_bytes()) and not drive.verify_remote(f, f"{out}/{f.name}"):
                raise RuntimeError(f"{f.name} на Диске не совпал")


def published(drive, folder: str) -> bool:
    """Ролик из этой папки Done уже публикуют: вкладка пишет задание и ответ под номером папки на Диске (`_publish`, только
    читаем). Не узнали — считаем, что да."""
    try:
        day, n = folder.rsplit("/", 1)
        jid = drive.folder_ids(day).get(n)
        return not jid or any(f["Name"] == f"{jid}.json" for q in ("queue", "done") for f in drive.list_files(f"_publish/{q}"))
    except Exception:                                              # noqa: BLE001
        return True


def _shown(drive, one: Ready) -> str | None:
    """Владелец уже выложил этот ролик прямо из папки проб (25.12 утром — тот, что стоял на 28-е): второй раз он не выходит.
    → номер папки на Диске; None — не выкладывал."""
    from planner import posted
    box, n = one.made.rsplit("/", 2)[:2]
    jid = drive.folder_ids(box).get(n) if PREVIEW.fullmatch(one.name) and drive.has_dir(f"{box}/{n}") else None
    return jid if jid and posted.sent(drive, jid) else None


def _out(drive, cfg: dict, date: str, name: str) -> dict | None:
    """Этот ролик в манифесте дня; None — ещё не вышел."""
    man = drive.read_json(f"{cfg['drive']['state']}/manifests/{date}.json", None) or {}
    return next((i for i in man.get("items") or [] if i.get("film") == name), None)


def refresh(drive, cfg: dict, date: str, one: Ready, log=print) -> bool:
    """Фильм уже лежит в папке дня, а в запасе — новая проверенная сборка: меняется только файл видео, номер тот же. Лишь пока
    ролик не публиковали: потом в папке должно лежать то, что увидели люди."""
    d, it = cfg["drive"], _out(drive, cfg, date, one.name)
    if not it:
        return False
    folder, file = f"{d['done']}/{it['files']['music']}".rsplit("/", 1)
    here, size = _size(drive, folder, file), _size(drive, f"{d['state']}/{KEPT}", one.kept)
    if not here or not size or here == size or published(drive, folder):
        return False
    drive.copy(f"{d['state']}/{KEPT}/{one.kept}", f"{folder}/{file}")
    if not _arrived(drive, folder, file, size):
        raise RuntimeError(f"{file} скопировался не целиком")
    log(f"«{one.name}» → {folder}: новая сборка, {here / 1e6:.1f} → {size / 1e6:.1f} МБ")
    return True


def swap(drive, cfg: dict, date: str, one: Ready, log=print) -> str | None:
    """Сегодняшний ролик уже в папке дня, а на день поставили другой (владелец 02.01: «Поменяй музыку на ролике 2 января») → новый
    файл и описания в ту же папку, в памяти и манифесте — он вместо прежнего. Выложенный не трогаем: в папке остаётся то, что увидели
    люди. → почему не вышло; None — заменили или менять нечего."""
    d = cfg["drive"]
    at, mem = f"{d['state']}/manifests/{date}.json", f"{d['state']}/used.json"
    man = drive.read_json(at, None) or {}
    was = [i for i in _items(man, date) if PREVIEW.fullmatch(str(i.get("film") or ""))]
    if len(was) != 1:                                              # ролика ещё нет (положит ночной запуск) или он не из превью
        return None
    old, (folder, file) = was[0], was[0]["files"]["music"].rsplit("/", 1)
    out = f"{d['done']}/{folder}"
    if published(drive, out):
        return f"{folder}: прежний ролик уже выкладывают — не меняю"
    if bool(voice.label(cfg, old.get("voice"))) != ("ai_voice" in one.caps):
        return f"{folder}: у одного из роликов метка голоса — такую замену делаем руками"
    src, size = master(drive, cfg, one)
    with tempfile.TemporaryDirectory() as td:
        for k, text in one.caps.items():
            (Path(td) / TEXTS[k]).write_text(text + "\n", encoding="utf-8")
        drive.upload_dir(Path(td), out)
    drive.copy(src, f"{out}/{file}")
    if not _arrived(drive, out, file, size):
        raise RuntimeError(f"{file} скопировался не целиком")
    row, new = {**one.item(folder), "metrics": old.get("metrics")}, one.memory()
    used = drive.read_json(mem, {"days": []})
    drive.write_json(mem, {**used, "days": [new if (x.get("date"), x.get("film")) == (date, old["film"]) else x for x in used.get("days") or []]})
    drive.write_json(at, {**man, "items": [row if x is old else x for x in man["items"]]})
    log(f"«{one.name}» → {out} вместо «{old['film']}»: {size / 1e6:.1f} МБ")
    return None


def recall(drive, cfg: dict, date: str, one: Ready, log=print) -> bool:
    """В папке дня лежит новая сборка фильма → память и манифест дня рассказывают о ней: по ним соседние дни выбирают дубли
    и 3D-сцены. Прежнюю сборку уже публиковали — в папке осталась она, и запись о ней верна. Запись — не ролик: не
    далась — скажем и пойдём дальше."""
    d, name = cfg["drive"], one.name
    try:
        folder, file = _out(drive, cfg, date, name)["files"]["music"].rsplit("/", 1)
        kept = _size(drive, f"{d['state']}/{KEPT}", one.kept)
        if not kept or _size(drive, f"{d['done']}/{folder}", file) != kept:
            return False
        at, mem = f"{d['state']}/manifests/{date}.json", f"{d['state']}/used.json"
        man, new = drive.read_json(at, {}), one.memory()
        items = man.get("items") or []
        said = [{**x, **one.item(folder), "metrics": x.get("metrics")} if x.get("film") == name else x for x in items]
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


def _sign(caps: dict) -> str:
    return hashlib.sha1(json.dumps(caps, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def _shelf(drive, cfg: dict) -> dict:
    return drive.read_json(f"{cfg['drive']['state']}/{SHELF}", None) or {}


class Laid:
    """Запись о днях, разложенных заранее (SHELF), пока их раскладывают несколько сразу: в памяти она одна, а на Диск уходит
    вместе со всем, что накопилось, — запись на каждый день была бы очередью из ожиданий."""

    def __init__(self, drive, cfg: dict):
        self.drive, self.at, self.now = drive, f"{cfg['drive']['state']}/{SHELF}", _shelf(drive, cfg)
        self._mem, self._disk, self._n, self._saved = threading.Lock(), threading.Lock(), 0, 0

    def put(self, date: str, x: dict | None) -> None:
        """Записать день (None — убрать). Вернулись — значит, это уже на Диске; не записалось — день остаётся прежним."""
        def change(new: dict | None) -> None:
            self.now = {**{k: v for k, v in self.now.items() if k != date}, **({date: new} if new else {})}
        with self._mem:
            old = self.now.get(date)
            change(x)
            self._n += 1
            mine = self._n
        with self._disk:
            if self._saved >= mine:                                # ушло вместе с чужой записью
                return
            with self._mem:
                now, n = self.now, self._n
            try:
                self.drive.write_json(self.at, now)
                self._saved = n
            except Exception:
                with self._mem:
                    change(old)
                raise


def _drop(drive, cfg: dict, date: str, book: Laid | None = None) -> None:
    """Папка, которую положили заранее, — в корзину Диска. Сначала запись, потом папка: оборвётся посередине — пропажу не примем
    за «владелец убрал»."""
    book = book or Laid(drive, cfg)
    x = book.now[date]
    book.put(date, None)
    drive.remove_video_folder(f"{cfg['drive']['done']}/{x['folder']}")


def _unshelve(drive, cfg: dict, date: str, name: str | None, log=print, book: Laid | None = None) -> dict | None:
    """Что заранее разложено в этот день (shelve). День отдали другому ролику или сняли — прежний уходит в корзину Диска, если его
    ещё не публиковали: иначе в папке дня лежали бы два. Папку убрали не мы — владелец не хочет этот ролик: он не выходит."""
    x = (book.now if book else _shelf(drive, cfg)).get(date)
    if not x:
        return None
    folder = f"{cfg['drive']['done']}/{x['folder']}"
    if not drive.has_dir(folder):
        if x["film"] == name:
            raise Off(f"папку {x['folder']} владелец убрал — нужен другой ролик")
        return None
    if x["film"] == name:
        return x
    if not published(drive, folder):
        _drop(drive, cfg, date, book)
        log(f"{x['folder']}: лежал «{x['film']}», теперь на этот день " + (f"назначен «{name}»" if name else "готового ролика нет") + " — убрал")
    return None


def shelve(drive, cfg: dict, today: dt.date, skip=(), log=print) -> list[str]:
    """Проверенные ролики лежат в папках своих дней заранее: по имени папки видно, что и когда выложить (владелец 25.12). Дальний
    день кладём первым: вкладка показывает новые папки сверху, и ближайший ролик стоит выше. В память и манифест ролик попадает
    в свой день (put). skip — дни, чей ролик не прошёл проверку: там остаётся, что было. → что не вышло.
    Дни идут по нескольку сразу, но папки создаются строго по очереди: порядок карточек зависит от этого."""
    from planner import ahead
    d, book, due_ = cfg["drive"], Laid(drive, cfg), planned(cfg)
    was, words, errs, rare = dict(book.now), {}, {}, threading.Lock()
    book.now = {k: v for k, v in was.items() if k >= today.isoformat()}
    dates = sorted((k for k in {*was, *due_} if k > today.isoformat() and k not in skip), reverse=True)
    made = {date: threading.Event() for date in dates}

    def lay(date: str, turn: Callable[[], object]) -> None:
        name = due_.get(date)
        try:
            one = ready(drive, cfg, date) if name else None
            x = _unshelve(drive, cfg, date, name, log, book)
        except Off as e:
            errs[date] = str(e)
            with rare:
                ahead.refuse(drive, cfg, date, name, today, log)
            if date in was and drive.has_dir(f"{d['done']}/{was[date]['folder']}"):
                _unshelve(drive, cfg, date, None, log, book)
            return
        if not one:
            return
        size = _size(drive, f"{d['state']}/{KEPT}", one.kept)      # раскладываем только проверенное (check)
        if not size:
            raise RuntimeError("проверенной копии ещё нет")
        want = {"film": name, "size": size, "said": _sign(one.caps)}
        if x:
            old = f"{d['done']}/{x['folder']}"
            if {k: x.get(k) for k in want} == want and _size(drive, old, shelf.video(old)) == size:
                if x.get("caps") != one.caps:
                    words[date] = one.caps
                return
            if published(drive, old):
                raise RuntimeError(f"{x['folder']} владелец уже выложил — там прежняя сборка")
            _drop(drive, cfg, date, book)
        folder = _spot(drive, cfg, date, size)
        turn()
        _fill(drive, f"{d['state']}/{KEPT}/{one.kept}", size, f"{d['done']}/{folder}", one.caps, made[date].set)
        book.put(date, {**want, "folder": folder, "caps": one.caps})
        log(f"{folder} ← «{name}»")

    def one_day(date: str, turn: Callable[[], object]) -> None:
        try:
            lay(date, turn)
        except Exception as e:                                     # noqa: BLE001 — остальные дни раскладываем всё равно
            errs[date] = _why(e)
        finally:
            made[date].set()                                       # следующий ждёт только папку, а не весь день

    with ThreadPoolExecutor(DAYS_AT_ONCE, thread_name_prefix="day") as pool:
        for before, date in zip([None, *dates], dates):
            pool.submit(one_day, date, made[before].wait if before else bool)
    if words:                                                      # описания рядом: ночью новый ролик сравнят с ними без лишних запросов
        drive.write_json(book.at, {k: {**v, "caps": words[k]} if k in words else v for k, v in book.now.items()})
    return [f"{date}: {errs[date]}" for date in dates if date in errs]


def clear(drive, cfg: dict, today: dt.date, log=print) -> None:
    """Проба, которая уже лежит в папке своего дня, больше не нужна (корзина Диска): копия без даты путает — 25.12 владелец выложил
    из папки проб ролик, стоявший на 28-е."""
    d, plan = cfg["drive"], planned(cfg)
    dated = {date: (m[1], x) for date, x in sorted(_shelf(drive, cfg).items())
             if date > today.isoformat() and (m := PREVIEW.fullmatch(str(x.get("film")))) and plan.get(date) == x["film"]}
    tests = set(drive.list_dirs(f"{d['done']}/_agents_TEST")) if dated else set()

    def away(n: str, x: dict) -> None:
        folder = f"{d['done']}/{x['film']}"
        if _size(drive, f"{d['state']}/{KEPT}", f"test{n}.mp4") == x["size"] and not published(drive, folder):
            drive.remove_video_folder(folder)
            log(f"{x['film']} — уже в «{x['folder']}», проба убрана")
    with ThreadPoolExecutor(DAYS_AT_ONCE, thread_name_prefix="day") as pool:
        for job in [pool.submit(away, n, x) for n, x in dated.values() if n in tests]:
            job.result()


def taken(man: dict | None, date: str) -> bool:
    """У этого дня уже есть свой ролик (манифест дня)."""
    return bool(man) and (bool(_items(man, date)) or not man.get("items"))


def _items(man: dict, date: str) -> list[dict]:
    """Ролики этого дня по его манифесту. Выложенный раньше срока живёт под днём выхода (posted.early): этот день он не занимает."""
    def gone(i: dict) -> bool:
        box = str((i.get("files") or {}).get("music") or "").split("/")[0]
        return bool(shelf.DAY.fullmatch(box)) and box < date
    return [i for i in man.get("items") or [] if not gone(i)]


def put(drive, cfg: dict, day: dt.date, log=print) -> str | None:
    """Готовый ролик этого дня → Done. → «дата/папка»; None — на этот день его нет или он уже вышел. Прерванный запуск
    повторить безопасно: манифест пишется последним, до него всё ложится на те же места."""
    name, d, date = due(cfg, day), cfg["drive"], day.isoformat()
    at, mem = f"{d['state']}/manifests/{date}.json", f"{d['state']}/used.json"
    if not name:
        _unshelve(drive, cfg, date, None, log)
        return None
    man = drive.read_json(at, None) or {}
    if name not in hf.FILMS and _items(man, date):                  # превью выходит вместо сборки дня, а не вдобавок к ней
        log(f"ролик на {date} уже в Done")
        return None
    try:
        one = ready(drive, cfg, date)
        if any(i.get("film") == name for i in man.get("items") or []):
            if not any([refresh(drive, cfg, date, one, log), recall(drive, cfg, date, one, log)]):
                log(f"«{name}» на {date} уже в Done")
            return None
        if _shown(drive, one):
            raise Off("владелец уже выложил его из папки проб")
    except Off:
        _unshelve(drive, cfg, date, None, log)                     # его копия под датой дня — тоже лишняя
        raise
    src, size = master(drive, cfg, one)
    laid, caps = _unshelve(drive, cfg, date, name, log), one.caps
    folder = laid and laid["folder"]
    if not laid or not published(drive, f"{d['done']}/{folder}"):   # выложил раньше срока — папка остаётся как есть
        if laid:                                                   # создаём заново: вкладка ставит новые папки первыми
            _drop(drive, cfg, date)
        folder = _spot(drive, cfg, date, size)
        _fill(drive, src, size, f"{d['done']}/{folder}", caps)
    new, row = one.memory(), one.item(folder)
    used = drive.read_json(mem, {"days": []})
    used["days"] = ([x for x in used.get("days") or [] if (x.get("date"), x.get("film")) != (date, name)]
                    + [new])[-400:]
    drive.write_json(mem, used)
    drive.write_json(at, {"date": date, "mode": "daily", "run_id": os.environ.get("GITHUB_RUN_ID"),
                          "items": (man.get("items") or []) + [row]})
    log(f"«{name}» → {d['done']}/{folder}: {size / 1e6:.1f} МБ; «{caps['tiktok']}»")
    return folder


def morning(drive, cfg: dict, day: dt.date, report: Path) -> bool:
    """Утренний запуск: на сегодня назначен готовый ролик — он и есть ролик дня. False — собирать обычный."""
    name = due(cfg, day)
    if not name:
        try:
            _unshelve(drive, cfg, day.isoformat(), None)
        except Exception as e:                                     # noqa: BLE001 — ролик дня соберётся и так
            print(f"  папка дня: {_why(e)}", flush=True)
        return False
    for left in (1, 0):
        try:
            folder = put(drive, cfg, day)
            break
        except Exception as e:                                     # noqa: BLE001 — день без ролика хуже, чем день без готового
            print(f"  готовый ролик «{name}»: {_why(e)} — " + ("ещё раз" if left else "собираю обычный ролик дня"), flush=True)
            if not left:
                return False
    if folder is None:
        return False
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(f"# Ролик дня {day} — готовый ролик «{name}»\n\n- Done/{folder}: ролик и описания; монтажа и Claude нет\n"
                      f"- описание: {ready(drive, cfg, day.isoformat()).caps['tiktok']}\n", encoding="utf-8")
    return True


def have(drive, cfg: dict, day: dt.date, report: Path) -> bool:
    """Нужна ли утром сборка: ролик дня уже лежит (манифест дня пишется последним) или готовый кладём прямо сейчас — не нужна.
    Запасной запуск узнавал это после восьми минут установки, и всё это время стояла общая очередь (26.12)."""
    from planner import ahead
    try:
        if taken(drive.read_json(f"{cfg['drive']['state']}/manifests/{day}.json", None), day.isoformat()):
            return True
        return morning(drive, ahead.load(drive, cfg), day, report)
    except Exception as e:                                         # noqa: BLE001 — не прочиталось: разберётся сборка, как раньше
        print(f"  ролик дня: {_why(e)}", flush=True)
        return False


# ------------------------------------------------------------------ проверка заранее
class Trial:
    """Диск для пробного выпуска: читает настоящее, пишет в папку root; что записано за этот раз — оттуда и читает."""

    def __init__(self, drive, root: str):
        self.d, self.root, self.wrote, self.gone = drive, root, set(), set()

    def _in(self, path: str) -> str:
        return f"{self.root}/{path}"

    def _fresh(self, path: str) -> bool:
        return any(w == path or w.startswith(path + "/") for w in self.wrote)

    def _at(self, path: str) -> str:
        return self._in(path) if self._fresh(path) else path

    def _lost(self, path: str) -> bool:
        return not self._fresh(path) and any(path == g or path.startswith(g + "/") for g in self.gone)

    def read_json(self, path: str, default):
        return self.d.read_json(self._at(path), default)

    def list_files(self, folder: str, missing_ok: bool = False) -> list[dict]:
        return [] if self._lost(folder) else self.d.list_files(self._at(folder), missing_ok=missing_ok)

    def list_dirs(self, folder: str) -> list[str]:
        return [x for x in self.d.list_dirs(self._at(folder)) if not self._lost(f"{folder}/{x}")]

    def has_dir(self, path: str) -> bool:
        return not self._lost(path) and self.d.has_dir(self._at(path))

    def folder_ids(self, folder: str) -> dict:
        return self.d.folder_ids(self._at(folder))

    def verify_remote(self, local: Path, path: str) -> bool:
        return self.d.verify_remote(local, self._at(path))

    def download_dir(self, folder: str, dest: Path, include: str) -> None:
        self.d.download_dir(self._at(folder), dest, include)

    def copy(self, src: str, path: str) -> None:
        self.d.copy(src, self._in(path))
        self.wrote.add(path)

    def upload_dir(self, local: Path, path: str) -> None:
        self.d.upload_dir(local, self._in(path))
        self.wrote |= {f"{path}/{f.name}" for f in Path(local).iterdir()}

    def write_json(self, path: str, data) -> None:
        self.d.write_json(self._in(path), data)
        self.wrote.add(path)

    def remove_video_folder(self, path: str) -> None:
        self.gone.add(path)                                        # настоящая папка остаётся на месте


def bad_file(path: Path, long: float) -> list[str]:
    """Файл годится площадкам и не отличается по громкости от роликов дня."""
    from analyze import style_metrics
    from render import export
    from scripts.make_videos import audio_ok
    p = export.probe(path)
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


def _there(one: Ready, days: list[dict]) -> bool:
    """Ролик по этому же сценарию уже вышел в этот день."""
    try:
        mine = one.memory().get("hooks")
    except Exception:                                              # noqa: BLE001 — запись не собралась: сравним описания, как обычно
        return False
    return bool(mine) and any(x.get("hooks") == mine for x in days)


def bad_captions(caps: dict, screens: list[str], others: list[dict]) -> list[str]:
    return [e for k in ("tiktok", "instagram") for e in text_check.check_caption(caps[k], k, screens)] \
        + capqc.too_long(caps) + capqc.repeats(caps, others)


def check(drive, cfg: dict, today: dt.date, work: Path, only=None) -> list[str]:
    """До срока: каждый назначенный ролик цел и годится, описания не повторяются → проверенная копия в запас (и в папку дня,
    если там прежняя сборка, которую ещё не публиковали), а сам ролик — в папку своего дня (shelve). В конце — пробный выпуск
    ближайшего мимо Done: те же шаги, что в сам день. only — только эти дни (night)."""
    from planner import ahead as plan, posted
    drive = AtOnce(drive, cfg).ready()
    d, errs = cfg["drive"], []
    every = {date: name for date, name in planned(cfg).items() if date >= today.isoformat()}
    left = {date: name for date, name in every.items() if only is None or date in only}
    if not left:
        print("готовых роликов впереди не назначено (config.releases)")
    used = drive.read_json(f"{d['state']}/used.json", {"days": []})
    rows = [x for x in (used.get("days") or [])[-10:] if x.get("film") not in left.values()]
    said = [c for x in rows if x.get("date") not in left for c in x.get("caption_texts") or []]
    laid, bad = _shelf(drive, cfg), every.keys() - left.keys()
    for date in bad:
        x = laid.get(date) or {}
        try:
            said.append(x["caps"] if x.get("film") == every[date] and x.get("caps") else ready(drive, cfg, date).caps)
        except Exception as e:                                     # noqa: BLE001 — сравним с остальными
            print(f"  описание ролика на {date} не прочиталось: {_why(e)}", flush=True)

    def look(date: str, name: str) -> tuple[Ready, str | None, int | None, bool, list[str]]:
        """→ (ролик; папка пробы, если владелец уже выложил его оттуда; размер сборки; проверенной копии ещё нет; что не так с файлом)"""
        one = ready(drive, cfg, date)
        if jid := _shown(drive, one):
            return one, jid, None, False, []
        size = _size(drive, *one.made.rsplit("/", 1))
        kept = _size(drive, f"{d['state']}/{KEPT}", one.kept)
        if not size and not kept and PREVIEW.fullmatch(name) and not drive.has_dir(one.made.rsplit("/", 1)[0]):
            raise Off("папку пробы убрали")
        src = one.made if size else master(drive, cfg, one)[0]
        x = laid.get(date) or {}
        known = bool(kept) and size in (None, kept) and (x.get("film"), x.get("size")) == (name, kept)       # этот же файл уже проверен и разложен
        return one, None, size, bool(size) and size != kept, [] if known else bad_file(drive.download(*src.rsplit("/", 1), work / one.kept), one.long)

    def spare(one: Ready, size: int) -> bool:
        drive.copy(one.made, f"{d['state']}/{KEPT}/{one.kept}")
        return _arrived(drive, f"{d['state']}/{KEPT}", one.kept, size)

    pool = ThreadPoolExecutor(DAYS_AT_ONCE, thread_name_prefix="day")
    looks, copies, fine = {date: pool.submit(look, date, name) for date, name in left.items()}, {}, {}
    for date, name in left.items():
        try:
            one, jid, size, new, got = looks[date].result()
            if jid:
                if at := posted.when(drive, jid):
                    posted.settle(drive, cfg, name, at.date().isoformat())       # в память — и второй раз не выйдет
                raise Off("владелец уже выложил его из папки проб — на этот день нужен другой ролик")
            # в папке этого дня уже лежит он сам или прежняя сборка того же сценария (planner/remusic): описание остаётся
            again = _there(one, [x for x in used.get("days") or [] if x.get("date") == date])
            near = [c for x in rows if x.get("date") == date for c in x.get("caption_texts") or []]
            got = got + bad_captions(one.caps, one.screens, [] if again else said + near)
        except Exception as e:                                     # noqa: BLE001 — остальные ролики проверяем всё равно
            print(f"{date} «{name}»: {_why(e)}", flush=True)
            errs.append(f"{name}: {_why(e)}")
            if isinstance(e, Off):
                cfg = plan.refuse(drive, cfg, date, name, today)
            else:
                bad |= {date}
            continue
        fine[date] = one
        if not got and new:
            copies[date] = pool.submit(spare, one, size)
        said.append(one.caps)
        print(f"{date} «{name}»: " + ("; ".join(got) or f"годится; «{one.caps['tiktok']}» · {one.caps['pinned_comment']}"), flush=True)
        if got:
            bad |= {date}
        errs += [f"{name}: {e}" for e in got]
    for date, job in copies.items():
        try:
            if not job.result():
                raise RuntimeError("проверенная копия не долетела целиком")
        except Exception as e:                                     # noqa: BLE001 — остальные дни раскладываем всё равно
            print(f"{date} «{left[date]}»: {_why(e)}", flush=True)
            errs.append(f"{left[date]}: {_why(e)}")
            bad |= {date}
    pool.shutdown()
    if (now := today.isoformat()) in fine and _out(drive, cfg, now, left[now]):     # ролик сегодняшнего дня уже в своей папке
        if now in copies and now not in bad:
            refresh(drive, cfg, now, fine[now])                    # ночной запуск успел положить прежнюю сборку
        recall(drive, cfg, now, fine[now])
    elif now in fine and now not in bad and (no := swap(drive, cfg, now, fine[now])):
        errs.append(f"{left[now]}: {no}")
    more = shelve(drive, cfg, today, bad)
    clear(drive, cfg, today)
    for e in more:
        print(f"по дням: {e}", flush=True)
    errs += more
    date = next((x for x, name in left.items() if not _out(drive, cfg, x, name)), None) if only is None and not errs else None
    if date:
        day, trial = dt.date.fromisoformat(date), Trial(drive, f"{d['state']}/{TRIAL}")
        folder = put(trial, cfg, day)
        names = sorted(f["Name"] for f in trial.list_files(f"{d['done']}/{folder}"))
        if names != sorted([shelf.video(folder), *(TEXTS[k] for k in ready(drive, cfg, date).caps)]) or put(trial, cfg, day) is not None:
            errs.append(f"пробный выпуск: в папке {names}")
        print("пробный выпуск: " + ("; ".join(errs) or f"{folder} — {', '.join(names)}; второй раз не кладётся"), flush=True)
    return errs


def settle(drive, cfg: dict, today: dt.date, work: Path, log=print) -> dict:
    """Дни впереди: чью папку владелец убрал — снять с плана; что собрали прошлой ночью (planner/ahead) — проверить и положить в
    папку своего дня. → настройки с тем, что осталось."""
    from planner import ahead
    laid, done = _shelf(drive, cfg), cfg["drive"]["done"]
    due_ = {date: x for date, x in laid.items() if date > today.isoformat() and planned(cfg).get(date) == x["film"]}
    here = drive.all_dirs(done) if due_ else set()
    for date, x in sorted(due_.items()):
        if x["folder"] not in here and not drive.has_dir(f"{done}/{x['folder']}"):       # в общем списке нет — переспрашиваем
            log(f"папку {x['folder']} владелец убрал")
            cfg = ahead.refuse(drive, cfg, date, x["film"], today, log)
    new = {date for date, name in planned(cfg).items() if date > today.isoformat() and (laid.get(date) or {}).get("film") != name}
    if new:
        check(drive, cfg, today, work, only=new)
        cfg = ahead.load(drive, cfg)
    return cfg


def night(drive, cfg: dict, today: dt.date, work: Path, log=print) -> int:
    """Ночной запуск. Ролик сегодняшнего дня — после раскладки дней впереди: вкладка показывает новые папки первыми, и сверху
    должна стоять его карточка. Опубликованные — в «Опубликовано». Шаги не держат друг друга."""
    from planner import ahead, posted
    bad = 0
    try:
        cfg = posted.early(drive, cfg, today, log)
    except Exception as e:                                         # noqa: BLE001 — папка дня останется, где лежит
        log(f"выложенные раньше срока не разобраны — {_why(e)}")
    try:
        cfg = settle(drive, cfg, today, work, log)
    except Exception as e:                                         # noqa: BLE001 — разложим следующей ночью
        log(f"дни впереди не разложены — {_why(e)}")
    try:
        if not put(drive, cfg, today, log):
            log(f"{today}: готового ролика класть не нужно")
    except Off as e:                                               # сценарий на сегодня напишут агенты — следующим шагом
        log(f"{today}: {e}")
        cfg = ahead.refuse(drive, cfg, today.isoformat(), due(cfg, today), today, log)
    except Exception as e:                                         # noqa: BLE001 — положит утренний запуск
        log(f"{today}: готовый ролик не вышел — {_why(e)}")
        bad = 1
    try:
        posted.put_away(drive, cfg, today)
    except Exception as e:                                         # noqa: BLE001 — порядок в папках: в другой раз
        log(f"опубликованные не разложены — {_why(e)}")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="проверить назначенные ролики заранее и разложить их по папкам дней")
    ap.add_argument("--days", default="", help="с --check: только эти дни (2026-12-27 2026-12-30) — сменили один ролик, остальные уже проверены")
    ap.add_argument("--have", action="store_true", help="есть ли ролик на сегодня (готовый — положить): «ready=1» — сборка не нужна (daily.yml)")
    a = ap.parse_args(argv)
    only = set(a.days.replace(",", " ").split())
    if wrong := sorted(x for x in only if not re.fullmatch(r"\d{4}-\d\d-\d\d", x)):
        ap.error(f"--days: даты вида 2026-12-27, а не {', '.join(wrong)}")
    from analyze import drive
    from planner import ahead
    from scripts.make_videos import tallinn_now
    today, work = tallinn_now().date(), ROOT / "work" / "release"
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if a.have:
        print(f"ready={int(have(drive, cfg, today, work / 'report.md'))}", flush=True)
        return 0
    cfg = ahead.load(drive, cfg)
    if a.check:
        from planner import posted
        cfg = posted.early(drive, cfg, today)
        return 1 if check(drive, cfg, today, work, only=only or None) else 0
    return night(drive, cfg, today, work)


if __name__ == "__main__":
    sys.exit(main())
