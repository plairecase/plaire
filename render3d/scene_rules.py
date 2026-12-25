"""Чему обязана соответствовать упаковка — сцена с закрытым чехлом в конце ролика. Один список правил и для тестов готовых
сцен, и для тех, что система придумывает сама (render3d/invent): негодное до владельца не доходит.

Все правила — по числам, без Blender: место и поворот каждого чехла на каждом кадре, путь камеры, удары.
"""
from __future__ import annotations

import math

import numpy as np

from render3d import hero_scenes as hero, motion_bake as mb

FPS, TALL = 30, 1920
CASE = np.array([(x, y, z) for x in (-3.8, 3.8) for y in (-0.52, 0.52) for z in (-4.0, 4.0)])      # углы от середины, см
CAPTION, LOW = 620, 1640                                           # px: выше — надпись и логотип, ниже — подпись приложения
SPIN = 11.5                                                        # ° за кадр: быстрее вращения на месте чехлу нельзя
AWAY = 60.0                                                        # см: дальше — ждёт своей очереди за кадром или улетел совсем
SETTLE = 0.35                                                      # с после удара: логотип уже стоит, чехол не должен лезть под него
INSIDE = np.array([(x, y, z) for x in (-3.5, 0.0, 3.5) for y in (-0.36, 0.36) for z in (-3.7, 0.0, 3.7)])


def corners(at, q) -> np.ndarray:
    """Углы чехла: at — середина, см; q — поворот. Можно пачкой: (…, 3) и (…, 4) → (…, 8, 3)."""
    at, q = np.asarray(at, float), np.asarray(q, float)
    return at[..., None, :] + mb.spin(q[..., None, :], CASE)


def view(eye, xyz) -> np.ndarray:
    """Точки → доли ширины и высоты кадра. eye — (камера, куда смотрит)."""
    P, T = (np.asarray(x, float) for x in eye)
    r, u, d = hero.axes(P, T)
    v = np.asarray(xyz, float) - P
    k = hero.LENS / 36.0 / np.maximum(v @ d, 0.5)
    return np.stack([0.5 + (v @ r) * k * 16 / 9, 0.5 - (v @ u) * k], -1)


