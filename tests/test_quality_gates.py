"""Блок 1 «ворота качества» (владелец 21.12: «делай по порядку… по этапно и качественно»).

- ролик с ❌ режиссёра после пересборки — не ролик дня: qc.txt «НЕ ПУБЛИКОВАТЬ» в папке (вкладка — «Проверь»),
  manifest.publish = false;
- ❌ без правок режиссёра, но с провалом хука — пересборка с другим планом хука;
- карта «внутри видно» (qc/inside): отрезки, окно доказательства, поток.
"""
from agents import fixes
from qc import inside
from scripts.make_videos import no_publish_text


def test_no_publish_text_names_the_reasons_in_russian():
    r = {"no_publish": ["режиссёр ❌ после пересборки"], "no_publish_issues": ["text over a plant"]}
    t = no_publish_text(r)
    assert t.startswith("НЕ ПУБЛИКОВАТЬ")
    assert "- режиссёр ❌ после пересборки" in t and "- text over a plant" in t
    assert "Замечания режиссёра" not in no_publish_text({"no_publish": ["x"]})


def test_hook_failure_without_director_fixes_swaps_the_hook_shot():
    assert fixes.from_failed(["first_2s_has_motion"]) == [{"op": "swap_shot", "beat": 1}]
    assert fixes.from_failed(["text_readable"]) == []
    assert fixes.from_failed(None) == []
    sc = {"id": "s", "beats": [{"n": 1, "role": "a_introducing_open", "beats": [1, 4]},
                               {"n": 2, "role": "open_inside", "beats": [5, 8]}]}
    cast = [{"n": 1, "shot": "f1#0-4", "file": "a.mov"}, {"n": 2, "shot": "f2#0-4", "file": "b.mov"}]
    _, bad, notes = fixes.apply(sc, fixes.from_failed(["first_frame_explains_product"]), cast)
    assert bad == {"f1#0-4"} and notes


def _entry(full, crop=None, a=1.0, flow=None):
    return {"v": inside.VERSION, "fps": 4, "a": a, "full": full, "crop": crop or [None] * len(full),
            "flow": flow or [10.0] * len(full)}


def test_inside_runs_and_proof_window():
    e = _entry([0.1, 0.2, 0.3, 0.7, 0.8, 0.9, 0.85, 0.6, 0.2])
    assert inside.runs(e) == [(1.75, 3.0)]
    pr = inside.proof(e)
    assert pr == {"on": 1.75, "off": 3.0, "open": True}
    # открыт с первого кадра: окно есть, но открытия зритель не видит
    e2 = _entry([0.9] * 6)
    assert inside.proof(e2)["open"] is False
    # внутри видно меньше секунды — не доказательство
    assert inside.proof(_entry([0.1, 0.9, 0.9, 0.9, 0.1, 0.1])) is None
    # вырезка вокруг чехла дополняет весь кадр
    e3 = _entry([0.1, 0.1, 0.2, 0.2, 0.2, 0.2], crop=[None, None, 0.8, 0.9, 0.9, 0.7])
    assert inside.runs(e3) == [(1.5, 2.5)]
    assert inside.proof({**e, "v": inside.VERSION + 1}) is None


def test_mean_flow_over_a_source_window():
    e = _entry([0.1] * 8, flow=[0, 2, 4, 6, 8, 10, 12, 14])
    assert inside.mean_flow(e, 1.0, 2.0) == 3.0          # кадры 1.125 … 1.875
    assert inside.mean_flow(None, 0, 1) is None


# ---------------------------------------------------------------- хук-доказательство в монтаже по сценарию
import random                                              # noqa: E402

import pytest                                              # noqa: E402

from audio.music import Track                              # noqa: E402
from planner import proof, script_video                    # noqa: E402
from planner.templates import Ctx                          # noqa: E402

TRACK = Track("x", "x", 100.0, 0.0, [round(i * 0.6, 3) for i in range(40)])


def shot(fid, start, dur, p=None, flow=8.0, **vision):
    v = {"world": "studio_paper", "color": "black", "action": "rotate", "hands": "bare", "start_state": "closed",
         "end_state": "closed", "shows_inside": False, "hero_score": 6, "case_bbox": [0.3, 0.4, 0.4, 0.3],
         "setting": "studio", "both_colors_in_frame": False, "case_visible_ratio": 1.0}
    v.update(vision)
    s = {"file": {"id": fid, "name": f"{fid}.mov", "probe": {"hdr": False, "has_audio": True}},
         "shot": {"id": f"{fid}#{start:.2f}-{start + dur:.2f}", "start": start, "end": start + dur, "dur": dur,
                  "metrics": {"text_luma": 0.6}, "vision": v}}
    n = int(dur * 4)
    s["shot"]["inside"] = _entry((p or [0.1] * n)[:n] + [0.1] * max(0, n - len(p or [])), a=start, flow=[flow] * n)
    return s


