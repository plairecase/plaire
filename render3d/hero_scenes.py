"""Большие 3D-сцены гибридов: чехол, две упаковки и объёмная цифра позади — и всё это продолжает действие съёмки.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла, также улучши 3д motion на максимум»,
«Надо придумать логическую цепочку видео… чтобы видео имело смысл», «И видео должны тоже идти по логике». Поэтому сцена —
не вставка: в первом кадре чехол там же и так же повёрнут, как в руке за кадр до склейки, дальше видно то, чего глазом не
увидеть (вопрос переворачивается в ответ, упаковки вылетают и возвращаются), а в последнем он снова в позе следующего
настоящего плана (START, END — замер по углам чехла в кадре).

    sc_mx_two    «?» разворачивается в «2»: рука начала раскрывать чехол — здесь он раскрывается, внутри две упаковки
    sc_mx_zero   чехол закрыли и отпустили: пролетает сквозь «0», камера — за ним, и тихо ложится на стол
    sc_mx_guest  список гостей: упаковки влетают по одной под ремешок, счётчик щёлкает «+1», «+2»

Движение — как у брошенных вещей: быстро со смазом, долго тормозит, не замирает; тяжёлая цифра доворачивается; камера
обходит дугой, поэтому планы сдвигаются друг относительно друга. Свет, штукатурка и цвета — как в motion_scenes (фото
plaire.eu). Главный удар (HIT) монтаж ставит на долю музыки.

python -m render3d.hero_scenes --shot sc_mx_two --color cognac --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from render3d import motion_bake as mb, motion_kit as kit
from render3d.motion_kit import CM, FPS

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "remotion" / "public" / "fonts"
BOLD = FONTS / "TikTokSans-800-normal.ttf"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# id: (описание, кадров при 30 к/с, вид)
SHOTS = {
    "sc_mx_two": ("«?» разворачивается в «2», чехол раскрывается, две упаковки вылетают, висят и возвращаются", 96, "scene"),
    "sc_mx_zero": ("чехол в замедлении пролетает сквозь «0» и тихо ложится на стол, камера — за ним", 84, "scene"),
    "sc_mx_guest": ("чехол раскрывается, упаковки влетают по одной под ремешок, счётчик: «+1», «+2»", 102, "scene"),
}
HIT = {"sc_mx_two": 1.0, "sc_mx_zero": 2.17, "sc_mx_guest": 0.848}  # секунда главного удара от начала клипа
SCENES = {
    "sc_mx_two": {"set": "стена с круглой нишей, цифра в рост кадра", "light": "низкое солнце слева", "camera": "обходит дугой",
                  "action": "раскрывается, упаковки вылетают и возвращаются", "end_at": 1.0, "accent": 1.0},
    "sc_mx_zero": {"set": "круглый стол, «0» между камерой и столом", "light": "низкое солнце слева", "camera": "ныряет сквозь «0»",
                   "action": "пролетает сквозь цифру и ложится", "end_at": 1.0, "accent": 2.17},
    "sc_mx_guest": {"set": "арка, счётчик", "light": "вечернее солнце слева", "camera": "обходит дугой",
                    "action": "упаковки влетают по одной", "end_at": 1.0, "accent": 0.848},
}
# поза чехла в кадре у склейки: поворот и место середины закрытой половины в осях камеры (x вправо, y вниз, z вперёд, см),
# угол створки. Замер по углам чехла и кнопкам в настоящих кадрах (при объективе LENS)
START = {
    "sc_mx_two": ((0.694, 0.694, 0.135, 0.135), (0.45, 6.6, 53.0), 0.0),
    "sc_mx_zero": ((-0.1403, 0.0100, 0.4822, -0.8647), (-2.89, 10.48, 56.61), 0.0),
    "sc_mx_guest": ((0.8137, 0.4536, 0.3608, 0.0442), (0.17, -1.87, 47.16), 0.0),
}
END = {
    "sc_mx_two": ((0.8360, 0.3805, 0.3252, 0.2250), (1.56, 6.37, 55.36), 148.0),
    "sc_mx_zero": ((0.8186, 0.5663, 0.0708, 0.0652), (-0.41, -0.26, 44.78), 0.0),
    "sc_mx_guest": ((0.5167, 0.6868, 0.4769, 0.1841), (3.15, 3.12, 42.96), 176.0),
}
LENS = 50.0                                                        # мм при кадре 36 мм по высоте
FSTOP = {"sc_mx_two": 2.0, "sc_mx_zero": 2.2, "sc_mx_guest": 2.0}
STONE, CREAM, SAND, DUNE = "#E7E2DA", "#DCD2C2", "#CEC4B3", "#BFAE9F"
INK, MILK, TABLE = "#121212", "#EDE9E2", "#CFCBC8"
TONE = {
    "sc_mx_two": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
    "sc_mx_zero": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 0.8, "value": 4.8}},
    "sc_mx_guest": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
}


COLORS_OF = {"sc_mx_two": ("cognac",), "sc_mx_zero": ("cognac",), "sc_mx_guest": ("black",)}      # цвет чехла в соседней съёмке
OPENING = {"sc_mx_two", "sc_mx_guest"}                              # видно нутро чехла


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def source_key(shot: str) -> str:
    """Что решает вид клипа: этот файл без чужих сцен, свои числа, набор декораций и фольга упаковки."""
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
    kit_src = (here / "motion_kit.py").read_bytes()
    foil = (here / "motion" / "foil_full.npz").read_bytes() + (here / "foil_pack.py").read_bytes() if shot in OPENING else b""
    return "\n".join(text) + repr((SHOTS[shot][1:], HIT[shot], START[shot], END[shot], FSTOP[shot], TONE[shot])) \
        + hashlib.sha1(kit_src + foil).hexdigest()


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
def digit(text: str, high: float, thick: float, mat, root, x: float = 0.0, z: float = 0.0, back: bool = False, font: Path = BOLD,
          edge: float = 0.22, fit: str = ""):
    """Объёмный знак высотой high см (по росту знака fit) лицом к −Y в осях root: середина — над x, низ — на z, толщина
    делится осью поворота пополам. back — на обороте."""
    import bpy
    cu = bpy.data.curves.new("digit", "FONT")
    cu.font, cu.align_x, cu.size, cu.resolution_u = bpy.data.fonts.load(str(font)), "CENTER", 1.0, 32
    ob = bpy.data.objects.new("digit", cu)
    bpy.context.scene.collection.objects.link(ob)

    def box(s: str):
        cu.body = s
        bpy.context.view_layer.update()
        b = np.array(ob.bound_box)
        return b.min(0), b.max(0)
    lo, hi = box(fit or text)
    k, low = high / float(hi[1] - lo[1]), float(lo[1])              # см на единицу шрифта; общая линия у «?» и «2»
    lo, hi = box(text)
    cu.size = k * CM
    cu.offset = -edge * CM                                          # фаска не делает буквы толще
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = (thick / 2 - edge) * CM, edge * CM, 6
    ob.parent = root
    s = -1 if back else 1
    ob.rotation_euler = (math.pi / 2, 0, math.pi if back else 0)
    ob.location = ((x - s * (lo[0] + hi[0]) / 2 * k) * CM, 0, (z - low * k) * CM)
    cu.materials.append(mat)
    return ob


def empty(name: str, at=(0, 0, 0)):
    import bpy
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = [c * CM for c in at]
    return ob


def satin(code: str, rough: float = 0.34, coat: float = 0.25):
    """Гладкая краска: мягкий блик по фаске, без зеркала."""
    from render3d.case_look import _G
    g = _G("satin")
    g.b.inputs["Base Color"].default_value = (*kit.rgb(code), 1)
    g.b.inputs["Roughness"].default_value, g.b.inputs["Specular IOR Level"].default_value = rough, 0.45
    g.b.inputs["Coat Weight"].default_value, g.b.inputs["Coat Roughness"].default_value = coat, 0.18
    return g.m


PACK_W, PACK_H, SEAM = 55.0, 60.0, (5.0, 5.5)                      # упаковка целиком, мм; шов по бокам и по коротким сторонам
RING, RING_R, RING_H = 15.6, 1.65, 1.05                            # кольцо внутри: радиус, полуширина валика, высота


def pack_mesh(step: float = 0.2):
    """Упаковка целиком (мм): середина — в нуле, лицо к −Y. Складки — из той же симуляции ткани, что в чехле."""
    from render3d import case_v3 as cv, foil_pack as fp
    z = np.load(Path(__file__).parent / "motion" / "foil_full.npz")
    st = float(z["step"])
    x = np.arange(-PACK_W / 2, PACK_W / 2 + 1e-6, step)
    y = np.arange(-PACK_H / 2, PACK_H / 2 + 1e-6, step)
    A, B = np.meshgrid(x, y, indexing="ij")
    px, py = PACK_W / 2 - SEAM[0], PACK_H / 2 - SEAM[1]
    qx, qy = np.abs(A) - (px - fp.POCKET_R), np.abs(B) - (py - fp.POCKET_R)
    inside = fp.POCKET_R - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)
    w = cv._smooth(inside / 0.7)
    crimp = fp.CRIMP_H / 2 * (np.cos(2 * np.pi * A / fp.CRIMP_A) + np.cos(2 * np.pi * B / fp.CRIMP_Z))
    r = np.hypot(A, B)
    ring = RING_H * np.exp(-((r - RING) / RING_R) ** 2) + 0.30 / (1 + np.exp((r - RING) / 0.6))
    bow = 0.0016 * A ** 2 + 0.0010 * B ** 2 + 0.25 * np.sin(A / 9.0 + 0.7) * np.sin(B / 11.0)      # лист чуть выгнут
    t = np.clip((np.abs(B) - (PACK_H / 2 - 1.3)) / 1.3, 0, 1)      # короткие стороны — зубчиками
    B2 = np.sign(B) * np.where(t > 0, PACK_H / 2 - 1.3 + t * (1.3 - fp.tooth(A)), np.abs(B))
    vs, qs, ss, n = [], [], [], 0
    for side, name in ((-1, "front"), (1, "back")):
        h = z[name].astype(float)
        u, v = np.clip(A / st + (h.shape[0] - 1) / 2, 0, h.shape[0] - 1.001), np.clip(B / st + (h.shape[1] - 1) / 2, 0, h.shape[1] - 1.001)
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = u - i, v - j
        f = h[i, j] * (1 - a) * (1 - b) + h[i + 1, j] * a * (1 - b) + h[i, j + 1] * (1 - a) * b + h[i + 1, j + 1] * a * b
        top = 0.12 + crimp * (1 - w) + (0.55 + 0.62 * f + ring) * w
        V = np.stack([A, side * top + bow, B2], -1).reshape(-1, 3)
        g = np.arange(A.size).reshape(A.shape)
        q = np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], -1).reshape(-1, 4)
        vs.append(V)
        qs.append((q if side < 0 else q[:, ::-1]) + n)
        ss.append(np.stack([A, B], -1).reshape(-1, 2))
        n += len(V)
    g = np.arange(A.size).reshape(A.shape)                          # край: полоска между сторонами
    rim = np.concatenate([g[:, 0], g[-1, 1:], g[-2::-1, -1], g[0, -2:0:-1]])
    nx = np.roll(rim, -1)
    qs.append(np.stack([rim, rim + A.size, nx + A.size, nx], -1))
    return np.concatenate(vs), np.concatenate(qs), np.concatenate(ss)


def pack_object(name: str, step: float = 0.2):
    from render3d import case_look as cl, foil_pack as fp
    v, q, st = pack_mesh(step)
    return cl.mesh(name, v, q, [fp.foil_material(cl.U, "foil_full")], None, st)


def rig(color: str, angles, tune: dict, detail: float = 1.0):
    """Чехол с раскрытием, упаковки внутри — отдельные объекты: их можно вынуть. → (чехол, [у неподвижной половины, у створки])."""
    from render3d import case_look as cl
    mats = cl.materials(color, True, tune)
    first = cl.case_mesh(angles[0], True, detail)
    v0, q, m, st = first
    foil = m == 5
    side = st[q[:, 0], 0] > 0
    pick = [("case", ~foil), ("foil_a", foil & side), ("foil_b", foil & ~side)]
    shapes = [first[0]] + [cl.case_mesh(a, True, detail)[0] for a in angles[1:]]
    got = []
    for name, use in pick:
        keep, idx = np.unique(q[use], return_inverse=True)
        ob = cl.mesh(f"{name}_{color}", v0[keep], idx.reshape(-1, 4), mats, m[use], st[keep])
        ob.shape_key_add(name="Basis")
        for a, v in zip(angles[1:], shapes[1:]):
            ob.shape_key_add(name=f"a{a:g}").data.foreach_set("co", (np.asarray(v[keep], np.float32) * cl.U).ravel())
        ob.data.shape_keys.use_relative = False
        ob["angles"] = [float(a) for a in angles]
        got.append(ob)
    for ob in got[1:]:
        ob.parent = got[0]
    return got[0], got[1:]


def key(ob, f: int, at, q, prev, flat: float | None = None) -> np.ndarray:
    """Место (см) и поворот объекта на кадр f; prev — прошлый поворот (без перескока знака); flat — толщина упаковки."""
    q = -q if prev is not None and float((q * prev).sum()) < 0 else q
    ob.rotation_mode = "QUATERNION"
    ob.location, ob.rotation_quaternion = np.asarray(at, float) * CM, q
    ob.keyframe_insert("location", frame=f)
    ob.keyframe_insert("rotation_quaternion", frame=f)
    if flat is not None:
        ob.scale = (1.0, flat, 1.0)
        ob.keyframe_insert("scale", frame=f)
    return q


def shown(ob, f: int, on: bool) -> None:
    ob.hide_render = not on
    ob.keyframe_insert("hide_render", frame=f)


# ------------------------------------------------------------------ чехол и упаковки: общее для раскрытия
MID, SPINE = np.array([0.0, 0.0, 4.0]), np.array([-3.8, 0.0, 4.0])   # середина закрытого чехла (и неподвижной половины) и корешок, см
FLAP = 172.0
Q90 = turns((Y, 90.0))


def home(k: int, at, q, pivot, flap: float) -> tuple:
    """Место и поворот упаковки в кармане: 0 — в неподвижной половине, 1 — в створке."""
    if k == 0:
        p, own = np.array([0.0, 0.20, 4.0]), Q90
    else:
        own = turns((Z, 180.0 - flap))
        p = SPINE + mb.spin(own, np.array([-3.19, 0.20, 0.0]))
    return at + mb.spin(q, p - pivot), mb.mul(q, own)


DIP = 0.20                                                          # доля пути, где упаковка ещё под кожей: видна только в окошке


def slide(k: int, at, q, pivot, flap: float, free, u: float, spin: float) -> tuple:
    """Упаковка между карманом (u = 0) и воздухом (u = 1): едет под кожей к окошку, приподнимает край и выходит из-под
    ремешка; дальше — дугой к зрителю и на своё место free (место, поворот)."""
    p0, q0 = home(k, at, q, pivot, flap)
    s = -1.0 if k == 0 else 1.0
    face = mb.mul(q, turns((Z, (180.0 - flap) * k)))                # лицо той половины, где карман
    e = min(1.0, u / DIP)
    up = soft((e - 0.30) / 0.70)
    p1 = p0 + mb.spin(face, np.array([s * 3.1 * e, -2.0 * up, 0.0]))
    lift = mb.mul(mb.axis(mb.spin(face, np.array(Z, float)), -s * 24.0 * up), q0)
    if u <= DIP:
        return p1, lift
    v = (u - DIP) / (1 - DIP)
    p3, q3 = free
    away = mb.spin(face, np.array([0.0, -1.0, 0.0]))
    p2 = p1 + (p3 - p1) * 0.45 + away * 7.0
    p1b = p1 + away * 3.0 + mb.spin(face, np.array([s * 1.2, 0.0, 0.0]))
    p = (1 - v) ** 3 * p1 + 3 * v * (1 - v) ** 2 * p1b + 3 * v * v * (1 - v) * p2 + v ** 3 * p3
    return p, slerp(lift, mb.mul(q3, turns((X, spin))), soft(v / 0.8))


def thin(u: float) -> float:
    """В кармане упаковка сплющена между кожей и подкладкой — иначе кольцо проткнёт кожу."""
    return 0.10 + 0.90 * soft((u / DIP - 0.45) / 0.50)


# ------------------------------------------------------------------ «?» → «2»
T_TWO, NUM_TWO = SHOTS["sc_mx_two"][1] / FPS, {"at": (0.0, 8.0), "high": 25.5, "thick": 4.4, "disc": 2.0}


def two_camera(c: float) -> tuple:
    t = c - HIT["sc_mx_two"]
    az = math.radians(-90 + 6.0 + 33.0 * go(c, 0.42) - 9.5 * soft(c / 1.6) * max(t, 0.0))
    d = 57.5 + 12.0 * go(c, 0.42) + 1.5 * knock(t, 0.16, 2.4) - 1.6 * max(t, 0.0) + 9.0 * soft((t - 1.25) / 0.85)
    aim = np.array([0.0, 5.0, 12.2])
    return aim + d * np.array([math.cos(az), math.sin(az), 0.045]), aim


def two(c: float) -> dict:
    """Всё движение сцены в секунду клипа c."""
    t = c - HIT["sc_mx_two"]
    P, T = two_camera(c)
    face = facing(P, T)
    r, u, d = axes(P, T)
    a0, q0 = seen(*two_camera(0.0), START["sc_mx_two"])
    live = soft((t + 0.1) / 0.5)
    hold = np.array([0.0, -4.5, 10.6]) + np.array([0.4 * math.sin(1.1 * t), 0.0, 0.5 * math.sin(1.6 * t + 0.4)]) * live
    at = hold + (a0 - hold) * go(c, 0.24) - d * 7.0 * bump(c, 0.30) + d * 1.6 * knock(t, 0.2, 1.7)
    yaw = -360.0 * (1 - crit(c + 0.03, 0.135)) + 12.0 * math.sin(1.7 * t + 0.3) * live
    hits = (1.72, 1.97)                                             # упаковки вернулись: доли 3,5 и 4
    sway = 9.0 * knock(t - hits[0], 0.22, 1.6) - 7.0 * knock(t - hits[1], 0.22, 1.6)
    roll = 22.0 * (1 - crit(c, 0.16)) + 3.5 * math.sin(1.5 * t + 0.6) * live + sway
    q = mb.mul(face, turns((Z, yaw), (X, 6.0 + 9.0 * knock(t, 0.25, 1.5) + 5.0 * math.sin(1.4 * t + 1.0) * live), (Y, roll)))
    q = slerp(q, q0, go(c, 0.05))
    flap = FLAP * crit(t + 0.07, 0.070) + 6.0 * knock(t - 0.1, 0.25, 2.2)
    flap = min(flap, 180.0)
    side = soft((t + 0.04) / 0.28)
    end = soft((t - 1.70) / 0.50)
    pivot = MID + (SPINE - MID) * side
    if end > 0:
        a1, q1 = seen(*two_camera(T_TWO), END["sc_mx_two"])
        q = slerp(q, q1, end)
        at = at + (a1 + mb.spin(q, pivot - MID) - at) * end
        flap += (END["sc_mx_two"][2] - flap) * end
    packs = []
    for k, (t0, t1, spot, tilt) in enumerate(((0.04, hits[0], (5.7, 5.6, 47.0), 14.0), (0.11, hits[1], (-5.9, 3.4, 46.0), -13.0))):
        x, y, z = spot
        free = P + r * x + u * (y + 0.5 * math.sin(1.6 * t + 1.9 * k)) + d * z
        own = mb.mul(face, turns((Z, (-1) ** k * 12.0 + 34.0 * math.sin(2.6 * t + 2.2 * k)), (X, 12.0 * math.sin(1.9 * t + k)), (Y, tilt + 8.0 * t)))
        out, inn = 1 - go(t - t0, 0.17), soft((t - t1 + 0.46) / 0.46) ** 1.3
        p, qq = slide(k, at, q, pivot, flap, (free, own), out * (1 - inn), 360.0 * (out + inn))
        packs.append({"at": p, "q": qq, "out": t > t0 and t < t1, "flat": thin(out * (1 - inn))})
    rel = -180.0 * (1 - crit(t + 0.80, 0.145)) - 5.0 * knock(t, 0.3, 1.3)
    turn = rel + math.degrees(math.atan2(T[1] - P[1], T[0] - P[0])) - 90.0 + (4.0 - 5.0 * t) * soft(t + 0.5)
    return {"at": at, "q": q, "pivot": pivot, "flap": flap, "packs": packs, "turn": turn, "front": rel > -90.0}


def _light(shot: str, wall: str, sun: tuple, sky: float, glow: float):
    az, el, power, warm = sun
    kit.sky(wall, wall, (0.76, 0.83, 0.92), sky)
    kit.sun(az, el, power, warm, 4.5)
    kit.card((-46, -44, 46), (0, 0, 8), (52, 60), glow, (1.0, 0.97, 0.93))        # окно за камерой: блик на коже и фольге
    return az, el


def _floor(mat, z: float = 0.0):
    return kit.block(-300, 300, -260, 300, z - 5, z, mat, 0)


def sc_mx_two(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot = "sc_mx_two"
    az, el = _light(shot, CREAM, (-146.0, 33.0, 5.4, (1.0, 0.87, 0.73)), 0.38, 24.0)
    kit.shade(az, el, (0, 27, 30), edge=9.0, tilt=52.0, far=70.0)
    kit.card((40, -30, 30), (0, 0, 12), (18, 50), 9.0, (1.0, 0.95, 0.88))         # тонкий блик по фаске цифры
    wall = kit.plaster(CREAM)
    _floor(wall)
    kit.opening(kit.round_hole(15.5, 15.0), wall, 27.0, 9.0, edge=0.7)
    kit.block(-80, 80, 40.0, 44.0, -4, 120, kit.plaster(DUNE), 0)
    ink = satin(INK)
    root = empty("num", (*NUM_TWO["at"], 0.0))
    top = NUM_TWO["disc"]
    disc = kit.puck(16.5, top + 2.0, kit.plaster(STONE, 0.35), 0.45)
    disc.location = [c * CM for c in (*NUM_TWO["at"], top)]
    a = digit("2", NUM_TWO["high"], NUM_TWO["thick"], ink, root, z=top)
    b = digit("?", NUM_TWO["high"], NUM_TWO["thick"], ink, root, z=top, back=True, fit="2")
    return _act(shot, two, color, frames, detail, nodes, ((root, lambda m: ((*NUM_TWO["at"], 0.0), (0.0, 0.0, m["turn"]))),),
                ((a, lambda m: m["front"]), (b, lambda m: not m["front"])))


def _act(shot: str, moves, color: str, frames: int, detail: float, nodes: int, movers, signs):
    """Чехол, упаковки и цифры по описанию движения moves(секунда клипа): movers — (держатель, место и повороты x, y, z °), signs —
    (знак, когда он к зрителю)."""
    from render3d import case_look as cl
    ob, foil = rig(color, np.linspace(0.0, 180.0, nodes).tolist(), TONE[shot][color], detail)
    packs = [pack_object(f"pack{k}", 0.2 / detail) for k in range(2)]
    prev = [None] * 3
    for f in range(frames + 2):
        m = moves((f - 1) / FPS)
        prev[0] = key(ob, f, m["at"] - mb.spin(m["q"], m["pivot"]), m["q"], prev[0])
        for o in (ob, *foil):
            cl.set_angle(o, m["flap"], f)
        for k, p in enumerate(m["packs"]):
            prev[k + 1] = key(packs[k], f, p["at"], p["q"], prev[k + 1], p["flat"])
            shown(packs[k], f, p["out"])
            shown(foil[k], f, p.get("in", not p["out"]))
        for o, pose in movers:
            place, angles = pose(m)
            o.location, o.rotation_euler = [c * CM for c in place], [math.radians(x) for x in angles]
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
        for o, on in signs:
            shown(o, f, on(m))
    return ob


# ------------------------------------------------------------------ сквозь «0»
T_ZERO, NUM_ZERO = SHOTS["sc_mx_zero"][1] / FPS, {"back": 6.0, "high": 35.0, "thick": 4.6}
FAR = 85.0                                                         # на столько камера в начале дальше, чем в конце, см
SPIN = 6.7                                                         # °/с: так поворачивается стол в следующем настоящем плане


def _table() -> tuple:
    """Стол — плоскость y = 0 лицом к −y. Чехол лежит на ней в позе END: → (камера в конце, куда смотрит, наклон чехла, °)."""
    q, at, _ = END["sc_mx_zero"]
    R = rot(q)
    psi = math.atan2(R[0, 2], R[0, 0])
    C = rot(mb.axis(Y, math.degrees(psi))) @ R.T
    P = np.array([0.0, -0.52, 0.0]) - C @ np.array(at)
    return P, C[:, 2], math.degrees(psi)


def zero_camera(c: float) -> tuple:
    P, d, _ = _table()
    far = 2.0 + 0.55 * (T_ZERO - c) + (FAR - 9.0 * c - 2.0) * (1 - soft((c - 1.05) / 1.50))
    w = 1 - soft(c / 2.1)
    r, u, _ = axes(P, P + d)
    aim = P - d * NUM_ZERO["back"]                                  # смотрит в середину «0», поэтому стол сдвигается за ним
    at = P - d * (far - 2.0) + (r * 11.0 - u * 9.0) * w
    look = aim if w > 1e-6 else P + d
    k = soft((c - 1.0) / 1.0)
    return at, look * (1 - k) + (P + d * 40.0) * k if w > 1e-6 else at + d * 40.0


def zero(c: float) -> dict:
    P1, d1, psi = _table()
    P, T = zero_camera(c)
    face = facing(P, T)
    a0, q0 = seen(*zero_camera(0.0), START["sc_mx_zero"])
    land = HIT["sc_mx_zero"]
    v = min(c / land, 1.0)                                          # вдоль оси: отпустили — летит — мягко лёг
    g = (v ** 3 - 2 * v * v + v) * 0.50 + (3 * v * v - 2 * v ** 3) + (v ** 3 - v * v) * 0.55
    end = np.array([0.0, -0.52, 0.0])
    away = a0 - end
    deep = (away @ d1) * d1
    at = end + deep * (1 - g) + (away - deep) * (1 - soft(g / 0.30)) ** 1.0
    flat = turns((Y, psi + SPIN * (T_ZERO - c)))
    tilt = 13.0 * (1 - soft((c - land + 0.05) / 0.17)) * soft((c - 1.2) / 0.6)     # нижнее ребро касается первым
    fly = mb.mul(face, turns((Z, 180.0 - 180.0 * soft((c + 0.10) / 1.75)), (X, 26.0 * math.sin(math.pi * v) + 6.0 * math.sin(2.3 * c)),
                             (Y, 16.0 * math.sin(2.0 * c + 0.4) + 10.0)))
    q = slerp(slerp(fly, q0, go(c, 0.16)), mb.mul(flat, turns((X, tilt))), soft((c - 1.15) / 0.80))
    low = 0.52 * math.cos(math.radians(tilt)) + 4.0 * math.sin(math.radians(tilt))
    if c > 1.2:
        at[1] = min(at[1], -low)
    return {"at": at, "q": q, "pivot": MID, "flap": 0.0, "packs": []}


def sc_mx_zero(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    from render3d import case_look as cl
    shot = "sc_mx_zero"
    kit.sky(DUNE, DUNE, (0.76, 0.83, 0.92), 0.52)
    kit.sun(-137.0, 24.0, 4.5, (1.0, 0.89, 0.78), 9.0)
    kit.card((-40, -120, 40), (0, 0, 0), (70, 70), 60.0, (1.0, 0.97, 0.93))
    for radius, deep, code in ((24.0, 0.0, TABLE), (37.0, 5.0, SAND), (55.0, 10.0, DUNE)):      # круглые ступени: вид сверху
        step = kit.puck(radius, 7.0, kit.plaster(code, 0.35), 0.6)
        step.rotation_euler, step.location = (math.pi / 2, 0, 0), (0, deep * CM, 0)
    kit.block(-300, 300, 15.0, 19.0, -300, 300, kit.plaster(DUNE), 0)
    P, d, _ = _table()
    root = empty("num", P - d * NUM_ZERO["back"])
    root.rotation_mode, root.rotation_quaternion = "QUATERNION", facing(P, P + d)
    digit("0", NUM_ZERO["high"], NUM_ZERO["thick"], satin(INK), root, z=-NUM_ZERO["high"] / 2)
    v, q, m, st = cl.case_mesh(0.0, False, detail)
    ob = cl.mesh(f"case_{color}", v, q, cl.materials(color, False, TONE[shot][color]), m, st)
    prev = None
    for f in range(frames + 2):
        w = zero((f - 1) / FPS)
        prev = key(ob, f, w["at"] - mb.spin(w["q"], w["pivot"]), w["q"], prev)
    return ob


# ------------------------------------------------------------------ список гостей: «+1», «+2»
T_GUEST, STEP = SHOTS["sc_mx_guest"][1] / FPS, 13.0                 # ступень, на которой встаёт счётчик, см
NUM_GUEST = {"at": (4.9, 12.0), "plus": (-5.7, 12.0), "high": 14.5, "thick": 3.2}
IN = (1.527, 2.205)                                                # упаковки легли под ремешок: доли 4 и 5


def guest_camera(c: float) -> tuple:
    t = c - HIT["sc_mx_guest"]
    az = math.radians(-90 - 5.0 - 32.0 * go(c, 0.42) + 7.5 * soft(c / 1.6) * max(t, 0.0))
    d = 57.0 + 11.0 * go(c, 0.42) + 1.5 * knock(t, 0.16, 2.4) - 1.2 * max(t, 0.0)
    aim = np.array([0.0, 5.0, 13.5])
    return aim + d * np.array([math.cos(az), math.sin(az), 0.045]), aim


def guest(c: float) -> dict:
    t = c - HIT["sc_mx_guest"]
    P, T = guest_camera(c)
    face = facing(P, T)
    r, u, d = axes(P, T)
    a0, q0 = seen(*guest_camera(0.0), START["sc_mx_guest"])
    live = soft((t + 0.1) / 0.5)
    hold = np.array([-0.2, -5.5, 9.4]) + np.array([0.4 * math.sin(1.1 * t), 0.0, 0.5 * math.sin(1.5 * t + 0.4)]) * live
    hits = [knock(c - x, 0.24, 1.6) for x in IN]
    at = hold + (a0 - hold) * go(c, 0.24) - d * 6.0 * bump(c, 0.26) + d * (1.6 * knock(t, 0.2, 1.7) + 0.9 * sum(hits))
    yaw = 360.0 * (1 - crit(c + 0.03, 0.112)) - 10.0 * math.sin(1.6 * t + 0.3) * live
    roll = 28.0 + 62.0 * crit(t + 0.40, 0.125) + 4.0 * math.sin(1.4 * t) * live + 10.0 * hits[0] - 9.0 * hits[1]
    q = mb.mul(face, turns((Z, yaw), (X, -4.0 + 9.0 * knock(t, 0.25, 1.5) + 4.0 * math.sin(1.3 * t + 1.0) * live), (Y, roll)))
    q = slerp(q, q0, go(c, 0.05))
    flap = min(FLAP * crit(t + 0.07, 0.070) + 6.0 * knock(t - 0.1, 0.25, 2.2), 180.0)
    pivot = MID + (SPINE - MID) * soft((t + 0.04) / 0.28)
    end = soft((c - 2.62) / 0.70)
    if end > 0:
        a1, q1 = seen(*guest_camera(T_GUEST), END["sc_mx_guest"])
        q = slerp(q, q1, end)
        at = at + (a1 + mb.spin(q, pivot - MID) - at) * end
        flap += (END["sc_mx_guest"][2] - flap) * end
    packs = []
    for k, (t0, spot, start, tilt) in enumerate(((0.70, (5.4, -3.6, 45.0), (17.0, 10.0, 27.0), -12.0), (1.36, (-5.4, 5.8, 45.0), (-17.0, -9.0, 27.0), 14.0))):
        fly = go(c - t0, 0.15)
        x, y, z = np.array(spot) + (np.array(start) - spot) * fly
        free = P + r * x + u * (y + 0.4 * math.sin(1.6 * c + 1.9 * k)) + d * z
        own = mb.mul(face, turns((Z, (-1) ** k * 14.0 + 300.0 * fly * (-1) ** k + 20.0 * math.sin(2.6 * c + k)), (X, 120.0 * fly + 9.0 * math.sin(1.9 * c + k)),
                                 (Y, tilt + 9.0 * t)))
        inn = soft((c - IN[k] + 0.46) / 0.46) ** 1.3
        p, qq = slide(k, at, q, pivot, flap, (free, own), 1 - inn, 360.0 * inn)
        packs.append({"at": p, "q": qq, "out": t0 < c < IN[k], "in": c >= IN[k], "flat": thin(1 - inn)})
    base = 0.35 * (math.degrees(math.atan2(T[1] - P[1], T[0] - P[0])) - 90.0)
    rel = -180.0 * (1 - crit(c - IN[1] + 0.10, 0.075)) - 6.0 * knock(c - IN[1] - 0.05, 0.28, 1.5)      # гость зашёл — счётчик щёлкнул
    up = [-90.0 * (1 - crit(c - x, 0.062)) + 9.0 * knock(c - x - 0.12, 0.20, 2.1) for x in (IN[0] - 0.05, IN[0] + 0.03)]
    return {"at": at, "q": q, "pivot": pivot, "flap": flap, "packs": packs, "turn": base + rel, "base": base, "up": up, "front": rel > -90.0}


def sc_mx_guest(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot = "sc_mx_guest"
    _light(shot, DUNE, (-148.0, 27.0, 5.6, (1.0, 0.83, 0.65)), 0.36, 24.0)
    kit.card((40, -30, 30), (0, 0, 12), (18, 50), 9.0, (1.0, 0.95, 0.88))
    wall = kit.plaster(DUNE)
    _floor(wall)
    kit.opening(kit.arched(36.0, 15.5), wall, 27.0, 9.0)
    kit.block(-80, 80, 48.0, 52.0, -4, 120, kit.plaster(SAND), 0)
    kit.card((-10, 39, 14.0), (4, 48, 28), (26, 5), 22.0, (1.0, 0.72, 0.46))      # вечерний свет в арке
    kit.block(-90, 90, 5.0, 40.0, -4, STEP, kit.plaster(SAND, 0.5), 0.6)
    paint, n = satin(MILK, 0.42), NUM_GUEST
    num, plus = empty("num"), empty("plus")
    two_, one = digit("2", n["high"], n["thick"], paint, num), digit("1", n["high"], n["thick"], paint, num, back=True, fit="2")
    digit("+", n["high"], n["thick"], paint, plus, z=2.0, fit="2")

    def stands(at, k: int, turn: str):
        """Лежит на ступени лицом вверх, встаёт на нижнем ребре."""
        return lambda m: ((*at, STEP + n["thick"] / 2 * abs(math.sin(math.radians(m["up"][k])))), (m["up"][k], 0.0, m[turn]))
    return _act(shot, guest, color, frames, detail, nodes, ((num, stands(n["at"], 1, "turn")), (plus, stands(n["plus"], 0, "base"))),
                ((two_, lambda m: m["front"]), (one, lambda m: not m["front"])))


BUILD = {"sc_mx_two": sc_mx_two, "sc_mx_zero": sc_mx_zero, "sc_mx_guest": sc_mx_guest}
MOVES = {"sc_mx_two": two, "sc_mx_zero": zero, "sc_mx_guest": guest}
CAMERA = {"sc_mx_two": two_camera, "sc_mx_zero": zero_camera, "sc_mx_guest": guest_camera}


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


def render(sc, out_dir: Path, samples: int, res, still=None, part=None) -> list[Path]:
    from render3d import motion_scenes as mo
    return mo.render(sc, out_dir, samples, res, still, part)


def main(argv=None) -> int:
    import sys
    import time
    from render3d import motion_scenes as mo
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
    ap.add_argument("--detail", type=float, default=1.0)
    ap.add_argument("--nodes", type=int, default=36)
    ap.add_argument("--tune", default="{}")
    ap.add_argument("--part", default="")
    a = ap.parse_args(list(sys.argv[1:] if argv is None else argv))
    t0 = time.time()
    sc, _ = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1], None, a.detail, a.nodes)
    print(f"сцена собрана за {time.time() - t0:.0f} с", flush=True)
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    res = tuple(int(x) for x in a.res.split("x"))
    if a.only:
        import bpy
        mo.settings(sc, a.samples)
        sc.render.resolution_x, sc.render.resolution_y = res
        a.out.mkdir(parents=True, exist_ok=True)
        for f in (int(x) for x in a.only.split(",")):
            sc.frame_set(f)
            sc.render.filepath = str(a.out / f"f{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        print(f"пробы за {time.time() - t0:.0f} с", flush=True)
        return 0
    paths = render(sc, a.out, max(a.samples, 16), res, a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
