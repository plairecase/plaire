"""Физика цепочки чехлов (движок MuJoCo, Google DeepMind, лицензия Apache-2.0) и карта времени под музыку.

Чехлы стоят вдоль кривой, первый толкают, волна доходит до раскрытого чехла: последний чехол толкает его створку,
магнит притягивает её — щелчок. Симуляция настоящая (масса, трение, удары), а время ролика подогнано под трек:
каждый удар приходится на долю (8-е → 16-е → 32-е), щелчок — на сильную долю (дроп). Скорость между ударами меняется
плавно, поэтому выглядит как замедленная съёмка, которая разгоняется.

Координаты — сантиметры: x вправо, y от камеры вглубь, z вверх. Без Blender; проверяется тестами.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

W, H, T = 7.6, 8.0, 1.0                    # чехол, см
LIP = 0.29                                 # половина толщины кромки
MASS = 0.042                               # кг: экокожа с двумя презервативами внутри (для ударов важен порядок)
MAG_DEG = 9.0                              # дальность притяжения магнита, градусы створки
DT = 0.00025


def heart(side: float = 22.0, theta: float = 184.0, r: float = 10.8, cleft: float = 7.6, deg: float = -47.0,
          extra: float = 5.12) -> tuple:
    """Дуги сердца от острия назад к первому чехлу: прямая, доля, ложбинка, доля, прямая. Числа подобраны так, что
    сердце симметрично, а первый чехол стоит в 1.4 см от раскрытого (ближе — их выталкивает друг из друга)."""
    phi = 2 * (theta - (180 + deg))                                # в середине ложбинки ход — строго вбок
    lobe = (math.radians(theta) * r, -theta)
    return (side, 0.0), lobe, (math.radians(phi) * cleft, phi), lobe, (side + extra, 0.0)


@dataclass
class Layout:
    """Расстановка: кривая задана от створки раскрытого чехла назад к первому — (длина, поворот) дуг, см и градусы.
    По умолчанию — сердце, раскрытый чехол — его остриё."""
    arcs: tuple = field(default_factory=heart)
    final: tuple = (-3.0, 3.0)             # середина корешка раскрытого чехла
    final_deg: float = -47.0               # поворот: ось «корешок → край створки»
    gap_last: float = 6.3                  # от последнего стоящего чехла до створки (накрывает только корешок)
    n: int = 39                            # стоящих чехлов
    tight: float = 0.5                     # на крутых поворотах чехлы ближе друг к другу (0 — шаг одинаковый)
    open_deg: float = 98.0


# ------------------------------------------------------------------ кривая
def curve(lay: Layout, step: float = 0.05):
    """Плавная кривая из дуг, конец — по нормали к створке. → (точки от первого чехла, углы хода, длина)."""
    a = math.radians(lay.final_deg)
    end = np.array(lay.final) - np.array([math.cos(a), math.sin(a)]) * lay.gap_last
    k = []
    for ln, turn in lay.arcs:
        k += [math.radians(turn) / ln] * int(round(ln / step))
    k = np.array(k)
    w = np.hanning(int(5.0 / step) | 1)                            # кривизна меняется плавно (чехлы не «ломаются»)
    k = np.convolve(np.pad(k, len(w) // 2, mode="edge"), w / w.sum(), mode="valid")
    head = a + math.pi + np.concatenate([[0], np.cumsum(k) * step])
    x = end[0] + np.concatenate([[0], np.cumsum(np.cos(head[:-1])) * step])
    y = end[1] + np.concatenate([[0], np.cumsum(np.sin(head[:-1])) * step])
    xy = np.stack([x, y], -1)[::-1]
    ang = (head[::-1] + math.pi + math.pi) % (2 * math.pi) - math.pi
    return xy, ang, (len(xy) - 1) * step


def place(lay: Layout):
    """(x, y, угол хода) для каждого стоящего чехла; последний — ровно в gap_last от створки. На крутых поворотах
    шаг меньше (tight), чтобы падающий чехол точно достал соседа."""
    xy, ang, length = curve(lay)
    turn = np.abs(np.gradient(np.unwrap(ang))) / 0.05               # кривизна, рад/см
    dens = np.cumsum(1 + lay.tight * turn / (1 / 6.0))
    dens = (dens - dens[0]) / (dens[-1] - dens[0]) * (lay.n - 1)
    i = np.round(np.interp(np.arange(lay.n), dens, np.arange(len(xy)))).astype(int)
    return np.column_stack([xy[i], ang[i]]), length / (lay.n - 1)


# ------------------------------------------------------------------ симуляция
def _hull() -> str:
    """Выпуклая оболочка чехла: кромка ±0.29 см по контуру, «подушка» ±0.5 см в середине. Оси: x ширина, y толщина."""
    v = []
    for sy in (-LIP, LIP):
        for x, z in ((-3.8, 0), (3.8, 0.7), (3.1, 0), (3.8, 7.3), (3.1, 8.0), (-3.8, 8.0)):
            v.append((x, sy, z))
    for sy in (-0.5, 0.5):
        for x, z in ((-2.0, 1.6), (2.4, 1.6), (2.4, 6.4), (-2.0, 6.4)):
            v.append((x, sy, z))
    return " ".join(f"{a / 100:.5f}" for p in v for a in p)


def model_xml(lay: Layout, poses) -> str:
    fa = math.radians(lay.final_deg)
    bodies = []
    for k, (x, y, a) in enumerate(poses):
        # лицо чехла (−y модели) смотрит назад по ходу: после падения лежит лицом вверх
        yaw = a - math.pi / 2
        bodies.append(
            f'<body name="c{k}" pos="{x / 100:.5f} {y / 100:.5f} 0.0002" euler="0 0 {yaw:.6f}"><freejoint/>'
            f'<geom type="mesh" mesh="case" mass="{MASS}" contype="1" conaffinity="3" '
            f'friction="0.55 0.004 0.0001"/></body>')
    fx, fy = lay.final[0] / 100, lay.final[1] / 100
    # раскрытый чехол: нижняя створка лежит, верхняя — на петле у корешка
    flap = (f'<body name="flap" pos="0.005 0 0.005"><joint name="hinge" type="hinge" axis="0 1 0" damping="0.00004" '
            f'frictionloss="0.0004" armature="0.0000004" limited="true" range="-1.6 1.5708"/>'
            f'<geom name="flap" type="box" size="0.0019 0.04 0.0355" pos="-0.0031 0 0.0355" mass="{MASS / 2.4:.4f}" '
            f'contype="2" conaffinity="0" friction="0.35 0.004 0.0001"/></body>')
    final = (f'<body name="final" pos="{fx:.5f} {fy:.5f} 0" euler="0 0 {fa:.6f}">'
             f'<geom type="box" size="0.0355 0.04 0.0019" pos="0.0405 0 0.0019" friction="0.5 0.004 0.0001"/>'
             f'<geom type="cylinder" size="0.0039 0.04" pos="0.005 0 0.0045" euler="1.5708 0 0"/>{flap}</body>')
    return f"""<mujoco><compiler angle="radian"/><option timestep="{DT}" gravity="0 0 -9.81" integrator="implicitfast"
 cone="elliptic" impratio="3"/><default><geom condim="4" solref="0.0022 0.9" solimp="0.92 0.98 0.0006"/></default>
 <asset><mesh name="case" vertex="{_hull()}"/></asset>
 <worldbody><geom name="floor" type="plane" size="3 3 0.1" friction="0.6 0.004 0.0001"/>
 {''.join(bodies)}{final}</worldbody></mujoco>"""


def simulate(lay: Layout, seconds: float = 2.6, push: float = 1.05) -> dict:
    """→ время, позы чехлов (точка нижнего ребра, кватернион), угол створки, удары [(t, k, импульс)]."""
    import mujoco
    poses, step = place(lay)
    m = mujoco.MjModel.from_xml_string(model_xml(lay, poses))
    d = mujoco.MjData(m)
    n = lay.n
    hinge = m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, "hinge")]
    hv = m.jnt_dofadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, "hinge")]
    bid = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"c{k}") for k in range(n)]
    fb = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "flap")
    owner = {b: k for k, b in enumerate(bid)}
    owner[fb] = n
    # створка: 0 — вертикально, +90° — закрыта (ось y корешка)
    q_open = -(math.radians(lay.open_deg) - math.pi / 2)
    d.qpos[hinge] = q_open
    a0 = poses[0, 2]
    dof0 = m.jnt_dofadr[m.body_jntadr[bid[0]]]
    d.qvel[dof0 + 3:dof0 + 6] = [-math.sin(a0) * 0, 0, 0]
    steps = int(seconds / DT)
    every = 4
    rec_t, rec_p, rec_q, rec_a = [], [], [], []
    seen: dict = {}
    force = np.zeros(6)
    closed_at = None
    imp: dict = {}
    for i in range(steps):
        t = i * DT
        d.xfrc_applied[bid[0]] = 0
        if t < 0.05:                                                # толчок пальцем в верх первого чехла
            f = push * math.sin(math.pi * t / 0.05)
            r = np.array([0, 0, 0.074])
            fv = np.array([math.cos(a0), math.sin(a0), 0]) * f
            com = d.xipos[bid[0]] - d.xpos[bid[0]]
            d.xfrc_applied[bid[0], :3] = fv
            d.xfrc_applied[bid[0], 3:] = np.cross(r - com, fv)
        ang = math.pi / 2 - d.qpos[hinge]                           # угол раскрытия, рад
        # сгиб кожи держит створку раскрытой, пока её не толкнул последний чехол; у закрытия тянет магнит
        if (n - 1, n) not in seen:
            d.qpos[hinge], d.qvel[hv] = q_open, 0.0
            tq = 0.0
        elif closed_at is None:
            tq = 0.035 * math.exp(-max(math.degrees(ang), 0.0) / MAG_DEG)
        else:
            tq = 0.05
        d.qfrc_applied[hv] = tq
        mujoco.mj_step(m, d)
        if closed_at is None and math.pi / 2 - d.qpos[hinge] < math.radians(2.5):
            closed_at = t
        for c in range(d.ncon):
            con = d.contact[c]
            b1, b2 = m.geom_bodyid[con.geom1], m.geom_bodyid[con.geom2]
            k1, k2 = owner.get(b1), owner.get(b2)
            if k1 is None or k2 is None or k1 == k2:
                continue
            key = (min(k1, k2), max(k1, k2))
            if key not in seen:
                seen[key] = t
                imp[key] = 0.0
            if t - seen[key] < 0.006:
                mujoco.mj_contactForce(m, d, c, force)
                imp[key] += abs(force[0]) * DT
        if i % every == 0:
            rec_t.append(t)
            rec_p.append(d.xpos[bid].copy())
            rec_q.append(d.xquat[bid].copy())
            rec_a.append(math.degrees(math.pi / 2 - d.qpos[hinge]))
    hits = [(seen[(k, k + 1)], k + 1, imp[(k, k + 1)]) for k in range(n) if (k, k + 1) in seen]
    return {"t": np.array(rec_t), "pos": np.array(rec_p) * 100, "quat": np.array(rec_q),
            "flap": np.clip(np.array(rec_a), 0.0, 180.0), "hits": hits, "closed": closed_at, "step": step,
            "poses": poses}


# ------------------------------------------------------------------ время ролика
def rhythm(n_hits: int, beat: float, beats: float = 8.0, tail: float = 0.5) -> list[float]:
    """Времена ударов (с от начала): 8-е → 16-е → 32-е, последний удар (в створку) — за tail доли до щелчка."""
    left = beats - tail
    e = 3                                                           # восьмые в начале — видно каждое падение
    # сколько 16-х (a) и 32-х (b): a + b = n − e, a/4 + b/8 = left − e/2
    rest = left - e * 0.5
    b = int(round(8 * (n_hits - e - 4 * rest) / 4))
    a = n_hits - e - b
    if a < 0 or b < 0:
        raise ValueError("не укладывается в такты: поменяйте число чехлов")
    t, out = 0.0, []
    for dur, k in ((0.5, e), (0.25, a), (0.125, b)):
        for _ in range(k):
            t += dur
            out.append(t * beat)
    return out


def _pchip(x, y):
    """Монотонная гладкая интерполяция (Фритч — Карлсон)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    h, dl = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    m[0], m[-1] = dl[0], dl[-1]

    def f(q):
        q = np.asarray(q, float)
        i = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(h) - 1)
        s = (q - x[i]) / h[i]
        return ((1 + 2 * s) * (1 - s) ** 2 * y[i] + s * (1 - s) ** 2 * h[i] * m[i]
                + s ** 2 * (3 - 2 * s) * y[i + 1] + s ** 2 * (s - 1) * h[i] * m[i + 1])
    return f


