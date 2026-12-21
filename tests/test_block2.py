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


def test_strong_cuts_move_boundaries_to_half_bars_without_shortening_the_hook():
    # доля трека 0.6 с, сетка 0.3 с (две ячейки на долю) → сильная доля каждые 4 ячейки
    sc = {"beats": [
        {"n": 1, "beats": [1, 7], "role": "a_introducing_open", "on_screen": "Hook line."},   # конец хука не двигаем
        {"n": 2, "beats": [8, 13], "role": "a_fact_single", "on_screen": None},
        {"n": 3, "beats": [14, 21], "role": "a_fact_single", "on_screen": None},
        {"n": 4, "beats": [22, 32], "role": "a_fact_single", "on_screen": "Last line.", "card_s": 1.2}]}
    out, moved = block2.strong_cuts(sc, 0.3, 0.6)
    ends = [b["beats"][1] for b in out["beats"]]
    assert ends[0] == 7 and ends[-1] == 32                     # хук и длина ролика те же
    assert all(e % 4 == 0 for e in ends[1:-1]) and moved == 2
    starts = [b["beats"][0] for b in out["beats"]]
    assert starts == [1] + [e + 1 for e in ends[:-1]]           # без дыр и наложений
    # бит с карточкой не укорачивается: граница перед ним только назад
    assert out["beats"][3]["beats"][1] - out["beats"][3]["beats"][0] + 1 >= 11
    # шаг сетки = половина такта (быстрый трек) — уже на сильных долях
    assert block2.strong_cuts(sc, 1.2, 0.6) == (sc, 0)


def test_strong_cuts_keep_reading_time():
    sc = {"beats": [
        {"n": 1, "beats": [1, 4], "role": "a_introducing_open", "on_screen": "Hook."},
        {"n": 2, "beats": [5, 9], "role": "a_fact_single", "on_screen": "A rather long line here."},
        {"n": 3, "beats": [10, 11], "role": "a_fact_single", "on_screen": None},
        {"n": 4, "beats": [12, 16], "role": "a_fact_single", "on_screen": None}]}
    out, moved = block2.strong_cuts(sc, 0.5, 0.5)               # сильная доля — каждые 2 ячейки
    b2_ = out["beats"][1]
    assert (b2_["beats"][1] - b2_["beats"][0] + 1) * 0.5 >= 0.3 + 0.25 * 5 - 1e-6


def test_strong_share_counts_cuts_on_beats_one_and_three():
    beats = [round(i * 0.5, 3) for i in range(16)]
    downs = [0.0, 2.0, 4.0, 6.0]
    on, n = block2.strong_share([1.0, 2.0, 2.5, 5.0], beats, downs)
    assert (on, n) == (3, 4)                                    # 1.0 и 5.0 — третьи доли, 2.0 — первая


def test_beat_this_answer_is_checked():
    from audio import beat_grid
    b = [i * 0.5 for i in range(20)]
    d = [i * 2.0 for i in range(5)]
    assert beat_grid.clean(b, d) == ([round(x, 3) for x in b], [round(x, 3) for x in d])
    assert beat_grid.clean(d, b)[1] == [round(x, 3) for x in d]  # перепутанный порядок
    assert beat_grid.clean(b[:5], d) is None
    assert beat_grid.clean(b, [0.25, 1.25, 2.25]) is None        # сильные доли не на долях


def _tone(path, seconds=40, bpm=120):
    import numpy as np
    import wave
    sr = 22050
    t = np.arange(int(seconds * sr)) / sr
    y = 0.05 * np.sin(2 * np.pi * 220 * t)
    ib = 60.0 / bpm
    for k in range(int(seconds / ib)):
        i = int(k * ib * sr)
        y[i:i + 800] += (0.9 if k % 4 == 1 else 0.5) * np.exp(-np.arange(min(800, len(y) - i)) / 120)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32000).astype("<i2").tobytes())


def test_analyze_uses_the_neural_grid_from_cache_and_starts_on_a_downbeat(tmp_path, monkeypatch):
    from audio import beat_grid, music
    wav = tmp_path / "t.wav"
    _tone(wav)
    beats = [round(0.25 + i * 0.5, 3) for i in range(78)]
    downs = beats[1::4]                                          # первая доля такта — вторая по счёту
    calls = []

    def fake(y, sr):
        calls.append(sr)
        return beats, downs
    monkeypatch.setattr(beat_grid, "track", fake)
    cache = {}
    tr = music.analyze(wav, 10.0, random.Random(2), cache=cache, neural=True)
    assert tr.grid == "beat_this" and cache["engine"] == "beat_this" and len(calls) == 1
    assert any(abs(tr.start_s - d) < 1e-6 for d in downs)        # начало — на первой доле такта
    assert tr.downbeats[0] == 0.0 and tr.beats[0] == 0.0
    tr2 = music.analyze(wav, 10.0, random.Random(2), cache=cache, neural=True)
    assert len(calls) == 1 and tr2.start_s == tr.start_s          # второй раз — из кэша
    tr3 = music.analyze(wav, 10.0, random.Random(2))
    assert tr3.grid == "librosa"                                 # без Блока 2 — как раньше
