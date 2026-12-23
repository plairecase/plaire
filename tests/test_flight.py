"""Надпись живёт вместе с чехлом (planner/flight): слова появляются на своих местах, прочитанное уходит в чехол, точка — на
щелчок.

Владелец 22.12: «Хочу больше motion текста… Используй прошлый тип текста и пытайся в него внедрить больше motion»; 23.12:
«Мне не нравится, как текст появляется на видео. Раньше было лучше. Я не хочу чтобы он поднимался».
"""
import copy
import json
import random
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from agents.beats import reading_s
from planner import block2, flight, motion, story
from qc import seen
from tests.test_story import BPM, WHOLE, build, script, studio, take

FPS = 30
HALF = 30.0 * FPS / BPM


def flown(sc=None, letters=WHOLE, **k):
    """План истории с камерой, как перед рендером: щелчок уже на месте (у пробного дубля — конец «o» в карте)."""
    p = build([take("a", letters), studio()], sc, **k)
    clips = p.props["clips"]
    motion.camera(clips, [], FPS, random.Random(1), "apple")
    seg, c = p.segments[2], clips[2]
    click = c["from"] / FPS + (8.0 - seg.src_start) / float(getattr(seg, "slow", None) or 1.0)
    p.sfx = [x for x in p.sfx if x.get("kind") != "magnet"] + [{"kind": "magnet", "t": round(click, 3)}]
    notes = flight.assign(p.props, p.segments, p.sfx, BPM)
    return p, click, notes


def test_question_goes_into_the_case_and_the_answer_appears_word_by_word():
    p, _, notes = flown()
    hook, answer, _ = p.props["screens"]
    assert len(notes) == 3
    x = hook["motion"]["exit"]
    assert hook["from"] == 0 and hook["motion"]["enter"]["preset"] == "settle"        # вопрос виден с первого кадра
    assert x["preset"] == "into_case" and x["end"] == hook["durationInFrames"]
    assert x["start"] / FPS >= reading_s(hook["text"]) - flight.SEEN_S - 0.05          # до полёта его успевают прочитать
    m = answer["motion"]
    e = m["enter"]
    assert e["preset"] == block2.ENTER == "blur_in"                                    # как раньше: слово за словом из расфокуса
    land = answer["from"] + e["land"]
    assert abs(land / HALF - round(land / HALF)) <= 1.0 / HALF                         # последнее слово — в долю или полудолю
    first = e["land"] - e["frames"] - m["stagger"] * (flight.words(answer["text"]) - 1)
    assert first >= 0 and e["start"] == round(first) and m["stagger"] > 0
    a, end = m["accent"], (m["exit"] or {}).get("start", answer["durationInFrames"])
    assert a is None or (e["land"] <= a["start"] < a["land"] <= end)                   # слово докрашивается до ухода


@pytest.mark.parametrize("end,dot", [("Now zero drama.", True), ("Now zero drama", False), ("Shut?", True)])
def test_the_dot_or_the_last_word_lands_exactly_on_the_click(end, dot):
    p, click, notes = flown(script(end=end))
    sc = p.props["screens"][2]
    e = sc["motion"]["enter"]
    assert flight.dotted(end) == dot and ("точка" in notes[2]) == dot == e["dot"]
    assert e["preset"] == "click_in" and abs(sc["from"] + e["land"] - click * FPS) <= 1.0
    first = e["ready"] - e["frames"] - sc["motion"]["stagger"] * (flight.words(end) - 1)
    assert first >= -0.6 and e["ready"] <= e["land"] - (2 if dot else 0)               # слова стоят, потом — точка
    assert sc["durationInFrames"] / FPS >= max(block2.TEXT_MIN_S, reading_s(end)) - 0.04
    clip = p.props["clips"][2]
    assert sc["from"] >= clip["from"] and sc["from"] + sc["durationInFrames"] <= clip["from"] + clip["durationInFrames"]
    assert sc["motion"]["exit"] is None                                                # развязка стоит до склейки


def test_flights_pass_the_motion_checks_and_letters_stand_still_between_them():
    p, _, _ = flown()
    kinds = flight.presets(p.props)
    assert {"into_case", "blur_in", "click_in"} <= set(kinds)
    errs, _ = motion.qc(p.props, FPS, 60.0 / BPM, kinds)
    assert not [e for e in errs if "надпис" in e or "пресет" in e], errs
    for sc in p.props["screens"]:
        m = sc["motion"]
        assert m["echo"] is None and m["pulse"] is None                                # дрожи и эха у севшей надписи нет
        if m.get("exit"):
            assert m["exit"]["start"] >= m["enter"]["land"]


def test_letters_only_go_down_into_the_case(monkeypatch):
    p, _, _ = flown()
    for sc in p.props["screens"]:
        at = (sc["motion"].get("exit") or {}).get("to")
        assert at is None or (0 <= at[0] <= 1080 and sc["top"] < at[1] <= 1920)
    # чехол выше надписи: в него пришлось бы подниматься — надпись гаснет на месте
    monkeypatch.setattr(flight, "spot", lambda *a: [540, 200])
    p, _, _ = flown()
    assert "into_case" not in flight.presets(p.props)
    assert p.props["screens"][0]["motion"]["exit"]["preset"] == block2.EXIT == "blur_out"


