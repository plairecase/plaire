"""Последний план с кнопкой «Link in bio» длиннее 3D-сцены: её тихий хвост замедляется (render/stretch), а действие, удар и
звук остаются на месте. Без ffmpeg: счёт кадров и кадр между кадрами."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

from planner import script_video, story
from render import stretch

ROOT = Path(__file__).resolve().parent.parent
SCENE = {"file": "sc_st_x_black_v3.mp4", "shot": "sc_st_x", "color": "black", "frames": 75, "fps": 30, "end_at": 0.8}


def test_the_tail_starts_where_the_scene_has_calmed_down():
    diffs = [3.0] * 29 + [0.6] * 45                          # чехол летел 29 кадров, дальше плывёт только камера
    assert stretch.still(diffs, 30) == 29
    assert stretch.still(diffs, 30, accent=0.94) == 38       # не раньше, чем через 0.3 с после удара
    assert stretch.still([0.05] * 40 + [0.0] * 34, 30) == 0  # почти неподвижная сцена — вся хвост
    assert stretch.still([3.0] * 74, 30) == 0                # летит всегда одинаково — тоже без рывка
    assert stretch.still([1.0] * 70 + [9.0] * 4, 30) == 62   # шумит до конца — замедляются последние полсекунды


@pytest.mark.parametrize("want", [80, 90, 105])
def test_frames_before_the_tail_stay_and_the_tail_never_freezes(want):
    at = stretch.places(75, 40, want, 30)
    step = np.diff(at)
    assert len(at) == want and list(at[:41]) == list(range(41)) and at[-1] == pytest.approx(74)
    assert step.min() >= stretch.SLOW and step.max() <= 1 + 1e-9       # ни стоп-кадра, ни скачка
    assert np.abs(np.diff(step)).max() < 0.12                          # темп падает плавно
    assert list(stretch.places(75, 40, 60, 30)) == list(range(60))     # клипа хватает — кадры как есть


def test_a_frame_between_frames_is_moved_not_mixed():
    cv2 = pytest.importorskip("cv2")
    rng = np.random.default_rng(1)
    base = cv2.GaussianBlur(rng.uniform(0, 255, (360, 260)).astype(np.float32), (0, 0), 3)
    base = np.clip((base - base.mean()) * 4 + 128, 0, 255).astype(np.uint8)
    y = lambda dx: base[20:340, 20 - dx:240 - dx].copy()                                                 # noqa: E731
    a, b = [y(0), y(0)[::2, ::2].copy(), y(0)[1::2, 1::2].copy()], [y(4), y(4)[::2, ::2].copy(), y(4)[1::2, 1::2].copy()]
    f = stretch.flow(a[0], b[0])
    assert np.median(f[..., 0]) == pytest.approx(4, abs=0.4) and abs(np.median(f[..., 1])) < 0.3
    for t, dx in ((0.25, 1), (0.5, 2), (0.75, 3)):
        got = stretch.between(a, b, t, f)
        err = np.abs(got[0].astype(int) - y(dx).astype(int))[30:-30, 30:-30].mean()
        mix = np.abs((a[0] * (1 - t) + b[0] * t) - y(dx))[30:-30, 30:-30].mean()
        assert err < 2.5 and err < 0.6 * mix, (t, err, mix)
        assert [p.shape for p in got] == [p.shape for p in a]


@pytest.mark.parametrize("accent", [0.60, 0.86, 1.29])
@pytest.mark.parametrize("bpm", [85, 100, 120, 140])
def test_the_scene_hits_the_beat_and_leaves_time_for_the_button(accent, bpm):
    ib = 60 / bpm
    for beats in range(2, 9):
        d = beats * ib
        if not story.CARD_WAIT[0] + story.CARD_GOOD_S <= d <= 2.9:
            continue
        sg = story.pack_segment("x", {**SCENE, "accent": accent}, d, "black", ib)
        hit = accent - sg.src_start
        assert 0 <= sg.src_start and sg.src_start + d <= 2.5 + stretch.MORE + 1e-3
        if accent >= ib and d >= ib + story.CARD_GOOD_S + 0.05:
            assert abs(hit / ib - round(hit / ib)) < 0.01 and hit >= ib - 1e-3, (accent, bpm, d)
            assert d - hit >= story.CARD_GOOD_S


def test_other_scenes_are_timed_as_before():
    """Продлевается только последний план: у перебивок и 3D-середины начало куска прежнее."""
    e = {**SCENE, "accent": 0.94}
    a = script_video.lib3d_segment("x", e, 2.0, "black", 0.5)
    assert a.src_start == pytest.approx(0.44) and a.src_start + 2.0 <= 2.5
    assert script_video.lib3d_segment("x", e, 2.4, "black", 0.5).src_start == 0.0                      # удар в бит не влезает


def test_the_button_is_on_every_card():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["end_card"]
    assert cfg["enabled"] and cfg["cta"] == "Link in bio"
    assert cfg["what"] == "The condom case"                    # владелец 26.12: чтобы человек понял, что это кейс для презервативов
    tsx = (ROOT / "remotion/src/components/EndFrame.tsx").read_text(encoding="utf-8")
    card = tsx[tsx.index("const EndCard"):]
    assert "{spec.cta}" in card and "{spec.what}" in card and "transform" not in card.split("const EndLoop")[0].split("const BrandEnd")[0]   # без наезда и сдвига
    rows = {k: [int(x) for x in re.search(k + r" = \{top: (\d+), px: \d+, line: (\d+)\}", card).groups()] for k in ("whatRow", "ctaRow")}
    site = [int(x) for x in re.search(r"ctaRow\.top \+ ctaRow\.line \+ (\d+), \d+, (\d+)\]", card).groups()]
    assert script_video.CARD_H == round(500 * 0.2513) + sum(rows["whatRow"] + rows["ctaRow"] + site)                  # высоту знает и план
    # «поп» звучит с кнопкой, и видна она целиком не меньше 0,8 с даже на самом неудобном темпе (превью 2.01: мелькнула)
    at, ms = re.search(r"const press = appear\(frame, Math\.round\(([\d.]+) \* fps\), (\d+), fps\)", card).groups()
    assert float(at) == script_video.CTA_AT
    assert story.CARD_S - story.SLACK_S - float(at) - int(ms) / 1000 >= 0.8 and story.CARD_GOOD_S - float(at) - int(ms) / 1000 >= 1.2
