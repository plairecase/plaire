"""Замыслы новых 3D-сцен: чистая студия, только чехлы, у каждого замысла своё движение (владелец 25.12: система сама
придумывает одну-две сцены в неделю и сначала показывает их).

Замысел — функция от случайного броска: считает физику (MuJoCo) и возвращает движение или бросает Miss — «не легло».
Одни замыслы написаны целиком (башня, ряды с пустым местом), другие складываются из двух половин: как чехлы приходят и во что
складываются. Хорошие броски отбирает render3d/invent: сотни попыток, правила (scene_rules), лучший — владельцу.

Чего здесь не бывает (слова владельца): декораций, воды, шаров, дверей, цифр, летающих упаковок; чехол не качается и не
шагает; камера не наезжает на логотип. Новый замысел — ещё одна функция и строка в IDEAS.
"""
from __future__ import annotations

import functools
import math

import numpy as np

from render3d import motion_bake as mb, scene_rules as rules
from render3d.motion_bake import CLIP, FLAT, FPS, MID, N, axis, mul, spin

REST, THICK = 0.50, 1.0                                            # середина лежащего чехла над бумагой и шаг стопки, см
UP, BACK = (0.0, 0.0, 1.0), mul(axis((1, 0, 0), 180), FLAT)        # вертикаль; лежит логотипом вниз, верхом к зрителю
WIDE, DEEP = 7.6, 8.0
FREE = (0.07, 0.93, 660.0, 1530.0)                                 # куда в конце вписать чехлы: доли ширины, px по высоте
AWAY = 90.0                                                        # ждёт своей очереди сбоку за кадром, на той же глубине: резкость не уходит


class Miss(Exception):
    """Бросок не удался: лёг не так или не туда."""