def test_no_caption_ever_moves_up():
    """23.12: «Я не хочу чтобы он поднимался» — ни в пресетах, ни в том, что рисует Remotion."""
    gone = {"blur_rise", "mask_up", "letter_rise", "from_case", "blur_out_up"}
    assert not gone & set(motion.PRESETS) and not gone & set(motion.ENTER_APPLE)
    src = Path(__file__).parents[1] / "remotion/src/components"
    text = {n: (src / f"{n}.tsx").read_text(encoding="utf-8") for n in ("MotionText", "ScriptText", "NativeText", "Hook", "Letters")}
    for n, t in text.items():
        assert not [w for w in gone if f"'{w}'" in t], n
        ups = [ln.strip() for ln in t.splitlines() if "translateY(" in ln]
        assert all("-(1 - p) * 20" in ln or "70 * depth" in ln for ln in ups), (n, ups)            # только вниз: сверху на место
    assert json.loads((src.parents[2] / "brand.json").read_text(encoding="utf-8"))["motion"]["text_rise_px"] == 0


def test_without_a_click_the_payoff_keeps_its_old_animation():
    p = build([take("a", WHOLE), studio()])
    motion.camera(p.props["clips"], [], FPS, random.Random(1), "apple")
    before = copy.deepcopy(p.props["screens"][2])
    notes = flight.assign(p.props, p.segments, [], BPM)
    assert len(notes) == 2
    after = p.props["screens"][2]
    assert (after["from"], after["durationInFrames"], after["motion"]["enter"]) == (before["from"], before["durationInFrames"], before["motion"]["enter"])


def test_letters_never_fly_out_of_a_3d_scene_or_a_line_without_animation():
    clips = [{"from": 0, "durationInFrames": 60, "lib3d": True}, {"from": 60, "durationInFrames": 60}]
    scs = [{"text": "Two inside.", "from": 0, "durationInFrames": 60, "motion": {"enter": {"preset": "settle"}}},
           {"text": "Both of them.", "from": 60, "durationInFrames": 60, "motion": None}]
    props = {"fps": FPS, "clips": clips, "screens": copy.deepcopy(scs)}
    assert flight.assign(props, [NS(name="lib3d/x"), NS(name="a.mov")], [], BPM) == []
    assert props["screens"] == scs


# ---------------------------------------------------------------- время
def test_a_line_that_flies_needs_more_time_than_a_standing_one():
    for text in ("Condoms, but tidy?", "Two."):
        assert flight.need_s(1, text) > reading_s(text) and flight.need_s(2, text) > reading_s(text)
    assert flight.need_s(1, "") == flight.need_s(2, "") == 0.0


def test_the_payoff_waits_for_the_click_but_never_too_long():
    assert flight.wait_s(1.4, 2.6, "Zero drama.") == pytest.approx(1.4 - flight._lead("Zero drama."), abs=1e-3)
    assert flight.wait_s(2.4, 2.6, "Zero drama.") == pytest.approx(2.6 - block2.TEXT_MIN_S, abs=1e-3)      # времени чтения не отдаём
    assert flight.wait_s(0.3, 2.6, "Zero drama.") == 0.0 and flight.wait_s(1.0, 2.0, "") == 0.0


# ---------------------------------------------------------------- место
def test_spot_follows_the_camera_of_the_clip(monkeypatch):
    monkeypatch.setattr(seen, "takes", lambda: {"x.mov": {"pocket": [[1.0, 50, 50], [3.0, 60, 70]]}})
    sg = NS(name="x.mov", src_start=1.0, slow=None, bbox=None)
    c = {"durationInFrames": 60, "pushIn": [1.0, 1.0]}
    assert flight.spot(c, sg, 0, FPS) == [540, 960]
    assert flight.spot(c, sg, 60, FPS) == [648, 1344]                       # к 3-й секунде карман ушёл вправо и вниз
    assert flight.spot({**c, "pushIn": [1.1, 1.1], "offsetY": -40}, sg, 60, FPS) == [659, 1342]
    assert flight.spot(c, NS(name="?", src_start=0.0, slow=None, bbox=[0.2, 0.4, 0.4, 0.2]), 0, FPS) == [432, 960]     # не отмечен — рамка чехла


def test_pocket_is_read_between_the_marks_only(monkeypatch):
    monkeypatch.setattr(seen, "takes", lambda: {"x": {"pocket": [[1.0, 40, 50], [2.0, 50, 60], [9.0, 50, 60]]}, "y": {}})
    assert seen.pocket("x", 1.5) == (0.45, 0.55)
    assert seen.pocket("x", 0.4) == (0.4, 0.5) and seen.pocket("x", 0.1) is None         # за краем — недалеко
    assert seen.pocket("x", 5.0) is None                                                 # между далёкими отметками не гадаем
    assert seen.pocket("y", 1.0) is None and seen.pocket("нет", 1.0) is None


def test_marks_of_the_pocket_lie_on_the_case():
    t = seen.takes()
    marked = {n: x for n, x in t.items() if x.get("pocket")}
    assert len(marked) >= 10
    for n, x in marked.items():
        ts = [m[0] for m in x["pocket"]]
        assert ts == sorted(ts)
        for s, px, py in x["pocket"]:
            assert 5 <= px <= 95 and 15 <= py <= 95
            ab = seen.span(n, s - 0.05, s + 0.05)
            assert ab is None or ab[0] - 0.05 <= py / 100 <= ab[1] + 0.05, (n, s)


def test_remotion_knows_every_flight():
    src = "".join((Path(__file__).parents[1] / f"remotion/src/components/{n}.tsx").read_text(encoding="utf-8")
                  for n in ("MotionText", "Letters"))
    for name in (block2.ENTER, block2.EXIT, *flight.ENTERS, *flight.EXITS):
        assert name in motion.PRESETS and f"'{name}'" in src


def test_director_is_told_that_the_letters_fly_on_purpose():
    assert "pulled down into the open case" in story.NOTE and len(json.dumps(story.NOTE)) < 1600
