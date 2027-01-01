#!/usr/bin/env python3
"""Сборка роликов: план → нарезка → рендер Remotion (без звука) → звук clean → проверка → Диск.

    python3 -m scripts.make_videos --mode test            # ручной запуск: ролики в Done/<дата>/ (нумерация продолжается)
    python3 -m scripts.make_videos --mode test --seed 7   # воспроизвести монтаж
    python3 -m scripts.make_videos --local DIR            # без Диска (исходники из DIR, индекс из work/)

Шаг 4 фазы 1: шаблоны p_one_line и n_statement, только clean-звук (SFX).
Обложки, подписи, manifest и полная проверка качества — шаг 5.
"""
from __future__ import annotations

import argparse
import datetime as dt
import faulthandler
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents import bank as bank_mod            # noqa: E402
from analyze import drive                      # noqa: E402
from analyze.index import sharp_enough, thresholds, usable   # noqa: E402
from audio import mix                          # noqa: E402
from audio import accents as accents_mod, live_click, lyrics as lyrics_mod, music as music_mod, pace as pace_mod  # noqa: E402
from audio import scene_sound, sfx_plan, variety  # noqa: E402
from planner import block2 as block2_mod        # noqa: E402
from planner import media                      # noqa: E402
from planner import picks as picks_mod      # noqa: E402
from planner import shelf                      # noqa: E402
from analyze import pose3d                     # noqa: E402

FADE_T = 3                       # кадров кросс-фейда 3D ↔ реальный (worlds.FADE3D)
from planner import templates                  # noqa: E402
from planner import tr3d as tr3d_mod           # noqa: E402
from planner import cutaway as cutaway_mod     # noqa: E402
from planner import lines as lines_mod       # noqa: E402
from render import front as front_mod           # noqa: E402
from render import stretch as stretch_mod       # noqa: E402
from planner import story as story_mod         # noqa: E402
from planner import first as first_mod         # noqa: E402
from planner import problem as problem_mod     # noqa: E402
from planner import scheme as scheme_mod       # noqa: E402
from planner import trial as trial_mod         # noqa: E402
from planner import tune as tune_mod           # noqa: E402
from planner import voice as voice_mod         # noqa: E402
from planner.templates import BUILDERS, Ctx    # noqa: E402
from render3d import leather as leather_mod    # noqa: E402
from planner import worlds                     # noqa: E402
from qc import seen as seen_mod                # noqa: E402
from qc import vision_check                    # noqa: E402

WORK = ROOT / "work"
REMOTION = ROOT / "remotion"
COMP_ID = {"p_one_line": "p-one-line", "n_statement": "n-statement", "p_organic": "p-one-line",
           "p_gloves_pov": "p-one-line", "p_studio_to_life": "p-one-line", "p_street_pov": "p-one-line",
           "p_life_pov": "p-one-line", "p_studio_pov": "p-one-line", "script": "p-one-line"}
DUR_RANGE = {"p_one_line": (7, 12), "n_statement": (7, 10), "p_organic": (7, 10), "promote": (9, 15),
             "p_gloves_pov": (7, 10), "p_studio_to_life": (7, 10), "p_street_pov": (7, 10), "p_life_pov": (7, 10),
             "p_studio_pov": (7, 10), "script": (6, 15)}



# 3D-планы на насыщенной площадке (remotion/src/components/StudioSet.tsx; переходы поверх живого кадра — нет)
RICH_SET = {"hero_reveal", "light_line", "two_colours", "profile", "hero_spin", "float", "hero"}

def tallinn_now() -> dt.datetime:
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Tallinn"))
    except Exception:                                    # noqa: BLE001
        return dt.datetime.now(dt.timezone.utc)


def split_preview(scripts: str | None) -> tuple[str | None, bool]:
    """«preview:xmas:2026-12-19:x19a» → («xmas:2026-12-19:x19a», True): предпросмотр из формы workflow."""
    s = str(scripts or "")
    return (s[len("preview:"):] or None, True) if s.startswith("preview:") else (scripts, False)


def is_preview(flag: bool, days: list, today) -> bool:
    """Предпросмотр: явный (preview:) или праздничный сценарий будущего дня (его ролик соберёт ежедневный запуск)."""
    return bool(flag or (days and min(days) > today))


def format_colours(scripts_arg) -> list[str]:
    """Цвета ручного запуска формата дня: «daily:black» → ["black"]. У «xmas:<дата>[:id]» после «:» дата, а не цвет
    (предпросмотр 30.12 отфильтровал все сценарии по «цвету» 2026-12-30 и ушёл в старые шаблоны p_*)."""
    head, _, rest = str(scripts_arg or "").partition(":")
    return [c for c in rest.split(",") if c] if head == "daily" else []


def agents_source(scripts_arg) -> str | None:
    """Откуда сценарий ИИ-агентов: «agents» и «agents:2026-12-18» → "day" (chosen/<дата>.json), «agents/scripts/x.json[:id]» →
    "file"; «try:шутка:треки» (planner/trial) → "try". 23.12: файл из папки agents/ понимался как «agents:» без даты, и проба
    падала — «нет сценария на сегодня»."""
    s = str(scripts_arg or "")
    return {"agents": "day", "try": "try"}.get(s.partition(":")[0], "file" if s.startswith("agents/") else None)


def preview_day(scripts_arg) -> dt.date | None:
    """День, чей ролик показывает превью: «agents:2026-12-29» → 29.12; без даты и для файлов сценариев — None."""
    head, _, day = str(scripts_arg or "").partition(":")
    try:
        return dt.date.fromisoformat(day) if head == "agents" else None
    except ValueError:
        return None


def shown_on(pv_day: dt.date | None, today: dt.date, daily: bool) -> dt.date | None:
    """В какой день выйдет то, что собираем: превью — в свой, ролик дня — сегодня; None — просто проба или прошедший день.
    На этот день и считаем память — вместе с готовыми роликами, что выйдут вскоре после: 31.12 ролик на тот же день о них не
    спросил и взял песню и 3D-сцену, которые уже стояли на 1 и 3 января."""
    day = pv_day or (today if daily else None)
    return day if day and day >= today else None


def read_early(cfg: dict, day: str):
    """Всё, что сборка читает с Диска в начале, — сразу, а не по очереди (analyze/drive.soon): 26.12 на ожидание ушло семь минут
    из двенадцати. → (записи о превью соседних дней, 3D-модели) — тоже в фоне."""
    from planner import release
    from qc import inside
    d = cfg["drive"]
    for name in ("used.json", "clips_index.json", "calendar.json", "holiday/xmas_2026.json", "extents.json", "music_cache.json", variety.FILMS,
                 "editor_lessons.json", inside.MAP, "3d_library/manifest.json", bank_mod.MEMORY, f"agents/chosen/{day}.json"):
        drive.soon("read_json", f"{d['state']}/{name}")
    for folder in (d["music"], d["sfx"], d["models3d"]):
        drive.soon("list_files", folder)
    return drive.later(release.AtOnce(drive, cfg).ready), drive.later(fetch_models, d)


def fetch_models(d: dict) -> tuple[dict[str, str], list[str]]:
    """3D-модели чехла из Plaire／3D (по имени файла: cognac / black) → ({цвет: файл в public}, строки в журнал)."""
    from render3d.pick import pick_models
    models, said = {}, []
    picked = pick_models(drive.list_files(d["models3d"]))         # риг с открытием, если есть (plaire-3d-open-rig.md)
    dst = {col: REMOTION / "public" / "models" / f"{col}.glb" for col in picked}
    for col, f in picked.items():
        drive.soon("download", d["models3d"], f["Name"], dst[col], f.get("Size"), f.get("ID"))
    for col, f in picked.items():
        drive.download(d["models3d"], f["Name"], dst[col], f.get("Size"), f.get("ID"))
        models[col] = f"models/{col}.glb"
        said.append(f"  3D {col}: {f['Name']}")
    return models, said


def agents_fallback(sc: dict, day_scripts: list[dict]) -> dict:
    """Запасные ролики под сценарий агентов: не встал на кадрах/треках — закреплённый формат того же цвета, потом
    ролик дня другого цвета (как у обычного дня, xmas.with_day_alternates). Тень 20.12: не собрались ни сценарий
    агентов, ни коньячный studio3d — запуск кончился без ролика; с этапом 3 это был бы день без ролика."""
    from planner import xmas
    same = [x for x in day_scripts if x.get("color") == sc.get("color")] or list(day_scripts)
    if not same:
        return sc
    return {**sc, "fallback": xmas.with_day_alternates(same[0], day_scripts)}


def run_folder(today, xmas_day, id_days: list, preview: bool) -> str:
    """Папка Done запуска: день по Таллину; праздничный сценарий другой даты и любой предпросмотр — _xmas_TEST.
    19.12 (сквозная проверка): «preview:daily:…» шёл в Done/<сегодня>, и ежедневный запуск этого дня счёл бы, что
    ролик дня уже есть. _xmas_TEST весь код понимает как тест (журнал праздника, пометки, used.json не трогаются)."""
    if preview or (xmas_day and xmas_day != today) or any(d and d != today.isoformat() for d in id_days):
        return "_xmas_TEST"
    return f"{today:%Y-%m-%d}"


def eye_boxes(sg, card_s: float = 0.0, wait_s: float = 0.0) -> tuple:
    """Где чехол по высоте (доли кадра) — под надписью и под карточкой конца, по пути, снятому глазами (qc/seen.span);
    None — не размечено. Главнее замера по цвету: чёрный чехол на чёрной сумке он не видит (IMG_2007, 22.12).
    wait_s — через сколько после склейки входит надпись (развязка — вместе со щелчком)."""
    from qc import seen
    a, b = sg.src_start, sg.src_start + sg.src_dur
    if sg.reverse:                                       # задом наперёд: конец ролика — начало куска
        return seen.span(sg.name, a + card_s, b - wait_s), seen.span(sg.name, a, a + card_s) if card_s else None
    return seen.span(sg.name, a + wait_s, b - card_s), seen.span(sg.name, b - card_s, b) if card_s else None


def text_wait(props: dict, k: int) -> float:
    """Через сколько секунд после склейки входит надпись плана k (0 — сразу или надписи нет)."""
    c = (props.get("clips") or [])[k]
    at = [s["from"] for s in props.get("screens") or [] if s.get("text") and c["from"] <= s["from"] < c["from"] + c["durationInFrames"]]
    return (min(at) - c["from"]) / (props.get("fps") or 30) if at else 0.0


def take_names(ids, shots: list[dict]) -> set[str]:
    """Планы и отрезки из памяти («id дубля#с-по») → имена дублей. По id дубля, а не плана: 22.12 дубли нарезаны заново
    (qc/seen), прежних id планов в базе нет — и дубль из вчерашнего ролика считался бы свежим."""
    name = {s["file"]["id"]: s["file"]["name"] for s in shots}
    return {name[k] for k in (str(x).split("#")[0] for x in ids) if k in name}


def load_shots(index: dict, cfg: dict) -> list[dict]:
    th = thresholds(index)
    excl = set(cfg.get("exclude_sources", {}))
    out = []
    seen_sig = set()
    seen_mod.learn(index)                                 # описания новых дублей (qc/look, 25.12) — рядом с просмотренными глазами
    own = picks_mod.shots(index, cfg)
    picked: dict = {}                                     # кусок, выбранный владельцем, — не вторым планом индекса
    for x in own:
        if not x["file"].get("reverse_of"):
            picked.setdefault(x["file"]["name"], []).append((x["shot"]["start"], x["shot"]["end"]))
    for f in index["files"].values():
        saw = f.get("look") or {}                         # что увидела модель (qc/look): готовый монтаж — не исходник
        if f.get("deleted") or f["name"] in excl or saw.get("skip") or seen_mod.alien(f):
            continue
        sig = (f.get("size"), round((f.get("probe") or {}).get("duration") or 0, 1))
        if f.get("size") and sig in seen_sig:
            continue                                      # тот же файл под другим именем (… 2.MP4)
        seen_sig.add(sig)
        cut_ranges = [*((cfg.get("exclude_ranges") or {}).get(f["name"]) or []), *(saw.get("bad") or [])]
        if scheme_mod.on() or (cfg.get("schemes") or {}).get("enabled"):     # с чего ещё может начаться ролик (planner/scheme)
            out += seen_mod.openings(f, cut_ranges)
        if problem_mod.only(f["name"]):                       # кошелёк без чехла: он только первая секунда (planner/problem)
            continue
        # дубль просмотрен глазами (22.12, qc/seen.json) — планы по действиям вместо кусков равной длины
        mine = seen_mod.cuts(f, lambda b_: sharp_enough(b_, th), cut_ranges)
        if mine is not None:
            out += [x for x in mine if not any(x["shot"]["start"] < b_ and a_ < x["shot"]["end"]
                                               for a_, b_ in picked.get(f["name"], ()))]
            continue
        for s in f["shots"]:
            for a_, b_ in cut_ranges:                     # запрещённый кусок дубля (чужой бренд и т. п.) — обрезаем план
                if s["start"] < b_ and a_ < s["end"]:
                    if s["start"] >= a_:
                        s = None
                        break
                    s = dict(s, end=min(s["end"], a_), dur=round(min(s["end"], a_) - s["start"], 3))
            if s is None or s["dur"] < 1.0:
                continue
            if usable(s, th, cfg) and not any(s["start"] < b_ and a_ < s["end"] for a_, b_ in picked.get(f["name"], ())):
                out.append({"shot": s, "file": f})
    seen_mod.relabel(out)
    # владелец 21.12: кадры, которые он выбрал сам (config.owner_picks) — мимо фильтра качества, ровно его кусок
    return out + own



def render(props: dict, comp: str, out: Path, cfg: dict) -> Path:
    pfile = out.with_suffix(".props.json")
    pfile.write_text(json.dumps(props, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    from render import export
    cmd = ["npx", "remotion", "render", "src/index.ts", comp, str(out), f"--props={pfile}", "--muted",
           *export.remotion_args(cfg), "--log=error"]
    if os.environ.get("REMOTION_BROWSER"):
        cmd.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")
    cmd.append("--timeout=60000")
    try:
        res = subprocess.run(cmd, cwd=REMOTION, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Remotion: рендер не уложился в 15 минут") from e
    if res.returncode != 0:
        raise RuntimeError(f"Remotion: {(res.stderr or res.stdout)[-1500:]}")
    return out


def probe_ok(path: Path, tmpl: str) -> list[str]:
    res = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-print_format", "json",
                          str(path)], capture_output=True, text=True)
    d = json.loads(res.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in d.get("streams", []) if s["codec_type"] == "audio"), None)
    errs = []
    if not v or (int(v["width"]), int(v["height"])) != (1080, 1920):
        errs.append("размер не 1080×1920")
    if not a:
        errs.append("нет аудио")
    dur = float(d.get("format", {}).get("duration", 0))
    lo, hi = DUR_RANGE[tmpl]
    if not lo - 0.3 <= dur <= hi + 0.3:
        errs.append(f"длительность {dur:.1f} с вне {lo}–{hi} с")
    return errs


def audio_ok(path: Path) -> list[str]:
    """fix-01 §8/§9: звук в первые 0.3 с, AAC ≥ 256 кбит/с, 48 кГц."""
    errs = []
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=codec_name,bit_rate,sample_rate", "-of", "json", str(path)],
                         capture_output=True, text=True)
    a = (json.loads(res.stdout or "{}").get("streams") or [{}])[0]
    if a.get("codec_name") != "aac":
        errs.append("аудио не AAC")
    if int(a.get("bit_rate") or 0) < 256000:
        errs.append(f"аудио {int(a.get('bit_rate') or 0) // 1000} кбит/с < 256")
    if int(a.get("sample_rate") or 0) != 48000:
        errs.append("аудио не 48 кГц")
    st = subprocess.run(["ffmpeg", "-v", "info", "-t", "0.3", "-i", str(path), "-vn", "-af", "volumedetect",
                         "-f", "null", "-"], capture_output=True, text=True).stderr
    import re as _re
    m = _re.search(r"max_volume:\s*(-?[\d.]+|-inf)", st)
    if not m or m.group(1) == "-inf" or float(m.group(1)) < -40:
        errs.append("тишина в первые 0.3 с")
    return errs


def ssim_frames(a, b) -> float:
    import cv2
    a, b = (cv2.cvtColor(cv2.resize(f, (270, 480)), cv2.COLOR_BGR2GRAY).astype(float) for f in (a, b))
    c1, c2 = 6.5, 58.5
    ma, mb, va, vb = a.mean(), b.mean(), a.var(), b.var()
    cov = ((a - ma) * (b - mb)).mean()
    return round(((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2)), 3)


def text_tone(g, ink_ok: bool = True) -> dict:
    """Цвет надписи и сила затемнения по фону под ней (g — яркость 0…255 полосы текста в кадре).

    ink — только на светлом спокойном фоне (или светлом почти без тёмных пятен); иначе (или ink_ok=False) белый с тенью, сила тени —
    чтобы яркие места фона (90-й перцентиль) после затемнения были не светлее ~0.42: 16.12 Claude-проверка — белый
    текст на белом столе «бледный, плохо читается» при прежних фиксированных 0.38.
    """
    import numpy as np
    g = np.asarray(g, dtype=float) / 255.0
    lum, detail = float(g.mean()), float(g.std() * 255)
    p90, dark = float(np.percentile(g, 90)), float((g < 0.40).mean())
    mid = float((g < 0.62).mean())                                   # средние тона (листья, тени, предметы)
    calm = detail < 32
    out = {"measured": {"lum": round(lum, 2), "detail": round(detail, 1), "p90": round(p90, 2), "dark": round(dark, 2),
                        "mid": round(mid, 2)}}
    # 16.12 x16b: тёмный текст на листьях растения «плохо читается на пёстром фоне» — прежнее «dark < 0.05» пропускало
    # средние тона; ink на неспокойном фоне — только если под текстом почти всё светлое
    if ink_ok and lum > 0.6 and (calm or (dark < 0.05 and mid < 0.08)):
        out.update(color="ink", scrim=False)
        return out
    need = (1 - 0.42 / p90) / 0.9 if p90 > 0.42 else 0.0          # 0.9 — столько силы доходит до фона у самых букв (Shade.tsx)
    scrim = bool(need > 0.1 or not calm)
    out.update(color="white", scrim=scrim)
    if scrim:
        out["scrimAlpha"] = round(min(max(need, 0.25 if calm else 0.38), 0.62), 2)      # на ровном небе лишняя тень — пятно
    return out


# студия: ровный светлый фон без предметов под надписью. Владелец 31.12 о ролике у ручья: «в лесных кадрах убери черный шрифт,
# используй его только в студии»
STUDIO_WORLDS, STUDIO_STAGES = ("studio_paper", "gloves"), ("desk", "white_table")


def in_studio(p, k: int) -> bool:
    """План k снят в студии (или это 3D-сцена) — чёрная надпись возможна. Улица, лес, машина, сумка, экран — только белая."""
    from agents import scenes
    clips, segs = p.props.get("clips") or [], getattr(p, "segments", None) or []
    if not segs or (0 <= k < len(clips) and clips[k].get("lib3d")):
        return True
    if not 0 <= k < len(segs):
        return False
    return str(segs[k].shot_id).startswith("lib3d:") or (getattr(segs[k], "world", "") or "") in STUDIO_WORLDS \
        or scenes.stage(segs[k].name).get("id") in STUDIO_STAGES


def rows_tone(rows: list, ink_ok: bool = True) -> dict:
    """Тон надписи из нескольких строк — по худшей строке. Прогон 22.12: у «Now you see / condoms.» мерили только
    первую строку (тёмные деревья), а вторая легла на светлый песок без затемнения — слово терялось."""
    tones = [text_tone(g, ink_ok) for g in rows]
    if len(tones) == 1 or all(t["color"] == "ink" for t in tones):
        return tones[0]
    return max((text_tone(g, ink_ok=False) for g in rows), key=lambda t: t.get("scrimAlpha", 0.0))


GLOW_LUM, GLOW_DARK, GLOW_WORD = 0.52, 0.22, 0.45      # фон под словами светлый; тёмного под всеми и под одним — не больше


def glow_tone(words: list) -> dict | None:
    """Светлая сцена, а под строкой — предметы (проба 23.12: хук над часами и флаконом стал белым, и на светлой стене
    под ним легла тёмная полоса на весь кадр). Здесь надпись остаётся тёмной, а от предметов её отделяет мягкий ореол
    цвета самой стены: на стене его не видно. words — пиксели BGR под каждым словом. None — сцена не светлая."""
    import numpy as np
    px = [np.asarray(w, dtype=float).reshape(-1, 3) for w in words if np.asarray(w).size]
    if not px:
        return None
    lum = [w @ np.array([0.114, 0.587, 0.299]) / 255 for w in px]
    every = np.concatenate(lum)
    dark, worst = float((every < 0.35).mean()), max(float((v < 0.35).mean()) for v in lum)
    if every.mean() < GLOW_LUM or dark > GLOW_DARK or worst > GLOW_WORD:
        return None
    lit = every >= max(0.55, float(np.median(every)))
    # 27.12: оранжевая стена за монитором — светлее 0,55 ни точки; белый запасной ореол светился вокруг букв наклейкой
    wall = np.median(np.concatenate(px)[lit if lit.any() else every >= np.median(every)], axis=0)
    mid = float((every < 0.62).mean())
    return {"color": "ink", "scrim": False, "glow": [*(int(round(v)) for v in wall[::-1]), round(min(0.9, 0.5 + mid), 2)],
            "measured": {"lum": round(float(every.mean()), 2), "dark": round(dark, 2), "mid": round(mid, 2)}}


# контраст цветного слова с фоном (cognac на золотом флаконе — 3,5: ролик 23.12, слово терялось; tan на песке — 2,0: превью
# 2.01, «talk.» рядом с белыми словами бледное); какой доле фона можно быть ниже
ACCENT_MIN, ACCENT_LOST = {"tan": 2.5, "cognac": 4.0}, 0.15


def accent_lost(px, alpha: float, color: str = "tan", glow=None) -> float:
    """Доля фона, на которой слово цвета акцента (palette.tan — на белой надписи, cognac — на тёмной) сливается с картинкой.
    px — пиксели BGR под словом; alpha — сила мягкой тени вокруг букв (Shade.tsx: у букв от неё остаётся 0,9); glow — ореол
    [r, g, b, сила], как у надписи."""
    import numpy as np
    def lum(v):
        v = np.where(v > 0.04045, ((v + 0.055) / 1.055) ** 2.4, v / 12.92)
        return v @ np.array([0.0722, 0.7152, 0.2126])
    px = np.asarray(px, dtype=float) / 255.0
    if glow:                                                # у самой буквы ореол светлит фон примерно наполовину — до цвета стены
        px = px + (np.array(glow[2::-1]) / 255 - px).clip(0) * 0.5 * glow[3]
    bg = lum(px * (1 - 0.9 * alpha))
    tan = json.loads((ROOT / "brand.json").read_text())["palette"][color]
    tan = float(lum(np.array([int(tan[i:i + 2], 16) / 255 for i in (5, 3, 1)])))
    c = (np.maximum(bg, tan) + 0.05) / (np.minimum(bg, tan) + 0.05)
    return float((c < ACCENT_MIN[color]).mean())


LOGO_MIN = 3.0                          # контраст крупного логотипа с фоном (WCAG, крупный текст); меньше — нужна тень


def logo_contrast(g) -> dict:
    """Контраст тёмного и белого логотипа с фоном g (яркость 0…255) в самом невыгодном месте: 3 % фона может быть хуже."""
    import numpy as np
    v = np.asarray(g, dtype=float) / 255.0
    v = np.where(v > 0.04045, ((v + 0.055) / 1.055) ** 2.4, v / 12.92)
    return {"ink": float((np.percentile(v, 3) + 0.05) / 0.056), "white": float(1.05 / (np.percentile(v, 97) + 0.05))}


def card_tone(props: dict, read, ink_ok: bool = True) -> str | None:
    """Цвет логотипа и сайта на карточке конца. На светлом ровном фоне (студия) — тёмные и без затемнения: белый
    логотип требовал серой тени на полкадра, светлый фон от неё грязнел (проба 22.12). Иначе — белые с тенью, как было.
    Сцена Blender: тот цвет, который виднее в худшем месте, и без тени, если контраста хватает, — от тени тускнела вся
    светлая сцена (ролик 23.12, круглый стол).
    Смотрим полосу под логотипом, его подписью, кнопкой и сайтом в трёх кадрах; выше края съехавшей картинки — поле цвета её верхних строк.
    read(клип, кадр) → кадр BGR. ink_ok=False — план не студийный: логотип белый. → "ink" / "white" или None (карточки нет)."""
    import cv2
    ef, clips = props.get("endFrame") or {}, props.get("clips") or []
    if not ef.get("card") or not clips or not clips[-1].get("src"):
        return None
    c, fps, size = clips[-1], props.get("fps") or 30, ef.get("size") or 1.0
    w = ((500 if ef.get("cta") else 520) if ef.get("logo") else 440) * size                            # размеры — как в EndFrame.tsx
    h = w * (ef.get("logoAspect") or 0.2513) if ef.get("logo") else w * 100 / 488.55
    rows = (64 if ef.get("what") else 0) + (164 if ef.get("cta") else 88)                              # что это, кнопка, сайт
    y0, y1 = (ef.get("top") or 300) - 12, (ef.get("top") or 300) + h + rows * size
    f0, last = ef["from"] - c["from"], c["durationInFrames"] - 1
    s0, s1 = c.get("pushIn") or [1.0, 1.0]
    off = float(c.get("offsetY") or 0) + float((c.get("slide") or {}).get("px") or 0)
    ink, shade, worst = True, False, {"ink": 99.0, "white": 99.0}
    for f in {min(max(0, f_), last) for f_ in (f0 + round(0.4 * fps), f0 + ef["durationInFrames"] // 2, last - 1)}:
        k = s0 + (s1 - s0) * f / max(1, c["durationInFrames"])
        a, b = (960 + (y - 960 - off) / k for y in (y0, y1))
        x0, x1 = (int(540 + d * (w / 2 + 20) / k) for d in (-1, 1))
        fr = read(c, f)
        g = cv2.cvtColor(fr[max(0, int(a)):max(16, int(b)), x0:x1], cv2.COLOR_BGR2GRAY)
        tone = text_tone(g, ink_ok)
        ink, shade = ink and tone["color"] == "ink", shade or bool(tone.get("scrim"))
        worst = {k_: min(v, worst[k_]) for k_, v in logo_contrast(g).items()}
    best = max(worst, key=worst.get) if ink_ok else "white"
    if ink or ef.get("fixed") and best == "ink" and worst[best] >= LOGO_MIN:
        ef.update(color="ink", scrim=False)
        ef.pop("deep", None)
        return "ink"
    if ef.get("fixed"):
        ef.update(color="white", scrim=shade and not (best == "white" and worst[best] >= LOGO_MIN))
    return "white"


def push_scale(clip: dict, f: int) -> float:
    s0, s1 = clip.get("pushIn") or [1.0, 1.0]
    return s0 + (s1 - s0) * max(0, min(1, f / max(1, clip["durationInFrames"])))


def text_colors(p, read=None) -> None:
    """Цвет текста — по кадру, который реально будет под текстом (после кадрирования и стабилизации):
    ink только в студии (in_studio) на светлом спокойном фоне, иначе белый с тенью (fix-01 §3, fix-03; владелец 31.12)."""
    import cv2
    from agents.beats import screen_rows
    read = read or (lambda c, f: pose3d.read_frame(REMOTION / "public" / c["src"], f))
    from planner.motion import drop, dur_frames
    apple3d = {l["from"] for l in p.props.get("threeD") or [] if l.get("type") in ("hero_reveal", "light_line")}
    size_ids = {c_["shot"] for c_ in getattr(p, "cast", None) or [] if c_.get("size")}
    for sc in p.props["screens"]:
        if sc.get("three") or sc["from"] in apple3d:
            continue                                 # под текстом 3D на светлом фоне — цвет задал план
        mid = sc["from"] + sc["durationInFrames"] // 2
        clip = next((c for c in reversed(p.props["clips"]) if c["from"] <= mid < c["from"] + c["durationInFrames"]
                     and c.get("src")), None)
        if not clip:
            continue
        top = int(sc.get("top") or 300)
        block = 200 if sc.get("eyebrow") else 140
        step = {"L1": round(104 * (sc.get("size") or 92) / 92), "L3": 84}.get(sc.get("layout") or "L1")      # высота строки — как в MotionText
        words = screen_rows(sc["text"], sc.get("layout") or "L1", sc.get("size")) if step and not sc.get("eyebrow") else []
        bands, spots, frs = [], [], []
        # надпись стоит, а чехол и руки под ней ходят: у истории смотрим её начало, середину и конец
        when = (0.12, 0.5, 0.88) if told(p) and sc.get("motion") else (0.5,)
        if clip.get("under"):                        # прочитанную надпись закроет чехол: дальше фон под ней не важен
            seen_ = min(1.0, (clip["from"] + clip["under"] - sc["from"]) / max(1, sc["durationInFrames"]))
            when = tuple(w * seen_ for w in when)
        for part in when:
            f_ = min(max(0, sc["from"] + int(sc["durationInFrames"] * part) - clip["from"]), clip["durationInFrames"] - 1)
            try:
                frs.append((read(clip, f_), push_scale(clip, f_), clip))
            except Exception:                        # noqa: BLE001
                continue
        op = getattr(p, "opener", None) or {}
        if op.get("src") and sc is p.props["screens"][0]:    # тот же вопрос стоит и над кошельком, пока чехла ещё нет (planner/problem)
            before = problem_mod.clip(p)
            try:
                frs += [(read(before, f_), push_scale(before, f_), before) for f_ in (0, before["durationInFrames"] - 1)]
            except Exception:                        # noqa: BLE001
                pass

        def under(ya, yb, xa=120, xb=960, i=-1):
            """Кусок кадра под местом на экране (px экрана) — с учётом наезда и сдвига плана."""
            fr, sc_, c_ = frs[i if i >= 0 else len(frs) // 2]
            a, b = (960 + (y - 960 - drop(c_, sc_)) / sc_ for y in (ya, yb))
            return fr[int(max(0, a)):int(min(1920, b)), int(540 + (xa - 540) / sc_):int(540 + (xb - 540) / sc_)]

        for i in range(len(frs)):
            bands += [under(top + k * step, top + k * step + block, i=i) for k in range(len(words))] \
                or [under(top, top + block, i=i)]
            spots += [under(top + k * step + 12, top + k * step + 96, 120 + x_, 120 + x_ + w_, i=i)
                      for k, row in enumerate(words) for _, x_, w_ in row]
        bands = [b for b in bands if b.shape[0] >= 10]
        k_ = p.props["clips"].index(clip)
        dark_ = in_studio(p, k_) and not op                  # над кошельком вопрос белый — и дальше весь ролик так же
        if not bands:
            if not dark_:
                sc.update(color="white", scrim=True)
            continue
        for key in ("scrimAlpha", "glow"):
            sc.pop(key, None)
        sc.update(rows_tone([cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(float) for b in bands], dark_))
        if dark_ and sc["color"] == "white" and sc.get("scrim") and sc.get("motion") and (sc.get("layout") or "L1") == "L1":
            sc.update(glow_tone(spots) or {})
            if sc.get("glow"):
                sc.pop("scrimAlpha", None)
        # план масштаба владельца (IMG_1951): над чехлами растение и предметы — места без пестроты в безопасной
        # зоне нет; ролик x21a: «растение перекрывает текст, читаемость падает» → тёмная подложка под надписью
        if sc.get("layout", "L1") == "L1" and sc.get("scrim") and k_ < len(p.segments) \
                and p.segments[k_].shot_id in size_ids:
            if getattr(p, "block2", False):
                # Блок 2: без тёмных плашек («дёшево») — самый плотный мягкий градиент под белым текстом
                sc.update(color="white", scrim=True, scrimAlpha=0.62)
            else:
                sc.update(box=True, color="white", scrim=False)
                sc.pop("scrimAlpha", None)
        acc = (sc.get("motion") or {}).get("accent") or {}
        flat = [(w, k) for k, row in enumerate(words) for w in row]
        if acc.get("preset") == "color_sweep" and acc.get("word", 99) < len(flat):
            lost = 0.0
            for n_ in (acc["word"], *([acc["pair"]] if acc.get("pair", 99) < len(flat) else [])):       # «condom case» — оба слова
                (_, x_, w_), k = flat[n_]
                if sc.get("layout") == "L3":           # строки по центру
                    x_ += (840 - words[k][-1][1] - words[k][-1][2]) / 2
                lost = max(lost, *(accent_lost(under(top + k * step + 12, top + k * step + 96, 120 + x_, 120 + x_ + w_, i=i),
                                               (sc.get("scrimAlpha") or 0.38) if sc.get("scrim") else 0.0,
                                               "cognac" if sc["color"] == "ink" else "tan", sc.get("glow")) for i in range(len(frs))))
            if lost > ACCENT_LOST:
                # цвет акцента сливается с фоном — слово остаётся как все, под ним чертится линия (та же система)
                acc.update(preset="underline_draw",
                           land=acc["start"] + dur_frames("underline_draw", p.props.get("fps", 30)))
                print(f"  акцент «{flat[acc['word']][0][0]}»: на {lost:.0%} фона цвет теряется — слово без цвета, с линией",
                      flush=True)


def text_timeline(props: dict, gaps: bool = True) -> list[str]:
    """fix-01 §9: нет интервалов > 1.5 с без текста; нет «хвостов» (текст пропал раньше конца плана).
    gaps=False — Блок 2 (2–3 надписи на ролик): планы без текста задуманы, проверяются только «хвосты»."""
    fps = props["fps"]
    if props["template"] == "p_macro":
        return []
    covered = set()
    for sc in props["screens"]:
        covered |= set(range(sc["from"], sc["from"] + sc["durationInFrames"]))
    end = props.get("endFrame")
    if end:
        covered |= set(range(end["from"], end["from"] + end["durationInFrames"]))
    for l in props.get("threeD") or []:
        if l.get("labels"):                               # подписи выносок на 3D-сцене — тоже текст
            covered |= set(range(l["from"], l["from"] + l["durationInFrames"]))
    errs, run, worst = [], 0, 0
    for f in range(props["durationInFrames"]):
        run = 0 if f in covered else run + 1
        worst = max(worst, run)
    if gaps and worst > 1.5 * fps:
        errs.append(f"{worst / fps:.1f} с без текста (больше 1.5 с)")
    bounds = {c["from"] for c in props["clips"]} | {c["from"] + c["durationInFrames"] for c in props["clips"]}
    for l in props.get("threeD") or []:
        bounds |= {l["from"], l["from"] + l["durationInFrames"]}
    for sc in props["screens"]:
        e = sc["from"] + sc["durationInFrames"]
        # надпись тёмной вставки гаснет за 4 кадра до вспышки склейки (hybrid._end_early) — это не ошибка
        tol = 6 if any(abs(e - fl["at"]) <= 6 for fl in props.get("flashes") or []) else 3
        if e < props["durationInFrames"] - 1 and min(abs(e - b) for b in bounds) > tol and e not in covered:
            errs.append(f"«{sc['text']}» исчезает раньше конца плана")
    return errs


def _frames(video: Path, idxs: list[int]):
    import cv2

    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    out = []
    for i in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, i if i >= 0 else n + i)))
        ok, f = cap.read()
        if ok:
            out.append(f)
    cap.release()
    return out, n


