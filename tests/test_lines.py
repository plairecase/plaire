"""Надписи ролика-истории (planner/lines): появляются и гаснут на своём месте, все на одной высоте, точка — на щелчок.

Владелец 23.12: «Мне не нравится, как текст появляется на видео. Раньше было лучше. Я не хочу чтобы он поднимался», «Мне не
нравится как текст уходит вниз, пусть он будет на одной высоте».
"""
import copy
import json
import random
import re
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from agents.beats import reading_s
from planner import block2, lines, motion, story
from planner import script_video as sv
from tests.test_story import BPM, WHOLE, build, script, studio, take

FPS = 30
HALF = 30.0 * FPS / BPM
UI = Path(__file__).parents[1] / "remotion/src/components"


def timed(sc=None, letters=WHOLE, **k):
    """План истории с камерой, как перед рендером: щелчок уже на месте (у пробного дубля — конец «o» в карте)."""
    p = build([take("a", letters), studio()], sc, **k)
    clips = p.props["clips"]
    motion.camera(clips, [], FPS, random.Random(1), "apple")
    seg, c = p.segments[2], clips[2]
    click = c["from"] / FPS + (8.0 - seg.src_start) / float(getattr(seg, "slow", None) or 1.0)
    p.sfx = [x for x in p.sfx if x.get("kind") != "magnet"] + [{"kind": "magnet", "t": round(click, 3)}]
    notes = lines.assign(p.props, p.segments, p.sfx, BPM)
    return p, click, notes


def test_question_fades_where_it_stands_and_the_answer_appears_word_by_word():
    p, _, notes = timed()
    hook, answer, _ = p.props["screens"]
    assert len(notes) == 3
    x = hook["motion"]["exit"]
    assert hook["from"] == 0 and hook["motion"]["enter"]["preset"] == "settle"        # вопрос виден с первого кадра
    assert x["preset"] == block2.EXIT == "blur_out" and x["end"] == hook["durationInFrames"]
    assert x["end"] - x["start"] == round(lines.FADE_S * FPS)
    assert x["start"] / FPS >= reading_s(hook["text"]) - lines.SEEN_S - 0.05           # до ухода его успевают прочитать
    m = answer["motion"]
    e = m["enter"]
    assert e["preset"] == block2.ENTER == "blur_in"                                    # слово за словом из расфокуса
    land = answer["from"] + e["land"]
    assert abs(land / HALF - round(land / HALF)) <= 1.0 / HALF                         # последнее слово — в долю или полудолю
    first = e["land"] - e["frames"] - m["stagger"] * (lines.words(answer["text"]) - 1)
    assert first >= 0 and e["start"] == round(first) and m["stagger"] > 0
    for sc in (hook, answer):
        a, end = sc["motion"]["accent"], (sc["motion"]["exit"] or {}).get("start", sc["durationInFrames"])
        assert a is None or a["start"] < a["land"] <= end                              # слово докрашивается до ухода


def test_on_a_fast_track_the_answer_lands_on_a_whole_beat():
    """Проба 24.12, 200 BPM: полудоля — 0.15 с, на слух это не удар; и проверка motion.qc считала такую посадку ошибкой."""
    for bpm, step in ((200.0, 60 / 200), (126.0, 30 / 126)):
        p, _, _ = timed()
        lines.assign(p.props, p.segments, p.sfx, bpm)
        sc = p.props["screens"][1]
        at = (sc["from"] + sc["motion"]["enter"]["land"]) / FPS / step
        assert abs(at - round(at)) * step * FPS <= 0.51
        unit = sv.grid_unit([k * 60 / bpm for k in range(9)], "fast")[0]
        assert not [e for e in motion.qc(p.props, FPS, unit, p.text_motion)[0] if "не на долю" in e]