# ------------------------------------------------------------------ запись движения
def film(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Пустая запись на n чехлов: кадры 0…N+1, все лежат логотипом вверх в нуле."""
    return np.tile(np.array([0.0, 0.0, REST]) - spin(FLAT, MID), (N + 2, n, 1)), np.tile(FLAT, (N + 2, n, 1))


def flat(yaw: float) -> np.ndarray:
    return mul(axis(UP, yaw), FLAT)


def put(P, Q, k: int, mid, q) -> None:
    """Середина и поворот чехла k — на все кадры разом (массивы) или одна поза на весь клип."""
    q = np.broadcast_to(np.asarray(q, float), (N + 2, 4))
    Q[:, k], P[:, k] = q, np.broadcast_to(np.asarray(mid, float), (N + 2, 3)) - spin(q, MID)


def middle(P, Q) -> np.ndarray:
    return P + spin(Q, MID)


def taps(rows) -> np.ndarray:
    """[(секунда клипа, сила, x см, чехол)] → удары для звука; сила — доля самого сильного."""
    rows = sorted(r for r in rows if 0 <= r[0] < N / FPS - 0.05)
    top = max((r[1] for r in rows), default=1.0)
    return np.array([(t, (v / top) ** 0.6, float(np.clip(x / 12.0, -1, 1)), k) for t, v, x, k in rows if (v / top) ** 0.6 > 0.14]).reshape(-1, 4)


def yaw_of(q) -> float:
    """Куда смотрит верх лежащего чехла: 0 — от зрителя, + — против часовой."""
    u = spin(q, UP)
    return math.degrees(math.atan2(-u[0], u[1]))


def face(q) -> float:
    """Высота нормали к логотипу: 1 — логотип точно вверх."""
    return float(spin(q, (0.0, -1.0, 0.0))[2])


def aimed(P, Q, az: tuple, el: tuple, start: float = 1.12, box=FREE, only=None, wide: float | None = None, sink: float = 0.0) -> list[tuple]:
    """Путь камеры: в конце все чехлы (или only) вписаны в box, к началу камера отъезжает в start раз. az и el — откуда
    смотрит в начале и в конце, °; wide — вместо рамки: какую долю ширины кадра занимает чехол only[0]; sink — прицел в
    начале выше (+) или ниже, см. → [(секунда, расстояние, азимут, высота, прицел)]."""
    who = list(range(P.shape[1])) if only is None else list(only)
    body = rules.corners(middle(P, Q)[N, who], Q[N, who]).reshape(-1, 3)
    a, e = math.radians(az[1]), math.radians(el[1])
    way = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    aim, d = body.mean(0), 50.0
    for _ in range(12):
        px = rules.view((aim + d * way, aim), body)
        lo, hi = px.min(0), px.max(0)
        d *= np.ptp(px[:, 0]) / wide if wide else max((hi[0] - lo[0]) / (box[1] - box[0]), (hi[1] - lo[1]) * rules.TALL / (box[3] - box[2]))
        right, up, _ = rules.hero.axes(aim + d * way, aim)
        tall = d * 36.0 / rules.hero.LENS                               # высота кадра на глубине чехла, см
        off = (lo + hi) / 2 - ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2 / rules.TALL)
        aim = aim + right * off[0] * tall * 9 / 16 - up * off[1] * tall
    return [(0.0, round(d * start, 2), az[0], el[0], tuple(round(float(x), 2) for x in aim + (0, 0, sink))),
            (N / FPS, round(d, 2), az[1], el[1], tuple(round(float(x), 2) for x in aim))]


# ------------------------------------------------------------------ броски одного чехла
def throw(mid, q, v, w, seconds: float = 0.9, grip: float = 0.55, ref: str = "0.004 0.62") -> dict:
    """Один чехол над бумагой: откуда, как повёрнут, скорость, см/с, и вращение, рад/с."""
    m, d = mb._world(1, grip, ref)
    mb._pose(d, 0, mid, q, v, w)
    return mb._run(m, d, seconds)


def calm(sim: dict) -> None:
    """Лёг логотипом вверх и больше не шевелится."""
    if face(sim["quat"][-1, 0]) < 0.9998 or np.abs(sim["pos"][-1] - sim["pos"][-160]).max() > 0.02:
        raise Miss("лёг не логотипом вверх")


def first_hit(sim: dict, after: float = 0.0) -> float:
    got = [h[0] for h in sim["hits"] if h[0] > after]
    if not got:
        raise Miss("не долетел")
    return got[0]


def ended(sim: dict) -> np.ndarray:
    """Где в конце середина чехла, см."""
    return sim["pos"][-1, 0] + spin(sim["quat"][-1, 0], MID)


def place(sim: dict, tau, to, yaw: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Бросок по часам tau (секунда симуляции на каждый кадр): в конце чехол лежит серединой в to (x, y[, этаж стопки]) и,
    если нужно, повёрнут на yaw. На ровном столе весь бросок можно повернуть и сдвинуть. → (места нижнего ребра, повороты)."""
    P, Q = mb._at(sim, tau)
    turn = axis(UP, 0.0 if yaw is None else yaw - yaw_of(sim["quat"][-1, 0]))
    P, Q = spin(np.broadcast_to(turn, (len(Q), 4)), P[:, 0]), np.array([mul(turn, q) for q in Q[:, 0]])
    end = spin(turn, ended(sim))
    return P + np.array([to[0] - end[0], to[1] - end[1], THICK * (to[2] if len(to) > 2 else 0)]), Q


def lands(r, high: float, tilt: float = 7.0, turn: float = 1.2, down: float = 10.0) -> dict:
    """Падает плашмя, чуть наискосок: шлёпнулся ребром, лёг, подпрыгнул на миллиметры и затих. high — откуда, см; down —
    уже падает с такой скоростью, см/с."""
    a, b = (s * r.uniform(0.45, 1.0) * tilt for s in r.choice((-1, 1), 2))
    sim = throw((0, 0, high), mul(axis((1, 0, 0), a), mul(axis((0, 1, 0), b), FLAT)), (0, 0, -down),
                (r.uniform(-0.8, 0.8), r.uniform(-0.8, 0.8), r.uniform(-turn, turn)), 0.75, 0.6, "0.004 0.8" if high < 25 else "0.0016 0.8")
    calm(sim)
    return sim


# ------------------------------------------------------------------ как чехол приходит на своё место: (места, повороты, удары, шорох)
def falls(r, to, yaw: float, at: float) -> tuple:
    """Падает сверху из-за края кадра и шлёпается плашмя."""
    slow = 2.6
    sim = lands(r, 37.0, 6.0, 0.8)
    if np.linalg.norm(ended(sim)[:2]) > 1.2 or abs(yaw_of(sim["quat"][-1, 0])) > 7:
        raise Miss("отскочил от места")
    t0 = first_hit(sim)
    tau = t0 + (CLIP - at) / slow
    P, Q = place(sim, np.maximum(tau, 0.0), to, yaw)
    P[tau < 0], Q[tau < 0] = np.array([AWAY, to[1], REST]), FLAT
    return P, Q, [(at + (t - t0) * slow, v) for t, _, _, v in sim["hits"]], None


def slides(r, to, yaw: float, at: float) -> tuple:
    """Бросили по бумаге от зрителя: летит низко, касается бумаги, едет, кружась, и сам останавливается на месте."""
    slow = 2.9
    for _ in range(60):
        w, v = r.uniform(9, 15) * r.choice((-1, 1)), r.uniform(120, 175)
        sim = throw((0, 0, r.uniform(3.4, 4.6)), mul(axis((1, 0, 0), r.uniform(2, 7)), flat(r.uniform(-180, 180))), (0, v, -r.uniform(18, 40)),
                    (r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), w), 0.9, 0.5, "0.004 0.9")
        turn = (yaw - yaw_of(sim["quat"][-1, 0]) + 180) % 360 - 180     # весь бросок поворачиваем так, чтобы лёг на yaw
        if face(sim["quat"][-1, 0]) > 0.9998 and abs(turn) < 22 and sim["hits"]:
            break
    else:
        raise Miss("лёг боком")
    calm(sim)
    t0 = first_hit(sim)
    tau = t0 + (CLIP - at) / slow
    P, Q = place(sim, np.maximum(tau, 0.0), to, yaw)
    k, ahead = int(np.argmax(tau >= 0)), spin(axis(UP, turn), (0.0, v, 0.0))
    c, q0 = P[k] + spin(Q[k], MID), Q[k]
    for f in range(k):                                                 # до начала записи — летит из-за края кадра
        Q[f] = mul(axis(UP, math.degrees(w * tau[f])), q0)
        P[f] = c + ahead * tau[f] - spin(Q[f], MID)
    v = np.linalg.norm(np.diff(P[1:] + spin(Q[1:], MID), axis=0), axis=1)
    return P, Q, [(at + (t - t0) * slow, x) for t, _, _, x in sim["hits"]], np.where(CLIP[1:-1] > at, v[:N], 0.0)


def flips(r, to, yaw: float, at: float) -> tuple:
    """Лежит логотипом вниз, подскакивает и переворачивается логотипом вверх, как блин."""
    slow = 3.0
    for _ in range(60):
        sim = throw((0, 0, REST + 0.01), mul(axis(UP, r.uniform(-8, 8)), BACK), (r.uniform(-7, 7), r.uniform(-7, 7), r.uniform(104, 128)),
                    (r.uniform(12.0, 17.5) * r.choice((-1, 1)), r.uniform(-1.8, 1.8), r.uniform(-1.8, 1.8)), 0.7, ref="0.003 0.62")
        if face(sim["quat"][-1, 0]) > 0.9998 and abs(yaw_of(sim["quat"][-1, 0])) < 20 and np.linalg.norm(ended(sim)[:2]) < 4.5:
            break
    else:
        raise Miss("не перевернулся")
    calm(sim)
    t0 = first_hit(sim, 0.12)
    P, Q = place(sim, np.maximum(t0 + (CLIP - at) / slow, 0.0), to, yaw)
    return P, Q, [(at + (t - t0) * slow, v) for t, _, _, v in sim["hits"] if t > 0.1], None


# ------------------------------------------------------------------ во что складываются: места (x, y, этаж), повороты; последний — главный
def square(r) -> dict:
    x, y, s = 4.2, 4.4, r.choice((-1, 1))
    return {"seats": [(-s * x, y), (s * x, y), (-s * x, -y), (s * x, -y)], "yaw": [0.0] * 4, "el": (45.0, 52.0),
            "box": (0.03, 0.97, 660.0, 1560.0)}