def shots(open_flow=8.0, with_open=True):
    out = [shot("st1", 0.0, 4.0, flow=1.0), shot("st2", 0.0, 4.0, flow=1.5),
           shot("in", 0.0, 5.0, p=[0.9] * 20, flow=5.0, start_state="open", end_state="open", shows_inside=True)]
    if with_open:
        # улица: 1 с закрытый, потом открыт и внутри видно до конца дубля
        out.append(shot("op", 0.0, 5.0, p=[0.1] * 4 + [0.9] * 16, flow=open_flow, world="street_hands",
                        action="open", end_state="open", shows_inside=True))
    return out


def script3d():
    return {"id": "g1", "type": "premium_product", "purpose": "organic", "world": "studio_paper", "color": "black",
            "hook": {"text": ["Your condoms need a case."], "mechanic": "bold_claim"},
            "beats": [
                {"n": 1, "beats": [1, 3], "role": "a_introducing_open", "shot_need": {"need": "hero_closed"},
                 "on_screen": "Your condoms need a case."},
                {"n": 2, "beats": [4, 8], "role": "a_fact_single", "shot_need": {"need": "hero_closed"},
                 "on_screen": "Ultra-slim eco-leather."},
                {"n": 3, "beats": [9, 14], "role": "open_inside", "shot_need": {"need": "open_inside"},
                 "on_screen": "Holds 2."},
                {"n": 4, "beats": [15, 16], "role": "a_hard_stop_loop", "match_to": 1}],
            "audio": {"mode": "music"},
            "visual_pack": {"layout": "L1", "text_anim": "reveal", "transition_3d": None, "pace": "medium"},
            "captions": {"tiktok": "x #condomcase #plaire #edc"}}


def gctx(sh):
    c = Ctx(sh, [], random.Random(1), 30, 6)
    c.gates = {"relaxed": False}
    return c


def test_reshape_makes_the_hook_a_proof_shot_of_any_world():
    sc, why = proof.reshape(script3d(), 0.6, shots(), lambda b: 1)
    assert why is None and sc["proof"] == "hook"
    b0 = sc["beats"][0]
    assert b0["shot_need"]["need"] == "open_proof" and b0["shot_need"]["any_world"]
    assert b0["beats"] == [1, 4]                               # 4 × 0.6 = 2.4 с ≥ 2.0
    sc2, _ = proof.reshape(script3d(), 0.5, shots(), lambda b: 1)
    assert sc2["beats"][0]["beats"] == [1, 4] and sc2["beats"][-1]["beats"][1] == 16   # сумма долей та же
    _, why2 = proof.reshape(script3d(), 0.6, shots(with_open=False), lambda b: 1)
    assert why2 and "чёрный чехол открывается" in why2


def test_proof_hook_is_placed_where_the_case_opens_and_is_locked():
    sh = shots()
    p = script_video.build(gctx(sh), script3d(), TRACK)
    assert p.segments[0].name == "op.mov" and p.segments[0].locked
    # открытие в кадре: внутри видно с 1.0 с дубля, отрезок начинается за 0.8 с до этого
    assert abs(p.segments[0].src_start - 0.2) < 1e-6
    m = proof.measure(p, {s["shot"]["id"]: s["shot"] for s in sh}, 30)
    assert m["ok"] and m["inside_s"] >= 1.0 and m["first_s"] <= 2.0 and m["hook_flow"] == 8.0


def test_no_proof_shot_rejects_the_script_unless_relaxed():
    with pytest.raises(script_video.ScriptError, match="бит доказательства"):
        script_video.build(gctx(shots(with_open=False)), script3d(), TRACK)
    c = gctx(shots(with_open=False))
    c.gates = {"relaxed": True}
    p = script_video.build(c, script3d(), TRACK)                # пометка «не публиковать» — в make_videos
    m = proof.measure(p, {s["shot"]["id"]: s["shot"] for s in shots(with_open=False)}, 30)
    assert not m["ok"] and "внутри чехла видно" in m["why"]


def test_hook_without_measured_motion_is_not_taken():
    with pytest.raises(script_video.ScriptError, match="нет кадр"):
        script_video.build(gctx(shots(open_flow=1.0)), script3d(), TRACK)


def test_measure_ignores_frames_under_3d():
    sh = shots()
    p = script_video.build(gctx(sh), script3d(), TRACK)
    by = {s["shot"]["id"]: s["shot"] for s in sh}
    p.props["stages"] = [{"from": 0, "durationInFrames": 60}]   # 3D поверх первых 2 с
    m = proof.measure(p, by, 30)
    assert not m["ok"] and m["inside_s"] < 1.0
