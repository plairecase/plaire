"""24.12: у трека с синкопами нейросеть приняла удары за доли — склейки и щелчок шли мимо ритма. Теперь — ровная сетка по звуку."""
import random

import numpy as np
import pytest

from audio import beat_grid as bg

SR, BEAT = 22050, 0.48                                         # 125 ударов в минуту
HITS = (0, 3, 6, 9, 12)                                        # синкопы: удары на шестнадцатых, в долях из них только 0 и 12


def _sound(times, dur, seed=1):
    rng = np.random.default_rng(seed)
    y = rng.normal(0, 0.002, int(dur * SR)).astype(np.float32)
    for t, g in times:
        i = int(t * SR)
        w = np.exp(-np.arange(2200) / 300) * (np.sin(2 * np.pi * 70 * np.arange(2200) / SR) + 0.4 * rng.normal(0, 1, 2200))
        y[i:i + 2200] += (g * w[: len(y) - i]).astype(np.float32)
    return y


def _song(dur=30.0, start=0.3):
    out, bar = [], 0
    while start + (bar + 1) * 4 * BEAT < dur:
        out += [(start + bar * 4 * BEAT + h * BEAT / 4, 0.9 if h == 0 else 0.6) for h in HITS]
        bar += 1
    return out


def _off(x, start=0.3, step=BEAT):
    """Насколько время x мимо ближайшей доли, с."""
    u = (x - start) / step
    return abs(u - round(u)) * step


def test_rough_tells_a_broken_grid_from_a_live_one():
    even = [i * 0.5 + (0.02 if i % 3 else 0.0) for i in range(60)]
    assert not bg.rough(even) and not bg.rough([]) and not bg.rough([1.0])
    assert not bg.rough([x for i, x in enumerate(even) if i % 20])           # редкая пропущенная доля — не поломка
    assert bg.rough([t for t, _ in _song()])                                 # доли = сами удары на синкопах


def test_even_grid_finds_the_beat_under_syncopated_hits():
    pytest.importorskip("librosa")
    song = _song()
    hits = [t for t, _ in song]
    beats, downs, fine = bg.smooth(_sound(song, 30.0), SR, hits, hits[::5])
    assert fine and abs(np.median(np.diff(beats)) - BEAT) < 0.002
    assert max(_off(b) for b in beats) < 0.04                                # каждая доля — в ритме до конца трека
    assert max(_off(d, step=4 * BEAT) for d in downs) < 0.04 and set(downs) <= set(beats)     # и такт начинается с первой


def test_live_grid_is_left_alone_and_noise_has_no_grid():
    pytest.importorskip("librosa")
    even = [round(0.1 + i * 0.5, 3) for i in range(58)]
    assert bg.smooth(None, SR, even, even[::4]) == (even, even[::4], True)    # звук даже не разбирается
    rng = np.random.default_rng(4)
    odd = [float(t) for t in np.cumsum(rng.uniform(0.12, 0.6, 80)) if t < 29]
    beats, _, fine = bg.smooth(_sound([(t, 0.8) for t in odd], 30.0), SR, odd, odd[::4])
    assert not fine and beats == odd


def test_track_plays_on_the_even_grid(tmp_path, monkeypatch):
    pytest.importorskip("librosa")
    sf = pytest.importorskip("soundfile")
    from audio import music
    song = _song(40.0)
    hits = [round(t, 3) for t, _ in song]
    p = tmp_path / "song.wav"
    sf.write(p, _sound(song, 40.0), SR)
    monkeypatch.setattr(bg, "track", lambda y, sr: (hits, hits[::5]))
    cache = {}
    tr = music.analyze(p, 10.0, random.Random(0), cache=cache, neural=True)
    assert tr.even and not tr.rough and abs(tr.bpm - 125.0) < 0.6 and cache["beats"] == hits      # в кэше — ответ сети
    assert _off(tr.start_s, step=4 * BEAT) < 0.04 and max(_off(tr.start_s + b) for b in tr.beats) < 0.04
    odd = [round(float(t), 3) for t in np.cumsum(np.random.default_rng(4).uniform(0.12, 0.6, 140)) if t < 39]
    sf.write(p, _sound([(t, 0.8) for t in odd], 40.0), SR)
    monkeypatch.setattr(bg, "track", lambda y, sr: (odd, odd[::4]))
    tr = music.analyze(p, 10.0, random.Random(0), cache={}, neural=True)
    assert tr.rough and not tr.even                              # такой трек монтаж откладывает (scripts/make_videos)
