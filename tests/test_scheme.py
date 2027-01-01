"""Схемы ролика (planner/scheme): чехол открывают, достают из кармана или он раскрыт с первого кадра; цена в конце.

Владелец 01.01 «Начинай с 1,2,3»: причина купить, цена в конце, меньше повторов; посмотрел две пробы — «Включить новое».
"""
import copy
import datetime as dt
import json
import random
from pathlib import Path

import pytest

from agents import bank, caster, scenes
from planner import media, proof, scheme, script_video, story, trial, tune
from qc import inside, seen
from tests.test_story import LIB, TRACK, WHOLE, ctx, script, studio, take

CFG = json.loads((Path(__file__).parents[1] / "config.json").read_text(encoding="utf-8"))
ACT = {"sc_st_float_cognac": {"shot": "sc_st_float", "file": "f.mp4", "color": "cognac", "frames": 156, "fps": 30, "kind": "scene", "ink": "#121212",
                              "accent": 3.1, "shut": 3.1, "desc": "an open case drops and snaps shut"},
       "sc_mo_land_cognac": {**LIB["sc_mo_land_black"], "color": "cognac", "file": "l.mp4"}}
POCKET = {"scheme": "taken", "start": 1.0, "end": 6.5, "hook": [1.0, 3.6], "out": 1.75, "hit": 2.5, "open": [4.5, 4.75, 6.5]}
TABLE = {"scheme": "shown", "start": 0.0, "end": 6.0, "hook": [0.0, 6.0], "speed": 2.0, "then": ["desk"]}


@pytest.fixture(autouse=True)
def switched_on():
    scheme.STATE.update(on=True, rest_days=14)
    yield
    scheme.STATE.update(on=False, rest_days=0)


def start(fid, letters, mark, color, box=(0.55, 0.75), flow=8.0, **k):
    """Начало другой схемы: план из разметки openings."""
    s = take(fid, letters, color, box, mark["start"], **k)
    s["shot"].update(scheme=mark["scheme"], mark=mark, no_hook=True)
    s["shot"]["inside"]["flow"] = [flow] * len(letters)
    return s


def pocket(**k):
    #            рука в кармане | чехол в руке            | открывают | внутри видно
    return start("club", "nnn" + "c" * 11 + "o" + "i" * 7, POCKET, "cognac", **k)


def table(**k):
    return start("macro", "i" * 24, TABLE, "black", world="studio_paper", hands="none", **k)


def made(shots, sc, lib=None, **k):
    c = ctx(shots, **k)
    c.lib3d, c.end_card = lib or LIB, {"site": "plaire.eu", "logo": None, "aspect": 3.0, "what": "The condom case", "cta": "Link in bio"}
    return script_video.build(c, sc, copy.deepcopy(TRACK), motion_on=True)


def test_on_in_daily_videos_since_the_owner_said_yes():
    """01.01.2027: две пробы показаны, ответ владельца — «Включить новое»."""
    assert CFG["schemes"]["enabled"] is True and CFG["end_card"]["price"]["enabled"] is True
    assert scheme.use(CFG) is True and scheme.on() is True
    off = {"schemes": {"enabled": False, "preview": True}}
    assert scheme.use(off) is False and scheme.use(off, trial=True) is True and scheme.use({}) is False


def test_ordinary_script_never_sees_the_other_openings():
    shots = [take("whole", WHOLE), table(), studio()]
    p = made(shots, script())
    assert p.segments[0].name == "whole.mov" and not any(s.name == "macro.mov" for s in p.segments)
    alone = ctx([table(), studio()])
    assert not story.pick(story.shape(script()), alone.shots, alone, 1.0, 120)["ok"]
    assert all(not s["shot"].get("scheme") for s in scheme.plain(shots)) and scheme.heads(shots, "shown") == [shots[1]]


def test_case_is_taken_out_then_opened_in_the_same_take_and_snaps_shut_in_3d():
    shots = [pocket()]
    sc = {**script(color="cognac", scheme="taken"), "act3d": "sc_st_float"}
    p = made(shots, sc, ACT)
    hook, mid, shut = p.segments[:3]
    c0, c1, c2 = p.props["clips"][:3]
    assert hook.name == mid.name == "club.mov" and c2["lib3d"] == "sc_st_float_cognac"
    assert POCKET["hook"][0] <= hook.src_start and hook.src_start + hook.src_dur <= POCKET["hook"][1] + 0.1       # чехол ещё закрыт
    assert scheme.OUT_S[0] <= POCKET["out"] - hook.src_start <= scheme.OUT_S[1]                                     # рука успела войти в карман
    assert mid.src_start >= hook.src_start + hook.src_dur - 0.1                                                     # назад по времени не идём
    assert POCKET["open"][1] - mid.src_start <= scheme.LIFT_S[1] + 0.05                                             # и сразу открывают
    assert c0["opens"] == pytest.approx(POCKET["hit"] - hook.src_start, abs=0.05)                                   # удар — когда чехол вышел
    click = next(x["t"] for x in p.sfx if x["kind"] == "magnet")
    assert click == pytest.approx(c2["from"] / 30 + c2["shut"], abs=0.05) and c2["shut"] >= 0.5
    beat = click / 0.5
    assert abs(beat - round(beat)) * 0.5 <= 0.05                                                                    # щелчок — в долю
    assert c2["act"] == "shut" and not tune.hidden(c2)                                                              # склейка перед 3D видна
    assert p.props["clips"][3].get("pack")
    p.script = {**sc, "proof": "hook"}
    assert script_video.checks(p, 0.5)["world_consistency"]                                                         # 3D под щелчок задумано


