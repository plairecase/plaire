"""Блок 2 (критик 21.12): 2–3 надписи на ролик, одна система шрифта, звук только на событиях."""
import random

from audio.music import Track
from planner import block2, motion, script_video
from planner.templates import Ctx
from scripts.make_videos import text_timeline
from tests.test_quality_gates import CARD, shots

TRACK = Track("x", "x", 100.0, 0.0, [round(i * 0.6, 3) for i in range(40)])
B2 = {"texts_max": 3, "text_min_s": 1.5, "sfx_max": 5}


def five_texts():
    return {"id": "b2", "type": "premium_product", "purpose": "organic", "world": "studio_paper", "color": "black",
            "hook": {"text": ["Your condoms need a case."], "mechanic": "bold_claim"},
            "beats": [
                {"n": 1, "beats": [1, 3], "role": "a_introducing_open", "shot_need": {"need": "hero_closed"},
                 "on_screen": "Your condoms need a case."},
                {"n": 2, "beats": [4, 5], "role": "a_fact_single", "shot_need": {"need": "hero_closed"},
                 "on_screen": "Slim."},
                {"n": 3, "beats": [6, 9], "role": "a_fact_single", "shot_need": {"need": "hero_closed"},
                 "on_screen": "Ultra-slim eco-leather."},
                {"n": 4, "beats": [10, 14], "role": "open_inside", "shot_need": {"need": "open_inside"},
                 "on_screen": "Holds 2."},
                {"n": 5, "beats": [15, 16], "role": "a_hard_stop_loop", "match_to": 1}],
            "audio": {"mode": "music"},
            "visual_pack": {"layout": "L4", "text_anim": "words", "transition_3d": None, "pace": "medium"},
            "captions": {"tiktok": "x #condomcase #plaire #edc"}}


def test_settings_only_in_preview_until_enabled():
    cfg = {"block2": {"enabled": False, "preview": True, "sfx_max": 4}}
    assert block2.settings(cfg, preview=False) is None
    assert block2.settings(cfg, preview=True)["sfx_max"] == 4
    assert block2.settings({"block2": {"enabled": True}}, preview=False)["texts_max"] == 3
    assert block2.settings({}, preview=True) is None


def test_few_texts_keeps_hook_claim_and_last_line_word_for_word():
    sc = {"beats": [
        {"n": 1, "beats": [1, 3], "role": "a_introducing_open", "on_screen": "Hook line."},
        {"n": 2, "beats": [4, 7], "role": "a_fact_single", "on_screen": "Long fact here."},
        {"n": 3, "beats": [8, 9], "role": "a_fact_single", "on_screen": "Short."},           # 1.2 с — коротко
        {"n": 4, "beats": [10, 13], "role": "close_click", "on_screen": "Clicks shut."},   # утверждение
        {"n": 5, "beats": [14, 17], "role": "a_fact_single", "on_screen": "Last thought."}]}
    out, dropped = block2.few_texts(sc, 0.6)
    kept = [b["on_screen"] for b in out["beats"] if b.get("on_screen")]
    assert kept == ["Hook line.", "Clicks shut.", "Last thought."]
    assert set(dropped) == {"Long fact here.", "Short."}
    assert sc["beats"][1]["on_screen"] == "Long fact here."          # исходный сценарий не меняется
    # мало надписей — без изменений
    same, none_ = block2.few_texts({"beats": sc["beats"][:2]}, 0.6)
    assert none_ == [] and same["beats"][1]["on_screen"] == "Long fact here."


def test_last_beat_text_counts_only_the_time_before_the_card():
    sc = {"beats": [
        {"n": 1, "beats": [1, 3], "role": "a_introducing_open", "on_screen": "Hook line."},
        {"n": 2, "beats": [4, 6], "role": "a_fact_single", "on_screen": "Ultra-slim eco-leather."},
        {"n": 3, "beats": [7, 9], "role": "a_fact_single", "on_screen": "Fits a pocket.", "card_s": 1.0}]}
    out, dropped = block2.few_texts(sc, 0.6)                            # 1.8 − 1.0 = 0.8 с до карточки
    assert dropped == ["Fits a pocket."]
    assert out["beats"][1]["on_screen"] == "Ultra-slim eco-leather."


