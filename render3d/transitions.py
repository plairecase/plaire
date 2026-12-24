"""3D-переходы: чехол-двойник поверх живой съёмки на склейке двух настоящих планов (клипы без фона, tr_*).

Владелец 22.12: «Я хочу чтобы 3д видео были вместе с моими роликами а также были иногда переходы с 3д моделью и SFX»,
«И чтобы было разнообразие 3д роликов с 3д переходами!». До этого переход был один — пролёт cut_float.

Экран — плоскость y = 0 перед неподвижной камерой, чехол — в натуральном для ролика размере (≈ 62 % ширины кадра,
владелец 19.12: «чтобы чехол был полного размера при переходе»). Кадр CUT[…] — первый кадр нового плана: у «карт» и
«створок» в этот миг чехлы закрывают кадр целиком, у остальных план под чехлом меняет рывок или удар (WORLD).
Движение — функция времени от склейки: влетает быстро, у центра почти останавливается (логотип успеваешь
прочесть) и улетает; вес, смаз и собственные тени — настоящие. Звук каждого перехода — из того же движения
(sound() → audio/scene_sound).

python -m render3d.transitions --shot tr_cards --color cognac --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from render3d import motion_bake as mb, motion_kit as kit
from render3d.motion_kit import CM, FPS

# id: (описание, кадров при 30 к/с, вид)
SHOTS = {
    "tr_hover": ("чехол влетает с оборотом, зависает в центре, пока мир проносится за ним, и улетает", 31, "alpha"),
    "tr_slam": ("чехол плашмя падает на кадр — на ударе план меняется — и соскальзывает вниз", 25, "alpha"),
    "tr_cards": ("чехлы пролетают волной, как брошенные карты, и на миг закрывают весь кадр", 35, "alpha"),
    "tr_doors": ("кадр закрывается, как чехол: две створки из чехлов захлопываются со щелчком магнита и уходят от нас", 22, "alpha"),
    "tr_open": ("чехол влетает, раскрывается к зрителю и захлопывается на лету", 36, "alpha"),
    "tr_fly": ("чехол проносится через кадр с креном, у склейки — ближе всего к нам", 19, "alpha"),
}
CUT = {"tr_hover": 16, "tr_slam": 8, "tr_cards": 18, "tr_doors": 8, "tr_open": 18, "tr_fly": 10}
# что делает съёмка под чехлом: whip — рывок за ним, impact — удар меняет план, cover — кадр закрыт, склейки не видно
WORLD = {"tr_hover": "whip", "tr_slam": "impact", "tr_cards": "cover", "tr_doors": "cover", "tr_open": "whip", "tr_fly": "whip"}
OPENING, SHADOW = ("tr_open",), ("tr_slam",)                       # видно, что внутри; тень чехла ложится на съёмку
LENS, DIST = 85.0, 51.5                                            # мм и см: кадр у экрана — 12,3 × 21,8 см
HALF_H = 18.0 / LENS * DIST
HALF_W = HALF_H * 9 / 16
SIDE = {"cognac": 1, "black": -1}                                  # коньячный летит справа налево, чёрный — слева направо
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
# тон кожи под этот свет: как у настоящих чехлов рядом в ролике
TONE = {"cognac": {"hue": 1, "sat": 1.0, "value": 1.15, "shine": 0.5}, "black": {"sat": 0.3, "value": 1.6, "shine": 0.6}}


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def _q(*turns) -> np.ndarray:
    """Повороты по порядку: сначала последний. turns — (ось, °)."""
    q = np.array([1.0, 0, 0, 0])
    for a, deg in turns:
        q = mb.mul(q, mb.axis(a, deg))
    return q


def clock(shot: str) -> np.ndarray:
    """Секунды от склейки на кадры клипа 0…n+1 (крайние — для смаза)."""
    return (np.arange(SHOTS[shot][1] + 2) - CUT[shot]) / FPS


# ------------------------------------------------------------------ движение: (середина чехла см, поворот) в секунду t
def _hover(t: float, d: int):
    """Скорость гаснет к центру и снова растёт: у склейки чехол почти висит лицом к зрителю."""
    at = (-d * (5.0 * t + 66.0 * t ** 3), 1.6 - 5.4 * math.exp(-(t / 0.24) ** 2), 0.5 - 9.0 * t * t)
    return at, _q((Y, d * (5.0 + 34.0 * t)), (X, 6.0 + 26.0 * t), (Z, -d * (9.0 + 20.0 * t + 1750.0 * t ** 3)))


SLAP = 0.034                                                       # верхнее ребро касается раньше, чехол шлёпает плашмя


def _slam(t: float, d: int):
    """Бросок на стол, если смотреть сверху: падает с 20 см, задевает верхним ребром, шлёпает плашмя, чуть
    подпрыгивает; через 0,2 с съезжает вниз всё быстрее."""
    turn = d * -5.0
    if t < 0:
        h = max(198.0 * -t - 490.5 * t * t, 0.0) if t > -0.2 else 20.0 + 60.0 * (-t - 0.2)
        nose = 5.0 * min(-t / SLAP, 1.0) + 210.0 * max(-t - SLAP, 0.0)   # ° до плашмя: носом (верхом) вниз
        lift = max(h - 3.4, 0.0) + 4.0 * math.sin(math.radians(min(nose, 5.0)))
        return (d * 9.0 * -t, -lift, 58.0 * -t), _q((Y, turn - d * 46.0 * -t), (X, nose))
    hop = 0.32 * max(math.sin(math.pi * t / 0.075), 0.0) if t < 0.075 else 0.0
    go = max(t - 0.20, 0.0)
    return (-d * 5.0 * go * go, -hop, -128.0 * go * go), _q((Y, turn + d * 60.0 * go * go), (X, -1.6 * hop / 0.32))


def _through(t: float, reach: float, span: float, soft: float) -> float:
    """Пролёт с остановкой у нуля: −reach в −span, 0 в 0, reach в span; soft — доля ровного хода."""
    u = t / span
    return reach * (soft * u + (1 - soft) * u ** 3)


# (место в закрытом кадре x, z в долях экрана; глубина, см; поворот, °; задержка, с; главный цвет?)
def _deck() -> list[tuple]:
    r = np.random.default_rng(22)
    homes = [(x, z) for z in (-7.3, 0.0, 7.3) for x in (-3.55, 3.55)]
    homes += [(x, z) for z in (-10.6, -3.65, 3.65, 10.6) for x in (0.0,)] + [(x, z) for z in (-3.65, 3.65) for x in (-6.4, 6.4)]
    homes += [(-3.4, -9.6), (3.4, 9.6), (3.4, -9.6), (-3.4, 9.6)]
    homes += [(3.3, 4.1), (-3.5, 3.9), (3.7, -4.1), (-3.5, -4.0)]      # за стыками рядов: просветов между чехлами нет
    got = []
    for k, (x, z) in enumerate(homes):
        front = k < 6
        deep = (0.0 if front else 7.4) + 1.15 * (k if front else k - 6)
        late = 0.0125 * (0.55 * x + 0.85 * z) * (-1)               # волна снизу слева вверх направо
        got.append((x + r.normal(0, 0.12), z + r.normal(0, 0.12), deep, r.uniform(-5.0, 5.0), late, k % 2 == 0 if front else k % 3 != 0))
    return got


def _cards(t: float, d: int):
    out = []
    for x, z, deep, turn, late, _ in _deck():
        u = t - late
        far = (DIST + deep) / DIST                                 # дальние — ровно на своих местах экрана
        s = _through(u, 27.0, 0.46, 0.10)
        at = (d * (x * far - 0.62 * s), deep - 2.0, z * far + 0.86 * s)
        out.append((at, _q((Y, d * (turn + 330.0 * u ** 3 * 4)), (X, 60.0 * u), (Z, d * 48.0 * u))))
    return out


def _wall(side: int = 1) -> list[tuple]:
    """Створка: три чехла и подложка за ними; у правой и левой подложка на разной глубине и заходит за середину —
    щели между створками нет. (x, z, глубина, °, запаздывание ряда, главный цвет)."""
    deep = 1.35 if side > 0 else 2.7
    return [(3.72, 7.75, 0.0, 0.7, 0.0, True), (3.72, 0.0, 0.0, -0.6, 0.022, False), (3.72, -7.75, 0.0, 0.5, 0.045, True),
            (3.25, 11.5, deep, 0.0, 0.0, False), (3.25, 3.9, deep, 0.0, 0.011, True), (3.25, -3.9, deep, 0.0, 0.034, False),
            (3.25, -11.5, deep, 0.0, 0.045, True)]


HINGE = 7.9                                                        # см от середины: петли створок — за краем кадра
CLOSE, HOLD, AWAY = 0.36, 0.10, 0.40                               # с: захлопываются, стоят, распахиваются от нас


def _swing(t: float) -> float:
    """Угол створки: летит на зрителя и захлопывается с разгоном, как чехол на магните; короткая пауза — и дальше в ту
    же сторону, от нас."""
    if t < 0:
        return 104.0 * (1.0 - max(1.0 + t / CLOSE, 0.0) ** 2.2)
    if t < HOLD:
        return 0.9 * max(math.sin(math.pi * t / 0.045), 0.0) if t < 0.045 else 0.0
    u = (t - HOLD) / AWAY
    return -104.0 * (0.06 * u + 0.94 * u ** 2.0)


LAST = 0.045                                                       # с: последний ряд закрылся — кадр закрыт целиком


def _doors(t: float, d: int):
    out = []
    for s in (1, -1):
        for x, z, deep, turn, late, _ in _wall(s):
            a = _swing(t + LAST - late if t + LAST - late < HOLD else max(t + LAST - 0.5 * late, HOLD))
            far, r = (DIST + deep) / DIST, math.radians(a)
            arm, back = HINGE - x * far, deep                      # от петли до середины чехла; створка плоская
            wide = 3.2 * (max(a, 0.0) / 104.0) ** 2                # распахнутая створка целиком за краем кадра
            out.append(((s * (HINGE + wide - arm * math.cos(r) - back * math.sin(r)), back * math.cos(r) - arm * math.sin(r), z * far),
                        _q((Z, s * a), (Y, s * turn))))
    return out


FLAP_OPEN, FLAP_SHUT = -0.36, 0.36                                 # с: створка пошла; магнит щёлкнул


def _wing(t: float) -> float:
    """Угол створки: распахивается взмахом, держится, захлопывается с разгоном."""
    if t < FLAP_OPEN or t >= FLAP_SHUT:
        return 0.0
    if t < 0.10:
        return 158.0 * (1.0 - math.exp(-(t - FLAP_OPEN) / 0.105)) * min((t - FLAP_OPEN) / 0.05, 1.0)
    u = (t - 0.10) / (FLAP_SHUT - 0.10)
    return 156.0 * (1.0 - u ** 2.4)


def _fly(t: float, d: int):
    """Раскрытый чехол вдвое шире: в середине пути он дальше от камеры, и раскрытая пара — по центру кадра."""
    wide = _wing(t) / 158.0
    s = _through(t - 0.02, 22.0, 0.66, 0.16)
    at = (-0.55 * s * d + 3.55 * wide, 4.0 + 14.5 * math.exp(-(t / 0.36) ** 4), 0.90 * s + 0.4)
    return at, _q((Y, d * 7.0 * math.cos(3.0 * t) - 30.0 * d * t ** 3), (X, 9.0 - 40.0 * t ** 3 - 6.0 * wide), (Z, -14.0 * wide - 260.0 * d * t ** 3))


def _pass(t: float, d: int):
    """Прежний пролёт cut_float (владелец 19.12: «Пролёт нравится, оставляй») — той же кожей и светом, что остальные виды:
    лицом к нам через кадр, с креном по ходу; у склейки ближе всего и чуть медленнее — успеваешь прочесть PLAIRE. Чехол
    чуть смотрит на лампу (вверх и влево), поэтому блик за время пролёта пробегает по коже."""
    near = math.exp(-(t / 0.17) ** 2)
    at = (-d * _through(t, 12.2, 0.30, 0.22), 5.0 * (1.0 - near), 0.9 - 14.0 * t * t)
    return at, _q((Y, d * 28.0 * t), (X, -4.0), (Z, -5.0 - d * 12.0 * t))


MOVE = {"tr_hover": _hover, "tr_slam": _slam, "tr_cards": _cards, "tr_doors": _doors, "tr_open": _fly, "tr_fly": _pass}


def poses(shot: str, color: str) -> dict:
    """mid[кадр, чехол] — середина, см; quat; flap — угол створки; colors — цвет каждого."""
    t, d = clock(shot), SIDE[color]
    rows = [MOVE[shot](float(x), d) for x in t]
    many = isinstance(rows[0], list)
    rows = rows if many else [[r] for r in rows]
    other = "black" if color == "cognac" else "cognac"
    plan = {"tr_cards": _deck(), "tr_doors": _wall(1) + _wall(-1)}.get(shot)
    return {"mid": np.array([[p for p, _ in r] for r in rows], float), "quat": np.array([[q for _, q in r] for r in rows]),
            "flap": np.array([_wing(float(x)) for x in t]) if shot == "tr_open" else None,
            "colors": [color if p[-1] else other for p in plan] if plan else [color]}


def open_angles(shot: str, frames: int) -> list[float]:
    return [_wing(float(x)) for x in clock(shot)[1:frames + 1]] if shot == "tr_open" else [0.0] * frames


# ------------------------------------------------------------------ экран
def project(xyz) -> np.ndarray:
    """Точки сцены, см → доли кадра (0, 0 — левый верх)."""
    p = np.asarray(xyz, float)
    k = DIST / (p[..., 1] + DIST)
    return np.stack([0.5 + p[..., 0] * k / (2 * HALF_W), 0.5 - p[..., 2] * k / (2 * HALF_H)], -1)


def corners(mid, quat, inset: float = 0.0) -> np.ndarray:
    """Углы лица чехла (…, 4, 3), см; inset — на сколько см отступить внутрь (скругление углов)."""
    w, h = 3.8 - inset, 4.0 - inset
    c = np.array([(-w, -0.5, -h), (w, -0.5, -h), (w, -0.5, h), (-w, -0.5, h)])
    return np.asarray(mid)[..., None, :] + mb.spin(np.asarray(quat)[..., None, :], c)


def cover(shot: str, color: str, frame: int, w: int = 216) -> np.ndarray:
    """Где кадр закрыт чехлами: маска h × w (углы скруглены — считаются открытыми)."""
    import cv2
    p = poses(shot, color)
    h = w * 16 // 9
    m = np.zeros((h, w), np.uint8)
    for a, q in zip(p["mid"][frame], p["quat"][frame]):
        for dx, dz in ((0.0, 0.35), (0.35, 0.0)):                  # крест вместо прямоугольника: без угловых скруглений
            c = corners(a, q)
            mid = c.mean(0)
            u, v = (c[1] - c[0]) / np.linalg.norm(c[1] - c[0]), (c[3] - c[0]) / np.linalg.norm(c[3] - c[0])
            s = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)
            pts = mid + s[:, :1] * (3.8 - dx) * u + s[:, 1:] * (4.0 - dz) * v
            cv2.fillConvexPoly(m, np.round(project(pts) * (w, h)).astype(np.int32), 1)
    return m > 0


# ------------------------------------------------------------------ звук
def sound(shot: str, color: str = "cognac") -> dict:
    """Из чего складывается звук перехода, секунды — от начала клипа: taps — удары кожи (с, сила 0…1, панорама, тон),
    clicks — щелчки магнита, air — скорость полёта по кадрам (вжух), accent — главный миг (встаёт на бит)."""
    p, t0 = poses(shot, color), CUT[shot] / FPS
    v = np.linalg.norm(np.diff(p["mid"][:, :, (0, 2)], axis=0), axis=2)
    seen = np.abs(p["mid"][1:, :, 0]) < HALF_W + 4.5
    air = np.where(seen & (np.abs(p["mid"][1:, :, 2]) < HALF_H + 4.5), v, 0.0).max(1)
    taps, clicks = [], []
    if shot == "tr_slam":
        taps = [(t0 - SLAP, 0.34, 0.0, 1.05), (t0, 1.0, 0.0, 0.62), (t0 + 0.075, 0.20, 0.0, 0.80)]
    elif shot == "tr_cards":
        k = [(t0 + late, x) for x, _, _, _, late, _ in sorted(_deck(), key=lambda c: c[4])]
        taps = [(t, 0.30 + 0.16 * (i % 3), SIDE[color] * x / 8.0, 0.88 + 0.035 * (i % 5)) for i, (t, x) in enumerate(k)]
    elif shot == "tr_doors":
        clicks = [t0]
        taps = [(t0 - LAST + late, 0.55 + 7.0 * late, s * 0.4, 0.86 - 4.0 * late) for _, _, deep, _, late, _ in _wall()
                if deep == 0.0 for s in (1, -1)]
    elif shot == "tr_open":
        clicks = [t0 + FLAP_SHUT]
        taps = [(t0 + FLAP_OPEN + 0.13, 0.24, 0.0, 0.95), (t0 + FLAP_SHUT, 0.55, 0.0, 0.78)]
    return {"taps": sorted(taps), "clicks": clicks, "air": air / air.max(), "accent": t0 if not clicks else clicks[0]}


# ------------------------------------------------------------------ сцена
def source_key(shot: str) -> str:
    """Что решает вид клипа: сами позы (кадр за кадром), кадр склейки, свет и камера. Правка другого перехода или
    звука этот не перерисовывает."""
    import ast
    import hashlib
    here = Path(__file__).resolve().parent
    src = Path(__file__).read_text(encoding="utf-8")
    defs = {n.name: ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    h = hashlib.sha1("\n".join(defs[k] for k in ("_light", "build", "render")).encode())
    h.update(repr((SHOTS[shot][1:], LENS, DIST, TONE)).encode())
    for c in SIDE:
        p = poses(shot, c)
        h.update(np.round(np.concatenate([p["mid"].reshape(-1), p["quat"].reshape(-1)]), 3).astype(np.float32).tobytes())
        h.update(repr((p["colors"], None if p["flap"] is None else np.round(p["flap"], 1).tolist())).encode())
    kit_src = (here / "motion_kit.py").read_text(encoding="utf-8")
    kd = {n.name: ast.get_source_segment(kit_src, n) for n in ast.parse(kit_src).body if isinstance(n, ast.FunctionDef)}
    h.update("\n".join(kd[k] for k in ("sun", "card", "sky", "direction", "rgb")).encode())
    return h.hexdigest()


def _light() -> None:
    """Дневной свет без цвета: чехол ложится на любую съёмку. Низкое солнце слева — видно зерно кожи и тени чехлов друг на
    друге; лампа сверху слева видна только в отражениях: блик бежит по коже."""
    kit.sky("#D8D6D2", "#D8D6D2", (0.94, 0.97, 1.0), 0.38)
    kit.sun(-155.0, 33.0, 7.0, (1.0, 0.92, 0.82), 5.0)
    kit.card((-46, -40, 42), (0, 0, 0), (40, 50), 13.0, (1.0, 0.98, 0.95))
    lamp = kit.card((-13, -35, 19), (0, 0, 0), (26, 20), 7.0 * math.pi * 26 * 20 * CM ** 2, (1.0, 0.92, 0.82))
    lamp.visible_diffuse = False


def build(shot: str, color: str):
    import bpy
    from render3d import case_look as cl, day_scenes as day
    cl.brand_logo()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    _light()
    p = poses(shot, color)
    if p["flap"] is not None:
        top = float(p["flap"].max()) + 0.5
        obs = [day.skin(cl.opening(color, np.linspace(0.0, top, 40).tolist(), tune=TONE[color]), color)]
        kit.card((-7.0, -60.0, 44.0), (0, 0, 0), (16, 10), 22.0, (1.0, 0.95, 0.86))   # видно только бликом на фольге
    else:
        base = {}
        for c in dict.fromkeys(p["colors"]):
            v, q, m, st = cl.case_mesh(0.0, False, 1.0)
            base[c] = day.skin(cl.mesh(f"case_{c}", v, q, cl.materials(c, False, TONE[c]), m, st), c)
            base[c].hide_render = True
        obs = []
        for k, c in enumerate(p["colors"]):
            obs.append(bpy.data.objects.new(f"c{k}", base[c].data))
            sc.collection.objects.link(obs[-1])
    for k, ob in enumerate(obs):
        ob.rotation_mode, prev = "QUATERNION", None
        for f in range(len(p["mid"])):
            q = p["quat"][f, k]
            q = -q if prev is not None and float((q * prev).sum()) < 0 else q
            prev = q
            ob.location, ob.rotation_quaternion = (p["mid"][f, k] - mb.spin(q, mb.MID)) * CM, q
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_quaternion", frame=f)
            if p["flap"] is not None:
                cl.set_angle(ob, float(p["flap"][f]), f)
    if shot in SHADOW:                                             # чехол лежит на кадре — и тень его ложится на кадр
        ob = kit.mesh("shadow", [(-60, 0.52, -60), (60, 0.52, -60), (60, 0.52, 60), (-60, 0.52, 60)], [(0, 1, 2, 3)], None, False)
        ob.is_shadow_catcher = True
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location, cam.rotation_euler = (0.0, -DIST * CM, 0.0), (math.radians(90.0), 0.0, 0.0)
    cd.sensor_fit, cd.sensor_height, cd.sensor_width, cd.lens = "VERTICAL", 36.0, 20.25, LENS
    cd.clip_start, cd.clip_end = 0.02, 1e4
    sc.frame_start, sc.frame_end = 1, SHOTS[shot][1]
    sc.frame_set(1)
    return sc


def render(sc, out: Path, samples: int, res: tuple[int, int], still: float | None = None,
           part: tuple[int, int] | None = None, frames: list[int] | None = None) -> list[Path]:
    import bpy
    from render3d import motion_scenes as mo
    mo.settings(sc, samples)
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x, sc.render.resolution_y = res
    out.mkdir(parents=True, exist_ok=True)
    todo = frames or ([max(1, round(still * sc.frame_end))] if still is not None else list(range(1, sc.frame_end + 1)))
    if part and still is None:
        todo = todo[part[0]::part[1]]
    got = []
    for f in todo:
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
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--still", type=float)
    ap.add_argument("--tune", default="{}")
    ap.add_argument("--part", default="")
    ap.add_argument("--frames", default="", help="только эти кадры, через запятую")
    a = ap.parse_args(list(sys.argv[1:] if argv is None else argv))
    t0 = time.time()
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    only = [int(x) for x in a.frames.split(",")] if a.frames else None
    paths = render(build(a.shot, a.color), a.out, max(a.samples, 8), tuple(int(x) for x in a.res.split("x")), a.still, part, only)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