@pytest.mark.parametrize("end,dot", [("Now zero drama.", True), ("Now zero drama", False), ("Shut?", True)])
def test_the_dot_or_the_last_word_lands_exactly_on_the_click(end, dot):
    p, click, notes = timed(script(end=end))
    sc = p.props["screens"][2]
    e = sc["motion"]["enter"]
    assert lines.dotted(end) == dot and ("точка" in notes[2]) == dot == e["dot"]
    assert e["preset"] == "click_in" and abs(sc["from"] + e["land"] - click * FPS) <= 1.0
    first = e["ready"] - e["frames"] - sc["motion"]["stagger"] * (lines.words(end) - 1)
    assert first >= -0.6 and e["ready"] <= e["land"] - (2 if dot else 0)               # слова стоят, потом — точка
    assert sc["durationInFrames"] / FPS >= max(block2.TEXT_MIN_S, reading_s(end)) - 0.04
    clip = p.props["clips"][2]
    assert sc["from"] >= clip["from"] and sc["from"] + sc["durationInFrames"] <= clip["from"] + clip["durationInFrames"]
    assert sc["motion"]["exit"] is None                                                # развязка стоит до склейки


def test_the_key_word_of_the_question_is_coloured_when_the_case_opens():
    """Владелец 01.01 «Делай 3,4 пункт» — слова точно под кадр: слово докрашивается в ту секунду, когда видно, что внутри."""
    p, _, _ = timed()
    hook, clip = p.props["screens"][0], p.props["clips"][0]
    clip["opens"] = 0.9
    lines.assign(p.props, p.segments, p.sfx, BPM)
    a, gone = hook["motion"]["accent"], hook["motion"]["exit"]["start"]
    assert a["land"] == round(0.9 * FPS) and 0 <= a["start"] < a["land"] < gone
    clip["opens"] = gone / FPS                                                         # открыли под самый уход — слово не ждёт
    lines.assign(p.props, p.segments, p.sfx, BPM)
    assert hook["motion"]["accent"]["land"] == round(0.9 * FPS)


@pytest.mark.parametrize("closed", [0.0, 0.3, 0.6])
def test_the_answer_waits_until_the_condoms_are_seen(monkeypatch, closed):
    p, _, _ = timed()
    seg, sc = p.segments[1], p.props["screens"][1]
    monkeypatch.setattr(lines.seen, "sees", lambda name, t: t >= seg.src_start + closed)
    lines.assign(p.props, p.segments, p.sfx, BPM)
    m, n = sc["motion"], lines.words(sc["text"])
    first = m["enter"]["land"] - m["enter"]["frames"] - m["stagger"] * (n - 1)
    land = sc["from"] + m["enter"]["land"]
    left = sc["from"] + m["exit"]["start"] - land - HALF                               # на полдоли позже — не успеть прочесть
    assert (first + m["enter"]["frames"] / 2) / FPS >= closed - 0.04 or left / FPS < reading_s(sc["text"]) - lines.SEEN_S
    assert abs(land / HALF - round(land / HALF)) <= 1.0 / HALF                         # и последнее всё равно в долю
    assert (m["exit"]["start"] - m["enter"]["land"]) / FPS >= reading_s(sc["text"]) - lines.SEEN_S - 0.25


def test_closed_is_said_on_the_click_itself():
    end = "Closed, / it looks like a wallet."
    p, click, notes = timed(script(end=end))
    sc = p.props["screens"][2]
    m, e = sc["motion"], sc["motion"]["enter"]
    first = e["ready"] - m["stagger"] * (lines.words(end) - 1)                         # к этому кадру стоит слово «Closed,»
    assert abs(sc["from"] + first - click * FPS) <= 1.0 and not e["dot"] and "на щелчок" in notes[2]
    assert (sc["durationInFrames"] - e["ready"]) / FPS >= reading_s(end) - lines.SEEN_S - 0.5
    assert lines.on_click("Shut. Nobody sees it.", 2.5) and not lines.on_click(end, 0.8)        # прочесть не успеть — слова заранее
    assert not lines.on_click("Slim when closed.", 2.5) and not lines.on_click("Closed.", 2.5)


def test_captions_pass_the_motion_checks_and_stand_still():
    p, _, _ = timed()
    kinds = lines.presets(p.props)
    assert {"blur_out", "blur_in", "click_in"} <= set(kinds)
    errs, _ = motion.qc(p.props, FPS, 60.0 / BPM, kinds)
    assert not [e for e in errs if "надпис" in e or "пресет" in e], errs
    for sc in p.props["screens"]:
        m = sc["motion"]
        assert m["pulse"] is None and not m["drift"]["pct_per_s"]                      # дрожи у севшей надписи нет
        if m.get("exit"):
            assert m["exit"]["start"] >= m["enter"]["land"]
    p.props["screens"][0]["motion"]["exit"]["preset"] = "blur_in"                      # уход, которого нет
    assert any("на своём месте" in e for e in motion.qc(p.props, FPS, 60.0 / BPM, kinds)[0])