def test_proof_window_is_longer_while_the_case_is_still_in_the_pocket():
    shots = [pocket()]
    p = made(shots, {**script(color="cognac", scheme="taken"), "act3d": "sc_st_float"}, ACT)
    p.script = {"scheme": "taken"}
    by = {s["shot"]["id"]: s["shot"] for s in shots}
    assert proof.measure(p, by, 30)["ok"] and proof.measure(p, by, 30)["first_s"] <= 3.0
    assert scheme.window(None) == scheme.window({"scheme": None}) == inside.WINDOW and scheme.window({"scheme": "taken"}) == 4.0


def test_open_from_frame_one_then_hands_shut_it():
    shots = [table(flow=2.5), take("desk", WHOLE), studio()]
    p = made(shots, script(scheme="shown"))
    hook, mid, shut = p.segments[:3]
    assert [s.name for s in (hook, mid, shut)] == ["macro.mov", "desk.mov", "desk.mov"]
    assert shut.src_start == pytest.approx(mid.src_start + mid.src_dur, abs=0.1)                                    # один кусок до закрытия
    assert hook.slow > 1.5 and hook.src_start + hook.src_dur * hook.slow <= TABLE["hook"][1] + 0.05                 # живее снятого
    assert "opens" not in p.props["clips"][0]                                                                       # открывать нечего
    p.script = {"scheme": "shown"}
    got = proof.measure(p, {s["shot"]["id"]: s["shot"] for s in shots}, 30)
    assert got["ok"] and got["first_s"] <= 0.3 and got["hook_flow"] >= inside.FLOW_MIN


def test_slow_table_shot_without_the_speed_is_not_a_hook():
    s = table(flow=2.5)
    b1 = {"role": "a_introducing_open", "on_screen": "Open, / it's a condom case.", "n": 1}
    assert scheme.starts("shown", b1, s, 2.0, False)
    s["shot"]["mark"] = {**TABLE, "speed": 1.0}
    assert scheme.starts("shown", b1, s, 2.0, False) == []


def test_speed_goes_into_the_cut():
    at, lead, rate = media.seek(2.0, 30, 2.0)
    assert "/2.0000" in lead and rate.startswith("fps=30") and at < 2.0
    assert media.seek(2.0, 30)[1].startswith("setpts=PTS-(")                                                        # обычный план — как был


def test_marks_are_inside_the_takes_and_say_what_is_on_screen():
    n = 0
    for name, t in seen.takes().items():
        for m in t.get("openings") or []:
            n += 1
            assert m["scheme"] in (scheme.TAKEN, scheme.SHOWN) and 0 <= m["start"] < m["end"] <= t["dur"]
            assert m["start"] <= m["hook"][0] < m["hook"][1] <= m["end"] and m["stage"]["id"] and m["stage"]["open"] and m["stage"]["suits"]
            assert t.get("spans") and t.get("path")
            if m["scheme"] == scheme.TAKEN:
                go, see, off = m["open"]
                assert m["hook"][0] < m["out"] < m["hit"] <= m["hook"][1] + 0.5 < go < see < off <= m["end"]
    assert n >= 2
    ids = [m["stage"]["id"] for t in seen.takes().values() for m in (t.get("openings") or ())]
    assert len(ids) == len(set(ids)) and not set(ids) & {(t.get("stage") or {}).get("id") for t in seen.takes().values()}


def test_openings_become_shots_past_the_quality_filter():
    f = {"id": "F", "name": "IMG_7027.MOV", "probe": {"dur": 9.83}, "shots": []}
    (s,) = seen.openings(f)
    assert s["shot"]["scheme"] == "taken" and caster.v(s)["color"] == "cognac" and caster.v(s)["focus_ok"] is True
    assert caster.v(s)["start_state"] == "closed" and s["shot"]["no_hook"] is True
    assert seen.openings(f, [(1.0, 2.0)]) == [] and seen.openings({**f, "name": "nothing.mov"}) == []


def test_approved_texts_stand_in_the_queue_and_a_trial_one_waits(monkeypatch):
    rows = {e["id"]: e for e in bank.items()}
    day, state = dt.date(2027, 1, 12), {}
    assert not any(rows[k].get("trial") for k in ("walletbends", "openclosed")) and rows["walletbends"]["problem"] is True
    assert {"walletbends", "openclosed"} <= {e["id"] for e in bank.queue(state, day)}
    monkeypatch.setattr(bank, "items", lambda: [{**rows["openclosed"], "trial": True}, rows["walletbends"]])
    assert [e["id"] for e in bank.queue(state, day)] == ["walletbends"]