def three(r) -> dict:
    s = r.choice((-1, 1))
    return {"seats": [(-s * 5.1, 7.6), (s * 5.3, 8.4), (0.0, -2.8)], "yaw": [s * 7.0, -s * 10.0, -6.0], "el": (46.0, 51.0)}


def stairs(r) -> dict:
    """Лесенка: каждый следующий лежит на прежнем и чуть дальше от зрителя — у нижних видны ступени."""
    n, side = 4, r.choice((-1, 1)) * r.uniform(0.3, 0.7)
    return {"seats": [(side * k, 1.7 * k, k) for k in range(n)], "yaw": [-9.0] * n, "el": (36.0, 44.0)}


def spiral(r) -> dict:
    """Винт: каждый следующий повёрнут чуть дальше, верхний — к зрителю."""
    n, s = 5, r.choice((-1, 1))
    return {"seats": [(0.0, 0.0, k) for k in range(n)], "yaw": [-8.0 + s * 15.0 * (n - 1 - k) for k in range(n)], "el": (32.0, 41.0)}


def made(r, come, form) -> dict:
    """Сцена из двух половин: чехлы по одному приходят (come) на места (form), последний — главный."""
    f = form(r)
    n, s = len(f["seats"]), r.choice((-1, 1))
    tall = len(f["seats"][-1]) > 2                                   # друг на друга — реже: нижний должен успеть лечь
    beat = r.uniform(0.20, 0.24) if tall else r.uniform(0.17, 0.24)
    at = [0.26 + beat * k + (0.10 if k == n - 1 else 0.0) for k in range(n)]                # перед главным — короткая пауза
    if come is falls:
        at = [-2.0, *(0.22 + beat * k + (0.10 if k == n - 2 else 0.0) for k in range(n - 1))]   # первый уже лежит: кадр не пустой
    P, Q, loud, rub = *film(n), [], np.zeros(N)
    for k, (to, yaw) in enumerate(zip(f["seats"], f["yaw"])):
        for _ in range(12):
            try:
                P[:, k], Q[:, k], hits, v = come(r, to, yaw + (0.0 if k == n - 1 else r.uniform(-1.2, 1.2)), at[k])
                break
            except Miss:
                continue
        else:
            raise Miss("не легли")
        loud += [(t, x * (1.0 if k == n - 1 else 0.55), to[0], k) for t, x in hits]
        rub = rub if v is None else np.maximum(rub, v * (1.0 if k == n - 1 else 0.6))
    got = {"pos": P, "quat": Q, "hits": taps(loud), "main": n - 1, "hit": at[-1],
           "path": aimed(P, Q, (-90.0 - s * r.uniform(6, 14), -90.0 + s * r.uniform(0, 2)), f["el"], r.uniform(1.12, 1.2), box=f.get("box", FREE))}
    return got if not rub.max() else {**got, "rub": [float(x) for x in rub / rub.max()]}


# ------------------------------------------------------------------ замыслы, написанные целиком
def lens(r) -> dict:
    """Чехол бросили на бумагу из-под самой камеры: перевернулся раз и лёг логотипом вверх."""
    slow, hit, yaw = 3.5, 0.64, r.uniform(-17, -7) * r.choice((1, -1))
    start = np.array([r.uniform(-1.5, 1.5), -13.5, 27.0])
    q = mul(axis((1, 0, 0), r.uniform(-28, -8)), mul(axis((0, 1, 0), r.uniform(-14, 14)), mul(axis(UP, r.uniform(-30, 30)), BACK)))
    sim = throw(start, q, (r.uniform(-8, 8), r.uniform(46, 66), -r.uniform(40, 75)), (r.uniform(13, 22), r.uniform(-4, 4), r.uniform(-4, 4)))
    calm(sim)
    if abs(yaw_of(sim["quat"][-1, 0]) - yaw) > 16:
        raise Miss("лёг боком")
    t0 = first_hit(sim)
    if t0 * slow < hit - 0.06:
        raise Miss("упал раньше, чем его увидели")
    P, Q = film(1)
    P[:, 0], Q[:, 0] = place(sim, np.maximum(t0 + (CLIP - hit) / slow, 0.0), (0.0, 0.0), yaw)
    return {"pos": P, "quat": Q, "hits": taps([(hit + (t - t0) * slow, v, 0.0, 0) for t, _, _, v in sim["hits"]]), "main": 0, "hit": hit,
            "path": aimed(P, Q, (-93.0, -88.0), (62.0, 55.0), 1.16, wide=0.63)}


def yank(r) -> dict:
    """Нижний чехол выдернули из стопки, как скатерть из-под посуды: остальные опустились на его место."""
    n, slow, hit, begin = 4, 4.2, 0.62, 0.10
    m, d = mb._world(n, r.uniform(0.24, 0.32), "0.004 0.9")
    m.geom_friction[0, 0] = 0.8                                     # бумага держит сильнее, чем кожа по коже
    for k in range(n):
        mb._pose(d, k, (r.normal(0, 0.10), r.normal(0, 0.10), REST + 0.01 + (THICK + 0.01) * k), flat(r.uniform(-3.5, 3.5)))
    fast, side, spun, out = r.uniform(62, 92), r.uniform(-9, 9), r.uniform(-1.8, 1.8), r.uniform(7.4, 9.0)
    held, start = [True], float(d.qpos[1] * 100)

    def each(t):
        if held[0] and t >= begin:                                   # рука тянет к зрителю и отпускает, когда чехол почти вышел
            u = min((t - begin) / 0.016, 1.0)
            d.qvel[0:3], d.qvel[3:6] = [side / 100 * u, -fast / 100 * u, 0.0], [0.0, spun * u, 0.0]
            held[0] = d.qpos[1] * 100 > start - out
    sim = mb._run(m, d, begin + 0.60, each)
    Q1 = sim["quat"][-1]
    mid = sim["pos"][-1] + spin(Q1, MID)
    if min(face(q) for q in Q1) < 0.999 or np.abs(sim["pos"][-1] - sim["pos"][-160]).max() > 0.03 or np.ptp(mid[1:, 2]) < n - 2.1 or mid[0, 2] > 0.7:
        raise Miss("стопка рассыпалась")
    if np.ptp(mid[1:, 0]) > 1.2 or np.ptp(mid[1:, 1]) > 1.4 or not 9.6 < mid[1:, 1].mean() - mid[0, 1] < 12.0 or not 4 < abs(yaw_of(Q1[0])) < 20:
        raise Miss("лёг не там")
    fell = [h for h in sim["hits"] if h[0] > begin + 0.03 and h[2] == -1 and h[1] > 0]
    if not fell:
        raise Miss("стопка не опустилась")
    t0 = fell[0][0]
    P, Q = mb._at(sim, np.clip(t0 + (CLIP - hit) / slow, 0.0, None))
    P = P + np.array([-(mid[0, 0] + mid[1:, 0].mean()) / 2, -mid[0, 1] - 4.6, 0.0])
    loud = [(hit + (t - t0) * slow, v, P[-1, k, 0], k) for t, k, _, v in sim["hits"] if t > begin + 0.03]
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": hit,
            "path": aimed(P, Q, (-106.0, -96.0), (33.0, 37.0), 1.12)}


