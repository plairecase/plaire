"""Движение чехла для сцен 3D motion (motion_scenes.py) — настоящая физика, MuJoCo.

Владелец 22.12: «Сделай более естественный 3д motion. Посмотри на мои reference где 3д модели». В его образцах предмет
весит: падает, бьётся ребром, качается и встаёт, толкает соседа, долго тормозит. Поэтому поза в каждом кадре — не
пружина и не кривая от руки, а симуляция чехла настоящего размера и веса. Броски ниже найдены перебором (десятки
тысяч попыток): в них чехол сам встаёт на ребро, стопка сама ложится ровно, а логотип остаётся к зрителю.

python -m render3d.motion_bake            — пересчитать render3d/motion/sc_mo_*.npz (нужен mujoco, ~10 с)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from render3d import domino

MOTION = Path(__file__).resolve().parent / "motion"
N, FPS = 75, 30
MID = np.array([0.0, 0.0, 4.0])                                    # середина чехла от его нижнего ребра, см
CLIP = (np.arange(N + 2) - 1) / FPS                                # секунды кадров 0…N+1 (крайние — для смаза)


# ------------------------------------------------------------------ повороты (w, x, y, z)
def mul(p, q) -> np.ndarray:
    w1, x1, y1, z1 = p
    w2, x2, y2, z2 = q
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def axis(a, deg: float) -> np.ndarray:
    """Поворот на deg градусов вокруг оси a."""
    a, r = np.asarray(a, float), math.radians(deg) / 2
    return np.array([math.cos(r), *(math.sin(r) * a / np.linalg.norm(a))])


def spin(q, v) -> np.ndarray:
    """Вектор v после поворота q (и того, и другого — один или пачка)."""
    q = np.asarray(q, float)
    w, (u, v) = q[..., :1], np.broadcast_arrays(q[..., 1:], np.asarray(v, float))
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


FLAT = axis((1, 0, 0), -90)                                        # лежит логотипом вверх, верх чехла — от зрителя


# ------------------------------------------------------------------ симуляция
def _hull(foot: float = 0.5) -> str:
    """Оболочка чехла: кромки, «подушка» в середине; нижнее ребро чуть шире (кромки створок внизу расходятся)."""
    v = []
    for s in (-1, 1):
        v += [(x, s * foot, z) for x, z in ((-3.8, 0), (3.8, 0.7), (3.1, 0))]
        v += [(x, s * domino.LIP, z) for x, z in ((-3.8, 8.0), (3.8, 7.3), (3.1, 8.0))]
        v += [(x, s * 0.5, z) for x, z in ((-2.0, 1.6), (2.4, 1.6), (2.4, 6.4), (-2.0, 6.4))]
    return " ".join(f"{a / 100:.5f}" for p in v for a in p)


def _world(n: int, grip: float, ref: str, step: float = 0.0005, gravity: float = 9.81):
    """n чехлов над столом (без тяжести стола нет). grip — трение, ref — упругость касания."""
    import mujoco
    f = f'friction="{grip} 0.006 0.0001"'
    b = "".join(f'<body pos="0 0 {1 + k}"><freejoint/><geom type="mesh" mesh="case" mass="{domino.MASS}" {f}/></body>' for k in range(n))
    m = mujoco.MjModel.from_xml_string(f"""<mujoco><option timestep="{step}" gravity="0 0 {-gravity}"
 integrator="implicitfast" cone="elliptic" impratio="4"/><default><geom condim="4" solref="{ref}" solimp="0.9 0.97 0.001"/>
 </default><asset><mesh name="case" vertex="{_hull()}"/></asset><worldbody>{f'<geom type="plane" size="4 4 0.1" {f}/>' if gravity else ""}{b}
 </worldbody></mujoco>""")
    return m, mujoco.MjData(m)


def _pose(d, k: int, mid, q, v=(0, 0, 0), w=(0, 0, 0)) -> None:
    """Поставить чехол k: середина mid (см), поворот q, скорость середины v (см/с), вращение w (рад/с, оси мира)."""
    arm = spin(q, MID)
    d.qpos[7 * k:7 * k + 7] = [*((np.asarray(mid, float) - arm) / 100), *q]
    d.qvel[6 * k:6 * k + 6] = [*((np.asarray(v, float) - np.cross(w, arm)) / 100), *spin([q[0], *(-np.asarray(q[1:]))], w)]


def _run(m, d, seconds: float, each=None) -> dict:
    """Время, позы и касания [(t, кто, о кого, импульс)]; каждый новый контакт после 25 мс врозь — отдельный удар."""
    import mujoco
    mujoco.mj_forward(m, d)
    n, dt = m.nbody - 1, m.opt.timestep
    T, P, Q, seen, first, imp, force = [], [], [], {}, {}, {}, np.zeros(6)
    for i in range(int(round(seconds / dt)) + 1):
        t = i * dt
        if each:
            each(t)
        T.append(t)
        P.append(d.qpos.reshape(n, 7)[:, :3] * 100)
        Q.append(d.qpos.reshape(n, 7)[:, 3:].copy())
        mujoco.mj_step(m, d)
        for c in range(d.ncon):
            pair = tuple(sorted((int(m.geom_bodyid[d.contact[c].geom1]), int(m.geom_bodyid[d.contact[c].geom2]))))
            if t - seen.get(pair, -1.0) > 0.025:
                first[pair] = t
                imp[(pair, t)] = 0.0
            seen[pair] = t
            if t - first[pair] < 0.008:
                mujoco.mj_contactForce(m, d, c, force)
                imp[(pair, first[pair])] += abs(force[0]) * dt
    return {"t": np.array(T), "pos": np.array(P), "quat": np.array(Q),
            "hits": sorted((t, pair[1] - 1, pair[0] - 1, v) for (pair, t), v in imp.items())}


def _at(sim: dict, taus) -> tuple[np.ndarray, np.ndarray]:
    """Позы на моменты taus: линейно и по дуге между шагами симуляции."""
    got = [domino.sample({**sim, "flap": np.zeros(len(sim["t"]))}, float(np.clip(t, 0, sim["t"][-1]))) for t in taus]
    return np.array([g[0] for g in got]), np.array([g[1] for g in got])


def _turned(P, Q, yaw: float, to, body: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Весь бросок повернуть и сдвинуть по столу: на ровном столе итог от этого не меняется. Чехол body в конце стоит
    серединой в to (x, y) и повёрнут на yaw градусов."""
    u = spin(Q[-1, body], (1, 0, 0))
    q = axis((0, 0, 1), yaw - math.degrees(math.atan2(u[1], u[0])))
    P, Q = spin(np.broadcast_to(q, Q.shape), P), np.array([[mul(q, b) for b in f] for f in Q])
    mid = P[-1, body] + spin(Q[-1, body], MID)
    return P + np.array([to[0] - mid[0], to[1] - mid[1], 0.0]), Q


