"""Чехол для физики (движок MuJoCo, Google DeepMind, лицензия Apache-2.0): размеры, масса, выпуклая оболочка и поза
между шагами симуляции. Сами сцены записывает motion_bake.py. Координаты — сантиметры."""
from __future__ import annotations

import numpy as np

LIP = 0.29                                 # половина толщины кромки
MASS = 0.042                               # кг: экокожа с двумя презервативами внутри (для ударов важен порядок)
DT = 0.00025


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
