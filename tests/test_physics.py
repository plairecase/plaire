"""Точный двойник чехла: размеры и сгиб. Звук: настоящий щелчок из дубля, воздух по скорости камеры."""
import math
import shutil

import numpy as np
import pytest

from audio import physics
from render3d import case_v3 as cv


def test_case_matches_owner_model():
    """Размеры — из файла владельца: 76 × 80 × 10 мм, оболочка замкнута (каждое ребро — у двух граней)."""
    p = cv.parts(0.0, None, 0.5, inside=False)
    v, q, st, mat = p["shell"]
    lo, hi = v.min(0), v.max(0)
    assert abs((hi - lo)[0] - 76) < 0.6 and abs((hi - lo)[2] - 80) < 0.1 and abs((hi - lo)[1] - 10) < 0.8
    e = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]]), 1)
    e = e[e[:, 0] != e[:, 1]]
    _, cnt = np.unique(e, axis=0, return_counts=True)
    assert (cnt == 2).all()
    assert st.shape == (len(v), 2) and set(np.unique(mat)) == {0, 1, 2}


def test_case_opens_by_folding():
    """Нижняя створка неподвижна, верхняя уходит на заданный угол; длина листа не меняется."""
    for deg in (0, 45, 98, 180):
        f = cv.Fold(deg, cv.BEND_W)
        x, y, tx, ty = f.frame(np.array([5.0, cv.L - 5.0]))
        turn = math.degrees(math.atan2(ty[1], tx[1]) - math.atan2(ty[0], tx[0])) % 360
        assert abs(turn - (180 - deg)) < 0.5
        s = np.linspace(0, cv.L, 4000)
        px, py, _, _ = f.frame(s)
        assert abs(np.hypot(np.diff(px), np.diff(py)).sum() - cv.L) < 0.2


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_real_magnet_click_is_cut_out_of_footage(tmp_path):
    """Щелчок находится по секунде с допуском, без гула; тихая запись — не щелчок."""
    rng = np.random.default_rng(0)
    n = physics.SR
    t = np.arange(n) / physics.SR
    noise = 0.004 * rng.standard_normal(n) + 0.05 * np.sin(2 * np.pi * 90 * t)
    clip = noise.copy()
    i = int(0.52 * physics.SR)
    clip[i:i + 400] += 0.4 * rng.standard_normal(400) * np.exp(-np.arange(400) / 90)
    a = physics.write(np.stack([clip, clip], 1), tmp_path / "a.wav")
    b = physics.write(np.stack([noise, noise], 1), tmp_path / "b.wav")
    y = physics.recorded_click(a, 0.48)
    assert y is not None and np.abs(y).argmax() < 0.008 * physics.SR and np.abs(y[-500:]).max() < 0.02
    assert physics.recorded_click(b, 0.48) is None


def test_air_follows_the_camera():
    v = np.concatenate([np.zeros(100), np.hanning(100), np.zeros(100)])
    x = physics.air(v, 3.0)
    r = lambda a, b: np.sqrt((x[int(a * physics.SR):int(b * physics.SR)] ** 2).mean())  # noqa: E731
    assert r(1.4, 1.6) > 20 * max(r(0.0, 0.9), r(2.1, 3.0), 1e-9)
