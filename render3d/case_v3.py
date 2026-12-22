"""Точный 3D-двойник чехла Plaire (владелец 17.12: «3д модель плохо проработана», «нереалистично»; 22.12: «сделай
что-то ахуенное, внедри новые функции»).

Модель владельца (`*-open-rig.glb`) низкополигональная: плоские створки с картой нормалей — на крупном плане и на
скользящем солнце читается картоном. Двойник построен по её размерам (76 × 80 × 10 мм, радиус угла 7 мм, место
тиснения, окошка и магнитов) и по реальным кадрам владельца, но настоящей геометрией:

* чехол — один лист 148.5 × 80 мм, согнутый по корешку: створка открывается сгибом листа, а не поворотом плоскости;
* «подушка» створок, тонкая кромка за строчкой, канавка строчки, проколы;
* строчка — отдельные стежки нитью; тиснение PLAIRE — рельеф по логотипу владельца;
* внутри — окошко с фольгой, ремешок, диски магнитов (как на реальных кадрах «Holds 2»);
* кожа — зерно в миллиметрах настоящего чехла (одинаковое на любом плане), цвет — по реальным кадрам.

Форма и пропорции не придуманы и не «сгенерированы»: размеры — из файла владельца. Геометрия — numpy (проверяется
тестами без Blender), сцена и материалы — bpy.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

# --- размеры, мм (GLB владельца, см. _autoedit_state: plaire-case-*-open-rig.glb) ---
W, H, T = 76.0, 80.0, 10.0         # закрытый чехол: ширина, высота, толщина
R = 7.0                            # радиус углов свободных краёв
LIP_IN, LIP_OUT = 1.25, 2.9        # кромка: от щели до наружной стороны (по толщине от плоскости стыка)
MID = (LIP_IN + LIP_OUT) / 2       # срединная линия кромки
HALF = (LIP_OUT - LIP_IN) / 2      # половина толщины кромки
PUFF = T / 2 - LIP_OUT             # «подушка» над кромкой
SPINE_FLAT = 0.60                  # у корешка чехол тоньше (реальный кадр: широкий мягкий скат к сгибу)
XC = -W / 2 + T / 2 - 0.885 * SPINE_FLAT * PUFF     # центр сгиба: корешок выступает ровно до W/2
STRAIGHT = W / 2 - XC              # прямая часть створки
L = 2 * STRAIGHT + math.pi * MID   # длина листа в развёртке
S0 = L / 2                         # корешок
STITCH_D = 2.1                     # строчка от края
STITCH_PITCH, STITCH_LEN, STITCH_R = 2.75, 1.95, 0.225
LOGO_X, LOGO_Z, LOGO_W = 16.0, 12.2, 26.0        # тиснение: центр и ширина (якорь anchor_logo в GLB)
LOGO_DEPTH = 0.34
MAG_X, MAG_R, MAG_T = 18.0, 4.7, 1.15
WIN_S, WIN_Z = 19.0, 32.4          # полуоси окошка в развёртке
STRAP = 8.6                        # полуширина ремешка
EDGE = 0.55                        # до этой глубины от края — краска уреза


# ------------------------------------------------------------------ развёртка и сгиб
def outline_dist(s, z):
    """Расстояние до края листа (скруглённый прямоугольник L × H), мм; внутри — плюс."""
    s, z = np.asarray(s, float), np.asarray(z, float)
    qx = np.abs(s - L / 2) - (L / 2 - R)
    qz = np.abs(z - H / 2) - (H / 2 - R)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - R
    return -out


class Fold:
    """Сгиб листа по корешку: точка листа (s, z, n) → (x, y, z); open_deg — угол раскрытия (0 — закрыт)."""

    def __init__(self, open_deg: float = 0.0, width: float = 7.6):
        self.bend = math.pi - math.radians(open_deg)
        s = np.linspace(0.0, L, 2401)
        k = np.exp(-(np.abs(s - S0) / (width / 2)) ** 4)                # гладкий сгиб: без излома на входе в корешок
        k = k / np.trapezoid(k, s)
        ang = math.pi + self.bend * np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2 * np.diff(s))])
        tx, ty = np.cos(ang), np.sin(ang)
        x = np.concatenate([[0], np.cumsum((tx[1:] + tx[:-1]) / 2 * np.diff(s))])
        y = np.concatenate([[0], np.cumsum((ty[1:] + ty[:-1]) / 2 * np.diff(s))])
        self.s, self.ang = s, ang
        self.x = x + W / 2                                              # нижняя створка неподвижна: край x = +38
        self.y = y + MID

    def frame(self, s):
        s = np.asarray(s, float)
        a = np.interp(s, self.s, self.ang)
        return (np.interp(s, self.s, self.x), np.interp(s, self.s, self.y), np.cos(a), np.sin(a))

    def point(self, s, z, n):
        """n > 0 — наружу."""
        x, y, tx, ty = self.frame(s)
        n = np.asarray(n, float)
        return np.stack(np.broadcast_arrays(x + n * ty, y - n * tx, np.asarray(z, float)), -1)


def _fit_width() -> float:
    """Ширина сгиба, при которой закрытые створки параллельны на расстоянии 2·MID."""
    lo, hi = 3.0, 20.0
    for _ in range(40):
        m = (lo + hi) / 2
        f = Fold(0.0, m)
        gap = float(f.y[0] - f.y[-1])
        lo, hi = (m, hi) if gap < 2 * MID else (lo, m)
    return (lo + hi) / 2


BEND_W = _fit_width()


# ------------------------------------------------------------------ рельеф
def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def logo_field(png: Path | None, res: float = 0.05):
    """Тиснение: (поле 0–1, мм на пиксель); png — логотип владельца с прозрачным фоном."""
    if png is None or not Path(png).exists():
        return None
    from PIL import Image, ImageFilter
    im = Image.open(png).convert("RGBA").split()[-1]
    im = im.crop(im.getbbox())
    w = int(round(LOGO_W / res))
    h = int(round(w * im.size[1] / im.size[0]))
    pad = int(round(0.6 / res))
    big = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    big.paste(im.resize((w, h), Image.LANCZOS), (pad, pad))
    a = np.asarray(big.filter(ImageFilter.GaussianBlur(0.10 / res)), float) / 255.0
    return a, res


def _logo_at(s, z, logo):
    if logo is None:
        return np.zeros(np.broadcast(s, z).shape)
    a, res = logo
    h, w = a.shape
    u = (s - (L - (W / 2 - LOGO_X))) / res + (w - 1) / 2                # +s на лицевой створке = +x
    v = (h - 1) / 2 - (z - LOGO_Z) / res
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - iu, v - iv
    ok = (iu >= 0) & (iv >= 0) & (iu < w - 1) & (iv < h - 1)
    iu, iv = np.clip(iu, 0, w - 2), np.clip(iv, 0, h - 2)
    val = (a[iv, iu] * (1 - fu) * (1 - fv) + a[iv, iu + 1] * fu * (1 - fv)
           + a[iv + 1, iu] * (1 - fu) * fv + a[iv + 1, iu + 1] * fu * fv)
    return np.where(ok, val, 0.0)


def _edge_round(d, e=0.85):
    return np.sqrt(np.clip(1 - (1 - np.clip(d / e, 0, 1)) ** 2, 0, 1))


def _soft_noise(s, z, seed=3):
    """Мягкие неровности кожи ±1 (несколько плоских волн) — створка не идеально ровная."""
    rng = np.random.default_rng(seed)
    v = np.zeros(np.broadcast(s, z).shape)
    for _ in range(9):
        k = rng.uniform(0.05, 0.24)
        a, p = rng.uniform(0, math.pi), rng.uniform(0, 2 * math.pi)
        v = v + np.sin(k * (s * math.cos(a) + z * math.sin(a)) + p) / 3.0
    return v


def outer_height(s, z, logo=None, d=None):
    d = outline_dist(s, z) if d is None else d
    puff = PUFF * (1 - np.exp(-np.maximum(d - STITCH_D - 0.2, 0) / 5.2)) * _smooth((d - STITCH_D) / 2.2)
    puff = puff * (1 - SPINE_FLAT * np.exp(-((np.asarray(s) - S0) / 13.0) ** 2))      # к корешку створка спадает
    groove = 0.20 * np.exp(-((d - STITCH_D) / 0.55) ** 2)
    lip = HALF * _edge_round(d)
    wob = 0.13 * _soft_noise(s, z) * _smooth((d - 3.0) / 9.0)
    return lip + puff + wob - groove - LOGO_DEPTH * _logo_at(s, z, logo)


def inner_height(s, z, d=None, window=True):
    """Внутренняя сторона (отрицательная n); окошко — утоплено до наружного слоя."""
    d = outline_dist(s, z) if d is None else d
    lip = HALF * _edge_round(d)
    groove = 0.16 * np.exp(-((d - STITCH_D) / 0.55) ** 2)
    v = -(lip - groove)
    if window:
        r = np.sqrt(((np.asarray(s) - S0) / WIN_S) ** 2 + ((np.asarray(z) - H / 2) / WIN_Z) ** 2)
        v = v + 1.35 * (1 - _smooth((r - 0.985) / 0.03))
    return v


def _lines(a, b, dense=(), base=0.9, fine=0.22, edge=4.0):
    """Координаты сетки от a до b: у краёв густо (скругление, строчка), dense — [(от, до, шаг)]."""
    e = 0.85
    near = [e * (1 - math.cos(t)) for t in np.linspace(0, math.pi / 2, 9)]
    pts = [a + x for x in near] + [b - x for x in near]
    pts += list(np.arange(a + e + fine, a + edge, fine)) + list(np.arange(b - e - fine, b - edge, -fine))
    pts += list(np.arange(a + edge, b - edge, base))
    for u, v, st in dense:
        pts = [p for p in pts if not u < p < v] + list(np.arange(u, v + st / 2, st))
    pts = sorted(pts)
    out = [pts[0]]
    for p in pts[1:]:
        if p - out[-1] > 0.012:
            out.append(p)
    out[-1] = b
    return np.array(out)


def sheet(logo=None, detail: float = 1.0, window: bool = True):
    """Лист в развёртке: (s, z, n наружу, n внутрь, d) на сетке + индексы. Углы скруглены сжатием линий сетки."""
    lx = L - (W / 2 - LOGO_X)
    dense_s = [(lx - LOGO_W / 2 - 0.7, lx + LOGO_W / 2 + 0.7, 0.16 / detail)] if logo is not None else []
    dense_z = [(LOGO_Z - 4.0, LOGO_Z + 4.0, 0.16 / detail)] if logo is not None else []
    dense_s.append((S0 - 7.0, S0 + 7.0, 0.45 / detail))
    s1 = _lines(0.0, L, dense_s, base=0.9 / detail)
    z1 = _lines(0.0, H, dense_z, base=0.9 / detail)
    S, Z = np.meshgrid(s1, z1, indexing="ij")
    # скругление углов: у верхнего и нижнего края линии s сжаты к [smin(z), R]
    dz = np.minimum(Z, H - Z)
    smin = np.where(dz < R, R - np.sqrt(np.clip(R ** 2 - (R - np.minimum(dz, R)) ** 2, 0, None)), 0.0)
    left = S < R
    right = S > L - R
    S = np.where(left, smin + S / R * (R - smin), S)
    S = np.where(right, L - (smin + (L - S) / R * (R - smin)), S)
    d = np.maximum(outline_dist(S, Z), 0.0)
    no = outer_height(S, Z, logo, d)
    ni = inner_height(S, Z, d, window)
    return S, Z, no, ni, d


def shell(fold: Fold, grid):
    """Замкнутая оболочка: наружная и внутренняя сетки с общим краем. → verts (мм), quads, st (развёртка, мм), mat
    (0 — кожа, 1 — урез, 2 — внутренняя сторона)."""
    S, Z, no, ni, d = grid
    a, b = S.shape
    po = fold.point(S, Z, no).reshape(-1, 3)
    pi_ = fold.point(S, Z, ni).reshape(-1, 3)
    idx = np.arange(a * b).reshape(a, b)
    edge = np.zeros((a, b), bool)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    remap = np.where(edge.ravel(), idx.ravel(), -1)
    inner_ids = np.arange(a * b)
    keep = ~edge.ravel()
    new = np.full(a * b, -1)
    new[keep] = a * b + np.arange(keep.sum())
    inner_ids = np.where(keep, new, remap)
    verts = np.concatenate([po, pi_[keep]])
    st = np.concatenate([np.stack([S, Z], -1).reshape(-1, 2), np.stack([S, Z], -1).reshape(-1, 2)[keep]])
    ii = inner_ids.reshape(a, b)

    def quads(g, flip):
        q = np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], -1).reshape(-1, 4)
        return q[:, ::-1] if flip else q
    q0, q1 = quads(idx, True), quads(ii, False)
    dc = (d[:-1, :-1] + d[1:, :-1] + d[1:, 1:] + d[:-1, 1:]).reshape(-1) / 4
    m0 = np.where(dc < EDGE, 1, 0)
    m1 = np.where(dc < EDGE, 1, 2)
    return verts, np.concatenate([q0, q1]), st, np.concatenate([m0, m1])


# ------------------------------------------------------------------ стежки
def stitch_path(inset=STITCH_D, step=0.05):
    """Линия строчки в развёртке: (s, z, угол касательной) с шагом step мм, замкнутая."""
    r = R - inset
    w, h = L - 2 * inset, H - 2 * inset
    segs = []

    def line(p, q):
        n = max(int(np.hypot(q[0] - p[0], q[1] - p[1]) / step), 1)
        t = np.arange(n) / n
        return np.stack([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t], -1)

    def arc(cx, cz, a0):
        n = max(int(r * math.pi / 2 / step), 1)
        t = a0 + np.arange(n) / n * math.pi / 2
        return np.stack([cx + r * np.cos(t), cz + r * np.sin(t)], -1)
    x0, x1, z0, z1 = inset, inset + w, inset, inset + h
    segs += [line((x0 + r, z0), (x1 - r, z0)), arc(x1 - r, z0 + r, -math.pi / 2),
             line((x1, z0 + r), (x1, z1 - r)), arc(x1 - r, z1 - r, 0),
             line((x1 - r, z1), (x0 + r, z1)), arc(x0 + r, z1 - r, math.pi / 2),
             line((x0, z1 - r), (x0, z0 + r)), arc(x0 + r, z0 + r, math.pi)]
    p = np.concatenate(segs)
    q = np.roll(p, -1, 0)
    return p[:, 0], p[:, 1], np.arctan2(q[:, 1] - p[:, 1], q[:, 0] - p[:, 0])


def stitches(fold: Fold, side: int = 1, seed: int = 5, logo=None):
    """Стежки нитью: капсулы вдоль строчки, концы уходят в проколы. side = 1 — наружная сторона, −1 — внутренняя."""
    s, z, a = stitch_path()
    n = max(int(round(len(s) * 0.05 / STITCH_PITCH)), 1)
    rng = np.random.default_rng(seed)
    U, V = 9, 8
    u = np.linspace(-1, 1, U)
    ang = np.linspace(0, 2 * math.pi, V, endpoint=False)
    vs, qs = [], []
    for k in range(n):
        i = int((k + 0.5) / n * len(s)) % len(s)
        yaw = a[i] + math.radians(rng.normal(7.0, 1.5))
        ln = STITCH_LEN * rng.uniform(0.95, 1.04) / 2
        rad = STITCH_R * np.sqrt(np.clip(1 - np.abs(u) ** 3.5, 0, 1)) * rng.uniform(0.94, 1.06)
        lift = 0.17 - 0.42 * np.abs(u) ** 3                    # середина над канавкой, концы — в проколах
        al = u * ln
        across = rad[:, None] * np.cos(ang)[None]
        up = lift[:, None] + rad[:, None] * 0.8 * np.sin(ang)[None]
        ps = s[i] + al[:, None] * math.cos(yaw) - across * math.sin(yaw)
        pz = z[i] + al[:, None] * math.sin(yaw) + across * math.cos(yaw)
        d0 = np.full(ps.shape, STITCH_D)
        base = outer_height(ps, pz, None, d0) if side > 0 else -inner_height(ps, pz, d0, False)
        base = base * 0 + (HALF - 0.18)
        pts = fold.point(ps, pz, side * (base + up)).reshape(-1, 3)
        off = len(vs) * U * V
        vs.append(pts)
        g = np.arange(U * V).reshape(U, V) + off
        q = np.stack([g[:-1], np.roll(g[:-1], -1, 1), np.roll(g[1:], -1, 1), g[1:]], -1).reshape(-1, 4)
        qs.append(q if side > 0 else q[:, ::-1])
    return np.concatenate(vs), np.concatenate(qs)


# ------------------------------------------------------------------ внутри: ремешок, фольга, магниты
def strap(fold: Fold):
    """Ремешок вдоль сгиба: лежит в окошке ниже кожи (реальный кадр), концы уходят под неё."""
    ss = np.linspace(-STRAP, STRAP, 23)
    zz = np.linspace(4.0, H - 4.0, 90)
    A, Z = np.meshgrid(S0 + ss, zz, indexing="ij")
    prof = _edge_round(STRAP - np.abs(A - S0), 0.7)
    n = -(0.05 + 0.42 * prof + 0.10 * np.cos((A - S0) / STRAP * math.pi / 2))
    return _patch(fold, A, Z, n, flip=False)


def foil(fold: Fold):
    """Золотая фольга двух упаковок под ремешком: оттиск кольца и мягкие заломы."""
    ss = np.linspace(-WIN_S - 0.6, WIN_S + 0.6, 120)
    zz = np.linspace(H / 2 - WIN_Z - 0.6, H / 2 + WIN_Z + 0.6, 200)
    A, Z = np.meshgrid(S0 + ss, zz, indexing="ij")
    r = np.hypot(A - S0, (Z - H / 2) * 0.78)
    ring = 0.22 * np.exp(-((r - 13.6) / 1.5) ** 2) + 0.10 * np.exp(-((r - 18.0) / 1.0) ** 2)
    rng = np.random.default_rng(8)
    wr = np.zeros_like(A)
    for _ in range(12):
        t, p, k = rng.uniform(0, math.pi), rng.uniform(0, 6.3), rng.uniform(0.18, 0.7)
        wr = wr + np.sin(k * (A * math.cos(t) + Z * math.sin(t)) + p) * 0.022
    n = 0.34 - ring - wr
    return _patch(fold, A, Z, n, flip=False)


def rim(fold: Fold, rad: float = 0.5):
    """Срез кожи по краю окошка — тонкий скруглённый кант."""
    m, k = 220, 10
    t = np.linspace(0, 2 * math.pi, m, endpoint=False)
    a = np.linspace(0, 2 * math.pi, k, endpoint=False)
    cs, cz = np.cos(t), np.sin(t)
    nx, nz = cs / WIN_S, cz / WIN_Z
    ln = np.hypot(nx, nz)
    nx, nz = nx / ln, nz / ln
    off = rad * np.cos(a)
    A = S0 + (WIN_S * cs)[:, None] + nx[:, None] * off[None]
    Z = H / 2 + (WIN_Z * cz)[:, None] + nz[:, None] * off[None]
    n = np.broadcast_to(-(HALF - rad + 0.10) - rad * np.sin(a)[None], A.shape)
    g = np.arange(m * k).reshape(m, k)
    g2 = np.roll(g, -1, 0)
    q = np.stack([g, np.roll(g, -1, 1), np.roll(g2, -1, 1), g2], -1).reshape(-1, 4)
    return fold.point(A, Z, n).reshape(-1, 3), q


def _patch(fold, S, Z, n, flip):
    v = fold.point(S, Z, n)
    a, b = S.shape
    g = np.arange(a * b).reshape(a, b)
    q = np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], -1).reshape(-1, 4)
    return v.reshape(-1, 3), (q[:, ::-1] if flip else q)


def magnet(fold: Fold, s_c: float):
    """Диск кнопки-магнита: фаска, поле, отверстие в центре."""
    prof = [(0.0, 0.55), (1.15, 0.55), (1.3, 0.75), (1.3, MAG_T - 0.08), (1.42, MAG_T), (3.7, MAG_T),
            (4.2, MAG_T - 0.06), (4.55, MAG_T - 0.3), (MAG_R, MAG_T - 0.7), (MAG_R, 0.0)]
    m = 64
    t = np.linspace(0, 2 * math.pi, m, endpoint=False)
    r = np.array([p[0] for p in prof])[:, None]
    h = np.array([p[1] for p in prof])[:, None]
    S = s_c + r * np.cos(t)[None]
    Z = H / 2 + r * np.sin(t)[None]
    x, y, tx, ty = fold.frame(np.array(s_c))                            # диск жёсткий — плоскость в центре
    n = -(HALF - 0.02 + np.broadcast_to(h, S.shape))
    v = np.stack([x + (S - s_c) * tx + n * ty, y + (S - s_c) * ty - n * tx, Z], -1)
    a = len(prof)
    g = np.arange(a * m).reshape(a, m)
    q = np.stack([g[:-1], np.roll(g[:-1], -1, 1), np.roll(g[1:], -1, 1), g[1:]], -1).reshape(-1, 4)
    return v.reshape(-1, 3), q


def parts(open_deg: float = 0.0, logo=None, detail: float = 1.0, inside: bool = True) -> dict:
    """Все сетки чехла в мм (x — ширина, y — толщина, лицо к −y, z — высота). inside=False — закрытый, без нутра."""
    f = Fold(open_deg, BEND_W)
    grid = sheet(logo, detail, window=inside)
    out = {"shell": shell(f, grid), "thread": stitches(f, 1)}
    if inside:
        out["thread_in"] = stitches(f, -1, seed=6)
        out["strap"] = strap(f)
        out["foil"] = foil(f)
        out["rim"] = rim(f)
        for i, s_c in enumerate((W / 2 - MAG_X, L - (W / 2 - MAG_X))):
            out[f"magnet{i}"] = magnet(f, s_c)
    return out