def test_a_caption_never_changes_its_place_or_size():
    """Ни вверх, ни вниз, ни вбок: ни в пресетах, ни в том, что рисует Remotion."""
    assert [p for p, x in motion.PRESETS.items() if x["kind"] == "exit"] == ["blur_out"]
    assert not (UI / "Letters.tsx").exists()                                           # буквы больше не летают
    for n in ("MotionText", "ScriptText", "NativeText", "Hook"):
        src = (UI / f"{n}.tsx").read_text(encoding="utf-8")
        moves = [ln.strip() for ln in src.splitlines() if re.search(r"translate(X|Y|3d)?\(", ln)]
        assert not moves, (n, moves)
    src = (UI / "MotionText.tsx").read_text(encoding="utf-8")
    block = src[src.index("<div style={{position: 'absolute', top,"):]
    assert "transform" not in block                                                    # весь блок стоит, меняются слова
    assert json.loads((UI.parents[2] / "brand.json").read_text(encoding="utf-8"))["motion"]["text_rise_px"] == 0
    for name in ("settle", block2.ENTER, "click_in", block2.ACCENT):
        assert name in motion.PRESETS and f"'{name}'" in src


def test_the_line_under_a_word_misses_the_tails_of_its_letters_and_the_next_row():
    """Ролик на 1 января: черта под «year,» шла сквозь хвост «y» и запятую. Размеры — в em: строка 104/92, у TikTok Sans
    верх 1.0, низ −0.3, хвосты букв до 0.212, прописные 0.705."""
    src = (UI / "MotionText.tsx").read_text(encoding="utf-8")
    block = src[src.index("p === 'underline_draw'"):src.index("p === 'color_sweep'")]
    low, usual = (float(x) for x in re.search(r"\[gjpqy\]/\.test\(bare\) \? '(-?[\d.]+)em' : '(-?[\d.]+)em'", block).groups())
    row, thick = 104 / 92, 0.045
    line = lambda bottom: row - bottom - thick - ((row - 1.3) / 2 + 1.0)                 # noqa: E731 — верх черты ниже базовой линии
    assert line(low) > 0.212 + 0.03 and 0.08 < line(usual) < 0.13
    assert row - 0.705 - (line(low) + thick) > 0.1                                      # до прописных следующей строки — воздух
    assert "word.replace(/[.,!?;:…]+$/, '')" in block                                   # знак в конце слова не подчёркнут


# ---------------------------------------------------------------- одна высота
def tops(p):
    return [s["top"] for s in p.props["screens"]]


def test_all_captions_of_a_video_stand_at_one_height():
    p, _, _ = timed()
    assert len(tops(p)) == 3 and set(tops(p)) == {300}


def test_one_caption_without_room_lifts_them_all():
    """Чехол в середине дубля поднимается: на 300 px надпись коснулась бы его, на 270 — нет. Выше встают все три."""
    def beat(text, n):
        return {"n": n, "on_screen": text}
    path = {"low": (0.45, 0.9), "high": (0.2265, 0.85)}
    got = {"chosen": []}
    for n, (text, where) in enumerate((("Condoms, but tidy?", "low"), ("Two.", "high"), ("Zero drama.", "low")), 1):
        s = take(f"t{n}", WHOLE, box=path[where])
        got["chosen"].append({"shot": s, "beat": beat(text, n), "src_start": 0.5, "dur": 2.0})
    story.frame(got)
    heights = {c["frame"][2] for c in got["chosen"]}
    assert len(heights) == 1 and heights <= set(story.TOPS)


def test_a_line_without_room_is_named_so_the_evening_takes_another_take():
    s = take("a", WHOLE, box=(0.05, 0.95))                                             # чехол во весь кадр — надписи негде встать
    got = {"chosen": [{"shot": s, "beat": {"n": 2, "on_screen": "Two."}, "src_start": 0.5, "dur": 2.0}]}
    story.frame(got)
    assert got["chosen"][0]["crowded"] and got["chosen"][0]["frame"][2] in story.TOPS


