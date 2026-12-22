"""16.12, Claude-проверка ролика 5: «текст бледный на светлом фоне»; музыка — кусок без вокала."""
import random

import numpy as np
import pytest

from scripts.make_videos import card_tone, text_tone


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
