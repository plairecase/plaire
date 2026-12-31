"""16.12, Claude-проверка ролика 5: «текст бледный на светлом фоне»; музыка — кусок без вокала."""
import random
from pathlib import Path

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


def test_a_light_scene_is_not_darkened_for_the_logo():
    """Ролик 23.12: сцена с круглым столом — под белым логотипом тускнела вся светлая ниша. Тёмный виден и без тени."""
    niche = lambda c, f: np.concatenate([_frame(wall=138)[:, :540], _frame(wall=205)[:, 540:]], 1)      # noqa: E731
    p = _card(fixed=True)
    assert card_tone(p, niche) == "ink" and p["endFrame"]["color"] == "ink" and p["endFrame"]["scrim"] is False
    p = _card()                                                                      # живая съёмка — прежнее правило
    assert card_tone(p, niche) == "white" and p["endFrame"]["scrim"] is True
    p = _card(fixed=True)                                                            # полутон темнее: белый виден сам
    assert card_tone(p, lambda c, f: _frame(wall=112)) == "white" and p["endFrame"]["scrim"] is False
    both = lambda c, f: np.concatenate([_frame(wall=70)[:, :540], _frame(wall=215)[:, 540:]], 1)        # noqa: E731
    p = _card(fixed=True)                                                            # и свет, и темнота — белый с тенью
    assert card_tone(p, both) == "white" and p["endFrame"]["scrim"] is True


def test_rows_break_like_the_browser_does():
    rows = screen_rows("Now you see condoms.")
    assert [[w for w, *_ in r] for r in rows] == [["Now", "you", "see"], ["condoms."]]
    assert [[w for w, *_ in r] for r in screen_rows("One / two three")] == [["One"], ["two", "three"]]
    for t in ("Both of them.", "A condom case that stays flat", "Your condoms deserve better."):
        rows = screen_rows(t)
        assert len(rows) == screen_lines(t) and [w for r in rows for w, *_ in r] == t.split()
        assert all(r[-1][1] + r[-1][2] <= 860 for r in rows) and rows[0][0][1] == 0


def test_calm_sky_gets_a_lighter_shade_than_a_busy_street():
    sky = text_tone(np.full((140, 840), 0.56 * 255))                        # ровное небо: лишняя тень — пятно вокруг букв
    assert sky["color"] == "white" and sky["scrim"] and 0.25 <= sky["scrimAlpha"] < 0.38
    street = text_tone(np.random.default_rng(1).normal(110, 45, (140, 840)).clip(0, 255))
    assert street["color"] == "white" and street["scrimAlpha"] >= 0.38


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
    assert accent_lost(px(35), 0.0) == 0.0                              # тёмный фон: коньячный тон виден
    assert accent_lost(px(130), 0.0) == 1.0                             # средний серый: сливается
    assert accent_lost(px(130), 0.62) < ACCENT_LOST                     # под затемнением снова читается
    half = np.concatenate([px(35), np.full((84, 300, 3), 175, np.uint8)], axis=1)
    assert accent_lost(half, 0.42) > ACCENT_LOST                       # половина слова на светлом песке


def test_shade_lies_only_around_the_letters():
    # 24.12: полоса на всю ширину кадра гасила солнечную съёмку под надписью вдвое, на светлой стене была серой
    src = Path(__file__).resolve().parents[1] / "remotion/src/components"
    for name in ("MotionText.tsx", "ScriptText.tsx"):
        text = (src / name).read_text(encoding="utf-8")
        assert "<Shade" in text and "scrimBackground" not in text, name
    assert "shown={shown}" in (src / "MotionText.tsx").read_text(encoding="utf-8")     # тень слова — вместе со словом


# ---------------------------------------------------------------- светлая сцена с предметами (проба 23.12)
WALL, GOLD, BLACK, TREES = (196, 218, 230), (60, 140, 178), (22, 24, 26), (52, 66, 58)     # BGR


def _patch(color, n=(84, 200), seed=1):
    import numpy as np
    return (np.random.default_rng(seed).normal(0, 4, (*n, 3)) + np.array(color)).clip(0, 255)


