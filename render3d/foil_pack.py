"""Внутри чехла: окошко с выемками под концы ремешка, тканевый ремешок, две упаковки в золотой фольге.

Владелец 22.12: «исправь фантик презерватива на более реалистичный вариант» (раньше была гладкая жёлтая пластина с
кругами). Размеры сняты с его кадров (раскрытый чехол анфас, высота 80 мм): овал 42 × 55 мм, выемка 16 × 65 мм,
ремешок — плотная тесьма в мелкий рубчик. Упаковка — карман с кольцом внутри, вокруг запаянный рифлёный шов 4–6 мм (сетка
1.0 × 0.78 мм), край отреза зубчатый (шаг 2.06 мм, глубина 0.85 мм). Складки фольги у шва посчитаны симуляцией
ткани (motion/foil_pack.npz: поля высот, мм). Марок и надписей на упаковке нет, чужих моделей и картинок тоже.

Меняется только этот файл — перерисовываются только планы с раскрытием (library_plan.twin_key).
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from render3d import case_v3 as cv

OVAL_S, OVAL_Z = 21.0, 27.7                        # полуоси овала окошка в развёртке, мм
NOTCH_S, NOTCH_Z, NOTCH_R = 8.2, 32.3, 1.8         # выемка под концы ремешка: полуширина, полувысота, радиус углов
FILLET = 4.0                                       # плавный переход овала в выемку
RIB = 0.72                                         # рубчик ремешка
CRIMP_A, CRIMP_Z, CRIMP_H = 1.0, 0.78, 0.075       # рифление шва: шаг поперёк и вдоль, перепад высот
TOOTH, TOOTH_H = 2.06, 0.85                        # зубчики отреза
POCKET_R = 4.6                                     # углы кармана
BASE = 0.70                                        # шов лежит на ремешке (мм от срединной линии внутрь; кожа — cv.HALF)
FOIL, FOIL_DARK = (1.0, 0.655, 0.180), (0.30, 0.150, 0.034)     # линейный RGB: золото фольги на свету и в тёмном отражении
# side — сторона от корешка, edge — край упаковки от него, seam — шов вдоль ремешка, half — полувысота упаковки,
# end — шов по коротким сторонам, saw — зубчики на длинном крае (иначе на коротких), lift — край приподнят
PACKS = {"a": {"side": 1, "edge": 5.0, "seam": 4.3, "half": 30.2, "end": 5.5, "saw": False, "lift": 0.10},
         "b": {"side": -1, "edge": 7.4, "seam": 5.7, "half": 27.2, "end": 2.4, "saw": True, "lift": 0.30}}


# ------------------------------------------------------------------ окошко
def window(ds, dz):
    """Расстояние до края окошка, мм (минус — внутри): овал и выемка, сросшиеся плавно."""
    ds, dz = np.abs(np.asarray(ds, float)), np.abs(np.asarray(dz, float))
    r = np.hypot(ds / OVAL_S, dz / OVAL_Z)
    g = np.maximum(np.hypot(ds / OVAL_S ** 2, dz / OVAL_Z ** 2), 1e-3)
    e = np.where(r < 0.3, (r - 1) * OVAL_S, r * (r - 1) / g)
    qx, qz = ds - (NOTCH_S - NOTCH_R), dz - (NOTCH_Z - NOTCH_R)
    b = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - NOTCH_R
    h = np.clip(0.5 + 0.5 * (b - e) / FILLET, 0.0, 1.0)
    return b * (1 - h) + e * h - FILLET * h * (1 - h)


@lru_cache(maxsize=4)
def outline(step: float = 0.45):
    """Край окошка точками через step мм: (n, 2) от центра окошка, против часовой."""
    t = np.linspace(0, 2 * math.pi, 7200, endpoint=False)
    lo, hi = np.zeros_like(t), np.full_like(t, 40.0)
    for _ in range(40):
        m = (lo + hi) / 2
        inside = window(m * np.cos(t), m * np.sin(t)) < 0
        lo, hi = np.where(inside, m, lo), np.where(inside, hi, m)
    p = np.stack([lo * np.cos(t), lo * np.sin(t)], -1)
    q = np.concatenate([p, p[:1]])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    u = np.linspace(0, d[-1], int(round(d[-1] / step)), endpoint=False)
    return np.stack([np.interp(u, d, q[:, i]) for i in (0, 1)], -1)


def rim(fold, rad: float = 0.40):
    """Срез кожи по краю окошка: скруглённая кромка вровень с подкладкой (на кадрах валика нет)."""
    p = outline()
    tan = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nx, nz = tan[:, 1], -tan[:, 0]                                      # наружу от окошка
    a = np.linspace(0, 2 * math.pi, 12, endpoint=False)
    off = rad * 0.85 + rad * np.cos(a)
    A = cv.S0 + p[:, :1] + nx[:, None] * off[None]
    Z = cv.H / 2 + p[:, 1:] + nz[:, None] * off[None]
    n = np.broadcast_to(-(cv.HALF - rad + 0.015) - rad * np.sin(a)[None], A.shape)
    g = np.arange(A.size).reshape(A.shape)
    g2 = np.roll(g, -1, 0)
    q = np.stack([g, np.roll(g, -1, 1), np.roll(g2, -1, 1), g2], -1).reshape(-1, 4)
    return fold.point(A, Z, n).reshape(-1, 3), q, np.stack([A, Z], -1).reshape(-1, 2)


# ------------------------------------------------------------------ ремешок
def strap_top(ds, z):
    """Верх ремешка (мм от срединной линии внутрь): плоская тесьма в поперечный рубчик."""
    ds = np.abs(np.asarray(ds, float))
    prof = cv._edge_round(cv.STRAP - ds, 0.7)
    rib = np.sqrt(np.abs(np.sin(np.pi * np.asarray(z, float) / RIB)))   # валики вплотную, между ними узкая бороздка
    return 0.05 + 0.40 * prof + 0.08 * np.cos(ds / cv.STRAP * math.pi / 2) + 0.06 * (rib - 0.76) * prof


def strap(fold):
    ss = np.concatenate([np.linspace(-cv.STRAP, -cv.STRAP + 0.8, 6), np.linspace(-cv.STRAP + 1.2, cv.STRAP - 1.2, 15),
                         np.linspace(cv.STRAP - 0.8, cv.STRAP, 6)])
    zz = np.arange(4.0, cv.H - 4.0 + 1e-6, RIB / 6)
    A, Z = np.meshgrid(ss, zz, indexing="ij")
    v, q = cv._patch(fold, cv.S0 + A, Z, -strap_top(A, Z), flip=False)
    return v, q, np.stack([A, Z], -1).reshape(-1, 2)


# ------------------------------------------------------------------ упаковки
@lru_cache(maxsize=1)
def _folds():
    """{упаковка: (плавная часть, складки)} на сетке step мм: ось 0 — от шва вглубь кармана, ось 1 — вдоль шва."""
    z = np.load(Path(__file__).parent / "motion" / "foil_pack.npz")
    st, out = float(z["step"]), {}

    def blur(a, s):
        k = np.arange(-int(3 * s), int(3 * s) + 1)
        w = np.exp(-(k / s) ** 2 / 2)
        w /= w.sum()
        for ax in (0, 1):
            p = np.pad(a, [(len(k) // 2,) * 2 if i == ax else (0, 0) for i in (0, 1)], mode="edge")
            a = np.apply_along_axis(lambda v: np.convolve(v, w, "valid"), ax, p)
        return a
    for k in PACKS:
        h = z[k].astype(float)
        low = blur(h, 3.5 / st)
        out[k] = (low, h - low, creases(h, st))
    return st, out


def creases(h, st: float, top: int = 6):
    """Где складки кармана упираются в шов: по этим местам шов тоже надломлен (кадр владельца). → [мм вдоль шва]"""
    row = h[int(round(1.0 / st))]
    k = max(int(round(2.5 / st)), 1)
    mean = np.convolve(np.pad(row, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    d, got = row - mean, []
    for i in np.argsort(d):
        if d[i] > -0.06 or len(got) >= top:
            break
        if all(abs(i - j) * st > 2.2 for j in got):
            got.append(int(i))
    return [round((i - (len(row) - 1) / 2) * st, 2) for i in sorted(got)]


def _at(f, st, a, z):
    """Поле f в точке (a мм от шва, z мм от середины), билинейно; за краем — крайнее значение."""
    x = np.clip(a / st, 0, f.shape[0] - 1.001)
    y = np.clip(z / st + (f.shape[1] - 1) / 2, 0, f.shape[1] - 1.001)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - i, y - j
    return f[i, j] * (1 - u) * (1 - v) + f[i + 1, j] * u * (1 - v) + f[i, j + 1] * (1 - u) * v + f[i + 1, j + 1] * u * v


def pack_top(key: str, a, z):
    """Верх упаковки (мм от срединной линии внутрь) в a мм от её края у ремешка, z мм от середины."""
    p = PACKS[key]
    st, fl = _folds()
    low, fold, cr = fl[key]
    a, z = np.asarray(a, float), np.asarray(z, float)
    deep = a - p["seam"]                                                # в карман
    hz = p["half"] - p["end"]
    qx, qz = POCKET_R - deep, np.abs(z) - (hz - POCKET_R)
    inside = POCKET_R - np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) - np.minimum(np.maximum(qx, qz), 0)
    # шов: рифление, волна кармана затухает к краю, надломы там, куда приходят складки
    wave = _at(low, st, np.zeros_like(a), z) + 0.6 * _at(fold, st, np.full_like(a, 0.3), z)
    seam = CRIMP_H / 2 * (np.cos(2 * np.pi * a / CRIMP_A) + np.cos(2 * np.pi * z / CRIMP_Z))
    seam = seam + wave * np.clip(a / p["seam"], 0, 1) ** 2
    for c in cr:
        seam = seam - 0.12 * np.exp(-((z - c) / 0.16) ** 2) + 0.05 * np.exp(-((np.abs(z - c) - 0.42) / 0.2) ** 2)
    pocket = 0.16 + 0.42 * _at(low, st, deep, z) + 0.85 * _at(fold, st, deep, z)
    w = cv._smooth(inside / 0.45)
    lift = p["lift"] * np.exp(-a / 2.2) * (1 + 0.35 * np.sin(z / 5.1 + (0.4 if key == "a" else 2.0)))
    u = BASE + lift + seam * (1 - w) + pocket * w
    u = np.maximum(u, strap_top(p["edge"] + a, cv.H / 2 + z) + 0.07)    # рубчик ремешка фольгу не протыкает
    # у края окошка кожа прижимает упаковку, дальше она лежит под подкладкой
    d = window(p["edge"] + a, z)
    cap = cv.HALF - 0.12 + 1.30 * cv._smooth(-d / 5.0)
    k = 0.22
    h = np.clip(0.5 + 0.5 * (cap - u) / k, 0, 1)
    return cap * (1 - h) + u * h - k * h * (1 - h)


def tooth(x):
    """Зубчики отреза: насколько край отступает внутрь, мм."""
    f = np.asarray(x, float) / TOOTH
    return TOOTH_H * np.abs(2 * (f - np.floor(f)) - 1)


def pack(fold, key: str):
    """Упаковка у ремешка: видимая в окошке часть и немного под подкладкой."""
    p = PACKS[key]
    e = 1.3                                                             # полоса, где сетка идёт по зубчикам
    aa = np.concatenate([np.arange(0, p["seam"] + 0.6, 0.128), np.arange(p["seam"] + 0.72, OVAL_S - p["edge"] + 0.9, 0.21)])
    zz = np.arange(-p["half"], p["half"] + 1e-6, CRIMP_Z / 6)
    A, Z = np.meshgrid(aa, zz, indexing="ij")
    if p["saw"]:
        t = np.clip((e - A) / e, 0, 1)
        A = np.where(A < e, e - t * (e - tooth(Z)), A)
    else:
        t = np.clip((np.abs(Z) - (p["half"] - e)) / e, 0, 1)
        Z = np.where(t > 0, np.sign(Z) * (p["half"] - e + t * (e - tooth(A))), Z)
    U_ = pack_top(key, A, Z)
    # подворот по краю вниз: у листа видна толщина, под ним — тень
    A, Z, U_ = (np.concatenate([x[:1], x]) for x in (A, Z, U_))
    U_[0] -= 0.20
    A, Z, U_ = (np.concatenate([x[:, :1], x, x[:, -1:]], 1) for x in (A, Z, U_))
    U_[:, 0] -= 0.20
    U_[:, -1] -= 0.20
    S = cv.S0 + p["side"] * (p["edge"] + A)
    v, q = cv._patch(fold, S, cv.H / 2 + Z, -U_, flip=p["side"] < 0)
    return v, q, np.stack([p["side"] * (p["edge"] + A), Z], -1).reshape(-1, 2)


def packs(fold):
    """Обе упаковки одной сеткой: (точки мм, четырёхугольники, развёртка мм)."""
    vs, qs, ss, n = [], [], [], 0
    for k in PACKS:
        v, q, st = pack(fold, k)
        vs.append(v)
        qs.append(q + n)
        ss.append(st)
        n += len(v)
    return np.concatenate(vs), np.concatenate(qs), np.concatenate(ss)


# ------------------------------------------------------------------ кнопки-магниты
MAG_R = 5.3                                        # на кадрах владельца кнопка около 10.7 мм


def magnet(fold, s_c: float, stud: bool = False):
    """Кнопка-магнит: плоский никелевый диск с насечкой по краю; у одной в середине шпенёк, у другой — гнездо."""
    top = 1.10
    core = [(0.0, top + 0.55), (0.75, top + 0.55), (1.05, top + 0.40), (1.15, top + 0.02), (1.25, top)] if stud else \
        [(0.0, 0.45), (1.10, 0.45), (1.25, top - 0.25), (1.35, top + 0.10), (1.75, top + 0.10), (1.90, top)]
    prof = core + [(2.6, top), (3.4, top), (4.2, top), (MAG_R - 0.45, top), (MAG_R - 0.18, top - 0.08), (MAG_R, top - 0.30), (MAG_R, 0.0)]
    m = 180
    t = np.linspace(0, 2 * math.pi, m, endpoint=False)
    r = np.broadcast_to(np.array([q[0] for q in prof])[:, None], (len(prof), m)).copy()
    h = np.broadcast_to(np.array([q[1] for q in prof])[:, None], r.shape)
    r[-2:] += 0.045 * np.cos(60 * t)                                    # насечка по ободу
    S, Z = s_c + r * np.cos(t), cv.H / 2 + r * np.sin(t)
    x, y, tx, ty = fold.frame(np.array(s_c))                            # диск жёсткий — плоскость в центре
    n = -(cv.HALF - 0.02 + h)
    v = np.stack([x + (S - s_c) * tx + n * ty, y + (S - s_c) * ty - n * tx, Z], -1)
    g = np.arange(r.size).reshape(r.shape)
    q = np.stack([g[:-1], np.roll(g[:-1], -1, 1), np.roll(g[1:], -1, 1), g[1:]], -1).reshape(-1, 4)
    return v.reshape(-1, 3), q, np.stack([S - s_c, Z - cv.H / 2], -1).reshape(-1, 2)


# ------------------------------------------------------------------ материалы (Blender)
def _room(g, normal, scale: float, lo: float, hi: float):
    """Сколько света в той стороне, что отражается в металле, 0…1 (в осях чехла): светлые и тёмные места комнаты."""
    back = g.node("ShaderNodeVectorMath", operation="SCALE")
    g.link(g.node("ShaderNodeNewGeometry").outputs["Incoming"], back.inputs[0])
    back.inputs["Scale"].default_value = -1.0
    ray = g.node("ShaderNodeVectorMath", operation="REFLECT")
    g.link(back.outputs["Vector"], ray.inputs[0])
    g.link(normal, ray.inputs[1])
    own = g.node("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="OBJECT")
    g.link(ray.outputs["Vector"], own.inputs[0])
    return g.ramp(g.noise(own.outputs[0], scale, 1.0, 0.4).outputs["Fac"], lo, hi)


def _between(g, dark, light, k):
    add = g.node("ShaderNodeVectorMath", operation="ADD")
    g.link(g.tint(tuple(a - b for a, b in zip(light, dark)), k), add.inputs[0])
    add.inputs[1].default_value = dark
    return add.outputs["Vector"]


def foil_material(unit: float, name: str = "foil"):
    """Фольга: металл с мелкой атласной зернью и едва заметной мятостью — крупные складки уже в геометрии.

    Блеск металлу даёт контраст того, что в нём отражается, а небо и стены сцен ровные — фольга читалась жёлтым
    пластиком. Поэтому отражение по направлениям неровное (как комната с тёмными и светлыми местами): складки ловят
    то свет, то тень. Направления — в осях чехла: при повороте блики едут по фольге, как на настоящей."""
    from render3d import case_look as cl
    g = cl._G(name)
    st = g.attr("st")
    soft, grain = g.noise(st, 0.62, 2.0, 0.45).outputs["Fac"], g.noise(st, 9.0, 2.0).outputs["Fac"]
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = unit
    g.link(g.math("ADD", g.math("MULTIPLY", soft, 0.10), g.math("MULTIPLY", grain, 0.006)), bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    room = _room(g, bump.outputs["Normal"], 1.55, 0.36, 0.62)
    tone = g.ramp(g.noise(st, 0.22, 2.0).outputs["Fac"], 0.3, 0.7, 0.96, 1.03)
    g.b.inputs["Metallic"].default_value = 1.0
    g.link(_between(g, FOIL_DARK, FOIL, g.math("MULTIPLY", room, tone)), g.b.inputs["Base Color"])
    g.link(g.ramp(g.noise(st, 0.5, 3.0).outputs["Fac"], 0.25, 0.75, 0.17, 0.27), g.b.inputs["Roughness"])
    return g.m


def strap_material(unit: float, rgb, name: str = "strap"):
    """Тесьма: матовая ткань, в бороздках рубчика темнее, поперёк — тонкие нити."""
    from render3d import case_look as cl
    g = cl._G(name)
    st = g.attr("st")
    sep = g.node("ShaderNodeSeparateXYZ")
    g.link(st, sep.inputs[0])
    rib = g.math("ABSOLUTE", g.math("SINE", g.math("MULTIPLY", sep.outputs["Y"], math.pi / RIB)))
    thread = g.math("SINE", g.math("MULTIPLY", sep.outputs["X"], 2 * math.pi / 0.42))
    fuzz = g.noise(st, 4.0, 3.0).outputs["Fac"]
    shade = g.math("MULTIPLY", g.ramp(rib, 0.0, 0.6, 0.68, 1.0), g.ramp(fuzz, 0.3, 0.7, 0.80, 1.12))
    g.link(g.tint(rgb, shade), g.b.inputs["Base Color"])
    g.b.inputs["Roughness"].default_value = 0.86
    g.b.inputs["Specular IOR Level"].default_value = 0.18
    g.b.inputs["Sheen Weight"].default_value = 0.12
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = unit
    g.link(g.math("ADD", g.math("MULTIPLY", thread, 0.012), g.math("MULTIPLY", fuzz, 0.03)), bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


def nickel_material(unit: float, name: str = "nickel"):
    """Кнопка: никель с тонкой круговой обработкой."""
    from render3d import case_look as cl
    g = cl._G(name)
    st = g.attr("st")
    ln = g.node("ShaderNodeVectorMath", operation="LENGTH")
    g.link(st, ln.inputs[0])
    rings = g.math("SINE", g.math("MULTIPLY", ln.outputs["Value"], 2 * math.pi / 0.30))
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.7
    bump.inputs["Distance"].default_value = unit
    g.link(g.math("ADD", g.math("MULTIPLY", rings, 0.0045), g.math("MULTIPLY", g.noise(st, 0.45, 1.0).outputs["Fac"], 0.10)), bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    g.b.inputs["Metallic"].default_value = 1.0
    g.b.inputs["Roughness"].default_value = 0.24
    g.link(_between(g, (0.16, 0.155, 0.15), (0.74, 0.72, 0.69), _room(g, bump.outputs["Normal"], 1.9, 0.36, 0.66)), g.b.inputs["Base Color"])
    return g.m
