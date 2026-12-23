"""Плоский текст гибрида (render3d/kinetic.py). Владелец 23.12: «Мне не нравится, как текст появляется на видео. Раньше было
лучше. Я не хочу чтобы он поднимался»; 22.12: «Используй прошлый тип текста и пытайся в него внедрить больше motion», «…чтобы
он мог быть и сзади чехла»; 17.12: «убери тряску текста»."""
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
    """Строка там, где ей стоять."""
    return kn.layer(kn.play(kn.Line(ln.text, 0, 6, y=ln.y, x=ln.x, size=ln.size, enter="stay", leave="cut"), sec, 90), 0, SIZE)


def test_letters_are_the_same_flat_type_as_before():
    """Буквы стоят ровно так же, как в прежних надписях (film_cut.text_mask): тот же шрифт, вес и разрядка."""
    ln = kn.Line("How many condoms", 0, 6, y=300, size=92)
    new, old = rest(ln), np.zeros(SIZE[::-1], np.float32)
    m = fc.text_mask(ln.text, 46, 600)
    old[150:150 + m.shape[0], 60:60 + m.shape[1]] = m
    assert np.abs(new - old).sum() < 0.22 * old.sum()               # разница — только сглаживание края
    assert abs(kn.width(ln) - 2 * np.flatnonzero(m.max(0) > 0.3).max()) < 6


def test_hook_stands_from_the_very_first_frame():
    ln = kn.Line("How many condoms", 0, 6, y=300, enter="stay", leave="case")
    p, full = kn.play(ln, sec, 90, SPOT), rest(ln)
    for f in (0, 1, 30, 73):                                        # и стоит неподвижно, пока её читают
        assert np.abs(kn.layer(p, f, SIZE) - full).max() < 1e-3


def test_words_appear_in_place_one_after_another():
    """Как в роликах дня: слово становится резким там, где стоит, — ни сдвига, ни роста."""
    ln = kn.Line("Zero drama.", 1, 6, y=330, steps=(1, 2), leave="cut")
    p, full = kn.play(ln, sec, 90, SPOT), rest(ln)
    assert (p.pose[..., :3] == 0).all() and (p.pose[..., 3] == 1).all()
    a = [kn.layer(p, f, SIZE) for f in range(90)]
    assert a[15] is None and a[17] is not None                      # своя доля — 15-й кадр
    row = full[:, 60:].sum(0)
    gap = 60 + int(np.argmax(np.convolve(row == 0, np.ones(8), "same")[:int(row.nonzero()[0].max())]))          # пробел между словами
    assert a[24][:, gap:].max() < 0.01 and np.abs(a[27][:, :gap] - full[:, :gap]).max() < 0.02      # «Zero» резкое, «drama.» ещё нет
    assert np.abs(a[42] - full).max() < 0.02
    first = a[18][:, :gap]                                          # сначала — размыто: краска шире букв и бледнее
    assert 0.05 < first.max() < full.max() and (first > 0.01).sum() > 1.3 * (full[:, :gap] > 0.01).sum()
    assert np.linalg.norm(centre(a[20][:, :gap] / a[20][:, :gap].max()) - centre(full[:, :gap])) < 6


def test_full_stop_lands_right_on_the_click():
    ln = kn.Line("case.", 0, 6, y=300, dot=3, leave="cut")
    p, full = kn.play(ln, sec, 90, SPOT), rest(ln)
    dot = np.abs(full - rest(kn.Line("case", 0, 6, y=300))) > 0.2
    a = [kn.layer(p, f, SIZE) for f in (38, 44, 45, 60)]            # щелчок — на 45-м кадре
    assert a[0][dot].max() < 0.01 and np.abs(a[2] - full).max() < 0.02 and np.abs(a[3] - full).max() < 1e-3
    assert (a[1] > 0.3).sum() > (a[0] > 0.3).sum()                  # точка уже видна и крупнее обычной
    ys, _ = np.nonzero((a[1] - a[0]) > 0.1)
    low = np.nonzero(full.max(1) > 0.5)[0].max()
    assert low - 12 < ys.min() and ys.max() < low + 12              # и на своём месте, у базовой линии


def test_read_words_go_down_behind_the_case():
    ln = kn.Line("Two.", 1, 5, y=500, size=275, leave="case")
    p = kn.play(ln, sec, 90, SPOT)
    seen = [f for f in range(90) if p.on(f)]
    assert seen[0] in (15, 16) and seen[-1] in (73, 74)            # появилась и пропала на своих долях
    last, mid = (centre(kn.layer(p, f, SIZE)) for f in (seen[-2], 45))
    assert np.linalg.norm(last - SPOT[0]) < 330 and last[1] > mid[1] + 300
    assert np.linalg.norm(mid - centre(rest(ln))) < 2              # между ними стоит на своём месте


@pytest.mark.parametrize("leave", list(kn.LEAVE))
@pytest.mark.parametrize("low", [1200.0, 700.0, 100.0])
def test_no_letter_ever_moves_up(leave, low):
    """Чехол подпрыгивает, стоит выше строки, где угодно: вверх не едет ни одна буква."""
    spot = np.stack([np.full(90, 540.0), low + 150 * np.sin(np.arange(90) * 0.9)], 1)
    for enter in kn.ENTER:
        p = kn.play(kn.Line("Just in case.", 1, 5, y=400, enter=enter, leave=leave, dot=2, go=((2, 0), (3, 80))), sec, 90, spot)
        both = (p.pose[:, 1:, 4] > 0) & (p.pose[:, :-1, 4] > 0)
        assert (np.diff(p.pose[..., 1], axis=1)[both] >= -1e-9).all() and p.pose[..., 1].min() >= 0
    if leave == "case":
        assert p.leave == ("soft" if low < 700 else "case")         # чехол выше надписи — она гаснет на месте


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


def test_words_shut_like_doors_right_on_the_click():
    a = kn.Line("Doors", 0.2, 6, x=250, leave="cut", go=((2.5, -130), (3, 0)), snap=True)
    b = kn.Line("close", 0.2, 6, x=570, leave="cut", go=((2.5, 130), (3, 0)), snap=True)
    pa, pb = (kn.play(x, sec, 90) for x in (a, b))
    gap = pb.pose[0, ::kn.STEPS, 0] - pa.pose[-1, ::kn.STEPS, 0]
    assert (gap[:38] == 260).all() and gap[42] > 60 and (gap[45:] == 0).all()       # щель держится, на щелчок (45) — закрыта
    assert (np.diff(gap[37:46]) <= 0).all() and gap[43] - gap[44] > gap[39] - gap[40]              # и всё быстрее, как магнит


def test_every_way_in_and_out_works_and_leaves_no_trace():
    for enter in kn.ENTER:
        for leave in kn.LEAVE:
            p = kn.play(kn.Line("Just in case.", 1, 4, enter=enter, leave=leave), sec, 90, SPOT)
            assert not p.on(14) and p.on(36) and not p.on(60), (enter, leave)
            assert kn.layer(p, 36, SIZE).max() > 0.9 and np.isfinite(p.pose).all()