def gap(r) -> dict:
    """В ровных рядах одно пустое место: чехол падает точно в него, и по рядам бежит волна."""
    hit = 0.62
    sim = lands(r, r.uniform(18, 20), 6.0, 0.6)
    t0 = first_hit(sim)
    slow = (hit + 2 / FPS) / t0                                     # падает с первого кадра
    if np.linalg.norm(ended(sim)[:2]) > 0.8 or abs(yaw_of(sim["quat"][-1, 0])) > 5:
        raise Miss("отскочил от места")
    step = (WIDE + 0.75, DEEP + 0.75)
    seats = [(0, 0)] + [(i, j) for j in (1, 0, -1, -2) for i in (-1, 0, 1) if (i, j) != (0, 0)]
    P, Q = film(len(seats))
    P[:, 0], Q[:, 0] = place(sim, np.maximum(t0 + (CLIP - hit) / slow, 0.0), (0.0, 0.0), 0.0)
    g, loud = 981.0 / slow ** 2, [(hit + (t - t0) * slow, v, 0.0, 0) for t, _, _, v in sim["hits"]]
    top = max(v for _, v, _, _ in loud)
    for k, (i, j) in enumerate(seats[1:], 1):
        at = np.array([i * step[0], j * step[1]])
        far = float(np.hypot(*at))
        begin, high = hit + 0.02 + (far - 6.0) / 62.0, 0.85 * math.exp(-(far - 8.0) / 9.0) * r.uniform(0.85, 1.15)
        z, lean = np.zeros(N + 2), np.zeros(N + 2)
        for hop in range(3):                                         # подпрыгнул от удара, подскочил ещё раз и лёг
            v = math.sqrt(2 * g * high)
            u = CLIP - begin
            on = (u > 0) & (u < 2 * v / g)
            z[on] = v * u[on] - g * u[on] ** 2 / 2
            lean[on] = 3.2 * high * np.sin(math.pi * u[on] / (2 * v / g))
            begin, high = begin + 2 * v / g, high * 0.09
            if hop < 2:
                loud.append((begin, top * high, at[0], k))
        out = np.array([at[1], -at[0], 0.0]) / far                    # ближний к удару край поднимается выше
        put(P, Q, k, np.stack([np.full(N + 2, at[0]), np.full(N + 2, at[1]), REST + z + 0.02 * lean], 1),
            np.array([mul(axis(out, -a), FLAT) for a in lean]))
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": hit, "wall": True,
            "path": aimed(P, Q, (-98.0, -90.0), (42.0, 47.0), 1.16, box=(0.0, 1.0, 1000.0, 1390.0), only=[0], wide=0.445)}


def tower(r) -> dict:
    """Башня чехлов закручена винтом; сверху падает последний — и вся башня разом встаёт ровно."""
    n, hit = 7, 0.56
    sim = lands(r, r.uniform(13, 14.5), 4.0, 0.4)
    t0 = first_hit(sim)
    slow = (hit + 2 / FPS) / t0
    P, Q = film(n)
    way, step, rest = r.choice((-1, 1)), r.uniform(15.0, 18.0), r.uniform(-15, -8)
    p, q = place(sim, np.maximum(t0 + (CLIP - hit) / slow, 0.0), (0.0, 0.0, n - 1), 0.0)
    for k in range(n):
        u = np.clip(CLIP - hit - 0.028 * (n - 1 - k), 0.0, None)       # сверху вниз: верхние встают первыми
        yaw = rest + way * step * k * (1 + u / 0.115) * np.exp(-u / 0.115)
        if k < n - 1:
            put(P, Q, k, (0.0, 0.0, REST + THICK * k), np.array([flat(a) for a in yaw]))
        else:
            spun = np.array([axis(UP, a) for a in yaw])
            P[:, k], Q[:, k] = spin(spun, p), np.array([mul(a, b) for a, b in zip(spun, q)])
    u = np.clip(CLIP[1:-1] - hit, 0.0, None)
    v = u * np.exp(-u / 0.13)                                        # как быстро крутится башня — для шороха
    return {"pos": P, "quat": Q, "hits": taps([(hit + (t - t0) * slow, v, 0.0, n - 1) for t, _, _, v in sim["hits"]]), "main": n - 1,
            "hit": hit, "rub": [float(x) for x in v / v.max()],
            "path": aimed(P, Q, (-114.0, -91.0), (31.0, 41.0), 1.14, only=[n - 1, 0], sink=0.8)}