def _heard(hits, clock, P, floor: float = 0.05) -> np.ndarray:
    """Удары для звука: (секунда клипа, сила 0…1, панорама −1…1, кто). clock — секунда симуляции → секунда клипа."""
    got = [(clock(t), v, float(np.clip(P[int(np.clip(round(clock(t) * FPS) + 1, 0, N + 1)), k, 0] / 12.0, -1, 1)), k)
           for t, k, _, v in hits if 0 <= clock(t) < N / FPS - 0.05]
    top = max((g[1] for g in got), default=1.0)
    return np.array([(t, (v / top) ** 0.6, x, k) for t, v, x, k in got if (v / top) ** 0.6 > floor]).reshape(-1, 4)


# ------------------------------------------------------------------ сцены
# бросок: высота нижнего ребра, наклоны, вращение (рад/с), скорость вниз (м/с); куда встаёт, поворот, секунда удара
LAND = (
    ((10.5253, -0.2837, -0.2440, -1.4330, 0.2912, -13.5850, -0.8693), (0.0, 0.0), -13.0, 0.66),
    ((12.4166, 0.0184, 0.5721, -2.3085, -2.3947, 6.1059, -0.7295), (-7.9, 9.6), 17.0, 0.26),
    ((13.1338, 0.2435, 0.5395, 0.4613, -1.3398, -8.1154, -2.3377), (8.0, 13.0), -24.0, 1.06),
)
LAND_SLOW = 2.6                                                    # во сколько раз замедлена съёмка


