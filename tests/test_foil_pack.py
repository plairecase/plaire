"""Нутро чехла (владелец 22.12: «исправь фантик презерватива на более реалистичный вариант»): размеры с его кадров,
ничего ни сквозь что не проходит, снаружи закрытый чехол прежний."""
import numpy as np
import pytest

from render3d import case_v3 as cv, foil_pack as fp


# середина, разброс и наибольший размер наружной поверхности закрытого чехла, мм (x, y, z) — как до правки нутра 22.12
OUTSIDE = [(0.291, 0.006, 40.0),
           (21.81, 4.314, 23.098),
           (37.965, 5.174, 79.7)]


@pytest.fixture(scope="module")
def opened():
    return cv.parts(168.0, None, 0.25)


def test_window_is_the_one_from_the_owners_frames():
    p = fp.outline()
    assert np.allclose(np.abs(p).max(0), (fp.OVAL_S, fp.NOTCH_Z), atol=0.15)             # 42 мм поперёк, 64.6 с выемками
    assert np.abs(fp.window(p[:, 0], p[:, 1])).max() < 0.02                              # край — ноль расстояния
    assert fp.window(0, 0) < -5 and fp.window(0, 33) > 0 and fp.window(12, 30) > 0       # овал и выемка, не прямоугольник
    a = p[np.abs(p[:, 0]) > fp.NOTCH_S + fp.FILLET]
    assert np.abs(a[:, 1]).max() < fp.OVAL_Z


def _grid(key):
    q = fp.PACKS[key]
    a = np.arange(0, fp.OVAL_S - q["edge"], 0.1)
    z = np.arange(-q["half"] + 1, q["half"] - 1, 0.1)
    return q, *np.meshgrid(a, z, indexing="ij")


@pytest.mark.parametrize("key", list(fp.PACKS))
def test_pack_lies_on_the_strap_and_under_the_lining(key):
    q, A, Z = _grid(key)
    u, d = fp.pack_top(key, A, Z), fp.window(q["edge"] + A, Z)
    see = d < -0.5
    assert (u - fp.strap_top(q["edge"] + A, cv.H / 2 + Z))[see].min() > 0.02             # рубчик фольгу не протыкает
    assert u[d > 0.4].max() < cv.HALF                                                    # за краем окошка — под кожей
    assert 0.5 < np.ptp(u[see]) < 2.0                                                    # складки есть, но в чехол помещаются


def test_pack_has_a_crimped_seam_saw_edge_and_folds():
    q, A, Z = _grid("b")
    u = fp.pack_top("b", A, Z)
    seam = u[(A > 0.6) & (A < q["seam"] - 0.6) & (np.abs(Z) < 12)]
    assert 0.06 < seam.std() < 0.4
    row = np.abs(np.fft.rfft(u[20, 80:-80] - u[20, 80:-80].mean()))
    f = np.fft.rfftfreq(u.shape[1] - 160, 0.1)
    near = (f > 0.9 / fp.CRIMP_Z) & (f < 1.1 / fp.CRIMP_Z)
    assert row[near].max() > 3 * np.median(row[f > 0.8])                                 # рифление с шагом 0.78 мм
    x = np.linspace(0, 3 * fp.TOOTH, 600)
    t = fp.tooth(x)
    assert t.min() == pytest.approx(0, abs=0.02) and t.max() == pytest.approx(fp.TOOTH_H, abs=0.02)
    deep = u[(A > q["seam"] + 1.5) & (np.abs(Z) < 15)]
    gz = np.abs(np.diff(u, axis=1))[(A > q["seam"] + 0.6)[:, 1:]] / 0.1
    assert deep.std() > 0.1 and 0.12 < np.percentile(gz, 90) < 1.2                       # заломы, но не иглы


def test_two_packs_two_magnets_and_the_strap_between(opened):
    v, q, st = opened["foil"]
    assert q.max() < len(v) == len(st) and {-1, 1} == set(np.sign(st[:, 0]))             # упаковка с каждой стороны ремешка
    gap = min(p["edge"] for p in fp.PACKS.values()) * 2
    assert gap < 2 * cv.STRAP                                                            # концы упаковок лежат на ремешке
    flat = cv.Fold(180.0, cv.BEND_W)                                                     # кнопки: диск 10.6 мм, шпенёк и гнездо
    for s_c, stud in ((cv.W / 2 - cv.MAG_X, False), (cv.L - (cv.W / 2 - cv.MAG_X), True)):
        v, q, st = fp.magnet(flat, s_c, stud)
        assert np.isfinite(v).all() and q.max() < len(v) and np.ptp(v[:, 2]) == pytest.approx(2 * fp.MAG_R, abs=0.12)
        assert np.ptp(v[:, 1]) == pytest.approx(1.65 if stud else 1.20, abs=0.02) and len(st) == len(v)


def test_closed_case_holds_it_all_inside():
    """Закрытый чехол: упаковки, ремешок и кнопки — внутри, наружу и сквозь кожу не выходят."""
    p = cv.parts(0.0, None, 0.25)
    y = np.abs(p["shell"][0][:, 1])
    for k in ("foil", "strap", "magnet0", "magnet1", "rim"):
        v = p[k][0]
        assert np.abs(v[:, 1]).max() < y.max() - 0.5, k
        assert np.abs(v[:, 0]).max() < cv.W / 2 + 0.01, k


def test_outside_of_the_closed_case_did_not_change():
    """Ключ закрытых планов прежний (library_plan.SAME_OUTSIDE) — значит, и наружная форма та же, что в их клипах.
    Меняешь форму снаружи нарочно — числа новые, а строку в SAME_OUTSIDE не добавляй."""
    s, z = np.meshgrid(np.linspace(0.3, cv.L - 0.3, 240), np.linspace(0.3, cv.H - 0.3, 130), indexing="ij")
    v = cv.Fold(0.0, cv.BEND_W).point(s, z, cv.outer_height(s, z)).reshape(-1, 3)
    assert np.allclose([v.mean(0), v.std(0), np.abs(v).max(0)], OUTSIDE, atol=2e-3)