def rewind(r) -> dict:
    """Чехлы разбросаны по бумаге — подскакивают и сами складываются в ровную стопку: последний сверху."""
    n, slow, hit, begin, gap_s = 6, 2.5, 1.02, 0.05, 0.040
    m, d = mb._world(n, 0.55, "0.004 0.6")
    rest = r.uniform(-14, -8)
    for k in range(n):
        mb._pose(d, k, (0, 0, REST + 0.004 + (THICK + 0.004) * k), flat(rest + r.uniform(-2, 2) * (k < n - 1)))
    base, kick, done = r.uniform(0, 360), [], [False] * n
    for k in range(n):
        a, out = math.radians(base + 137.5 * k), r.uniform(26, 46)
        kick.append(((out * math.cos(a), out * math.sin(a) * 0.8, r.uniform(120, 160)), (r.uniform(-9, 9), r.uniform(-9, 9), r.uniform(-5, 5))))

    def each(t):
        for k in range(n):                                             # разлетаются сверху вниз, один за другим
            if not done[k] and t >= begin + gap_s * (n - 1 - k):
                done[k] = True
                d.qvel[6 * k:6 * k + 3] = np.array(kick[k][0]) / 100
                q = d.qpos[7 * k + 3:7 * k + 7]
                d.qvel[6 * k + 3:6 * k + 6] = spin([q[0], *(-q[1:])], kick[k][1])
    sim = mb._run(m, d, begin + gap_s * n + (hit + 0.12) / slow, each)
    P, Q = mb._at(sim, np.clip(begin + (hit - CLIP) / slow, 0.0, None))      # задом наперёд: верхний ушёл первым — ляжет последним
    mids = middle(P, Q)
    if np.abs(mids[1, :, 0]).max() > 17 or np.abs(mids[1, :, 1]).max() > 15:
        raise Miss("разлетелись за кадр")
    loud = [(hit - gap_s * slow * (n - 1 - k), 0.55 + 0.45 * (k == n - 1), 0.0, k) for k in range(n)]
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": n - 1, "hit": hit,
            "path": aimed(P, Q, (-100.0, -88.0), (45.0, 42.0), 1.24)}


def pause(r) -> dict:
    """Чехол подбросили, и время почти остановилось: камера облетает его в воздухе, потом он падает логотипом вверх."""
    hit, freeze, hold = 1.16, 0.30, 0.62
    sim = throw((0, 0, REST + 0.01), flat(0.0), (r.uniform(-8, 8), r.uniform(-8, 8), r.uniform(158, 178)),
                (r.uniform(17, 21), r.uniform(-5, 5), r.uniform(-3, 3)))
    calm(sim)
    t0 = first_hit(sim, 0.2)
    # часы: взлёт в рапиде 1:2, у верхней точки время почти стоит, падение снова 1:2
    tt, ease = np.linspace(-0.1, N / FPS + 0.1, 4000), lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    rate = 0.62 - 0.55 * ease((tt - 0.10) / 0.22) * (1 - ease((tt - freeze - hold + 0.12) / 0.20))
    clock = np.concatenate([[0], np.cumsum((rate[1:] + rate[:-1]) / 2 * np.diff(tt))])
    clock += t0 - np.interp(hit, tt, clock)
    tau = np.interp(CLIP, tt, clock)
    if not 0.0 <= tau[1] < t0 / 2:
        raise Miss("не успел взлететь")
    P, Q = film(1)
    P[:, 0], Q[:, 0] = place(sim, np.maximum(tau, 0.0), (0.0, 0.0), r.uniform(-14, -7))
    end = aimed(P, Q, (-100.0, -88.0), (45.0, 50.0), 1.0, wide=0.62)[-1]
    hang = middle(P, Q)[round(0.70 * FPS), 0]
    return {"pos": P, "quat": Q, "hits": taps([(float(np.interp(t, clock, tt)), v, 0.0, 0) for t, _, _, v in sim["hits"] if t > 0.2]), "main": 0,
            "hit": hit, "around": True, "path": [(0.0, 50.0, -136.0, 24.0, (0.0, 0.0, 4.0)), (0.70, 45.0, -104.0, 27.0, (0.0, 0.0, round(float(hang[2]) - 3.0, 2))),
                                                 (1.25, 42.0, -92.0, 41.0, (0.0, 0.5, 2.4)), end]}


def pair(r) -> dict:
    """Два чехла едут навстречу друг другу, кружась, и встречаются ребро к ребру."""
    hit, brake, keep, P, Q = 0.56, r.uniform(20, 26), 0.12, *film(2)
    turn = r.uniform(250, 330)
    back, u = np.clip(hit - CLIP, 0.0, None), np.clip(CLIP - hit, 0.0, None)
    for k, s in enumerate((-1, 1)):
        x = WIDE / 2 + 0.03 + np.where(CLIP < hit, r.uniform(8.0, 9.5) * back + brake * back ** 2 / 2, keep * (1 - np.exp(-u / 0.09)))
        yaw = s * np.where(CLIP < hit, turn * (0.25 * back + 0.75 * back ** 2), 0.5 * (1 - np.exp(-u / 0.10)))     # кружение гаснет ровно к встрече
        put(P, Q, k, np.stack([s * x, np.zeros(N + 2), np.full(N + 2, REST)], 1), np.array([flat(a) for a in yaw]))
    v = np.abs(np.diff(middle(P, Q)[1:, 1, 0]))
    return {"pos": P, "quat": Q, "hits": taps([(hit, 1.0, 0.0, 0), (hit + 0.055, 0.18, 1.0, 1)]), "main": 0, "hit": hit,
            "rub": [float(a) for a in v / v.max()],
            "path": aimed(P, Q, (-99.0, -90.0), (49.0, 55.0), 1.34, box=(0.06, 0.94, 700.0, 1500.0))}


def shuffle(r) -> dict:
    """Две стопки тасуются в одну: чехлы по очереди слева и справа перелетают и ложатся друг на друга."""
    n, slow, first, beat, fly = 5, 2.2, 0.36, r.uniform(0.155, 0.175), 0.36
    P, Q = film(n)
    g, loud, rest, side = 981.0 / slow ** 2, [], r.uniform(-12, -7), r.choice((-1, 1))
    for k in range(n):
        s, land = side * (-1) ** k, first + beat * k
        x0, z0, z1 = s * 9.6, REST + THICK * ((n - 1 - k) // 2), REST + THICK * k         # с верха своей стопки — на верх общей
        u = np.clip((CLIP - (land - fly)) / fly, 0.0, 1.0)
        z = z0 + ((z1 - z0) / fly + g * fly / 2) * u * fly - g * (u * fly) ** 2 / 2
        lean, after = s * r.uniform(3, 7) * np.sin(math.pi * u) * (1 - u) ** 0.35, np.clip(CLIP - land, 0.0, None)
        yaw = rest * u + s * r.uniform(4, 8) * (1 - u) + r.uniform(-1.8, 1.8) * (k < n - 1)
        z = z + 0.14 * np.abs(np.sin(after * 26.0)) * np.exp(-after / 0.045)
        put(P, Q, k, np.stack([x0 * (1 - u), np.zeros(N + 2), z], 1), np.array([mul(axis((0, 1, 0), a), flat(b)) for a, b in zip(lean, yaw)]))
        loud.append((land, 0.50 + 0.05 * k + 0.25 * (k == n - 1), x0 * 0.3, k))
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": n - 1, "hit": round(first + beat * (n - 1), 3),
            "path": aimed(P, Q, (-103.0, -89.0), (33.0, 41.0), 1.30, sink=-0.6)}