def test_captions_outside_the_story_share_one_height_too():
    """Ролик не истории (планировщик по битам): высота общая, если на ней ни одна надпись не ложится на свой чехол."""
    c, low, mid = {"pushIn": [1.0, 1.0]}, (0.5, 0.9), (0.18, 0.36)
    def placed(*boxes):
        return [({"text": "Two.", "layout": "L1", "top": 300 + 40 * k}, b, c) for k, b in enumerate(boxes)]
    a = placed(low, low, low)
    assert sv.level(a) and {s["top"] for s, *_ in a} == {300}
    a = placed(low, low)
    assert sv.level(a, [900 - 400]) and {s["top"] for s, *_ in a} == {500}              # просьба режиссёра — для всех сразу
    a = [({"text": "Two.", "layout": "L1", "top": 760}, mid, c), ({"text": "Zero drama.", "layout": "L1", "top": 300}, (0.6, 0.9), c)]
    assert sv.level(a) and {s["top"] for s, *_ in a} == {760}                           # сверху чехол у одной — все под ним
    a = [({"text": "Two.", "layout": "L1", "top": 760}, mid, c), ({"text": "Zero drama.", "layout": "L1", "top": 300}, (0.38, 0.9), c)]
    assert not sv.level(a) and [s["top"] for s, *_ in a] == [760, 300]                  # общей нет — на чехол никого не кладём


def test_a_silent_shot_does_not_decide_the_height():
    s = take("a", WHOLE, box=(0.05, 0.95))                                             # чехол во весь кадр, надписи нет
    got = {"chosen": [{"shot": take("b", WHOLE), "beat": {"n": 1, "on_screen": "Condoms, but tidy?"}, "src_start": 0.5, "dur": 2.0},
                      {"shot": s, "beat": {"n": 2, "on_screen": None}, "src_start": 0.5, "dur": 1.0}]}
    story.frame(got)
    assert got["chosen"][0]["frame"][2] == 300 and got["chosen"][1]["frame"][2] is None


# ---------------------------------------------------------------- времена
def test_without_a_click_the_payoff_keeps_its_old_animation():
    p = build([take("a", WHOLE), studio()])
    motion.camera(p.props["clips"], [], FPS, random.Random(1), "apple")
    before = copy.deepcopy(p.props["screens"][2])
    notes = lines.assign(p.props, p.segments, [], BPM)
    assert len(notes) == 2
    after = p.props["screens"][2]
    assert (after["from"], after["durationInFrames"], after["motion"]["enter"]) == (before["from"], before["durationInFrames"], before["motion"]["enter"])


def test_a_3d_shot_and_a_line_without_animation_are_left_alone():
    clips = [{"from": 0, "durationInFrames": 60, "lib3d": True}, {"from": 60, "durationInFrames": 60}]
    scs = [{"text": "Two inside.", "from": 0, "durationInFrames": 60, "motion": {"enter": {"preset": "settle"}}},
           {"text": "Both of them.", "from": 60, "durationInFrames": 60, "motion": None}]
    props = {"fps": FPS, "clips": clips, "screens": copy.deepcopy(scs)}
    assert lines.assign(props, [NS(name="lib3d/x"), NS(name="a.mov")], [], BPM) == []
    assert props["screens"] == scs


def test_a_line_that_appears_and_fades_needs_more_time_than_a_standing_one():
    for text in ("Condoms, but tidy?", "Two."):
        assert lines.need_s(1, text) > reading_s(text) and lines.need_s(2, text) > reading_s(text)
    assert lines.need_s(1, "") == lines.need_s(2, "") == 0.0


def test_the_payoff_waits_for_the_click_but_never_too_long():
    assert lines.wait_s(1.4, 2.6, "Zero drama.") == pytest.approx(1.4 - lines._lead("Zero drama."), abs=1e-3)
    assert lines.wait_s(2.4, 2.6, "Zero drama.") == pytest.approx(2.6 - block2.TEXT_MIN_S, abs=1e-3)      # времени чтения не отдаём
    assert lines.wait_s(0.3, 2.6, "Zero drama.") == 0.0 and lines.wait_s(1.0, 2.0, "") == 0.0


def test_director_is_told_that_the_captions_stand_still():
    assert "same height" in story.NOTE and "fade out in place" in story.NOTE and "pulled down" not in story.NOTE
    assert len(json.dumps(story.NOTE)) < 1600