def land() -> dict:
    """Три чехла падают на ребро, подпрыгивают, качаются и сами остаются стоять; первый — главный, он в центре."""
    poses, turns, hits = [], [], []
    for k, ((h, pitch, roll, wx, wy, wz, vz), to, yaw, at) in enumerate(LAND):
        m, d = _world(1, 0.55, "0.004 0.62")
        q = mul(axis((1, 0, 0), math.degrees(pitch)), axis((0, 1, 0), math.degrees(roll)))
        d.qpos[:], d.qvel[:] = [0, 0, h / 100, *q], [0, 0, vz, wx, wy, wz]
        sim = _run(m, d, 0.95)
        up = spin(sim["quat"][-1, 0], (0, 0, 1))[2]
        if up < 0.9998 or np.abs(sim["pos"][-1] - sim["pos"][-200]).max() > 0.02:
            raise RuntimeError(f"чехол {k} не встал: {up:.4f}")
        first = sim["hits"][0][0]
        tau = first + (CLIP - at) / LAND_SLOW
        P, Q = _at(sim, tau)
        w = spin(sim["quat"][0, 0], (wx, wy, wz))
        for f in np.where(tau < 0)[0]:                              # до начала записи — свободный полёт назад
            P[f, 0, 2] = h + 100 * vz * tau[f] - 490.5 * tau[f] ** 2
            Q[f, 0] = mul(axis(w, math.degrees(np.linalg.norm(w) * tau[f])), sim["quat"][0, 0])
        P, Q = _turned(P, Q, yaw, to)
        poses.append(P[:, 0])
        turns.append(Q[:, 0])
        hits += [(t, k, -1, v, first, at) for t, _, _, v in sim["hits"]]
    P, Q = np.stack(poses, 1), np.stack(turns, 1)
    heard = [_heard([h[:4]], lambda t, h=h: h[5] + (t - h[4]) * LAND_SLOW, P) for h in hits]
    top = max(h[3] for h in hits)
    return {"pos": P, "quat": Q, "hits": np.array(sorted((g[0, 0], (h[3] / top) ** 0.6, g[0, 2], g[0, 3]) for g, h in zip(heard, hits)
                                                         if len(g) and (h[3] / top) ** 0.6 > 0.12))}


STACK_SEED, STACK_SLOW, STACK_HIGH = 31, 2.2, 24.0
STACK_LANDS = (None, 0.20, 0.46, 0.72, 0.98, 1.28)                 # секунды клипа, когда ложится каждый; первый уже лежит


def stack(seed: int | None = None) -> dict:
    """Чехлы ложатся стопкой один на другой, последним — главный, логотипом к зрителю."""
    r = np.random.default_rng(STACK_SEED if seed is None else seed)
    n, pre, fall = len(STACK_LANDS), 0.30, math.sqrt(2 * STACK_HIGH / 981.0)
    m, d = _world(n, 0.62, "0.005 0.8")
    start = []
    for k, at in enumerate(STACK_LANDS):
        yaw = r.normal(0, 10) if k < n - 1 else r.normal(-14, 2.5)
        lie = at is None
        a, b = (0, 0) if lie else (r.uniform(-9, 9), r.uniform(-9, 9))
        q = mul(axis((0, 0, 1), yaw), mul(axis((1, 0, 0), a), mul(axis((0, 1, 0), b), FLAT)))
        mid = [r.normal(0, 0.33), r.normal(0, 0.33), 0.52 + 1.0 * k + (0 if lie else STACK_HIGH)]
        w = (0, 0, 0) if lie else (r.uniform(-0.9, 0.9), r.uniform(-0.9, 0.9), r.uniform(-2.5, 2.5))
        start.append([0.0 if lie else pre + at / STACK_SLOW - fall, mid, q, w])
    waits = [True] * n

    def each(t):
        for k in np.where(waits)[0]:                                # ждёт в стороне и начинает падать в свой момент
            if t >= start[k][0]:
                waits[k] = False
                _pose(d, k, start[k][1], start[k][2], w=start[k][3])
            else:
                _pose(d, k, (300 + 100 * k, 300, 200), (1, 0, 0, 0))
    sim = _run(m, d, pre + (N + 2) / FPS / STACK_SLOW, each)
    up = spin(sim["quat"][-1], (0, -1, 0))[:, 2]
    if up.min() < 0.99 or np.abs(sim["pos"][-1] - sim["pos"][-160]).max() > 0.06:
        raise RuntimeError(f"стопка развалилась: {up.round(3)}")
    P, Q = _at(sim, pre + CLIP / STACK_SLOW)
    for k in range(n):                                             # до своего выхода чехол за кадром
        P[pre + CLIP / STACK_SLOW < start[k][0], k] = (0.0, 0.0, 400.0)
    calm = [h for h in sim["hits"] if h[0] > pre * 0.3 and h[2] >= -1 and h[1] > 0]
    return {"pos": P, "quat": Q, "hits": _heard(calm, lambda t: (t - pre) * STACK_SLOW, P, 0.2)}


