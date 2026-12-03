"""Этап 2 агентов: монтаж по сценарию (биты → кадры → план), без рендера."""
import json
import random
from pathlib import Path

import pytest

from audio.music import Track
from planner import script_video
from planner.templates import Ctx

ROOT = Path(__file__).resolve().parent.parent


def shot(fid, start, dur, **vision):
    v = {"world": "gloves", "color": "black", "action": "rotate", "hands": "gloves", "start_state": "closed",
         "end_state": "closed", "shows_inside": False, "hero_score": 6, "case_bbox": [0.25, 0.45, 0.75, 0.7],
         "setting": "hands", "both_colors_in_frame": False, "case_visible_ratio": 1.0}
    v.update(vision)
    return {"file": {"id": fid, "name": f"{fid}.mov", "probe": {"hdr": False, "has_audio": True}},
            "shot": {"id": f"{fid}#{start:.2f}-{start + dur:.2f}", "start": start, "end": start + dur, "dur": dur,
                     "metrics": {"text_luma": 0.6}, "vision": v}}


SHOTS = [shot("a", 9.5, 4.75, action="reveal", end_state="open"),
         shot("b", 0.0, 3.2, action="insert", start_state="open", end_state="open", shows_inside=True),
         shot("b", 3.2, 3.2, action="close", start_state="open", end_state="closed"),
         shot("a", 14.25, 4.75, action="rotate", start_state="open", end_state="closed")]


def ctx():
    return Ctx(SHOTS, [], random.Random(1), 30, 6)


def script(i=0):
    return json.loads((ROOT / "agents/scripts/stage2_manual.json").read_text())["scripts"][i]


def test_asmr_script_builds_with_live_sound_and_loop():
    p = script_video.build(ctx(), script(0), None)
    assert p.audio_mode == "source" and len(p.src_audio) == 5          # живой звук на всех битах + луп
    sc = p.props["screens"]
    assert sc[0]["from"] == 0 and not sc[0]["animateIn"]               # хук целиком с кадра 0
    assert sc[-1]["holdEnd"] and sc[-1]["text"] == sc[0]["text"]       # луп → тот же хук
    assert p.segments[-1].shot_id.endswith("#loop") and not p.segments[-1].reverse
    assert all(p.checks[k] for k in ("world_consistency", "reading_time_ok", "cuts_on_beats"))
    assert not p.sfx                                                    # живой звук вместо SFX


def test_text_too_long_for_beat_is_rejected():
    s = script(0)
    s["beats"][1]["on_screen"] = "This sentence has far too many words here"
    with pytest.raises(script_video.ScriptError, match="слов на экране|читается"):
        script_video.build(ctx(), s, None)


def test_missing_footage_is_infeasible():
    s = script(0)
    s["beats"][1]["shot_need"]["need"] = "open_shows_2"                 # «видно 2 шт.» — такого кадра нет
    with pytest.raises(script_video.ScriptError, match="нет кадр"):
        script_video.build(ctx(), s, None)


def test_grid_follows_music_beats():
    tr = Track("x", "x", 100.0, 0.0, [round(i * 0.6, 3) for i in range(40)])
    s = script(0)
    s["audio"] = {"mode": "music", "use_source_audio_on": ["close_click"]}
    p = script_video.build(ctx(), s, tr)
    assert abs(p.duration_s - 9.6) < 0.05                               # 16 долей × 0.6 с
    assert [c["t"] for c in p.src_audio] == [3.6]                       # живой звук только на щелчке