def test_scene_of_the_day_offers_the_scheme_only_when_it_is_on(monkeypatch):
    monkeypatch.setattr(seen, "takes", lambda: {"club.mov": {"openings": [{**POCKET, "stage": {"id": "pocket", "place": "a club"}}]}})
    assert [x[0] for x in scenes.every([pocket()])] == ["club.mov"] and scenes.every([pocket()])[0][3] == "taken"
    scheme.STATE["on"] = False
    assert scenes.every([pocket()]) == []


def test_director_is_told_how_the_video_starts():
    assert "pocket" in story.act_note("sc_st_float", {"scheme": "taken"}) and "3D" in story.act_note("sc_st_float", {"scheme": "taken"})
    assert "answer" in story.act_note(None, {"scheme": "shown"})
    assert story.act_note(None, {}) == story.NOTE


def test_price_stands_in_the_rows_the_card_already_has():
    c = ctx([take("whole", WHOLE), studio()])
    card = {"site": "plaire.eu", "logo": None, "aspect": 3.0, "what": "The condom case", "cta": "Link in bio"}
    c.end_card = card
    plain = script_video.build(c, script(), copy.deepcopy(TRACK), motion_on=True).props["endFrame"]
    c.end_card = {**card, "cost": "€29", "ship": "Free EU shipping"}
    paid = script_video.build(c, script(), copy.deepcopy(TRACK), motion_on=True).props["endFrame"]
    assert "cost" not in plain and (paid["cost"], paid["ship"]) == ("€29", "Free EU shipping")
    assert {k: v for k, v in paid.items() if k not in ("cost", "ship")} == plain                                   # карточка на том же месте
    assert script_video.CARD_WIDE > script_video.CARD_HALF
    brand = json.loads((Path(__file__).parents[1] / "brand.json").read_text(encoding="utf-8"))["product"]
    assert brand["price"] == "€29" and brand["shipping_short"] == "Free EU shipping"
    tsx = (Path(__file__).parents[1] / "remotion/src/components/EndFrame.tsx").read_text(encoding="utf-8")
    assert "${spec.what} · ${spec.cost}" in tsx and "${spec.site} · ${spec.ship}" in tsx


def test_the_same_footage_does_not_open_two_videos_in_two_weeks():
    day = dt.date(2027, 1, 20)
    days = [{"date": "2027-01-08", "first_shots": ["F~rev#0.10-4.60"], "segments": ["F~rev#0.10-4.60"]}]
    far = story.memory(days, day)
    assert far["hooks"] == [(12, {"F~rev"})] and story._began("F", {"F~rev"}) and not story._began("G", {"F~rev"})
    assert story.memory(days, day + dt.timedelta(days=2))["hooks"][0][0] == 14 and not story.memory(days, day + dt.timedelta(days=2))["chains"]
    assert not story.memory(days, day + dt.timedelta(days=3))["hooks"]
    rows = [{"id": i, "color": c, "rest": r, "joined": j} for i, c, r, j in
            (("a", "black", True, True), ("b", "cognac", False, True), ("c", "black", False, False))]
    assert [x["id"] for x in scheme.awake(rows)] == ["b"]                                       # весь чёрный отдыхает — цвет уступает
    old = [{"id": i, "rest": True, "joined": j, "age": n} for i, j, n in (("w", True, 7), ("x", True, 14), ("y", False, 13), ("z", True, 9), ("v", True, 3))]
    assert [x["id"] for x in scheme.awake(old)] == ["x", "z", "w"] and scheme.awake(rows[2:]) == rows[2:]        # отдыхают все — самые давние
    scheme.STATE["on"] = False
    assert scheme.awake(rows) == rows and scheme.rest_days(5) == 5 and not story._began("F", {"F~rev"})
    assert CFG["schemes"]["rest_days"] == 14


def test_music_trial_is_silent_although_daily_videos_speak():
    assert CFG["voice"]["enabled"] is True
    assert trial.voice(CFG, trial.parse("try:walletbends@club_pocket:energetic")) is None
    assert trial.voice(CFG, trial.parse("try:walletbends:voice")) and trial.voice(CFG, None)
    src = (Path(__file__).parents[1] / "scripts/make_videos.py").read_text(encoding="utf-8")
    assert "say = trial_mod.voice(cfg, trial)" in src


def test_random_is_not_needed():
    random.seed(1)
    shots = [pocket()]
    sc = {**script(color="cognac", scheme="taken"), "act3d": "sc_st_float"}
    a, b = (made(shots, copy.deepcopy(sc), ACT) for _ in range(2))
    assert [(s.name, s.src_start) for s in a.segments] == [(s.name, s.src_start) for s in b.segments]