AIR_SEED, AIR_AT, AIR_PACE = 711233331, 0.72, 1.7                 # секунда первого касания; ход времени после него


def air(seed: int | None = None) -> dict:
    """Замедленная съёмка: чехол плывёт в воздухе, два других подлетают с краёв и мягко толкают его. Вход быстрый, у
    касания время почти останавливается (speed ramp), вся тройка чуть взлетает и опускается, как брошенная."""
    r = np.random.default_rng(AIR_SEED if seed is None else seed)
    m, d = _world(3, 0.45, "0.02 0.6", 0.002, 0.0)
    m.body_mass[1] *= 2.6                                           # главный тяжелее: от толчка не отворачивается
    m.body_inertia[1] *= 2.6

    def put(sign: float = 1.0):
        for k, (mid, q, v, w) in enumerate(first):
            _pose(d, k, mid, q, sign * np.asarray(v), sign * np.asarray(w))
    turn = [axis((0, 0, 1), r.uniform(-26, 26)), axis((0, 1, 0), r.uniform(-34, -16)), axis((1, 0, 0), r.uniform(-12, 12))]
    first = [(np.zeros(3), mul(turn[0], mul(turn[1], turn[2])), np.zeros(3),
              np.array([r.uniform(-.06, .06), r.uniform(-.05, .09), r.uniform(-.22, .22)]))]
    for k, sx in ((1, -1), (2, 1)):
        a, b, c = r.uniform(-48, 48), r.uniform(-38, 38), r.uniform(-22, 22)
        q = mul(axis((0, 0, 1), a), mul(axis((0, 1, 0), b), axis((1, 0, 0), c)))
        v = np.array([-sx * r.uniform(2.0, 3.6), r.uniform(-1.0, .5), sx * r.uniform(-1.8, 1.8)])
        late = .25 + (k == 2) * r.uniform(.15, .5)
        aim = np.array([sx * r.uniform(7.2, 8.8), r.uniform(-1.0, 2.2), sx * r.uniform(-3.6, 3.6)])
        first.append((aim - v * late, q, v, np.array([r.uniform(-.25, .25), r.uniform(-.3, .3), r.uniform(-.4, .4)])))
    put()
    sim = _run(m, d, 3.6)
    put(-1.0)                                                       # подлёт — тот же полёт назад во времени
    back = _run(m, d, 3.4)
    if len({h[1:3] for h in sim["hits"]}) < 2 or back["hits"]:
        raise RuntimeError("чехлы не встретились")
    one = {"t": np.concatenate([-back["t"][:0:-1], sim["t"]]), "pos": np.concatenate([back["pos"][:0:-1], sim["pos"]]),
           "quat": np.concatenate([back["quat"][:0:-1], sim["quat"]])}
    touch, ramp, quick = sim["hits"][0][0], 1.95, 0.17
    tau = touch + AIR_PACE * (CLIP - AIR_AT) - ramp * (np.exp(-CLIP / quick) - math.exp(-AIR_AT / quick))
    got = [domino.sample({**one, "flap": np.zeros(len(one["t"]))}, float(np.clip(t, one["t"][0], one["t"][-1]))) for t in tau]
    P, Q = np.array([g[0] for g in got]), np.array([g[1] for g in got])
    P[..., 2] += (4.0 - 1.5 * (CLIP - 1.15) ** 2)[:, None]
    seen = [h for h in sim["hits"] if h[2] == 0 or h[1] == 0]
    return {"pos": P, "quat": Q, "hits": _heard(seen, lambda t: AIR_AT + (t - touch) / AIR_PACE, P, 0.2)}


SLIDE_SEED, SLIDE_YAW, SLIDE_AT = 190016355, -12.0, 0.62           # секунда толчка