def tail_black(video: Path) -> list[str]:
    """Нет чёрных кадров в последние 0.5 с (fix-03)."""
    fr, n = _frames(video, list(range(-15, 0)))
    dark = [f for f in fr if f.mean() < 12]
    return ["чёрные кадры в конце"] if dark else []


def edge_bands(video: Path, fps: int = 30, skip: list[tuple[float, float]] | None = None) -> list[str]:
    """Нет чёрных полос ни у одного края — даже в одну точку: каждый кадр, все четыре стороны. Полоса — ровные чёрные линии от
    самого края, за которыми сразу светлая картинка (сдвинутый план открывает чёрное; проба 27.12 — 12 точек под концовкой);
    тень или чёрная кожа у края темнеет постепенно. skip — отрезки (с), где чёрное поле задумано: тёмные 3D-вставки гибрида."""
    import cv2

    cap, k, bad = cv2.VideoCapture(str(video)), -1, []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        k += 1
        t = k / fps
        if any(a - 0.1 <= t <= b + 0.1 for a, b in (skip or [])):
            continue
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        for side in (g, g[::-1], g.T, g.T[::-1]):
            n = 0
            while n < len(side) // 4 and side[n].max() < 16 and side[n].std() < 3:
                n += 1
            if n and side[n + 1: n + 4].mean() > 35:
                bad.append(round(t, 1))
                break
    cap.release()
    return [f"чёрная полоса у края кадра на {', '.join(map(str, sorted(set(bad))[:5]))} с"] if bad else []


def loop_ssim(video: Path) -> float:
    """SSIM первого и последнего кадра (без зоны текста), для лупа ≥ 0.85."""
    import cv2

    fr, n = _frames(video, [0, -1])
    if len(fr) < 2:
        return 0.0
    a, b = (cv2.cvtColor(cv2.resize(f, (270, 480)), cv2.COLOR_BGR2GRAY).astype(float)[200:] for f in fr)
    c1, c2 = 6.5, 58.5
    ma, mb, va, vb = a.mean(), b.mean(), a.var(), b.var()
    cov = ((a - ma) * (b - mb)).mean()
    return round(((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2)), 3)


