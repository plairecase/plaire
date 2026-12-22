"""16.12, Claude-проверка ролика 5: «текст бледный на светлом фоне»; музыка — кусок без вокала."""
import random

import numpy as np
import pytest

from agents.beats import screen_lines, screen_rows
from scripts.make_videos import ACCENT_LOST, accent_lost, card_tone, rows_tone, text_tone


def test_white_text_on_white_table_gets_strong_scrim():
    g = np.r_[np.full(500, 245.0), np.full(300, 60.0), np.full(200, 150.0)]      # белый стол + тёмные листья
    t = text_tone(g)
    assert t["color"] == "white" and t["scrim"] and t["scrimAlpha"] >= 0.55


def test_calm_paper_gets_ink_dark_street_plain_white():
    rng = np.random.default_rng(0)
    assert text_tone(rng.normal(215, 8, 2000).clip(0, 255))["color"] == "ink"
    t = text_tone(rng.normal(60, 15, 2000).clip(0, 255))
    assert t["color"] == "white" and not t["scrim"] and "scrimAlpha" not in t


def test_scrim_never_heavier_than_cap():
    t = text_tone(np.r_[np.full(900, 255.0), np.full(100, 0.0)])
    assert t["scrimAlpha"] <= 0.62


def test_music_window_avoids_vocals(tmp_path):
    librosa = pytest.importorskip("librosa")
    sf = pytest.importorskip("soundfile")
    from audio import music
    sr = 22050
    t = np.arange(int(60 * sr)) / sr
    y = 0.05 * np.sin(2 * np.pi * 220 * t)
    for k in range(0, 60 * 2):                                        # щелчки 120 BPM
        i = int(k * 0.5 * sr)
        y[i:i + 400] += 0.8
    y[int(40 * sr):] *= 3                                             # самое громкое — с 40 с (там «поют»)
    p = tmp_path / "t.wav"
    sf.write(p, y, sr)
    tr = music.analyze(p, 13.0, random.Random(1), avoid=[(38.0, 60.0)], max_s=120.0)
    assert tr.vocal_free and tr.start_s + 14.0 <= 38.0 - 0.3 + 1e-6
    tr2 = music.analyze(p, 13.0, random.Random(1), avoid=[(0.0, 60.0)])
    assert tr2.vocal_free is False                                    # без чистого куска — как раньше


def test_text_tone_bright_busy_midtones_go_white():
    import numpy as np
    from scripts.make_videos import text_tone
    g = np.full((200, 800), 0.86 * 255)
    for x in range(0, 800, 80):                    # «листья»: полосы средних тонов ~0.5 по светлому столу
        g[:, x:x + 26] = 0.5 * 255
    t = text_tone(g)
    assert t["color"] == "white" and t["scrim"] and t["scrimAlpha"] >= 0.5
    paper = np.full((200, 800), 0.9 * 255) + np.random.default_rng(1).normal(0, 6, (200, 800))
    assert text_tone(paper)["color"] == "ink"     # светлая бумага с фактурой — тёмный текст как раньше


def _card(slide=0, **ef):
    c = {"src": "x.mp4", "from": 100, "durationInFrames": 90, "pushIn": [1.0, 1.04]}
    if slide:
        c["slide"] = {"at": 40, "frames": 18, "px": slide}
    return {"fps": 30, "clips": [c], "endFrame": {"from": 150, "durationInFrames": 40, "card": True, "scrim": True,
                                                  "color": "white", "top": 270, "logo": "l.png", "logoAspect": 0.246, **ef}}


def _frame(wall=215, case_top=700, case=60):
    fr = np.full((1920, 1080, 3), wall, np.uint8)
    fr[case_top:1500, 250:830] = case
    return fr


def test_end_card_logo_is_dark_on_a_light_wall_and_white_elsewhere():
    p = _card()
    assert card_tone(p, lambda c, f: _frame()) == "ink"
    assert p["endFrame"]["color"] == "ink" and p["endFrame"]["scrim"] is False
    p = _card()
    assert card_tone(p, lambda c, f: _frame(wall=120)) == "white"                    # улица, полутон
    assert p["endFrame"]["color"] == "white" and p["endFrame"]["scrim"] is True
    assert card_tone(_card(), lambda c, f: _frame(case_top=300)) == "white"          # логотип на чехле
    # картинка съезжает вниз: чехол ушёл из-под логотипа, сверху — поле цвета стены
    assert card_tone(_card(slide=260), lambda c, f: _frame(case_top=300)) == "ink"
    # фон темнеет к концу (рука, тень) — белый
    assert card_tone(_card(), lambda c, f: _frame(wall=215 if f < 80 else 90)) == "white"
    assert card_tone({**_card(), "endFrame": {"card": False}}, lambda c, f: _frame()) is None


def test_rows_break_like_the_browser_does():
    rows = screen_rows("Now you see condoms.")
    assert [[w for w, *_ in r] for r in rows] == [["Now", "you", "see"], ["condoms."]]
    assert [[w for w, *_ in r] for r in screen_rows("One / two three")] == [["One"], ["two", "three"]]
    for t in ("Both of them.", "A condom case that stays flat", "Your condoms deserve better."):
        rows = screen_rows(t)
        assert len(rows) == screen_lines(t) and [w for r in rows for w, *_ in r] == t.split()
        assert all(r[-1][1] + r[-1][2] <= 860 for r in rows) and rows[0][0][1] == 0


def test_second_line_on_bright_sand_gets_the_shade_too():
    rng = np.random.default_rng(3)
    trees = rng.normal(50, 18, (140, 840)).clip(0, 255)
    sand = np.where(rng.random((140, 840)) < 0.4, 60.0, 205.0)              # светлый песок с тёмными фигурками людей
    assert not text_tone(trees)["scrim"]                                    # по одной первой строке тень не нужна
    t = rows_tone([trees, sand])
    assert t["color"] == "white" and t["scrim"] and t["scrimAlpha"] >= 0.5
    assert rows_tone([trees]) == text_tone(trees)                           # одна строка — как раньше
    paper = np.full((140, 840), 225.0)
    assert rows_tone([paper, paper])["color"] == "ink"
    mixed = rows_tone([paper, trees])                                       # светлая и тёмная строки — белый с тенью
    assert mixed["color"] == "white" and mixed["scrimAlpha"] >= 0.5


def test_accent_word_is_recoloured_only_where_the_colour_reads():
    def px(v):
        return np.full((84, 300, 3), v, np.uint8)
    assert accent_lost(px(35), 12, 0.0) == 0.0                              # тёмный фон: коньячный тон виден
    assert accent_lost(px(130), 12, 0.0) == 1.0                             # средний серый: сливается
    assert accent_lost(px(130), 12, 0.62) < ACCENT_LOST                     # под затемнением снова читается
    half = np.concatenate([px(35), np.full((84, 300, 3), 175, np.uint8)], axis=1)
    assert accent_lost(half, 116, 0.42) > ACCENT_LOST                       # половина слова на светлом песке