def dock(r) -> dict:
    """Четыре чехла слетаются с четырёх сторон, кружась и снижаясь, и в один миг ложатся на бумагу ровным квадратом."""
    hit, brake, keep, way, P, Q = 0.62, r.uniform(26, 34), 0.10, r.choice((-1, 1)), *film(4)
    seats = [(-WIDE / 2 - 0.05, DEEP / 2 + 0.05), (WIDE / 2 + 0.05, DEEP / 2 + 0.05), (-WIDE / 2 - 0.05, -DEEP / 2 - 0.05), (WIDE / 2 + 0.05, -DEEP / 2 - 0.05)]
    back, u = np.clip(hit - CLIP, 0.0, None), np.clip(CLIP - hit, 0.0, None)
    b = back / hit
    for k, (x, y) in enumerate(seats):
        a = math.radians(math.degrees(math.atan2(y, x)) + way * r.uniform(8, 20))                   # заходят чуть по кругу, как лопасти
        far = np.where(CLIP < hit, 13.0 * back + brake * back ** 2 / 2, keep * (1 - np.exp(-u / 0.09)))
        yaw = way * np.where(CLIP < hit, r.uniform(64, 80) * (0.6 * b + 0.4 * b ** 2), 0.0)          # поворот спокойный: кожу не смазывает
        tall = r.uniform(7.0, 10.0) * (0.45 * b + 0.55 * b ** 2)                                     # летит над бумагой: тень догоняет его к удару
        lean = r.uniform(16, 24) * b ** 1.4                                                         # передний край приподнят, как при посадке
        put(P, Q, k, np.stack([x + far * math.cos(a), y + far * math.sin(a), REST + tall + 3.6 * np.sin(np.radians(lean))], 1),
            np.array([mul(axis((-math.sin(a), math.cos(a), 0), c), flat(d)) for c, d in zip(lean, yaw)]))
    return {"pos": P, "quat": Q, "hits": taps([(hit, 1.0, 0.0, 3), (hit + 0.03, 0.45, -5.0, 0), (hit + 0.05, 0.25, 5.0, 1)]), "main": 3, "hit": hit,
            "path": aimed(P, Q, (-90.0 - way * 11.0, -90.0), (39.0, 49.0), 1.30, box=(0.05, 0.95, 650.0, 1560.0))}


def grow(r) -> dict:
    """Чехол лежит, а под него с боков по очереди влетают другие: он подскакивает и садится на каждый — вырастает башня."""
    n, fly, hop, P, Q = 6, 0.20, 0.125, *film(6)
    at = 0.24 + np.concatenate([[0.0], np.cumsum(np.linspace(0.21, 0.15, n - 2))])          # такт ускоряется, перед последним — пауза
    at[-1] += 0.08
    g = (2.81 / hop) ** 2                                                # подскок на полтора этажа, садится этажом выше
    rest, side, loud, v = r.uniform(-14, -8), r.choice((-1, 1)), [], np.zeros(N)
    up = [THICK * np.where(u <= 0, 0.0, np.where(u < hop, math.sqrt(3.1 * g) * u - g * u * u / 2, 1.0)) for u in (CLIP - t + hop for t in at)]
    for k in range(n):
        z = REST + np.sum(up[k + 1:] if k < n - 1 else up, axis=0) if k != n - 2 else np.full(N + 2, REST)
        if k == n - 1:                                                   # главный: лежит с начала, в конце — на самом верху
            put(P, Q, k, np.stack([0 * z, 0 * z, z], 1), flat(rest))
            continue
        s, go = side * (-1) ** k, np.clip((CLIP - (at[k] - fly)) / fly, 0.0, 1.0)
        x = s * 26.0 * (1 - go) ** 1.35
        put(P, Q, k, np.stack([np.where(go > 0, x, s * AWAY), 0 * z, z], 1), np.array([flat(a) for a in rest + r.uniform(-2.2, 2.2) + s * 30.0 * (1 - go)]))
        loud.append((at[k], 0.45 + 0.07 * k + 0.27 * (k == n - 2), s * 3.0, k))
        v = np.maximum(v, np.abs(np.diff(x[1:])))
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": n - 1, "hit": round(float(at[-1]), 3), "rub": [float(a) for a in v / v.max()],
            "path": aimed(P, Q, (-105.0, -92.0), (40.0, 39.0), 1.06, sink=-1.8)}


def lift(r) -> dict:
    """Ровные ряды чехлов: один за другим, по кругу, срываются вверх и улетают из кадра — на бумаге остаётся один."""
    hit, slow, begin = 0.66, 2.4, 0.03
    step, g = (WIDE + 0.75, DEEP + 0.75), 981.0 / slow ** 2
    ring = [(-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0)][::r.choice((-1, 1))]
    turn = int(r.integers(0, 8))
    seats = [(0, 0), *ring[turn:], *ring[:turn]]
    P, Q = film(len(seats))
    loud = []
    for k, (i, j) in enumerate(seats[1:], 1):
        at = begin + (hit - begin) * ((k - 1) / 7) ** 0.92               # последний улетает на ударе
        u = np.clip(CLIP - at, 0.0, None)
        z = r.uniform(162, 176) * u - g * u * u / 2
        tilt, yaw = np.minimum(u / 0.5, 1.0) * r.uniform(24, 40) * r.choice((-1, 1)), u * r.uniform(-120, 120)
        mid = np.stack([i * step[0] + i * 9.0 * u, j * step[1] + (3.0 + 6.0 * j) * u, REST + z], 1)
        q = np.array([mul(axis((1, 0.3 * i, 0), a), flat(b)) for a, b in zip(tilt, yaw)])
        gone = z > 34                                                    # выше камеры: в кадре его уже нет, тень — далеко в стороне
        first = int(np.argmax(gone)) if gone.any() else len(u)
        mid[first:], q[first:] = (AWAY * (i or 1), j * step[1], 60.0 + 3 * k), FLAT
        put(P, Q, k, mid, q)
        loud.append((at, 0.40 + 0.03 * k + 0.39 * (k == 8), 6.0 * i, k))
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": hit,
            "path": aimed(P, Q, (-99.0, -91.0), (43.0, 49.0), 1.14, only=[0], wide=0.56)}