def slide(seed: int | None = None) -> dict:
    """Чехол бросили по столу: скользит, кружится, толкает второй и замирает рядом с ним логотипом к зрителю."""
    r = np.random.default_rng(SLIDE_SEED if seed is None else seed)
    m, d = _world(2, 0.42, "0.004 0.7")
    lies = mul(axis((0, 0, 1), r.uniform(-180, 180)), FLAT)
    far, side = r.uniform(15, 21), r.uniform(-3.4, 3.4)
    q = mul(axis((0, 0, 1), r.uniform(-180, 180)), mul(axis((1, 0, 0), r.uniform(-8, 8)), FLAT))
    w, v = (0, 0, r.uniform(-13, 13)), (-100 * r.uniform(1.25, 1.75), 0, -15)
    _pose(d, 0, (far, side, 1.9), q, v, w)
    _pose(d, 1, (0, 0, 0.51), lies)
    sim = _run(m, d, 0.62)
    up = spin(sim["quat"][-1], (0, -1, 0))[:, 2]
    met = [h for h in sim["hits"] if h[2] == 0]
    if up.min() < 0.997 or not met:
        raise RuntimeError(f"чехлы не легли рядом: {up.round(3)}")
    hit = met[0][0]
    clock = lambda t: SLIDE_AT + (t - hit) * np.where(t < hit, 3.6, 6.0)   # noqa: E731  после толчка время медленнее
    tt = np.linspace(-0.2, 0.62, 3000)
    tau = np.interp(CLIP, clock(tt), tt)
    P, Q = _at(sim, tau)
    for f in np.where(tau < 0)[0]:                                  # подлёт из-за края кадра
        b = mul(axis((0, 0, 1), math.degrees(w[2] * tau[f])), q)
        P[f, 0], Q[f, 0] = np.array([far + v[0] * tau[f], side, 1.9]) - spin(b, MID), b
    P, Q = _turned(P, Q, 0.0, (0.0, 0.0))
    face = spin(Q[-1, 0], (0, 0, 1))                                # верх чехла смотрит от зрителя, поворот — SLIDE_YAW
    turn = axis((0, 0, 1), SLIDE_YAW + math.degrees(math.atan2(face[0], face[1])))
    P, Q = spin(np.broadcast_to(turn, Q.shape), P), np.array([[mul(turn, b) for b in f] for f in Q])
    P -= np.array([*(P[-1, 0] + spin(Q[-1, 0], MID))[:2], 0.0])
    return {"pos": P, "quat": Q, "hits": _heard([h for h in sim["hits"] if h[2] == 0 or h[1] == 0], lambda t: float(clock(t)), P, 0.2)}


# ------------------------------------------------------------------ чехол раскрывается
HINGE = -3.625                                                     # петля, см: поворот вокруг неё переводит створку case_v3.Fold
#                                                                    из закрытой точно в раскрытую
# высота корешка, см; наклоны, °; вращение, рад/с; скорость вниз, м/с — из ~2000 попыток, где обе створки легли в стороны
OPEN_THROW = (11.5573, 4.7785, -4.3221, 0.8425, 0.4573, 2.2514, 1.8713)
OPEN_HIT, OPEN_AT, OPEN_YAW = 0.34, 1.12, 9.0                      # секунды клипа: корешок о стол, створки легли; лежит наискосок, °


