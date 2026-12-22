"""Сцены 3D motion по образцам владельца (22.12: «Сделай более естественный 3д motion. Посмотри на мои reference где 3д
модели»; «чтобы 3д видео не выглядели как ИИ видео, а скорее как 3d motion»).

Что взято из его роликов-образцов с 3D: чистый фон и один герой; предмет влетает быстро, со смазом, и долго тормозит,
не замирая до конца; у него есть вес — падает, качается, толкает соседа; камера почти стоит, только медленно
подъезжает. Движение — из симуляции (motion_bake.py), а не пружины и прыгающие кубики. Декорация — как фото на
plaire.eu: песочная штукатурка, ниша или арка, низкое тёплое солнце, одна мягкая граница света (полос нет — владелец
17.12), цвета только с сайта («слишком яркие цвета, нужны больше подходящие по стилю сайта»). Чехол — точный двойник
(case_v3). Верх кадра спокойный — там встаёт надпись бита.

python -m render3d.motion_scenes --shot … --color … --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from render3d import motion_kit as kit
from render3d.motion_kit import CM, FPS

MOTION = Path(__file__).resolve().parent / "motion"
N = 75
# id: (описание, кадров при 30 к/с, вид)
SHOTS = {
    "sc_mo_land": ("три чехла падают на ребро, подпрыгивают, качаются и остаются стоять перед нишей (физика)", N, "scene"),
    "sc_mo_stack": ("чехлы ложатся стопкой один на другой, последним — главный, логотипом к зрителю (физика)", N, "scene"),
    "sc_mo_air": ("замедленно: чехол плывёт в воздухе, два других подлетают и мягко толкают его, тени на стене (физика)", N, "scene"),
    "sc_mo_rise": ("чехол взлетает с оборотом, долго тормозит и зависает перед круглой нишей", N, "scene"),
    "sc_mo_table": ("круглый стол с чехлами тормозит и подвозит главный к зрителю", N, "scene"),
    "sc_mo_slide": ("брошенный чехол скользит по столу, толкает второй и замирает рядом (физика)", N, "scene"),
    "sc_mo_domino": ("чехлы падают волной, как домино, к арке с солнцем (физика)", N, "scene"),
    "sc_mo_open": ("чехол падает корешком на стол и раскрывается от удара: внутри две упаковки (физика)", N, "scene"),
}
# end_at — где по клипу заканчивается кусок для ролика; accent — секунда главного удара: монтаж ставит её на бит музыки
SCENES = {
    "sc_mo_land": {"set": "штукатурка, арочная ниша", "light": "низкое солнце слева", "camera": "прямо, медленный наезд",
                   "action": "падают на ребро, качаются и встают", "end_at": 0.80, "accent": 0.66},
    "sc_mo_stack": {"set": "тумба, пятно солнца из окна", "light": "низкое солнце слева", "camera": "сверху в 3/4, медленный наезд",
                    "action": "ложатся стопкой", "end_at": 0.82, "accent": 1.28},
    "sc_mo_air": {"set": "стена с диагональю света", "light": "солнце слева спереди", "camera": "прямо, медленно обходит",
                  "action": "сталкиваются в воздухе, замедленно", "end_at": 0.80, "accent": 0.72},
    "sc_mo_rise": {"set": "стена с круглой нишей", "light": "солнце слева спереди", "camera": "прямо, медленный наезд",
                   "action": "взлетает с оборотом и зависает", "end_at": 0.80, "accent": 0.60},
    "sc_mo_table": {"set": "круглый стол, арка", "light": "низкое солнце слева", "camera": "чуть сверху, медленный наезд",
                    "action": "стол поворачивается и тормозит", "end_at": 0.80, "accent": 0.62},
    "sc_mo_slide": {"set": "стол, пятно солнца из окна", "light": "низкое солнце слева", "camera": "сверху в 3/4, медленно плывёт",
                    "action": "скользит, толкает второй, замирает", "end_at": 0.80, "accent": 0.62},
    "sc_mo_domino": {"set": "ряд чехлов, арка", "light": "низкое солнце слева", "camera": "низкая, едет за волной",
                     "action": "падают волной", "end_at": 0.66, "accent": 1.29},
    "sc_mo_open": {"set": "стол, пятно солнца из окна", "light": "низкое солнце слева", "camera": "сверху в 3/4, медленный наезд",
                   "action": "падает на корешок и раскрывается", "end_at": 0.86, "accent": 1.12},
}
# камера: место и цель в начале и в конце, см; объектив, мм (кадр 36 мм по высоте), f — резкость фона
CAMS = {
    "sc_mo_land": {"path": [((2.4, -60.0, 13.8), (0.1, 0.0, 8.2)), ((0.8, -54.0, 12.6), (0.1, 0.0, 7.8))], "lens": 58, "f": 1.0},
    "sc_mo_stack": {"path": [((5.0, -45.0, 44.0), (0.0, 0.6, 7.2)), ((2.4, -41.5, 41.0), (0.0, 0.4, 7.4))], "lens": 58, "f": 1.6},
    "sc_mo_air": {"path": [((-5.0, -56.0, 9.0), (0.0, 0.0, 9.4)), ((3.0, -52.0, 8.4), (0.0, 0.0, 9.2))], "lens": 56, "f": 1.4},
    "sc_mo_rise": {"path": [((2.0, -57.0, 9.6), (0.0, 0.0, 9.6)), ((0.0, -50.0, 9.0), (0.0, 0.0, 9.2))], "lens": 58, "f": 1.4},
    "sc_mo_table": {"path": [((1.6, -66.0, 20.0), (0.0, -6.0, 7.6)), ((0.0, -60.0, 17.6), (0.0, -6.0, 7.2))], "lens": 58, "f": 1.0},
    "sc_mo_slide": {"path": [((3.4, -39.0, 47.0), (-1.4, 3.6, 1.0)), ((0.0, -36.5, 44.0), (-2.2, 3.2, 1.0))], "lens": 54, "f": 1.8},
    "sc_mo_domino": {"path": [((7.5, -30.5, 13.0), (3.0, 8.0, 9.4)), ((4.5, -25.0, 15.0), (1.6, 12.0, 9.2))], "lens": 40, "f": 1.2},
    "sc_mo_open": {"path": [((3.6, -39.0, 55.0), (0.0, 2.6, 3.2)), ((1.2, -36.0, 50.5), (0.0, 2.3, 3.2))], "lens": 78, "f": 3.2},
}
# Цвета — только с сайта plaire.eu: фон страниц, плитки, песочный фон фотографий и их серо-оливковая тень
STONE, CREAM, SAND, DUNE, SAGE = "#E7E2DA", "#DCD2C2", "#CEC4B3", "#BFAE9F", "#C2BDB1"
SKYLIGHT, SUNNY = (0.76, 0.83, 0.92), (1.0, 0.88, 0.75)            # тень выходит серо-оливковой, как на фото; свет — тёплый
COLOURS = ("STONE", "CREAM", "SAND", "DUNE", "SAGE")
PAL = {
    "sc_mo_land": {"cognac": {"wall": SAND, "deep": DUNE}, "black": {"wall": CREAM, "deep": DUNE}},
    "sc_mo_stack": {"cognac": {"wall": DUNE, "deep": CREAM}, "black": {"wall": SAND, "deep": STONE}},
    "sc_mo_air": {"cognac": {"wall": SAGE}, "black": {"wall": SAND}},
    "sc_mo_rise": {"cognac": {"wall": CREAM, "deep": DUNE}, "black": {"wall": SAND, "deep": STONE}},
    "sc_mo_table": {"cognac": {"wall": SAND, "deep": CREAM}, "black": {"wall": DUNE, "deep": CREAM}},
    "sc_mo_slide": {"cognac": {"wall": SAND}, "black": {"wall": CREAM}},
    "sc_mo_domino": {"cognac": {"wall": CREAM, "deep": DUNE}, "black": {"wall": SAND, "deep": DUNE}},
    "sc_mo_open": {"cognac": {"wall": CREAM, "deep": SAND}, "black": {"wall": SAND, "deep": CREAM}},
}
# солнце: азимут от +X против часовой (−90 — от камеры), высота, сила; sky — ровный свет неба, card — окно за камерой
SUN = {
    "sc_mo_land": {"sun": (-150.0, 30.0, 4.9), "sky": 0.42, "card": 26.0},
    "sc_mo_stack": {"sun": (-152.0, 34.0, 4.9), "sky": 0.60, "card": 22.0},
    "sc_mo_air": {"sun": (-128.0, 34.0, 4.3), "sky": 0.54, "card": 18.0},
    "sc_mo_rise": {"sun": (-134.0, 33.0, 4.5), "sky": 0.44, "card": 20.0},
    "sc_mo_table": {"sun": (-148.0, 31.0, 4.9), "sky": 0.42, "card": 24.0},
    "sc_mo_slide": {"sun": (-152.0, 33.0, 4.9), "sky": 0.60, "card": 22.0},
    "sc_mo_domino": {"sun": (-150.0, 28.0, 4.9), "sky": 0.42, "card": 18.0},
    "sc_mo_open": {"sun": (-154.0, 36.0, 4.9), "sky": 0.60, "card": 24.0},
}
# тон кожи под свет каждой сцены: коньяк и чёрный — как у настоящих чехлов
TONE = {k: {"cognac": {"hue": 1, "sat": 0.90, "value": c}, "black": {"sat": s, "value": v}} for k, c, s, v in (
    ("sc_mo_land", 1.25, 1.5, 4.0), ("sc_mo_stack", 1.25, 0.6, 4.7), ("sc_mo_air", 1.25, 1.1, 4.8), ("sc_mo_rise", 1.25, 1.5, 4.0),
    ("sc_mo_table", 1.25, 1.4, 5.1), ("sc_mo_slide", 1.25, 0.6, 4.8), ("sc_mo_domino", 1.25, 1.3, 4.9),
    ("sc_mo_open", 1.25, 0.6, 4.8))}
MOVES = {"sc_mo_land": "sc_mo_land", "sc_mo_stack": "sc_mo_stack", "sc_mo_air": "sc_mo_air", "sc_mo_slide": "sc_mo_slide",
         "sc_mo_domino": "sc_sea_domino", "sc_mo_open": "sc_mo_open"}   # записи движения; у остальных — формула с инерцией


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def open_angles(shot: str, frames: int) -> list[float]:
    if shot == "sc_mo_open":
        return [float(a) for a in motion(shot)["flap"][1:frames + 1]]
    return [0.0] * frames


def source_key(shot: str) -> str:
    """Что решает вид клипа: своя функция сцены и всё, на что она ссылается здесь и в motion_kit, своя камера, палитра,
    свет и движение. Новая сцена или правка другой эту не перерисовывают."""
    import ast
    import hashlib
    here = Path(__file__).resolve().parent
    defs = {}
    for name, pre in (("motion_scenes.py", ""), ("motion_kit.py", "kit."), ("domino_film.py", "film.")):
        src = (here / name).read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            who = [node.name] if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
                [t.id for a in node.targets for t in ast.walk(a) if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else []
            for w in who:
                defs[pre + w] = (ast.get_source_segment(src, node), node, pre)
    todo, seen = [shot, "build", "camera", "settings", "render"], set()
    while todo:
        k = todo.pop()
        k = k if k in defs else "kit." + k                          # from motion_kit import CM …
        if k in seen or k not in defs or k in ("SHOTS", "SCENES", "CAMS", "PAL", "SUN", "TONE", "BUILD", "MOTION", "MOVES", *COLOURS):
            continue
        seen.add(k)
        _, node, pre = defs[k]
        for n in ast.walk(node):
            if isinstance(n, ast.Name):
                todo.append(pre + n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                todo.append(f"{n.value.id}.{n.attr}")
    npz = MOTION / f"{MOVES.get(shot)}.npz"
    return "\n".join(defs[k][0] for k in sorted(seen)) + repr((SHOTS[shot][1:], CAMS[shot], PAL[shot], SUN[shot], TONE[shot])) \
        + (hashlib.sha1(npz.read_bytes()).hexdigest() if npz.exists() else "")


def motion(shot: str) -> dict:
    z = np.load(MOTION / f"{MOVES[shot]}.npz", allow_pickle=False)
    return {k: z[k] for k in z.files}


def hits(shot: str) -> np.ndarray | None:
    """Удары сцены для звука (audio/scene_sound): (секунда клипа, громкость 0…1, панорама −1…1, тон). None — ударов нет.
    Стук о пол звонче, кожа о кожу — глуше."""
    if shot not in MOVES:
        return None
    h = motion(shot)["hits"]
    if shot == "sc_mo_domino":
        return np.array([(t, 0.55 + 0.45 * f ** 0.5, x, 0.92 + 0.022 * k) for k, (t, f, x) in enumerate(h)])
    tone = {"sc_mo_land": 0.92, "sc_mo_slide": 0.84, "sc_mo_stack": 0.74, "sc_mo_air": 0.66, "sc_mo_open": 0.78}[shot]
    return np.array([(t, f, x, tone + 0.05 * (k % 4)) for t, f, x, k in h])


def glide(shot: str) -> np.ndarray | None:
    """Скорость чехла по столу на каждый кадр, 0…1 — для шороха; None — в этой сцене никто не скользит."""
    if shot != "sc_mo_slide":
        return None
    v = np.linalg.norm(np.diff(motion(shot)["pos"][1:, 0, :2], axis=0), axis=1)
    return v / v.max()


# ------------------------------------------------------------------ чехлы и их движение
def _case(color: str, shot: str):
    from render3d import case_look as cl
    v, q, m, st = cl.case_mesh(0.0, False, 1.0)
    return cl.mesh(f"case_{color}", v, q, cl.materials(color, False, TONE[shot][color]), m, st)


def other(color: str) -> str:
    return "black" if color == "cognac" else "cognac"


def _play(shot: str, colors, pos, quat, lift: float = 0.02):
    """Чехлы по записи: pos[кадр, чехол] — нижнее ребро, см; colors — цвет каждого. → первый чехол (главный)."""
    import bpy
    base = {c: _case(c, shot) for c in dict.fromkeys(colors)}
    for b in base.values():
        b.hide_render = True
    got = []
    for k, c in enumerate(colors):
        o = bpy.data.objects.new(f"c{k}", base[c].data)
        bpy.context.scene.collection.objects.link(o)
        o.rotation_mode = "QUATERNION"
        prev = None
        for f in range(len(pos)):
            q = quat[f, k]
            q = -q if prev is not None and float((q * prev).sum()) < 0 else q
            prev = q
            o.location, o.rotation_quaternion = (pos[f, k] + (0, 0, lift)) * CM, q
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_quaternion", frame=f)
        got.append(o)
    return got[0]


def _light(shot: str, color: str):
    s, p = SUN[shot], PAL[shot][color]
    az, el, power = s["sun"]
    kit.sky(p["wall"], p["wall"], SKYLIGHT, s["sky"])
    kit.sun(az, el, power, SUNNY, 4.5)
    kit.card((-46, -44, 46), (0, 0, 5), (52, 60), s["card"], (1.0, 0.97, 0.93))   # окно: мягкий блик на коже
    return p, az, el


def _floor(mat, z: float = 0.0):
    return kit.block(-300, 300, -220, 300, z - 5, z, mat, 0)


def sc_mo_land(color: str, frames: int):
    p, *_ = _light("sc_mo_land", color)
    wall = kit.plaster(p["wall"])
    _floor(wall)
    kit.opening(kit.arched(31.0, 17.0), wall, 26.0, 10.0)
    kit.block(-60, 60, 36.0, 40.0, -4, 120, kit.plaster(p["deep"]), 0)
    mv = motion("sc_mo_land")
    return _play("sc_mo_land", [color, other(color), other(color)], mv["pos"], mv["quat"])


def sc_mo_stack(color: str, frames: int):
    p, az, el = _light("sc_mo_stack", color)
    _floor(kit.plaster(p["wall"]), -3.4)
    kit.block(-8.6, 8.6, -8.2, 8.4, -5, 0, kit.plaster(p["deep"], 0.3), 0.45)
    kit.light_window(az, el, (13.0, -9.0, 0.0), kit.arched(50.0, 20.0, -30.0), tilt=8.0)
    mv = motion("sc_mo_stack")
    n = mv["pos"].shape[1]
    colors = [color if (n - 1 - k) % 2 == 0 else other(color) for k in range(n)]   # через один, верхний — главный
    pos, quat = mv["pos"][:, ::-1], mv["quat"][:, ::-1]
    return _play("sc_mo_stack", colors[::-1], pos, quat)


def sc_mo_air(color: str, frames: int):
    p, az, el = _light("sc_mo_air", color)
    kit.block(-300, 300, 13.0, 18.0, -200, 200, kit.plaster(p["wall"], 0.7), 0)
    kit.shade(az, el, (0, 13, 20), edge=9.0, tilt=58.0, far=70.0)
    mv = motion("sc_mo_air")
    return _play("sc_mo_air", [color, other(color), other(color)], mv["pos"], mv["quat"], 0.0)


def _rise(t: float) -> tuple:
    """Взлёт: скорость гаснет сама, как у брошенного вверх, — без перелёта и пружины. → (место, см; наклон, крен, поворот, °)."""
    go, turn = math.exp(-t / 0.27), math.exp(-t / 0.40)
    sway = math.exp(-t / 0.70) * math.cos(2 * math.pi * 0.95 * t)
    hang = 0.22 * math.sin(2 * math.pi * 0.42 * (t - 0.9)) * (1 - go)
    return (1.6 * go, 0.0, 5.3 - 17.5 * go + hang), (-4.0 - 7.0 * sway, -6.0 - 9.0 * sway, -4.0 - 392.0 * turn - 7.0 * (2.5 - t))


def sc_mo_rise(color: str, frames: int):
    p, *_ = _light("sc_mo_rise", color)
    kit.opening(kit.round_hole(12.4, 9.6), kit.plaster(p["wall"]), 9.0, 7.0, edge=0.6)
    kit.block(-60, 60, 16.0, 20.0, -60, 80, kit.plaster(p["deep"]), 0)
    ob = _case(color, "sc_mo_rise")
    mid = np.array([0.0, 0.0, 4.0])                                 # крутится вокруг своей середины
    from render3d import motion_bake as mb
    ob.rotation_mode = "QUATERNION"
    prev = None
    for f in range(frames + 2):
        at, (nod, lean, yaw) = _rise((f - 1) / FPS)
        q = mb.mul(mb.axis((1, 0, 0), nod), mb.mul(mb.axis((0, 1, 0), lean), mb.axis((0, 0, 1), yaw)))
        q = -q if prev is not None and float((q * prev).sum()) < 0 else q
        prev = q
        ob.location, ob.rotation_quaternion = (np.array(at) + mid - mb.spin(q, mid)) * CM, q
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_quaternion", frame=f)
    return ob


def _table(t: float) -> float:
    """Поворот стола, °: тормозит трением, под конец ещё чуть едет."""
    return 1.0 - 262.0 * math.exp(-t / 0.50) + 5.0 * (t - 2.5)


def sc_mo_table(color: str, frames: int):
    import bpy
    p, *_ = _light("sc_mo_table", color)
    wall, top = kit.plaster(p["wall"]), kit.plaster(p["deep"], 0.3)
    _floor(wall, -9.0)
    kit.opening(kit.arched(24.0, 16.0, -13.0), wall, 36.0, 9.0)
    kit.block(-60, 60, 45.0, 49.0, -14, 120, top, 0)
    root = bpy.data.objects.new("table", None)
    bpy.context.scene.collection.objects.link(root)
    kit.puck(14.6, 2.2, top, 0.5).parent = root
    core = kit.puck(5.6, 6.4, top, 0.5)
    core.location, core.parent = (0, 0, 6.4 * CM), root
    kit.puck(4.0, 9.0, wall, 0.2).location = (0, 0, -2.2 * CM)
    base = {c: _case(c, "sc_mo_table") for c in (color, other(color))}
    hero = None
    for k in range(6):
        o = bpy.data.objects.new(f"c{k}", base[color if k % 2 == 0 else other(color)].data)
        bpy.context.scene.collection.objects.link(o)
        a = math.radians(60.0 * k)
        o.location, o.rotation_euler, o.parent = (9.8 * math.sin(a) * CM, -9.8 * math.cos(a) * CM, 0.002), (0, 0, a), root
        hero = hero or o
    for b in base.values():
        b.hide_render = True
    kit.turn(root, frames, _table)
    return hero


def sc_mo_slide(color: str, frames: int):
    p, az, el = _light("sc_mo_slide", color)
    _floor(kit.plaster(p["wall"], 0.6))
    kit.light_window(az, el, (13.0, -8.0, 0.0), kit.arched(50.0, 20.0, -30.0), tilt=6.0)
    mv = motion("sc_mo_slide")
    return _play("sc_mo_slide", [color, other(color)], mv["pos"], mv["quat"])


def sc_mo_domino(color: str, frames: int):
    p, *_ = _light("sc_mo_domino", color)
    wall = kit.plaster(p["wall"])
    _floor(wall)
    mv = motion("sc_mo_domino")
    kit.opening(kit.arched(19.0, 15.0), wall, 46.0, 7.0, x=float(mv["pos"][0, -1, 0]) + 1.5)
    kit.block(-120, 120, 54.0, 58.0, -4, 120, kit.plaster(p["deep"]), 0)
    n = mv["pos"].shape[1]
    return _play("sc_mo_domino", [color] * n, mv["pos"], mv["quat"])


OPEN_Z = 3.2                                                       # высота стола: чехол лежит на глубине резкости по умолчанию


def sc_mo_open(color: str, frames: int):
    from render3d import case_look as cl
    p, az, el = _light("sc_mo_open", color)
    _floor(kit.plaster(p["wall"], 0.6), OPEN_Z)
    kit.light_window(az, el, (9.0, -3.0, OPEN_Z), kit.arched(34.0, 14.0, -22.0), tilt=6.0)
    mv = motion("sc_mo_open")
    flap = mv["flap"]
    ob = cl.opening(color, np.linspace(0.0, float(flap.max()) + 0.5, 42).tolist(), tune=TONE["sc_mo_open"][color])
    ob.material_slots[4].material = ob.material_slots[2].material     # ремешок — из той же кожи, как у настоящего
    kit.card((-7.0, 44.0, 60.0), (0, 0, OPEN_Z), (15, 9), 26.0, (1.0, 0.95, 0.86))    # два окна напротив зрителя: их
    kit.card((9.0, 52.0, 56.0), (0, 0, OPEN_Z), (7, 26), 22.0, (1.0, 0.97, 0.92))     # видно только бликами на фольге
    ob.rotation_mode = "QUATERNION"
    prev = None
    for f in range(len(flap)):
        q = mv["quat"][f, 0]
        q = -q if prev is not None and float((q * prev).sum()) < 0 else q
        prev = q
        ob.location, ob.rotation_quaternion = (mv["pos"][f, 0] + (0, 0, OPEN_Z + 0.02)) * CM, q
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_quaternion", frame=f)
        cl.set_angle(ob, float(flap[f]), f)
    return ob


BUILD = {"sc_mo_land": sc_mo_land, "sc_mo_stack": sc_mo_stack, "sc_mo_air": sc_mo_air, "sc_mo_rise": sc_mo_rise,
         "sc_mo_table": sc_mo_table, "sc_mo_slide": sc_mo_slide, "sc_mo_domino": sc_mo_domino, "sc_mo_open": sc_mo_open}


# ------------------------------------------------------------------ сборка и рендер
def camera(shot: str, n: int):
    """Место и цель на кадры 0…n+1, см: ровный медленный проезд, как в образцах, — главное движение у предмета."""
    (p0, t0), (p1, t1) = CAMS[shot]["path"]
    w = np.linspace(-1 / n, 1 + 1 / n, n + 2)[:, None]
    return np.array(p0) * (1 - w) + np.array(p1) * w, np.array(t0) * (1 - w) + np.array(t1) * w


def place(shot: str, xyz, u: float = 1.0) -> tuple[float, float]:
    """Где точка (см) на экране в момент u клипа: доли ширины и высоты, (0, 0) — левый верх."""
    c, n = CAMS[shot], 100
    P, T = camera(shot, n)
    k = 1 + round(u * (n - 1))
    d = (T[k] - P[k]) / np.linalg.norm(T[k] - P[k])
    right = np.cross(d, (0, 0, 1.0))
    right /= np.linalg.norm(right)
    v = np.asarray(xyz, float) - P[k]
    high = 36.0 / c["lens"] * float(v @ d)
    return 0.5 + float(v @ right) / (high * 9 / 16), 0.5 - float(v @ np.cross(right, d)) / high


FOCUS = {"sc_mo_stack": (0.0, -1.5, 6.0), "sc_mo_table": (0.0, -10.3, 4.0), "sc_mo_slide": (0.0, -1.0, 1.0), "sc_mo_rise": (0, -0.6, 9.3),
         "sc_mo_air": (0, -0.6, 8.0)}


def build(shot: str, model: str, color: str, frames: int, tune: dict | None = None):
    """Сцена как у blender_scenes.build. Тон кожи подобран под этот свет (TONE): tune студии не нужен."""
    import bpy
    from mathutils import Vector
    from render3d import case_look as cl, domino_film as film
    cl.brand_logo()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    ob = BUILD[shot](color, frames)
    c = CAMS[shot]
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera, cam.rotation_mode = cam, "QUATERNION"
    cd.sensor_fit, cd.sensor_height, cd.sensor_width, cd.lens = "VERTICAL", 36.0, 20.25, c["lens"]
    cd.clip_start, cd.clip_end = 0.02, 1e5
    cd.dof.use_dof, cd.dof.aperture_blades, cd.dof.aperture_fstop = True, 0, c["f"]
    P, T = camera(shot, frames)
    sharp = np.array(FOCUS.get(shot, (0, -0.6, 4.0)))
    prev = None
    for f in range(len(P)):
        cam.location, q = Vector(P[f]) * CM, film.look_quat(P[f], T[f])
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        d = (T[f] - P[f]) / np.linalg.norm(T[f] - P[f])
        cam.rotation_quaternion, cd.dof.focus_distance = q, float(np.dot(sharp - P[f], d)) * CM
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    sc.frame_start, sc.frame_end = 1, frames
    sc.frame_set(1)
    return sc, {"rig_curves": 0, "thickness": 0.0, "objs": [ob], "case": ob}


def settings(sc, samples: int) -> None:
    from render3d import domino_film as film
    film.settings(sc, 1.0, samples)
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 6, 4, 3, 8
    sc.view_settings.view_transform, sc.view_settings.look = "Khronos PBR Neutral", "None"   # цвета палитры как есть


def render(sc, out: Path, samples: int, res: tuple[int, int], still: float | None = None,
           part: tuple[int, int] | None = None) -> list[Path]:
    import bpy
    settings(sc, samples)
    sc.render.resolution_x, sc.render.resolution_y = res
    out.mkdir(parents=True, exist_ok=True)
    frames = [max(1, round(still * sc.frame_end))] if still is not None else list(range(1, sc.frame_end + 1))
    if part and still is None:
        frames = frames[part[0]::part[1]]
    got = []
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = str(out / f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        got.append(out / f"f{f:04d}.png")
    return got


def main(argv=None) -> int:
    import sys
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--color", required=True, choices=["cognac", "black"])
    ap.add_argument("--shot", required=True, choices=list(SHOTS))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--still", type=float)
    ap.add_argument("--tune", default="{}")
    ap.add_argument("--part", default="")
    a = ap.parse_args(list(sys.argv[1:] if argv is None else argv))
    t0 = time.time()
    sc, _ = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1])
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    paths = render(sc, a.out, max(a.samples, 16), tuple(int(x) for x in a.res.split("x")), a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