def test_light_wall_with_things_under_a_word_keeps_dark_text_with_a_glow_of_the_wall():
    from scripts.make_videos import glow_tone
    t = glow_tone([_patch(WALL), _patch(WALL), _patch(GOLD)])
    assert t["color"] == "ink" and t["scrim"] is False
    assert all(abs(a - b) <= 6 for a, b in zip(t["glow"][:3], WALL[::-1])) and 0.5 <= t["glow"][3] <= 0.9
    assert glow_tone([_patch(TREES), _patch(TREES), _patch(WALL)]) is None                 # сцена не светлая
    assert glow_tone([_patch(WALL)] * 4 + [_patch(BLACK)]) is None                         # целое слово легло на чёрное
    assert glow_tone([]) is None


def test_story_text_colour_looks_at_the_start_middle_and_end_of_the_line(monkeypatch):
    import numpy as np
    from types import SimpleNamespace as NS
    from scripts import make_videos as mv
    monkeypatch.setattr(mv, "told", lambda p: True)
    seen_frames = []

    def read(c, f):
        seen_frames.append(f)
        im = np.zeros((1920, 1080, 3), np.uint8) + np.array(WALL, np.uint8)
        im[400:620, 60:430] = GOLD                                                        # флакон под второй строкой
        im[430:600, 520:900] = BLACK                                                      # часы — правее слов, их не меряем
        return im
    sc = {"text": "Condoms quit / the wallet.", "from": 0, "durationInFrames": 60, "top": 300, "layout": "L1",
          "motion": {"accent": {"preset": "color_sweep", "word": 0, "start": 5, "land": 20}}}
    p = NS(props={"fps": 30, "clips": [{"from": 0, "durationInFrames": 60, "src": "x"}], "screens": [sc]}, segments=[], cast=[])
    mv.text_colors(p, read)
    assert sc["color"] == "ink" and not sc["scrim"] and sc["glow"] and "scrimAlpha" not in sc
    assert sc["motion"]["accent"]["preset"] == "color_sweep"                              # «Condoms» — на стене, цвет виден
    assert len(set(seen_frames)) == 3


def test_accent_word_that_turns_pale_later_gets_a_line_instead(monkeypatch):
    """Превью 2.01: «talk.» цвета tan — под ним начинается светлый песок, рядом с белыми словами слово бледное. Цвет
    проверяется в начале, середине и конце надписи: пока видно одно, а через секунду другое."""
    from types import SimpleNamespace as NS
    from scripts import make_videos as mv
    monkeypatch.setattr(mv, "told", lambda p: True)
    sand, sea = np.array((150, 172, 186), np.uint8), np.array((92, 74, 46), np.uint8)

    def text(late):
        def read(c, f):
            im = np.zeros((1920, 1080, 3), np.uint8) + sea
            if late and f > 40:
                im[400:640, 120:360] = sand                                               # под словом «talk.»
            return im
        sc = {"text": "We need to / talk.", "from": 0, "durationInFrames": 60, "top": 300, "layout": "L1",
              "motion": {"accent": {"preset": "color_sweep", "word": 3, "start": 5, "land": 20}}}
        p = NS(props={"fps": 30, "clips": [{"from": 0, "durationInFrames": 60, "src": "x"}], "screens": [sc]}, segments=[], cast=[])
        mv.text_colors(p, read)
        assert sc["color"] == "white"
        return sc["motion"]["accent"]["preset"]
    assert text(False) == "color_sweep" and text(True) == "underline_draw"


def test_brown_word_over_a_gold_bottle_stays_black():
    """Ролик 23.12: «condoms.» цвета cognac стояло на золотом флаконе — слово терялось; на стене цвет остаётся."""
    word, glow = np.zeros((84, 320, 3)) + np.array([225, 230, 235]), [235, 230, 225, 0.6]
    assert accent_lost(word, 0.0, "cognac", glow) == 0.0
    word[20:, 30:290] = GOLD
    assert accent_lost(word, 0.0, "cognac", glow) > ACCENT_LOST


