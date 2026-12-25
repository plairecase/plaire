"""Библиотека 3D-планов Blender: план рендера, сборка клипов, выгрузка (workflow blender_library.yml).

    python -m render3d.library_plan plan [--force] [--stills] [--shots cut_float,dark_reveal]
                                                                # модели, подбор цвета, список кусков → GITHUB_OUTPUT
    python -m render3d.library_plan render --shot turntable --color cognac --part 0/3   # кусок клипа
    python -m render3d.library_plan finish                      # кадры → mp4, лист превью, Диск, manifest.json

На Диск пишем только в `_autoedit_state/3d_library/` (правило владельца: писать можно только в Done и
_autoedit_state). В лог и в отчёт — имена файлов, без ID Диска (репозиторий публичный). Реальные кадры в отчёт
не попадают: в листе только 3D и плашки среднего цвета.

Планы трёх модулей: студийные blender_library.SHOTS (mp4), пакет под reference blender_pack.SHOTS — чехол без фона
(WebM VP9 с альфа-каналом + точки деталей для выносок в manifest) и тёмное кино (mp4), и 10 сцен Plaire
blender_scenes.SHOTS (владелец 18.12) — полный кадр в декорации (mp4) с цветом надписи (`ink`) в manifest,
motion_scenes.SHOTS (22.12) — сцены 3D motion: физика, штукатурка в цветах сайта, низкое солнце, day_scenes.SHOTS (23.12) —
чистая студия; когда их хватает, ролик дня берёт только их. Воды и моря в 3D нет (владелец 24.12: «Убери 3д motion с водой.
Не добавляй ее никогда»): клип сцены, которой нет в коде, в ролик не попадает, даже если лежит на Диске (daily_clips).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WORK = ROOT / "work" / "lib"
MODELS = WORK / "models"
LIB_DIR = "3d_library"
COLORS = ("cognac", "black")
PARTS = 5                       # кусков на клип: ~18 кадров × ~3 мин (декорация, CI 4 ядра) ≈ 55 мин
STILL_AT = (0.15, 0.5, 0.85)


def _cfg() -> dict:
    return json.loads((ROOT / "config.json").read_text())


def lib_cfg(cfg: dict) -> dict:
    """Настройки библиотеки. case: glb — модель владельца, twin — точный двойник (case_v3); LIB_CASE и LIB_MAX — для
    ручного запуска. max_clips — не больше стольких клипов за запуск (первыми — first), остальное — в следующий."""
    d = {"shots": None, "samples": 24, "res": "1080x1920", "parts": PARTS, "case": "glb", "max_clips": 0, "first": []}
    d.update(cfg.get("3d", {}).get("blender", {}))
    d["case"] = os.environ.get("LIB_CASE") or d["case"]
    d["max_clips"] = int(os.environ.get("LIB_MAX") or d["max_clips"] or 0)
    return d


def is_twin(lc: dict) -> bool:
    return lc["case"] == "twin"


def store(lc: dict) -> tuple[str, str, str]:
    """(раздел клипов, раздел цвета, добавка к имени файла): клипы двойника лежат рядом с прежними, а не вместо."""
    return ("twin", "tunes_twin", "_v3") if is_twin(lc) else ("clips", "tunes", "")


# Правки case_v3.py и case_look.py, после которых закрытый чехол снаружи остался прежним (поменялось только нутро):
# клипы без раскрытия, снятые с прежним ключом, остаются. {новый: прежний}; любая следующая правка — новый ключ.
SAME_OUTSIDE = {"ed2602bde2": "510ec23dfa"}
# То же для сцен: из hero_scenes ушла вода, у сцен фильмов поменялся только текст общих функций, картинка прежняя.
SAME_LOOK = {"e4dbc53b2f": "7e9e9b7501", "f469d1441c": "770577e614"}


def opening() -> set:
    """Планы, где видно, что внутри чехла."""
    from render3d import blender_pack as pack, blender_scenes as scenes, day_scenes as day, hero_scenes as hero, transitions as tr
    return {"open_reveal", "sc_mo_open", *pack.OPENING, *scenes.OPENING, *tr.OPENING, *hero.OPENING, *day.OPENING}


def twin_key(shot: str | None = None) -> str:
    """Ключ двойника. Нутро (foil_pack.py: окошко, ремешок, упаковки) видно только в планах с раскрытием — его
    правка перерисовывает их, а не всю библиотеку."""
    h = hashlib.sha1(b"".join((ROOT / "render3d" / f).read_bytes() for f in ("case_v3.py", "case_look.py"))).hexdigest()[:10]
    h = SAME_OUTSIDE.get(h, h)
    if shot in opening():
        inside = b"".join((ROOT / "render3d" / f).read_bytes() for f in ("foil_pack.py", "motion/foil_pack.npz"))
        h += "-" + hashlib.sha1(inside).hexdigest()[:8]
    return "twin-" + h


def model_arg(lc: dict, color: str) -> str:
    from render3d import blender_library as bl
    return bl.TWIN if is_twin(lc) else str(MODELS / f"{color}.glb")


def pick_clips(include: list[dict], lc: dict) -> list[dict]:
    """Не больше max_clips клипов за запуск; первыми — планы из first (по порядку), дальше как в плане."""
    top = int(lc.get("max_clips") or 0)
    order = {s: i for i, s in enumerate(lc.get("first") or [])}
    ids = list(dict.fromkeys(x["clip"] for x in sorted(include, key=lambda x: order.get(x["shot"], len(order)))))
    if top:
        ids = ids[:top]
    return [x for c in ids for x in include if x["clip"] == c]


def script_hash(shot: str | None = None) -> str:
    """Ключ скрипта. Планы пакета зависят и от пакета с декорацией (sets.py), сцены — от общего кода blender_scenes.py,
    своей функции сцены и sets.py (материалы декорации), студийные — только от blender_library.py и лукдева: правка
    пакета или сцен не перерисовывает студийную библиотеку, правка одной сцены — другие сцены и пакет."""
    from render3d import blender_pack as pack
    from render3d import blender_scenes as scenes, day_scenes as day, hero_scenes as hero, motion_scenes as mo, transitions as tr
    for own in (mo, tr, hero, day):                                 # свой свет и своё движение — ключ считает сам модуль
        if shot in own.SHOTS:
            h = hashlib.sha1(own.source_key(shot).encode()).hexdigest()[:10]
            return SAME_LOOK.get(h, h)
    h = hashlib.sha1()
    files = ["render3d/blender_library.py", "render3d/lookdev.py"] + (
        ["render3d/blender_pack.py", "render3d/sets.py"] if shot in pack.SHOTS else
        ["render3d/sets.py"] if shot in scenes.SHOTS else [])   # декорация — часть плана
    for p in files:
        h.update((ROOT / p).read_bytes())
    if shot in scenes.SHOTS:                               # сцена — общий код и только своя функция (source_key)
        h.update(scenes.source_key(shot).encode())
    return h.hexdigest()[:10]


def all_shots() -> dict:
    from render3d import blender_library as bl
    from render3d import blender_pack as pack
    from render3d import blender_scenes as scenes, day_scenes as day, hero_scenes as hero, motion_scenes as mo, transitions as tr
    return {**bl.SHOTS, **pack.SHOTS, **scenes.SHOTS, **mo.SHOTS, **tr.SHOTS, **hero.SHOTS, **day.SHOTS}


def module_of(shot: str):
    from render3d import blender_library as bl
    from render3d import blender_pack as pack
    from render3d import blender_scenes as scenes, day_scenes as day, hero_scenes as hero, motion_scenes as mo, transitions as tr
    return next((m for m in (pack, scenes, mo, tr, hero, day) if shot in m.SHOTS), bl)


def colors_of(shot: str) -> tuple:
    """Какие цвета чехла снимать в этом плане (обычно оба)."""
    if shot == "two_colours":
        return ("cognac",)
    return tuple(getattr(module_of(shot), "COLORS_OF", {}).get(shot, COLORS))


def shot_kind(shot: str) -> str:
    """studio — студийный план (mp4), alpha — без фона (webm с альфой), dark — тёмное кино (mp4),
    scene — сцена Plaire в декорации (mp4)."""
    mod = module_of(shot)
    return mod.kind(shot) if hasattr(mod, "kind") else "studio"


def open_max(shot: str) -> int:
    mod = module_of(shot)
    return round(max(mod.open_angles(shot, all_shots()[shot][1])))


def model_key(f: dict) -> str:
    return hashlib.sha1(f"{f['Name']}|{f.get('Size')}|{f.get('ModTime')}".encode()).hexdigest()[:10]


def clip_id(shot: str, color: str) -> str:
    return f"{shot}_{color}" if shot != "two_colours" else "two_colours"


def fetch_models(drive, cfg) -> dict[str, dict]:
    """GLB владельца (риг с открытием, если есть) → work/lib/models/<цвет>.glb; {цвет: запись Диска}."""
    from render3d.pick import pick_models
    folder = cfg["drive"]["models3d"]
    got = {}
    for col, f in pick_models(drive.list_files(folder)).items():
        if col not in COLORS:
            continue
        drive.download(folder, f["Name"], MODELS / f"{col}.glb", f.get("Size"), f.get("ID"))
        got[col] = f
        print(f"  модель {col}: {f['Name']}", flush=True)
    return got


def _out(name: str, value) -> None:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as fh:
            fh.write(f"{name}={text}\n")
    print(f"  {name} = {text[:400]}", flush=True)


def real_lab(drive, cfg, color: str):
    """Средний Lab кожи на лучшем реальном кадре того же цвета (как check_models; сам кадр никуда не выгружаем)."""
    from render3d import check_models as cm
    cm.WORK.mkdir(parents=True, exist_ok=True)              # 16.12: без папки ffmpeg не писал кадр (I/O error)
    dcfg = cfg["drive"]
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    src_cache = ROOT / "work" / "src"

    def get_src(name, f):
        return drive.download(dcfg["sources"], name, src_cache / name, f.get("size"), f.get("id"))
    path, bbox = cm.real_frame(color, index, cfg, get_src)
    if not path:
        return None
    return [float(x) for x in cm.mean_lab_real(path, bbox)]


def _swatch(lab, label: str):
    import cv2
    import numpy as np
    px = np.array([[lab]], dtype=np.float32)
    bgr = (cv2.cvtColor(px, cv2.COLOR_LAB2BGR)[0, 0] * 255).clip(0, 255)
    im = np.full((120, 270, 3), bgr, np.uint8)
    cv2.putText(im, label, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return im


FIELD_BGR = (52, 92, 150)       # плашка под кадры без фона в листах превью (тёплый коньячный, только для просмотра)


def flat(png: Path):
    """Кадр для листа превью: без фона — на цветной плашке (как его положит монтаж), иначе как есть."""
    import cv2
    import numpy as np
    im = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim == 2 or im.shape[2] == 3:
        return cv2.imread(str(png))
    a = im[:, :, 3:4].astype(np.float32) / 255.0
    bg = np.empty_like(im[:, :, :3]); bg[:] = FIELD_BGR
    return (im[:, :, :3] * a + bg * (1 - a)).astype(np.uint8)


def on_plate(png: Path, plate: Path):
    """Кадр без фона на плите декорации (центр плиты = кадр, как в монтаже при масштабе 1)."""
    import cv2
    import numpy as np
    from render3d import sets
    im = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
    pl = cv2.imread(str(plate))
    if im is None or pl is None or im.ndim == 2 or im.shape[2] == 3:
        return flat(png)
    h, w = im.shape[:2]
    big = cv2.resize(pl, (int(round(w * sets.OVERSCAN)), int(round(h * sets.OVERSCAN))), interpolation=cv2.INTER_AREA)
    y0, x0 = (big.shape[0] - h) // 2, (big.shape[1] - w) // 2
    bg = big[y0:y0 + h, x0:x0 + w].astype(np.float32)
    a = im[:, :, 3:4].astype(np.float32) / 255.0
    return (im[:, :, :3] * a + bg * (1 - a)).astype(np.uint8)


VEIL = (7.0, 14.0)      # средняя альфа пятна (0–255): ниже — шум ловушки тени, выше — настоящая тень
ALPHA_CLEAN = 2         # версия чистки: клипы библиотеки, выгруженные до неё, чистит repair_alpha


def soft_shadow(a, veil: tuple = VEIL):
    """Альфа кадра без шума ловушки тени. Ловушка даёт слабую «пелену» по всему кадру (у сцены финала граница клипа
    читалась прямоугольником, 17.12) и редкие крапины до 24/255 там, где настоящей тени нет, — на белой арке это
    читалось рябью (22.12). Крапина и пелена отличаются от тени средним по пятну: слабое гасим плавно, без края."""
    import cv2
    import numpy as np
    f = a.astype(np.float32)
    s = cv2.GaussianBlur(f, (0, 0), max(0.3, 8.0 * a.shape[1] / 1080))
    w = np.clip((s - veil[0]) / (veil[1] - veil[0]), 0.0, 1.0)
    return np.where(a >= 200, f, np.round(f * w * w * (3 - 2 * w))).astype(np.uint8)


def clean_alpha(frames_dir: Path) -> int:
    """Чистка альфы кадров f*.png клипа на плите (soft_shadow). → сколько кадров изменено."""
    import cv2
    n = 0
    for p in sorted(frames_dir.glob("f*.png")):
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if im is None or im.ndim != 3 or im.shape[2] != 4:
            continue
        a = soft_shadow(im[:, :, 3])
        if (a != im[:, :, 3]).any():
            im[:, :, 3] = a
            cv2.imwrite(str(p), im)
            n += 1
    return n


def stills(shots, models: dict, tunes: dict, out: Path, lc: dict | None = None) -> Path | None:
    """Быстрая проверка постановки: каждый план × цвет в 3 моментах (540×960, 16 сэмплов) → лист."""
    lc = lc or lib_cfg({})
    import cv2
    import numpy as np
    from render3d import blender_library as bl
    from render3d import blender_pack as pack
    from render3d import blender_scenes as scenes, transitions as tr
    rows = []
    for shot in shots:
        for col in colors_of(shot):
            if col not in models or (shot == "two_colours" and len(models) < 2):
                continue
            ims = []
            plate = None
            if shot in pack.SHOTS and pack.kind(shot) == "alpha":   # декорация под кадры — как в монтаже
                pl = pack.plates(shot, model_arg(lc, col), col, tunes.get(col, {}).get("tune"),
                                 out / f"{shot}_{col}_plate", res=(972, 1728), samples=16)
                plate = out / f"{shot}_{col}_plate" / pl[0]["file"]
            for at in STILL_AT:
                other = "black" if col == "cognac" else "cognac"
                if shot in pack.SHOTS:
                    sc, info = pack.build(shot, model_arg(lc, col), col, pack.SHOTS[shot][1],
                                          tunes.get(col, {}).get("tune"))
                elif shot in tr.SHOTS:
                    sc, info = tr.build(shot, col), {"rig_curves": 0}
                elif shot_kind(shot) == "scene":
                    sc, info = module_of(shot).build(shot, model_arg(lc, col), col, all_shots()[shot][1],
                                                     tunes.get(col, {}).get("tune"))
                else:
                    sc, info = bl.build(shot, model_arg(lc, col), col, bl.SHOTS[shot][1],
                                        model_arg(lc, other) if shot == "two_colours" else None,
                                        tunes.get(col, {}).get("tune"), tunes.get(other, {}).get("tune"))
                draw = getattr(module_of(shot), "render", bl.render)          # у сцен с движением свой свет и цвет
                p = draw(sc, out / f"{shot}_{col}_{int(at * 100)}", 16, (540, 960), still=at)[0]
                im = cv2.resize(on_plate(p, plate) if plate else flat(p), (270, 480))
                ink = f" text {scenes.ink_of([p])}" if shot_kind(shot) == "scene" else ""
                cv2.putText(im, f"{clip_id(shot, col)} {int(at * 100)}%{ink}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX,
                            0.45, (0, 0, 170), 1, cv2.LINE_AA)
                ims.append(im)
            print(f"  кадры {clip_id(shot, col)}: риг {info['rig_curves']} кривых", flush=True)
            rows.append(np.hstack(ims))
    if not rows:
        return None
    sheet = out / "stills.jpg"
    cv2.imwrite(str(sheet), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return sheet


CUTS = ("cut_float", "cut_drop", "cut_open")   # чехол без фона: переход-пролёт и запасная концовка


def in_use() -> list[str]:
    """Планы, которые ролик дня берёт сейчас: чистая студия, переходы, чехол без фона. Воскресный запуск следит только за ними:
    подиум, полосы света и декорации в ролики больше не идут, рисовать их заново незачем (25.12: в очереди стояло 25 таких клипов)."""
    from render3d import day_scenes as day, transitions as tr
    return [*day.SHOTS, *tr.SHOTS, *CUTS]


def plan_shots(lc: dict, only: str = "") -> list[str]:
    """Какие планы проверить: названные вручную — любые; списки в config.json — они; иначе всё, что нужно роликам."""
    from render3d import blender_library as bl, blender_pack as pack, blender_scenes as scenes
    from render3d import day_scenes as day, hero_scenes as hero, motion_scenes as mo, transitions as tr
    own = [*tr.SHOTS, *mo.SHOTS, *hero.SHOTS, *day.SHOTS] if is_twin(lc) else []   # переходы, физика и motion — только с новым чехлом
    every = [*bl.SHOTS, *pack.SHOTS, *scenes.SHOTS, *own]
    named = [lc.get("shots"), lc.get("pack_shots"), lc.get("scene_shots")]
    if only:
        want = {x.strip() for x in only.split(",") if x.strip()}
        shots = [s for s in every if s in want]
    elif any(named):
        shots = (named[0] or list(bl.SHOTS)) + (named[1] or list(pack.SHOTS)) + (named[2] or [*scenes.SHOTS, *own])
    else:
        shots = in_use() if is_twin(lc) else every
    return [s for s in dict.fromkeys(shots) if s in all_shots()]


def cmd_plan(a) -> int:
    from analyze import drive
    from render3d import blender_library as bl
    cfg = _cfg()
    lc = lib_cfg(cfg)
    WORK.mkdir(parents=True, exist_ok=True)
    state = cfg["drive"]["state"]
    manifest = drive.read_json(f"{state}/{LIB_DIR}/manifest.json", {}) or {}
    clips_at, tunes_at, _ = store(lc)
    models = {c: {"Name": "двойник"} for c in COLORS} if is_twin(lc) else fetch_models(drive, cfg)
    if not models:
        print("::warning::в Plaire／3D нет моделей cognac/black (.glb)")
        _out("matrix", {"include": []})
        return 0
    sh = script_hash()
    keys = {c: twin_key() if is_twin(lc) else model_key(f) for c, f in models.items()}
    report = [f"# 3D-библиотека Blender — план ({time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC)", "",
              f"- скрипт: {sh}; модели: " + ", ".join(f"{c} — {f['Name']}" for c, f in models.items())]

    # 1. цвет 3D к реальному кадру (только если модель или скрипт изменились)
    tunes = dict(manifest.get(tunes_at, {}))
    swatches = []
    for col in models:
        old = tunes.get(col, {})
        if not a.force and old.get("key") == f"{keys[col]}|{sh}" and old.get("tune") is not None:
            report.append(f"- цвет {col}: как раньше {old['tune']} (ΔE2000 {old.get('dE')})")
            continue
        try:
            lab = real_lab(drive, cfg, col)
        except Exception as e:                                   # noqa: BLE001
            print(f"  реальный кадр {col} недоступен: {e}", flush=True)
            lab = None
        if lab is None:
            tunes[col] = {"key": f"{keys[col]}|{sh}", "tune": bl.start_tune(model_arg(lc, col), col), "dE": None}
            report.append(f"- цвет {col}: реального кадра нет — по умолчанию {tunes[col]['tune']}")
            continue
        res = bl.calibrate(model_arg(lc, col), col, lab, WORK / "cal")
        tunes[col] = {"key": f"{keys[col]}|{sh}", "tune": res["tune"], "dE": res["dE"],
                      "real_lab": [round(x, 1) for x in lab]}
        report.append(f"- цвет {col}: ΔE2000 {res['dE']} → материал {res['tune']} (попыток {len(res['log'])})")
        for r in res["log"]:
            print(f"    {col} попытка {r['try']}: {r.get('tune')} ΔE {r.get('dE')}", flush=True)
        last = res["log"][-1] if res["log"] else {}
        if last.get("lab3d"):
            swatches.append((_swatch(lab, f"{col}: real (mean)"), _swatch(last["lab3d"], f"{col}: 3D  dE {res['dE']}")))
    if swatches:
        import cv2
        import numpy as np
        cv2.imwrite(str(WORK / "colour.jpg"), np.vstack([np.hstack(p) for p in swatches]))

    shots = plan_shots(lc, a.shots)
    report.append(f"- планы: {', '.join(shots)}")
    if a.stills:
        sheet = stills(shots, models, tunes, WORK / "stills", lc)
        report.append(f"- проверочные кадры: {'stills.jpg' if sheet else 'нет'}")
    # 2. что рендерить: изменилась модель / скрипт / нет клипа — или --force
    include = []
    clips = manifest.get(clips_at, {})
    for shot in ([] if a.stills else shots):
        for col in colors_of(shot):
            if col not in models or (shot == "two_colours" and len(models) < 2):
                continue
            cid = clip_id(shot, col)
            ssh = script_hash(shot)
            mine = twin_key(shot) if is_twin(lc) else keys[col]
            key = f"{mine}|{keys.get('black', '')}|{ssh}" if shot == "two_colours" else f"{mine}|{ssh}"
            if not a.force and clips.get(cid, {}).get("key") == key:
                continue
            for k in range(int(lc["parts"])):
                include.append({"clip": cid, "shot": shot, "color": col, "part": f"{k}/{lc['parts']}", "key": key})
    due = len({x["clip"] for x in include})
    include = pick_clips(include, lc)
    now = len({x["clip"] for x in include})
    report.append(f"- к рендеру: {now} клипов, {len(include)} кусков"
                  + (f" (ещё {due - now} — в следующие запуски)" if due > now else ""))
    (WORK / "plan_report.md").write_text("\n".join(report) + "\n")
    (WORK / "tunes.json").write_text(json.dumps(tunes, ensure_ascii=False))
    print("\n".join(report), flush=True)
    _out("matrix", {"include": include})
    _out("count", str(len(include)))
    return 0


def cmd_render(a) -> int:
    """Кусок клипа: модели с Диска, подстройка цвета из плана → кадры PNG в work/lib/frames/<клип>."""
    from analyze import drive
    from render3d import blender_library as bl
    cfg = _cfg()
    lc = lib_cfg(cfg)
    if not is_twin(lc):
        fetch_models(drive, cfg)
    tp = WORK / "tunes.json"
    tunes = json.loads(tp.read_text()) if tp.exists() else {}
    other = "black" if a.color == "cognac" else "cognac"
    args = ["--model", model_arg(lc, a.color), "--color", a.color, "--shot", a.shot,
            "--out", str(WORK / "frames" / clip_id(a.shot, a.color)), "--samples", str(lc["samples"]),
            "--res", lc["res"], "--part", a.part,
            "--tune", json.dumps(tunes.get(a.color, {}).get("tune") or {})]
    mod = module_of(a.shot)
    if mod is not bl:
        return mod.main(args)
    if a.shot == "two_colours":
        args += ["--model2", model_arg(lc, other), "--tune2", json.dumps(tunes.get(other, {}).get("tune") or {})]
    return bl.main(args)


def encode(frames_dir: Path, out: Path) -> bool:
    pngs = sorted(frames_dir.glob("f*.png"))
    if not pngs:
        return False
    if out.suffix == ".webm":
        # без фона: VP9 с альфа-каналом (Remotion OffthreadVideo transparent), почти без потерь; цвет не меняем
        cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-start_number", str(int(pngs[0].stem[1:])),
               "-i", str(frames_dir / "f%04d.png"), "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "16",
               "-b:v", "0", "-row-mt", "1", "-auto-alt-ref", "0", "-deadline", "good", "-cpu-used", "2",
               "-vf", "scale=out_color_matrix=bt709:out_range=tv",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(out)]
        return subprocess.run(cmd).returncode == 0
    # PNG sRGB → H.264 BT.709 без смены цвета (только матрица yuv), качество с запасом для монтажа
    cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-start_number", str(int(pngs[0].stem[1:])),
           "-i", str(frames_dir / "f%04d.png"), "-c:v", "libx264", "-preset", "slow", "-crf", "14",
           "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart",
           str(out)]
    return subprocess.run(cmd).returncode == 0


def decode_alpha(vid: Path, frames_dir: Path) -> int:
    """Клип без фона (VP9 с альфой) → кадры f0001.png… RGBA. → сколько кадров."""
    ok = subprocess.run(["ffmpeg", "-y", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(vid), "-vf",
                         "scale=in_color_matrix=bt709:in_range=tv,format=rgba", "-start_number", "1",
                         str(frames_dir / "f%04d.png")]).returncode == 0
    return len(list(frames_dir.glob("f*.png"))) if ok else 0


def repair_alpha(state: str, manifest: dict, budget_s: float = 900.0) -> list[str]:
    """Клипы без фона, выгруженные до чистки ALPHA_CLEAN (рябь на арке, 22.12), чистим на месте, без нового рендера:
    кадры из webm → soft_shadow → webm под тем же именем. Не успели — в следующий запуск. → строки отчёта."""
    import shutil

    from analyze import drive
    t0, lines = time.time(), []
    for part in ("twin", "clips"):
        for cid, e in sorted((manifest.get(part) or {}).items()):
            if not (e.get("alpha") and e.get("file") and e.get("plates")) or e.get("alpha_clean", 0) >= ALPHA_CLEAN:
                continue
            if time.time() - t0 > budget_s:
                return lines + ["- чистка альфы: время вышло, остальные клипы — в следующий запуск"]
            d = WORK / "repair" / f"{part}_{cid}"
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
            try:
                got = decode_alpha(drive.download(f"{state}/{LIB_DIR}", e["file"], d / f"src_{e['file']}"), d)
                if got != e.get("frames"):
                    lines.append(f"- ⚠️ {e['file']}: кадров {got} из {e.get('frames')} — оставил как есть")
                    continue
                n, vid = clean_alpha(d), d / e["file"]
                if n and not encode(d, vid):
                    lines.append(f"- ⚠️ {e['file']}: ffmpeg не собрал — оставил как есть")
                    continue
                if n:
                    drive.upload(vid, f"{state}/{LIB_DIR}/{vid.name}")
                    e["bytes"] = vid.stat().st_size
                e["alpha_clean"] = ALPHA_CLEAN
                lines.append(f"- 🧹 {e['file']}: шум тени убран в {n} кадрах из {got}")
            except Exception as ex:                              # noqa: BLE001 — старый клип остаётся рабочим
                lines.append(f"- ⚠️ {e['file']}: {str(ex)[:120]}")
            finally:
                shutil.rmtree(d, ignore_errors=True)
    return lines


def cmd_repair(_a) -> int:
    """Только чистка альфы готовых клипов (кнопка repair в workflow), без рендера."""
    from analyze import drive
    state = _cfg()["drive"]["state"]
    manifest = drive.read_json(f"{state}/{LIB_DIR}/manifest.json", {}) or {}
    lines = repair_alpha(state, manifest, 2700.0)
    if lines:
        drive.write_json(f"{state}/{LIB_DIR}/manifest.json", manifest)
    print("\n".join(["## Чистка альфы", *(lines or ["- чистить нечего"])]), flush=True)
    _out("matrix", {"include": []})
    _out("count", 0)
    return 0


MIN_TWIN_SCENES = 4            # столько сцен с новым чехлом хватает, чтобы не показывать прежние
MIN_MOTION = 4                 # столько сцен 3D motion хватает, чтобы ролик дня брал только их (владелец 22.12)
MOTION = ("sc_st_", "sc_mo_")  # сначала чистая студия (владелец 23.12: «сделай просто как студию»), нет её — сцены с декорацией


def daily_clips(man: dict, twin: bool = False) -> dict:
    """Клипы для ролика дня; twin (config 3d.blender.twin) — где готов новый чехол, берём его, где нет — прежний.
    Когда сцен с новым чехлом уже хватает, прежние сцены того же цвета не берём: чехол в роликах один и тот же."""
    from render3d import day_scenes as day
    alive = all_shots()                                        # сцены нет в коде (вода, море) — её клип с Диска в ролик не попадёт

    def live(at: str) -> dict:
        return {k: v for k, v in (man.get(at) or {}).items() if v.get("file") and (v.get("shot") or k.rpartition("_")[0]) in alive}
    new = {k: v for k, v in (live("twin") if twin else {}).items()
           if not v.get("shut") or v.get("shot") in day.SHOTS}                             # прежние середины (шар, ступени) не берём
    clips = {**live("clips"), **new}
    for col in COLORS:
        mine = [k for k in clips if k.startswith("sc_") and k.endswith(f"_{col}")]
        if sum(k in new for k in mine) >= MIN_TWIN_SCENES:
            for k in mine:
                if k not in new:
                    clips.pop(k)
        motion = next((m for m in ([k for k in mine if k in new and k.startswith(pre) and not new[k].get("shut")] for pre in MOTION)
                       if len(m) >= MIN_MOTION), [])
        if motion:                                             # «не как ИИ видео, а скорее как 3d motion»
            for k in set(mine) - set(motion):
                if not clips.get(k, {}).get("shut"):           # середина истории (planner/story), в очереди упаковок её нет
                    clips.pop(k, None)
    return clips


def cmd_finish(a) -> int:
    import cv2
    import numpy as np
    from analyze import drive
    from render3d import transitions as tr
    cfg = _cfg()
    shots = all_shots()
    state = cfg["drive"]["state"]
    manifest = drive.read_json(f"{state}/{LIB_DIR}/manifest.json", {}) or {}
    clips_at, tunes_at, tail = store(lib_cfg(cfg))
    manifest.setdefault(clips_at, {})
    tunes_p = WORK / "tunes.json"
    if tunes_p.exists():
        manifest[tunes_at] = json.loads(tunes_p.read_text())
    plan = json.loads(os.environ.get("PLAN_MATRIX") or '{"include": []}')["include"]
    by_clip: dict[str, dict] = {}
    for x in plan:
        by_clip.setdefault(x["clip"], x)
    frames_root = Path(a.frames)
    out = WORK / "clips"
    out.mkdir(parents=True, exist_ok=True)
    rows, lines = [], ["", "## Клипы", ""]
    for cid, x in sorted(by_clip.items()):
        d = out / cid
        d.mkdir(exist_ok=True)
        for part_dir in frames_root.glob(f"frames-{cid}-*"):
            for p in list(part_dir.rglob("f*.png")) + list(part_dir.rglob("m*.png")) + list(part_dir.rglob("points.json")) \
                    + list(part_dir.rglob("plate_*.jpg")) + list(part_dir.rglob("plates.json")):
                if not p.parent.name.startswith("_plate"):     # рабочий кадр плиты — не кадр клипа
                    p.replace(d / p.name)
        pngs = sorted(d.glob("f*.png"))
        need = shots[x["shot"]][1]
        if len(pngs) < need:
            lines.append(f"- ❌ {cid}: кадров {len(pngs)} из {need} — не выгружаю")
            continue
        kind = shot_kind(x["shot"])
        plates_j = d / "plates.json"
        plates = json.loads(plates_j.read_text()) if plates_j.exists() else []
        plates = [pl for pl in plates if (d / pl["file"]).exists()]
        plate0 = d / plates[0]["file"] if plates else None        # для листа превью (до переименования на Диске)
        if plates or x["shot"] in tr.SHADOW:
            print(f"  {cid}: шум ловушки тени убран в {clean_alpha(d)} кадрах", flush=True)
        vid = out / f"{cid}{tail}.{'webm' if kind == 'alpha' else 'mp4'}"
        if not encode(d, vid):
            lines.append(f"- ❌ {cid}: ffmpeg не собрал")
            continue
        drive.upload(vid, f"{state}/{LIB_DIR}/{vid.name}")
        entry = {"shot": x["shot"], "color": x["color"] if cid != "two_colours" else "both",
                 "file": vid.name, "frames": len(pngs), "fps": 30, "kind": kind, "alpha": kind == "alpha",
                 "desc": shots[x["shot"]][0], "key": x["key"], "open_max": open_max(x["shot"]),
                 "rendered": time.strftime("%Y-%m-%d"), "bytes": vid.stat().st_size}
        if x["shot"] in tr.SHOTS:                              # переход: кадр склейки и что делает съёмка под чехлом
            entry |= {"cut": tr.CUT[x["shot"]], "world": tr.WORLD[x["shot"]], "dir": tr.SIDE[x["color"]]}
        if kind == "scene":                                    # сцена Plaire: цвет надписи бита и конец действия
            from render3d import blender_scenes as scenes
            entry["ink"] = scenes.ink_of(pngs[::max(1, len(pngs) // 6)])
            about = module_of(x["shot"]).SCENES[x["shot"]]
            for what in ("end_at", "accent", "shut"):          # где кончить кусок; секунда удара — на бит музыки; закрылся
                if about.get(what):
                    entry[what] = about[what]
        over = sorted(d.glob("m*.png"))
        if len(over) == len(pngs):                              # маска чехла: по ней плоский текст монтажа встаёт за чехол
            from render3d import matte
            film = matte.write(out / f"{cid}{tail}_matte.mkv", np.stack([cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) for p in over]))
            drive.upload(film, f"{state}/{LIB_DIR}/{film.name}")
            entry["matte"] = film.name
        pts = d / "points.json"
        if pts.exists():
            entry["points"] = json.loads(pts.read_text())      # {кадр: {деталь: [x, y, видно]}} — для выносок
        if plates:                                             # декорация: плиты по вариантам поля (render3d/sets.py)
            from render3d import sets
            for pl in plates:
                name = f"{cid}{tail}_{pl['file']}"
                drive.upload(d / pl["file"], f"{state}/{LIB_DIR}/{name}")
                pl["file"] = name
            entry["plates"] = plates
            entry["overscan"] = sets.OVERSCAN
            entry["alpha_clean"] = ALPHA_CLEAN
        manifest[clips_at][cid] = entry
        lines.append(f"- ✅ {cid}: {len(pngs)} кадров, {vid.stat().st_size // 1024} КБ"
                     f"{', точки деталей' if pts.exists() else ''}"
                     f"{', декорация: ' + ', '.join(pl['field'] + ' → текст ' + pl['ink'] for pl in plates) if plates else ''}"
                     f"{', текст ' + entry['ink'] if entry.get('ink') else ''}"
                     f" — {shots[x['shot']][0]}")
        ims = []
        for at in (0.05, 0.35, 0.65, 0.95):
            pf = pngs[min(int(at * len(pngs)), len(pngs) - 1)]
            im = cv2.resize(on_plate(pf, plate0) if plate0 else flat(pf), (270, 480))
            cv2.putText(im, f"{cid} {int(at * 100)}%", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 170), 1,
                        cv2.LINE_AA)
            ims.append(im)
        rows.append(np.hstack(ims))
    if rows:
        cv2.imwrite(str(WORK / "sheet.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    manifest["version"] = 1
    manifest["updated"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    drive.write_json(f"{state}/{LIB_DIR}/manifest.json", manifest)
    rep = WORK / "plan_report.md"
    text = (rep.read_text() if rep.exists() else "# 3D-библиотека Blender\n") + "\n".join(lines) + "\n"
    (WORK / "report.md").write_text(text)
    print(text, flush=True)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--force", action="store_true", help="перерендерить и перекалибровать всё")
    p.add_argument("--stills", action="store_true", help="только проверочные кадры, без рендера клипов")
    r = sub.add_parser("render")
    r.add_argument("--shot", required=True)
    r.add_argument("--color", required=True)
    r.add_argument("--part", required=True)
    p.add_argument("--shots", default="", help="через запятую: только эти планы")
    f = sub.add_parser("finish")
    f.add_argument("--frames", default="frames")
    sub.add_parser("repair")
    a = ap.parse_args(argv)
    return {"plan": cmd_plan, "render": cmd_render, "finish": cmd_finish, "repair": cmd_repair}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
