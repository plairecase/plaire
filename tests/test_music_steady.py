"""Владелец 19.12: «в момент музыка тормозит» — короткий звук не крутим по кругу, кусок трека — с ровным темпом."""
import random

import numpy as np
import pytest


def _clicks(path, times, sr=22050, dur=60.0, loud=None):
    sf = pytest.importorskip("soundfile")
    y = np.zeros(int(sr * dur), dtype=np.float32)
    k = np.exp(-np.linspace(0, 40, int(0.08 * sr))) * np.sin(2 * np.pi * 180 * np.arange(int(0.08 * sr)) / sr)
    for t in times:
        i = int(t * sr)
        g = loud(t) if loud else 0.5
        y[i:i + len(k)] += (g * k[: len(y) - i]).astype(np.float32)
    sf.write(path, y, sr)


def test_window_skips_braking_part(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    ib = 0.5                                                   # 120 BPM
    times, t = [], 0.0
    while t < 59.5:
        times.append(t)
        # 30–36 с: «тормоз» — доли растягиваются, потом снова ровно
        t += ib * (1.0 + 0.25 * (30.0 <= t < 36.0))
    loud = lambda t: 0.9 if 22.0 <= t < 40.0 else 0.4         # noqa: E731 — самый яркий кусок — вокруг тормоза
    p = tmp_path / "brake.wav"
    _clicks(p, times, loud=loud)
    tr = music.analyze(p, 13.0, random.Random(0))
    a, b = tr.start_s, tr.start_s + 14.0
    assert tr.steady and (b <= 30.0 or a >= 37.0), (a, b)


def test_short_sound_marked_looped(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    p = tmp_path / "short.wav"
    _clicks(p, [i * 0.5 for i in range(20)], dur=10.0)
    assert music.analyze(p, 15.0, random.Random(0)).looped
