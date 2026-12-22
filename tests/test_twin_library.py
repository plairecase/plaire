"""Точный двойник чехла в 3D-библиотеке: включается флагом, прежние клипы не трогает, рендерится порциями."""
import json
from pathlib import Path

import pytest

from render3d import blender_library as bl, case_look, library_plan as lp

ROOT = Path(__file__).resolve().parents[1]


def test_twin_clips_live_next_to_the_old_ones():
    glb, twin = {"case": "glb"}, {"case": "twin"}
    assert lp.store(glb) == ("clips", "tunes", "") and lp.store(twin) == ("twin", "tunes_twin", "_v3")
    assert lp.model_arg(twin, "black") == bl.TWIN and lp.model_arg(glb, "black").endswith("black.glb")


def test_daily_video_takes_the_new_case_only_with_the_flag():
    man = {"clips": {"cut_float_black": {"file": "cut_float_black.webm"}, "turntable_black": {"file": "t.mp4"}},
           "twin": {"cut_float_black": {"file": "cut_float_black_v3.webm"}, "cut_drop_black": {}}}
    assert lp.daily_clips(man)["cut_float_black"]["file"] == "cut_float_black.webm"
    on = lp.daily_clips(man, True)
    assert on["cut_float_black"]["file"] == "cut_float_black_v3.webm"
    assert on["turntable_black"]["file"] == "t.mp4" and "cut_drop_black" not in on      # не готов — прежний или никакого


def test_old_scenes_leave_when_there_are_enough_new_ones():
    old = {f"sc_{k}_{c}": {"file": f"{k}_{c}.mp4"} for k in "abcdef" for c in ("cognac", "black")}
    new = {f"sc_{k}_black": {"file": f"{k}_black_v3.mp4"} for k in "abcd"} | {"sc_a_cognac": {"file": "a_v3.mp4"}}
    got = lp.daily_clips({"clips": {**old, "cut_float_black": {"file": "f.webm"}}, "twin": new}, True)
    assert sorted(k for k in got if k.endswith("_black")) == ["cut_float_black"] + [f"sc_{k}_black" for k in "abcd"]
    assert sum(k.endswith("_cognac") for k in got) == 6                          # коньячных новых мало — все на месте
    assert len(lp.daily_clips({"clips": old, "twin": new})) == 12               # флаг выключен — как раньше


def test_motion_scenes_push_out_the_rest_of_their_colour():
    """Владелец 22.12: «чтобы 3д видео не выглядели как ИИ видео, а скорее как 3d motion»."""
    old = {f"sc_{k}_{c}": {"file": f"{k}_{c}.mp4"} for k in "abcdef" for c in ("cognac", "black")}
    new = {f"sc_mo_{k}_black": {"file": f"mo_{k}_black_v3.mp4"} for k in ("land", "stack", "air", "rise")}
    new |= {"sc_sea_domino_black": {"file": "sea_v3.mp4"}, "sc_mo_land_cognac": {"file": "mo_land_v3.mp4"},
            "cut_drop_black": {"file": "drop_v3.webm"}}
    got = lp.daily_clips({"clips": old, "twin": new}, True)
    assert sorted(k for k in got if k.endswith("_black")) == ["cut_drop_black"] + sorted(k for k in new if k.startswith("sc_mo_") and k.endswith("_black"))
    assert sum(k.endswith("_cognac") for k in got) == 7                          # коньячных motion мало — все на месте


def test_render_goes_in_portions_starting_with_the_most_used():
    inc = [{"clip": f"{s}_{c}", "shot": s, "part": f"{k}/2"} for s in ("a", "b", "c") for c in ("x", "y") for k in (0, 1)]
    got = lp.pick_clips(inc, {"max_clips": 3, "first": ["c", "b"]})
    assert list(dict.fromkeys(x["clip"] for x in got)) == ["c_x", "c_y", "b_x"] and len(got) == 6
    assert len(lp.pick_clips(inc, {})) == len(inc)


def test_env_overrides_config_for_a_manual_run(monkeypatch):
    cfg = {"3d": {"blender": {"case": "twin", "max_clips": 8}}}
    assert lp.is_twin(lp.lib_cfg(cfg)) and lp.lib_cfg(cfg)["max_clips"] == 8
    monkeypatch.setenv("LIB_CASE", "glb")
    monkeypatch.setenv("LIB_MAX", "2")
    assert not lp.is_twin(lp.lib_cfg(cfg)) and lp.lib_cfg(cfg)["max_clips"] == 2


def test_colour_fit_starts_from_the_look_taken_from_real_frames():
    assert bl.start_tune(bl.TWIN, "black") == {"spec": bl.DEFAULT_TUNE["black"]["spec"]}
    assert bl.start_tune("m.glb", "black") == bl.DEFAULT_TUNE["black"]
    rgb = case_look.LOOK["cognac"]["leather"]
    assert case_look.tuned(rgb, None) == pytest.approx(rgb)
    assert case_look.tuned(rgb, {"value": 0.5}) == pytest.approx([x / 2 for x in rgb])


def test_config_names_only_real_scenes():
    b = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["3d"]["blender"]
    assert set(b["first"]) <= set(lp.all_shots()) and 0 < b["max_clips"] <= 12