def test_words_on_an_orange_wall_stay_black_and_do_not_shine(monkeypatch):
    """Проба 27.12, стена за монитором под тёплой лампой (яркость 0,54): «condom case» стояло коричневым на оранжевом, а вокруг
    «Only one clicks.» светился белый ореол — свой цвет стены брали только там, где светлее 0,55."""
    from types import SimpleNamespace as NS
    from scripts import make_videos as mv
    monkeypatch.setattr(mv, "told", lambda p: True)

    def text(wall, words, word, **kw):
        sc = {"text": words, "from": 0, "durationInFrames": 60, "top": 270, "layout": "L1", "size": 92,
              "motion": {"accent": {"preset": "color_sweep", "word": word, "start": 5, "land": 20, **kw}}}
        p = NS(props={"fps": 30, "clips": [{"from": 0, "durationInFrames": 60, "src": "x"}], "screens": [sc]}, segments=[], cast=[])
        mv.text_colors(p, lambda c, f: np.zeros((1920, 1080, 3), np.uint8) + np.array(wall, np.uint8))
        return sc
    orange = (0, 123, 220)
    sc = text(orange, "Same condom case.", 1, pair=2)
    assert sc["color"] == "ink" and not sc["scrim"] and sc["glow"][:3] == [220, 123, 0]
    assert sc["motion"]["accent"]["preset"] == "underline_draw" and sc["motion"]["accent"]["pair"] == 2             # одна черта на оба слова
    assert accent_lost(np.zeros((9, 9, 3)) + orange, 0.0, "cognac", [245, 244, 240, 0.9]) == 0.0                   # так и просмотрели
    assert text(WALL, "Same condom case.", 1, pair=2)["motion"]["accent"]["preset"] == "color_sweep"
    sand = text((110, 160, 190), "Same condom case.", 1, pair=2)                     # светло и без ореола, но для коричневого темновато
    assert sand["color"] == "ink" and not sand.get("glow") and sand["motion"]["accent"]["preset"] == "underline_draw"


# ---------------------------------------------------------------- чёрный шрифт — только в студии (владелец 31.12)
@pytest.mark.parametrize("name, world, lib, color", [
    ("IMG_2146.MOV", "street_hands", False, "white"), ("-6741131299191009673.MP4", "street_hands", False, "white"),
    ("IMG_2081.MOV", "lifestyle_other", False, "white"), ("IMG_2007.MOV", "lifestyle_other", False, "white"),
    ("IMG_2150.MOV", "lifestyle_other", False, "white"), ("новый.MOV", "lifestyle_other", False, "white"),
    ("IMG_1440.MOV", "studio_paper", False, "ink"), ("IMG_1278.mov", "gloves", False, "ink"),
    ("IMG_1955.mov", "lifestyle_other", False, "ink"), ("lib3d/sc_st_pile.mp4", "", True, "ink")])
@pytest.mark.parametrize("story", [True, False])
def test_dark_letters_only_in_the_studio(monkeypatch, name, world, lib, color, story):
    """«в лесных кадрах убери черный шрифт, используй его только в студии» — даже там, где под надписью светлое небо."""
    from types import SimpleNamespace as NS
    from scripts import make_videos as mv
    monkeypatch.setattr(mv, "told", lambda p: story)
    sc = {"text": "Holds two.", "from": 0, "durationInFrames": 60, "top": 300, "layout": "L1", "color": "ink",
          "motion": {"accent": {"preset": "color_sweep", "word": 1, "start": 5, "land": 20}}}
    clip = {"from": 0, "durationInFrames": 60, "src": "x", **({"lib3d": "sc_st_pile"} if lib else {})}
    seg = NS(name=name, world=world, shot_id="lib3d:sc_st_pile" if lib else f"{name}#1")
    p = NS(props={"fps": 30, "clips": [clip], "screens": [sc], "endFrame": {"card": True, "logo": "x", "from": 0, "durationInFrames": 60}},
           segments=[seg], cast=[])
    light = lambda c, f: np.zeros((1920, 1080, 3), np.uint8) + np.array(WALL, np.uint8)                     # noqa: E731
    mv.text_colors(p, light)
    assert sc["color"] == color and bool(sc.get("glow")) is False
    assert mv.card_tone(p.props, light, mv.in_studio(p, 0)) == color
    sc["color"] = "ink"

    def broken(c, f):
        raise OSError("кадр не прочитался")
    mv.text_colors(p, broken)
    assert sc["color"] == color