# ------------------------------------------------------------------ список: слово сцены → (замысел, что происходит). Порядок — очередь на показ
COME = {"rain": (falls, "падают сверху один за другим"), "deal": (slides, "выезжают от зрителя один за другим, кружась, как карты"),
        "flip": (flips, "лежат логотипом вниз и переворачиваются один за другим")}
FORM = {"square": (square, "ровный квадрат"), "three": (three, "треугольник"), "stairs": (stairs, "лесенку"), "spiral": (spiral, "винтовую башню")}
FIT = ("rain_spiral", "flip_three", "deal_square", "rain_stairs", "deal_three", "flip_square", "rain_square")     # друг на друга складывают только сверху
STEP = (WIDE + 0.75, DEEP + 0.75)                                  # шаг ровных рядов, см
ROWS = dict(box=(0.0, 1.0, 1000.0, 1390.0), only=[0], wide=0.445)  # камера на ровные ряды: главный — посередине, соседи уходят за край


def reel(r) -> dict:
    """Три ряда чехлов несутся навстречу друг другу, как барабаны, и встают по очереди: дальний, ближний, последним — главный."""
    hit, way, moves, P, Q = 0.86, r.choice((-1, 1)), [], None, None
    for j, stop, steps in ((0, hit, 4), (1, 0.42, 2), (-1, 0.64, 3), (-2, 0.53, 2)):
        s = way if j == 0 or j == -2 else -way                           # соседние ряды — в разные стороны
        moves += [(i, j, stop, steps, s) for i in ([0] if j == 0 else []) + [i for i in range(min(-1, -1 - s * steps), max(1, 1 - s * steps) + 1) if (i, j) != (0, 0)]]
    P, Q = film(len(moves))
    loud, v = [], np.zeros(N)
    for k, (i, j, stop, steps, s) in enumerate(moves):
        b, u = np.clip(1.0 - CLIP / stop, 0.0, None), np.clip(CLIP - stop, 0.0, None)
        off = s * steps * STEP[0] * (0.22 * b + 0.78 * b ** 2) - s * 0.24 * np.sin(math.pi * np.clip(u / 0.12, 0, 1))      # встал с мягкой отдачей
        put(P, Q, k, np.stack([i * STEP[0] + off, np.full(N + 2, j * STEP[1]), np.full(N + 2, REST)], 1), FLAT)
        if j == 0 and i == 0:
            v = np.abs(np.diff(off[1:]))
            loud += [(float(np.interp(-n * STEP[0], -np.abs(off[:np.argmax(b <= 0)]), CLIP[:np.argmax(b <= 0)])), 0.16, 0.0, k) for n in range(1, steps)]
    loud += [(hit, 1.0, 0.0, 0), (0.42, 0.40, -4.0, 1), (0.53, 0.30, 4.0, 1), (0.64, 0.50, 0.0, 1)]
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": hit, "wall": True, "rub": [float(x) for x in v / v.max()],
            "path": aimed(P, Q, (-90.0 + way * 7.0, -90.0), (43.0, 48.0), 1.10, **ROWS)}


def hops(begin: float, high: float, g: float, small: float = 0.07) -> tuple[np.ndarray, np.ndarray, float]:
    """Подскок с бумаги и крошечный отскок → (высота, доля пути в воздухе 0…1, когда лёг)."""
    z, way, v = np.zeros(N + 2), np.zeros(N + 2), math.sqrt(2 * g * high)
    land = begin + 2 * v / g
    way[:] = np.clip((CLIP - begin) / (land - begin), 0.0, 1.0)
    for t, h in ((begin, high), (land, high * small)):
        w = math.sqrt(2 * g * h)
        u = CLIP - t
        on = (u > 0) & (u < 2 * w / g)
        z[on] = w * u[on] - g * u[on] ** 2 / 2
    return z, way, land


def leap(r) -> dict:
    """Чехлы в ровных рядах подскакивают один за другим; главный лежал логотипом не туда — взлетает выше всех, разворачивается и ложится как все."""
    g, side, rows = 981.0 / 2.4 ** 2, r.choice((-1, 1)), [(0, 0)] + [(i, j) for j in (1, 0, -1, -2) for i in (-1, 0, 1) if (i, j) != (0, 0)]
    P, Q = film(len(rows))
    turn = np.array([side * 0.45, -0.89])                                # подскоки бегут из дальнего угла к зрителю
    go = np.array([np.array([i * STEP[0], j * STEP[1]]) @ turn for i, j in rows])
    begin, loud = 0.015 + (go - go.min()) / 66.0, []
    for k, (i, j) in enumerate(rows):
        z, way, land = hops(begin[k], r.uniform(7.9, 8.5) if k == 0 else r.uniform(1.7, 2.3), g, 0.03 if k == 0 else 0.07)
        lean = 4.0 * np.sin(math.pi * way) * (1.0 if k == 0 else np.cos(math.pi * way))      # край приподнят; у соседей к посадке опускается
        yaw = side * 180.0 * (way - 0.02 * np.sin(2 * math.pi * way) - 1) if k == 0 else np.zeros(N + 2)
        put(P, Q, k, np.stack([np.full(N + 2, i * STEP[0]), np.full(N + 2, j * STEP[1]), REST + z + 0.05 * np.abs(lean)], 1),
            np.array([mul(axis((-turn[1], turn[0], 0), a), flat(b)) for a, b in zip(lean, yaw)]))
        loud.append((land, 1.0 if k == 0 else 0.22, 0.8 * i * STEP[0], k))
        if k == 0:
            hit = land
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": round(hit, 3), "wall": True,
            "path": aimed(P, Q, (-90.0 - side * 8.0, -90.0), (41.0, 47.0), 1.16, **ROWS)}