def _book() -> str:
    """Чехол из двух створок на петле корешка. Магнит держит их до удара; кожа на сгибе упругая и гасит качание."""
    def half(s: int, x0: float) -> str:
        v = [(x, y, z) for y in (0.10 * s, domino.LIP * s)
             for x, z in ((-3.45, 0.0), (3.8, 0.7), (3.1, 0.0), (3.8, 7.3), (3.1, 8.0), (-3.45, 8.0))]
        v += [(x, 0.5 * s, z) for x, z in ((-2.0, 1.6), (2.4, 1.6), (2.4, 6.4), (-2.0, 6.4))]
        return " ".join(f"{(c - (0 if i else x0)) / 100:.5f}" for p in v for i, c in enumerate(p))
    f, h, m = 'friction="0.45 0.004 0.0001"', HINGE / 100, domino.MASS
    return f"""<mujoco><compiler angle="radian"/><option timestep="0.0005" gravity="0 0 -9.81" integrator="implicitfast"
 cone="elliptic" impratio="4"/><default><geom condim="4" solref="0.005 0.7" solimp="0.9 0.97 0.001"/></default>
 <asset><mesh name="a" vertex="{half(1, 0.0)}"/><mesh name="b" vertex="{half(-1, HINGE)}"/></asset><worldbody>
 <geom type="plane" size="4 4 0.1" {f}/><body name="A" pos="0 0 1"><freejoint/><geom type="mesh" mesh="a" mass="{m * 0.46}" {f}/>
 <geom type="capsule" fromto="{h} 0 0.003 {h} 0 0.077" size="0.00175" mass="{m * 0.08}" {f}/>
 <body name="B" pos="{h} 0 0"><joint name="h" type="hinge" axis="0 0 -1" limited="true" range="0 3.2" stiffness="0.0026"
 springref="{math.radians(72)}" damping="0.00013" frictionloss="0.00008"/><geom type="mesh" mesh="b" mass="{m * 0.46}" {f}/>
 </body></body></worldbody><equality><joint joint1="h" polycoef="0 0 0 0 0" solref="0.002 1"/></equality>
 <contact><exclude body1="A" body2="B"/></contact></mujoco>"""


def _lowest(deg: float, pos, q) -> float:
    """Высота самой низкой точки настоящей сетки чехла (case_v3), раскрытого на deg, см."""
    from render3d import case_v3 as cv
    v = cv.parts(float(deg), None, 0.25, False)["shell"][0].reshape(-1, 3) / 10
    return float((spin(np.broadcast_to(q, (len(v), 4)), v)[:, 2] + pos[2]).min())


def open_book() -> dict:
    """Чехол падает корешком на стол: от удара магнит отпускает, створки раскрываются под своим весом в обе стороны и
    ложатся, внутри — две упаковки. flap — угол раскрытия по кадрам, °."""
    import mujoco
    high, roll, pitch, *w, vz = OPEN_THROW
    m = mujoco.MjModel.from_xml_string(_book())
    d = mujoco.MjData(m)
    q0 = mul(axis((1, 0, 0), pitch), mul(axis((0, 1, 0), roll), axis((0, 1, 0), -90)))     # корешок вниз, лицо к зрителю
    arm, mid = spin(q0, MID), np.array([0.0, 0.0, high + 3.8])
    d.qpos[:8] = [*((mid - arm) / 100), *q0, 0.0]
    d.qvel[:6] = [*(np.array([0, 0, -vz]) - np.cross(w, arm) / 100), *spin([q0[0], *(-q0[1:])], w)]
    mujoco.mj_forward(m, d)
    dt, first, T, P, Q, F, seen, hits, force = m.opt.timestep, None, [], [], [], [], {}, [], np.zeros(6)
    for i in range(int(1.4 / dt)):
        t = i * dt
        T.append(t)
        P.append(d.qpos[:3] * 100)
        Q.append(d.qpos[3:7].copy())
        F.append(math.degrees(d.qpos[7]))
        mujoco.mj_step(m, d)
        for c in range(d.ncon):
            g = int(max(d.contact[c].geom1, d.contact[c].geom2))
            if t - seen.get(g, -1.0) > 0.025:
                hits.append([t, g, 0.0])
            seen[g] = t
            last = next(h for h in reversed(hits) if h[1] == g)
            if t - last[0] < 0.008:
                mujoco.mj_contactForce(m, d, c, force)
                last[2] += abs(force[0]) * dt
        first = first if first is not None or not d.ncon else t
        if first is not None and t - first > 0.004:
            d.eq_active[0] = 0                                      # удар: магнит отпустил
    T, P, Q, F = np.array(T), np.array(P), np.array(Q), np.array(F)
    land = [next(t for t, g, _ in hits if g == k and t > first + 0.1) for k in (1, 3)]      # задняя створка, лицевая
    if F[-1] < 155 or abs(F[-1] - F[-400]) > 0.5 or spin(Q[-1], (0, 1, 0))[2] > -0.95:
        raise RuntimeError(f"чехол не раскрылся: {F[-1]:.0f}°")
    slow = (OPEN_AT - OPEN_HIT) / (max(land) - first)               # замедленная съёмка, около 1 к 3
    tau = first + (CLIP - OPEN_HIT) / slow
    pos, quat, flap = np.zeros((N + 2, 3)), np.zeros((N + 2, 4)), np.zeros(N + 2)
    for f, t in enumerate(tau):
        if t < 0:                                                   # до начала записи — свободный полёт назад
            quat[f] = mul(axis(w, math.degrees(np.linalg.norm(w)) * t), q0)
            pos[f] = mid - (0, 0, 100 * vz * t + 490.5 * t * t) - spin(quat[f], MID)
            continue
        k = min(int(t / dt), len(T) - 2)
        u = t / dt - k
        q = Q[k] * (1 - u) + Q[k + 1] * u * (1 if Q[k] @ Q[k + 1] > 0 else -1)
        pos[f], quat[f], flap[f] = P[k] * (1 - u) + P[k + 1] * u, q / np.linalg.norm(q), max(0.0, F[k] * (1 - u) + F[k + 1] * u)
        if t > first:                                               # петля модели проще сгиба кожи: до 1 мм по высоте
            pos[f, 2] -= min(0.0, _lowest(flap[f], pos[f], quat[f]))
    turn = axis((0, 0, 1), OPEN_YAW)
    pos, quat = spin(np.broadcast_to(turn, quat.shape), pos), np.array([mul(turn, q) for q in quat])
    end = pos[-1] + spin(quat[-1], (HINGE, 0, 4.0))
    pos -= (end[0], end[1], 0.0)                                    # раскрытый лежит серединой в нуле
    loud = {first: 0.8, land[0]: 0.72, land[1]: 1.0}                # громче всех — последняя створка: внутри уже видно всё
    return {"pos": pos[:, None], "quat": quat[:, None], "flap": flap,
            "hits": np.array([(OPEN_HIT + (t - first) * slow, loud[t], 0.0, k) for k, t in enumerate(sorted(loud))])}