def test_build_with_block2_has_few_texts_one_layout_and_one_motion_system():
    c = Ctx(shots(), [], random.Random(1), 30, 6)
    c.gates = {"relaxed": False}
    c.end_card = CARD
    c.block2 = B2
    p = script_video.build(c, five_texts(), TRACK, motion_on=True)
    texts = [sc["text"] for sc in p.props["screens"]]
    assert len(texts) <= 3 and "Slim." not in texts
    assert p.block2 and any("Блок 2" in n for n in p.notes)
    assert {sc["layout"] for sc in p.props["screens"]} == {"L1"}
    assert not any(sc.get("plate") or sc.get("box") for sc in p.props["screens"])
    presets = set(p.text_motion)
    assert presets <= {"settle", block2.ENTER, block2.ACCENT, "underline_draw", block2.EXIT}
    for k, sc in enumerate(p.props["screens"]):
        m = sc["motion"]
        assert m["style"] == "apple" and not m.get("echo")
        assert m["enter"]["preset"] == ("settle" if k == 0 else block2.ENTER)
    # без блока 2 — как раньше (надписи всех битов)
    c2 = Ctx(shots(), [], random.Random(1), 30, 6)
    c2.gates = {"relaxed": False}
    c2.end_card = CARD
    p2 = script_video.build(c2, five_texts(), TRACK, motion_on=True)
    assert len(p2.props["screens"]) > len(texts) and not p2.block2


def test_uniform_motion_passes_motion_qc_variety():
    screens = [{"from": 0, "durationInFrames": 54, "text": "Your condoms need a case.", "role": "a"},
               {"from": 54, "durationInFrames": 60, "text": "Ultra-slim eco-leather.", "role": "b"},
               {"from": 114, "durationInFrames": 60, "text": "Holds 2.", "role": "c"}]
    used = motion.assign(screens, "native", 0.6, 30, random.Random(3), uniform=True)
    errs, _ = motion.qc({"screens": screens, "clips": [], "durationInFrames": 174}, 30, 0.6, used)
    assert not [e for e in errs if "пресетов" in e or "без акцента" in e], errs
    assert {sc["motion"]["exit"]["preset"] for sc in screens[:-1]} == {block2.EXIT}


def test_events_only_keeps_actions_card_and_spaced_cuts():
    cues = [
        {"t": 0.0, "kind": "whoosh", "force": True, "cut": 0},                       # отъезд хука
        {"t": 1.2, "kind": "pop", "force": True, "text": True},                      # вход надписи — украшение
        {"t": 1.7, "kind": "whoosh", "force": True, "cut": 54},
        {"t": 1.8, "kind": "hit", "force": True, "cut": 54},                         # удар наезда — украшение
        {"t": 2.4, "kind": "whoosh", "force": True, "cut": 72},                      # 0.7 с после прошлой склейки
        {"t": 3.6, "kind": "whoosh", "force": True, "cut": 108},
        {"t": 4.5, "kind": "magnet", "gain_db": -5},                                  # настоящее закрытие
        {"t": 5.4, "kind": "shutter", "force": True, "cut": 162},
        {"t": 6.6, "kind": "whoosh", "force": True, "cut": 198},
        {"t": 7.0, "kind": "tick", "gain_db": -14},                                   # акцент — украшение
        {"t": 8.4, "kind": "pop", "force": True, "card": True}]                      # карточка конца
    out = block2.events_only(cues, cap=5)
    kinds = [(c["kind"], c["t"]) for c in out]
    assert len(out) == 5 and all(c["force"] for c in out)
    assert ("magnet", 4.5) in kinds and ("pop", 8.4) in kinds
    assert not any(c.get("text") or c["kind"] in ("hit", "tick") for c in out)
    ts = sorted(c["t"] for c in out)
    assert all(b - a >= block2.EVENT_GAP - 1e-6 for a, b in zip(ts, ts[1:]))


def test_events_only_keeps_all_layers_of_one_3d_transition_as_one_event():
    cues = [{"t": 2.0, "kind": "whoosh", "force": True, "t3d": True},
            {"t": 2.4, "kind": "whoosh", "force": True, "t3d": True, "cut": 72},
            {"t": 2.9, "kind": "magnet", "force": True, "t3d": True},
            {"t": 2.95, "kind": "flicker", "force": True}]                           # блик фона — украшение
    out = block2.events_only(cues, cap=1)
    assert [c["t"] for c in out] == [2.0, 2.4, 2.9]


def test_text_timeline_without_gap_rule_for_sparse_text():
    props = {"fps": 30, "template": "script", "durationInFrames": 300,
             "clips": [{"from": 0, "durationInFrames": 150}, {"from": 150, "durationInFrames": 150}],
             "screens": [{"from": 0, "durationInFrames": 60, "text": "Hook."}], "endFrame": None}
    assert any("без текста" in e for e in text_timeline(props))
    assert not any("без текста" in e for e in text_timeline(props, gaps=False))
