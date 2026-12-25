"""Точный двойник чехла в 3D-библиотеке: включается флагом, прежние клипы не трогает, рендерится порциями."""
import json
from pathlib import Path

import pytest

from render3d import blender_library as bl, blender_scenes, case_look, library_plan as lp

ROOT = Path(__file__).resolve().parents[1]
OLD = list(blender_scenes.SHOTS)[:6]                              # прежние сцены с декорацией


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
    old = {f"{k}_{c}": {"file": f"{k}_{c}.mp4"} for k in OLD for c in ("cognac", "black")}
    new = {f"{k}_black": {"file": f"{k}_black_v3.mp4"} for k in OLD[:4]} | {f"{OLD[0]}_cognac": {"file": "a_v3.mp4"}}
    got = lp.daily_clips({"clips": {**old, "cut_float_black": {"file": "f.webm"}}, "twin": new}, True)
    assert sorted(k for k in got if k.endswith("_black")) == sorted(["cut_float_black"] + [f"{k}_black" for k in OLD[:4]])
    assert sum(k.endswith("_cognac") for k in got) == 6                          # коньячных новых мало — все на месте
    assert len(lp.daily_clips({"clips": old, "twin": new})) == 12               # флаг выключен — как раньше


def test_motion_scenes_push_out_the_rest_of_their_colour():
    """Владелец 22.12: «чтобы 3д видео не выглядели как ИИ видео, а скорее как 3d motion»."""
    old = {f"{k}_{c}": {"file": f"{k}_{c}.mp4"} for k in OLD for c in ("cognac", "black")}
    new = {f"sc_mo_{k}_black": {"file": f"mo_{k}_black_v3.mp4"} for k in ("table", "stack", "air", "rise")}
    new |= {f"{OLD[0]}_black": {"file": "a_v3.mp4"}, "sc_mo_stack_cognac": {"file": "mo_stack_v3.mp4"},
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


def test_inside_of_the_case_redraws_only_the_opening_shots(monkeypatch, tmp_path):
    """Правка нутра (foil_pack.py) не должна перерисовывать всю библиотеку: в закрытом чехле его не видно."""
    from render3d import blender_scenes, blender_pack, day_scenes, motion_scenes
    shots = lp.all_shots()
    inside = lp.opening()
    assert {"open_reveal", "cut_open", "dark_macro_open", "sc_table_open", "sc_mo_open", "tr_open", "sc_mx_hall",
            *day_scenes.OPENING} == inside <= set(shots)
    assert {*blender_pack.OPENING, *blender_scenes.OPENING} <= inside and "sc_mo_open" in motion_scenes.SHOTS
    before = {s: lp.twin_key(s) for s in shots}
    assert {before[s] for s in shots if s not in inside} == {lp.twin_key()}          # закрытые — ключ цвета, без нутра
    here = tmp_path / "render3d" / "motion"
    here.mkdir(parents=True)
    for f in ("case_v3.py", "case_look.py", "foil_pack.py", "motion/foil_pack.npz"):
        (tmp_path / "render3d" / f).write_bytes((ROOT / "render3d" / f).read_bytes())
    monkeypatch.setattr(lp, "ROOT", tmp_path)
    assert {s: lp.twin_key(s) for s in shots} == before
    with (tmp_path / "render3d" / "foil_pack.py").open("a") as h:
        h.write("# другая фольга\n")
    assert {s for s in shots if lp.twin_key(s) != before[s]} == inside
    with (tmp_path / "render3d" / "case_v3.py").open("a") as h:
        h.write("# другая форма\n")
    assert all(lp.twin_key(s) != before[s] for s in shots)                           # форма чехла видна везде


def test_closed_clips_shot_before_the_new_inside_stay():
    """22.12: поменялось только нутро — ключ закрытых планов прежний, их 60 клипов не перерисовываются. Поменялась
    форма, цвет или кожа снаружи — этот тест больше не нужен, а библиотека должна перерисоваться."""
    assert lp.twin_key() == "twin-510ec23dfa"
    assert lp.twin_key("sc_mo_open").startswith("twin-510ec23dfa-")


def test_the_weekly_run_draws_only_what_the_videos_take():
    """25.12: в воскресной очереди стояло 25 прежних сцен (подиум, полосы света, декорации) — в ролики они не идут."""
    from render3d import day_scenes as day, transitions as tr
    lc = lp.lib_cfg(json.loads((ROOT / "config.json").read_text(encoding="utf-8")))
    got = lp.plan_shots(lc)
    assert set(day.SHOTS) | set(tr.SHOTS) | {"cut_float", "cut_drop"} <= set(got)      # новая сцена в коде рисуется сама
    assert not set(got) & (set(bl.SHOTS) | set(blender_scenes.SHOTS)) and not [s for s in got if s.startswith(("sc_mo_", "dark_"))]
    every = {f"{s}_{c}": {"file": f"{s}_{c}_v3.mp4", "shot": s, "shut": 3.1 if s in day.OPENING else None} for s in lp.all_shots()
             for c in lp.colors_of(s)}
    taken = {k.rpartition("_")[0] for k in lp.daily_clips({"twin": every}, True)}
    assert {s for s in taken if s.startswith("sc_")} <= set(got)                       # ролик не берёт сцену, за которой не следят
    assert lp.plan_shots(lc, "turntable, sc_st_toss") == ["turntable", "sc_st_toss"]   # руками — любые
    assert lp.plan_shots({**lc, "pack_shots": ["cut_open"]})[: len(bl.SHOTS)] == list(bl.SHOTS)   # списки в config.json — как написаны
    assert "turntable" in lp.plan_shots({**lc, "case": "glb"})
