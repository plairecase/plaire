"""Фильм с физикой: геометрия двойника, расстановка, время под музыку, звук ударов, титры."""
import math
import shutil

import numpy as np
import pytest

from audio import physics
from render3d import case_v3 as cv
from render3d import domino, domino_film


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


def test_heart_is_symmetric_and_clear():
    lay = domino.Layout()
    p, step = domino.place(lay)
    assert len(p) == 39 and 3.0 < step < 4.0
    assert abs(p[:, 0].min() + p[:, 0].max() - 2 * -0.41) < 1.0      # ось сердца — через чехол-остриё
    d = np.hypot(p[:, None, 0] - p[None, :, 0], p[:, None, 1] - p[None, :, 1])
    far = np.abs(np.subtract.outer(np.arange(39), np.arange(39))) > 6
    assert d[far].min() > 7.6                                        # витки не задевают друг друга


def test_rhythm_lands_on_the_drop():
    beat = 0.6153
    t = domino.rhythm(39, beat)
    assert len(t) == 39 and all(b > a for a, b in zip(t, t[1:]))
    assert abs(t[-1] - 7.5 * beat) < 1e-9                            # толчок створки за полдоли до щелчка
    grid = np.array(t) / beat * 8
    assert np.abs(grid - np.round(grid)).max() < 1e-6                # каждый удар — на сетке 1/32


def _film():
    ev = [{"t": t, "k": k + 1, "imp": 0.007, "x": 0.0, "y": 0.0} for k, t in enumerate(domino.rhythm(39, 0.6153))]
    p, _ = domino.place(domino.Layout())
    lay = domino.Layout()
    n = 295
    return {"events": ev, "click": 8 * 0.6153, "snap": 8 * 0.6153 - 0.045, "poses": p, "final": lay.final, "final_deg": lay.final_deg, "n": 39,
            "pos": np.zeros((n, 39, 3)), "open_deg": 98.0}


def test_camera_keeps_the_wave_in_frame():
    film = _film()
    P, T, L, foc = domino_film.camera_path(film, 295)
    assert np.isfinite(P).all() and np.isfinite(T).all() and foc.min() > 10
    for e in film["events"][3:38]:
        f = int(round(e["t"] * 30))
        d = (T[f] - P[f]) / np.linalg.norm(T[f] - P[f])
        r = np.cross(d, [0, 0, 1])
        r /= np.linalg.norm(r)
        q = np.append(film["poses"][e["k"]][:2], 4.0) - P[f]              # чехол, по которому пришёлся удар
        half = 36 / L[f] * 9 / 16
        x = 0.5 + (q @ r) / (q @ d) / half
        assert 0.2 < x < 0.8, (e["t"], x)
        if e["t"] < 3.3:                                                  # волна бежит перед закатом: солнце в кадре
            az = np.degrees(np.arctan2(d[1], d[0]))
            assert abs(np.tan(np.radians(domino_film.SKY_AZ - az))) < half / 2 * 0.9, (e["t"], az)
    speed = np.linalg.norm(np.diff(P, axis=0), axis=1)
    assert np.abs(np.diff(speed)).max() < 0.8                        # без рывков


def test_ending_shows_the_whole_heart_under_the_sunset():
    """Финал: сердце целиком в кадре, логотип и сайт — внутри него, над сердцем — горизонт и солнце."""
    from render3d import film_cut
    film = _film()
    cam = film_cut.Camera(film)
    p = film["poses"][:, :2]
    ring = np.array([[x, y, 1.0] for x, y in p])
    for t in (7.6, 9.8):
        q = cam.project(t, ring) / [film_cut.W, film_cut.H]
        assert 0.05 < q[:, 0].min() and q[:, 0].max() < 0.95 and 0.40 < q[:, 1].min() and q[:, 1].max() < 0.84
        P, T, L = cam.at(t)
        d = (T - P) / np.linalg.norm(T - P)
        tilt = math.degrees(math.asin(-d[2]))
        half = math.degrees(math.atan(18 / L))
        assert half * 0.55 < tilt < half * 0.95                          # горизонт в верхней части кадра
        assert abs(domino_film.SKY_END - math.degrees(math.atan2(d[1], d[0]))) < math.degrees(math.atan(10.125 / L)) * 0.8


def test_taps_sound_exactly_on_hits():
    film = _film()
    beat = 0.6153
    x = physics.chain(film["events"], film["snap"], 16 * beat, beat)
    assert len(x) == round(16 * beat * physics.SR)
    e = np.abs(x).max(1)
    for ev in film["events"][:12]:
        i = int(ev["t"] * physics.SR)
        assert e[i - 480:i + 960].max() > 4 * e[max(i - 3000, 0):i - 700].max() * (0.0 if ev["t"] < 0.1 else 0.5)
    i = int(film["snap"] * physics.SR)
    assert e[i - 200:i + 600].max() == pytest.approx(e.max(), rel=0.25)      # щелчок — самое громкое событие
    assert e[int(8.6 * beat * physics.SR):].max() < 0.2 * e.max()            # после щелчка — тихо


def test_mix_is_platform_loud():
    film = _film()
    beat = 0.6153
    fx = physics.chain(film["events"], film["snap"], 16 * beat, beat)
    x = physics.mix(None, fx, 0.0, 16 * beat, film["click"], film["snap"])
    assert abs(physics.lufs(x) + 14) < 1.5 and np.abs(x).max() <= 10 ** (-1.5 / 20) + 1e-3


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


def test_counter_shows_the_real_number_of_cases(tmp_path, monkeypatch):
    from PIL import Image
    from render3d import film_cut
    Image.new("RGBA", (400, 100), (255, 255, 255, 255)).save(tmp_path / "logo.png")
    monkeypatch.setattr(film_cut, "LOGO", tmp_path / "logo.png")              # логотип в репозитории не лежит
    tt = film_cut.Titles(_film())
    assert tt.total == 40 and tt.count(0.0) == 0
    assert tt.count(tt.ev[0]) == 1 and tt.count(tt.ev[20]) == 21
    assert tt.count(tt.click) == 40


def test_physics_runs_through():
    pytest.importorskip("mujoco")
    fm = domino.film()
    assert len(fm["events"]) == 39 and fm["flap"][0] > 97 and fm["flap"][-1] < 1.5
    k = int(np.argmax(fm["flap"] < 1.5))                                      # закрылся — на щелчок, к дропу уже лежит
    assert abs(k / 30 - fm["snap"]) < 1 / 30 and fm["click"] - fm["snap"] == pytest.approx(0.045, abs=1e-3)
    assert np.abs(fm["pos"][-1] - fm["pos"][-30]).max() < 0.05                # к концу всё лежит
