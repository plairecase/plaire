"""Большие 3D-сцены гибридов: 3D продолжает действие съёмки и показывает то, чего глазом не увидеть.

Владелец 22.12: «улучши 3д motion на максимум», «Надо придумать логическую цепочку видео… чтобы видео имело смысл», «И видео
должны тоже идти по логике», «Не надо цифры!», «Мне не нравится 3д текст», «убери летающие презервативы». Поэтому в сценах
нет ни цифр, ни букв, ни летающих упаковок: двигаются чехол, камера и сама декорация — она открывается вместе с чехлом.
Упаковки лежат внутри на своих местах. Надписи — обычный плоский текст монтажа; чтобы он мог встать за чехол, рядом с каждым
кадром пишется маска чехла (m0001.png).

В первом кадре чехол там же и так же повёрнут, как в руке за кадр до склейки, в последнем — в позе следующего настоящего
плана (START, END — замер по углам чехла в кадре).

    sc_mx_two    рука начала раскрывать чехол: он делает оборот, круглая каменная дверь откатывается — он раскрыт, внутри два
    sc_mx_drop   чехол закрыли и отпустили: стена уходит в глубину кольцами, он пролетает сквозь них и тихо ложится на стол
    sc_mx_doors  чёрный чехол у закрытых дверей: створки арки и чехол распахиваются разом, изнутри — вечерний свет

Движение — как у брошенных вещей: быстро со смазом, долго тормозит, не замирает; камера обходит дугой, поэтому планы
сдвигаются друг относительно друга. Свет, штукатурка и цвета — как в motion_scenes (фото plaire.eu). Главный удар (HIT)
монтаж ставит на долю музыки.

python -m render3d.hero_scenes --shot sc_mx_two --color cognac --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from render3d import motion_bake as mb, motion_kit as kit
from render3d.motion_kit import CM, FPS

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# id: (описание, кадров при 30 к/с, вид)
SHOTS = {
    "sc_mx_two": ("чехол в полёте делает оборот и раскрывается, каменная дверь за ним откатывается; внутри две упаковки", 74, "scene"),
    "sc_mx_drop": ("чехол в замедлении пролетает сквозь круглые кольца стены и тихо ложится на стол, камера — за ним", 84, "scene"),
    "sc_mx_doors": ("двери арки и чехол распахиваются разом, изнутри падает вечерний свет; внутри две упаковки", 82, "scene"),
}
HIT = {"sc_mx_two": 0.984, "sc_mx_drop": 2.17, "sc_mx_doors": 0.848}  # секунда главного удара от начала клипа
SCENES = {
    "sc_mx_two": {"set": "стена с круглой нишей, каменная дверь-колесо", "light": "низкое солнце слева", "camera": "обходит дугой",
                  "action": "дверь откатывается, чехол раскрывается", "end_at": 1.0, "accent": 0.984},
    "sc_mx_drop": {"set": "стена с круглым окном из колец, за ней круглый стол", "light": "низкое солнце слева", "camera": "ныряет в окно",
                   "action": "пролетает кольца и ложится", "end_at": 1.0, "accent": 2.17},
    "sc_mx_doors": {"set": "арка с двумя створками, за ними вечерний свет", "light": "вечернее солнце слева", "camera": "обходит дугой",
                    "action": "двери и чехол распахиваются", "end_at": 1.0, "accent": 0.848},
}
# поза чехла в кадре у склейки: поворот и место середины закрытой половины в осях камеры (x вправо, y вниз, z вперёд, см),
# угол створки. Замер по углам чехла и кнопкам в настоящих кадрах (при объективе LENS)
START = {
    "sc_mx_two": ((0.694, 0.694, 0.135, 0.135), (0.45, 6.6, 53.0), 0.0),
    "sc_mx_drop": ((-0.1403, 0.0100, 0.4822, -0.8647), (-2.89, 10.48, 56.61), 0.0),
    "sc_mx_doors": ((0.8137, 0.4536, 0.3608, 0.0442), (0.17, -1.87, 47.16), 0.0),
}
END = {
    "sc_mx_two": ((0.8360, 0.3805, 0.3252, 0.2250), (1.56, 6.37, 55.36), 148.0),
    "sc_mx_drop": ((0.8186, 0.5663, 0.0708, 0.0652), (-0.41, -0.26, 44.78), 0.0),
    "sc_mx_doors": ((0.5167, 0.6868, 0.4769, 0.1841), (3.15, 3.12, 42.96), 176.0),
}
LENS = 50.0                                                        # мм при кадре 36 мм по высоте
FSTOP = {"sc_mx_two": 2.0, "sc_mx_drop": 2.2, "sc_mx_doors": 2.0}
STONE, CREAM, SAND, DUNE, TABLE = "#E7E2DA", "#DCD2C2", "#CEC4B3", "#BFAE9F", "#CFCBC8"
TONE = {
    "sc_mx_two": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
    "sc_mx_drop": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 0.8, "value": 4.8}},
    "sc_mx_doors": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
}
COLORS_OF = {"sc_mx_two": ("cognac",), "sc_mx_drop": ("cognac",), "sc_mx_doors": ("black",)}      # цвет чехла в соседней съёмке
OPENING = {"sc_mx_two", "sc_mx_doors"}                              # видно нутро чехла


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def source_key(shot: str) -> str:
    """Что решает вид клипа: этот файл без чужих сцен, свои числа и набор декораций (фольгу внутри чехла считает twin_key)."""
    import ast
    import hashlib
    here = Path(__file__).resolve().parent
    foreign = {f(x) for x in SHOTS if x != shot for f in (str, lambda x: MOVES[x].__name__, lambda x: CAMERA[x].__name__)}
    tables = {"SHOTS", "HIT", "SCENES", "START", "END", "TONE", "FSTOP", "COLORS_OF", "OPENING", "BUILD", "MOVES", "CAMERA"}
    skip = foreign | tables | {"main", "source_key", "kind", "open_angles", "screen"}
    text = []
    src = (here / "hero_scenes.py").read_text(encoding="utf-8")
    for node in ast.parse(src).body:
        who = {node.name} if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
            {t.id for a in node.targets for t in ast.walk(a) if isinstance(t, ast.Name)} if isinstance(node, ast.Assign) else {"import"}
        if not who & (skip | {"import"}):
            text.append(ast.get_source_segment(src, node))
    return "\n".join(text) + repr((SHOTS[shot][1:], HIT[shot], START[shot], END[shot], FSTOP[shot], TONE[shot])) \
        + hashlib.sha1((here / "motion_kit.py").read_bytes()).hexdigest()


# ------------------------------------------------------------------ время
def go(t: float, tau: float) -> float:
    """Инерция: 1 в начале, гаснет сама."""
    return math.exp(-max(t, 0.0) / tau)


def soft(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)


def crit(t: float, tau: float) -> float:
    """0 → 1 без перелёта, но с разгоном: так ходит створка и поворачивается тяжёлое."""
    t = max(t, 0.0)
    return 1 - math.exp(-t / tau) * (1 + t / tau)


def knock(t: float, tau: float = 0.24, hz: float = 2.0) -> float:
    """Отклик на толчок: качнулось и успокоилось."""
    return math.exp(-t / tau) * math.sin(2 * math.pi * hz * t) if t > 0 else 0.0


def bump(t: float, peak: float) -> float:
    """0 → 1 в секунду peak → 0: дуга броска."""
    return t / peak * math.exp(1 - t / peak) if t > 0 else 0.0


# ------------------------------------------------------------------ повороты (w, x, y, z)
def turns(*rot) -> np.ndarray:
    """Повороты по порядку: сначала последний. rot — (ось, °)."""
    q = np.array([1.0, 0, 0, 0])
    for a, deg in rot:
        q = mb.mul(q, mb.axis(a, deg))
    return q


def slerp(a, b, u: float) -> np.ndarray:
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = float(a @ b)
    b, d = (-b, -d) if d < 0 else (b, d)
    if d > 0.9995:
        q = a + (b - a) * u
    else:
        w = math.acos(min(d, 1.0))
        q = (math.sin((1 - u) * w) * a + math.sin(u * w) * b) / math.sin(w)
    return q / np.linalg.norm(q)


def rot(q) -> np.ndarray:
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def quat(m) -> np.ndarray:
    m = np.asarray(m, float)
    K = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3.0
    w, v = np.linalg.eigh(K)
    x, y, z, s = v[:, np.argmax(w)]
    return np.array([s, x, y, z])


# ------------------------------------------------------------------ камера
def axes(P, T) -> tuple:
    """Вправо, вверх, вперёд."""
    d = (T - P) / np.linalg.norm(T - P)
    r = np.cross(d, (0, 0, 1.0))
    r /= np.linalg.norm(r)
    return r, np.cross(r, d), d


def facing(P, T) -> np.ndarray:
    """Поворот «лицом в камеру»: x модели — вправо, z — вверх, лицо (−y) — к зрителю."""
    r, u, d = axes(P, T)
    return quat(np.column_stack([r, d, u]))


def seen(P, T, pose) -> tuple[np.ndarray, np.ndarray]:
    """Поза из START/END → место и поворот в сцене."""
    r, u, d = axes(P, T)
    q, (x, y, z), _ = pose
    return P + r * x - u * y + d * z, quat(np.column_stack([r, -u, d]) @ rot(q))


def screen(shot: str, t: float, xyz) -> np.ndarray:
    """Точки сцены (см) → место в кадре: доли ширины и высоты; t — секунда клипа."""
    P, T = CAMERA[shot](t)
    r, u, d = axes(P, T)
    v = np.asarray(xyz, float) - P
    k = LENS / 36.0 / (v @ d)
    return np.stack([0.5 + (v @ r) * k * 16 / 9, 0.5 - (v @ u) * k], -1)


# ------------------------------------------------------------------ предметы
def empty(name: str, at=(0, 0, 0)):
    import bpy
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = [c * CM for c in at]
    return ob


def slab(xs, tops, low: float, thick: float, mat, edge: float = 0.3):
    """Плита с фигурным верхом: лицо — плоскость y = 0 (к зрителю), толщина — назад; xs по возрастанию, см."""
    n, xs = len(xs), np.asarray(xs, float)
    rows = [np.column_stack([xs, np.full(n, y), z]) for y in (0.0, thick) for z in (np.full(n, low), np.asarray(tops, float))]
    F = [(n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1), (2 * n, 0, n, 3 * n)]
    for i in range(n - 1):
        F += [(i, i + 1, n + i + 1, n + i), (2 * n + i + 1, 2 * n + i, 3 * n + i, 3 * n + i + 1),
              (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i), (2 * n + i, 2 * n + i + 1, i + 1, i)]
    return kit.bevel(kit.mesh("slab", np.concatenate(rows), F, mat, False), edge)


def rig(color: str, angles, tune: dict, inside: bool, detail: float = 1.0):
    """Чехол с раскрытием (упаковки — на своих местах внутри): формы для углов angles, между ними — плавно."""
    from render3d import case_look as cl
    v, q, m, st = cl.case_mesh(angles[0], inside, detail)
    ob = cl.mesh(f"case_{color}", v, q, cl.materials(color, inside, tune), m, st)
    if len(angles) > 1:
        ob.shape_key_add(name="Basis")
        for a in angles[1:]:
            ob.shape_key_add(name=f"a{a:g}").data.foreach_set(
                "co", (np.asarray(cl.case_mesh(a, inside, detail)[0], np.float32) * cl.U).ravel())
        ob.data.shape_keys.use_relative = False
        ob["angles"] = [float(a) for a in angles]
    return ob


def key(ob, f: int, at, q, prev) -> np.ndarray:
    """Место (см) и поворот объекта на кадр f; prev — прошлый поворот (без перескока знака)."""
    q = -q if prev is not None and float((q * prev).sum()) < 0 else q
    ob.rotation_mode = "QUATERNION"
    ob.location, ob.rotation_quaternion = np.asarray(at, float) * CM, q
    ob.keyframe_insert("location", frame=f)
    ob.keyframe_insert("rotation_quaternion", frame=f)
    return q


def moved(ob, frames: int, pose) -> None:
    """Часть декорации: pose(секунда) → (место, см; повороты x, y, z, °) на каждый кадр."""
    for f in range(frames + 2):
        place, angles = pose((f - 1) / FPS)
        ob.location, ob.rotation_euler = [c * CM for c in place], [math.radians(a) for a in angles]
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)


def _act(shot: str, color: str, frames: int, detail: float, nodes: int):
    """Чехол по описанию движения MOVES[shot](секунда клипа)."""
    from render3d import case_look as cl
    opens = shot in OPENING
    ob, prev = rig(color, np.linspace(0.0, 180.0, nodes).tolist() if opens else [0.0], TONE[shot][color], opens, detail), None
    for f in range(frames + 2):
        m = MOVES[shot]((f - 1) / FPS)
        prev = key(ob, f, m["at"] - mb.spin(m["q"], m["pivot"]), m["q"], prev)
        if opens:
            cl.set_angle(ob, m["flap"], f)
    return ob


# ------------------------------------------------------------------ чехол: общее для раскрытия
MID, SPINE = np.array([0.0, 0.0, 4.0]), np.array([-3.8, 0.0, 4.0])   # середина закрытого чехла (и неподвижной половины) и корешок, см
FLAP = 172.0


def swing(t: float) -> float:
    """Угол створки: удар раскрытия в t = 0, перелетает и успокаивается."""
    return min(FLAP * crit(t + 0.09, 0.070) + 6.0 * knock(t - 0.1, 0.25, 2.2), 180.0)


def _light(shot: str, wall: str, sun: tuple, sky: float, glow: float):
    az, el, power, warm = sun
    kit.sky(wall, wall, (0.76, 0.83, 0.92), sky)
    kit.sun(az, el, power, warm, 4.5)
    kit.card((-46, -44, 46), (0, 0, 8), (52, 60), glow, (1.0, 0.97, 0.93))        # окно за камерой: блик на коже и фольге
    return az, el


def _floor(mat, z: float = 0.0):
    return kit.block(-300, 300, -260, 300, z - 5, z, mat, 0)


# ------------------------------------------------------------------ каменная дверь откатывается
T_TWO = SHOTS["sc_mx_two"][1] / FPS
HOLE = (14.5, 20.5)                                                 # круглая ниша: радиус и высота середины, см
WHEEL = {"r": 15.6, "thick": 4.0, "to": 24.5, "y": 23.6}            # дверь-колесо: катится по ступени вправо


def two_camera(c: float) -> tuple:
    t = c - HIT["sc_mx_two"]
    az = math.radians(-90 + 6.0 + 33.0 * go(c, 0.42) - 9.5 * soft(c / 1.6) * max(t, 0.0))
    d = 57.5 + 12.0 * go(c, 0.42) + 1.5 * knock(t, 0.16, 2.4) - 2.0 * max(t, 0.0)
    aim = np.array([0.0, 5.0, 12.2])
    return aim + d * np.array([math.cos(az), math.sin(az), 0.045]), aim


def two(c: float) -> dict:
    """Всё движение чехла в секунду клипа c."""
    t = c - HIT["sc_mx_two"]
    P, T = two_camera(c)
    face = facing(P, T)
    _, u, d = axes(P, T)
    a0, q0 = seen(*two_camera(0.0), START["sc_mx_two"])
    live = soft((t + 0.1) / 0.5)
    hold = np.array([0.0, -5.0, 8.2]) + np.array([0.4 * math.sin(1.1 * t), 0.0, 0.5 * math.sin(1.6 * t + 0.4)]) * live
    at = hold + (a0 - hold) * go(c, 0.24) + u * 6.5 * bump(c, 0.50) - d * 7.0 * bump(c, 0.30) + d * 1.6 * knock(t, 0.2, 1.7)
    yaw = -360.0 * (1 - crit(c + 0.03, 0.150)) + (13.0 * math.sin(1.7 * t + 0.3) - 8.0) * live
    roll = 26.0 * (1 - crit(c, 0.18)) + 4.0 * math.sin(1.5 * t + 0.6) * live
    q = mb.mul(face, turns((Z, yaw), (X, -9.0 + 9.0 * knock(t, 0.25, 1.5) + 6.0 * math.sin(1.4 * t + 1.0) * live), (Y, roll)))
    q = slerp(q, q0, go(c, 0.05))
    flap, pivot = swing(t), MID + (SPINE - MID) * soft((t + 0.06) / 0.28)
    end = soft((t - 0.90) / 0.56)
    if end > 0:
        a1, q1 = seen(*two_camera(T_TWO), END["sc_mx_two"])
        q = slerp(q, q1, end)
        at = at + (a1 + mb.spin(q, pivot - MID) - at) * end
        flap += (END["sc_mx_two"][2] - flap) * end
    return {"at": at, "q": q, "pivot": pivot, "flap": flap}


def wheel(c: float) -> tuple:
    """Дверь сперва закрывает нишу, потом катится вправо и долго тормозит: сколько проехала — на столько и провернулась."""
    x = WHEEL["to"] * crit(c - 0.16, 0.235)
    return (x, WHEEL["y"], HOLE[1]), (0.0, math.degrees(x / WHEEL["r"]), 0.0)


def sc_mx_two(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot = "sc_mx_two"
    az, el = _light(shot, CREAM, (-146.0, 33.0, 5.4, (1.0, 0.87, 0.73)), 0.38, 34.0)
    kit.shade(az, el, (0, 27, 30), edge=9.0, tilt=52.0, far=70.0)
    wall, stone = kit.plaster(CREAM), kit.plaster(STONE, 0.6)
    _floor(wall)
    r, cz = HOLE
    kit.opening(kit.round_hole(r, cz), wall, 28.0, 9.0, edge=0.7)
    kit.block(-80, 80, 42.0, 46.0, -4, 120, kit.plaster(DUNE), 0)
    kit.block(-90, 90, 17.0, 30.0, -4, cz - WHEEL["r"], wall, 0.5)                 # ступень, по которой катится дверь
    door = empty("door")
    disc = kit.puck(WHEEL["r"], WHEEL["thick"], stone, 0.5)
    knob = kit.puck(2.5, 1.6, stone, 0.35)                                          # выступ у края: видно, что катится
    for ob, at in ((disc, (0, 0, 0)), (knob, (-9.4, -0.9, 2.6))):
        ob.parent, ob.rotation_euler, ob.location = door, (math.pi / 2, 0, 0), [c * CM for c in at]
    moved(door, frames, wheel)
    return _act(shot, color, frames, detail, nodes)


# ------------------------------------------------------------------ сквозь кольца стены на стол
T_DROP = SHOTS["sc_mx_drop"][1] / FPS
WINDOW = {"back": 6.0, "rings": ((0.0, 11.7, 34.0, CREAM), (7.5, 11.0, 22.0, SAND), (15.0, 10.3, 20.0, STONE)), "thick": 3.6}
# кольца стены: (на сколько уходит в глубину, см; радиус; край плиты; цвет). Плиты малы, чтобы солнце доставало до стола
FAR = 85.0                                                         # на столько камера в начале дальше, чем в конце, см
SPIN = 6.7                                                         # °/с: так поворачивается стол в следующем настоящем плане


def _table() -> tuple:
    """Стол — плоскость y = 0 лицом к −y. Чехол лежит на ней в позе END: → (камера в конце, куда смотрит, наклон чехла, °)."""
    q, at, _ = END["sc_mx_drop"]
    R = rot(q)
    psi = math.atan2(R[0, 2], R[0, 0])
    C = rot(mb.axis(Y, math.degrees(psi))) @ R.T
    P = np.array([0.0, -0.52, 0.0]) - C @ np.array(at)
    return P, C[:, 2], math.degrees(psi)


def drop_camera(c: float) -> tuple:
    P, d, _ = _table()
    far = 2.0 + 0.55 * (T_DROP - c) + (FAR - 9.0 * c - 2.0) * (1 - soft((c - 1.05) / 1.50))
    w = 1 - soft(c / 2.1)
    r, u, _ = axes(P, P + d)
    aim = P - d * WINDOW["back"]                                    # смотрит в середину окна, поэтому стол сдвигается за ним
    at = P - d * (far - 2.0) + (r * 11.0 - u * 9.0) * w
    look = aim if w > 1e-6 else P + d
    k = soft((c - 1.0) / 1.0)
    return at, look * (1 - k) + (P + d * 40.0) * k if w > 1e-6 else at + d * 40.0


def drop(c: float) -> dict:
    P1, d1, psi = _table()
    P, T = drop_camera(c)
    face = facing(P, T)
    a0, q0 = seen(*drop_camera(0.0), START["sc_mx_drop"])
    land = HIT["sc_mx_drop"]
    v = min(c / land, 1.0)                                          # вдоль оси: отпустили — летит — мягко лёг
    g = (v ** 3 - 2 * v * v + v) * 0.50 + (3 * v * v - 2 * v ** 3) + (v ** 3 - v * v) * 0.55
    end = np.array([0.0, -0.52, 0.0])
    away = a0 - end
    deep = (away @ d1) * d1
    at = end + deep * (1 - g) + (away - deep) * (1 - soft(g / 0.30))
    flat = turns((Y, psi + SPIN * (T_DROP - c)))
    tilt = 13.0 * (1 - soft((c - land + 0.05) / 0.17)) * soft((c - 1.2) / 0.6)     # нижнее ребро касается первым
    fly = mb.mul(face, turns((Z, 180.0 - 180.0 * soft((c + 0.10) / 1.75)), (X, 26.0 * math.sin(math.pi * v) + 6.0 * math.sin(2.3 * c)),
                             (Y, 16.0 * math.sin(2.0 * c + 0.4) + 10.0)))
    q = slerp(slerp(fly, q0, go(c, 0.16)), mb.mul(flat, turns((X, tilt))), soft((c - 1.15) / 0.80))
    low = 0.52 * math.cos(math.radians(tilt)) + 4.0 * math.sin(math.radians(tilt))
    if c > 1.2:
        at[1] = min(at[1], -low)
    return {"at": at, "q": q, "pivot": MID, "flap": 0.0}


def sc_mx_drop(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot = "sc_mx_drop"
    kit.sky(DUNE, DUNE, (0.76, 0.83, 0.92), 0.52)
    kit.sun(-137.0, 24.0, 4.7, (1.0, 0.88, 0.76), 8.0)
    kit.card((-40, -120, 40), (0, 0, 0), (70, 70), 60.0, (1.0, 0.97, 0.93))
    for radius, deep, code in ((24.0, 0.0, TABLE), (37.0, 5.0, SAND), (55.0, 10.0, DUNE)):      # круглые ступени: вид сверху
        step = kit.puck(radius, 7.0, kit.plaster(code, 0.35), 0.6)
        step.rotation_euler, step.location = (math.pi / 2, 0, 0), (0, deep * CM, 0)
    kit.block(-300, 300, 15.0, 19.0, -300, 300, kit.plaster(DUNE), 0)
    P, d, _ = _table()
    root = empty("window", P - d * WINDOW["back"])
    root.rotation_mode, root.rotation_quaternion = "QUATERNION", facing(P, P + d)
    for k, (deep, radius, big, code) in enumerate(WINDOW["rings"]):                # стена уходит в глубину кольцо за кольцом
        wall = kit.opening(kit.round_hole(radius, 0.0), kit.plaster(code), -WINDOW["thick"], WINDOW["thick"], edge=0.6, big=big)
        wall.parent = root
        moved(wall, frames, lambda c, deep=deep, k=k: ((0.0, 0.05 * k + deep * crit(c - 0.12 - 0.09 * k, 0.17), 0.0), (0.0, 0.0, 0.0)))
    return _act(shot, color, frames, detail, nodes)


# ------------------------------------------------------------------ двери распахиваются
T_DOORS = SHOTS["sc_mx_doors"][1] / FPS
ARCH = {"w": 26.0, "h": 19.0, "y": 27.0, "leaf": 2.2, "open": 122.0}      # арка: ширина, высота пяты, где стена; створки: толщина, °


def doors_camera(c: float) -> tuple:
    t = c - HIT["sc_mx_doors"]
    az = math.radians(-90 - 5.0 - 32.0 * go(c, 0.42) + 8.5 * soft(c / 1.6) * max(t, 0.0))
    d = 57.0 + 11.0 * go(c, 0.42) + 1.5 * knock(t, 0.16, 2.4) - 1.8 * max(t, 0.0)
    aim = np.array([0.0, 5.0, 13.0])
    return aim + d * np.array([math.cos(az), math.sin(az), 0.045]), aim


def doors(c: float) -> dict:
    t = c - HIT["sc_mx_doors"]
    P, T = doors_camera(c)
    face = facing(P, T)
    _, u, d = axes(P, T)
    a0, q0 = seen(*doors_camera(0.0), START["sc_mx_doors"])
    live = soft((t + 0.1) / 0.5)
    hold = np.array([-0.2, -5.5, 8.4]) + np.array([0.4 * math.sin(1.1 * t), 0.0, 0.5 * math.sin(1.5 * t + 0.4)]) * live
    at = hold + (a0 - hold) * go(c, 0.24) + u * 4.0 * bump(c, 0.45) - d * 6.0 * bump(c, 0.26) + d * 1.6 * knock(t, 0.2, 1.7)
    yaw = 360.0 * (1 - crit(c + 0.03, 0.118)) - (12.0 * math.sin(1.6 * t + 0.3) + 7.0) * live
    roll = 28.0 + 62.0 * crit(t + 0.40, 0.125) + 4.0 * math.sin(1.4 * t) * live
    q = mb.mul(face, turns((Z, yaw), (X, -10.0 + 9.0 * knock(t, 0.25, 1.5) + 5.0 * math.sin(1.3 * t + 1.0) * live), (Y, roll)))
    q = slerp(q, q0, go(c, 0.05))
    flap, pivot = swing(t), MID + (SPINE - MID) * soft((t + 0.06) / 0.28)
    end = soft((t - 1.22) / 0.62)
    if end > 0:
        a1, q1 = seen(*doors_camera(T_DOORS), END["sc_mx_doors"])
        q = slerp(q, q1, end)
        at = at + (a1 + mb.spin(q, pivot - MID) - at) * end
        flap += (END["sc_mx_doors"][2] - flap) * end
    return {"at": at, "q": q, "pivot": pivot, "flap": flap}


def leaf(c: float) -> float:
    """Угол створок арки: чуть раньше чехла, тяжело, с мягкой остановкой."""
    t = c - HIT["sc_mx_doors"]
    return ARCH["open"] * crit(t + 0.38, 0.150) + 3.0 * knock(t - 0.35, 0.4, 0.9)


def sc_mx_doors(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot = "sc_mx_doors"
    _light(shot, DUNE, (-148.0, 27.0, 4.6, (1.0, 0.83, 0.65)), 0.34, 34.0)
    wall, w, y = kit.plaster(DUNE), ARCH["w"] / 2, ARCH["y"]
    _floor(wall)
    kit.opening(kit.arched(ARCH["w"], ARCH["h"]), wall, y, 9.0, edge=0.35)
    kit.block(-80, 80, 52.0, 56.0, -4, 120, kit.plaster(CREAM), 0)
    warm = (1.0, 0.70, 0.43)
    kit.card((0, 44, 30), (0, 52, 20), (30, 26), 34.0, warm)                        # вечерний свет за дверями: на стену
    kit.card((0, 40, 27), (0, -8, 0), (22, 12), 60.0, warm)                         # и дорожкой на пол, к чехлу
    panel, wide = kit.plaster(SAND, 0.6), w - 0.15
    for side in (-1, 1):
        xs = np.linspace(0.0, wide - 0.12, 25)                                      # от петли к стыку створок
        tops = ARCH["h"] + np.sqrt(np.maximum(wide ** 2 - (wide - xs) ** 2, 0.0))
        xs, tops = (-xs[::-1], tops[::-1]) if side > 0 else (xs, tops)
        hinge = empty("hinge")
        slab(xs, tops, 0.15, ARCH["leaf"], panel, 0.3).parent = hinge
        knob = kit.puck(1.0, 1.0, panel, 0.3)                                       # ручка у стыка
        knob.parent, knob.rotation_euler = hinge, (math.pi / 2, 0, 0)
        knob.location = [c * CM for c in (-side * (w - 2.6), -0.8, 14.0)]
        moved(hinge, frames, lambda c, side=side: ((side * wide, y - 0.3, 0.0), (0.0, 0.0, side * leaf(c))))
    return _act(shot, color, frames, detail, nodes)


BUILD = {"sc_mx_two": sc_mx_two, "sc_mx_drop": sc_mx_drop, "sc_mx_doors": sc_mx_doors}
MOVES = {"sc_mx_two": two, "sc_mx_drop": drop, "sc_mx_doors": doors}
CAMERA = {"sc_mx_two": two_camera, "sc_mx_drop": drop_camera, "sc_mx_doors": doors_camera}


def open_angles(shot: str, frames: int) -> list[float]:
    return [MOVES[shot](f / FPS)["flap"] for f in range(frames)]


# ------------------------------------------------------------------ сборка и рендер
def build(shot: str, _model, color: str, frames: int, _tune=None, detail: float = 1.0, nodes: int = 36):
    import bpy
    from mathutils import Quaternion, Vector
    from render3d import case_look as cl
    cl.brand_logo()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    ob = BUILD[shot](color, frames, detail, nodes)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera, cam.rotation_mode = cam, "QUATERNION"
    cd.sensor_fit, cd.sensor_height, cd.sensor_width, cd.lens = "VERTICAL", 36.0, 20.25, LENS
    cd.clip_start, cd.clip_end = 0.02, 1e5
    cd.dof.use_dof, cd.dof.aperture_blades, cd.dof.aperture_fstop = True, 0, FSTOP[shot]
    prev = None
    for f in range(frames + 2):
        t = (f - 1) / FPS
        P, T = CAMERA[shot](t)
        r, u, d = axes(P, T)
        q = quat(np.column_stack([r, u, -d]))
        q = -q if prev is not None and float(q @ prev) < 0 else q
        prev = q
        cam.location, cam.rotation_quaternion = Vector(P) * CM, Quaternion(q)
        cd.dof.focus_distance = float((MOVES[shot](t)["at"] - P) @ d) * CM          # резко — чехол
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    sc.frame_start, sc.frame_end = 1, frames
    sc.frame_set(1)
    return sc, {"rig_curves": 0, "thickness": 0.0, "objs": [ob], "case": ob}


def matte(sc, ob, path: Path, samples: int = 32) -> None:
    """Тот же кадр, но виден только чехол: серый PNG — где он закрывает фон, с его смазом и резкостью. По нему плоский текст
    монтажа встаёт за чехол."""
    import bpy
    import cv2
    white = bpy.data.materials.get("matte")
    if white is None:
        white = bpy.data.materials.new("matte")
        white.use_nodes = True
        nt = white.node_tree
        nt.nodes.clear()
        nt.links.new(nt.nodes.new("ShaderNodeEmission").outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    c, r, vl = sc.cycles, sc.render, sc.view_layers[0]
    others = [o for o in sc.objects if o is not ob and o.type in ("MESH", "LIGHT") and not o.hide_render]
    was = c.samples, c.use_denoising, c.max_bounces, r.film_transparent, r.image_settings.color_mode, r.filepath
    for o in others:
        o.hide_render = True
    vl.material_override = white
    c.samples, c.use_denoising, c.max_bounces, r.film_transparent, r.image_settings.color_mode, r.filepath = \
        samples, False, 0, True, "RGBA", str(path)
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        c.samples, c.use_denoising, c.max_bounces, r.film_transparent, r.image_settings.color_mode, r.filepath = was
        vl.material_override = None
        for o in others:
            o.hide_render = False
    cv2.imwrite(str(path), cv2.imread(str(path), cv2.IMREAD_UNCHANGED)[:, :, 3])


def render(sc, out_dir: Path, samples: int, res, frames, ob=None) -> list[Path]:
    """Кадры f0001.png…; ob — чехол: рядом с каждым его маска m0001.png."""
    import bpy
    from render3d import motion_scenes as mo
    mo.settings(sc, samples)
    sc.render.resolution_x, sc.render.resolution_y = res
    out_dir.mkdir(parents=True, exist_ok=True)
    got = []
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = str(out_dir / f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        got.append(out_dir / f"f{f:04d}.png")
        if ob is not None:
            matte(sc, ob, out_dir / f"m{f:04d}.png")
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
    ap.add_argument("--only", default="", help="номера кадров через запятую (проба)")
    ap.add_argument("--matte", action="store_true", help="маска чехла и у проб")
    ap.add_argument("--detail", type=float, default=1.0)
    ap.add_argument("--nodes", type=int, default=36)
    ap.add_argument("--tune", default="{}")
    ap.add_argument("--part", default="")
    a = ap.parse_args(list(sys.argv[1:] if argv is None else argv))
    t0 = time.time()
    sc, got = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1], None, a.detail, a.nodes)
    print(f"сцена собрана за {time.time() - t0:.0f} с", flush=True)
    frames = [int(x) for x in a.only.split(",")] if a.only else [max(1, round(a.still * sc.frame_end))] if a.still is not None \
        else list(range(1, sc.frame_end + 1))
    if a.part and not a.only and a.still is None:
        k, n = (int(x) for x in a.part.split("/"))
        frames = frames[k::n]
    whole = not a.only or a.matte                                   # проба (--only) — без маски, если не просили
    paths = render(sc, a.out, a.samples if a.only else max(a.samples, 16), tuple(int(x) for x in a.res.split("x")), frames, got["case"] if whole else None)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