TOSS_SEED, TOSS_SLOW, TOSS_YAW = 4084, 3.0, -13.0                  # бросок; во сколько раз замедлен; поворот лежащего в конце, °


def toss(seed: int | None = None) -> dict:
    """Чехол подбросили с бумаги, как монету: два оборота, лёг логотипом вверх, подпрыгнул и затих (day_scenes, sc_st_toss)."""
    r = np.random.default_rng(TOSS_SEED if seed is None else seed)
    m, d = _world(1, 0.55, "0.004 0.62")
    up, w = r.uniform(150, 175), (r.uniform(33, 41), r.uniform(-3.0, 3.0), r.uniform(-3.5, 3.5))
    _pose(d, 0, (0, 0, 0.53), FLAT, (r.uniform(-14, 14), r.uniform(-12, 12), up), w)
    sim = _run(m, d, 0.9)
    if spin(sim["quat"][-1, 0], (0, -1, 0))[2] < 0.9998:
        raise RuntimeError("чехол лёг не логотипом вверх")
    P, Q = _at(sim, np.maximum(CLIP, 0.0) / TOSS_SLOW)
    face = spin(Q[-1, 0], (0, 0, 1))                                # верх чехла в конце смотрит от зрителя, повёрнут на TOSS_YAW
    turn = axis((0, 0, 1), TOSS_YAW + math.degrees(math.atan2(face[0], face[1])))
    P, Q = spin(np.broadcast_to(turn, Q.shape), P), np.array([[mul(turn, b) for b in f] for f in Q])
    P -= np.array([*(P[-1, 0] + spin(Q[-1, 0], MID))[:2], 0.0])
    return {"pos": P, "quat": Q, "hits": _heard([h for h in sim["hits"] if h[0] > 0.2], lambda t: t * TOSS_SLOW, P, 0.12)}


# ------------------------------------------------------------------ волна: ряд стоящих чехлов падает, как домино
WAVE_SLOW = 4.2                                                    # во сколько раз замедлена съёмка


def _row(n: int = 12, step: float = 3.05, x: float = 1.6, y: float = -1.0, bend: float = 34.0) -> list[tuple]:
    """Ряд чехлов дугой от камеры вглубь: (x, y, угол хода)."""
    out = []
    for k in range(n):
        a = math.radians(90 - bend * (k / (n - 1) - 0.35))
        out.append((x, y, a))
        x, y = x + step * math.cos(a), y + step * math.sin(a)
    return out