# ------------------------------------------------------------------ качание (владелец 24.12: «не нравится»)
def step(a, b) -> np.ndarray:
    """Поворот от позы a к позе b: ось × угол, °."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w, x, y, z = mb.mul(b, a * np.array([1, -1, -1, -1]))
    if w < 0:
        w, x, y, z = -w, -x, -y, -z
    s = math.sqrt(x * x + y * y + z * z)
    return np.array([x, y, z]) / (s or 1) * math.degrees(2 * math.atan2(s, w))


def swings(poses: list, level: bool = False) -> list[tuple[int, float]]:
    """Качания: куски поворота в одну сторону — [(кадров, градусов)]. level — только наклоны, без поворота вокруг вертикали:
    ровный поворот волчком прятал покачивание в воздухе."""
    out, k0, way = [], 0, np.zeros(3)
    for i in range(1, len(poses)):
        w = step(poses[i - 1], poses[i]) * ((1, 1, 0) if level else 1)
        if np.linalg.norm(w) < 0.03:
            continue
        if np.linalg.norm(way) > 0 and w @ way < 0:
            out.append((i - 1 - k0, float(np.linalg.norm(way))))
            k0, way = i - 1, np.zeros(3)
        way = way + w
    return [*out, (len(poses) - 1 - k0, float(np.linalg.norm(way)))]


def rocks(poses: list, least: float = 2.0, slow: int = 5, level: bool = False) -> int:
    """Сколько заметных медленных качаний подряд, туда и обратно. Дрожь удара (короче slow кадров) — не качание."""
    run = best = 0
    for n, a in swings(poses, level):
        run = run + 1 if a >= least and n >= slow else 0
        best = max(best, run)
    return best


def whirl(at, q, eye) -> float:
    """Самое быстрое вращение на месте, ° за кадр: чехол повёрнут к камере логотипом или спинкой и крутится вокруг точки внутри себя.
    Быстрее SPIN смаз движения превращает зерно кожи в круги, как отпечаток пальца."""
    at, q, worst = np.asarray(at, float), np.asarray(q, float), 0.0
    for f in range(len(at) - 1):
        spot = view(eye[f], at[f])
        for k in np.flatnonzero((np.abs(at[f]).max(-1) < AWAY) & ((spot > 0) & (spot < 1)).all(-1)):
            n, look = mb.spin(q[f, k], (0, -1.0, 0)), np.asarray(eye[f][0], float) - at[f, k]
            if abs(n @ look) < 0.35 * np.linalg.norm(look):          # ребром к камере: кожи почти не видно
                continue
            turn, go = abs(float(step(q[f, k], q[f + 1, k]) @ n)), at[f + 1, k] - at[f, k]
            if np.linalg.norm(go - n * (go @ n)) < 4.0 * math.radians(turn):
                worst = max(worst, turn)
    return worst


# ------------------------------------------------------------------ правила
def overlap(at, q, i: int, j: int, slack: float = 0.10) -> bool:
    """Прошёл ли чехол j сквозь чехол i на кадрах, где оба видны (точки одного — внутри другого, глубже slack см)."""
    both = (np.abs(at[:, i]).max(-1) < AWAY) & (np.abs(at[:, j]).max(-1) < AWAY)
    at, q = at[both], q[both]
    pts = at[:, j, None] + mb.spin(q[:, j, None], INSIDE)
    back = q[:, i] * np.array([1.0, -1, -1, -1])
    p = mb.spin(back[:, None], pts - at[:, i, None])
    return bool((np.abs(p) < np.array([3.8, 0.5, 4.0]) - slack).all(-1).any())


def packshot(at, q, eye, main: int, hit: float, hits=None, wall: bool = False, around: bool = False, physics: bool = True, tail: int = 0) -> list[str]:
    """Что не так с упаковкой. at[кадр, чехол], q[кадр, чехол] — середина, см, и поворот на кадрах 0…n (секунда — кадр / 30);
    eye[кадр] — (камера, куда смотрит); hits — удары [(секунда, …)] или None; wall — ряды уходят за край кадра нарочно;
    around — ведёт камера, ей можно быстрее; physics — движение из записи (касание бумаги мягкое); tail — сколько последних чехлов ряда могут ещё
    укладываться в глубине кадра. Пустой список — годится."""
    at, q = np.asarray(at, float), np.asarray(q, float)
    n, bad = len(at) - 1, []
    crowd = [k for k in range(at.shape[1])]
    body = corners(at, q)
    shown = np.abs(at).max(-1) < AWAY
    P = np.array([np.asarray(e[0], float) for e in eye])
    v = np.linalg.norm(np.diff(P, axis=0), axis=1)
    if v.min() <= 0.02 or v.max() >= (3.2 if around else 2.0) or P[:, 2].min() <= 5:
        bad.append(f"камера: {v.min():.2f}–{v.max():.2f} см за кадр, не ниже {P[:, 2].min():.0f} см")
    low = float(body[..., 2].min())
    if low <= (-0.4 if physics else -0.05):
        bad.append(f"чехол уходит под бумагу на {-low:.2f} см")
    px = np.array([view(eye[f], body[f].reshape(-1, 3)).reshape(-1, 8, 2) for f in range(n + 1)])
    k0 = round((hit + SETTLE) * FPS)
    for k in crowd:
        top = px[k0:, k, :, 1].min(-1)[shown[k0:, k]].min(initial=1.0) * TALL
        if top <= (CAPTION if k == main else CAPTION - 40):
            bad.append(f"чехол {k} залезает под логотип: верх {top:.0f} px")
        if not shown[n, k]:                                          # улетел из кадра насовсем
            continue
        x0, x1, y1 = px[n, k, :, 0].min(), px[n, k, :, 0].max(), px[n, k, :, 1].max() * TALL
        if (k == main or not wall) and not (x0 > 0.02 and x1 < 0.98 and y1 < LOW):
            bad.append(f"чехол {k} обрезан: {x0:.2f}–{x1:.2f}, низ {y1:.0f} px")
        poses = [p for p, s in zip(q[:n, k], shown[:n, k]) if s and k < len(crowd) - tail]
        if rocks(poses) > 2 or rocks(poses, slow=6, level=True) > 2:
            bad.append(f"чехол {k} качается")
    calm = shown[n] & (np.arange(len(crowd)) < len(crowd) - tail)
    still = np.linalg.norm(np.diff(body[n - 9:n + 1, calm], axis=0), axis=-1).max()
    if still >= (0.12 if physics else 0.2):
        bad.append(f"в конце ещё движется: {still:.2f} см за кадр")
    if hits is not None:
        t = np.asarray(hits, float)[:, 0]
        if np.abs(t - hit).min() >= 0.01 or t.max() >= n / FPS:
            bad.append("главный удар не на своём месте")
    a, b = np.asarray(eye[n][0], float), np.asarray(eye[n][1], float)
    look = (a - b) / np.linalg.norm(a - b)
    if mb.spin(q[n, main], (0, -1.0, 0)) @ look <= 0.45 or mb.spin(q[n, main], (0, 0, 1.0)) @ (0, 0.6, 0.8) <= 0.5:
        bad.append("логотип не к зрителю")
    wide = float(np.ptp(px[n, main, :, 0]))
    if wide <= (0.42 if len(crowd) > 1 else 0.55):
        bad.append(f"главный чехол мелкий: {wide:.2f} ширины кадра")
    return bad


def lively(at, q, eye, hit: float) -> list[str]:
    """Для новых сцен строже: кадр не пустой с самого начала, в первые полсекунды уже что-то происходит, никто не прыгает рывком,
    не крутится до смаза и не проходит сквозь другого, логотипу хватает времени."""
    at, q = np.asarray(at, float), np.asarray(q, float)
    bad, body, shown = [], corners(at, q), np.abs(at).max(-1) < AWAY
    for f in (0, 4):
        px = view(eye[f], body[f].reshape(-1, 3)).reshape(-1, 8, 2)
        lo, hi = px.min(1), px.max(1)
        inside = np.clip(np.minimum(hi, 1.0) - np.maximum(lo, 0.0), 0.0, None).prod(-1) / np.maximum(hi - lo, 1e-6).prod(-1)
        if (inside * shown[f]).max() < 0.3:
            bad.append(f"в начале кадр пустой (кадр {f})")
            break
    f = round(min(hit, 0.5) * FPS)
    a, b = (view(eye[f], body[i].reshape(-1, 3)).reshape(-1, 8, 2) for i in (0, f))              # одной камерой: её проезд — не движение
    if not (np.abs(a - b).max((1, 2)) * (shown[0] | shown[f])).max() > 0.05:
        bad.append("начало стоит на месте")
    jump = np.linalg.norm(np.diff(at, axis=0), axis=-1) * (shown[1:] & shown[:-1])
    if jump.max() > 7.0:
        bad.append(f"рывок {jump.max():.1f} см за кадр")
    turn = whirl(at, q, eye)
    if turn > SPIN:
        bad.append(f"кожу закручивает смазом: {turn:.0f}° за кадр")
    pairs = [(i, j) for i in range(at.shape[1]) for j in range(at.shape[1]) if i != j]
    through = [(i, j) for i, j in pairs if np.linalg.norm(at[:, i] - at[:, j], axis=-1).min() < 11.0 and overlap(at, q, i, j)]
    if through:
        bad.append(f"чехлы проходят друг сквозь друга: {through[:3]}")
    if not 0.5 <= hit <= 1.32:
        bad.append(f"удар на {hit:.2f} с: логотипу не хватит времени")
    return bad
