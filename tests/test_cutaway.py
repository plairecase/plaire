"""3D-перебивка: одна сцена без надписи перед закрытием чехла; тексты, щелчок и сетка музыки — как были."""
import copy
import random

import pytest

from planner import cutaway, hybrid, script_video as sv
from planner.templates import Ctx
from tests.test_script_video import SHOTS, TRACK, script, shot

LIB = {f"{s}_black": {"shot": s, "file": f"{s}_black.mp4", "frames": n, "fps": 30, "kind": k, "points": {}, "desc": s}
       for s, n, k in (("cut_float", 90, "pack"), ("cut_drop", 60, "pack"), ("sc_table_open", 90, "scene"),
                       ("sc_wall_lean", 90, "scene"), ("sc_ring_float", 90, "scene"), ("sc_sea_domino", 75, "scene"))}
BRAND = {"product": {"facts": ["Hidden magnet"], "site": "plaire.eu"}}


def _script():
    s = script()
    b = s["beats"]
    b[2]["beats"], b[4]["beats"] = [7, 13], [14, 16]              # хук → внутри → щелчок → луп
    return {**s, "beats": [b[0], b[1], b[2], {**b[4], "n": 4}]}


def _ctx(on=True, **kw):
    c = Ctx(copy.deepcopy(SHOTS), [], random.Random(1), 30, 6)
    c.lib3d, c.hybrid_on = kw.pop("lib", LIB), True
    c.cutaway = {"good_total_s": 13.0, "max_total_s": 13.0, **kw} if on else None
    return c


def _cut(p):
    return [i for i, c in enumerate(p.props["clips"]) if c.get("cutaway")]


def test_scene_stands_before_the_last_beat_and_moves_nothing_else():
    a, b = sv.build(_ctx(False), _script(), TRACK), sv.build(_ctx(), _script(), TRACK)
    assert not _cut(a) and _cut(b) == [2]
    ca, cb = a.props["clips"], b.props["clips"]
    n = cb[2]["durationInFrames"]
    assert n == round(4 * 0.6 * 30) and cb[2]["lib3d"].startswith("sc_") and b.segments[2].name.startswith("lib3d/")
    assert [c["durationInFrames"] for i, c in enumerate(cb) if i != 2] == [c["durationInFrames"] for c in ca]
    assert all(x["from"] + x["durationInFrames"] == y["from"] for x, y in zip(cb, cb[1:]))
    assert b.props["durationInFrames"] == a.props["durationInFrames"] + n
    # надписи те же, последняя — на своём кадре; щелчок магнита сдвинулся вместе с ним
    assert [s["text"] for s in b.props["screens"]] == [s["text"] for s in a.props["screens"]]
    assert b.props["screens"][2]["from"] == cb[3]["from"] == a.props["screens"][2]["from"] + n
    m = lambda p: [x["t"] for x in p.sfx if x["kind"] == "magnet"]                             # noqa: E731
    assert m(b) == pytest.approx([t + n / 30 for t in m(a)])
    # склейки в сцену и из неё — чистые, биты сценария по-прежнему совпадают с планами
    assert cb[2]["transitionIn"]["type"] == cb[3]["transitionIn"]["type"] == "cut" and not cb[1].get("transitionOut")
    assert len(b.script["beats"]) == len(cb) == len(b.segments) and [c["n"] for c in cb[:4]] == [1, 2, 9, 3]
    assert b.checks["cuts_on_beats"] and b.checks["world_consistency"] and b.checks["color_consistency"]


def test_hybrid_keeps_the_scene_and_adds_no_other_insert():
    p = sv.build(_ctx(), _script(), TRACK)
    notes = hybrid.apply(p, LIB, BRAND)
    assert _cut(p) == [2] and p.hybrid_mid == ["scene"] and len(p.hybrid["scenes"]) == 1
    assert sum(bool(c.get("lib3d")) for c in p.props["clips"]) == 1 and 0.1 < p.hybrid["share3d"] < 0.35
    assert not any(s["kind"] == "end" for s in p.props["stages"]) and any("раскрытия" in n for n in notes)