def time_map(sim: dict, hit_times: list[float], click: float, start_tau: float | None = None):
    """Функция: время ролика → время симуляции. Удары — в hit_times, закрытие — в click, дальше — как в жизни."""
    tau = [h[0] for h in sim["hits"]]
    if len(tau) != len(hit_times):
        raise ValueError(f"ударов {len(tau)}, времён {len(hit_times)}")
    t0 = start_tau if start_tau is not None else max(tau[0] - 0.062, 0.0)
    x = [0.0] + list(hit_times) + [click]
    y = [t0] + tau + [sim["closed"]]
    f = _pchip(x, y)
    end = sim["closed"]

    def g(t):
        t = np.asarray(t, float)
        return np.where(t <= click, f(np.minimum(t, click)), end + (t - click) * 0.8)
    return g


def _smooth01(t):
    t = np.clip(np.asarray(t, float), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _slerp(q0, q1, u):
    d = np.sum(q0 * q1, -1, keepdims=True)
    q1 = np.where(d < 0, -q1, q1)
    q = q0 * (1 - u) + q1 * u
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def sample(sim: dict, tau) -> tuple:
    """Позы в момент симуляции tau (линейно / slerp между записями)."""
    t = sim["t"]
    i = int(np.clip(np.searchsorted(t, tau) - 1, 0, len(t) - 2))
    u = float(np.clip((tau - t[i]) / (t[i + 1] - t[i]), 0, 1))
    p = sim["pos"][i] * (1 - u) + sim["pos"][i + 1] * u
    q = _slerp(sim["quat"][i], sim["quat"][i + 1], u)
    return p, q, float(sim["flap"][i] * (1 - u) + sim["flap"][i + 1] * u)


def film(lay: Layout | None = None, beat: float = 0.6153, beats: float = 8.0, hold: float = 1.6, fps: int = 30,
         sim: dict | None = None, lead: float = 0.045) -> dict:
    """Позы по кадрам ролика: frames × чехлы. Кадр 0 — первый чехол уже падает. click — дроп музыки; магнит (snap)
    щёлкает на lead раньше: в тишине перед дропом его слышно, под ударом — нет."""
    lay = lay or Layout()
    sim = sim or simulate(lay)
    if sim["closed"] is None or len(sim["hits"]) != lay.n:
        raise RuntimeError(f"цепочка не дошла: ударов {len(sim['hits'])} из {lay.n}, щелчок {sim['closed']}")
    click = beats * beat
    hits = rhythm(lay.n, beat, beats)
    snap = click - lead
    f = time_map(sim, hits, snap, 0.35 * sim["hits"][0][0])           # первый кадр — чехол уже наклонился
    n = int(round((click + hold) * fps))
    P, Q, A = [], [], []
    for k in range(n):
        p, q, a = sample(sim, float(f(k / fps)))
        P.append(p)
        Q.append(q)
        A.append(a)
    ev = [{"t": round(t, 4), "k": h[1], "imp": round(h[2], 6),
           "x": round(float(sim["poses"][min(h[1], lay.n - 1), 0]), 2),
           "y": round(float(sim["poses"][min(h[1], lay.n - 1), 1]), 2)} for t, h in zip(hits, sim["hits"])]
    return {"fps": fps, "pos": np.array(P), "quat": np.array(Q), "flap": np.array(A), "events": ev,
            "click": round(click, 4), "snap": round(snap, 4), "layout": lay, "step": sim["step"], "poses": sim["poses"]}


def save(fm: dict, path: Path) -> None:
    lay = fm["layout"]
    meta = {"fps": fm["fps"], "events": fm["events"], "click": fm["click"], "snap": fm["snap"], "final": lay.final,
            "final_deg": lay.final_deg, "open_deg": lay.open_deg, "n": lay.n, "step": fm["step"]}
    np.savez_compressed(path, pos=fm["pos"].astype(np.float32), quat=fm["quat"].astype(np.float32),
                        flap=fm["flap"].astype(np.float32), poses=fm["poses"], meta=json.dumps(meta))


def load(path: Path) -> dict:
    z = np.load(path, allow_pickle=False)
    return {"pos": z["pos"], "quat": z["quat"], "flap": z["flap"], "poses": z["poses"], **json.loads(str(z["meta"]))}