def _row_world(row: list[tuple]):
    import mujoco
    b = "".join(f'<body pos="{x / 100:.5f} {y / 100:.5f} 0.00020" quat="{math.cos((a - math.pi / 2) / 2):.6f} 0.000000 0.000000 '
                f'{math.sin((a - math.pi / 2) / 2):.6f}"><freejoint/><geom type="mesh" mesh="case" mass="{domino.MASS}" '
                f'friction="0.55 0.004 0.0001"/></body>' for x, y, a in row)
    m = mujoco.MjModel.from_xml_string(f"""<mujoco><compiler angle="radian"/><option timestep="{domino.DT}" gravity="0 0 -9.81"
 integrator="implicitfast" cone="elliptic" impratio="3"/><default><geom condim="4" solref="0.0022 0.62"
 solimp="0.92 0.98 0.0006"/></default><asset><mesh name="case" vertex="{domino._hull()}"/></asset>
 <worldbody><geom name="floor" type="plane" size="3 3 0.1" friction="0.6 0.004 0.0001"/>{b}</worldbody></mujoco>""")
    return m, mujoco.MjData(m)


def wave() -> dict:
    """Первый толкнули пальцем — волна дошла до последнего. Запись для sc_mo_domino и sc_st_wave."""
    import mujoco
    row = _row()
    m, d = _row_world(row)
    way, n = row[0][2], len(row)
    T, P, Q, first, force = [], [], [], {}, np.zeros(6)
    for i in range(int(1.2 / domino.DT)):
        t = i * domino.DT
        d.xfrc_applied[:] = 0
        if t < 0.05:
            push = np.array([math.cos(way), math.sin(way), 0]) * 1.05 * math.sin(math.pi * t / 0.05)
            d.xfrc_applied[1, :3], d.xfrc_applied[1, 3:] = push, np.cross(np.array([0, 0, 0.074]) - (d.xipos[1] - d.xpos[1]), push)
        mujoco.mj_step(m, d)
        for c in range(d.ncon):
            a, b = sorted((int(m.geom_bodyid[d.contact[c].geom1]), int(m.geom_bodyid[d.contact[c].geom2])))
            if a and t - first.setdefault(b, [t, 0.0])[0] < 0.006:       # первый удар по каждому чехлу; о стол — не удар: ряд уже стоит
                mujoco.mj_contactForce(m, d, c, force)
                first[b][1] += abs(force[0]) * domino.DT
        if i % 4 == 0:
            T.append(t)
            P.append(d.xpos[1:] * 100)
            Q.append(d.xquat[1:].copy())
    if len(first) < n - 1:
        raise RuntimeError(f"волна не дошла: {len(first)} из {n - 1}")
    sim, t0 = {"t": np.array(T), "pos": np.array(P), "quat": np.array(Q)}, 0.45 * first[2][0]
    P, Q = _at(sim, np.maximum(t0 + CLIP / WAVE_SLOW, 0.0))
    top = max(v for t, v in first.values() if (t - t0) * WAVE_SLOW < N / FPS)
    hits = [((t - t0) * WAVE_SLOW, v / top, float(np.clip(P[min(int((t - t0) * WAVE_SLOW * FPS) + 1, N), k - 1, 0] / 14.0, -1, 1)))
            for k, (t, v) in sorted(first.items()) if 0 <= (t - t0) * WAVE_SLOW < N / FPS]
    return {"pos": P, "quat": Q, "hits": np.array(hits)}


SCENES = {"sc_mo_land": land, "sc_mo_stack": stack, "sc_mo_air": air, "sc_mo_slide": slide, "sc_mo_open": open_book, "sc_mo_domino": wave,
          "sc_st_toss": toss}


def main() -> int:
    MOTION.mkdir(exist_ok=True)
    for shot, f in SCENES.items():
        got = f()
        np.savez_compressed(MOTION / f"{shot}.npz", **{k: np.asarray(v, np.float32) for k, v in got.items()})
        print(f"  {shot}: {got['pos'].shape[1]} чехлов, ударов {len(got['hits'])}, первый на "
              f"{got['hits'][0, 0]:.2f} с, самый сильный на {got['hits'][got['hits'][:, 1].argmax(), 0]:.2f} с", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