def test_which_scene():
    pick = lambda **kw: sv.build(_with(_ctx(), **kw), _script(), TRACK).props["clips"][2]["lib3d"]     # noqa: E731

    def _with(ctx, **kw):
        for k, v in kw.items():
            setattr(ctx, k, v)
        return ctx
    # открытие чехла в 3D — никогда; давно не бывшая — первой; режиссёр попросил заменить — другая
    assert pick(recent_scenes={"sc_wall_lean": 5, "sc_ring_float": 4, "sc_sea_domino": 3}) == "sc_sea_domino_black"
    assert pick(bad_shots={"lib3d:sc_wall_lean_black", "lib3d:sc_ring_float_black"}) == "sc_sea_domino_black"
    # новый чехол (…_v3) — раньше прежних, но не два ролика подряд
    lib = {**LIB, "sc_ring_float_black": {**LIB["sc_ring_float_black"], "file": "sc_ring_float_black_v3.mp4"}}
    assert pick(lib3d=lib, recent_scenes={"sc_ring_float": 1, "sc_wall_lean": 5}) == "sc_ring_float_black"
    assert pick(lib3d=lib, recent_scenes={"sc_ring_float": 5, "sc_wall_lean": 1}) != "sc_ring_float_black"
    only = {k: v for k, v in LIB.items() if not k.startswith("sc_") or "table_open" in k}
    p = sv.build(_ctx(lib=only), _script(), TRACK)
    assert not _cut(p) and any("нет сцены" in n for n in p.notes)


def test_length_of_the_video_stays_in_bounds():
    # 16 долей по 0.6 с = 9.6 с + такт 2.4 с = 12 с
    p = sv.build(_ctx(good_total_s=10.2, max_total_s=11.0), _script(), TRACK)
    assert not _cut(p) and any("длиннее 11" in n for n in p.notes)               # бит 2 (1.8 с) отдать нечего
    s = _script()
    s["beats"][1]["beats"], s["beats"][2]["beats"] = [4, 8], [9, 13]              # бит 2 — 3 с: полтакта отдаёт он
    ctx = _ctx(good_total_s=10.2, max_total_s=11.0)
    ctx.shots = ctx.shots + [shot("c", 0.0, 4.5, action="insert", start_state="open", end_state="open", shows_inside=True)]
    p = sv.build(ctx, s, TRACK)
    c = p.props["clips"]
    assert _cut(p) == [2] and c[1]["durationInFrames"] == round(3 * 0.6 * 30) and p.duration_s == pytest.approx(10.8)
    assert cutaway.length(0.6, 100) == 4 and cutaway.length(0.4, 75) == 4 and cutaway.length(0.7, 171.4) == 2


def test_owner_texts_and_long_scripts_are_left_alone():
    assert not _cut(sv.build(_ctx(), {**_script(), "locked_text": True}, TRACK))
    five = {"chosen": [{}] * 5}
    assert cutaway.insert(_script(), five, 0.6, 100, _ctx()) == (_script(), five, None)
    assert cutaway.settings({"hybrid": {"cutaway": {"preview": True}}}, False) is None
    assert cutaway.settings({"hybrid": {"cutaway": {"preview": True}}}, True)["max_total_s"] == cutaway.MAX_TOTAL_S


def test_report_line_with_a_scene():
    """Репетиция 22.12: у 3D-сцены не было поля «руки» — отчёт упал, хотя ролик уже лежал на Диске."""
    from scripts import make_videos as mv
    p = sv.build(_ctx(), _script(), TRACK)
    assert [x["hands"] for x in p.shots if str(x.get("shot")).startswith("lib3d:")] == ["none"]
    line = mv.shots_line(p.shots)
    assert line.count(" → ") == len(p.shots) - 1 and "None" not in line
    assert mv.shots_line([{"role": "hook", "world": "gloves", "color": "black", "hands": "gloves"},
                          {"role": "feature", "world": "gloves", "color": "black", "hands": None}]) \
        == "hook (gloves, black, руки gloves) → feature (gloves, black)"
