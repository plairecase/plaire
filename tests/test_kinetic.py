"""Плоский текст в движении (render3d/kinetic.py). Владелец 22.12: «Используй прошлый тип текста и пытайся в него внедрить
больше motion», «…чтобы он мог быть и сзади чехла»; 17.12: «убери тряску текста»."""
import numpy as np
import pytest

from render3d import film_cut as fc, kinetic as kn

SIZE = (540, 960)
SPOT = np.tile([600.0, 1200.0], (90, 1))


def sec(b):
    return b * 0.5


def centre(a):
    ys, xs = np.nonzero(a > 0.3)
    return np.array([xs.mean(), ys.mean()]) * 2


def rest(ln):
    """Строка там, где ей стоять: без движения."""
    return kn.layer(kn.play(kn.Line(ln.text, 0, 6, y=ln.y, x=ln.x, size=ln.size, enter="stay", leave="cut"), sec, 90), 0, SIZE)


def test_letters_are_the_same_flat_type_as_before():
    """Буквы стоят ровно так же, как в прежних надписях (film_cut.text_mask): тот же шрифт, вес и разрядка."""
    ln = kn.Line("How many condoms", 0, 6, y=300, size=92)
    new, old = rest(ln), np.zeros(SIZE[::-1], np.float32)
    m = fc.text_mask(ln.text, 46, 600)
    old[150:150 + m.shape[0], 60:60 + m.shape[1]] = m
    assert np.abs(new - old).sum() < 0.22 * old.sum()               # разница — только сглаживание края
    assert abs(kn.width(ln) - 2 * np.flatnonzero(m.max(0) > 0.3).max()) < 6


def test_hook_is_there_in_the_very_first_frame():
    ln = kn.Line("for one date?", 0, 6, y=300, enter="set", leave="case")
    got = kn.layer(kn.play(ln, sec, 90, SPOT), 0, SIZE)
    full = rest(ln)
    assert got.sum() > 0.85 * full.sum()                            # все буквы на месте и не срезаны
    assert abs(centre(got)[0] - centre(full)[0]) < 6 and abs(centre(got)[1] - centre(full)[1]) < 20


@pytest.mark.parametrize("enter", ["case", "calm"])
def test_words_come_out_of_the_case_and_go_back_into_it(enter):
    ln = kn.Line("Two.", 1, 5, y=500, size=275, enter=enter, leave="case")
    p = kn.play(ln, sec, 90, SPOT)
    seen = [f for f in range(90) if p.on(f)]
    assert seen[0] in (15, 16) and seen[-1] in (73, 74)            # появилась и пропала на своих долях
    first, last, mid = (centre(kn.layer(p, f, SIZE)) for f in (seen[0], seen[-3], 45))
    assert np.linalg.norm(first - SPOT[0]) < 160 and np.linalg.norm(last - SPOT[0]) < 200
    assert np.linalg.norm(mid - centre(rest(ln))) < 12             # между ними стоит на своём месте


def test_a_word_behind_things_never_covers_them():
    p = [kn.play(kn.Line("Two.", 0, 6, y=500, size=275, ink=ink, enter="stay"), sec, 90) for ink in ("ink", "white", "flip")]
    front = np.zeros(SIZE[::-1], np.float32)
    front[:, :270] = 1
    img = np.full((*SIZE[::-1], 3), 128, np.float32)
    kn.paint(img, p, 30, front, np.zeros_like(front))
    assert (img[:, :268] == 128).all() and (np.abs(img[:, 272:] - 128) > 60).any()


def test_ink_turns_white_over_a_dark_thing():
    dark = np.zeros(SIZE[::-1], np.float32)
    dark[:, 200:] = 1
    img = np.where(dark[..., None] > 0, 20.0, 235.0).astype(np.float32).repeat(3, 2)
    kn.paint(img, [kn.play(kn.Line("Dress code:", 0, 6, y=300, size=110, ink="flip", enter="stay"), sec, 90)], 30, None, dark)
    assert img[:, :196].min() < 40 and img[:, 204:].max() > 230


def test_a_standing_line_does_not_shake():
    """Села — и стоит: от кадра к кадру меньше пикселя, без качаний туда-сюда."""
    drift = np.zeros((90, 2))
    drift[:, 0] = np.linspace(0, -80, 90) + 6 * np.sin(np.arange(90) * 2.1)       # камера в руке: ход и дрожь
    ln = kn.Line("How many condoms", 0, 6, enter="set", leave="cut", stick=0.35)
    p = kn.play(ln, sec, 90, SPOT, drift)
    at = p.pose[:, 15 * kn.STEPS::kn.STEPS, :2]
    step = np.diff(at, axis=1)
    assert np.abs(step).max() < 1.6 and np.abs(np.diff(step, axis=1)).max() < 1.2
    still = kn.play(kn.Line("How many condoms", 0, 6, enter="set", leave="cut"), sec, 90, SPOT)
    assert np.abs(np.diff(still.pose[:, 20 * kn.STEPS::kn.STEPS, :2], axis=1)).max() < 0.35
    assert np.abs(still.pose[:, 20 * kn.STEPS:, 2]).max() < 0.05    # и не наклоняется


def test_words_shut_like_doors_right_on_the_click():
    a = kn.Line("Doors", 0.2, 6, x=250, enter="left", leave="cut", go=((0.2, -130, 0), (3, 0, 0)))
    b = kn.Line("close", 0.2, 6, x=570, enter="right", leave="cut", go=((0.2, 130, 0), (3, 0, 0)))
    pa, pb = (kn.play(x, sec, 90) for x in (a, b))
    gap = pb.pose[0, ::kn.STEPS, 0] - pa.pose[-1, ::kn.STEPS, 0]
    assert 235 < gap[40] < 285 and abs(gap[45 + 9]) < 25 and abs(gap[80]) < 8      # щель держится до щелчка, потом закрыта


def test_every_way_in_and_out_works_and_leaves_no_trace():
    for enter in kn.SPRING:
        for leave in kn.LEAVE:
            p = kn.play(kn.Line("Just in case.", 1, 4, enter=enter, leave=leave), sec, 90, SPOT)
            assert not p.on(14) and p.on(36) and not p.on(60), (enter, leave)
            assert kn.layer(p, 36, SIZE).max() > 0.9 and np.isfinite(p.pose).all()