def reveal(r) -> dict:
    """Ряды лежат логотипом вниз; чехлы волной переворачиваются логотипом вверх, последним и выше всех — главный."""
    g, side, rows = 981.0 / 1.75 ** 2, r.choice((-1, 1)), [(0, 0)] + [(i, j) for j in (1, 0, -1, -2) for i in (-1, 0, 1) if (i, j) != (0, 0)]
    P, Q = film(len(rows))
    order = sorted(range(1, len(rows)), key=lambda k: -rows[k][1] * 1.0 + side * rows[k][0] * 0.45)
    begin, loud = {k: 0.01 + 0.036 * n for n, k in enumerate(order)}, []
    begin[0] = begin[order[-1]] + 0.10
    for k, (i, j) in enumerate(rows):
        z, way, land = hops(begin[k], 7.2 if k == 0 else r.uniform(5.0, 5.6), g, 0.02)
        roll = 180.0 * (1.0 - way)                                       # дальний край идёт вверх и к зрителю
        put(P, Q, k, np.stack([np.full(N + 2, i * STEP[0]), np.full(N + 2, j * STEP[1]), REST + z], 1), np.array([mul(axis((1, 0, 0), a), FLAT) for a in roll]))
        loud.append((land, 1.0 if k == 0 else 0.26, 0.8 * i * STEP[0], k))
        if k == 0:
            hit = land
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": 0, "hit": round(hit, 3), "wall": True,
            "path": aimed(P, Q, (-90.0 - side * 8.0, -90.0), (41.0, 47.0), 1.14, **ROWS)}


def vortex(r) -> dict:
    """Чехлы несутся по кругу, как в вихре, круг сужается — и один за другим они ложатся в стопку."""
    n, way, rest = 6, r.choice((-1, 1)), r.uniform(-14, -8)
    land = np.array([0.42, 0.53, 0.63, 0.72, 0.80, 0.94])
    P, Q = film(n)
    loud, start = [], r.uniform(0, 360)
    for k in range(n):
        u, after = np.clip(1.0 - CLIP / land[k], 0.0, 1.0), np.clip(CLIP - land[k], 0.0, None)
        a = np.radians(start + 60.0 * k + way * r.uniform(205, 225) * land[k] / 0.7 * u)
        far = 12.0 * u ** 0.85
        z = REST + THICK * k + (4.0 + 1.1 * k) * u ** 1.25 + 0.12 * np.abs(np.sin(after * 26.0)) * np.exp(-after / 0.045)
        lean = -13.0 * u ** 0.7                                         # крен внутрь круга, как на вираже; и дальние, и ближние видны сверху
        yaw = rest + r.uniform(-1.6, 1.6) * (k < n - 1) + way * r.uniform(170, 190) * land[k] / 0.7 * u
        put(P, Q, k, np.stack([far * np.cos(a), far * np.sin(a), z - 3.9 * np.sin(np.radians(lean))], 1),
            np.array([mul(axis((-math.sin(b), math.cos(b), 0), c), flat(d)) for b, c, d in zip(a, lean, yaw)]))
        loud.append((land[k], 0.34 + 0.05 * k + 0.41 * (k == n - 1), 0.0, k))
    return {"pos": P, "quat": Q, "hits": taps(loud), "main": n - 1, "hit": float(land[-1]),
            "path": aimed(P, Q, (-104.0, -90.0), (38.0, 42.0), 1.55, sink=0.8)}


MADE = {
    "tower": (tower, "башня чехлов закручена винтом; последний падает сверху — и она встаёт ровно (физика)"),
    "dock": (dock, "четыре чехла слетаются с четырёх сторон, кружась, и в один миг ложатся ровным квадратом"),
    "lift": (lift, "ровные ряды чехлов один за другим улетают вверх, на бумаге остаётся один"),
    "rewind": (rewind, "разбросанные чехлы сами складываются в стопку, последний — главный (физика, обратная съёмка)"),
    "gap": (gap, "в ровных рядах пустое место: чехол падает точно в него, остальные подпрыгивают (физика)"),
    "lens": (lens, "чехол бросили на бумагу от зрителя: перевернулся и лёг логотипом вверх (физика)"),
    "grow": (grow, "под лежащий чехол с боков влетают другие, и под ним вырастает башня"),
    "yank": (yank, "нижний чехол выдернули из стопки, остальные опустились на его место (физика)"),
    "shuffle": (shuffle, "две стопки тасуются в одну, последний — главный"),
    "pause": (pause, "чехол подбросили, время замирает, камера облетает его в воздухе (физика)"),
    "pair": (pair, "два чехла едут навстречу и встречаются ребро к ребру"),
    "reel": (reel, "ряды чехлов несутся навстречу друг другу и встают по очереди, последним — главный"),
    "leap": (leap, "чехлы в ровных рядах подскакивают один за другим; главный лежал не туда — взлетает выше всех, разворачивается и ложится как все"),
    "reveal": (reveal, "ряды лежат логотипом вниз, чехлы один за другим переворачиваются, последним — главный"),
    "vortex": (vortex, "чехлы несутся по кругу, круг сужается, и они один за другим ложатся в стопку"),
    **{w: (functools.partial(made, come=COME[w.split("_")[0]][0], form=FORM[w.split("_")[1]][0]),
           f"чехлы {COME[w.split('_')[0]][1]} и складываются в {FORM[w.split('_')[1]][1]} (физика)") for w in FIT},
}
# очередь на показ: сначала самые сильные (просмотр проб 25.12), соседние — непохожие
LINE = ("tower", "dock", "vortex", "flip_three", "leap", "rewind", "lift", "rain_spiral", "reveal", "lens", "gap", "grow", "reel", "deal_square",
        "yank", "rain_stairs", "shuffle", "pause", "deal_three", "pair", "flip_square", "rain_square")
IDEAS = {w: MADE[w] for w in LINE}