def contact(video: Path, out: Path, n: int = 9, screens: list | None = None) -> Path:
    """3×3 кадров ролика (для проверки глазами; в Done не кладётся). Кадр, попавший в первые 0.4 с
    появления текста (анимация), сдвигается туда, где текст уже стоит, — проверяется готовый кадр."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    tiles = []
    for i in range(n):
        f = int(i * (total - 1) / (n - 1))
        for sc in screens or []:
            if sc.get("animateIn") and sc["from"] <= f < sc["from"] + 18 < sc["from"] + sc["durationInFrames"]:
                f = sc["from"] + 18
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, fr = cap.read()
        if ok:
            tiles.append(cv2.resize(fr, (360, 640)))
    cap.release()
    rows = [np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles) - len(tiles) % 3, 3)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return out


PROOF_NOTE = ("The first shot is the mandatory proof shot (the case opens and the condoms inside are visible in the "
              "first 3 s). It may come from another location than the rest: that single change of place after the "
              "first shot is intentional (the owner allows mixing street and studio footage) — do not fail "
              "one_location or shots_feel_continuous for it.")


CARD_NOTE = ("The last ~1.5-2.4 s is the brand end card on purpose: the PLAIRE logo, a \"Link in bio\" button and plaire.eu fade in "
             "over the last shot (on dark footage with a soft dark gradient at the top); the case stays visible below. The owner "
             "asked for this call to action. The loop back to the first shot was removed on purpose (the owner disliked the start "
             "repeating at the end).")
PRICE_NOTE = ("The end card also gives the price and the shipping ({cost}, {ship}): both are true and approved by the owner. They are the only "
              "numbers allowed on screen.")


def has_card(p) -> bool:
    """Карточка конца (script_video.card_units) в плане."""
    return bool(((getattr(p, "props", None) or {}).get("endFrame") or {}).get("card"))


def proof_jump(p) -> bool:
    """Хук-доказательство из другого места, чем остальные планы ролика (Блок 1): другой мир или другой дубль
    (тест 21.12: IMG_2007 и IMG_1955 — один мир по разметке, но комната другая — режиссёр ❌ one_location)."""
    sh = [x for x in (getattr(p, "shots", None) or []) if x.get("role") != "loop"]
    return (getattr(p, "script", None) or {}).get("proof") == "hook" and len(sh) > 1 \
        and (sh[0].get("world") != (getattr(p, "checks", None) or {}).get("world")
             or sh[0].get("file") != sh[1].get("file"))


PLACE_NOTE = ("One shot comes from another place on purpose: the owner mixes street and studio footage of the same "
              "case, and only that take shows the action the beat needs. Do not fail one_location or "
              "shots_feel_continuous for it.")


def shots_line(shots: list[dict]) -> str:
    """Планы ролика одной строкой для отчёта; у 3D-сцены рук нет (репетиция 22.12: отчёт падал на hands = None)."""
    return " → ".join(f"{x['role']} ({x.get('world')}, {x.get('color')}"
                      + (f", руки {x['hands']}" if (x.get("hands") or "none") != "none" else "") + ")" for x in shots)


def guest_shot(p) -> bool:
    """В ролике есть план из другого места — в мире сценария нужного действия нет (agents/caster: guest)."""
    return any(x.get("guest") and not str(x.get("shot")).startswith("lib3d:") for x in (getattr(p, "shots", None) or []))


def cut_scene(p) -> bool:
    """В ролике есть 3D-перебивка (planner/cutaway) — сцена Blender между двумя реальными планами."""
    return any(c.get("cutaway") for c in (getattr(p, "props", None) or {}).get("clips") or [])


def told(p) -> bool:
    """Ролик собран одной историей (planner/story): дубль по порядку действия, в конце — упаковка."""
    return bool((getattr(p, "script", None) or {}).get("story"))


def tune_rules(p) -> dict:
    """Правила темпа под характер музыки (audio/pace), с которыми собран ролик; пусто — как всегда."""
    return (getattr(p, "tuned", None) or {}).get("rules") or {}


def moves_place(p) -> bool:
    """Смена места в ролике задумана — «одно место» и «планы продолжают друг друга» не требуем."""
    return told(p) or proof_jump(p) or guest_shot(p) or cut_scene(p)


def shot_notes(p) -> list[str]:
    """Что в ролике задумано — режиссёру и простой проверке: смены места, 3D, карточка конца, мало надписей."""
    if told(p):
        act = next((str(c.get("lib3d")) for c in p.props.get("clips") or [] if c.get("act")), None)
        out = [story_mod.act_note(act.rsplit("_", 1)[0] if act else None, getattr(p, "script", None))]
    else:
        out = [n for ok, n in ((proof_jump(p), PROOF_NOTE), (guest_shot(p), PLACE_NOTE), (cut_scene(p), cutaway_mod.NOTE)) if ok]
    if tr3d_mod.busy(p.props):
        out.append(tr3d_mod.NOTE)
    if has_card(p):
        out.append(CARD_NOTE)
        ef = p.props["endFrame"]
        if ef.get("cost"):
            out.append(PRICE_NOTE.format(cost=ef["cost"], ship=ef.get("ship")))
    if getattr(p, "block2", False):
        out.append(block2_mod.TEXT_NOTE)
    return out


def no_publish_text(r: dict) -> str:
    """qc.txt ролика «не публиковать» (Блок 1, 21.12): по-русски, без id файлов Диска — только причины."""
    lines = ["НЕ ПУБЛИКОВАТЬ — ролик не прошёл проверку качества.", ""]
    lines += [f"- {w}" for w in r.get("no_publish") or []]
    iss = r.get("no_publish_issues") or []
    if iss:
        lines += ["", "Замечания режиссёра:"] + [f"- {x}" for x in iss]
    return "\n".join(lines) + "\n"


def out_of_time(elapsed_s: float, budget_s: float, hard_s: float, director_redo: bool) -> bool:
    """Время на попытки вышло? Пересборка по правкам режиссёра — единственная, что чинит ролик по его замечаниям;
    её не отменяет обычный бюджет (он считается с начала запуска и съедается зависанием Диска и подбором музыки:
    21.12 x21a — режиссёр дал правки, «время на попытки вышло (40 мин)», ролик ушёл в Done с ❌), только жёсткий
    предел, после которого job (110 мин) не успел бы выгрузить ролик."""
    if elapsed_s <= budget_s:
        return False
    return not (director_redo and elapsed_s <= hard_s)


def crash_note(ex: BaseException) -> str:
    """Что и где упало — в лог: «leather.py:345 KeyError: 'pre'». Id файлов Диска из текста вырезаны: лог публичный."""
    tb = ex.__traceback__
    while tb is not None and tb.tb_next is not None:
        tb = tb.tb_next
    where = f"{Path(tb.tb_frame.f_code.co_filename).name}:{tb.tb_lineno} " if tb else ""
    last = (re.sub(r"\x1b\[[0-9;]*m", "", str(ex)).strip().splitlines() or [""])[-1]
    return f"{where}{type(ex).__name__}: " + re.sub(r"[\w-]{25,}", "…", last)[:300]


def after_crash(sc: dict, n: int) -> dict:
    """Сборка упала n-й раз → что пробовать дальше. Повтор с тем же самым падает там же (24.12: пролёт cut_float уронил бы
    все три попытки, и день остался бы без ролика): сначала тот же ролик без 3D-перехода, потом — запасной сценарий дня."""
    if n >= 2 and sc.get("fallback"):
        return sc["fallback"]
    return {**problem_mod.bare(sc), "tr3d_off": "сборка с ним упала"}


def mark_expired(xmas, today: dt.date, cutoff, promo: bool) -> list[str]:
    """Праздники 2.2/2.3: манифесты дней сезона до сегодня; что уже вышло — по `_publish/done` (только чтение)."""
    cfg = json.loads((ROOT / "config.json").read_text())
    st, done = cfg["drive"]["state"], cfg["drive"]["done"]
    try:
        pub_ids = {f["Name"][:-5] for f in drive.list_files("_publish/done", missing_ok=True) if f["Name"].endswith(".json")}
    except Exception:                                    # noqa: BLE001 — нет папки публикаций: ничего ещё не вышло
        pub_ids = set()
    marked: list[str] = []
    for f in drive.list_files(f"{st}/manifests"):
        name = f["Name"]
        if not (name.endswith(".json") and name[:10] < f"{today:%Y-%m-%d}" and name[:10] >= "2026-12-15"):
            continue
        man = drive.read_json(f"{st}/manifests/{name}", {})
        if not any(it.get("season") for it in man.get("items") or []):
            continue
        dirs = []
        for at_ in shelf.places(name[:10]):              # вышедший ролик ночью переезжает в «Опубликовано» (planner/posted)
            try:
                dirs += json.loads(drive._run("lsjson", f"{drive.REMOTE}{done}/{at_}", "--dirs-only", missing_ok=True) or "[]")
            except Exception:                            # noqa: BLE001 — манифест теста (_xmas_TEST): папки дня нет
                continue
        posted = set()
        for d in dirs:
            if d["ID"] in pub_ids:
                j = drive.read_json(f"_publish/done/{d['ID']}.json", {})
                if any((r or {}).get("ok") for r in (j.get("results") or {}).values()):
                    posted.add(f"{name[:10]}/{d['Name']}")
        got = xmas.expire_marks(man, posted, today, cutoff, promo)
        if got:
            drive.write_json(f"{st}/manifests/{name}", man)
            marked += got
    if marked:
        print("  срок текста прошёл, не опубликованы: " + ", ".join(marked), flush=True)
    return marked


def quality_line(q: dict) -> str:
    """Строка отчёта: мастер-экспорт, VMAF, битрейт; сколько планов стабилизировано и очищено от шума."""
    cl = q.get("clips") or []
    parts = []
    if q.get("master"):
        parts.append(f"x264 crf {q['crf']}, {q['metric']} {q['score']}, {q['bitrate_kbps']} кбит/с, {q['size_mb']} МБ, "
                     f"цвет {q.get('color')}" + (f" (из {q['converted_from']})" if q.get("converted_from") else ""))
    elif q.get("master_error"):
        parts.append(f"мастер-экспорт не вышел: {q['master_error'][:80]}")
    st = [c for c in cl if c.get("stabilized")]
    parts.append(f"стабилизировано {len(st)} из {len(cl)}" + (" (кроп " + ", ".join(f"{c.get('crop', 0):.1%}" for c in st) + ")"
                                                              if st else ""))
    rej = [c.get("why") for c in cl if c.get("why")]
    if rej:
        parts.append("без стабилизации: " + "; ".join(rej))
    dn = [c for c in cl if c.get("denoised")]
    parts.append(f"шумоподавление {len(dn)}" + (" (ΔE " + ", ".join(str(c.get("de")) for c in dn) + ")" if dn else ""))
    nz = [c.get("noise") for c in cl if c.get("noise") is not None]
    if nz:
        parts.append("шум планов " + ", ".join(str(x) for x in nz))
    return "; ".join(parts)


def front_matte(p, public: Path, fetch, lib=None) -> None:
    """Надпись за чехлом: где её пустил planner/lines (front), руки и чехол плана ложатся поверх букв (render/front). Вырезано
    заранее, маски на Диске — fetch(файл) → путь, у 3D-сцены — рядом с клипом библиотеки, lib(файл) → путь. Не вышло —
    надпись остаётся поверх чехла и гаснет до него, ролик собирается дальше."""
    t0, got, fps = time.time(), [], p.props.get("fps", 30)
    for k, c in enumerate(p.props.get("clips") or []):
        if not c.pop("front", None):
            continue
        sg, rel = p.segments[k], c["src"].rsplit(".", 1)[0].replace("clips/c", "clips/m") + ".webm"
        try:
            r = front_mod.make3d(public / c["src"], public / rel, lib(c["mask"]), media.first_frame(sg.src_start, fps), fps) if c.get("mask") else \
                front_mod.make(public / c["src"], public / rel, sg.name, sg.src_start, fps, fetch, float(getattr(sg, "slow", None) or 1.0))
        except Exception as e:                           # noqa: BLE001 — маски нет на Диске, клип не читается
            r = {"ok": False, "why": str(e)[:160]}
        if r["ok"]:
            c["matte"] = rel
        else:
            lines_mod.apart(p.props, k)
        got.append(r["ok"])
        print(f"    надпись за чехлом {c['src']}: " + (f"готово, расхождение {r['fit']}, мигание {r.get('blink', 0):.2%}, {r['time_s']} с" if r["ok"] else f"нет — {r['why']}"),
              flush=True)
    if got:
        p.text_behind = {"applied": any(got), "story": True, "clips": sum(got), "time_s": round(time.time() - t0, 1),
                         **({} if any(got) else {"why": "маски не подошли"})}


def quality_c_line(q: dict, cover: dict, skip: str | None = None) -> str:
    """Строка отчёта этапа C: «текст за чехлом» (SAM 2.1), апскейл обложки (Real-ESRGAN), проверка маски BiRefNet."""
    tb = q.get("text_behind")
    parts = [f"надпись за чехлом: да (планов {tb['clips']}, {tb['time_s']} с)" if tb and tb.get("applied") and tb.get("story") else
             ("текст за чехлом: да (IoU ≥ " + str(tb.get("iou_min")) + f", за чехлом до {tb.get('cover') or 0:.0%} строки, "
              f"{tb.get('time_s')} с)") if tb and tb.get("applied") else
             f"текст за чехлом: нет ({tb.get('why')})" if tb else
             f"текст за чехлом: нет ({skip})" if skip else "текст за чехлом: не в этом ролике"]
    if cover.get("status") == "ok":
        parts.append("обложка: " + (cover.get("upscaler_note") or (f"апскейл {cover.get('upscale')}× lanczos"
                                                                    if cover.get("upscaler") else "без апскейла")))
        if cover.get("mask_check") and cover["mask_check"] != "ok":
            parts.append(f"маска обложки: {cover['mask_check']}")
    return "; ".join(parts)


class _Heartbeat:
    """Сторож: если сборка молчит 10 мин, в лог пишется, где она стоит (стек всех потоков).
    16.12 ролик завис после рендера на 75 мин без единой строки — так причина будет видна."""

    def __init__(self, stream, idle_s: int = 600):
        self._s, self._idle = stream, idle_s
        self._arm()

    def _arm(self):
        try:
            faulthandler.dump_traceback_later(self._idle, repeat=True, file=sys.__stderr__)
        except Exception:                                # noqa: BLE001 — сторож не должен ронять сборку
            pass

    def write(self, x):
        self._arm()
        return self._s.write(x)

    def __getattr__(self, k):
        return getattr(self._s, k)


def main(argv=None) -> int:
    if not isinstance(sys.stdout, _Heartbeat):
        sys.stdout = _Heartbeat(sys.stdout)
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="test", choices=["test", "daily"])
    ap.add_argument("--force", action="store_true", help="daily: пересобрать, даже если ролики дня уже есть")
    ap.add_argument("--preview", action="store_true",
                    help="предпросмотр (владелец 18.12 «чтобы завтра вышел очень хороший ролик»): ролик в Done, но "
                         "used.json и журнал праздника не трогаем — завтрашний выбор кадров, сцены и приёма тот же")
    ap.add_argument("--no-vision", action="store_true", help="без проверки Claude (тесты не тратят кредит)")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--quality-compare", action="store_true",
                    help="движки качества: тот же монтаж ещё и старым путём → work/q_compare_*.jpg (только тест)")
    ap.add_argument("--local", type=Path)
    ap.add_argument("--hdr-compare", action="store_true")
    ap.add_argument("--force3d", default="", help="3D-планы через запятую для теста этапа: s_two_colours,s_profile")
    ap.add_argument("--motion", action="store_true",
                    help="Apple motion (docs/apple-motion.md) в роликах по сценарию — тест до «ок» владельца")
    ap.add_argument("--to-drive", action="store_true",
                    help="тест Apple motion: всё равно положить ролики в Done (владелец попросил)")
    ap.add_argument("--scripts", help="агенты, этап 2: JSON со сценариями (файл или файл:id1,id2)")
    ap.add_argument("--only", default="all", choices=["all", "premium", "promote"],
                    help="собрать только один ролик (тест этапа 3D)")
    ap.add_argument("--director", action="store_true",
                    help="ИИ-агенты (задание 17.12): режиссёр-контролёр вместо простой проверки Claude (≤ 2 вызова на ролик)")
    args = ap.parse_args(argv)
    # «preview:xmas:2026-12-19:x19a» — предпросмотр из формы workflow (полей ввода у формы больше нет)
    args.scripts, pv_ = split_preview(args.scripts)
    args.preview = args.preview or pv_

    cfg = json.loads((ROOT / "config.json").read_text())
    texts = json.loads((ROOT / "texts.json").read_text())["items"]
    dcfg = cfg["drive"]
    seed = args.seed if args.seed is not None else int(time.time()) % 100000
    rng = random.Random(seed)
    now = tallinn_now()
    daily = args.mode == "daily"
    # владелец 02.12: «убери, что это ТЕСТ, мы уже запустились» — любой запуск кладёт ролики в Done/<дата>/;
    # ручной запуск в тот же день продолжает нумерацию роликов (ничего не перезаписывает)
    folder = f"{now:%Y-%m-%d}"
    # праздники (docs/xmas-2026.md): «--scripts xmas:2026-12-15[:x15a]» — тест другой даты в Done/_xmas_TEST
    xmas_arg = str(args.scripts or "").split(":") if str(args.scripts or "").startswith("xmas") else None
    xmas_day = dt.date.fromisoformat(xmas_arg[1]) if xmas_arg and len(xmas_arg) > 1 and xmas_arg[1] else None
    # «xmas:2026-12-15:x15b,x16a» — сценарии разных дней в одном запуске (подбор кадров не повторяет дубли
    # между роликами запуска); любой сценарий не сегодняшнего дня — тест в Done/_xmas_TEST
    xmas_ids = [x for x in (xmas_arg[2].split(",") if xmas_arg and len(xmas_arg) > 2 else []) if x]
    from planner import xmas as xmas_plan_
    xmas_id_days = {v_["id"]: d_["date"] for d_ in xmas_plan_.load_plan()["days"] for v_ in d_["videos"]} if xmas_ids else {}
    # предпросмотр: тест праздничного сценария будущего дня — ролик этого дня ещё соберёт ежедневный запуск;
    # запись теста в used.json увела бы его на другие кадры, сцену и приём середины (владелец 18.12)
    future_ = [dt.date.fromisoformat(xmas_id_days[x]) for x in xmas_ids if x in xmas_id_days] or \
        ([xmas_day] if xmas_day else [])
    # 18.12: проверка по дате Таллина — сборки после полуночи стали «роликом дня» (Done/2026-12-19/1, 2):
    # явный предпросмотр (preview:…) всегда в тест, по какой бы дате ни шёл запуск
    preview = is_preview(args.preview, future_, now.date())
    folder = run_folder(now.date(), xmas_day, [xmas_id_days.get(x) for x in xmas_ids], preview)
    # ИИ-агенты (задание 17.12): «--scripts agents:2026-12-18» — ролик по сценарию агентов (chosen/<дата>.json);
    # пока агенты не включены владельцем (этапы 1–2) — тест в Done/_agents_TEST, не в папку дня
    agents_cfg = cfg.get("agents") or {}
    agents_src = agents_source(args.scripts)
    agents_arg = agents_src == "day"
    trial = trial_mod.parse(args.scripts)                  # пробы на разной музыке: только в них действует preview новых правил
    if trial and trial.get("smooth"):                      # плавное замедление раскрытия и щелчка (qc/seen.ease): в ролики дня — config.slowmo.smooth
        seen_mod.smooth(True)
        print("  плавное замедление: раскрытие и падение створки", flush=True)
    tune = tune_mod.settings(cfg, bool(trial))             # музыка ведёт монтаж (бриф 31.12); None — всё как раньше
    if scheme_mod.use(cfg, bool(trial)):
        print("  схемы ролика: включены — чехол открывают, достают или он раскрыт с первого кадра", flush=True)
    if first_mod.use(cfg, bool(trial and trial.get("first"))):       # бриф 01.01.2027: событие с первого кадра, место, строка, короче
        print(f"  первая секунда: внутри видно не позже {first_mod.get('inside_by_s')} с, ролик {first_mod.get('total_s')} с", flush=True)
    say = trial_mod.voice(cfg, trial)                      # озвучка (бриф 31.12, planner/voice); None — её нет
    if agents_src and not (daily and agents_cfg.get("enabled")):
        folder = "_agents_TEST"
    # режиссёр: ежедневный запуск со включёнными агентами, ручной «agents:<дата>» с vision=true или --director
    use_director = bool(args.director or (daily and agents_cfg.get("enabled")) or (agents_src and not args.no_vision))
    manifest_name = folder if daily else f"{folder}_{now:%H%M}_manual"
    if daily and not args.local and not args.force:
        from planner import release as release_mod
        man_ = drive.read_json(f"{dcfg['state']}/manifests/{folder}.json", None)
        if release_mod.taken(man_, folder):
            print(f"Ролики на {folder} уже есть в Done — повторно не собираю (force=true, чтобы пересобрать)")
            return 0
    # сценарий агентов (вечерний запуск, agents/evening.py) — какого дня; «agents:2027-01-02» — названного
    a_day = str(args.scripts).partition(":")[2] if agents_arg and ":" in str(args.scripts) else now.date().isoformat()
    # в день, на который готов назначенный ролик, собирать нечего — там чтение начинаем после release.morning
    early_ = read_early(cfg, a_day) if not args.local and not daily else None
    if not args.local:                                    # в releases — и то, что система назначила сама (planner/ahead)
        from planner import ahead
        cfg = ahead.load(drive, cfg)
    if daily and not args.local and not args.scripts and args.only == "all":
        from planner import release                       # на сегодня назначен готовый гибрид (config.releases) — он и есть ролик дня
        if release.morning(drive, cfg, now.date(), WORK / "videos_report.md"):
            return 0
    if voice_mod.live(say):                               # живой голос: что начитано и лежит в папке Voice
        from audio import live_voice
        if not args.local:
            live_voice.sync(drive, cfg, bank_mod.items(), log=lambda m: print(m, flush=True))
        say["speaker"] = lambda lines_: live_voice.speaker(drive, cfg, lines_)
    if daily:                                             # ежедневно — быстрее: меньше попыток и время
        cfg.setdefault("qc", {})["max_attempts"] = cfg["qc"].get("daily_max_attempts", 3)
        cfg["qc"]["time_budget_min"] = cfg["qc"].get("daily_budget_min", 40)
    notes_job, models_job = early_ or ((None, None) if args.local else read_early(cfg, a_day))
    # used.json (раздел 11): что уже было в последние дни — хуки, первые планы, отрезки
    used_all = {"days": []} if args.local else drive.read_json(f"{dcfg['state']}/used.json", {"days": []})
    # каждая запись — ролик, который видел зритель: тестовые прогоны сюда не пишут (с 18.12). Поэтому дни не отсеиваем:
    # 22.12 настоящий ролик, собранный по сценарию из репетиции, считался «тестом» и пропадал из памяти
    out_root = WORK / "out" / folder
    clips_dir = REMOTION / "public" / "clips"
    shutil.rmtree(clips_dir, ignore_errors=True)
    clips_dir.mkdir(parents=True)
    t0 = time.time()
    timing = {}

    index = json.loads((WORK / "clips_index.json").read_text()) if args.local else \
        drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    shots = load_shots(index, cfg)
    seen_on = now.date()                                  # каким днём меряем память роликов
    pv_day = preview_day(args.scripts) if preview and not args.local else None
    if (day_ := None if args.local else shown_on(pv_day, seen_on, daily)):        # память — какой она будет в его утро
        try:
            from agents import evening as evening_p
            used_all = {**used_all, "days": evening_p.by_morning(notes_job.result(), cfg, used_all.get("days", []), index, shots, seen_on, day_)}
            seen_on = day_
            print(f"  ролик на {day_}: память роликов — на его утро, вместе с готовыми рядом", flush=True)
        except Exception as e:                           # noqa: BLE001 — соберётся и на сегодняшней памяти
            print(f"  память на {day_} не посчиталась ({type(e).__name__}) — собираю на сегодняшней", flush=True)
    recent = [d for d in used_all.get("days", []) if d.get("date", "") >= f"{seen_on - dt.timedelta(days=3)}"]
    from planner import xmas as xmas_mod
    xmas_state: dict = {}
    xmas_cal = xmas_mod.DEFAULT_CALENDAR
    if not args.local:
        cal_ = drive.read_json(f"{dcfg['state']}/calendar.json", None)
        if cal_ is None:                                  # файла нет — кладём шаблон (владелец меняет флаги сам)
            drive.write_json(f"{dcfg['state']}/calendar.json", xmas_mod.DEFAULT_CALENDAR)
            print("  calendar.json на Диске не было — положил шаблон (промо вкл, отсечки нет)", flush=True)
        else:
            xmas_cal = cal_
    # владелец 21.12 «Можешь уже убрать праздничные ролики»: праздничный план не делает ролик дня после этой даты
    xmas_cal = xmas_mod.clipped(xmas_cal, (cfg.get("holiday") or {}).get("xmas_2026_last_day"))
    if not args.local:
        if drive.read_json(f"{dcfg['state']}/holiday/xmas_2026.json", None) != xmas_mod.load_plan():   # копия плана
            drive.write_json(f"{dcfg['state']}/holiday/xmas_2026.json", xmas_mod.load_plan())
    print(f"Годных планов: {len(shots)}; seed {seed}", flush=True)

    # --- замер положения чехла по реальным кадрам (для хука и финала премиума)
    src_dir = WORK / "src"
    sizes = {f["name"]: f.get("size") for f in index["files"].values()}
    ids = {f["name"]: f.get("id") for f in index["files"].values()}
    paths = {f["name"]: f.get("path") or f["name"] for f in index["files"].values()}   # файлы в подпапках Videos
    local_src: dict[str, Path] = {}

    def src_at(name: str) -> tuple:
        """Где файл лежит и куда его скачать (аргументы drive.download)."""
        if name.startswith("lib3d/"):                      # клип 3D-библиотеки Blender (_autoedit_state/3d_library, этап E)
            fn = name.split("/", 1)[1]
            return f"{dcfg['state']}/3d_library", fn, src_dir / "lib3d" / fn
        return dcfg["sources"], paths.get(name, name), src_dir / name, sizes.get(name), ids.get(name)

    def hurry(names) -> None:
        """Эти файлы сейчас понадобятся: качаются сразу все, а get_src их забирает."""
        for name in dict.fromkeys(names if not args.local else ()):
            while picks_mod.is_virtual(name):
                name = picks_mod.VIRTUAL[name]["of"]
            if name not in local_src and not (name.startswith("lib3d/") and src_at(name)[2].exists()):
                drive.soon("download", *src_at(name))

    def get_src(name: str) -> Path:
        if name not in local_src and name.startswith("lib3d/"):
            local_src[name] = (args.local / name.split("/", 1)[1]) if args.local else drive.download(*src_at(name))
        if name not in local_src and picks_mod.is_virtual(name):
            # кадр владельца задом наперёд: кусок исходника, перевёрнутый заранее (planner/picks.py); или дубль с замедлением
            of = picks_mod.VIRTUAL[name]["of"]
            print(f"  исходник {name}: {of} " + ("задом наперёд" if picks_mod.REV in name else "с замедлением"), flush=True)
            local_src[name] = picks_mod.prepare(name, get_src(of), picks_mod.place(name, src_dir / "rev"))
        if name not in local_src:
            print(f"  исходник {name}", flush=True)
            local_src[name] = (args.local / name) if args.local else drive.download(*src_at(name))
        return local_src[name]

    extents: dict[str, tuple | None] = {}
    # замер — пять кадров исходника на план, а планов в пробных подборах десятки: каждая сборка мерила одни и те же дубли
    # заново по три минуты (26.12). Помним на Диске: план, размер файла и границы → [верх, низ] или null
    EXTENTS = "extents.json"
    measured: dict = {}
    if not args.local:
        try:
            measured = drive.read_json(f"{dcfg['state']}/{EXTENTS}", {}) or {}
        except Exception as e:                           # noqa: BLE001 — без памяти просто меряем заново
            print(f"  замеры планов не прочитались: {str(e)[:80]}", flush=True)
    n_measured = len(measured)

    def measure(s: dict):
        sid, sh_ = s["shot"]["id"], s["shot"]
        if sid not in extents:
            key_ = f"{sid}|{s['file'].get('size')}|{sh_['start']:.2f}-{sh_['end']:.2f}"
            try:
                if key_ not in measured:
                    measured[key_] = media.fg_extent(get_src(s["file"]["name"]), sh_["start"], sh_["end"], s["file"]["probe"]["hdr"])
                extents[sid] = tuple(measured[key_]) if measured[key_] else None
            except Exception as e:                       # noqa: BLE001 — нет замера → рамка из разметки
                print(f"  замер {sid}: {e}", flush=True)
                extents[sid] = None
        return extents[sid]

    templates.MEASURE = measure

    # --- музыка (правка владельца 27.11.2026: только версия с музыкой)
    music_dir = WORK / "music"
    mlisting = [] if args.local else drive.list_files(dcfg["music"])
    mids = {f["Name"]: f.get("ID") for f in mlisting}
    tracks_pool = music_mod.candidates(mlisting)
    rng.shuffle(tracks_pool)
    if args.local and (args.local / "_music").exists():
        tracks_pool = [p.name for p in (args.local / "_music").iterdir()]
        music_dir = args.local / "_music"

    broken: set[str] = set()

    vocal_later: list = []                               # песни, которые берём, только если нет других
    words_ok = (cfg.get("music") or {}).get("words", True)
    short_later: list = []                               # короткие (играли бы по кругу) и с рваными долями — в самом конце
    # Блок 2: кэш разбора треков (_autoedit_state/music_cache.json) — что поют (Whisper), доли / сильные доли
    # (Beat This!) и как звучит (audio/variety); трек разбирается один раз, ключ — имя файла и размер (новый файл с тем же именем — заново)
    b2_music = block2_mod.settings(cfg, preview)
    msizes = {f["Name"]: f.get("Size") for f in mlisting}
    MCACHE = "music_cache.json"
    mcache: dict = {}
    if not args.local:
        try:
            mcache = (drive.read_json(f"{dcfg['state']}/{MCACHE}", {}) or {}).get("tracks") or {}
        except Exception as e:                           # noqa: BLE001 — без кэша просто разбираем заново
            print(f"  кэш музыки не прочитался: {str(e)[:80]}", flush=True)
    mcache_dirty = [False]

    def mcache_save():
        if mcache_dirty[0] and not args.local:
            try:
                drive.write_json(f"{dcfg['state']}/{MCACHE}", {"v": 1, "tracks": mcache})
                mcache_dirty[0] = False
            except Exception as e:                       # noqa: BLE001
                print(f"  кэш музыки не записался: {str(e)[:80]}", flush=True)

    # Очередь (audio/variety): 09.12 — трек не повторяется, пока не прозвучали остальные; владелец 22.12 «Используй более
    # разнообразную музыку» — из отдохнувших первым идёт самый непохожий по звуку на последние. Музыка фильмов
    # (_autoedit_state/film/heard.json) тоже считается; описание звука — один раз на трек, в том же кэше
    def mentry(name_: str) -> dict:
        size_ = msizes.get(name_) or ((music_dir / name_).stat().st_size if (music_dir / name_).exists() else 0)
        return mcache.setdefault(f"{name_}|{size_}", {})

    def mfile(name_: str) -> Path:
        return music_dir / name_ if args.local else drive.download(dcfg["music"], name_, music_dir / name_,
                                                                   size=msizes.get(name_), file_id=mids.get(name_))
    for name_ in tracks_pool:
        ent_ = mentry(name_)
        told_ = (ent_.get("sound") or {}).get("v") == variety.V and ent_.get("dur")
        # карта ударов каждого трека — чтобы знать его характер ещё до выбора (audio/accents, audio/pace)
        blank_ = bool((tune or say) and ent_.get("beats") and (ent_.get("accents") or {}).get("v") != accents_mod.V)
        if told_ and not blank_:
            continue
        try:
            y_, sr_ = music_mod.load(mfile(name_))
            b_ = ent_.get("beats") or []
            if b_:                                       # сбитая сетка врёт и про темп
                from audio import beat_grid
                b_ = [float(x_) for x_ in beat_grid.smooth(y_, sr_, b_, ent_.get("downbeats") or [])[0]]
            if blank_:
                ent_["accents"] = accents_mod.chart(y_, sr_, b_)
                mcache_dirty[0] = True
            if told_:
                continue
            step_ = sorted(q - p for p, q in zip(b_, b_[1:]))
            ent_.update(dur=round(len(y_) / sr_, 2),
                        sound=variety.describe(y_, sr_, 60.0 / step_[len(step_) // 2] if step_ else None))
            mcache_dirty[0] = True
        except Exception as e:                           # noqa: BLE001 — без описания трек просто «средний»
            print(f"  трек {name_}: описание звука не вышло ({str(e)[:80]})", flush=True)
    mcache_save()
    films_ = []
    if not args.local:
        try:
            films_ = drive.read_json(f"{dcfg['state']}/{variety.FILMS}", []) or []
        except Exception as e:                           # noqa: BLE001
            print(f"  музыка фильмов не прочиталась: {str(e)[:80]}", flush=True)
    heard_ = variety.history(used_all.get("days", []), films_)
    queue_, why_track = variety.order(tracks_pool, heard_, {n_: mentry(n_) for n_ in tracks_pool}, words_ok)
    all_tracks = queue_[::-1]                            # pop() берёт с конца
    tracks_pool = list(all_tracks)
    for n_ in queue_[:3] if not args.local else []:       # какой-то из них и возьмём: качаются, пока идёт подбор
        drive.soon("download", dcfg["music"], n_, music_dir / n_, size=msizes.get(n_), file_id=mids.get(n_))
    for n_ in queue_[:4]:
        print(f"  очередь музыки: {n_} — {why_track.get(n_, 'звучал недавно или не подходит')}", flush=True)

    edges_ = ((tune or {}).get("pace") or {}).get("edges") or pace_mod.EDGES
    kinds_ = {n_: pace_mod.of_track(mentry(n_), edges_) for n_ in tracks_pool} if tune else {}

    pinned_: list[str] = []                              # проба на названном треке: другие не берём

    def line_up(sc_: dict) -> None:
        """Очередь треков под этот ролик: проба — трек того характера, который просили; ролик по сценарию — темп сценария
        (visual_pack.pace) чуть поднимает подходящие треки, разнообразие важнее (audio/variety.WISH)."""
        want_ = sc_.get("try_track")
        pinned_.clear()
        if want_:
            ctx.tune = {**tune, "only": want_ if want_ in pace_mod.KINDS else None} if tune else None
            ready_ = trial_mod.queue(want_, queue_, kinds_)
            pinned_.extend(trial_mod.pinned(want_, ready_))
            print(f"  проба «{want_}»: треков {len(ready_)}", flush=True)
            tracks_pool[:] = [n_ for n_ in ready_ if n_ not in broken][::-1]
        elif tune and tune.get("pace"):
            wish_ = pace_mod.WISH.get((sc_.get("visual_pack") or {}).get("pace"))
            left_, why_ = variety.order(list(tracks_pool), heard_, {n_: mentry(n_) for n_ in tracks_pool}, words_ok, wish_, kinds_)
            tracks_pool[:] = left_[::-1]
            why_track.update(why_)
            if wish_:
                print(f"  сценарий просит темп {sc_['visual_pack']['pace']}: очередь — "
                      + ", ".join(f"{n_} ({kinds_.get(n_) or '?'})" for n_ in left_[:3]), flush=True)

    def least_words():
        """Трек со словами — только если без слов не нашлось: тот, где в куске ролика меньше всего слов."""
        best_ = min(vocal_later, key=lambda tp: len(((tp[0].lyrics or {}).get("text") or "").split()))
        vocal_later.remove(best_)
        return best_

    def next_track(length: float = 15.0, once: bool = False):
        quiet_ = bool(ctx.story and ctx.story.get("voice"))      # ролик с голосом: очередь своя, лишних треков в ней нет
        if not tracks_pool and vocal_later and not quiet_:
            return least_words()
        vocal_seen = 0                                   # треков со словами за этот вызов
        if not tracks_pool and not quiet_:               # треков меньше, чем роликов — повторяем
            tracks_pool.extend(t for t in all_tracks if t not in broken and (not pinned_ or t in pinned_))
        while tracks_pool:
            name = tracks_pool.pop()
            try:
                path = mfile(name)
                ent_ = mentry(name)
                before_ = json.dumps(ent_, sort_keys=True)
                cached_grid_ = ent_.get("engine") == "beat_this"
                info = ent_.get("lyrics") if lyrics_mod.ready(ent_) else None
                if info is None:
                    try:                                 # что и где поют (Whisper turbo) — один раз на трек
                        info = lyrics_mod.listen(path)
                        if info is not None:             # None — Whisper не встал: в кэш не пишем, в другой раз заново
                            ent_["lyrics"] = info
                            ent_.pop("spans", None)      # разбор прежней маленькой модели
                    except Exception as e:               # noqa: BLE001
                        print(f"  трек {name}: слова не разобраны ({str(e)[:60]})", flush=True)
                    lyrics_mod.free()
                spans = lyrics_mod.spans(info)
                tr_ = music_mod.analyze(path, length, rng, avoid=spans, max_s=120.0, cache=ent_,
                                        neural=bool(b2_music), heard=variety.starts(heard_, name), once=once,
                                        never=lyrics_mod.slurs(info), many=tune_mod.MANY if ctx.tune or quiet_ else 0)
                tr_.why = why_track.get(name)
                if json.dumps(ent_, sort_keys=True) != before_:
                    mcache_dirty[0] = True
                    mcache_save()
                if b2_music:
                    print(f"  трек {name}: доли — {'Beat This!' if tr_.grid == 'beat_this' else 'librosa'}"
                          f"{' (из кэша)' if cached_grid_ else ''}{tr_.even and ', сетка выровнена по звуку' or ''}", flush=True)
                # владелец 19.12: «в момент музыка тормозит» — короткий звук TikTok (≈10 с) играл по кругу: на стыке
                # музыка обрывается и начинается снова. Такой трек — только если других нет
                if quiet_ and (getattr(tr_, "looped", False) or getattr(tr_, "rough", False)):
                    print(f"  трек {name}: под голос не годится — короткий или доли рваные", flush=True)
                    continue
                if getattr(tr_, "looped", False) and tracks_pool:
                    short_later.append((tr_, path))
                    print(f"  трек {name}: короче ролика — играл бы по кругу, беру другой", flush=True)
                    continue
                if getattr(tr_, "rough", False) and tracks_pool:
                    short_later.append((tr_, path))
                    print(f"  трек {name}: доли рваные, ровной сетки нет — склейки не попадут в удар, беру другой", flush=True)
                    continue
                if getattr(tr_, "steady", None) is False:
                    print(f"  трек {name}: ровного куска без «тормоза» нет — беру самый яркий", flush=True)
                if (getattr(tr_, "swell", None) or 0) > music_mod.SWELL_DB:
                    print(f"  трек {name}: начинается тише середины на {tr_.swell:.0f} дБ — громкого начала не нашлось", flush=True)
                if spans:
                    print(f"  трек {name}: вокал {len(spans)} фраз(ы); кусок без слов: "
                          f"{'да, с ' + format(tr_.start_s, '.1f') + ' с' if tr_.vocal_free else 'нет'}", flush=True)
                tr_.lyrics = lyrics_mod.piece(info, tr_.start_s, min(length + 1.0, tr_.room_s or 99.0))
                for o_ in tr_.others:                    # другие годные куски: какой заиграет, решит монтаж (planner/tune)
                    o_.lyrics = lyrics_mod.piece(info, o_.start_s, min(length + 1.0, o_.room_s or 99.0))
                tr_.others = [o_ for o_ in tr_.others if words_ok or not o_.lyrics.get("vocals") or tr_.lyrics.get("vocals")]
                if quiet_:
                    if voice_mod.suits(tr_, edges_):
                        return tr_, path
                    print(f"  трек {name}: спокойного или среднего куска без пения нет — под голос другой", flush=True)
                    continue
                # 16.12: «под рекламу — инструментал» — из-за этого в ротации оставалась половина папки. Владелец 22.12
                # «Используй более разнообразную музыку», «Музыка может быть с матом»: песни играют наравне
                # (config.music.words; false — только если без слов ничего нет)
                if tr_.lyrics.get("vocals") and not words_ok:
                    vocal_later.append((tr_, path))
                    vocal_seen += 1
                    if tracks_pool and vocal_seen < 8:
                        print(f"  трек {name}: песня ({tr_.lyrics.get('lang')}) — сначала ищу другой", flush=True)
                        continue
                    break
                return tr_, path
            except Exception as e:                       # noqa: BLE001 — битый трек пропускаем
                broken.add(name)
                print(f"  трек {name}: {e}", flush=True)
        if vocal_later and not quiet_:
            return least_words()
        if short_later and not quiet_:
            return short_later.pop(0)
        return None, None

    # --- SFX-библиотека
    sfx_dir = WORK / "sfx"
    sfx_listing = drive.list_files(dcfg["sfx"]) if not args.local else []
    sfx_ids = {f["Name"]: f.get("ID") for f in sfx_listing}
    lib = mix.library(sfx_listing)
    if not args.local and cfg.get("real_click") and not lib.get("magnet"):
        # щелчок магнита — настоящий, из видео владельца (в папке SFX такого звука нет — раньше звучал чужой «click»)
        rc_ = cfg["real_click"]
        try:
            if live_click.build(get_src(rc_["file"]), float(rc_["at"]), sfx_dir / live_click.NAME):
                lib["magnet"] = [live_click.NAME]
                print(f"  щелчок магнита: настоящий, из {rc_['file']}", flush=True)
        except Exception as e:                           # noqa: BLE001 — без него работает прежний «click»
            print(f"  щелчок магнита: не вырезан ({type(e).__name__}) — прежний звук", flush=True)

    def make_plan(vi: int, style: str, purpose: str):
        track, tpath = next_track()
        ctx.beats = track.beats if track else None
        order = list(cfg["templates"][style])
        rng.shuffle(order)                               # разные шаблоны день ото дня
        # fix-01 §1: ролики дня различаются — шаблон, который уже был сегодня, в конец очереди
        used_t = {r_["plan"].template for r_ in results}      # ролики дня — из разных шаблонов, если можно
        # «на месяцы»: сначала шаблоны, которых не было сегодня, потом — реже всего встречавшиеся за неделю
        week_t = [t_ for d_ in week for t_ in d_.get("templates", [])]
        used_w = {worlds.TEMPLATES.get(t_, {}).get("world") for t_ in used_t}   # ролики дня — из разных миров
        # владелец 03.12 «ролики те же, что вчера»: шаблон, который был недавно (вчера, сегодня утром), — в конец;
        # первыми — те, что были давнее всего
        last_t = {t_: i_ for i_, d_ in enumerate(hist) for t_ in d_.get("templates", [])}
        order.sort(key=lambda t_: (t_ in used_t, worlds.TEMPLATES.get(t_, {}).get("world") in used_w,
                                   last_t.get(t_, -1), week_t.count(t_)))
        pick_framings()
        if "t_push_through" in ctx.force3d:              # «влёт в фактуру» есть только там, где мир меняется
            order.sort(key=lambda t_: not (worlds.TEMPLATES.get(t_, {}).get("change")))
        for tmpl in order:
            if tmpl in worlds.TEMPLATES:
                built = worlds.build(ctx, tmpl, purpose, bpm_cycle[vi % len(bpm_cycle)])
                for _ in range(4):                         # сценарий не повторяет прошлые (used.json «scenarios»)
                    if not built or getattr(built, "signature", "") not in used_scenarios:
                        break
                    built = worlds.build(ctx, tmpl, purpose, bpm_cycle[vi % len(bpm_cycle)])
            elif tmpl == "p_organic":
                built = BUILDERS[tmpl](ctx, purpose, bpm_cycle[vi % len(bpm_cycle)])
            else:
                built = BUILDERS[tmpl](ctx)
            if built:
                built.track, built.track_path = track, tpath
                return built
            skipped.append(f"{tmpl} ({purpose})")
        return None

    clip_no = [0]

    # кадрирование планов (владелец 03.12): каждый ролик — давно не бывший вариант (общий / средний / крупный)
    last_fr = {x_: i_ for i_, d_ in enumerate(used_all.get("days", [])) for x_ in d_.get("framings", [])}

    def fr_key(shot_id: str, z: float) -> str:
        return f"{shot_id}@{z:.2f}"

    def pick_framings():
        from planner import templates as tp_
        tp_.FRAMING_OVERRIDE.clear()
        for s_ in shots:
            sid = s_["shot"]["id"]
            vs = tp_.framing_variants(s_)
            if len(vs) < 2:
                continue
            rng.shuffle(vs)
            vs.sort(key=lambda w_: last_fr.get(fr_key(sid, w_[0]), -1))      # давно не бывшие — первыми
            tp_.FRAMING_OVERRIDE[sid] = vs[0]

    def note_framings(p) -> list[str]:
        out_ = []
        for sg in p.segments:
            k_ = fr_key(sg.shot_id.removesuffix("#loop"), (sg.zoom or (1.0,))[0])
            if k_ not in out_:
                out_.append(k_)
            last_fr[k_] = len(used_all.get("days", [])) + 1      # в этом запуске — не повторять в следующем ролике
        return out_

    def punch_splits(p):
        """Разбор монтажа: длинный план режется на два по доле музыки с резким наездом во второй половине
        (jump-zoom 100 → 118 %) — темп как в TikTok без новых исходников; в хуке это даёт движение в первые
        2 с. Не трогаем луп, карточку и планы под 3D."""
        fps = p.props["fps"]
        ib = 60.0 / max(60.0, p.bpm or 120.0)
        if ib > 0.55:
            ib /= 2
        busy = [(l["from"], l["from"] + l["durationInFrames"]) for l in p.props.get("threeD") or []]
        out = []
        for c in p.props["clips"]:
            dur = c["durationInFrames"]
            # конец плана под 3D (кросс-фейд) — допустим, лишь бы наезд был до начала 3D
            limit = min([a - c["from"] for a, b in busy if c["from"] < a < c["from"] + dur] + [dur])
            ok = c.get("role") not in ("loop", "card", None) and dur >= int(1.15 * fps) and not c.get("big") \
                and not c.get("fill") and not c.get("lib3d") and not c.get("noPunch") \
                and not any(a <= c["from"] < b for a, b in busy)
            if not ok:
                out.append(c)
                continue
            k = max(1, round(min(dur, limit) / 2 / (ib * fps)))
            cut = int(round(k * ib * fps))
            if not (int(0.45 * fps) <= cut <= min(dur, limit) - int(0.4 * fps)):
                out.append(c)
                continue
            s0, s1 = (c.get("pushIn") or [1.0, 1.0])
            a = dict(c, durationInFrames=cut, pushIn=[s0, s0 + (s1 - s0) * cut / dur])
            a.pop("transitionOut", None)
            base = s0 + (s1 - s0) * cut / dur
            # наезд «привязан» к нижней кромке текста: всё, что ниже текста, растёт вниз, на текст не наезжает
            text_bottom = None
            for sc in p.props["screens"]:
                if sc["from"] < c["from"] + dur and c["from"] + cut < sc["from"] + sc["durationInFrames"]:
                    lines = max(1, -(-len(sc["text"]) // 17))
                    text_bottom = max(text_bottom or 0, (sc.get("top") or 300) + lines * 100 + (56 if sc.get("eyebrow") else 0))
            k_ = 1.08                                     # владелец 16.12: «слишком сильный зум» (было 1.18)
            extra_dy = round((960 - text_bottom) * (k_ - 1) * base) if text_bottom and text_bottom < 960 else 0
            b = dict(c, **{"from": c["from"] + cut, "durationInFrames": dur - cut, "startFrom": cut,
                           "pushIn": [round(base * k_, 3), round(base * (k_ + 0.02), 3)],
                           "offsetY": (c.get("offsetY") or 0) + extra_dy,
                           "transitionIn": {"type": "cut", "frames": 0}, "punch": True})
            out += [a, b]
            for sc in p.props["screens"]:                   # выноска к слоту — только до наезда (после него слот сдвинут)
                if sc.get("callout") and sc["from"] <= c["from"] + cut < sc["from"] + sc["durationInFrames"]:
                    sc["callout"]["until"] = c["from"] + cut - sc["from"]
            p.sfx.append({"t": round((c["from"] + cut) / fps, 2), "kind": "click", "gain_db": -10})
        p.props["clips"] = out

    def fill_colors(p):
        """Поле над уменьшенным кадром — цвет верхнего края кадра (бумага/серый), без шва."""
        import numpy as np
        for c in p.props["clips"]:
            if not c.get("fill") or not c.get("src"):
                continue
            c0 = p.props["clips"][0]
            if c.get("role") == "loop" and c0.get("fillColor"):   # луп заканчивается кадром 0 — то же поле
                c["fillColor"], c["fillGradient"] = c0["fillColor"], c0.get("fillGradient")
                continue
            try:
                # сдвиг под карточку конца (slide) — цвет края в тот момент, когда картинка съезжает
                at_ = c["slide"]["at"] if c.get("slide") and not c.get("offsetY") else c["durationInFrames"] // 2
                fr = pose3d.read_frame(REMOTION / "public" / c["src"], at_)
                b, g, r = (int(x) for x in np.median(fr[:40].reshape(-1, 3), axis=0))
                c["fillColor"] = f"#{r:02x}{g:02x}{b:02x}"
                # поле повторяет фон верхнего края по ширине (фон — градиент слева направо): 9 точек
                stops = []
                for j in range(9):
                    x0 = int(j * fr.shape[1] / 9)
                    bb, gg, rr = (int(x) for x in np.median(fr[:30, x0:x0 + fr.shape[1] // 9].reshape(-1, 3), axis=0))
                    stops.append(f"#{rr:02x}{gg:02x}{bb:02x} {round((j + 0.5) * 100 / 9, 1)}%")
                c["fillGradient"] = "linear-gradient(to right, " + ", ".join(stops) + ")"
            except Exception:                            # noqa: BLE001
                c["fillColor"] = "#e9e6e1"

    def slow_cut(p, sg, rel: str, stab_: bool, q_, info_: dict) -> bool:
        """Слоумо (Блок 4): середина куска × slow, растянутая на план — настоящими кадрами (≥ 60 fps) или RIFE.
        Не вышло — False, план режется с обычной скоростью."""
        from render import slowmo
        src_ = local_src[sg.name]
        fps_r = cfg["render"]["fps"]
        how = slowmo.method(slowmo.src_fps(src_), fps_r, sg.slow)
        a_, part_ = slowmo.window(sg.src_start, sg.src_dur, sg.slow)
        out_ = REMOTION / "public" / rel
        t0_ = time.time()
        try:
            if how == "frames":
                media.cut(src_, a_, sg.src_dur, out_, fps_r, cfg["render"]["crf"], sg.hdr, sg.bbox,
                          cfg["render"]["hdr_tonemap"], stabilize=stab_, zoom=sg.zoom, quality=q_, info=info_,
                          exposure=sg.exposure, speed=sg.slow)
            elif how == "rife":
                tmp_ = out_.with_name(out_.stem + "_rt.mp4")
                media.cut(src_, a_, part_, tmp_, fps_r, cfg["render"]["crf"], sg.hdr, sg.bbox,
                          cfg["render"]["hdr_tonemap"], stabilize=stab_, zoom=sg.zoom, quality=q_, info=info_,
                          exposure=sg.exposure)
                slowmo.double(tmp_, out_, fps_r, cfg["render"]["crf"])
                tmp_.unlink(missing_ok=True)
            else:
                p.notes.append(f"слоумо {sg.name}: исходник < 60 fps и RIFE не встал — обычная скорость")
                return False
        except Exception as e:                           # noqa: BLE001 — слоумо не должно ронять ролик
            p.notes.append(f"слоумо {sg.name}: не вышло ({str(e)[:80]}) — обычная скорость")
            print(f"    слоумо: не вышло ({str(e)[:80]})", flush=True)
            return False
        msg_ = (f"слоумо ×{1 / sg.slow:.0f} {sg.name}: {'настоящие кадры' if how == 'frames' else 'RIFE'}, "
                f"{time.time() - t0_:.0f} с")
        p.notes.append(msg_)
        print("    " + msg_, flush=True)
        return True

    def prep_transitions(p) -> dict:
        """3D-переходы: поза чехла в конце A и в начале B по реальным кадрам, наклон — Claude;
        фон A → B, свет. Не определилось уверенно → переход убираем, обычная склейка (раздел 2)."""
        FPS_ = p.props.get("fps", 30)
        targets = {}
        layers = p.props.get("threeD") or []
        for l in list(layers):
            if l["type"] not in worlds.TRANS_LAYERS:
                continue
            ca, cb = p.props["clips"][l["clipA"]], p.props["clips"][l["clipB"]]
            fa = l["from"] - ca["from"]
            land = l["from"] + l["durationInFrames"] - 1
            fb = land - cb["from"]
            need = l.get("poses", "AB")
            why = None
            try:
                # поза A — только откуда 3D стартует (пальцы на чехле на улице — маска «с выемками» допустима);
                # точность посадки проверяет 3d_landing по B
                A = pose3d.case_pose(REMOTION / "public" / ca["src"], fa, l["color"], push_scale(ca, fa),
                                     ca.get("offsetY", 0), min_solidity=0.35) \
                    if "A" in need else None
                B = pose3d.case_pose(REMOTION / "public" / cb["src"], fb, l["color"], push_scale(cb, fb),
                                     cb.get("offsetY", 0)) \
                    if "B" in need else None
                why = (A and A.get("why") and f"A: {A['why']}") or (B and B.get("why") and f"B: {B['why']}") or None
                if not why:
                    ang = None
                    if vision_client is not None:
                        fa_img, fb_img = (A or B)["frame"], (B or A)["frame"]
                        try:                             # угол от Claude — уточнение, без него переход всё равно ставим
                            ang = pose3d.ask_angles(vision_client, vision_usage, fa_img, fb_img, cfg["claude"]["model"])
                        except Exception as e_:          # noqa: BLE001
                            print(f"  3D-переход {l['scene']}: угол от Claude не получен ({type(e_).__name__}) —"
                                  " наклон по маске", flush=True)
                            ang = None
                        if ang and not ang.get("confident"):
                            if ang.get("why"):
                                print(f"  3D-переход {l['scene']}: угол от Claude — {ang['why']}; наклон по маске", flush=True)
                            ang = None                       # наклон — по сужению лицевой стороны; попадание проверит 3d_landing
                    if not why:
                        if A:
                            l["poseA"] = pose3d.pose_for_3d(A, ang["a"] if ang else None)
                        if B:
                            l["poseB"] = pose3d.pose_for_3d(B, ang["b"] if ang else None)
                        l.setdefault("poseA", l.get("poseB"))
                        l.setdefault("poseB", l.get("poseA"))
                        n = clip_no[0]
                        clip_no[0] += 1
                        if l["type"] != "push":                  # «влёт в фактуру» идёт поверх живого кадра A
                            src_a, ia = (ca, fa) if A else (cb, fb)
                            # фоны — резкие кадры A и B: размытие, наезд камеры и вспышку на смене рисует
                            # Case3D по ходу перехода (владелец 04.12: «переходы профессиональнее, под TikTok»)
                            media.blurred_still(REMOTION / "public" / src_a["src"], REMOTION / "public" / f"clips/tA_{n}.jpg", ia,
                                                push_scale(src_a, ia), src_a.get("offsetY", 0), sharp=True,
                                                erase=l["color"])
                            media.blurred_still(REMOTION / "public" / cb["src"], REMOTION / "public" / f"clips/tB_{n}.jpg", fb,
                                                push_scale(cb, fb), cb.get("offsetY", 0), sharp=True,
                                                erase=l["color"])
                            l["bgImage"], l["bgImage2"] = f"clips/tA_{n}.jpg", f"clips/tB_{n}.jpg"
                            l["bgSharp"] = True
                        sl = media.scene_light(REMOTION / "public" / (ca if A else cb)["src"])
                        l["light"] = sl.get("light", {"x": -1, "y": 1, "warm": False})
                        l["grain"] = sl.get("grain", 0.05)
                        if B:
                            targets[id(l)] = (B, l["color"], land - FADE_T)
                        print(f"  3D-переход {l['scene']}: A {l.get('poseA')} → B {l.get('poseB')}", flush=True)
            except Exception as e:                       # noqa: BLE001 — без перехода ролик всё равно собираем
                why = f"ошибка: {e}"
            if why:
                print(f"  3D-переход {l['scene']} убран: {why} — обычная склейка", flush=True)
                p.trans_removed = (getattr(p, "trans_removed", None) or []) + [f"{l['scene']}: {why}"]
                layers.remove(l)
                cb["transitionIn"] = l.get("restoreClip") or {"type": "punch", "frames": 4}
                if l.get("restoreClipOut"):
                    ca["transitionOut"] = l["restoreClipOut"]
                for i_, f_, d_ in l.get("restoreScreens", []):    # текст снова живёт весь свой план
                    p.props["screens"][i_]["from"], p.props["screens"][i_]["durationInFrames"] = f_, d_
                if getattr(p, "three", None):
                    p.three["transition"] = None
                    p.three.setdefault("dropped", []).append(f"{l['scene']}: {why}")
                # звуки перехода («вжух», магнит приземления) без перехода не нужны — тихий «вжух» на склейке
                f0_, f1_ = l["from"] / FPS_, (l["from"] + l["durationInFrames"]) / FPS_
                p.sfx = [c for c in (p.sfx or []) if not (c.get("force") and f0_ - 0.3 <= c["t"] <= f1_ + 0.3)]
                p.sfx.append({"t": round(max(0.0, cb["from"] / FPS_ - 0.08), 2), "kind": "whoosh", "gain_db": -13,
                              "prefer": ("soft", "swish", "air", "slide")})
        return targets

    motion_on = bool(args.motion or (cfg.get("motion") or {}).get("apple_enabled"))
    # движки качества, этап A (docs/engines-quality.md): config.json → quality; enabled: false — всё как до 15.12
    from render import clean as clean_mod
    from render import export as export_mod
    qcfg = clean_mod.defaults(export_mod.settings(cfg))
    quality_on = bool((cfg.get("quality") or {}).get("enabled", False))
    qa_limit = float(qcfg.get("stage_a_limit_min", 6)) * 60
    qa_time: dict = {"s": 0.0}

    def qa_add(sec: float) -> None:
        qa_time["s"] += sec
        timing["качество (этап A)"] = timing.get("качество (этап A)", 0) + sec

    def qual_now() -> dict | None:
        """Движки качества этапа A для очередного плана; лимит этапа исчерпан — стабилизация и шумоподавление
        пропускаются (ролик собирается без них)."""
        if not quality_on:
            return None
        if qa_time["s"] >= qa_limit:
            if not qa_time.get("over"):
                qa_time["over"] = True
                print(f"  качество: лимит этапа A {qa_limit / 60:.0f} мин исчерпан — дальше без стабилизации "
                      "и шумоподавления", flush=True)
            return {**qcfg, "stabilize": False, "denoise": False}
        return qcfg

    from render import matte as matte_mod
    mst = matte_mod.settings(cfg)
    if args.quality_compare and quality_on:
        os.environ["PLAIRE_QCMP_DIR"] = str(WORK)          # обложка: «до/после» апскейла (covers/grade._esrgan)
    qc_time: dict = {"s": 0.0}
    qc_limit = float((cfg.get("quality") or {}).get("stage_c_limit_min", 6)) * 60

    def text_behind(p, fps_: int) -> None:
        """«Текст за чехлом» (этап C §4.2): маска чехла SAM 2.1 для планов с matteWanted (хук и его луп).
        Не вышло на любом из них — обычная раскладка (script_video.apply_fallback), причина в отчёт."""
        from planner import script_video as sv
        want = [c for c in p.props.get("clips") or [] if c.get("matteWanted")]
        if not want:
            return
        rect = next((sc.get("textRect") for sc in p.props.get("screens") or [] if sc.get("behind")), None)
        t0, why, done = time.time(), "", []
        if qc_time["s"] >= qc_limit:
            why = "лимит этапа C исчерпан"
        for k, c in enumerate(want):
            if why:
                break
            rel = c["src"].rsplit(".", 1)[0].replace("clips/c", "clips/m") + ".webm"
            try:
                r = matte_mod.make(REMOTION / "public" / c["src"], REMOTION / "public" / rel, p.color, fps_,
                                   rect if rect and k == 0 else None, mst, push=c.get("pushIn"))
            except Exception as e:                       # noqa: BLE001 — нет модели/памяти: текст поверх
                r = {"ok": False, "why": f"SAM 2.1: {str(e)[:160]}"}
            print(f"    текст за чехлом {c['src']}: " + ("маска готова" if r["ok"] else f"нет — {r['why']}")
                  + (f" (IoU ≥ {r.get('iou_min')}, за чехлом до {r.get('cover', 0):.0%} строки, {r.get('time_s')} с"
                     + (", из кэша" if r.get("cached") else "") + ")" if r.get("iou_min") is not None else ""),
                  flush=True)
            if not r["ok"]:
                why = r["why"]
                break
            done.append((c, rel, r))
        sec = time.time() - t0
        qc_time["s"] += sec
        timing["качество (этап C)"] = timing.get("качество (этап C)", 0) + sec
        if why:
            sv.apply_fallback(p.props)
            p.text_behind = {"applied": False, "why": why}
            for _, rel, _ in done:
                (REMOTION / "public" / rel).unlink(missing_ok=True)
            return
        for c, rel, r in done:
            c["matte"] = rel
            c.pop("matteWanted", None)
            c.pop("loopOfBehind", None)
        shift = int(done[0][2].get("shift") or 0)          # надпись — на глубину по маске (хук и его луп)
        for sc in p.props.get("screens") or []:
            if sc.get("behind"):
                sc["top"] = int(sc["top"]) + shift
        if folder != "_xmas_TEST":
            ctx.text_behind = None                       # 1 ролик из 3 — в этом запуске больше не делаем
        p.text_behind = {"applied": True, "iou_min": min(r["iou_min"] for _, _, r in done),
                         "cover": done[0][2].get("cover"), "time_s": round(sec, 1)}

    def produce(p, name: str) -> dict:
        """Нарезка → рендер → звук → проверки (техника, план fix-03, визуальная Claude)."""
        t1 = time.time()
        p.quality_clips = []
        op_ = getattr(p, "opener", None)                  # перед чехлом — кошелёк (planner/problem)
        hurry([sg.name for sg in p.segments] + ([op_["segment"].name] if op_ else []) + [st_[k_] for st_ in (p.props.get("stages") or []) + (p.props.get("sweeps") or [])
                                                for k_ in ("src", "bg") if st_.get(k_)])
        for sg in p.segments:
            get_src(sg.name)
        # владелец 16.12: «некоторые фрагменты не имеют чехла» — отрезок туда, где чехол в кадре (planner/visible);
        # ролики по сценарию проверены ещё при подборе кадров (check_visible)
        if getattr(p, "visible_notes", None) is None:
            p.visible_notes = []
        for k_, sg in enumerate(p.segments if not hasattr(p, "_vis_done") else []):
            try:
                vr = visible_mod.refine(sg, local_src[sg.name])
            except Exception as e:                       # noqa: BLE001 — проверка не должна ронять монтаж
                print(f"  чехол в кадре {sg.name}: проверка не вышла ({str(e)[:100]})", flush=True)
                continue
            if vr and (vr["moved"] or vr["after"] < visible_mod.MIN_SEEN):
                msg = (f"план {k_ + 1} {sg.name}: чехол виден {vr['before']:.0%} → "
                       + (f"сдвиг {vr['moved']:+.2f} с, теперь {vr['after']:.0%}" if vr["moved"] else
                          "лучше в дубле нет"))
                p.visible_notes.append(msg)
                print("  чехол в кадре: " + msg, flush=True)
        # луп-разбег (спокойный монтаж): разбег и первый план режутся одним куском (одна стабилизация и
        # кадрирование), потом делятся по кадру — шов лупа (последний кадр → кадр 0) без скачка
        fps_ = cfg["render"]["fps"]
        pre_sg = p.segments[-1] if p.segments and p.segments[-1].shot_id.endswith("#loop") \
            and not p.segments[-1].reverse else None
        whole = None
        if pre_sg:
            fs = p.segments[0]
            whole = REMOTION / "public" / f"clips/w{clip_no[0]}.mp4"
            q_, ta_, whole_info = qual_now(), time.time(), {}
            media.cut(local_src[fs.name], pre_sg.src_start, pre_sg.src_dur + fs.src_dur, whole, fps_,
                      cfg["render"]["crf"], fs.hdr, fs.bbox, cfg["render"]["hdr_tonemap"],
                      stabilize=(clean_mod.want_stab(fs.shake, p.style, q_, fs.world) if q_ else fs.stabilize), zoom=fs.zoom,
                      quality=q_, info=whole_info, exposure=fs.exposure)
            qa_add(time.time() - ta_) if q_ else None
            n_pre = round(pre_sg.src_dur * fps_)
        for sg, clip in zip(p.segments, p.props["clips"]):
            rel = f"clips/c{clip_no[0]}.mp4"
            clip_no[0] += 1
            q_ = qual_now()
            stab_ = clean_mod.want_stab(sg.shake, p.style, q_, sg.world) if q_ else sg.stabilize
            print(f"  нарезка {rel}: {sg.name} {sg.src_start:.1f}+{sg.src_dur:.1f}"
                  f"{' +стабилизация' if stab_ else ''}{' (луп)' if sg.reverse else ''}", flush=True)
            info_ = {}
            if whole is not None and (sg is p.segments[0] or sg is pre_sg):
                a, b = (n_pre, n_pre + round(sg.src_dur * fps_) + 2) if sg is p.segments[0] else (0, n_pre)
                media.trim_frames(whole, a, b, REMOTION / "public" / rel, cfg["render"]["crf"],
                                  hold_start=0 if sg is p.segments[0] else int(clip.get("holdStart") or 0), fps=fps_)
                info_ = dict(whole_info)
            elif sg.reverse and p.segments[0].out:
                # луп = обратный ход первого клипа: последний кадр ролика точно равен первому
                media.reverse_head(REMOTION / "public" / p.segments[0].out, sg.src_dur,
                                   REMOTION / "public" / rel, cfg["render"]["crf"])
            elif getattr(sg, "slow", 1.0) < 0.999 and not sg.reverse and slow_cut(p, sg, rel, stab_, q_, info_):
                pass                                     # слоумо бита с действием (Блок 4) — нарезан
            else:
                ta_ = time.time()
                src_ = local_src[sg.name]
                if clip.get("pack") and clip.get("lib3d"):       # логотип стоит дольше сцены — её тихий хвост медленнее
                    src_ = stretch_mod.ensure(src_, sg.src_start + sg.src_dur, fps_, (ctx.lib3d.get(clip["lib3d"]) or {}).get("accent"))
                media.cut(src_, sg.src_start, sg.src_dur, REMOTION / "public" / rel,
                          cfg["render"]["fps"], cfg["render"]["crf"], sg.hdr, sg.bbox, cfg["render"]["hdr_tonemap"],
                          stabilize=stab_, reverse=sg.reverse, zoom=sg.zoom, quality=q_, info=info_,
                          exposure=sg.exposure, speed=max(1.0, getattr(sg, "slow", 1.0) or 1.0))
                qa_add(time.time() - ta_) if q_ else None
            if q_ is not None:
                p.quality_clips.append({"clip": rel.split("/")[-1].split(".")[0], "shot": sg.shot_id.split("@")[-1],
                                        "shake": sg.shake, **{k: v for k, v in info_.items() if k != "trf"}})
                if info_.get("stabilized") or info_.get("denoised") or info_.get("why") or info_.get("why_denoise"):
                    print("    качество: " + ", ".join(
                        x for x in (f"стабилизация, кроп {info_.get('crop', 0):.1%}, сглаживание {info_.get('smooth')}" if info_.get("stabilized") else "",
                                    f"без стабилизации ({info_['why']})" if info_.get("why") else "",
                                    f"шумоподавление (шум {info_.get('noise')}, ΔE {info_.get('de')})"
                                    if info_.get("denoised") else "",
                                    info_.get("why_denoise", "")) if x), flush=True)
            clip["src"] = rel
            sg.out = rel
        if whole is not None:
            whole.unlink(missing_ok=True)
        if op_:
            sg, rel, ta_, q_ = op_["segment"], f"clips/c{clip_no[0]}.mp4", time.time(), qual_now()
            clip_no[0] += 1
            print(f"  нарезка {rel}: {sg.name} {sg.src_start:.1f}+{sg.src_dur:.1f} — начало «{op_['id']}»", flush=True)
            media.cut(get_src(sg.name), sg.src_start, sg.src_dur, REMOTION / "public" / rel, cfg["render"]["fps"], cfg["render"]["crf"], sg.hdr, sg.bbox,
                      cfg["render"]["hdr_tonemap"], stabilize=clean_mod.want_stab(sg.shake, p.style, q_, sg.world) if q_ else sg.stabilize, zoom=sg.zoom,
                      quality=q_, info={}, exposure=sg.exposure)
            qa_add(time.time() - ta_) if q_ else None
            op_["src"] = rel
        text_behind(p, fps_)
        if getattr(p, "motion_style", None):
            # виртуальная камера: наезд по кривой move, дрейф продолжает движение конца прошлого плана (§4.1)
            from planner import motion as motion_mod
            flows = []
            for clip in p.props["clips"]:
                d_s = clip["durationInFrames"] / fps_
                f = REMOTION / "public" / clip["src"]
                try:
                    flows.append({"start": motion_mod.flow_dir(f, 0, min(0.33, d_s), fps_),
                                  "end": motion_mod.flow_dir(f, max(0, d_s - 0.33), d_s, fps_)})
                except Exception as e:                   # noqa: BLE001
                    print(f"  оптический поток {clip['src']}: {e}", flush=True)
                    flows.append({})
            p.cut_angles = motion_mod.camera(p.props["clips"], flows, fps_, rng, p.motion_style, tune_rules(p).get("push"))
        look_ = lambda c_, f_: pose3d.read_frame(REMOTION / "public" / c_["src"], f_ + (c_.get("startFrom") or 0))  # noqa: E731
        try:                                             # камера посчитана — карточка конца встаёт по настоящему краю чехла
            from planner.script_video import settle_card
            at_ = settle_card(p.props, p.segments[-1], look_)
            if at_:
                print("  карточка конца: " + at_, flush=True)
        except Exception as e:                           # noqa: BLE001 — остаётся место, посчитанное до нарезки
            print(f"  карточка конца: по кадрам не проверена ({type(e).__name__}: {str(e)[:80]})", flush=True)
        # 3D-планы: фон, свет и зерно — по реальному плану перед ними (инструкция 3D, раздел 4)
        for l in p.props.get("threeD") or []:
            if "afterClip" not in l:
                continue
            try:
                sl = media.scene_light(REMOTION / "public" / p.props["clips"][l["afterClip"]]["src"])
            except Exception as e:                       # noqa: BLE001
                print(f"  свет для 3D: {e}", flush=True)
                sl = {}
            try:
                if True:                                     # разбор: размытый кадр давал тёмные пятна — чистый тон мира
                    raise RuntimeError("фон 3D-плана — тон мира")
                bg_rel = f"clips/bg3d_{clip_no[0]}_{l['afterClip']}.jpg"
                clip_no[0] += 1
                bl = media.blurred_still(REMOTION / "public" / p.props["clips"][l["afterClip"]]["src"],
                                         REMOTION / "public" / bg_rel)
                l["bgImage"] = bg_rel
                sl["lum"] = bl.get("lum_top", sl.get("lum", 0.8))
                sl["bg"] = l["bg"] = l.get("bg") or sl.get("bg")
            except Exception as e:                       # noqa: BLE001 — без размытого кадра: ровный фон мира
                if "тон мира" not in str(e):
                    print(f"  фон 3D: {e}", flush=True)
            l["light"] = sl.get("light", {"x": -1, "y": 1, "warm": False})
            l["grain"] = sl.get("grain", 0.05)
            if not l.get("bg"):
                l["bg"] = sl.get("bg", "#d9d8d4")
            lum = sl.get("lum", 0.8) if l["bg"] == sl.get("bg") else 0.95
            if l.get("set", "rich") == "rich" and l.get("type") in RICH_SET:
                lum = 0.85                               # насыщенная площадка: светлый травертин → текст ink
            for sc in p.props["screens"]:
                if sc.get("three") == l.get("scene"):
                    sc["color"] = "ink" if lum > 0.55 else "white"
            if lum <= 0.55:
                l["ink"] = "#ffffff"
            print(f"  3D {l.get('scene')}: фон {l['bg']}, свет {l['light']}, зерно {l['grain']}", flush=True)
        fill_colors(p)
        text_colors(p)
        try:
            tone_ = card_tone(p.props, look_, in_studio(p, len(p.props.get("clips") or []) - 1))
            if tone_:
                print("  карточка конца: " + ("фон светлый — логотип тёмный, без затемнения" if tone_ == "ink"
                                              else "логотип белый с затемнением"), flush=True)
        except Exception as e:                           # noqa: BLE001 — цвет логотипа не должен ронять монтаж
            print(f"  карточка конца: цвет не выбран ({str(e)[:80]}) — белый с затемнением", flush=True)
        landing_targets = prep_transitions(p)
        if p.props.get("textAnim") != "fade" and not getattr(p, "script", None):
            punch_splits(p)                                # ролик по сценарию — только монтаж сценария                                # спокойный монтаж — без резких наездов внутри плана
        timing["нарезка"] = timing.get("нарезка", 0) + time.time() - t1
        # больше уместного звука (владелец 04.12): надписи, акценты, блик — поверх склеек и действий
        duck_ = getattr(p, "duck", None) or []
        if cfg.get("real_click") and not args.local:
            # владелец 22.12: щелчок — на каждом закрытии чехла, которое видит зритель
            live_click.place(p.sfx, p.props, p.segments, p.props.get("fps", 30), get_src, shots_by_id.get,
                             log=lambda m: print(m, flush=True))
        timed_ = []
        if told(p) and getattr(p, "bpm", None):
            # надписи истории: ответ — в долю, точка — на щелчок, чехол проходит перед буквами; камера и щелчок уже посчитаны
            try:
                timed_ = lines_mod.assign(p.props, p.segments, p.sfx, float(p.bpm))
                p.text_motion = lines_mod.presets(p.props)
                for c_, sg in zip(p.props["clips"], p.segments):       # маски для надписи за чехлом: нужны перед рендером
                    if c_.get("front") and not args.local:
                        hurry([f"lib3d/{c_['mask']}"] if c_.get("mask") else [])
                        for f_ in [] if c_.get("mask") else front_mod.files(sg.name, sg.src_start, sg.src_start + sg.src_dur):
                            drive.soon("download", f"{dcfg['state']}/{front_mod.FOLDER}", f_, WORK / front_mod.FOLDER / f_)
                print("  надписи: " + "; ".join(timed_ or ["как у ролика по шаблону"]), flush=True)
            except Exception as e:                       # noqa: BLE001 — анимация надписей не должна ронять монтаж
                print(f"  надписи: времена не посчитаны ({str(e)[:120]})", flush=True)
        if not timed_ and any((getattr(p, "script", None) or {}).get(k_) for k_ in ("bank", "story")):
            late_ = block2_mod.punch(p.props, p.sfx, 60.0 / float(p.bpm)) if getattr(p, "bpm", None) else 0.0
            if late_:
                print(f"  развязка: через {late_:.2f} с после склейки, вместе со щелчком", flush=True)
        # сцена с физикой (чехлы падают волной, чехол скользит по камню) звучит своими ударами из симуляции
        scene_sound.add(p.sfx, p.props["clips"], p.segments, p.props.get("fps", 30), sfx_dir, tag=name,
                        log=lambda m: print(m, flush=True))
        # хук: воздух разгоняется вместе со створкой, мягкий удар — когда видно, что внутри (владелец 24.12: «сильный хук»)
        scene_sound.hook(p.sfx, p.props["clips"], sfx_dir, tag=f"{name}-{(getattr(p, 'script', None) or {}).get('id')}", log=lambda m: print(m, flush=True), fps=p.props.get("fps", 30))
        # 3D-переход (render3d/transitions) — удары, шелест и щелчок его чехлов из того же движения
        scene_sound.sweeps(p.sfx, p.props.get("sweeps"), p.props.get("fps", 30), sfx_dir, tag=name,
                           log=lambda m: print(m, flush=True))
        p.sfx = sfx_plan.enrich(p.props, p.sfx, p.props.get("fps", 30), hard_stop=duck_[0] if duck_ else None)
        # владелец 17.12: звук на каждой склейке — чаще «вжух», иногда затвор / флеш
        p.sfx = sfx_plan.transitions(p.props, p.sfx, p.props.get("fps", 30), hard_stop=duck_[0] if duck_ else None)
        p.sfx = tune_mod.hush(p.sfx, tune_rules(p))         # спокойная музыка — склейки без «вжуха»
        if getattr(p, "block2", False):
            # Блок 2: звук только на событиях (склейка, щелчок/магнит, 3D-переход, карточка), не больше sfx_max
            n0_ = len(p.sfx)
            p.sfx = block2_mod.events_only(p.sfx, ctx.block2["sfx_max"])
            print(f"  SFX (Блок 2): {len(p.sfx)} звуков на событиях из {n0_} предложенных", flush=True)
        # владелец 16.12: «SFX перегружен и повторяются» — файлы прошлых 3 дней в конце очереди; 17.12: звуки склеек
        # обязательны, лимит 1 на 3 с — только для мелких звуков надписей
        recent_sfx = {f_ for d_ in used_all.get("days", [])[-3:] for f_ in d_.get("sfx", [])}
        p.sfx = mix.pick(lib, p.sfx, rng, duration=p.props["durationInFrames"] / p.props.get("fps", 30),
                         recent=recent_sfx)
        need_ = [f_ for f_ in dict.fromkeys(c["file"] for c in p.sfx) if not (sfx_dir / f_).exists()]
        for f_ in need_:                                  # сразу все: по одному каждый ждал бы своей минуты
            drive.soon("download", dcfg["sfx"], f_, sfx_dir / f_, file_id=sfx_ids.get(f_))
        for c in p.sfx:
            if not (sfx_dir / c["file"]).exists():
                try:
                    drive.download(dcfg["sfx"], c["file"], sfx_dir / c["file"], file_id=sfx_ids.get(c["file"]))
                except drive.DriveError as e:                # без звука ролик всё равно собираем
                    print(f"  SFX «{c['file']}» не скачался: {e}", flush=True)
        p.sfx = [c for c in p.sfx if (sfx_dir / c["file"]).exists()]
        voice_ = None
        if (getattr(p, "voice", None) or {}).get("on"):
            # все щелчки и звуки уже на местах: фразы встают вокруг них, а не наоборот (planner/voice)
            try:
                p.voice["line"] = voice_mod.timeline(p.props, p.sfx, p.take, say)
                p.voice["speed"] = p.voice["line"]["speed"]
                voice_ = voice_mod.cues(p.voice["line"], p.take, say)
            except Exception as e:                       # noqa: BLE001
                p.voice = {"on": False, "fit": p.voice.get("fit"), "why": f"не поместился: {str(e)[:160]}"}
        d = out_root / name
        d.mkdir(parents=True, exist_ok=True)
        t1 = time.time()
        print(f"  рендер {name}…", flush=True)
        # гибрид: клипы без фона из 3D-библиотеки → public/ (сцены и 3D-пролёты на склейках)
        for st_ in (p.props.get("stages") or []) + (p.props.get("sweeps") or []):
            for key_ in ("src", "bg"):                     # клип чехла и плита студийной декорации
                if st_.get(key_) and not (REMOTION / "public" / st_[key_]).exists():
                    (REMOTION / "public" / st_[key_]).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(get_src(st_[key_]), REMOTION / "public" / st_[key_])
        if (cfg.get("hybrid") or {}).get("match_leather"):
            # 3D-чехол рядом с настоящим — в тоне настоящего (render3d/leather); съёмка не меняется
            t2_ = time.time()
            p.tone_memo = getattr(p, "tone_memo", {})
            try:
                p.tone3d = leather_mod.montage(p.props, p.segments, REMOTION / "public", p.color,
                                               lambda n_: (picks_mod.VIRTUAL.get(n_) or {}).get("of", n_), p.tone_memo,
                                               log=lambda m: print(m, flush=True))
            except Exception as e:                       # noqa: BLE001 — тон — украшение: из-за него ролик дня не срывается
                p.tone3d = []
                print(f"  тон 3D-чехла: не подогнан ({type(e).__name__}: {str(e)[:120]})", flush=True)
            timing["тон 3D"] = timing.get("тон 3D", 0) + time.time() - t2_
        if timed_:
            # руки и чехол перед буквами вырезаются последними, уже в подогнанном тоне: вырезанный раньше, сырой чехол ложился
            # поверх покрашенного плана, и на скрытой склейке сцены кожа и фольга меняли цвет рывком (проба 24.12)
            try:
                front_matte(p, REMOTION / "public", lambda f: drive.download(
                    f"{dcfg['state']}/{front_mod.FOLDER}", f, WORK / front_mod.FOLDER / f), lambda f: get_src(f"lib3d/{f}"))
            except Exception as e:                       # noqa: BLE001 — без вырезки надпись просто поверх чехла
                print(f"  надпись за чехлом: нет ({str(e)[:120]})", flush=True)
        more_ = tune_mod.split(p.props, getattr(p, "extra", None))
        if more_:
            print(f"  энергичная музыка: добавлено склеек внутри дубля — {more_}", flush=True)
        if lead_ := problem_mod.put(p):
            print(f"  начало с проблемы: {problem_mod.name(p.opener['id'])}, {lead_:.2f} с до чехла", flush=True)
        silent = render(p.props, COMP_ID[p.template], d / "_silent.mp4", cfg)
        timing["рендер"] = timing.get("рендер", 0) + time.time() - t1
        p.quality = {"engines": [], "clips": p.quality_clips}
        if quality_on and qcfg.get("master_export", True):
            # движки качества §2.1: промежуточный файл → один проход x264 с тегами BT.709; VMAF против него
            ta_ = time.time()
            try:
                mres = export_mod.master(silent, d / "_master.mp4", cfg, check=qa_time["s"] < qa_limit,
                                         log=lambda m: print(m, flush=True))
                silent.unlink(missing_ok=True)
                silent = (d / "_master.mp4").rename(silent)
                p.quality.update(mres)
                p.quality["engines"].append("master_x264")
                print(f"  мастер-экспорт: crf {mres['crf']}, {mres['metric']} {mres['score']}, "
                      f"{mres['bitrate_kbps']} кбит/с, {mres['size_mb']} МБ, {mres['time_s']} с", flush=True)
            except Exception as e:                       # noqa: BLE001 — без мастера ролик всё равно выходит
                p.quality["master_error"] = str(e)[:200]
                print(f"  мастер-экспорт не вышел ({str(e)[:120]}) — беру промежуточный файл", flush=True)
            qa_add(time.time() - ta_)
        if args.quality_compare and quality_on and not daily:
            # «до / после» (§9): тот же монтаж старым путём — нарезка без чистки, рендер JPEG 95 + 14 Мбит/с
            try:
                ta_ = time.time()
                import copy
                from render import compare as compare_mod
                lp = copy.deepcopy(p.props)
                from planner import script_video as sv_
                sv_.apply_fallback(lp)                   # «до» — без «текста за чехлом» (обычная раскладка)
                first_l = None
                for k_, (sg, clip) in enumerate(zip(p.segments, lp["clips"])):
                    rel = f"clips/L{clip_no[0]}_{k_}.mp4"
                    if sg.reverse and first_l:
                        media.reverse_head(REMOTION / "public" / first_l, sg.src_dur, REMOTION / "public" / rel,
                                           cfg["render"]["crf"])
                    else:
                        media.cut(local_src[sg.name], sg.src_start, sg.src_dur, REMOTION / "public" / rel,
                                  cfg["render"]["fps"], cfg["render"]["crf"], sg.hdr, sg.bbox,
                                  cfg["render"]["hdr_tonemap"], stabilize=sg.stabilize, reverse=sg.reverse,
                                  zoom=sg.zoom)
                    first_l = first_l or rel
                    clip["src"] = rel
                old_cfg = {**cfg, "quality": {**(cfg.get("quality") or {}), "enabled": False}}
                legacy = render(lp, COMP_ID[p.template], d / "_legacy.mp4", old_cfg)
                pb, pa = export_mod.probe(legacy), export_mod.probe(silent)
                st_ = sum(1 for c in p.quality_clips if c.get("stabilized"))
                dn_ = sum(1 for c in p.quality_clips if c.get("denoised"))
                tb_ = getattr(p, "text_behind", None) or {}
                foc_ = []
                if tb_.get("applied") and p.props.get("screens"):
                    # этап C: первая строка — надпись хука, «до» поверх чехла, «после» за чехлом
                    sc_ = p.props["screens"][0]
                    tr_ = sc_.get("textRect") or [120, 300, 960, 500]
                    fps_c = p.props.get("fps", 30)
                    foc_.append(((sc_["from"] + 0.7 * sc_["durationInFrames"]) / fps_c,
                                 (tr_[0] + tr_[2]) // 2, tr_[3]))
                compare_mod.sheet(legacy, silent, WORK / f"q_compare_{name}.jpg", title=name, focus=foc_,
                                  after_label="AFTER (stage A + C)" if foc_ else "AFTER (stage A)", notes=(
                    f"{pb['bitrate'] // 1000} kbps, {pb['size'] / 1e6:.1f} MB\ncolor {pb['matrix']}/{pb['range']}\n"
                    f"stab: old rule ({sum(1 for sg in p.segments if sg.stabilize)} clips)",
                    f"{pa['bitrate'] // 1000} kbps, {pa['size'] / 1e6:.1f} MB, {p.quality.get('metric')} "
                    f"{p.quality.get('score')}\ncolor {pa['matrix']}/{pa['range']}\n"
                    f"stab {st_} / denoise {dn_} clips"
                    + ("\ntext behind case (SAM 2.1)" if (getattr(p, "text_behind", None) or {}).get("applied") else "")))
                p.quality["compare"] = {"before_kbps": pb["bitrate"] // 1000, "before_mb": round(pb["size"] / 1e6, 2),
                                        "before_color": f"{pb['matrix']}/{pb['range']}"}
                legacy.unlink(missing_ok=True)
                print(f"  сравнение до/после: work/q_compare_{name}.jpg ({time.time() - ta_:.0f} с)", flush=True)
            except Exception as e:                       # noqa: BLE001 — сравнение не должно ронять тест
                print(f"  сравнение до/после не вышло: {str(e)[:200]}", flush=True)
        if getattr(p, "text_behind", None):
            p.quality["text_behind"] = p.text_behind
            if p.text_behind.get("applied"):
                p.quality["engines"].append("sam2.1")
        if any(c.get("stabilized") for c in p.quality_clips):
            p.quality["engines"].append("vidstab")
        if any(c.get("denoised") for c in p.quality_clips):
            p.quality["engines"].append("hqdn3d")
        clean_ = None
        if getattr(p, "script", None) and p.script.get("clean_source_audio") and p.audio_mode == "sfx_only":
            # владелец 16.12: «делай видео только с музыкой, не надо там много отдельных файлов» — clean-версию
            # (SFX + живой звук) собираем, только если ролик сам без музыки
            # праздники (docs/xmas-2026.md): clean — SFX + живой звук исходника под каждым планом;
            # владелец 14.12 «добавь музыку» — рядом и версия с музыкой (она рекомендуемая)
            fps_ = p.props.get("fps", 30)
            src_ = [{"path": get_src(sg.name), "start": sg.src_start, "dur": sg.src_dur, "at": c_["from"] / fps_}
                    for sg, c_ in zip(p.segments, p.props["clips"]) if not sg.reverse]
            try:
                clean_ = mix.render_clean(p.sfx, sfx_dir, p.duration_s, d / "_audio_clean.wav", src_)
                mix.mux(silent, d / "_audio_clean.wav", d / "video_clean.mp4")
            except (subprocess.SubprocessError, OSError) as e:   # clean — дополнительная версия, ролик не держит
                clean_ = None
                print(f"  версия clean не собрана ({type(e).__name__}: {str(e)[:120]}); "
                      f"SFX: {', '.join(c['file'] for c in p.sfx)}", flush=True)
        if getattr(p, "script", None) and p.audio_mode == "sfx_only" and clean_ is not None:
            shutil.copy2(d / "_audio_clean.wav", d / "_audio.wav")
            audio = clean_
        elif getattr(p, "script", None) and p.audio_mode == "sfx_only":
            audio = mix.render(p.sfx, sfx_dir, p.duration_s, d / "_audio.wav")      # без музыки — только SFX
        else:
            audio, plain_ = None, [dict(c_) for c_ in p.sfx] if voice_ else []
            if voice_:
                try:
                    audio = music_mod.render(p.track, p.track_path, p.sfx, sfx_dir, p.duration_s, d / "_audio.wav", voice=voice_)
                    p.voice["mix"] = audio["voice"]
                    if trial and trial.get("pair"):      # тот же ролик без голоса — рядом, для сравнения
                        music_mod.render(p.track, p.track_path, [dict(c_) for c_ in plain_], sfx_dir, p.duration_s, d / "_audio_plain.wav",
                                         duck=getattr(p, "duck", None))
                        mix.mux(silent, d / "_audio_plain.wav", d / voice_mod.PLAIN)
                except Exception as e:                   # noqa: BLE001 — ролик без голоса лучше, чем день без ролика
                    print(f"  голос: не свёлся ({type(e).__name__}: {str(e)[:120]}) — ролик без него", flush=True)
                    p.voice, p.sfx[:], audio = {"on": False, "fit": p.voice.get("fit"), "why": "не свёлся с музыкой"}, plain_, None
            if audio is None:
                audio = music_mod.render(p.track, p.track_path, p.sfx, sfx_dir, p.duration_s, d / "_audio.wav",
                                         duck=getattr(p, "duck", None))
            if getattr(p, "voice", None):
                print(f"  {voice_mod.line(p.voice)}", flush=True)
            for c_ in audio.get("clicks") or []:           # владелец 22.12: щелчок слышно поверх музыки
                print(f"  щелчок на {c_['t']:.2f} с: в готовом звуке {c_['over']:+.1f} дБ к самому громкому удару "
                      f"музыки рядом", flush=True)
        final = mix.mux(silent, d / "_audio.wav", d / "video.mp4")
        if getattr(p, "tuned", None):
            # по готовому файлу, а не по плану: сведение и AAC могли сдвинуть звук
            late_ = None
            try:
                y_, sr_ = music_mod.load(p.track_path)
                late_ = accents_mod.lag(final, y_, sr_, p.track.start_s, p.duration_s)
            except Exception as e:                       # noqa: BLE001 — замер не держит ролик
                print(f"  музыка и переходы: звук файла не сверен ({type(e).__name__}: {str(e)[:80]})", flush=True)
            p.hits = tune_mod.hits(p.props, p.track.marks, p.sfx, p.props.get("fps", 30), late_ or 0.0)
            p.tune_lines = [tune_mod.line(p.hits) + (f"; звук в файле {late_ * 1000:+.0f} мс к плану" if late_ is not None else "; по плану, файл не сверен")] \
                if p.tuned["weight"] else []
            if p.tuned["kind"]:
                p.tune_lines.append(tune_mod.pace_line(p.track.feel, p.tuned, p.props, p.props.get("fps", 30)))
            for x_ in p.tune_lines:
                print(f"  {x_}", flush=True)
        errs = probe_ok(final, "promote" if p.purpose == "promote" else p.template)
        errs += tail_black(final)
        fps_ = p.props.get("fps", 30)
        dark_ = [(c["from"] / fps_, (c["from"] + c["durationInFrames"]) / fps_) for c in p.props["clips"]
                 if str(c.get("lib3d", "")).startswith("dark_")]
        errs += edge_bands(final, fps_, dark_)
        if (p.props.get("endFrame") or {}).get("card") and p.segments:
            from planner.script_video import card_covered
            errs += card_covered(_frames(final, list(range(-31, 0, 6)))[0], p.props["endFrame"], p.segments[-1].color)
        # HyperFrames: независимый взгляд на готовый файл — склейки и где на кадре текст (замечания в отчёт)
        try:
            from qc import hf_check
            hf = hf_check.check(final, p.props)
            p.hf = hf
        except Exception as e:                           # noqa: BLE001 — проверка не должна ронять ролик
            print(f"  HyperFrames: {e}", flush=True)
        if getattr(p, "motion_style", None):
            # Apple motion: проверки §7 по таймлайну анимаций; timeline.json — в артефакт Actions, не в Done
            from planner import motion as motion_mod
            fps_m = p.props.get("fps", 30)
            unit_m = getattr(p, "unit", None) or 0.5
            m_errs, m_warns = motion_mod.qc(p.props, fps_m, unit_m, p.text_motion, getattr(p, "cut_angles", None))
            errs += m_errs + motion_mod.static_runs(final, fps_m)
            still_ = motion_mod.held_frames(final, p.props["clips"], fps_m)
            for n_ in still_:
                print(f"  ⚠ {n_}", flush=True)
            p.notes = list(getattr(p, "notes", []) or []) + m_warns + still_
            (WORK / f"timeline_{name}.json").write_text(json.dumps({
                "motion_style": p.motion_style, "text_motion": p.text_motion,
                "text": motion_mod.timeline(p.props["screens"], fps_m),
                "camera": [{"clip": i, "from": c["from"], "frames": c["durationInFrames"], "pushIn": c.get("pushIn"),
                            "curve": "move", **(c.get("camera") or {})} for i, c in enumerate(p.props["clips"])],
                "cuts": getattr(p, "cut_angles", []), "render_s": round(timing.get("рендер", 0), 1)},
                ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                motion_mod.curves_png(json.loads((WORK / f"timeline_{name}.json").read_text(encoding="utf-8")),
                                      p.props["durationInFrames"], fps_m, WORK / f"curves_{name}.png")
            except Exception as e:                       # noqa: BLE001
                print(f"  график кривых: {e}", flush=True)
        errs += audio_ok(final)
        errs += text_timeline(p.props, gaps=not getattr(p, "block2", False))
        sc0 = p.props["screens"][0] if p.props["screens"] else None
        if not sc0 or sc0["from"] != 0 or sc0.get("animateIn"):
            errs.append("хук не виден целиком на кадре 0")
        endf = p.props.get("endFrame")
        most = 0.3 if (endf or {}).get("cta") else 0.2           # с кнопкой «Link in bio» карточку читают дольше
        if endf and endf["durationInFrames"] > most * p.props["durationInFrames"] + 1:
            errs.append(f"финал {endf['durationInFrames'] / p.props['durationInFrames'] * 100:.0f} % > {most * 100:.0f} %")
        # ролики дня различаются (fix-01 §1): ≤ 1 общего отрезка, разные первые планы и шаблоны, SSIM середины < 0.8
        mid, _ = _frames(final, [p.props["durationInFrames"] // 2])
        for prev in results:
            q = prev["plan"]
            grp = lambda x: (getattr(x, "script", None) or {}).get("compare_group")       # noqa: E731
            if grp(p) and grp(q):
                continue                                 # тест сравнения (apple ↔ native): не ролики одного дня
            shared = sum(1 for a in p.segments for b in q.segments if a.name == b.name and not a.reverse
                         and not b.reverse and not a.shot_id.endswith("#loop") and not b.shot_id.endswith("#loop") and a.src_start < b.src_start + b.src_dur and b.src_start < a.src_start + a.src_dur)
            if shared > 1:
                errs.append(f"с роликом {prev['folder']} общих отрезков {shared} > 1")
            if q.first_shot == p.first_shot:
                errs.append(f"тот же первый план, что в {prev['folder']}")
            if getattr(p, "script", None) and getattr(q, "script", None):
                vp_a, vp_b = p.script.get("visual_pack") or {}, q.script.get("visual_pack") or {}
                if sum(vp_a.get(k_) != vp_b.get(k_) for k_ in set(vp_a) | set(vp_b)) < 3:
                    errs.append(f"визуальный пакет отличается от {prev['folder']} меньше чем в 3 полях")
                tm_a, tm_b = set(getattr(p, "text_motion", []) or []), set(getattr(q, "text_motion", []) or [])
                if tm_a and tm_b and len(tm_a ^ tm_b) < 3:
                    errs.append(f"пресеты текста отличаются от {prev['folder']} меньше чем 3 (Apple motion §3.1)")
            elif q.purpose == p.purpose and q.template == p.template and len(cfg["templates"]["premium"]) > 1:
                errs.append(f"тот же шаблон, что в {prev['folder']}")
            if mid and prev.get("mid") is not None:
                ss = ssim_frames(mid[0], prev["mid"])
                if ss >= 0.8:
                    errs.append(f"середина похожа на {prev['folder']} (SSIM {ss:.2f} ≥ 0.8)")
        for lid, (target, color, idx) in landing_targets.items():
            # картинка посадки — в отчёт (видно, куда сел 3D-чехол и где чехол в плане B)
            res = pose3d.landing(final, idx, color, target, debug=WORK / f"land_{name}.jpg")
            p.checks.setdefault("3d_landing", []).append(res)
            print(f"  3d_landing: IoU {res['iou']}, угол {res.get('angle_diff')}°", flush=True)
            if not res["ok"]:
                errs.append(f"3D-переход не попал в план B (IoU {res['iou']} < 0.8 или угол > 5°)")
        for tr_ in (getattr(p, "trans_removed", None) or []) if getattr(p, "script", None) else []:
            # владелец 16.12: «не было 3D-анимации» — переход, убранный из-за позы чехла, тоже повод для новой попытки
            errs.append(f"3D-переход не попал в план B (поза не определилась — {tr_})")
        # праздничный план заканчивается CTA (docs/xmas-2026.md 3.2), лупа нет — разрыв не проверяем
        # хук-доказательство (Блок 1) — без лупа (planner/proof.reshape): шов не проверяем, его нет
        no_loop_ = getattr(p, "script", None) and not any(x.get("role") == "loop" for x in p.shots)
        if p.purpose == "organic" and not (getattr(p, "script", None) or {}).get("locked_text") and not no_loop_:
            ss = loop_ssim(final)
            p.checks["loop_ssim"] = ss
            if ss < 0.85:
                errs.append(f"луп разорван (SSIM {ss:.2f} < 0.85)")
        for k in ("world_consistency", "hands_consistency", "color_consistency", "text_shot_match", "inside_early",
                  "3d_share_ok", "3d_not_first", "reading_time_ok", "cuts_on_beats"):
            if k in p.checks and not p.checks[k]:
                errs.append(f"план: {k}")
        sheet = WORK / f"contact_{name}.jpg"
        contact(final, sheet, screens=p.props["screens"])
        if p.props.get("threeD"):
            import cv2
            import numpy as np
            idxs = []
            for l in p.props["threeD"]:
                f0, f1 = l["from"], l["from"] + l["durationInFrames"]
                if l["type"] == "fly":
                    n_ = l["durationInFrames"]
                    idxs += [f0 + round(n_ * k) for k in (0.12, 0.3, 0.5, 0.66, 0.72, 0.85)]
                elif l["type"] in worlds.TRANS_LAYERS:
                    idxs += list(range(f0 - 2, f1 + 3))         # переход — каждый кадр (раскадровка по одному)
                elif l["type"] in ("two_colours", "profile", "hero_spin", "float"):
                    # раскадровка 3D-плана: до, вход (кросс-фейд), середина, стоп, выход, после
                    idxs += [f0 - 2, f0 + 1, f0 + 4, (f0 + f1) // 2, f1 - 6, f1 - 2, f1 + 2]
                else:
                    idxs += [f0 + l["durationInFrames"] // 2]
            idxs = [max(0, min(p.props["durationInFrames"] - 1, i)) for i in idxs]
            fr, _ = _frames(final, idxs)
            if fr:
                tiles = [cv2.resize(f, (216, 384)) if len(fr) > 14 else cv2.resize(f, (360, 640)) for f in fr]
                per = 10 if len(fr) > 14 else len(tiles)
                while len(tiles) % per:
                    tiles.append(np.full_like(tiles[0], 255))
                sheet3d = np.vstack([np.hstack(tiles[i:i + per]) for i in range(0, len(tiles), per)])
                cv2.imwrite(str(WORK / f"3d_{name}.jpg"), sheet3d,
                            [cv2.IMWRITE_JPEG_QUALITY, 85])
        vq = None
        cap = spend_cap
        if vision_usage is not None and vision_usage.cost_usd >= cap and not vision_off["why"]:
            vision_off["why"] = f"лимит расходов на запуск ${cap:.2f}"        # кредит не уходит на повторы
        dir_done = False
        if use_director and getattr(p, "script", None) and director_client is not None:
            vq = run_director(p, final, name, errs)
            if vq is not None and "_off" in vq:
                vq = None                                    # режиссёр выключен (лимит/сбой) → проверка как раньше
            else:
                dir_done = True
        if dir_done:
            pass
        elif daily_quiet:
            pass                                             # без Claude по настройке qc.daily_vision = false
        elif vision_off["why"] and (vision_client is not None or args.no_vision):
            errs.append(f"визуальная проверка не выполнена ({vision_off['why']}) — посмотрите ролик сами")
        elif vision_client is not None:
            try:
                segs = (getattr(p, "three", {}) or {}).get("segment") or []
                tr = (getattr(p, "three", {}) or {}).get("transition")
                intent = ("A 3D model of the same case (rendered, not filmed) is used intentionally: " + (
                          {"fly": "a quick fly-through transition", "t_spin_match": "a 3D spin transition that lands on the real case",
                           "t_flip_profile": "a 3D flip-to-edge transition that lands on the real case",
                           "t_tumble": "a 3D forward tumble (head over heels) that lands on the real case",
                           "t_spiral": "a 3D in-plane spiral with a short pull-back that lands on the real case",
                           "t_toss": "the case is tossed up, turns once and lands on the real case",
                           "t_push_through": "the camera pushes into the leather texture to change location",
                           "t_drop_in": "the case drops in and lands on the real case"}.get(tr, "") if tr else "")
                          + (" and a slow 3D turn on paper in the price card"
                             if (p.props.get("endFrame") or {}).get("price") else "") + ". "
                          if getattr(p, "uses3d", False) else "") + \
                    ("Short 3D shots inside the video are intentional: " + ", ".join(
                        {"s_two_colours": "both colours side by side (3D, text 'Two colours.')",
                         "s_profile": "the case turning to its edge with a thin callout line (3D, text 'Ultra-slim.')",
                         "s_hero_spin": "the case slowly turning upright (3D)",
                         "s_float_callouts": "the case floating with two labelled callout lines (3D)",
                         "hero_reveal": "the camera pulls out from a macro of the case edge to the whole case (3D, light studio)",
                         "light_line": "a line of light travels along the case edge (3D, light studio)"}.get(x, x)
                        for x in segs) + ". They are staged on a light studio set (travertine plinth, stone blocks, "
                        "ceramic and brass spheres, a vase with a dried branch, linen) — an intentional product still life, "
                        "not a location change. " if segs else "") + \
                    {"p_gloves_pov": "one world: white gloves on grey; one colour; open → close → edge → on palm → loop",
                          "p_studio_to_life": "studio paper, then ONE planned change to street with bare hands "
                                              "(text 'Made to carry.'), then back to the first frame (loop)"}.get(p.template, "")
                sc0 = getattr(p, "script", None) or {}
                mixed_ = bool(sc0.get("mix"))
                relax_ = ({"one_location", "shots_feel_continuous"} if mixed_ or moves_place(p) else set()) | \
                    ({"hook_states_benefit"} if sc0.get("locked_text") or sc0.get("bank") else set())
                if sc0.get("bank"):
                    intent += " " + bank_mod.NOTE
                intent += "".join(" " + n_ for n_ in shot_notes(p))
                if any(c_.get("size") for c_ in getattr(p, "cast", None) or []):
                    intent += " " + vision_check.SIZE_NOTE            # план масштаба владельца (IMG_1951)
                vq = vision_check.check(sheet, p.purpose, vision_client, vision_usage, intent, relax_, mixed_)
                if vq.get("advisory"):
                    print(f"  визуально (замечания, не ошибки): {', '.join(vq['advisory'])}", flush=True)
                lessons_new.append({"day": today_s, "failed": list(vq.get("failed") or []),
                                    "issues": list(vq.get("issues") or [])[:4], "mixed": mixed_})
                if not vq["pass"]:
                    errs.append("визуально: " + ", ".join(vq["failed"]))
            except Exception as e:                       # noqa: BLE001 — нет ответа → ролик всё равно собираем
                print(f"  визуальная проверка: {e}", flush=True)
                why = "закончился кредит Anthropic" if "credit balance" in str(e) else "API Claude не ответил"
                if "credit balance" in str(e):
                    vision_off["why"] = why
                errs.append(f"визуальная проверка не выполнена ({why}) — посмотрите ролик сами")
        for tmp in (silent, d / "_audio.wav", silent.with_suffix(".props.json")):
            tmp.unlink(missing_ok=True)
        (WORK / "plans").mkdir(exist_ok=True)
        (WORK / "plans" / f"{name}.json").write_text(json.dumps(
            {"props": p.props, "shots": getattr(p, "shots", []), "checks": p.checks, "visual": vq,
             "script": getattr(p, "script", None), "cast": getattr(p, "cast", None), "notes": p.notes,
             "errors": errs}, ensure_ascii=False, indent=1, default=str))
        print(f"{name}: {p.duration_s:.1f} с, хук {p.hook_id}, ошибок {len(errs)}", flush=True)
        return {"folder": name, "plan": p, "audio": audio, "errors": errs, "visual": vq,
                "mid": mid[0] if mid else None, "quality": getattr(p, "quality", None)}

    # визуальная проверка (Claude): нужен ключ; без него — только технические проверки
    vision_client = vision_usage = None
    vision_off = {"why": None}                          # кредит закончился → больше не спрашиваем Claude в этом запуске
    daily_quiet = args.mode == "daily" and not cfg["qc"].get("daily_vision", False)
    if daily_quiet:
        # ежедневный запуск без Claude (владелец 01.12 утвердил модель; кредит не тратим): ролики без визуальной
        # проверки не помечаются _CHECK — _CHECK только при настоящих ошибках (техника, план монтажа, похожесть)
        args.no_vision = True
    if args.no_vision:
        vision_off["why"] = "тестовый запуск без Claude"
    # общий лимит Claude на день и месяц — на все запуски вместе (журнал _autoedit_state/agents_budget.json)
    from covers.budget import gate as spend_gate, left_today
    spend_cap = cfg["claude"].get("max_usd_per_run", 0.25)
    if not args.local and not args.no_vision:
        bud_, why_ = spend_gate(cfg, drive.read_json(f"{dcfg['state']}/agents_budget.json", {}))
        if why_:
            print(f"  визуальная проверка выключена: {why_}", flush=True)
            args.no_vision = True
            vision_off["why"] = why_
        else:
            spend_cap = min(spend_cap, left_today(cfg, bud_))
            print(f"  Claude: сегодня ${bud_.today:.3f}, за месяц ${bud_.spent:.2f} из ${bud_.limit:.2f}; "
                  f"на этот запуск не больше ${spend_cap:.2f}", flush=True)
    if not args.local and not args.no_vision:
        try:
            from analyze import vision as vis
            vision_client = vis.make_client()
            # по ценам модели проверки (Sonnet): вызовы Haiku (углы 3D) считаются с запасом — лимит не перерасходуется
            cc_ = cfg["claude"]
            vision_usage = vis.Usage(cc_.get("qc_model") or cc_["model"],
                                     cc_.get("qc_price_in_per_m", cc_["price_in_per_m"]),
                                     cc_.get("qc_price_out_per_m", cc_["price_out_per_m"]))
        except Exception as e:                           # noqa: BLE001
            print(f"  визуальная проверка недоступна: {e}", flush=True)

    # режиссёр-контролёр (ИИ-агенты, задание 17.12 §2.3): ≤ 2 вызова на ролик, машинные правки, ≤ 1 пересборка
    director_client = director_spend = None
    director_calls: dict = {}
    if use_director and not args.local:
        try:
            from agents import llm as llm_a
            director_client = llm_a.make_client()
            director_spend = llm_a.Spend(cfg, drive.read_json(f"{dcfg['state']}/agents_budget.json", {}))
            print("  режиссёр-контролёр включён (Sonnet, ≤ 2 вызова на ролик)", flush=True)
        except Exception as e:                           # noqa: BLE001 — без режиссёра — проверка как раньше
            print(f"  режиссёр недоступен: {str(e)[:120]}", flush=True)

    def run_director(p, final, name: str, errs: list) -> dict | None:
        from agents import llm as llm_a
        sid = p.script["id"]
        if director_calls.get(sid, 0) >= int(agents_cfg.get("director_max_calls", 2)):
            errs.append("режиссёр: лимит вызовов на ролик — пересборку не смотрел")
            return None
        try:
            sheets = vision_check.beat_sheets(final, p.props["clips"], WORK / f"dir_{name}", busy=tr3d_mod.busy(p.props))
            director_calls[sid] = director_calls.get(sid, 0) + 1
            locked_ = bool(p.script.get("locked_text") or p.script.get("bank"))
            codes_ = "; ".join(errs) or "все проверки кода прошли"
            cast_ = getattr(p, "cast", None) or []
            if any(c_.get("size") for c_ in cast_):
                codes_ += "; " + vision_check.SIZE_NOTE
            if p.script.get("bank"):
                codes_ += "; " + bank_mod.NOTE
            elif locked_:
                codes_ += ("; on-screen texts are the owner's fixed holiday copy: do not judge the hook wording, "
                           "never request shorten_text")
            codes_ += "".join("; " + n_ for n_ in shot_notes(p))
            r_ = vision_check.direct(sheets, vision_check.text_timeline(p.props), vision_check.script_lines(p.script, cast_),
                                     codes_, director_client, director_spend, cfg)
            if locked_:
                # праздничный план (раздел 5): формулировку хука не судим и не укорачиваем — как relax у простой
                # проверки; единственная претензия к тексту, который менять нельзя, — не повод для пересборки
                hook_only_ = "hook_states_benefit" in r_["failed"] and len(r_["failed"]) == 1
                r_["failed"] = [k_ for k_ in r_["failed"] if k_ != "hook_states_benefit"]
                r_["fixes"] = [f_ for f_ in r_["fixes"] if f_.get("op") != "shorten_text"]
                if hook_only_ and not r_["pass"]:
                    r_["pass"] = True
            if moves_place(p):
                # смена места после хука-доказательства задумана (владелец 19.12 разрешил мешать места) — как relax у
                # простой проверки: одна эта претензия — не повод для пересборки и пометки «не публиковать»
                jump_only_ = bool(r_["failed"]) and set(r_["failed"]) <= {"one_location", "shots_feel_continuous"}
                r_["failed"] = [k_ for k_ in r_["failed"] if k_ not in ("one_location", "shots_feel_continuous")]
                if jump_only_ and not r_["pass"]:
                    r_["pass"] = True
        except (llm_a.AgentOff, llm_a.AgentFailed) as e:
            print(f"  режиссёр: {e}", flush=True)
            return {"_off": str(e)}
        except Exception as e:                           # noqa: BLE001 — листы кадров не собрались
            print(f"  режиссёр: {type(e).__name__}: {str(e)[:120]}", flush=True)
            return {"_off": str(e)}
        print(f"  режиссёр: {'ПРОШЁЛ' if r_['pass'] else 'НЕ ПРОШЁЛ'} {r_['score']}/10; "
              f"{', '.join(r_['failed']) or '—'}; правки: "
              + ("; ".join(f"{f_['op']}(бит {f_['beat']})" for f_ in r_["fixes"]) or "—"), flush=True)
        for i_ in r_.get("issues", [])[:5]:
            print(f"     · {i_}", flush=True)
        lessons_new.append({"day": today_s, "failed": list(r_["failed"]), "issues": list(r_["issues"])[:4],
                            "mixed": bool(p.script.get("mix")), "by": "director"})
        if not r_["pass"]:
            errs.append("режиссёр: " + (", ".join(r_["failed"]) or f"оценка {r_['score']}/10"))
        return r_

    # --- 3D-модели чехла из Plaire／3D (по имени файла: cognac / black)
    models: dict[str, str] = {}
    try:
        if models_job:
            models, said_ = models_job.result()
            print("\n".join(said_), flush=True)
        if args.local and (REMOTION / "public" / "models").exists():
            for p3 in (REMOTION / "public" / "models").glob("*.glb"):
                col = "cognac" if "cognac" in p3.name else ("black" if "black" in p3.name else None)
                if col:
                    models[col] = f"models/{p3.name}"
    except Exception as e:                               # noqa: BLE001 — без 3D ролик всё равно собираем
        print(f"  3D-модели недоступны: {e}", flush=True)
    print(f"  3D-модели: {', '.join(models) or 'нет'}", flush=True)

    # --- ролики дня: каждый слот — до 3 попыток (раздел 13)
    c3 = cfg.get("3d", {})
    models = {c: m for c, m in models.items() if c in c3.get("enabled_colors", ["black", "cognac"])}
    # хуки, надписи, обложки, подписи и сценарии не повторяются за всю историю (владелец 02.12); когда банк
    # кончается — берутся самые давние (LRU): свободными остаются ~30 % самых старых
    week = [d for d in used_all.get("days", []) if d.get("date", "") >= f"{seen_on - dt.timedelta(days=7)}"]
    hist = used_all.get("days", [])

    def lru_avoid(key: str, pool: list[str], keep: float = 0.3) -> set:
        last = {}
        for i_, d_ in enumerate(hist):
            for x_ in d_.get(key, []):
                last[x_] = i_
        used_ = sorted((x for x in pool if x in last), key=lambda x: last[x])      # давние — первыми
        free_need = max(2, int(len(pool) * keep)) - (len(pool) - len(used_))
        return set(used_[max(0, free_need):]) if free_need > 0 else set(used_)
    hook_pool = [t["id"] for t in texts if t.get("kind") == "hook" and t.get("style") == "premium"]
    text_pool = [t["id"] for t in texts if t.get("kind") == "second"]
    ctx_avoid_hooks = lru_avoid("hooks", hook_pool)
    ctx_avoid_texts = lru_avoid("texts", text_pool, keep=0.4)
    used_captions = {x for d_ in hist for x in d_.get("captions", [])}
    two_days = [d for d in hist if d.get("date", "") >= f"{seen_on - dt.timedelta(days=2)}"]
    ctx_recent_shots = {x for d_ in two_days for x in d_.get("shots", [])}
    for d_ in two_days:                                   # старые записи без «shots»: план = файл#отрезок
        for sg_ in d_.get("segments", []):
            ctx_recent_shots.add(sg_.split("#")[0])
    used_scenarios = {x for d_ in hist[-30:] for x in d_.get("scenarios", [])}
    ctx_avoid_segments: dict = {}                           # отрезки дублей последних 3 дней (уникальность кадров)
    for d in recent:
        for sg_ in d.get("segments", []):
            try:
                fid, rng_ = sg_.rsplit("#", 1)
                a_, b_ = (float(x) for x in rng_.split("-"))
                ctx_avoid_segments.setdefault(fid, []).append((a_, b_))
            except ValueError:
                continue
    ctx_avoid_first = {f for d in recent for f in d.get("first_shots", [])}
    ctx_avoid_first |= {s_["shot"]["id"] for s_ in shots if s_["shot"].get("no_hook")}    # кадр владельца — не хук
    # те же штрафы по файлу (у дубля бывает несколько планов: IMG_1384 0–3 с и 3–6 с — для зрителя это один кадр)
    ctx_first_files = take_names((f for d in recent for f in d.get("first_shots", [])), shots)
    ctx_recent_files = take_names(ctx_recent_shots, shots)
    ctx = Ctx(shots, texts, rng, cfg["render"]["fps"], cfg["render"]["dissolve_frames"], models=models,
              first_files=ctx_first_files, recent_files=ctx_recent_files,
              avoid_hooks=set(ctx_avoid_hooks), avoid_first=set(ctx_avoid_first), avoid_texts=set(ctx_avoid_texts), avoid_segments=ctx_avoid_segments, recent_shots=ctx_recent_shots,
              new_from=cfg.get("edit", {}).get("new_worlds_from"),
              tunes=c3.get("material", {}), force3d=[],
              calm=cfg.get("edit", {}).get("style") == "calm",
              auto_profile3d=cfg.get("edit", {}).get("style") != "calm",
              trans3d_only=cfg.get("edit", {}).get("three_d") == "transitions",
              max3d_share=c3.get("max_share_of_duration", 0.3))
    # владелец 19.12: «ролик очень сильно похож на прошлый» — хук не из того же мира, что хук вчерашнего ролика
    # (оба предпросмотра открывались чехлом на белой бумаге); штраф тот же, что между роликами одного запуска
    world_of_take = {s_["file"]["id"]: (s_["shot"].get("vision") or {}).get("world") for s_ in shots}
    last_day = hist[-1] if hist and hist[-1].get("date", "") < f"{seen_on}" else {}
    ctx.run_hook_worlds |= {w_ for x in last_day.get("first_shots", []) if (w_ := world_of_take.get(x.split("#")[0]))}
    # «обучение монтажёра» (владелец 16.12): что проверка Claude находила в последних роликах — журнал
    # _autoedit_state/editor_lessons.json; доля ошибки за 14 последних роликов сдвигает выбор кадров (agents/caster)
    # без новых вызовов Claude
    today_s = tallinn_now().date().isoformat()
    lessons_new: list = []
    lessons_all = {} if args.local else drive.read_json(f"{dcfg['state']}/editor_lessons.json", {})
    from agents.lessons import rates as lesson_rates
    ctx.lessons = lesson_rates(lessons_all.get("items", []))
    # Блок 1 «ворота качества» (разбор 21.12, владелец: «делай по порядку»): карта кадров «внутри видно» и движения
    # (qc/inside, _autoedit_state/inside_map.json) → хук-доказательство и хук с движением — жёсткие фильтры.
    # Карты нет (локальный запуск, CLIP не встал) — ворота выключены, в отчёте об этом строка
    ctx.gates = None
    gates_note = "выключены (config qc.gates)"
    inside_lab = None
    if (cfg.get("qc") or {}).get("gates", False) and not args.local:
        try:
            from qc import inside as inside_mod
            imap_ = (drive.read_json(f"{dcfg['state']}/{inside_mod.MAP}", {}) or {}).get("shots") or {}
            t_ = time.time()
            n_new = 0
            # новые дубли размечает Claude (Haiku, ≈ $0.0005 за план) — только в пределах лимита дня и месяца
            if not args.no_vision:
                try:
                    inside_lab = inside_mod.Labeler.make(
                        cfg, cap_usd=min(spend_cap, float((cfg.get("qc") or {}).get("inside_usd_per_run", 0.05))))
                    n_new = inside_mod.ensure(shots, get_src, imap_, inside_lab,
                                              budget_s=float((cfg.get("qc") or {}).get("inside_budget_s", 300)))
                except Exception as e:                   # noqa: BLE001 — без новых меток: карта как есть
                    print(f"  карта «внутри видно»: новые планы не размечены ({type(e).__name__})", flush=True)
            if n_new:
                drive.write_json(f"{dcfg['state']}/{inside_mod.MAP}", {"v": inside_mod.VERSION, "shots": imap_})
            n_map = inside_mod.merge(shots, imap_)
            timing["карта «внутри видно»"] = time.time() - t_
            if n_map:
                ctx.gates = {"relaxed": False}
                gates_note = f"включены: карта кадров у {n_map} планов (досчитано {n_new})"
            else:
                gates_note = "выключены: карты кадров нет (разметка Claude недоступна?)"
        except Exception as e:                           # noqa: BLE001 — без карты монтаж как раньше, причина в отчёт
            gates_note = f"выключены: карта не построена ({type(e).__name__}: {str(e)[:100]})"
    print(f"  ворота качества: {gates_note}", flush=True)
    # бриф 20.12, часть A4: профиль стиля референсов влияет на монтаж только при style.enabled_bonus (иначе None —
    # ролик как раньше); жёсткие правила владельца (чехол в кадре, один стиль текста, без фильтров) главнее
    ctx.style_bias = None
    if (cfg.get("style") or {}).get("enabled_bonus") and not args.local:
        try:
            from planner.style_bias import bias_from
            ctx.style_bias = bias_from(cfg, drive.read_json(f"{dcfg['state']}/agents/style_profile.json", None))
            print(f"  стиль референсов в монтаже: {ctx.style_bias or 'профиля нет — без поправок'}", flush=True)
        except Exception as e:                           # noqa: BLE001 — без профиля монтаж как раньше
            print(f"  профиль стиля недоступен: {type(e).__name__}", flush=True)
    # 3D-библиотека Blender (этап E, владелец 16.12): фотореалистичные планы вместо Three.js на 3D-битах
    if c3.get("blender", {}).get("use_library", True):
        try:
            man3 = {} if args.local else drive.read_json(f"{dcfg['state']}/3d_library/manifest.json", {})
            from render3d.library_plan import daily_clips
            bc_ = c3.get("blender", {})
            twin_ = bool(bc_.get("twin") or (preview and bc_.get("twin_preview")))      # в тестовых прогонах — раньше
            ctx.lib3d = daily_clips(man3, twin_)
            story_mod.use(ctx.lib3d)
            if twin_:
                print(f"  новый 3D-чехол: {sum(k in (man3.get('twin') or {}) for k in ctx.lib3d)} клипов", flush=True)
        except Exception as e:                           # noqa: BLE001 — без библиотеки — Three.js, как раньше
            print(f"  3D-библиотека недоступна: {e}", flush=True)
        print(f"  3D-библиотека Blender: {len(ctx.lib3d)} клипов", flush=True)
    # гибрид (владелец 16.12, приёмы из Reference): сцены на цветном поле, выноски, тёмные вставки, финал с логотипом
    hyb_cfg = cfg.get("hybrid") or {}
    hybrid_on = bool(hyb_cfg.get("enabled")) and any(k.startswith("cut_float_") for k in ctx.lib3d) \
        and any(k.startswith("cut_drop_") for k in ctx.lib3d)
    hybrid_logo = None
    if hybrid_on:
        from render import logo as logo_mod
        hybrid_logo = None if args.local else logo_mod.fetch(hyb_cfg.get("logo_url", ""),
                                                             REMOTION / "public" / "brand_logo" / "plaire.png")
        print(f"  гибрид: включён; логотип — {'файл владельца' if hybrid_logo else 'векторный PLAIRE'}", flush=True)
    elif hyb_cfg.get("enabled"):
        print("  гибрид: в 3D-библиотеке ещё нет клипов без фона — ролики как раньше", flush=True)
    ctx.hybrid_on = hybrid_on                             # script_video: без 3D-битов — 3D даёт гибрид
    # 3D-перебивка перед закрытием чехла (22.12): в коротких сценариях сцене библиотеки не оставалось места
    ctx.cutaway = cutaway_mod.settings(cfg, preview) if hybrid_on else None
    # конец ролика (владелец 21.12 «Добавь конец»): карточка — логотип владельца (нет файла — векторный PLAIRE)
    # и сайт поверх последнего плана, на месте лупа (script_video.card_units)
    card_cfg = cfg.get("end_card") or {}
    ctx.end_card = None
    if card_cfg.get("enabled"):
        card_logo = hybrid_logo
        if card_logo is None and not args.local and hyb_cfg.get("logo_url"):
            from render import logo as logo_mod
            card_logo = logo_mod.fetch(hyb_cfg["logo_url"], REMOTION / "public" / "brand_logo" / "plaire.png")
        brand_ = json.loads((ROOT / "brand.json").read_text()).get("product") or {}
        cost_ = card_cfg.get("price") or {}               # цена и доставка (владелец 01.01): пока — только в пробах
        cost_ = bool(cost_.get("enabled") or (trial and cost_.get("preview")))
        ctx.end_card = {"site": brand_.get("site") or "", **({"cost": brand_["price"], "ship": brand_["shipping_short"]} if cost_ else {}),
                        "logo": "brand_logo/plaire.png" if card_logo else None,
                        "aspect": (card_logo or {}).get("aspect"), "what": card_cfg.get("what") or None,
                        "cta": card_cfg.get("cta") or None}
        print(f"  карточка конца: включена; логотип — {'файл владельца' if card_logo else 'векторный PLAIRE'}"
              + "".join(f"; {name_} «{card_cfg[k_]}»" for k_, name_ in (("what", "под ним"), ("cta", "кнопка")) if card_cfg.get(k_))
              + (f"; цена {brand_['price']}, {brand_['shipping_short']}" if cost_ else ""), flush=True)
    # Блок 2 (критик 21.12): 2–3 надписи, одна система шрифта, звук только на событиях — block2.enabled для роликов
    # дня, block2.preview — только в тестовых прогонах (preview:…), пока не проверено
    ctx.block2 = block2_mod.settings(cfg, preview)
    # Блок 4: слоумо одного бита с действием — slowmo.enabled (ролик дня) / slowmo.preview (только тест)
    sm_cfg = cfg.get("slowmo") or {}
    ctx.slowmo = {"speed": float(sm_cfg.get("speed") or 0.5)} \
        if (sm_cfg.get("enabled") or (preview and sm_cfg.get("preview"))) else None
    if ctx.slowmo:
        from render import slowmo as slowmo_mod
        print(f"  слоумо: включено (×{1 / ctx.slowmo['speed']:.0f}; RIFE {'готов' if slowmo_mod.rife_ready() else 'нет'}"
              " — без него только исходники 60 fps)", flush=True)
    if ctx.block2:
        print(f"  Блок 2: включён — надписей до {ctx.block2['texts_max']} (≥ {ctx.block2['text_min_s']} с), "
              f"SFX до {ctx.block2['sfx_max']} событий, одна система шрифта", flush=True)
    if ctx.lessons:
        print("  уроки (доля ошибок в последних роликах): " + ", ".join(f"{k} {v:.0%}" for k, v in ctx.lessons.items()),
              flush=True)
    # «текст за чехлом» (этап C §4.2): не чаще 1 ролика из 3 (used.json «text_behind»), тест — всегда
    tb_hist = [d_.get("date", "") for d_ in used_all.get("days", []) if any(d_.get("text_behind") or [])]
    tb_why = ("выключен" if not (quality_on and mst["on"]) else
              "нет SAM 2.1/torch" if not matte_mod.available() else
              "нет VP9 в ffmpeg" if not matte_mod.has_vp9_alpha() else
              "" if folder == "_xmas_TEST" or matte_mod.due(tb_hist, f"{seen_on}", mst["every"]) else
              f"был {max(tb_hist)} — не чаще 1 ролика из {mst['every']}")
    ctx.text_behind = None if tb_why else mst
    if quality_on and mst["on"]:
        print("  текст за чехлом: " + (tb_why or "можно в этом запуске"), flush=True)
    skipped: list[str] = []
    bpm_cycle = cfg.get("beat_grid_bpm", [120])
    want = [(st, "organic") for st in ("premium", "native") for _ in range(cfg["style_mix"].get(st, 0))]
    is_promote_day = now.strftime("%a") in cfg.get("promote_days", [])
    if is_promote_day:                                    # ручной запуск = настоящие ролики: promote тоже по понедельникам
        want.append(("promote", "promote"))               # fix-02: promote по понедельникам (в тесте — всегда)
    if args.only != "all":                                # тест этапа 3D: один ролик
        want = [("premium", "organic")] if args.only == "premium" else [("promote", "promote")]
    # тест этапа 3D: «a,b|c» — слоты через «|», в каждом слоте — свои 3D-планы/переходы через запятую
    force_slots = [[x.strip() for x in grp.split(",") if x.strip()] for grp in args.force3d.split("|")] \
        if args.force3d else []
    if force_slots and args.only != "all":
        want = want[:1] * len(force_slots)
    from qc import text_check

    def captions(r: dict) -> dict:
        """Подписи TikTok / Instagram (раздел 10): только факты из brand.json, проверка валидатором."""
        p = r["plan"]
        prod = text_check.brand()["product"]
        if getattr(p, "script", None):
            # ролик по сценарию: подписи написал сценарист — монтажёр их не меняет, только проверяет
            cap = p.script.get("captions") or {}
            # описания короткие (владелец 18.12, 21.12) и говорят, где купить (26.12): text_check.short_caption; готовые не меняются
            tt, ig = text_check.short_caption(cap.get("tiktok", "")), text_check.short_caption(cap.get("instagram", ""))
            screens = [sc["text"].replace(" / ", " ") for sc in p.props["screens"]]
            errs = text_check.check_caption(tt, "tiktok", screens) + text_check.check_caption(ig, "instagram", screens)
            errs = [e for e in errs if not e.startswith("эмодзи")]      # спецификация агентов: эмодзи — только в подписях
            if p.script.get("locked_text"):
                # праздничный план (docs/xmas-2026.md 3.1): свои правила фактов (промо, «across the EU», без #plaire)
                from planner import xmas as xm_
                errs = [f"{k_}: {e}" for k_, t_ in (("tiktok", tt), ("instagram", ig),
                                                       ("pinned", cap.get("pinned_comment") or ""))
                        for e in xm_.fact_errors(t_, bool(xmas_state.get("promo")), xmas_state.get("cutoff"))]
            if "the slim condom case by plaire" in (tt + ig).lower():
                errs.append("строка «The slim condom case by Plaire» запрещена")
            for line_ in (tt.splitlines()[:1] + ig.splitlines()[:1]):
                if line_.lower().startswith("plaire"):
                    errs.append("подпись начинается с названия бренда")
            if errs:
                print(f"  подписи {r['folder']}: {'; '.join(errs)}", flush=True)
            out_ = {"tiktok": tt, "instagram": ig, "errors": errs}
            if cap.get("pinned_comment"):
                out_["pinned_comment"] = cap["pinned_comment"].strip()
            return out_
        hook = " ".join(hooks_by_id[p.hook_id]["screens"]) if p.hook_id in hooks_by_id else p.props["screens"][0]["text"]
        if prod["keyword"] not in hook.lower():
            hook = f"{hook} The slim condom case by Plaire."      # «condom case» — в первой строке
        # уникальные подписи (владелец 02.12): строка фактов, призыв и хэштеги — из банка caption_bank.json,
        # сочетание не повторяет прошлые (used.json «captions»)
        import itertools
        cb = json.loads((ROOT / "caption_bank.json").read_text(encoding="utf-8"))
        combos = list(itertools.product(range(len(cb["fact_lines"])), range(len(cb["cta_tiktok"])),
                                        range(len(cb["hashtags"]))))
        fresh = [c for c in combos if "-".join(map(str, c)) not in used_captions] or combos
        fi, ci, hi = rng.choice(fresh)
        used_captions.add(f"{fi}-{ci}-{hi}")
        r["caption_key"] = f"{fi}-{ci}-{hi}"
        facts, tags = cb["fact_lines"][fi], cb["hashtags"][hi]
        if p.purpose == "promote":
            cta_tt, cta_ig = f"{prod['price']} · {prod['shipping_short']} · {prod['site']}", \
                f"{prod['price']} · {prod['shipping_short']} · {prod['returns']}"
        else:
            cta_tt, cta_ig = cb["cta_tiktok"][ci], ""
        tt = text_check.short_caption(f"{hook}\n{facts}\n{cta_tt}\n{tags}")
        ig = text_check.short_caption(f"{hook}\n{facts}\n" + (f"{cta_ig}\n" if cta_ig else "") + f"{prod['site']}\n{tags}")
        screens = [sc["text"] for sc in p.props["screens"]]
        errs = text_check.check_caption(tt, "tiktok", screens) + text_check.check_caption(ig, "instagram", screens)
        if errs:
            print(f"  подписи {r['folder']}: {'; '.join(errs)}", flush=True)
        return {"tiktok": tt, "instagram": ig, "errors": errs}

    def is_clean(r: dict) -> bool:
        return bool((getattr(r["plan"], "script", None) or {}).get("clean_source_audio"))

    def holiday_fields(r: dict) -> dict:
        sc_ = getattr(r["plan"], "script", None) or {}
        if not sc_.get("season"):
            return {}
        return {"season": sc_["season"], "phase": sc_.get("phase"), "plan_id": sc_.get("plan_id"),
                "slot": sc_.get("slot"), "promo": sc_.get("promo"), "promo_expired": False,
                "cutoff_used": bool(sc_.get("cutoff_used")), "promote_ok": bool(sc_.get("promote_ok")),
                "ad_policy_check": bool(sc_.get("promote_ok"))}

    def manifest_item(i: int, r: dict) -> dict:
        p = r["plan"]
        remote = f"{folder}/{shelf.name(folder, first_no + i - 1)}"
        mu = (r.get("audio") or {}).get("music")
        return {
            "id": f"{now:%Y-%m-%d}_{i:02d}", "type": "video", "style": p.style, "template": p.template,
            "purpose": p.purpose, "hook_id": p.hook_id, "duration_s": p.duration_s, "color": p.color,
            "world": getattr(p, "world", None), "beat_grid_bpm": p.bpm, "missing": getattr(p, "missing", []),
            "3d": {k: v for k, v in (getattr(p, "three", None) or {}).items() if k in ("transition", "segment", "model", "endcard")},
            "files": {**({} if is_clean(r) and p.audio_mode == "sfx_only" else {"music": f"{remote}/{shelf.video(remote)}"}),
                      **({"clean": f"{remote}/video_clean.mp4"} if is_clean(r) else {}),
                      "caption_tiktok": f"{remote}/caption_tiktok.txt", "caption_instagram": f"{remote}/caption_instagram.txt",
                      **({"cover": f"{remote}/cover.jpg", "cover_grid": f"{remote}/cover_grid.jpg"}
                         if (r.get("cover") or {}).get("status") == "ok" else {})},
            "cover": covers_run.manifest_block(r.get("cover")),
            "recommended_version": "clean" if (is_clean(r) and p.audio_mode == "sfx_only") else "music",
            "music": {"title": mu["title"], "bpm": mu["bpm"], "start_s": mu["start_s"]} if mu else None,
            "captions": {k: v for k, v in (r.get("captions") or {}).items() if k in ("tiktok", "instagram")},
            "platforms": ["tiktok", "instagram"], "status": "ready",
            "qc": {"passed": not r["errors"], "errors": r["errors"], "vision_notes": (r.get("visual") or {}).get("issues", [])},
            "publish": not r.get("no_publish"),
            **({"do_not_publish": list(r["no_publish"])} if r.get("no_publish") else {}),
            "source_clips": [f"{sg.file_id}#{sg.src_start:.2f}-{sg.src_start + sg.src_dur:.2f}" for sg in p.segments],
            "metrics": {"tiktok": None, "instagram": None},
            **(script_fields(p) if getattr(p, "script", None) else {}),
            **holiday_fields(r),
            **({"quality": r["quality"]} if r.get("quality") else {}),
            **({"style_metrics": r["style"]} if r.get("style") else {}),
        }

    def script_fields(p) -> dict:
        sc_ = p.script
        return {"script_id": sc_["id"], "brief_id": sc_.get("brief_id"), "type": sc_.get("type"),
                "agent_type": sc_.get("type"),      # тип сценария отдельным полем (type оставлен как был — его читают)
                "angle": sc_.get("angle"), "structure": sc_.get("structure"),
                "hook_mechanic": (sc_.get("hook") or {}).get("mechanic"), "series": sc_.get("series"),
                # архив (agents/archivist): текст хука и надписей — для проверки похожести и паттернов сценариста
                "hook_text": " / ".join(t for t in ((sc_.get("hook") or {}).get("text") or []) if t)
                if isinstance((sc_.get("hook") or {}).get("text"), list) else (sc_.get("hook") or {}).get("text"),
                "on_screen": [b.get("on_screen") for b in sc_.get("beats") or [] if b.get("on_screen")],
                "visual_pack": sc_.get("visual_pack"), "audio_mode": p.audio_mode,
                "rehook_at_beat": sc_.get("rehook_at_beat"), "payoff": sc_.get("payoff"),
                "cast": getattr(p, "cast", None), "montage_notes": p.notes,
                "novelty_score": sc_.get("novelty_score"), "critic_scores": sc_.get("critic_scores"),
                "format": sc_.get("format") or ("xmas" if sc_.get("season") else "studio3d"),
                "agents": ({"brief_id": sc_.get("brief_id"), "hook_options": sc_.get("hook_options"),
                            "director_fixes": sc_.get("director_fixes")} if sc_.get("brief_id") == "agents_writer" else None),
                "weak": sc_.get("weak"), "ad_policy_check": p.purpose == "promote",
                "pinned_comment": ((sc_.get("captions") or {}).get("pinned_comment") or "").strip() or None,
                "motion_style": getattr(p, "motion_style", None), "text_motion": getattr(p, "text_motion", None),
                **tune_mod.brief(getattr(p, "hits", None), (getattr(p, "tuned", None) or {}).get("kind")),
                **({"voice": voice_mod.brief(p.voice)} if getattr(p, "voice", None) else {}),
                **({"first": first_mod.record(p, p.props["fps"])} if getattr(p, "script", None) else {}),
                "beats_timeline": [{"role": c.get("role"), "from_s": round(c["from"] / p.props["fps"], 2),
                                    "dur_s": round(c["durationInFrames"] / p.props["fps"], 2),
                                    # видимая склейка (у наезда/свайпа с перекрытием — в конце перекрытия): калибровка
                                    # порога склеек стиля (agents/style_profile.calibrate)
                                    "cut_s": round((c["from"] + (((c.get("transitionIn") or {}).get("frames") or 0)
                                                    if (c.get("transitionIn") or {}).get("type") in ("zoom", "whip")
                                                    else 0)) / p.props["fps"], 2)}
                                   for c in p.props["clips"]]}

    hooks_by_id = {t["id"]: t for t in texts}
    results = []
    max_att = cfg.get("qc", {}).get("max_attempts", 6)
    budget_s = cfg.get("qc", {}).get("time_budget_min", 70) * 60
    hard_s = cfg.get("qc", {}).get("hard_budget_min", 75) * 60

    def finalize(best: dict, base: str, tried: list[str]):
        """Лучшая попытка → итоговое имя; превью других попыток убираем (чтобы не перепутать)."""
        w = best["folder"]
        if (out_root / base).exists():
            shutil.rmtree(out_root / base)
        (out_root / w).rename(out_root / base)
        for pre in ("contact_", "3d_"):
            for t_ in tried:
                f = WORK / f"{pre}{t_}.jpg"
                if t_ == w and f.exists():
                    f.rename(WORK / f"{pre}{base}.jpg")
                else:
                    f.unlink(missing_ok=True)
        for t_ in tried:
            if t_ != w and (out_root / t_).exists():
                shutil.rmtree(out_root / t_, ignore_errors=True)   # обложки/видео неудачных попыток не нужны
        pj = WORK / "plans" / f"{w}.json"
        if pj.exists():
            pj.rename(WORK / "plans" / f"{base}.json")
        best["folder"] = base
        try:                                              # раскадровка готового ролика: кадры каждые 0.2 с, склейки, звук
            from qc import storyboard as sbmod
            sbmod.storyboard(out_root / base / "video.mp4", WORK / f"sb_{base}.jpg")
        except Exception as e:                            # noqa: BLE001
            print(f"  раскадровка: {e}", flush=True)

    from planner import script_video
    scripts = []
    # ручной запуск в формате дня (новые ролики, нумерация дальше); «daily:black» — только этот цвет
    fmt_manual = str(args.scripts or "").partition(":")[0] in ("daily", "xmas")
    fmt_colours = format_colours(args.scripts)
    agents_note = None
    if agents_arg or (daily and agents_cfg.get("enabled") and not args.scripts and args.only == "all"):
        # сценарий агентов на эту дату (вечерний запуск, agents/evening.py); праздничная логика главнее в свои даты
        from planner import xmas as xmas_a
        cal_a = xmas_cal                                  # календарь уже прочитан: шаблон, если файла нет, и последний день праздников
        chosen_ = None if args.local else drive.read_json(f"{dcfg['state']}/agents/chosen/{a_day}.json", None)
        if not agents_arg and xmas_a.phase_for(now.date(), cal_a):
            agents_note = "праздничный слот — ролик по праздничному плану, сценарий агентов не берём"
            chosen_ = None
        elif not agents_arg and not args.local and not (chosen_ or {}).get("script"):
            # вечер остался без сценария — готовый сценарий из запаса (agents/bank), а не одинаковый шаблон
            try:
                from agents import evening as evening_a
                chosen_ = evening_a.morning_stock(drive, cfg, now.date()) or chosen_
            except Exception as e:                       # noqa: BLE001 — запас не должен ронять ролик дня
                print(f"  запас сценариев: не вышло ({type(e).__name__}: {str(e)[:120]}) — шаблон daily_format", flush=True)
        if agents_note:
            pass
        elif chosen_ and chosen_.get("script"):
            from planner import daily_format as df_a
            days_a = used_all.get("days", [])
            day_a = dt.date.fromisoformat(a_day)
            state_a = {"shots": shots, "used": used_all, "archive": [], "bank": {}}
            sc_0 = dict(chosen_["script"])
            try:                                          # цвет чехла — через день: вчерашний ролик теперь известен
                sc_0 = bank_mod.alternate(cfg, state_a, day_a, sc_0)
                if sc_0["color"] != chosen_["script"]["color"]:
                    print(f"  вчера был чехол того же цвета — сценарий {sc_0['id']} собираем с чехлом {sc_0['color']}", flush=True)
            except Exception as e:                       # noqa: BLE001
                print(f"  цвет чехла не сменился: {type(e).__name__}: {str(e)[:120]}", flush=True)
            if why_ := problem_mod.late(sc_0, days_a, day_a) if first_mod.on() else "":
                print(f"  первая секунда — не кошелёк: {why_}", flush=True)
                sc_0 = problem_mod.bare(sc_0)
            sc_a = agents_fallback(sc_0, df_a.scripts_for(now.date(), shots, days_a))
            try:                                          # сценарий не встанет — сначала шутка из запаса, потом шаблон
                state_a["bank"] = (None if args.local else drive.read_json(f"{dcfg['state']}/{bank_mod.MEMORY}", None)) or {}
                sp_a = bank_mod.spare(cfg, state_a, day_a, sc_a)
                if sp_a:
                    sc_a["fallback"] = {**sp_a, **({"fallback": sc_a["fallback"]} if sc_a.get("fallback") else {})}
            except Exception as e:                       # noqa: BLE001
                print(f"  запас сценариев: {type(e).__name__}: {str(e)[:120]}", flush=True)
            scripts = [sc_a]
            agents_note = (f"сценарий агентов {sc_a['id']} (формат {sc_a.get('format')}, критик "
                           f"{(chosen_.get('critic') or {}).get('total', '?')} из 21)"
                           + (f", из запаса «{sc_a['bank']}»" if sc_a.get("bank") else ""))
            motion_on = True
        else:
            agents_note = ("сценария агентов на " + a_day + " нет" + (f" ({chosen_.get('why')})" if chosen_ else "")
                           + " — шаблон daily_format")
            if agents_arg:
                raise SystemExit(f"Нет сценария агентов на {a_day} (_autoedit_state/agents/chosen/{a_day}.json)")
        print(f"  ИИ-агенты: {agents_note}", flush=True)
    if trial and say:                                     # несколько шуток: голос получают те, где он уместен
        state_t = {"shots": shots, "used": used_all, "archive": [], "bank": {}}
        try:
            scripts, motion_on = [bank_mod.choose(cfg, state_t, now.date(), *j_) for j_ in trial["jokes"]], True
            if not voice_mod.live(say):
                scripts = voice_mod.ask(scripts, cfg, now.date(), log=lambda m: print(m, flush=True))
        except ValueError as e:
            raise SystemExit(f"Проба: {e}") from None
    elif trial and trial.get("voice"):
        raise SystemExit("Проба голоса: в config.voice preview: false")
    elif trial:                                           # одна шутка запаса — на нескольких треках (planner/trial)
        try:
            sc_t = bank_mod.choose(cfg, {"shots": shots, "used": used_all, "archive": [], "bank": {}}, now.date(), trial["bank"], trial["scene"])
        except ValueError as e:
            raise SystemExit(f"Проба: {e}") from None
        scripts, motion_on = trial_mod.scripts(trial, sc_t), True
        print(f"  проба: {sc_t['id']}, сцена {sc_t.get('scene') or '—'}, треки: {', '.join(trial['tracks'])}", flush=True)
    if args.scripts and not trial and not fmt_manual and not agents_arg:   # «файл» или «файл:id1,id2» — только эти сценарии
        sp_, _, ids_ = str(args.scripts).partition(":")
        scripts = json.loads(Path(sp_).read_text(encoding="utf-8"))["scripts"]
        if ids_:
            scripts = [x for x in scripts if x["id"] in ids_.split(",")]
        motion_on = motion_on or any(x.get("agent") for x in scripts)     # проба сценария агентов — движение как в ролике дня
    daily_cfg = cfg.get("daily") or {}
    if fmt_manual or (not scripts and args.mode == "daily" and daily_cfg.get("format") == "studio3d"
                      and args.only == "all" and not args.force3d):
        # закреплённый формат (владелец 04.12): студия, 3D-поворот/переворот между закрытыми планами, открытый чехол
        from planner import daily_format
        from planner import xmas
        # праздничные тексты 15–28.12 (docs/xmas-2026.md): переключатели владельца — calendar.json на Диске
        pub_day = xmas_day or now.date()
        if xmas.phase_for(pub_day, xmas_cal):
            shop_ = xmas.shopify_first20((cfg.get("shopify") or {}).get("domain"), os.environ.get("SHOPIFY_ADMIN_TOKEN"))
            xmas_state.update(promo=xmas.promo_on(xmas_cal, shop_), shop=shop_, cutoff=xmas.cutoff_of(xmas_cal),
                              phase=xmas.phase_for(pub_day, xmas_cal), day=pub_day)
            print(f"  праздники: {pub_day} фаза {xmas_state['phase']}, промо FIRST20 "
                  f"{'вкл' if xmas_state['promo'] else 'выкл'} ({shop_.get('why', 'ответ магазина')}), "
                  f"отсечка {xmas_state['cutoff'] or 'нет'}", flush=True)
            if not args.local and folder != "_xmas_TEST":
                try:
                    xmas_state["expired"] = mark_expired(xmas, pub_day, xmas_state["cutoff"], xmas_state["promo"])
                except Exception as e:                    # noqa: BLE001 — пометки не должны ронять монтаж дня
                    print(f"  пометки cutoff/promo_expired не сделаны: {e}", flush=True)
            scripts = xmas.scripts_for(pub_day, shots, used_all.get("days", []), xmas_cal, shop_,
                                      one_colour=int(daily_cfg.get("per_day", 2)) == 1)
            ids_x = [x for x in (xmas_arg or [])[2:3] if x]
            scripts = [x for x in scripts if not ids_x or x["plan_id"] in ids_x[0].split(",")]
            if xmas_ids:                                  # сценарии других дней — тексты и цвет своего дня
                by_id = {x["plan_id"]: x for x in scripts}
                for id_ in xmas_ids:
                    day_ = dt.date.fromisoformat(xmas_id_days[id_]) if id_ in xmas_id_days else None
                    if id_ in by_id or day_ is None or not xmas.phase_for(day_, xmas_cal):
                        continue
                    for x in xmas.scripts_for(day_, shots, used_all.get("days", []), xmas_cal, shop_,
                                              one_colour=int(daily_cfg.get("per_day", 2)) == 1):
                        by_id.setdefault(x["plan_id"], x)
                scripts = [by_id[x] for x in xmas_ids if x in by_id]
            if not ids_x and int(daily_cfg.get("per_day", 2)) == 1:   # владелец 15.12: 1 ролик в день
                day_all_ = scripts
                scripts = xmas.pick_one(scripts, pub_day, xmas_cal)
                # не собрался ни сам, ни запасной — другой ролик того же дня из плана, не пустой день (19.12)
                scripts = [xmas.with_day_alternates(x, day_all_) for x in scripts]
        else:
            # день — дата публикации: у ежедневного сегодня, у предпросмотра «xmas:<дата после праздников>» — та дата
            scripts = [x for x in daily_format.scripts_for(pub_day, shots, used_all.get("days", []))
                       if not fmt_colours or x["color"] in fmt_colours]   # мир по очереди: студия / второй мир (09.12)
            if not fmt_colours and int(daily_cfg.get("per_day", 2)) == 1 and len(scripts) > 1:
                # 1 ролик в день, цвета по очереди; цвет дня не собрался (19.12: коньячный studio3d — «один план
                # нужен двум битам») — ролик другого цвета, а не пустой день
                day_all_ = scripts
                scripts = [xmas.with_day_alternates(scripts[pub_day.toordinal() % len(scripts)], day_all_)]
        print("  формат дня: " + "; ".join(f"{x['color']} — {x['world']}: {x['beats'][0]['on_screen']} "
                                           f"({x['visual_pack']['transition_3d']})" for x in scripts),
              flush=True)
        if daily_cfg.get("motion"):
            motion_on = True                              # движение текста как в образцах (Done/2026-12-04/4, 8, 11, 12)
    if scripts:
        want = [("premium", sc_.get("purpose", "organic")) for sc_ in scripts]
        max_att = 3                                       # ещё попытки — только если 3D-переход не попал в план B
    no3d: set = set()
    alt3d: dict = {}                                      # id сценария → другой 3D-переход (первый не сел)
    # переход не сел → следующий из пяти (по кругу); поворот ↔ ребро как раньше
    ALT3D = {k_: worlds.DAILY3D[(i_ + 1) % len(worlds.DAILY3D)] for i_, k_ in enumerate(worlds.DAILY3D)}
    ALT3D["t_flip_profile"] = "t_spin_match"

    from planner import visible as visible_mod
    nbad = [0]
    vis_seen: dict = {"bad": set(), "ok": set()}       # память для вечера агентов (_autoedit_state/visible_bad.json)

    def check_visible(p) -> set:
        """Чехол в каждом плане — до рендера: отрезок сдвигается туда, где чехол виден (цвет + CLIP); не нашли
        в дубле — план в ctx.bad_shots (подбор кадров заново без него). → id планов без чехла."""
        from planner.script_video import clear_text, place_card
        p.visible_notes, bad_ = [], set()
        p._vis_done = True
        hurry(sg.name for sg in p.segments)
        ef_ = p.props.get("endFrame") or {}
        for k_, sg in enumerate(p.segments):
            last_ = bool(ef_.get("card")) and k_ == len(p.segments) - 1
            card_ = ef_["durationInFrames"] / p.props["fps"] if last_ else 0.0
            try:
                vr = visible_mod.refine(sg, get_src(sg.name), first=(k_ == 0),
                                        entry=(shots_by_id.get(sg.shot_id) or {}).get("inside"), card_s=card_)
            except Exception as e:                       # noqa: BLE001 — проверка не должна ронять монтаж
                print(f"  чехол в кадре {sg.name}: проверка не вышла ({str(e)[:100]})", flush=True)
                continue
            if vr and vr["moved"] and vr["before"] >= visible_mod.MIN_SEEN:
                msg = (f"план {k_ + 1} {sg.name}: момент лучше (красивее/резче"
                       + ("/с движением" if k_ == 0 else "") + f", +{vr['better']:.2f}) — сдвиг {vr['moved']:+.2f} с")
                p.visible_notes.append(msg)
                print("  глаз оператора: " + msg, flush=True)
            elif vr and (vr["moved"] or vr["after"] < visible_mod.MIN_SEEN):
                msg = (f"план {k_ + 1} {sg.name}: чехол виден {vr['before']:.0%} → "
                       + (f"сдвиг {vr['moved']:+.2f} с, теперь {vr['after']:.0%}" if vr["moved"] else
                          "лучше в дубле нет"))
                p.visible_notes.append(msg)
                print("  чехол в кадре: " + msg, flush=True)
            if vr and sg.shot_id:
                vis_seen["bad" if vr["after"] < visible_mod.MIN_SEEN else "ok"].add(sg.shot_id)
            if vr and vr["after"] < visible_mod.MIN_SEEN and sg.shot_id:
                bad_.add(sg.shot_id)
                p.visible_bad = getattr(p, "visible_bad", []) + [f"{sg.name} {sg.src_start:.1f} с"]
            # надпись не на чехле — по кадрам отрезка, который попал в ролик (ролик 20.12: угол поворачивающегося
            # чехла касался «case, holds 2»)
            try:
                eb_ = eye_boxes(sg, card_, text_wait(p.props, k_))
                why_ = "; ".join(x_ for x_ in (clear_text(p, k_, sg, eb_[0] or (vr or {}).get("box")),
                                               place_card(p, sg, eb_[1] or (vr or {}).get("card")) if last_ else None)
                                 if x_)
            except Exception as e:                       # noqa: BLE001 — проверка не должна ронять монтаж
                why_ = None
                print(f"  надпись и чехол {sg.name}: проверка не вышла ({str(e)[:100]})", flush=True)
            if why_:
                p.visible_notes.append(f"план {k_ + 1} {sg.name}: {why_}")
                print(f"  надпись и чехол: план {k_ + 1} {sg.name}: {why_}", flush=True)
        return bad_

    shots_by_id = {s_["shot"]["id"]: s_["shot"] for s_ in shots}
    gate_skips: list[str] = []                            # сценарии, не прошедшие ворота качества (Блок 1)
    head_scripts = list(scripts)                          # сценарии слотов до перехода на запасные

    mute: dict[str, str] = {}                             # сценарий → почему голоса в нём уже не будет (все попытки слота)

    def make_script_plan(vi: int):
        """План ролика: с голосом — если так решили агенты и фразам есть место (planner/voice), иначе обычный."""
        if say is None:
            return plan_script(vi)
        sc_ = scripts[vi]
        take_, why_ = None, mute.get(sc_["id"]) or ("монтаж без «одной истории» (config.story)" if ctx.story is None else "")
        if not why_:
            take_, why_ = voice_mod.cast(sc_, say, set() if trial else voice_mod.dates(used_all.get("days")), seen_on,
                                         log=lambda m: print(m, flush=True))
            if take_ is None:
                mute[sc_["id"]] = why_
        fit_ = (sc_.get("voice") or {}).get("fit")
        if take_:
            need_ = take_.need()
            rest_, bpms_ = list(tracks_pool), len(skipped)
            tracks_pool[:] = voice_mod.queue(rest_[::-1], {n_: mentry(n_) for n_ in rest_}, edges_)[::-1]
            print(f"  голос: {why_}; фразы " + ", ".join(f"{x_:.2f}" for x_ in need_["lens"]) + f" с; треков под голос на просмотр: {len(tracks_pool)}",
                  flush=True)
            ctx.story["voice"], tried_ = need_, []
            try:
                got_ = plan_script(vi, lambda b_: voice_mod.fits(b_, take_, say, shots_by_id.get), tried_) if tracks_pool else None
                late_ = voice_mod.fits(got_, take_, say, shots_by_id.get) if got_ else ""       # поверх плана легли сцены и 3D-переход
            finally:
                ctx.story["voice"] = None
            if got_ and not late_:
                got_.voice, got_.take = {"on": True, "name": say["name"], "fit": fit_, "why": why_}, take_
                tracks_pool[:] = [n_ for n_ in rest_ if Path(n_).name != Path(got_.track_path).name]
                return got_
            why_ = "голосу не нашлось места: " + (late_ or (tried_[-1] if tried_ else "спокойной музыки без пения нет"))
            mute[sc_["id"]] = why_
            print(f"  {why_} — собираю без голоса", flush=True)
            tracks_pool[:], scripts[vi], skipped[bpms_:] = rest_, sc_, []
        got_ = plan_script(vi)
        if got_:
            mine_ = getattr(got_, "script", None) or {}
            if mine_.get("id") and mine_["id"] != sc_["id"]:                   # собрался запасной: про него и говорим
                why_, fit_ = "вышел запасной сценарий, критик его не оценивал", None
            got_.voice = {"on": False, "why": why_, "fit": fit_}
        return got_

    def plan_script(vi: int, room=None, tried=None):
        """room — ролик с голосом: ему не годится план, где фразам тесно (→ причина); запасной сценарий тогда не берём."""
        sc_ = scripts[vi]
        if sc_["id"] in no3d:                             # 3D-переход не попал в кадр B → склейка (замечание в отчёт)
            sc_ = {**sc_, "visual_pack": {**(sc_.get("visual_pack") or {}), "transition_3d": None}}
        elif sc_["id"] in alt3d:                          # первый переход не сел → пробуем другой (поворот ↔ ребро)
            sc_ = {**sc_, "visual_pack": {**(sc_.get("visual_pack") or {}), "transition_3d": alt3d[sc_["id"]]}}
        # гибрид: 3D-переход — пролёт чехла Blender на склейке (planner/hybrid, владелец 19.12: «нет 3D переходов»).
        # Пролёт Three.js с посадкой в позу B в смешанном ролике не встаёт (соседние планы разного цвета, допуск 5°):
        # предпросмотр 19.12 — 10 пересборок, 55 мин, переход всё равно убран
        if hybrid_on:
            sc_ = {**sc_, "visual_pack": {**(sc_.get("visual_pack") or {}), "transition_3d": None}}
        mode_ = (sc_.get("audio") or {}).get("mode") or (sc_.get("visual_pack") or {}).get("audio_mode") or "music"
        pick_framings()
        tries = max(1, len(all_tracks) if room is None else len(tracks_pool)) if mode_ == "music" else 1
        keep = None                                       # повтор из-за кадров — трек тот же
        looked, since, built = [], 0, None                # музыка ведёт: что собралось на просмотренных треках
        many_ = min(tune_mod.TRACKS, len(pinned_) or tune_mod.TRACKS)
        for k_ in range(tries):
            # 17.12: на каждый повтор подбора кадров брался новый трек — треки без слов ушли на неудачные попытки,
            # ролик вышел с треком со словами. Новый трек — только когда мешает сам трек (темп, длина)
            if keep is not None:
                (track, tpath), keep = keep, None
            else:
                track, tpath = next_track(script_video.MUSIC_S, once=True) if mode_ == "music" else (None, None)
            if room is not None and track is None:        # спокойные треки без пения кончились
                break
            try:
                # пресеты текста — иначе, чем у роликов, уже собранных в этом запуске (Apple motion §3.1: ≥ 3 разных)
                ctx.avoid_motion = set().union(*[set(getattr(x_["plan"], "text_motion", None) or [])
                                                 for x_ in results if x_.get("plan") is not None])
                if sc_.get("_xmas") and track is not None:   # праздники: доли битов — под сетку этого трека
                    from planner import xmas as xm_
                    vp_ = sc_.get("visual_pack") or {}
                    sc_ = xm_.relayout(sc_, script_video.grid_unit(track.beats, vp_.get("pace") or "medium")[0],
                                       shots)
                ctx.trans3d_last = not (k_ < 5 and k_ + 1 < tries)   # последний подбор — запасной 3D-переход
                if ctx.story is not None:                # своя сцена и те же руки: сначала пробуем другие треки
                    ctx.story["own_hands"] = k_ < 6 and k_ + 1 < tries
                built = script_video.build(ctx, sc_, track, motion_on=motion_on)
            except script_video.ScriptError as e:
                # сетка зависит от темпа трека: текст не успевают прочитать / длина вне рамок → другой трек
                timing_ = any(w in str(e) for w in ("читается", "длина", "короче", "не того характера")) or room is not None
                if room is not None:
                    tried.append(str(e)[:160])
                if looked:                                # уже есть собранный: ещё трек или лучший из просмотренных
                    since += 1
                    if len(looked) + since < many_ and k_ + 1 < tries:
                        continue
                    break
                # длина бита = доли × темп: на медленном треке кадр может не хватить по длине → другой трек
                # (не больше 6 попыток — если кадра такого вида нет вовсе, дальше перебирать бессмысленно)
                # сценарий агентов: темп трека решает, влезет ли бит в план (замер 17.12) — до 5 треков, потом запасной
                timing_ = timing_ or ("нет кадров" in str(e)
                                      and k_ < (1 if sc_.get("fallback") and not sc_.get("agent") else 5))
                if track is not None and timing_ and k_ + 1 < tries:
                    print(f"  сценарий {sc_['id']}: на треке {track.title} ({track.bpm:.0f} BPM) не встаёт — {e}",
                          flush=True)
                    continue
                if room is not None:
                    return None
                if sc_.get("opener") and first_mod.on():  # после кошелька не встаёт — тот же сценарий с чехла
                    print(f"  сценарий {sc_['id']}: с кошельком не встаёт ({e}) — собираю без него", flush=True)
                    scripts[vi], no_wallet = problem_mod.bare(scripts[vi]), str(e)[:160]
                    if got_ := plan_script(vi):
                        got_.notes.append(f"начало с кошелька не встало ({no_wallet}) — ролик начинается с чехла")
                    return got_
                if "медленный трек" in str(e) and sc_.get("max_s"):
                    # быстрых треков не нашлось — лучше длиннее, чем без ролика
                    print(f"  сценарий {sc_['id']}: быстрых треков нет — собираем на {track.title}", flush=True)
                    sc_ = {**sc_, "max_s": None}
                    try:
                        built = script_video.build(ctx, sc_, track, motion_on=motion_on)
                        break
                    except script_video.ScriptError as e2:
                        e = e2
                print(f"  сценарий {sc_['id']} не собран: {e}", flush=True)
                if ctx.gates and ("бит доказательства" in str(e) or "бита 1 " in str(e)):
                    gate_skips.append(f"{sc_['id']}: {e}")
                if sc_.get("fallback"):                   # во втором мире кадров не хватило — тот же ролик в студии
                    alt_ = " (другой ролик этого дня из плана — свой не собрался)" if sc_["fallback"].get("day_alt") \
                        and not sc_.get("day_alt") else ""
                    print(f"  сценарий {sc_['id']}: собираю запасной вариант {sc_['fallback']['id']}{alt_}", flush=True)
                    scripts[vi] = sc_["fallback"]
                    return plan_script(vi)
                skipped.append(f"{sc_['id']}: {e}")
                return None
            # владелец 21.12 «Добавь конец»; ролик 23.12 на медленном треке вышел без логотипа и сайта
            if getattr(ctx, "end_card", None) and not (built.props.get("endFrame") or {}).get("card") \
                    and track is not None and k_ < 6 and k_ + 1 < tries:
                print(f"  сценарий {sc_['id']}: на треке {track.title} ({track.bpm:.0f} BPM) логотипу в конце нет "
                      f"времени — другой трек", flush=True)
                continue
            if room is not None and (tight_ := room(built)):
                tried.append(tight_)
                print(f"  сценарий {sc_['id']}: на треке {track.title} ({track.bpm:.0f} BPM) голосу тесно — {tight_}", flush=True)
                built = None
                if k_ + 1 < tries:
                    continue
                break
            # 3D-переход не встал из-за выбора кадров (случайный подбор дал склейку не «закрыт → закрыт») —
            # пробуем ещё раз: подбор кадров другой (до 6 раз), потом — склейка с замечанием
            if ((sc_.get("visual_pack") or {}).get("transition_3d") and k_ < 5 and k_ + 1 < tries
                    and any("не встал: нет склейки" in n for n in built.notes)):
                print(f"  сценарий {sc_['id']}: 3D-переход не встал в этот подбор кадров — ещё попытка", flush=True)
                keep = (track, tpath)
                continue
            # владелец 16.12 «добавь 3D»: во втором мире (перчатки — чехол крупно на весь кадр) 3D не сел ни в
            # одном подборе — тот же ролик в студии, где чехол среднего размера и переход садится
            fb_ = sc_.get("fallback")
            if ((sc_.get("visual_pack") or {}).get("transition_3d") and fb_ and not fb_.get("day_alt")
                    and fb_.get("world") != sc_.get("world")
                    and any("не встал: нет склейки" in n for n in built.notes)):
                print(f"  сценарий {sc_['id']}: в мире {sc_.get('world')} 3D-переход не встаёт — "
                      f"собираю {fb_['id']}", flush=True)
                orig_ = scripts[vi]
                scripts[vi] = fb_
                res_ = plan_script(vi)
                if res_ is not None:
                    return res_
                # 16.12 x16a: в студии кадров не хватило — лучше ролик во втором мире без 3D, чем никакого
                scripts[vi] = orig_
                skipped[:] = [x_ for x_ in skipped if not x_.startswith(f"{fb_['id']}:")]
                print(f"  сценарий {fb_['id']} не собрался — оставляю {sc_['id']} без 3D-перехода", flush=True)
                built.notes.append(f"запасной ролик в студии ({fb_['id']}) не собрался — этот без 3D")
            # владелец 16.12 «чини уже»: план без чехла (коробка, тень вместо чехла) — подбор кадров заново без него
            bad_ = check_visible(built)
            if bad_ and nbad[0] < 6 and k_ + 1 < tries:
                nbad[0] += 1
                ctx.bad_shots |= bad_
                # в лог — имена файлов, не id (в id плана — id файла на Диске, а лог публичный)
                print(f"  сценарий {sc_['id']}: чехла не видно ({', '.join(getattr(built, 'visible_bad', []))}) — "
                      f"подбираю кадры без этих планов", flush=True)
                keep = (track, tpath)
                continue
            if getattr(built, "tuned", None) and built.tuned["weight"]:
                hit_ = tune_mod.hits(built.props, track.marks, built.sfx, ctx.fps)
                looked.append((tune_mod.rank(hit_), -len(looked), built, track, tpath))
                print(f"  {track.title}: {tune_mod.line(hit_)}", flush=True)
                if not tune_mod.met(hit_) and len(looked) + since < many_ and k_ + 1 < tries:
                    continue                              # склейки не легли на удары — следующий трек, не больше трёх
            break
        if room is not None and not looked and (track is None or built is None):
            return None
        if looked:
            _, _, built, track, tpath = max(looked, key=lambda x_: x_[:2])
            if not tune_mod.met(tune_mod.hits(built.props, track.marks, built.sfx, ctx.fps)):
                built.notes.append(f"музыка: склейки не легли на акценты ни на одном из {len(looked)} треков — лучший из них")
        built.track, built.track_path = track, tpath
        if hybrid_on:
            from planner import hybrid as hybrid_mod
            built.notes += hybrid_mod.apply(built, ctx.lib3d, json.loads((ROOT / "brand.json").read_text()),
                                            "brand_logo/plaire.png" if hybrid_logo else None,
                                            avoid_mid=run_mid, recent_scenes=scene_age,
                                            allow_open=open_ok(), tr3d=tr3d_day(built))
            for st_ in built.props.get("stages") or []:
                if st_.get("logo") and hybrid_logo:
                    st_["logoAspect"] = hybrid_logo["aspect"]
            if tune_rules(built).get("blur") is False:    # спокойный ролик: и под 3D-переходом склейка простая
                tune_mod.dress(built.props["clips"], built.sfx, tune_rules(built))
        if ctx.gates:
            # Блок 1: ворота — по готовому плану (3D-слои и сцены гибрида поверх кадра не считаются)
            from planner import proof as proof_mod
            built.proof = proof_mod.measure(built, shots_by_id, ctx.fps)
            if ctx.gates.get("relaxed"):
                built.gate_why = "ворота качества не пройдены ни одним сценарием дня: " + (ctx.gates.get("why") or "?")
            elif not built.proof["ok"]:
                built.gate_why = "ворота качества: " + built.proof["why"]
            pf_ = built.proof
            print(f"  ворота: внутри видно {pf_['inside_s']} с в первые 3 с (с {pf_['first_s']} с), движение хука "
                  f"{pf_['hook_flow']} % кадра/с — {'ок' if pf_['ok'] else pf_['why']}", flush=True)
            # надпись ↔ кадр по готовому плану (с 3D-сценами гибрида) — до рендера; не сходится — не ролик дня
            from qc import claims as claims_mod
            built.claims_bad = claims_mod.check(built, shots_by_id, ctx.fps)
            if built.claims_bad:
                cw_ = "надпись ↔ кадр: " + "; ".join(built.claims_bad[:3])
                built.gate_why = f"{built.gate_why}; {cw_}" if getattr(built, "gate_why", None) else cw_
            print("  ворота: надпись ↔ кадр — " + ("; ".join(built.claims_bad) if built.claims_bad else "ок"),
                  flush=True)
        if sc_["id"] in no3d:
            built.notes.append("3D-переход не попал в кадр B — заменён склейкой")
        print(f"  сценарий {sc_['id']}: " + "; ".join(f"бит {c['n']} {c['role']} → {c['file']} {c['in']:.2f}–{c['out']:.2f}"
                                                     for c in built.cast), flush=True)
        return built

    # 3D-приёмы середины роликов этого запуска (гибрид) — и последнего дня: приём вчерашнего ролика сегодня
    # не первый (сцены Plaire через день, владелец 18.12); сцены Plaire — по очереди давно не бывших
    run_mid: set = set(next((d_.get("mid3d") for d_ in reversed(used_all.get("days", [])) if d_.get("mid3d")), []))
    scene_age = {s_: i_ for i_, d_ in enumerate(used_all.get("days", [])) for s_ in d_.get("scenes3d", [])}
    ctx.recent_scenes = scene_age

    tr_past = tr3d_mod.history(used_all.get("days", []))       # виды 3D-переходов прошлых роликов (planner/tr3d)
    tr_cfg = tr3d_mod.settings(cfg)
    ctx.tune = tune
    if tune:
        print("  музыка ведёт монтаж: " + ", ".join(x_ for x_ in ("склейки под удары" if tune["weight"] else "", "темп по характеру трека" if tune["pace"] else "") if x_),
              flush=True)
    # одна история на ролик (владелец 22.12 «все в кучу… логическую цепочку»): дубль по порядку действия, planner/story
    ctx.story = story_mod.settings(cfg, preview)
    if ctx.story is not None:
        ctx.story.update(tr3d=tr_past if tr_cfg["enabled"] and hybrid_on else None,
                         **story_mod.memory(used_all.get("days", []), seen_on, shots))
        print("  одна история: включена — открывают → внутри → щелчок → упаковка с логотипом", flush=True)

    def tr3d_day(built) -> dict | None:
        """Очередь 3D-переходов для этого ролика и проверка, что переход не закрыл доказательство хука."""
        if not tr_cfg["enabled"]:
            return None

        def ok() -> bool:
            from planner import proof as proof_mod
            return not ctx.gates or proof_mod.measure(built, shots_by_id, ctx.fps)["ok"]
        sc_ = getattr(built, "script", None) or {}         # правка режиссёра: другой вид или без перехода (agents/fixes)
        return {"past": tr_past, "rest_after": tr_cfg["rest_after"], "ok": ok if ok() else None,
                "skip": [*(sc_.get("tr3d_skip") or []), *(tr3d_mod.clicking() if (ctx.story or {}).get("voice") else [])],
                "off": sc_.get("tr3d_off")}

    def open_ok() -> bool:
        """3D с открытием чехла — не чаще раза в неделю (владелец 19.12: «открывается чехол уже в 12 видео подряд»):
        не было в последние 6 дней и в роликах этого запуска."""
        from planner import hybrid as hm_
        pause_ = str((cfg.get("hybrid") or {}).get("open_pause_until") or "")
        if pause_ and seen_on.isoformat() < pause_:      # used.json пишет приём середины только с 18.12 вечера
            return False
        n_ = len(used_all.get("days", []))
        run_scenes = [s_ for s_, i_ in scene_age.items() if i_ > n_]          # сцены роликов этого запуска
        week_ = story_mod.lately(used_all.get("days", []), seen_on, 6)
        for d_ in week_ + [{"mid3d": sorted(run_mid), "scenes3d": run_scenes}]:
            if set(d_.get("mid3d") or []) & set(hm_.OPEN_MID) or set(d_.get("scenes3d") or []) & set(hm_.OPEN_SCENES):
                return False
        return not any(k_ in tr3d_mod.tr.OPENING for day_ in tr3d_mod.history(week_) + tr_past[n_:] for k_ in day_ or [])

    def remember_run(p) -> None:
        """Ролик готов — следующий ролик запуска берёт другие дубли, другой мир хука и другой 3D-приём
        (владелец 17.12 вечер: «3 уникальных видео»; у 17.12/4 и /5 были те же первые два плана и та же рука)."""
        clips_, stg_ = [c_ for c_ in p.props.get("clips") or [] if not c_.get("part")], p.props.get("stages") or []   # по планам

        def shown(i: int) -> bool:                        # план под 3D-сценой гибрида зритель не видит — не считаем
            if i >= len(clips_):
                return True
            f0 = clips_[i]["from"] + clips_[i]["durationInFrames"] // 2
            return not any(st["from"] <= f0 < st["from"] + st["durationInFrames"] for st in stg_)
        segs = [sg for i, sg in enumerate(p.segments) if shown(i) and not str(sg.name).startswith("lib3d/")]
        names = {sg.name for sg in segs}
        for n_ in names:
            ctx.run_files[n_] = ctx.run_files.get(n_, 0) + 1
        ctx.recent_files |= names
        ctx.recent_shots |= {sg.shot_id for sg in segs}
        for sg in segs:
            ctx.avoid_segments.setdefault(sg.file_id, []).append((sg.src_start, sg.src_start + sg.src_dur))
        if p.segments:
            ctx.first_files.add(p.segments[0].name)
        hw = next((x.get("world") for x in getattr(p, "shots", []) or [] if x.get("role") != "loop"), None)
        if hw:
            ctx.run_hook_worlds.add(hw)
        run_mid.update(getattr(p, "hybrid_mid", None) or [])
        if getattr(p, "hybrid", None):
            tr_past.append([p.hybrid["tr3d"]] if p.hybrid.get("tr3d") else [])
        for c_ in p.props.get("clips") or []:             # сцена этого ролика — в конец очереди и для следующего
            if str(c_.get("lib3d") or "").startswith("sc_"):
                scene_age[c_["lib3d"].rsplit("_", 1)[0]] = len(used_all.get("days", [])) + 1

    def no_publish(r: dict, why: str) -> None:
        """Ролик в Done, но не ролик дня: причина + замечания режиссёра → qc.txt в папке и manifest.publish = false."""
        iss_ = [str(x) for x in ((r.get("visual") or {}).get("issues") or [])[:4]]
        r.setdefault("no_publish", [])
        if why not in r["no_publish"]:
            r["no_publish"].append(why)
        r["no_publish_issues"] = iss_

    redo: dict = {}                                       # слот → правки режиссёра (пересборка уже была)
    models_all = ctx.models
    for vi, (style, purpose) in enumerate(want):
        ctx.models = models_all                           # 3D-модель могла быть снята падением рендера прошлого слота
        first_mod.again()                                 # прошлый ролик мог отступить к старым правилам начала
        render_fail = 0
        ctx.force3d = force_slots[vi] if vi < len(force_slots) else (force_slots[-1] if force_slots else [])
        best = None
        ctx.qc_fail = set()                               # обратная связь проверки — внутри одного слота
        tried: list[str] = []
        attempt = 0
        director_redo = False                             # следующая попытка — пересборка по правкам режиссёра
        if scripts and tune:
            line_up(scripts[vi])
        for attempt in range(max_att):
            if attempt and out_of_time(time.time() - t0, budget_s, hard_s, director_redo):
                print(f"  время на попытки вышло ({budget_s // 60} мин) — берём лучшую", flush=True)
                break
            if attempt and director_redo and time.time() - t0 > budget_s:
                print(f"  время на попытки вышло ({budget_s // 60} мин), но пересборку по правкам режиссёра делаю "
                      f"(предел {hard_s // 60} мин)", flush=True)
            try:
                p = make_script_plan(vi) if scripts else make_plan(vi, style, purpose)
            except Exception as ex:                      # noqa: BLE001 — ошибка в плане — не конец дня: следующая попытка
                if not scripts:
                    raise
                render_fail += 1
                print(f"  план {scripts[vi]['id']} упал: {crash_note(ex)}", flush=True)
                scripts[vi] = after_crash(scripts[vi], render_fail)
                continue
            if not p and scripts and best is None and first_mod.on():
                # ворот первой секунды не прошёл ни один сценарий цепочки — этот ролик по старым правилам: день без ролика хуже
                first_mod.retreat(str(([*skipped, *gate_skips] or ["нет кадров"])[-1])[:200])
                scripts[vi] = head_scripts[vi]
                print(f"  первая секунда: не вышло — собираю {scripts[vi]['id']} по старым правилам ({first_mod.why()})", flush=True)
                p = make_script_plan(vi)
            if not p and scripts and ctx.gates and not ctx.gates.get("relaxed") and gate_skips:
                # Блок 1: ни один сценарий цепочки не прошёл ворота (нет хука-доказательства / хука с движением) —
                # лучше ролик с пометкой «не публиковать», чем день без ролика
                ctx.gates = {"relaxed": True, "why": "; ".join(gate_skips[-2:])[:300]}
                scripts[vi] = head_scripts[vi]
                print(f"  ворота качества: ни один сценарий не прошёл — собираю {scripts[vi]['id']} без них "
                      f"(ролик будет «не публиковать»)", flush=True)
                p = make_script_plan(vi)
                ctx.gates = {"relaxed": False}
            if not p:
                if redo.get(vi) and best is not None:
                    # пересборка с правками режиссёра не собралась (замер 17.12: без забракованных планов не хватило
                    # кадров) — в Done первый вариант с пометкой, причина — в отчёт
                    best["director_fixes"] = list(redo[vi]) + ["пересборка не собралась (не хватило кадров) — "
                                                               "оставлен первый вариант"]
                    vb_ = best.get("visual") or {}
                    if use_director and "score" in vb_ and not vb_.get("pass"):
                        best["errors"].append("_CHECK: " + ("; ".join(vb_.get("issues", [])[:3]) or "посмотреть ролик"))
                        no_publish(best, "режиссёр ❌, пересборка по его правкам не собралась")
                break
            first_mod.mark(p)
            wname = f"{len(results) + 1:02d}_{p.template}_{p.purpose}__a{attempt + 1}"
            tried.append(wname)
            if render_fail:
                p.notes.append("рендер с 3D-моделью (Three.js) упал — ролик собран без неё" if not scripts else
                               "первая сборка упала — ролик собран с заменой (причина в логе)")
            try:
                r = produce(p, wname)
            except Exception as ex:                      # noqa: BLE001
                # предпросмотр 30.12: рендер упал на 3D-пролёте (Three.js «createInterpolant») — запуск кончался
                # ошибкой, день остался бы без ролика. Повтор слота — без 3D-модели Three.js (пролёт, 3D-переходы,
                # 3D-биты); снова упал — следующая попытка как обычно
                render_fail += 1
                if scripts:
                    scripts[vi] = after_crash(scripts[vi], render_fail)
                print(f"  рендер {wname} упал: {crash_note(ex)} → повтор "
                      + ("без 3D-модели (Three.js)" if not scripts else "без 3D-перехода" if scripts[vi].get("tr3d_off")
                         else f"с запасным сценарием {scripts[vi]['id']}"), flush=True)
                ctx.models = {}
                continue
            r["attempts"] = attempt + 1
            r["base"] = f"{len(results) + 1:02d}_{p.template}_{p.purpose}"
            if getattr(p, "gate_why", None):
                no_publish(r, p.gate_why)
            vf = set((r.get("visual") or {}).get("failed", []))
            if r["errors"] and vf & {"hook_states_benefit", "text_readable", "text_not_cut"}:
                ctx.avoid_hooks.add(p.hook_id)                # хук не прошёл — в следующей попытке другой
            elif not r["errors"]:
                ctx.avoid_hooks.add(p.hook_id)                # хорошие хуки не повторяем в другие ролики дня
            if scripts:
                if any(e.startswith("3D-переход не попал") for e in r["errors"]) and p.script["id"] not in no3d:
                    sid_ = p.script["id"]
                    cur_ = alt3d.get(sid_) or (scripts[vi].get("visual_pack") or {}).get("transition_3d")
                    if sid_ not in alt3d and cur_ in ALT3D:
                        alt3d[sid_] = ALT3D[cur_]
                        print(f"  3D-переход {cur_} не сел в план B — пробуем {ALT3D[cur_]}", flush=True)
                    else:
                        no3d.add(sid_)
                    best = r
                    continue
                vq_ = r.get("visual") or {}
                from agents import fixes as fixes_a
                # Блок 1 (21.12): ❌ без правок режиссёра — правка из причины (провал хука → другой план хука)
                fx_ = vq_.get("fixes") or fixes_a.from_failed(vq_.get("failed"))
                if use_director and fx_ and "score" in vq_ and not vq_.get("pass") and not redo.get(vi):
                    new_sc, bad_, notes_ = fixes_a.apply(scripts[vi], fx_, getattr(p, "cast", None),
                                                         (getattr(p, "hybrid", None) or {}).get("tr3d"))
                    redo[vi] = notes_
                    scripts[vi] = new_sc
                    ctx.bad_shots |= bad_
                    print(f"  режиссёр: правки → одна пересборка: {'; '.join(notes_)}", flush=True)
                    best = r
                    director_redo = True
                    continue
                if redo.get(vi) and best is not None:          # после пересборки — лучшая по оценке режиссёра
                    s_old = (best.get("visual") or {}).get("score", -1)
                    best = r if vq_.get("score", -1) >= s_old else best
                    best.setdefault("director_fixes", redo[vi])
                else:
                    best = r if best is None or len(r["errors"]) <= len(best["errors"]) else best
                vb_ = best.get("visual") or {}
                if use_director and vb_ and "score" in vb_ and not vb_.get("pass"):
                    # задание 17.12 §2.3: после второго «не прошёл» ролик всё равно в Done — с пометкой и списком
                    best["errors"].append("_CHECK: " + ("; ".join(vb_.get("issues", [])[:3]) or "посмотреть ролик"))
                    # Блок 1 (21.12): ❌ не уходит как ролик дня — в папке qc.txt «НЕ ПУБЛИКОВАТЬ» (вкладка: «Проверь»)
                    no_publish(best, "режиссёр ❌ после пересборки" if redo.get(vi) else "режиссёр ❌, правок нет")
                break
            if not r["errors"] or all(e.startswith("визуальная проверка не выполнена") for e in r["errors"]):
                best = r                                  # без проверки Claude попытки ничего не изменят
                break
            fails = set((r.get("visual") or {}).get("failed", []))
            ctx.qc_fail |= fails
            if "first_frame_explains_product" in fails:
                ctx.avoid_first.add(p.first_shot)
            print(f"  попытка {attempt + 1} не прошла проверки: {'; '.join(r['errors'])}"
                  f" → в следующей учтём: {', '.join(sorted(ctx.qc_fail)) or '—'}", flush=True)
            score = lambda x: (len(x["errors"]), len((x.get("visual") or {}).get("failed", [])))
            if best is None or score(r) < score(best):
                best = r
        if best:
            best["attempts_total"] = len(tried)
            finalize(best, best["base"], tried)
            best["framings"] = note_framings(best["plan"])
            results.append(best)
            if trial:                                     # те же кадры и слова нужны и следующей пробе
                continue
            ctx.avoid_first.add(best["plan"].first_shot)
            remember_run(best["plan"])
            ctx.avoid_hooks.add(best["plan"].hook_id)        # хук ролика дня не повторяется в следующем
            ctx.day_hooks.add(best["plan"].hook_id)
            ctx.avoid_texts |= set(getattr(best["plan"], "text_ids", []))
            ctx.avoid_color = best["plan"].color
    if not args.local and (vis_seen["bad"] or vis_seen["ok"]):
        # до выхода «ни одного ролика»: именно такой запуск (тень 20.12) должен научить вечер не брать эти планы
        try:
            mem_path = f"{dcfg['state']}/{visible_mod.MEMORY}"
            was_ = drive.read_json(mem_path, {}) or {}
            mem_ = visible_mod.remember(was_, vis_seen["bad"], vis_seen["ok"], now.date())
            if mem_ != was_:
                drive.write_json(mem_path, mem_)
            print(f"  память «чехла не видно»: в этом запуске {len(vis_seen['bad'])} планов, всего "
                  f"{len(mem_['shots'])} — вечерний запуск агентов их не берёт", flush=True)
        except Exception as e:                           # noqa: BLE001 — память не должна ронять монтаж
            print(f"  память «чехла не видно» не записана: {str(e)[:120]}", flush=True)
    if len(measured) > n_measured:                       # и когда ролика не вышло: следующая сборка мерить заново не станет
        drive.later(drive.write_json, f"{dcfg['state']}/{EXTENTS}", measured)
    if not results:
        raise SystemExit("Не удалось собрать ни одного ролика: мало годных исходников для шаблонов «одного мира»")

    # --- тест Apple motion до «ок» владельца: ролики — в артефакт Actions, не в Done (не попадут в публикации),
    #     состояние (used.json, manifests) не трогаем
    motion_test = bool(args.motion and not (cfg.get("motion") or {}).get("apple_enabled") and not args.to_drive)
    if motion_test:
        for r in results:
            src_dir = out_root / r["folder"]
            if (src_dir / "video.mp4").exists():
                shutil.copy2(src_dir / "video.mp4", WORK / f"video_{r['folder']}.mp4")
        print("  тест Apple motion: ролики в артефакте Actions (videos-preview), в Done не кладутся", flush=True)

    # --- обложки v3 (docs/covers-v3.md): лучший кадр ролика → обработка в стиле сайта; не вышло — ролик всё равно в Done
    t = time.time()
    from covers import run as covers_run
    from planner import daily_format as dfmt
    cov_on, cov_claude = (cfg.get("covers") or {}).get("enabled", True), None
    if cov_on:                                           # выключены — и Диск о них не спрашиваем
        cov_index = (json.loads((WORK / "covers_index.json").read_text()) if (WORK / "covers_index.json").exists()
                     else {"items": []}) if args.local else drive.read_json(f"{dcfg['state']}/covers_index.json", {"items": []})
        cov_budget = {} if args.local else drive.read_json(f"{dcfg['state']}/agents_budget.json", {})
        visible = {s_["id"]: (s_.get("vision") or {}).get("case_visible_ratio")
                   for f_ in index["files"].values() for s_ in f_.get("shots", [])}
        jobs = []
        for k_, r in enumerate(results):
            p = r["plan"]
            sc_ = getattr(p, "script", None) or {}
            ser_ = sc_.get("series")
            jobs.append({"name": r["folder"], "segments": p.segments, "color": p.color, "world": getattr(p, "world", None),
                         "cover": sc_["cover"] if "cover_text" in (sc_.get("cover") or {}) else dfmt.cover_block(p.color, seed + k_),
                         "series": ser_ if isinstance(ser_, dict) and ser_.get("n") else None,
                         "out_dir": out_root / r["folder"], "seed": seed + k_, "visible": visible})
        cov_claude = None if args.local else covers_run.claude_for(cfg)     # нет ключа/кредита → без API (по баллам)
        cov_res, cov_index_new, cov_budget_new = covers_run.build_all(
            jobs, get_src=get_src, remotion=REMOTION, work=WORK, index=cov_index, budget_data=cov_budget, cfg=cfg,
            claude=cov_claude, log=lambda m: print(m, flush=True))
        for r, cr in zip(results, cov_res):
            r["cover"] = cr
            if cr.get("status") == "ok":                      # превью в отчёт (ветка отчётов — только картинки)
                shutil.copy2(out_root / r["folder"] / "cover.jpg", WORK / f"cover_{r['folder']}.jpg")
        if args.local:
            (WORK / "covers_index.json").write_text(json.dumps(cov_index_new, ensure_ascii=False))
    timing["обложки"] = time.time() - t

    # --- на Диск (Done/<дата>/<номер>)
    def style_of(path: Path) -> dict | None:
        """Числа стиля готового ролика (analyze/style_metrics, ~2 с на ролик) — сбой замера не трогает ролик."""
        if not (cfg.get("style") or {}).get("report", True) or not path.exists():
            return None
        t_ = time.time()
        try:
            from agents import style_profile as spf_
            return spf_.measure(path, cfg)
        except Exception as e:                           # noqa: BLE001
            print(f"  стиль: замер не вышел ({type(e).__name__}: {str(e)[:100]})", flush=True)
            return None
        finally:
            timing["стиль (замер)"] = timing.get("стиль (замер)", 0) + time.time() - t_

    first_no = 1
    if not args.local and not motion_test:
        first_no = shelf.next_number(drive, cfg, folder)      # в этот день уже есть ролики — продолжаем нумерацию
        t = time.time()
        for r in results:
            # решение владельца 28.11.2026: не прошедший проверку ролик всё равно кладём — с пометкой
            # владелец 02.12: папка дня — только дата; без qc.txt и без пометки _CHECK. 25.12: ролик и его папка названы датой
            # («27 декабря»), номер — у проб и со второго ролика дня (planner/shelf)
            remote = shelf.name(folder, first_no + results.index(r))
            print(f"  на Диск {folder}/{remote}", flush=True)
            # fix-01 §8: имя по схеме — версия с музыкой; clean-версию не делаем (решение владельца 27.11)
            src_dir = out_root / r["folder"]
            up = out_root / "_upload" / remote
            shutil.rmtree(up, ignore_errors=True)
            up.mkdir(parents=True)
            if is_clean(r) and r["plan"].audio_mode == "sfx_only":
                shutil.copy2(src_dir / "video.mp4", up / "video_clean.mp4")
            else:
                shutil.copy2(src_dir / "video.mp4", up / shelf.video(f"{folder}/{remote}"))
                if is_clean(r) and (src_dir / "video_clean.mp4").exists():
                    shutil.copy2(src_dir / "video_clean.mp4", up / "video_clean.mp4")
            for f_ in ("cover.jpg", "cover_grid.jpg"):    # обложки v3 (только если прошли проверку)
                if (r.get("cover") or {}).get("status") == "ok" and (src_dir / f_).exists():
                    shutil.copy2(src_dir / f_, up / f_)
            caps = captions(r)
            r["captions"] = caps
            # обновление 01, раздел 2: длина по графемам (не режем), повторы с роликами дня и последними 10
            from qc import captions as capqc
            grp_ = lambda x: (getattr(x["plan"], "script", None) or {}).get("compare_group")       # noqa: E731
            day_ = [{**q["captions"], "_where": f"{folder}/{shelf.name(folder, first_no + results.index(q))}"} for q in results
                    if q is not r and q.get("captions") and not (grp_(q) and grp_(q) == grp_(r))]
            recent_ = [{**c_, "_where": "один из последних 10 роликов"}
                       for d_ in used_all.get("days", [])[-10:] for c_ in d_.get("caption_texts", [])][-10:]
            opts_ = (getattr(r["plan"], "script", None) or {}).get("captions_options") or {}
            if opts_ and capqc.repeats(caps, day_ + recent_):
                # формат дня (06.12): поле повторяет ролик дня / последние 10 → первый вариант из банка, что не
                # повторяет и проходит проверку фактов (сами варианты — только из фактов бренда)
                scr_ = [sc["text"].replace(" / ", " ") for sc in r["plan"].props["screens"]]
                for k_ in ("tiktok", "instagram", "pinned_comment"):
                    if not capqc.repeats({k_: caps.get(k_) or ""}, day_ + recent_):
                        continue
                    for cand_ in opts_.get(k_) or []:
                        if k_ != "pinned_comment":
                            cand_ = text_check.short_caption(cand_)       # старые сценарии: длинные варианты
                        errs_ = [] if k_ == "pinned_comment" else [
                            e for e in text_check.check_caption(cand_, k_, scr_) if not e.startswith("эмодзи")]
                        if not errs_ and not capqc.repeats({k_: cand_}, day_ + recent_):
                            caps[k_] = cand_
                            break
            # праздники (docs/xmas-2026.md 3.3): закреплённый комментарий задан брифом и одинаков 15–23 и 24–28 —
            # повтор намеренный, проверяем только подписи TikTok и Instagram
            keys_ = ("tiktok", "instagram") if (getattr(r["plan"], "script", None) or {}).get("locked_text") \
                else ("tiktok", "instagram", "pinned_comment")
            cap_errs = capqc.too_long(caps) + capqc.repeats(caps, day_ + recent_, keys=keys_)
            if cap_errs:
                r["errors"] = list(r.get("errors") or []) + cap_errs
            (up / "caption_tiktok.txt").write_text(caps["tiktok"] + "\n", encoding="utf-8")
            (up / "caption_instagram.txt").write_text(caps["instagram"] + "\n", encoding="utf-8")
            if caps.get("pinned_comment"):
                (up / "pinned_comment.txt").write_text(caps["pinned_comment"] + "\n", encoding="utf-8")
            if label_ := voice_mod.label(cfg, getattr(r["plan"], "voice", None)):   # вкладка публикаций и scripts/publish узнают голос по нему
                (up / voice_mod.MARK).write_text(label_ + "\n", encoding="utf-8")
            if (src_dir / voice_mod.PLAIN).exists():                     # проба :pair — тот же ролик без голоса
                shutil.copy2(src_dir / voice_mod.PLAIN, up / voice_mod.PLAIN)
            if r["errors"]:                               # причины — только в отчёте и манифесте (файла qc.txt нет)
                print(f"  {folder}/{remote}: {'; '.join(r['errors'])}", flush=True)
            if r.get("no_publish"):
                # Блок 1 (владелец 21.12 одобрил порядок): ролик с ❌ после пересборки — не ролик дня. qc.txt — только
                # у таких роликов: вкладка публикаций показывает на карточке «Проверь»
                (up / "qc.txt").write_text(no_publish_text(r), encoding="utf-8")
                print(f"  {folder}/{remote}: НЕ ПУБЛИКОВАТЬ — {'; '.join(r['no_publish'])}", flush=True)
            # бриф 20.12, часть A: стиль готового ролика в цифрах — для отчёта и дрейфа (на сам ролик не влияет)
            r["style"] = style_of(src_dir / "video.mp4")
            drive.upload_dir(up, f"{dcfg['done']}/{folder}/{remote}")      # одной командой — быстрее
            back_ = WORK / "captions_back" / remote       # и обратно — одной
            shutil.rmtree(back_, ignore_errors=True)
            back_.mkdir(parents=True)
            try:
                drive.download_dir(f"{dcfg['done']}/{folder}/{remote}", back_, "*.txt")
            except drive.DriveError as e:
                print(f"  подписи с Диска одной командой не пришли — по одной: {str(e)[:120]}", flush=True)
            for txt_ in sorted(up.glob("*.txt")):         # подписи на Диске — байт-в-байт как локально (эмодзи, €)
                if (back_ / txt_.name).exists() and (back_ / txt_.name).read_bytes() == txt_.read_bytes():
                    continue
                try:
                    if not drive.verify_remote(txt_, f"{dcfg['done']}/{folder}/{remote}/{txt_.name}"):
                        r["errors"] = list(r.get("errors") or []) + [f"{txt_.name} на Диске не совпал байт-в-байт"]
                except drive.DriveError as e:
                    print(f"  проверка {txt_.name}: {e}", flush=True)
        manifest = {"date": f"{now:%Y-%m-%d}", "mode": args.mode, "run_id": os.environ.get("GITHUB_RUN_ID"),
                    **({"preview": True} if preview else {}),
                    "items": [manifest_item(i, r) for i, r in enumerate(results, 1)]}
        drive.write_json(f"{dcfg['state']}/manifests/{manifest_name}.json", manifest)   # в Done — только ролики
        xl_ = [json.dumps({"date": str(xmas_state.get("day")), "made_at": now.isoformat(timespec="minutes"),
                           "folder": f"{folder}/{shelf.name(folder, first_no + i_)}", "slot": it_.get("slot"), "plan_id": it_.get("plan_id"),
                           "phase": it_.get("phase"), "promo": bool(it_.get("promo")), "cutoff": it_.get("cutoff_used"),
                           "spare": "_spare" in str(it_.get("script_id"))}, ensure_ascii=False)
               for i_, it_ in enumerate(manifest["items"]) if it_.get("season")]
        if xl_ and not preview:                       # праздники: что реально ушло в монтаж (раздел 1)
            lp_ = f"{dcfg['state']}/holiday/xmas_2026_log.jsonl"
            drive.write_text(lp_, drive.read_text(lp_, "") + "\n".join(xl_) + "\n")
        if cov_on:
            drive.write_json(f"{dcfg['state']}/covers_index.json", cov_index_new)
        if cov_claude:
            drive.write_json(f"{dcfg['state']}/agents_budget.json", cov_budget_new)
        def day_record(rs: list[dict]) -> dict:
            """Что показали зрителю: по этой записи соседние дни не повторяют дубли, музыку, 3D-сцену и переход."""
            return {
                "date": f"{now:%Y-%m-%d}", "hooks": [r["plan"].hook_id for r in rs],
                "texts": [x for r in rs for x in getattr(r["plan"], "text_ids", [])],
                "captions": [r.get("caption_key") for r in rs if r.get("caption_key")],
                "caption_texts": [{k_: (r.get("captions") or {}).get(k_) for k_ in ("tiktok", "instagram", "pinned_comment")}
                                  for r in rs if r.get("captions")],
                "scenarios": [getattr(r["plan"], "signature", "") for r in rs],
                "first_shots": [r["plan"].first_shot for r in rs],
                "shots": [x["shot"] for r in rs for x in r["plan"].shots if x.get("shot")],
                "templates": [r["plan"].template for r in rs],
                # ИИ-агенты (задание 17.12 §2.5): ротация форматов и миров
                "formats": [(getattr(r["plan"], "script", None) or {}).get("format")
                            or ("xmas" if (getattr(r["plan"], "script", None) or {}).get("season") else "studio3d")
                            for r in rs],
                "worlds": [getattr(r["plan"], "world", None) for r in rs],
                "tracks": [Path(str(getattr(r["plan"], "track_path", None))).name for r in rs
                           if getattr(r["plan"], "track_path", None)],
                # с какой секунды звучал трек: в другой раз — другой его кусок (audio/variety, владелец 22.12)
                "music": [{"track": Path(str(r["plan"].track_path)).name, "start": r["plan"].track.start_s,
                           **tune_mod.brief(getattr(r["plan"], "hits", None), (getattr(r["plan"], "tuned", None) or {}).get("kind"))} for r in rs
                          if getattr(r["plan"], "track_path", None) and getattr(r["plan"], "track", None)],
                # был ли голос и почему: потолок за неделю (planner/voice.full) и сравнение удержания (agents/stats)
                **({"voice": [voice_mod.brief(r["plan"].voice) for r in rs if getattr(r["plan"], "voice", None)]}
                   if any(getattr(r["plan"], "voice", None) for r in rs) else {}),
                # первая секунда: место хука (перчатки и студия — раз в неделю) и старое начало против нового (agents/stats)
                **({"first": first_mod.record(rs[0]["plan"], rs[0]["plan"].props["fps"])} if rs and getattr(rs[0]["plan"], "script", None) else {}),
                "framings": [x for r in rs for x in r.get("framings", [])],
                "segments": [f"{sg.file_id}#{sg.src_start:.2f}-{sg.src_start + sg.src_dur:.2f}"
                             for r in rs for sg in r["plan"].segments],
                "text_behind": [bool((getattr(r["plan"], "text_behind", None) or {}).get("applied"))
                                and folder != "_xmas_TEST" for r in rs],
                "sfx": sorted({c_["file"] for r in rs for c_ in (getattr(r["plan"], "sfx", None) or [])
                               if c_.get("file")}),
                # гибрид: приёмы середины и сцены Plaire — чередование по дням и очередь сцен (владелец 18.12)
                "mid3d": [m_ for r in rs for m_ in (getattr(r["plan"], "hybrid_mid", None) or [])],
                "scenes3d": [c_["lib3d"].rsplit("_", 1)[0] for r in rs for c_ in r["plan"].props.get("clips", [])
                             if str(c_.get("lib3d") or "").startswith("sc_")],
                "tr3d": [k_ for r in rs for k_ in [(getattr(r["plan"], "hybrid", None) or {}).get("tr3d")] if k_]}

        # ручные запуски — тоже настоящие ролики: в used.json; тесты ИИ-агентов (_agents_TEST) и предпросмотр — нет
        if folder != "_agents_TEST" and not preview:
            used_all.setdefault("days", []).append(day_record(results))
            used_all["days"] = used_all["days"][-400:]           # история на год: тексты не повторяются
            drive.write_json(f"{dcfg['state']}/used.json", used_all)
        elif pv_day and folder == "_agents_TEST":        # превью будущего дня: проверенное может выйти в свой день само (planner/release)
            from planner import release as release_mod
            for i_, r in enumerate(results):
                at_ = f"{folder}/{shelf.name(folder, first_no + i_)}"
                release_mod.keep(drive, cfg, pv_day, at_, manifest["items"][i_], day_record([r]))
                if pv_day > now.date() and manifest["items"][i_].get("publish"):      # прошёл ворота — в свой день и выйдет
                    ahead.assign(drive, cfg, pv_day, at_, now.date())
                (WORK / "preview_folder.txt").write_text(f"{dcfg['done']}/{at_}", encoding="utf-8")
                made_ = out_root / "_upload" / at_.rsplit("/", 1)[1] / shelf.video(at_)
                if made_.exists():                         # копию для просмотра (scripts/peek_source) делаем из этого же файла
                    have_ = WORK / "peek" / "done" / f"{dcfg['done']}/{at_}/{made_.name}".replace("/", "__")
                    have_.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(made_, have_)
        if any(r.get("style") for r in results):
            # стиль против профиля референсов: 2–4 строки в отчёт; дрейф за 14 дней — только настоящие ролики дня
            try:
                from agents import style_profile as spf_
                prof_ = drive.read_json(f"{dcfg['state']}/{spf_.PROFILE}", None)
                for r in results:
                    r["style_lines"] = spf_.report_lines(r.get("style"), prof_)
                if folder not in ("_agents_TEST",) and not preview:
                    dr_ = drive.read_json(f"{dcfg['state']}/{spf_.DRIFT}", {}) or {}
                    for i_, r in enumerate(results):
                        if r.get("style"):
                            dr_ = spf_.update_drift(dr_, f"{now:%Y-%m-%d}", f"{folder}/{shelf.name(folder, first_no + i_)}", r["style"], prof_)
                    drive.write_json(f"{dcfg['state']}/{spf_.DRIFT}", dr_)
            except Exception as e:                       # noqa: BLE001 — отчёт о стиле не нужен для ролика
                print(f"  стиль: сравнение не вышло ({type(e).__name__}: {str(e)[:100]})", flush=True)
        timing["загрузка на Диск"] = time.time() - t
    timing["всего"] = time.time() - t0

    # --- отчёт
    hooks = {t["id"]: t for t in texts}
    L = [f"# Шаг 4. Тестовые ролики ({folder})", "", f"seed: `{seed}` (повторить тот же монтаж: run с этим seed)", ""]
    if preview:
        L += ["Предпросмотр: в used.json и журнал праздника не записан — ежедневный запуск выберет кадры, сцену "
              "и приём середины так же, как здесь.", ""]
    if xmas_state:
        made_ = {(getattr(r["plan"], "script", None) or {}).get("plan_id") for r in results}
        plan_ids_ = [v_["id"] for v_ in (xmas_mod.day_plan(xmas_state["day"]) or {}).get("videos", [])]
        L += [f"**Праздники {xmas_state['day']}** — фаза {xmas_state['phase']}, промо FIRST20 "
              f"{'вкл' if xmas_state['promo'] else 'выкл'}, отсечка {xmas_state['cutoff'] or 'нет'}."]
        if not xmas_state["promo"]:
            L.append(f"FIRST20 закончился/выключен, с {xmas_state['day']} тексты без промо.")
        if xmas_state.get("expired"):
            L.append("Смонтированы, но не опубликованы, срок текста прошёл (помечены в manifest "
                     "cutoff_expired/promo_expired, во вкладке не трогал): " + ", ".join(xmas_state["expired"])
                     + ". Эти ролики не публикуйте — в них «Order by…» или промо, которых уже нет.")
        miss_ = [x for x in plan_ids_ if x not in made_]
        if int(daily_cfg.get("per_day", 2)) == 1:          # второй ролик пары не делается по плану (1 в день)
            want_ = {(getattr(r["plan"], "script", None) or {}).get("plan_id") for r in results} | {
                sc_.get("plan_id") for sc_ in (scripts or [])}
            miss_ = [x for x in miss_ if x in want_]
        if miss_:
            L.append("Не вышли: " + ", ".join(miss_) + " (пропущенный день не переносится).")
        L.append("")
    # fix-01 §1: цифры по индексу и что доснять
    from collections import Counter
    sett = Counter(sh["shot"]["vision"].get("setting") for sh in shots)
    wrld = Counter(sh["shot"]["vision"].get("world") for sh in shots)
    L += ["## Индекс", f"- годных планов: {len(shots)}",
          "- по сценам: " + ", ".join(f"{k} {sett.get(k, 0)}" for k in ("street", "hands", "pocket_bag", "wallet_before",
                                                                       "studio", "indoor_lifestyle", "other")),
          "- по мирам: " + ", ".join(f"{k} {n}" for k, n in wrld.most_common()),
          f"- открытый чехол, видно 2 шт.: {sum(1 for sh in shots if sh['shot']['vision'].get('two_visible'))}",
          f"- оба цвета в кадре: {sum(1 for sh in shots if sh['shot']['vision'].get('both_colors_in_frame'))}", ""]
    if not sett.get("pocket_bag") or not sett.get("wallet_before") or not sett.get("street"):
        L += ["## Что доснять (fix-01)",
              "1. Рука достаёт чехол из кармана джинсов / куртки — 3–5 с, 2–3 дубля.",
              "2. Чехол кладут в сумку / клатч — 3–5 с.",
              "3. Улица вечером: чехол в руке, город на фоне (боке) — 3–5 с.",
              "4. Презерватив в обычном кошельке, мятая упаковка крупно — 3–5 с.",
              "5. Открытие магнита рукой крупно, со звуком щелчка (60 fps) — 2–3 с.",
              "6. Чехол сбоку на уровне стола (показать толщину) — 3 с.",
              "7. Открытый чехол, внутри видны оба презерватива, чехол целиком в кадре (fix-03).",
              "Все кадры — без фильтров, вертикально или 4K горизонтально, чехол в фокусе.", ""]

    def report_of(r) -> list[str]:
        p = r["plan"]
        a = r["audio"]
        snd = "тишина" if a.get("silent") else f"{a['lufs']:.1f} LUFS, пик {a['true_peak']:.1f} dBTP"
        mu = a.get("music")
        ly = (mu or {}).get("lyrics") or {}
        # сами слова песни в отчёт не пишем: ветка отчётов публичная, а тексты чужие
        voc = ("" if not mu else f"песня ({ly.get('lang') or '?'}){', есть мат' if ly.get('swears') else ''}; " if ly.get("vocals") else
               "слов нет (Whisper); " if "vocals" in ly else f"Whisper: {ly['skipped']}; " if ly.get("skipped") else "")
        snd = (f"музыка «{mu['title']}», {mu['bpm']:.0f} BPM, с {mu['start_s']:.1f} с"
               + (f" ({mu['why']})" if mu.get("why") else "") + "; " + voc if mu
               else "⚠️ без музыки (папка Music пустая); ") + snd
        return [f"## {r['folder']}",
              f"- {p.purpose}, {p.duration_s:.1f} с, {len(p.segments)} планов, цвет {p.color}, сетка {p.bpm:.0f} BPM",
              (f"- монтаж по сценарию: мир {p.checks.get('world')} {int(p.checks.get('world_share', 0) * 100)} % "
               f"{'✅' if p.checks.get('world_consistency') else '❌'} · руки {'✅' if p.checks.get('hands_consistency') else '❌'}"
               f" · цвет {'✅' if p.checks.get('color_consistency') else '❌'} · время чтения "
               f"{'✅' if p.checks.get('reading_time_ok') else '❌'}" if getattr(p, "script", None) else
               f"- fix-03: мир {p.checks.get('world')} {int(p.checks.get('world_share', 0) * 100)} %, смен мира "
               f"{p.checks.get('world_changes')} {'✅' if p.checks.get('world_consistency') else '❌'} · руки "
               f"{'✅' if p.checks.get('hands_consistency') else '❌'} · цвет {'✅' if p.checks.get('color_consistency') else '❌'}"
               f" · текст = план {'✅' if p.checks.get('text_shot_match') else '❌'} · внутри в первые 3 с "
               f"{'✅' if p.checks.get('inside_early') else '❌'}" if 'world' in p.checks else "- fix-03: —"),
              "- планы: " + shots_line(getattr(p, "shots", None) or []),
              "- тексты: " + " → ".join(f"«{sc['text']}»" for sc in p.props['screens']),
              # гибрид (сцены Stage, пролёт, Blender-вставки) — своя строка: прежняя «переход нет, доля 3D 0 %»
              # противоречила замечаниям гибрида («3D 25 % ролика», 19.12)
              "- 3D: " + ((lambda hy: f"гибрид — сцены {', '.join(hy.get('stages') or []) or 'нет'}, переход "
                                      f"{tr3d_mod.ABOUT.get(hy.get('tr3d'), 'чехол') + ' на склейке ' + str(hy['sweep']) + '→' + str(hy['sweep'] + 1) if hy.get('sweep') is not None else 'нет'}, "
                                      f"доля 3D {int(hy.get('share3d', 0) * 100)} %")(p.hybrid) if getattr(p, "hybrid", None) else
                          (lambda th: (f"переход {th.get('transition') or 'нет'}, 3D-планы "
                                      f"{', '.join(th.get('segment') or []) or 'нет'}, финал {th.get('endcard') or 'нет'}, модель {th.get('model')}, "
                                      f"доля 3D {int(th.get('share', 0) * 100)} %") if th else "нет")(getattr(p, "three", None)))
              + (lambda lb: f"; Blender: {', '.join(c['lib3d'] for c in lb)} "
                            f"({sum(c['durationInFrames'] for c in lb) / p.props['fps']:.1f} с)" if lb else "")(
                  [c for c in p.props.get("clips", []) if c.get("lib3d")])
              + (f"; тон чехла — как в {'; '.join(p.tone3d)}" if getattr(p, "tone3d", None) else ""),
              f"- проверки: первая склейка {p.checks.get('first_cut_s')} с, склейки на долях "
              f"{'✅' if p.checks.get('cuts_on_beats', True) else '❌'}, целые такты {'✅' if p.checks.get('whole_bars', True) else '❌'}, "
              f"самый длинный план {p.checks.get('max_shot_s')} с, цена на экране: {'да' if p.checks.get('price_on_screen') else 'нет'}"
              + (f", не хватает: {', '.join(p.missing)}" if p.missing else ""),
              (f"- текст: «{' / '.join(hooks[p.hook_id]['screens'])}» (`{p.hook_id}`)" if p.hook_id in hooks else
               f"- сценарий `{p.script['id']}` ({p.script.get('type')}): {' → '.join(b['role'] for b in p.script['beats'])}; "
               f"раскладка {p.script.get('visual_pack', {}).get('layout')}, анимация {p.script.get('visual_pack', {}).get('text_anim')}, "
               f"звук {p.audio_mode}" + (f"; замечания монтажа: {'; '.join(p.notes)}" if p.notes else "")),
              f"- исходники: " + ", ".join(sorted({s.name for s in p.segments})),
              *(f"- {x_}" for x_ in getattr(p, "tune_lines", None) or []),
              *([f"- {voice_mod.line(p.voice)}"] + ([f"- **{label_}** (в TikTok — при публикации черновика)"] if (label_ := voice_mod.label(cfg, p.voice)) else [])
                if getattr(p, "voice", None) else []),
              "- чехол в кадре: " + ("; ".join(getattr(p, "visible_notes", None) or []) or "во всех планах ✅"),
              f"- звук: {snd}; SFX: " + (", ".join(f"{c['kind']} «{c['file']}» {c['t']:.1f} с" for c in p.sfx) or "нет"),
              *(["- щелчок на закрытии: " + ", ".join(f"{c_['t']:.1f} с ({c_['over']:+.1f} дБ к музыке рядом)"
                                                     for c_ in a["clicks"])] if a.get("clicks") else []),
              *([f"- качество (этап A): " + quality_line(r["quality"])] if r.get("quality") else []),
              *([f"- качество (этап C): " + quality_c_line(r.get("quality") or {}, r.get("cover") or {},
                                                          next((sc_.get("behindSkip") for sc_ in p.props["screens"]
                                                               if sc_.get("behindSkip")), None) or tb_why or None)]
                if r.get("quality") is not None else []),
              (f"- HyperFrames: " + ("; ".join(n_.replace("HyperFrames: ", "") for n_ in p.hf.get("notes", []))
                                     or p.hf.get("skipped", "—")) if getattr(p, "hf", None) else "- HyperFrames: —"),
              # бриф 20.12, часть A: только метрики вне диапазона профиля референсов (2–4 строки)
              *(["- стиль против референсов:"] + [f"  - {x_}" for x_ in r["style_lines"]] if r.get("style_lines") else []),
              f"- попыток: {r.get('attempts_total', r.get('attempts', 1))} (взята {r.get('attempts', 1)}-я); луп SSIM: {p.checks.get('loop_ssim', '—')}",
              "- визуально (Claude): " + ("—" if not r.get("visual") else
                                          ("✅" if r["visual"]["pass"] else "❌ " + ", ".join(r["visual"]["failed"]))
                                          + ("; " + "; ".join(r["visual"].get("issues", [])[:3]) if r["visual"].get("issues") else "")),
              *(f"- {x_}" for x_ in first_mod.report(p, p.props["fps"])),
              *([f"- {problem_mod.tell(p.script if getattr(p, 'opener', None) else problem_mod.bare(p.script), used_all.get('days'), dt.date.fromisoformat(a_day) if a_day else now.date())}"]
                if problem_mod.live() and getattr(p, "script", None) else []),
              *([f"- ворота (Блок 1): внутри чехла видно {p.proof['inside_s']} с в первые 3 с (с {p.proof['first_s']} с), "
                 f"движение хука {p.proof['hook_flow']} % кадра/с — " + ("✅" if p.proof["ok"] else "❌ " + str(p.proof["why"]))]
                if getattr(p, "proof", None) else []),
              *([("- надпись ↔ кадр (Блок 1): " + ("✅" if not p.claims_bad else "❌ " + "; ".join(p.claims_bad[:3])))]
                if getattr(p, "claims_bad", None) is not None else []),
              "- проверка: " + ("✅" if not r["errors"] else "❌ " + "; ".join(r["errors"])),
              *([f"- **НЕ ПУБЛИКОВАТЬ** (qc.txt в папке): {'; '.join(r['no_publish'])}"] if r.get("no_publish") else []),
              ("- обложка: " + (f"{r['cover']['recipe']}, кадр {r['cover']['frame']}, ΔE {r['cover']['delta_e']}, "
                                f"попыток {r['cover']['attempts']}; " + "; ".join(r["cover"].get("notes", [])[:2])
                                if (r.get("cover") or {}).get("status") == "ok"
                                else "выключена (config covers.enabled)" if not r.get("cover")
                                else "cover: failed — " + (r.get("cover") or {}).get("reason", "")[:200])), ""]

    for r in results:
        try:
            L += report_of(r)
        except Exception as e:                           # noqa: BLE001 — ролик уже на Диске: отчёт не роняет запуск
            import traceback
            traceback.print_exc()
            L += [f"## {r['folder']}", f"- отчёт не собрался ({type(e).__name__}: {str(e)[:120]}) — ролик на Диске", ""]
    if skipped:
        L.append(f"- Пропущены шаблоны (мало исходников): {', '.join(skipped)}")
    L.append(f"- Ворота качества (Блок 1): {gates_note}")
    L += ["## Время", ""] + [f"- {k}: {v / 60:.1f} мин" for k, v in timing.items()]
    if lessons_new and not args.local:
        try:
            la_ = drive.read_json(f"{dcfg['state']}/editor_lessons.json", {})
            la_["items"] = (la_.get("items") or []) + lessons_new
            la_["items"] = la_["items"][-60:]
            drive.write_json(f"{dcfg['state']}/editor_lessons.json", la_)
        except Exception as e:                           # noqa: BLE001
            print(f"  журнал уроков не записан: {str(e)[:120]}", flush=True)
    if director_spend is not None and director_spend.rows:
        L.append(f"- Режиссёр-контролёр: {len(director_spend.rows)} вызов(а) ≈ ${director_spend.total('director'):.3f} "
                 f"(вход {sum(r_['input_tokens'] + r_['cache_read_input_tokens'] + r_['cache_creation_input_tokens'] for r_ in director_spend.rows)}"
                 f", выход {sum(r_['output_tokens'] for r_ in director_spend.rows)} токенов)")
        for r in results:
            if r.get("director_fixes"):
                L.append(f"  - {r['folder']}: правки режиссёра — " + "; ".join(r["director_fixes"]))
        if not args.local:
            try:
                from covers.budget import Budget
                bd_ = drive.read_json(f"{dcfg['state']}/agents_budget.json", {})
                b_ = Budget(bd_, (cfg.get("budget") or {}).get("monthly_usd", 10.0))
                for r_ in director_spend.rows:
                    b_.add(r_["usd"], 1, "director")
                drive.write_json(f"{dcfg['state']}/agents_budget.json", bd_)
                by_ = b_.month.get("by") or {}
                L.append(f"- Claude за сегодня ${b_.today:.3f}, за месяц ${b_.spent:.2f} из ${b_.limit:.2f} (по агентам: "
                         + ", ".join(f"{k_} ${float(v_):.3f}" for k_, v_ in sorted(by_.items())) + ")")
            except Exception as e:                       # noqa: BLE001
                print(f"  журнал расходов режиссёра не записан: {str(e)[:120]}", flush=True)
    if agents_note:
        L.append(f"- ИИ-агенты: {agents_note}")
    if inside_lab is not None and inside_lab.usage.calls:
        u = inside_lab.usage.as_dict()
        L.append(f"- Claude (карта «внутри видно», новые планы): {u['calls']} запросов ≈ ${u['cost_usd']:.4f}")
        if not args.local:
            try:
                from covers.budget import Budget
                bd_ = drive.read_json(f"{dcfg['state']}/agents_budget.json", {})
                Budget(bd_, (cfg.get("budget") or {}).get("monthly_usd", 10.0)).add(u["cost_usd"], u["calls"], "inside")
                drive.write_json(f"{dcfg['state']}/agents_budget.json", bd_)
            except Exception as e:                       # noqa: BLE001
                print(f"  журнал расходов (карта) не записан: {str(e)[:120]}", flush=True)
    if vision_usage and vision_usage.calls:
        u = vision_usage.as_dict()
        L.append(f"- Claude (визуальная проверка): {u['calls']} запросов ≈ ${u['cost_usd']:.3f}")
        if not args.local:                                # в общий журнал расходов (лимит дня и месяца)
            try:
                from covers.budget import Budget
                bd_ = drive.read_json(f"{dcfg['state']}/agents_budget.json", {})
                b_ = Budget(bd_, (cfg.get("budget") or {}).get("monthly_usd", 10.0))
                b_.add(u["cost_usd"], u["calls"], "qc")
                drive.write_json(f"{dcfg['state']}/agents_budget.json", bd_)
                L.append(f"- Claude за сегодня ${b_.today:.3f}, за месяц ${b_.spent:.2f} из ${b_.limit:.2f}")
            except Exception as e:                       # noqa: BLE001
                print(f"  журнал расходов Claude не записан: {str(e)[:120]}", flush=True)
    md = "\n".join(L)
    (WORK / "videos_report.md").write_text(md)
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n")
    # решение владельца (вариант Б): ролик с замечаниями проверки — не сбой, он лежит в Done с пометкой _CHECK.
    # Сбой (письмо от GitHub) — только если роликов меньше, чем нужно на день.
    return 0 if len(results) >= len(want) else 1


if __name__ == "__main__":
    sys.exit(main())
