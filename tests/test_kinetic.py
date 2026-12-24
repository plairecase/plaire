"""Плоский текст гибрида (render3d/kinetic.py). Владелец 23.12: «Я не хочу чтобы он поднимался», «Мне не нравится как текст
уходит вниз, пусть он будет на одной высоте»; 22.12: «чтобы он мог быть и сзади чехла»; 17.12: «убери тряску текста»."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from render3d import film_cut as fc, kinetic as kn

SIZE = (540, 960)


def sec(b):
    return b * 0.5


def centre(a):
    """Середина краски, px кадра 1080 × 1920 (размытие её не сдвигает)."""
    ys, xs = np.indices(a.shape)
    return np.array([(a * xs).sum(), (a * ys).sum()]) / a.sum() * 2


def rest(ln):
    """Строка там, где ей стоять."""
    return kn.layer(kn.play(kn.Line(ln.text, 0, 6, y=ln.y, x=ln.x, size=ln.size, enter="stay", leave="cut"), sec, 90), 0, SIZE)


def test_letters_are_the_same_flat_type_as_before():
    """Буквы стоят ровно так же, как в прежних надписях (film_cut.text_mask): тот же шрифт, вес и разрядка."""
    ln = kn.Line("How many condoms", 0, 6, y=300 + 0.245 * 92, size=92)
    new, old = rest(ln), np.zeros(SIZE[::-1], np.float32)
    m = fc.text_mask(ln.text, 46, 600)
    old[150:150 + m.shape[0], 60:60 + m.shape[1]] = m
    assert np.abs(new - old).sum() < 0.22 * old.sum()               # разница — только сглаживание края
    assert abs(kn.width(ln) - 2 * np.flatnonzero(m.max(0) > 0.3).max()) < 6


def test_captions_of_any_size_stand_at_the_same_height():
    """Верх заглавной буквы — на TOP, мелкая строка или крупная."""
    for size in (86, 120, 220):
        ys = np.nonzero(rest(kn.Line("Two", 0, 6, size=size)).max(1) > 0.5)[0]
        assert abs(2 * ys.min() - kn.TOP) <= 3, size
        assert kn.box(kn.Line("Two", 0, 6, size=size))[1] == pytest.approx(kn.TOP, abs=0.5)


def test_hook_stands_from_the_very_first_frame():
    ln = kn.Line("How many condoms", 0, 6, y=300, enter="stay")
    p, full = kn.play(ln, sec, 90), rest(ln)
    for f in (0, 1, 30, 81):                                        # и стоит неподвижно, пока её читают
        assert np.abs(kn.layer(p, f, SIZE) - full).max() < 1e-3


def test_words_appear_in_place_one_after_another():
    """Как в роликах дня: слово становится резким там, где стоит."""
    ln = kn.Line("Zero drama.", 1, 6, y=330, steps=(1, 2), leave="cut")
    p, full = kn.play(ln, sec, 90), rest(ln)
    a = [kn.layer(p, f, SIZE) for f in range(90)]
    assert a[14] is None and a[16] is not None                      # своя доля — 15-й кадр
    row = full[:, 60:].sum(0)
    gap = 60 + int(np.argmax(np.convolve(row == 0, np.ones(8), "same")[:int(row.nonzero()[0].max())]))          # пробел между словами
    assert a[24][:, gap:].max() < 0.01 and np.abs(a[27][:, :gap] - full[:, :gap]).max() < 0.02      # «Zero» резкое, «drama.» ещё нет
    assert np.abs(a[42] - full).max() < 0.02
    first = a[16][:, :gap]                                          # сначала — размыто: краска шире букв и бледнее
    assert 0.05 < first.max() < full.max() and (first > 0.01).sum() > 1.3 * (full[:, :gap] > 0.01).sum()


@pytest.mark.parametrize("enter", kn.ENTER)
@pytest.mark.parametrize("leave", list(kn.LEAVE))
def test_no_letter_ever_moves(enter, leave):
    """Ни вверх, ни вниз, ни вбок: середина надписи одна и та же, пока её видно, — и когда проявляется, и когда гаснет."""
    ln = kn.Line("Just in case.", 1, 5, y=400, enter=enter, leave=leave)
    p, full = kn.play(ln, sec, 90), centre(rest(ln))
    assert p.x.ndim == 1 and p.look.shape[2] == 3                   # у буквы нет ни сдвига, ни поворота: только вид
    whole = [f for f in range(90) if p.on(f) and np.ptp(p.look[:, f, 0]) < 0.02]       # все слова видны одинаково
    assert len(whole) > 45
    for f in whole:
        assert np.linalg.norm(centre(kn.layer(p, f, SIZE)) - full) < 1.5, f


def test_full_stop_lands_right_on_the_click():
    ln = kn.Line("case.", 0, 6, y=300, dot=3, leave="cut")
    p, full = kn.play(ln, sec, 90), rest(ln)
    dot = np.abs(full - rest(kn.Line("case", 0, 6, y=300))) > 0.2
    a = [kn.layer(p, f, SIZE) for f in (38, 44, 45, 60)]            # щелчок — на 45-м кадре
    assert a[0][dot].max() < 0.01 and np.abs(a[2] - full).max() < 0.02 and np.abs(a[3] - full).max() < 1e-3
    assert (a[1] > 0.3).sum() > (a[0] > 0.3).sum()                  # точка уже видна и крупнее обычной
    ys, _ = np.nonzero((a[1] - a[0]) > 0.1)
    low = np.nonzero(full.max(1) > 0.5)[0].max()
    assert low - 12 < ys.min() and ys.max() < low + 12              # и на своём месте, у базовой линии


def test_question_mark_never_shows_bigger_than_it_is():
    """Проба 24.12: крупный серый «?» рядом с готовыми словами читался как ошибка. Он проступает на месте, к щелчку стоит."""
    ln = kn.Line("all?", 0, 6, y=300, dot=3, leave="cut")
    p, full = kn.play(ln, sec, 90), rest(ln)
    mark = np.abs(full - rest(kn.Line("all", 0, 6, y=300))) > 0.2
    ys = np.nonzero(mark.any(1))[0]
    a = [kn.layer(p, f, SIZE) for f in (38, 43, 44, 45)]
    assert a[0][mark].max() < 0.01 < a[2][mark].max() and np.abs(a[3] - full).max() < 0.02
    for one in a[1:]:                                                # ни в одном кадре не выше и не ниже себя (размытие — 12 px)
        rows = np.nonzero((np.abs(one - a[0]) > 0.3).any(1))[0]
        assert not len(rows) or (rows.min() > ys.min() - 7 and rows.max() < ys.max() + 7)
    tsx = (Path(__file__).resolve().parent.parent / "remotion/src/components/MotionText.tsx").read_text(encoding="utf-8")
    assert "last === '.'" in tsx                                      # в роликах дня — то же правило


def test_a_word_behind_things_never_covers_them():
    p = [kn.play(kn.Line("Two.", 0, 6, y=500, size=275, ink=ink, enter="stay"), sec, 90) for ink in ("ink", "white", "flip")]
    front = np.zeros(SIZE[::-1], np.float32)
    front[:, :270] = 1
    img = np.full((*SIZE[::-1], 3), 128, np.float32)
    kn.paint(img, p, 30, front, np.zeros_like(front))
    assert (img[:, :268] == 128).all() and (np.abs(img[:, 272:] - 128) > 60).any()


def test_shade_lies_only_around_white_letters():
    # 24.12: полоса на весь верх кадра гасила солнечное небо
    sky = np.full((*SIZE[::-1], 3), (110, 145, 190), np.float32)
    row = [kn.play(kn.Line("How many", 0, 6, enter="stay"), sec, 90)]
    img = sky.copy()
    kn.paint(img, row, 30)
    a = kn.layer(row[0], 30, SIZE) > 0.02
    far = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5) * 2                      # px кадра 1080 × 1920
    loss = 1 - (img / sky).mean(-1)
    near = loss[(far > 4) & (far < 12)]
    assert np.median(near) > 0.25 and near.min() > 0.1                                          # у букв фон темнее — читается
    assert loss[far > 130].max() < 0.01                                                         # небо вокруг — как снято
    ink = sky.copy()
    kn.paint(ink, [kn.play(kn.Line("How many", 0, 6, ink="ink", enter="stay"), sec, 90)], 30)
    assert np.abs(ink - sky)[far > 4].max() < 0.5                                               # тёмным буквам тень не нужна


def test_ink_turns_white_over_a_dark_thing():
    dark = np.zeros(SIZE[::-1], np.float32)
    dark[:, 200:] = 1
    img = np.where(dark[..., None] > 0, 20.0, 235.0).astype(np.float32).repeat(3, 2)
    kn.paint(img, [kn.play(kn.Line("Dress code:", 0, 6, y=300, size=110, ink="flip", enter="stay"), sec, 90)], 30, None, dark)
    assert img[:, :196].min() < 40 and img[:, 204:].max() > 230


def test_every_way_in_and_out_works_and_leaves_no_trace():
    for enter in kn.ENTER:
        for leave in kn.LEAVE:
            p = kn.play(kn.Line("Just in case.", 1, 4, enter=enter, leave=leave), sec, 90)
            assert not p.on(14) and p.on(36) and not p.on(60), (enter, leave)
            assert kn.layer(p, 36, SIZE).max() > 0.9 and np.isfinite(p.look).all()
