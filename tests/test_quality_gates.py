"""Блок 1 «ворота качества» (владелец 21.12: «делай по порядку… по этапно и качественно»).

- ролик с ❌ режиссёра после пересборки — не ролик дня: qc.txt «НЕ ПУБЛИКОВАТЬ» в папке (вкладка — «Проверь»),
  manifest.publish = false;
- ❌ без правок режиссёра, но с провалом хука — пересборка с другим планом хука;
- карта «внутри видно» (qc/inside): отрезки, окно доказательства, поток.
"""
from agents import caster, fixes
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


# ---------------------------------------------------------------- надпись ↔ кадр (qc/claims)
from qc import claims                                      # noqa: E402


def test_claim_words_and_ctas():
    assert claims.claims("Holds 2.") == ["inside"] and claims.claims("Look inside.") == ["inside"]
    assert claims.claims("Fits inside any pocket") == []      # про карман, а не про содержимое
    assert claims.claims("Arrives in a Plaire box") == ["box"]
    assert claims.claims("Looks like a mini wallet") == ["size"] and claims.claims("Pocket-sized.") == ["size"]
    assert claims.claims("One click. Shut.") == ["click", "shut"] and claims.claims("Hidden magnetic closure") == ["magnet"]
    assert claims.claims("Holds 2. Hidden magnet.") == ["inside", "magnet"]
    assert claims.claims("Click the link") == []              # призыв, не щелчок
    assert claims.claims("Ultra-slim condom case.") == []     # слоган товара, не сцена


def test_shot_ok_uses_the_frame_map_for_inside():
    sh = shot("op", 0.0, 5.0, p=[0.1] * 4 + [0.9] * 16, action="open", end_state="open")["shot"]
    assert claims.shot_ok("inside", sh, 2.0, 3.0)             # внутри видно весь отрезок
    assert not claims.shot_ok("inside", sh, 0.0, 1.0)         # ещё закрыт
    assert claims.shot_ok("magnet", sh) and claims.shot_ok("click", sh)   # открывают в кадре
    closed = shot("st1", 0.0, 4.0)["shot"]
    assert not claims.shot_ok("magnet", closed) and not claims.shot_ok("box", closed)
    # открыт и стоит: магниты видны, а щелчка нет (тест 21.12: «Hidden magnet.» на IMG_1386)
    still_open = shot("o", 0.0, 4.0, action="static", start_state="open", end_state="open")["shot"]
    assert claims.shot_ok("magnet", still_open) and not claims.shot_ok("click", still_open)
    assert claims.shot_ok("size", closed)                      # рука в кадре — масштаб есть
    assert not claims.shot_ok("size", shot("x", 0.0, 4.0, hands="none")["shot"])
    assert claims.shot_ok("box", shot("pk", 0.0, 4.0, world="packaging")["shot"])


def test_3d_kinds_for_claims():
    assert claims.fits_3d("Holds 2.", "feature_open") and claims.fits_3d("One click.", "feature_open")
    assert not claims.fits_3d("Holds 2.", "dark_reveal") and not claims.fits_3d("Looks like a mini wallet", "sc_desk")
    assert not claims.fits_3d("Arrives in a Plaire box", "feature_open")
    assert claims.fits_3d("Ultra-slim eco-leather.", "dark_reveal")
    assert claims._kind3d("lib3d:dark_macro_edge_black") == "dark_macro_edge"


def test_hybrid_keeps_claim_beats_on_real_footage():
    from tests.test_hybrid import BRAND, _lib, _plan
    from planner import hybrid
    texts = ["Bold one.", "Looks like a mini wallet", "Daily carry", "Arrives in a Plaire box", "Pocket-sized."]
    p = _plan(texts, color="cognac")
    notes = hybrid.apply(p, _lib(), BRAND)
    clips = p.props["clips"]
    stages = p.props.get("stages") or []
    covered = {i for i, c in enumerate(clips) if c.get("lib3d")} | \
        {i for i, c in enumerate(clips) for s_ in stages if s_["from"] <= c["from"] + c["durationInFrames"] // 2
         < s_["from"] + s_["durationInFrames"]}
    assert not covered & {1, 3, 4}, (covered, notes)          # размер, коробка, размер — реальные кадры
    assert any("3D-финал" in n for n in notes)


@pytest.mark.parametrize("text,where,lacks", [
    ("Slim in the pocket.", "a plain grey background, white gloves", ["карман"]),         # 2 января: кармана в ролике нет
    ("Slim in the pocket.", "the case comes out of a trouser pocket", []),
    ("Loose in / your pocket?", "a plain grey background", []),                           # вопрос о привычке — не про кадр
    ("Stop bending them / in your pocket.", "a desk", []),                                 # и совет о ней
    ("Fits your pocket.", "a desk", ["карман"]), ("Pocket-proof / condom storage.", "a desk", []),
    ("In my bag.", "a table with a black handbag on it", []),
    ("Waits in the car.", "a watch and a car key in a row", ["машину"]),                       # ключ от машины — ещё не машина
    ("Looks like a wallet.", "a desk", []), ("Your phone / has a case.", "a desk", []),   # сравнения
    ("My watch, my case.", "a desk", ["часы"]), ("Watch this.", "a desk", []),
    ("Slim in the pocket.", "", [])])                                                     # съёмка не описана — не судим
def test_a_line_names_only_what_the_footage_shows(text, where, lacks):
    assert claims.absent(text, where) == lacks


def test_a_film_without_a_pocket_does_not_speak_of_one(monkeypatch):
    from qc import seen
    sh, sc = shots(), script3d()
    sc["beats"][1]["on_screen"] = "Slim in the pocket."
    p = script_video.build(gctx(sh), sc, TRACK)
    by = {s["shot"]["id"]: s["shot"] for s in sh}
    monkeypatch.setattr(seen, "about", lambda name: "a white desk, two hands")
    assert any("карман" in b for b in claims.check(p, by, 30))
    monkeypatch.setattr(seen, "about", lambda name: "a hand takes the case out of a pocket")
    assert not any("карман" in b for b in claims.check(p, by, 30))


def test_check_flags_a_claim_on_a_3d_insert():
    sh = shots()
    sc = script3d()
    sc["beats"][1]["on_screen"] = "Arrives in a Plaire box"
    p = script_video.build(gctx(sh), sc, TRACK)
    by = {s["shot"]["id"]: s["shot"] for s in sh}
    bad = claims.check(p, by, 30)
    assert any("коробку" in b for b in bad)                   # реальные планы базы коробки не показывают
    ok = script_video.build(gctx(sh), script3d(), TRACK)
    assert claims.check(ok, by, 30) == []                     # «Holds 2.» на плане, где внутри видно
    # 3D-вставка с закрытым чехлом под «Holds 2.» — несоответствие
    k = next(i for i, sc_ in enumerate(ok.props["screens"]) if sc_.get("text") == "Holds two.")
    c = ok.props["clips"][k]
    ok.props["stages"] = [{"kind": "feature", "what": "feature_float", "from": c["from"],
                           "durationInFrames": c["durationInFrames"]}]
    assert any("что внутри" in b for b in claims.check(ok, by, 30))


def test_evening_feasibility_rejects_an_unshowable_claim():
    from agents import checks
    sc = script3d()
    sc["beats"][1]["on_screen"] = "Arrives in a Plaire box"
    why = checks.feasible(sc, shots(), unit=0.6)
    assert why and "надпись ↔ кадр" in why and "коробку" in why
    assert checks.feasible(script3d(), shots(), unit=0.6) is None


# ---------------------------------------------------------------- метки кадров Claude (qc/inside.Labeler)
class _Resp:
    def __init__(self, text, stop="end_turn"):
        import types
        self.content = [types.SimpleNamespace(type="text", text=text)]
        self.stop_reason = stop
        self.usage = types.SimpleNamespace(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0,
                                           cache_creation_input_tokens=0)


class _Client:
    def __init__(self, answers):
        import types
        self.answers, self.calls = list(answers), []
        self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        return self.answers.pop(0)


def _frames(n):
    import numpy as np
    return [np.full((640, 360, 3), 128, np.uint8) for _ in range(n)]


def test_labeler_maps_states_to_inside_marks_and_counts_cost():
    import json as _j
    st = ["closed", "opening", "inside_visible", "inside_visible", "no_case"]
    cl = _Client([_Resp(_j.dumps({"frames": [{"k": k, "state": s} for k, s in enumerate(st)]}))])
    lab = inside.Labeler(cl, "claude-haiku-5-5", 0.1, 0.5, cap_usd=0.05)
    assert lab(_frames(5)) == "coiin"
    kw = cl.calls[0]
    imgs = [c for c in kw["messages"][0]["content"] if c["type"] == "image"]
    assert len(imgs) == 5 and kw["output_config"]["format"]["type"] == "json_schema"
    assert abs(lab.spent - (1000 * 0.1 + 100 * 0.5) / 1e6) < 1e-12


def test_labeler_retries_bad_answer_and_stops_at_the_price_cap():
    import json as _j
    good = _j.dumps({"frames": [{"k": k, "state": "closed"} for k in range(3)]})
    cl = _Client([_Resp("not json"), _Resp(good)])
    lab = inside.Labeler(cl, "m", 0.1, 0.5, cap_usd=1.0)
    assert lab(_frames(3)) == "ccc" and len(cl.calls) == 2
    short = _Client([_Resp(_j.dumps({"frames": [{"k": 0, "state": "closed"}]}))] * 2)
    assert inside.Labeler(short, "m", 0.1, 0.5)(_frames(3)) is None          # меток меньше кадров — нет карты
    broke = inside.Labeler(_Client([]), "m", 0.1, 0.5, cap_usd=0.0)
    assert broke(_frames(3)) is None                                           # потолок цены — без запроса



def test_case_seen_from_frame_states_overrides_the_colour_detector(monkeypatch):
    from planner import visible
    from planner.templates import Segment
    e = {**_entry([0.0] * 8, a=10.0), "st": "ccooiinn"}       # кадры 10.125 … 11.875
    assert inside.case_seen(e, 10.125) is True and inside.case_seen(e, 11.875) is False
    assert inside.case_seen(e, 13.0) is None and inside.case_seen({**e, "st": ""}, 10.125) is None
    assert inside.seen_share(e) == 0.75
    # цветовой детектор не нашёл чёрный чехол (фон — чёрные часы), а метки видят его во всех кадрах отрезка
    tr = [(round(10.0 + (i + 0.5) / 4, 3), False, 0.0, 1.0, 0.0, False, None) for i in range(8)]
    monkeypatch.setattr(visible, "track", lambda *a, **k: list(tr))
    sg = Segment("f", "IMG_1955.mov", "f#10.00-12.00", 10.2, 1.0, False, [0, 0, 1, 1], shot_start=10.0,
                 shot_end=12.0, color="black")
    assert visible.refine(sg, "x")["after"] < visible.MIN_SEEN                 # без карты — «чехла не видно»
    sg.src_start = 10.2
    r = visible.refine(sg, "x", entry={**e, "st": "cccccccc"})
    assert r["before"] >= visible.MIN_SEEN and r["after"] >= visible.MIN_SEEN


def test_magnet_and_click_follow_the_frames_of_the_cut():
    # IMG_1955 вторая половина: открыт → закрывают → закрыт; «Hidden magnet closes it.» на закрытом куске — нет
    e = {**_entry([0.0] * 16, a=4.0), "st": "eeoocccccccccccc"}
    sh = shot("x", 4.0, 4.0, action="close", start_state="open", end_state="closed")["shot"]
    sh["inside"] = e
    assert claims.shot_ok("click", sh, 4.0, 5.5) and claims.shot_ok("magnet", sh, 4.0, 5.5)
    assert not claims.shot_ok("click", sh, 5.2, 7.7) and not claims.shot_ok("magnet", sh, 5.2, 7.7)
    still = {**_entry([0.0] * 8, a=0.0), "st": "eeeeeeee"}
    sh2 = shot("y", 0.0, 2.0, action="static", start_state="open", end_state="open")["shot"]
    sh2["inside"] = still
    assert claims.shot_ok("magnet", sh2, 0.0, 2.0) and not claims.shot_ok("click", sh2, 0.0, 2.0)


def test_proof_hook_from_another_world_is_a_planned_change():
    from scripts.make_videos import proof_jump
    sh = shots()
    p = script_video.build(gctx(sh), script3d(), TRACK)
    assert p.shots[0]["world"] == "street_hands" and p.checks["world"] == "studio_paper"
    assert p.checks["world_consistency"] and proof_jump(p)
    p.script = {**p.script, "proof": None}
    assert not proof_jump(p)
    # тот же мир по разметке, но другой дубль (другая комната) — тоже задуманная смена места
    p.script = {**p.script, "proof": "hook"}
    p.shots = [{**x, "world": "studio_paper"} for x in p.shots]
    assert p.shots[0]["file"] != p.shots[1]["file"] and proof_jump(p)
    p.shots = [{**x, "file": "same.mov"} for x in p.shots]
    assert not proof_jump(p)


def test_proof_hook_drops_the_loop_that_would_repeat_the_start():
    # владелец 21.12 «повтор начала»: хук открывает чехол — луп его не повторяет, доли лупа — последним битам
    sc, why = proof.reshape(script3d(), 0.6, shots(), lambda b: 1)
    assert why is None and [b["role"] for b in sc["beats"]] == ["a_introducing_open", "a_fact_single", "open_inside"]
    assert sc["beats"][-1]["beats"][1] == 16 and sum(b["beats"][1] - b["beats"][0] + 1 for b in sc["beats"]) == 16
    sh = shots()
    p = script_video.build(gctx(sh), script3d(), TRACK)
    assert not any(x["role"] == "loop" for x in p.shots)
    assert not any(s_.get("role") == "loop" for s_ in p.props["screens"])
    assert abs(p.props["durationInFrames"] / 30 - 16 * 0.6) < 0.05
    # без хука-доказательства луп остаётся (сценарий как был)
    sc0, why0 = proof.reshape(script3d(), 0.6, shots(with_open=False), lambda b: 1)
    assert why0 and sc0["beats"][-1]["role"] == "a_hard_stop_loop"


def test_click_must_be_seen_before_and_after():
    # закрылся в первом кадре отрезка, дальше закрыт — зритель щелчка не видит
    e = {**_entry([0.0] * 16, a=0.0), "st": "eoccccccccc"}
    sh = shot("z", 0.0, 4.0, action="close", start_state="open", end_state="closed")["shot"]
    sh["inside"] = e
    assert not claims.shot_ok("click", sh, 0.25, 2.5) and not claims.shot_ok("magnet", sh, 0.25, 2.5)
    assert claims.shot_ok("click", sh, 0.0, 2.5)                # открыт 0.0–0.25, 0.25 — ещё открывается


def test_caster_places_a_click_text_where_the_click_is_seen_and_locks_it():
    sh = shots()
    cl = shot("cl", 0.0, 8.0, action="close", start_state="open", end_state="closed")
    cl["shot"]["inside"] = {**_entry([0.0] * 32, a=0.0), "st": "e" * 24 + "c" * 8}   # щелчок на 6.0 с
    sh.append(cl)
    sc = script3d()
    sc["beats"][1].update(on_screen="Snaps shut.", shot_need={"need": "close_click"})
    p = script_video.build(gctx(sh), sc, TRACK)
    sg = next(s_ for s_ in p.segments if s_.name == "cl.mov")
    assert sg.locked
    assert claims.shot_ok("click", cl["shot"], sg.src_start, sg.src_start + sg.src_dur)


CARD = {"site": "plaire.eu", "logo": None, "aspect": None}


def test_end_card_takes_the_loop_bars_over_the_last_shot():
    # владелец 21.12 «Добавь конец»: вместо повтора начала — логотип и сайт поверх живого последнего плана
    sh = shots()
    c = gctx(sh)
    c.end_card = CARD
    p = script_video.build(c, script3d(), TRACK)
    assert not any(x["role"] == "loop" for x in p.shots)
    total = p.props["durationInFrames"]
    assert abs(total / 30 - 16 * 0.6) < 0.05                                 # длина и такты те же
    ef = p.props["endFrame"]
    assert ef["card"] and ef["site"] == "plaire.eu" and not ef["price"]
    assert ef["from"] + ef["durationInFrames"] == total
    assert 1.0 - 1e-6 <= ef["durationInFrames"] / 30 <= min(1.6, 0.2 * total / 30) + 0.04
    last = p.props["screens"][-1]
    assert last["from"] + last["durationInFrames"] <= ef["from"]             # надпись бита ушла до карточки
    assert any(x["kind"] == "pop" and abs(x["t"] - ef["from"] / 30) < 0.02 for x in p.sfx)
    # последний реальный план идёт под карточкой до конца ролика (без склейки на карточку)
    assert p.props["clips"][-1]["from"] + p.props["clips"][-1]["durationInFrames"] == total
    assert p.props["clips"][-1]["from"] < ef["from"]


def test_card_units_keeps_reading_time_and_share():
    sc = script3d()
    out, cs = script_video.card_units(sc, 0.6)
    assert [b["role"] for b in out["beats"]][-1] == "open_inside" and out["beats"][-1]["beats"] == [9, 16]
    assert cs == 1.2                                                        # 2 доли лупа × 0.6
    # бит короткий: надпись не успеет прочитаться — карточки нет, луп всё равно убран
    sc2 = script3d()
    sc2["beats"] = sc2["beats"][:2] + [{**sc2["beats"][2], "beats": [9, 9]},
                                       {**sc2["beats"][3], "beats": [10, 10]}]
    out2, cs2 = script_video.card_units(sc2, 0.6)
    assert cs2 == 0.0 and out2["beats"][-1]["role"] == "open_inside"


def test_hybrid_finale_with_its_own_logo_drops_the_card():
    from planner import hybrid
    from tests.test_hybrid import _lib, _plan, BRAND
    p = _plan(["Bold one.", "A condom case", "Ultra-slim, eco-leather", "Daily carry", "Get yours."])
    p.props["endFrame"] = {"from": 200, "durationInFrames": 25, "card": True, "site": "plaire.eu", "color": "white"}
    hybrid.apply(p, _lib(), BRAND, "brand_logo/plaire.png")
    assert p.props["stages"][-1]["kind"] == "end" and p.props["endFrame"] is None


def test_claim_that_no_take_shows_is_dropped_and_the_script_stays():
    # _agents_TEST/8: «Hidden magnet closes it.» на куске, где чехол уже закрыт — такая надпись в ролик не идёт.
    # 22.12: из-за одной такой надписи выбывал весь сценарий агентов — снимаем только её
    sh = shots()
    cl = shot("cl", 0.0, 8.0, action="close", start_state="open", end_state="closed")
    cl["shot"]["inside"] = {**_entry([0.0] * 32, a=0.0), "st": "e" * 31 + "c"}   # щелчок в последнем кадре
    sh.append(cl)
    sc = script3d()
    sc["beats"][1].update(on_screen="Snaps shut.", shot_need={"need": "close_click"})
    p = script_video.build(gctx(sh), sc, TRACK)
    said = [x["text"] for x in p.props["screens"]]
    assert "Snaps shut." not in said and len(said) == 2 and said[0] == sc["beats"][0]["on_screen"]
    assert any("снята" in n and "Snaps shut." in n for n in p.notes)
    assert claims.check(p, {s["shot"]["id"]: s["shot"] for s in sh}, 30) == []
    c = gctx(sh)
    c.gates = {"relaxed": True}                                  # ничего не вышло — собираем, но «не публиковать»
    assert script_video.build(c, sc, TRACK).segments


def test_owners_own_texts_are_never_dropped():
    # праздничные и закреплённые тексты слово в слово: показать нечем — сценарий не подходит, но надпись не снимаем
    sh = shots()
    cl = shot("cl", 0.0, 8.0, action="close", start_state="open", end_state="closed")
    cl["shot"]["inside"] = {**_entry([0.0] * 32, a=0.0), "st": "e" * 31 + "c"}
    sh.append(cl)
    sc = {**script3d(), "locked_text": True}
    sc["beats"][1].update(on_screen="Snaps shut.", shot_need={"need": "close_click"})
    with pytest.raises(script_video.ScriptError, match="надпись"):
        script_video.build(gctx(sh), sc, TRACK)


def test_loop_length_does_not_matter_when_the_card_takes_its_place():
    # сценарий на 23.12: на 128 BPM луп в одну долю короче 0.5 с, но вместо лупа — карточка конца
    sc = script3d()
    k = sc["beats"][-1]["beats"][0]
    sc["beats"][-1]["beats"] = [k, k]
    short = [e for e in script_video.validate(sc, 0.46) if "(loop)" in e]
    assert short and not [e for e in script_video.validate(sc, 0.46, True) if "(loop)" in e]


def _card_click_script(click_at):
    sh = shots()
    n = 32
    k = int(click_at * 4)
    cl = shot("cl", 0.0, 8.0, action="close", start_state="open", end_state="closed")
    cl["shot"]["inside"] = {**_entry([0.0] * n, a=0.0), "st": "e" * k + "c" * (n - k)}
    sh.append(cl)
    sc = script3d()
    sc["beats"][2].update(role="close_click", on_screen="Snaps shut.", shot_need={"need": "close_click"})
    c = gctx(sh)
    c.end_card = CARD
    return sh, sc, c


def test_claim_of_the_last_beat_is_seen_while_its_text_is_on_screen_not_under_the_card():
    sh, sc, c = _card_click_script(5.0)
    p = script_video.build(c, sc, TRACK)
    assert p.props["endFrame"]["card"]
    # финальная проверка по готовому плану (по времени надписи) согласна с подбором
    assert claims.check(p, {s["shot"]["id"]: s["shot"] for s in sh}, 30) == []
    # щелчок есть в дубле только в конце — он попал бы под логотип: надписи про него в ролике нет
    sh2, sc2, c2 = _card_click_script(6.6)
    p2 = script_video.build(c2, sc2, TRACK)
    assert p2.props["endFrame"]["card"] and "Snaps shut." not in [x["text"] for x in p2.props["screens"]]


def test_closing_is_taken_from_another_world_when_the_own_one_has_none():
    # 22.12, сценарий агентов: в «доме» чёрный чехол закрывается за краем дубля, а на улице закрытие есть
    sh = shots()
    home = shot("home", 0.0, 8.0, action="close", start_state="open", end_state="closed")
    home["shot"]["inside"] = {**_entry([0.0] * 32, a=0.0), "st": "c" * 28 + "eeee"}      # тут его только открывают
    street = shot("street", 0.0, 8.0, world="street_hands", action="close", start_state="open", end_state="closed")
    street["shot"]["inside"] = {**_entry([0.0] * 32, a=0.0), "st": "e" * 16 + "c" * 16}  # закрытие на 4.0 с
    sc = script3d()
    sc["beats"][1].update(on_screen="Shuts with a click.", shot_need={"need": "close_click"})
    p = script_video.build(gctx(sh + [home, street]), sc, TRACK)
    sg = next(s_ for s_ in p.segments if s_.name == "street.mov")
    assert sg.locked and "Shuts with a click." in [x["text"] for x in p.props["screens"]]
    k = p.segments.index(sg)
    c = p.props["clips"][k]
    at = 4.0 - sg.src_start                                      # момент закрытия внутри бита — ближе к середине
    assert 0.3 * c["durationInFrames"] / 30 < at < 0.7 * c["durationInFrames"] / 30


def test_beat_without_a_take_in_its_place_comes_from_another_place():
    # 22.12: сценарии в коньяке выбывали целиком — «нет кадра для бита 3 (open_inside)», хотя такой план есть в студии
    from scripts.make_videos import guest_shot
    sh = [shot("home1", 0.0, 6.0, world="home", flow=2.0), shot("home2", 0.0, 6.0, world="home", flow=2.0)] + shots()
    sh = [x for x in sh if x["file"]["id"] not in ("st1", "st2")]
    sc = {**script3d(), "world": "home"}
    sc["beats"][2]["on_screen"] = "Slim as a card."               # про «внутри» не говорит — claim_pool не при чём
    p = script_video.build(gctx(sh), sc, TRACK)
    by = {x["file"]: x for x in p.shots}
    assert by["in.mov"]["guest"] and not by["home1.mov" if "home1.mov" in by else "home2.mov"]["guest"]
    assert not p.shots[0]["guest"] and guest_shot(p)               # хук-доказательство — своя отметка (proof_jump)
    assert p.checks["world_consistency"] and p.checks["color_consistency"] and p.checks["world"] == "home"
    # места сценария в базе нет вообще — ролик смешанный, а не бракованный
    p2 = script_video.build(gctx([x for x in sh if x["shot"]["vision"]["world"] != "home"]
                                 + [shot("g1", 0.0, 6.0, world="gloves", hands="gloves", flow=2.0)]), sc, TRACK)
    assert all(x["guest"] for x in p2.shots[1:] if x["role"] != "loop") and p2.checks["world_consistency"]
    # тексты владельца и праздничные планы — как раньше: другое место не подставляем
    sh3 = [shot(f"home{i}", 0.0, 6.0, world="home") for i in range(3)] + [x for x in sh if x["file"]["id"] == "in"]
    assert caster.cast(sc, sh3, gctx(sh3), 0.6, ["black"])["ok"]
    c = caster.cast({**sc, "locked_text": True}, sh3, gctx(sh3), 0.6, ["black"])
    assert not c["ok"] and "open_inside" in c["why"]


def test_shuts_needs_a_closing_not_an_opening():
    sh = shot("x", 0.0, 4.0, action="open", start_state="closed", end_state="open")["shot"]
    sh["inside"] = {**_entry([0.0] * 16, a=0.0), "st": "c" * 8 + "e" * 8}
    assert claims.shot_ok("click", sh, 0.0, 4.0) and not claims.shot_ok("shut", sh, 0.0, 4.0)
    assert claims.moves(sh, 0.0, 4.0) == [(2.0, "open")]
    assert claims.window(["click"], sh, 0.0, 2.0, 2.0, 0.0) == 1.0          # смена на 2.0 с — посередине 1.0–3.0
    assert claims.window(["click", "shut"], sh, 0.0, 2.0, 2.0, 0.0) is None
    sh.pop("inside")
    assert not claims.shot_ok("shut", sh) and claims.claims("Keep it close.") == []
    assert not claims.fits_3d("Snaps shut.", "feature_open")


def test_magnet_sounds_in_any_beat_where_the_case_shuts():
    # репетиция 22.12: «Shuts with a click» в бите feature — чехол закрывают, а щелчка в ролике не было
    sh = shots() + [shot("cl", 0.0, 5.0, world="gloves", action="close", start_state="open", end_state="closed")]
    sh[-1]["shot"]["inside"] = {**_entry([0.0] * 20, a=0.0, flow=[5.0] * 20), "st": "e" * 9 + "c" * 11}   # 2.25 с
    sc = script3d()
    sc["beats"][1].update(role="feature", shot_need={"need": "close_click"}, on_screen="Shuts with a click.")
    p = script_video.build(gctx(sh), sc, TRACK)
    k = next(i for i, x in enumerate(p.shots) if x["file"] == "cl.mov")
    want = p.props["clips"][k]["from"] / 30 + 2.25 - p.segments[k].src_start
    got = [c["t"] for c in p.sfx if c["kind"] == "magnet"]
    assert len(got) == 1 and abs(got[0] - want) < 0.05
    # открытый план — ни щелчка, ни магнита
    assert not [c for c in script_video.build(gctx(shots()), script3d(), TRACK).sfx if c["kind"] == "magnet"]


def test_card_units_spread_gives_loop_bars_to_the_last_beats():
    sc = script3d()                                          # биты 1–3, 4–8, 9–14, луп 15–16
    out, cs = script_video.card_units(sc, 0.6, spread=True)
    assert [b["beats"] for b in out["beats"]] == [[1, 3], [4, 9], [10, 16]]
    assert cs == 1.2


def test_end_card_falls_back_to_spread_bars_when_no_take_is_long_enough():
    # единственный план «внутри» — 4.0 с: последний бит с обеими долями лупа (8 долей × 0.6 = 4.8 с) не влезает
    sh = shots()
    sh[2] = shot("in", 0.0, 4.0, p=[0.9] * 16, flow=5.0, start_state="open", end_state="open", shows_inside=True)
    c = gctx(sh)
    c.end_card = CARD
    p = script_video.build(c, script3d(), TRACK)
    assert p.props["endFrame"]["card"] and abs(p.props["durationInFrames"] / 30 - 9.6) < 0.05


def test_directors_caption_zone_never_covers_the_case():
    """Репетиция 22.12 (_agents_TEST/15): режиссёр попросил надпись вниз — а внизу чехол, и она легла на него."""
    from planner.script_video import on_case
    sc = {"text": "Two stay flat inside", "layout": "L3"}
    assert on_case(sc, 1088, (0.25, 0.75), {"pushIn": [1.0, 1.0]})                     # на чехле
    assert not on_case(sc, 1088, (0.25, 0.5), {"pushIn": [1.0, 1.0]})                  # чехол выше — внизу свободно
    assert not on_case(sc, 300, (0.3, 0.7), {"pushIn": [1.0, 1.0]})
    assert on_case(sc, 300, (0.3, 0.7), {"pushIn": [1.0, 1.4]})                        # наезд поднимет чехол к надписи


def _studio_end(top: int, camera: dict | None = None, color: str = "cognac", **ef):
    """Последний план: чехол на светлой бумаге, верх чехла на top px, внизу — на top + 640. → (props, кусок, чтение кадра)."""
    from types import SimpleNamespace as NS
    import numpy as np
    fr = np.full((1920, 1080, 3), (222, 232, 238), np.uint8)
    fr[top:top + 640, 230:850] = (24, 72, 132) if color == "cognac" else (24, 24, 26)
    c = {"from": 222, "durationInFrames": 74, "pushIn": [1.0, 1.066], "pack": True, **({"camera": camera} if camera else {})}
    return ({"fps": 30, "clips": [{"from": 0, "durationInFrames": 222}, c],
             "endFrame": {"card": True, "from": 240, "durationInFrames": 56, "top": 285, "size": 1.0, **ef}},
            NS(world="studio_paper", color=color), lambda c_, f: fr)


@pytest.mark.parametrize("color", ["cognac", "black"])
@pytest.mark.parametrize("top", [560, 610, 640, 676, 720])
@pytest.mark.parametrize("pan", [-3.0, 0.0, 3.0])
def test_card_never_touches_the_case_at_the_end(color, top, pan):
    """26.12, проба на 4 января: рамка чехла из разметки и камера, едущая вверх, — угол чехла закрыл «plaire.eu»."""
    from planner.motion import pose
    from planner.script_video import CARD_H, CARD_TOP, settle_card
    props, sg, read = _studio_end(top, {"pan": [0.0, 0.0, 0.4, pan]}, color)
    assert "чехол по кадрам" in settle_card(props, sg, read)
    ef, c = props["endFrame"], props["clips"][-1]
    assert ef["size"] == 1.0 and CARD_TOP[0] <= ef["top"] <= CARD_TOP[1]
    for f in range(30, 74):                                # картинка съехала — и до конца ролика чехол ниже карточки
        k, off = pose(c, f, 30)
        assert 960 + (top - 960) * k + off + (c.get("slide") or {}).get("px", 0) >= ef["top"] + CARD_H + 24, f


@pytest.mark.parametrize("color", ["cognac", "black"])
def test_finished_video_with_the_case_over_the_site_is_refused(color):
    """Последняя проверка — по готовому файлу: сборки с 9 января никто не смотрит до понедельника."""
    from planner.script_video import card_covered
    ef = {"card": True, "top": 285, "size": 1.0}
    ok, bad = (_studio_end(top, color=color)[2](None, 0) for top in (645, 610))
    assert card_covered([ok, ok], ef, color) == [] and "карточку конца" in card_covered([ok, bad], ef, color)[0]
    assert card_covered([bad], {**ef, "deep": True}, color) == [] == card_covered([bad], None, color) == card_covered([bad], {"top": 285}, color)
    import inspect
    from scripts import make_videos
    assert "errs += card_covered(_frames(final" in inspect.getsource(make_videos)      # и сборка её зовёт


def test_card_keeps_its_place_when_the_case_is_not_found():
    from planner.script_video import settle_card
    import numpy as np
    props, sg, _ = _studio_end(676)
    was = dict(props["endFrame"])
    assert "не найден" in settle_card(props, sg, lambda c, f: np.full((1920, 1080, 3), 235, np.uint8)) and props["endFrame"] == was
    for change in ({"world": "street_hands"}, {}):         # на улице место снято глазами, у 3D-сцены верх пуст нарочно
        props, sg, read = _studio_end(560, **({} if change else {"fixed": True}))
        sg.__dict__.update(change)
        was = dict(props["endFrame"])
        assert settle_card(props, sg, read) is None and props["endFrame"] == was
    assert settle_card({"fps": 30, "clips": [{}], "endFrame": None}, sg, read) is None


def test_camera_does_not_lift_the_case_to_the_logo():
    """Прошлый план кончился движением вверх — под карточкой конца камера идёт вбок, а не за ним."""
    import random
    from planner import motion
    for pack in (True, False):
        clips = [{"from": 0, "durationInFrames": 90, "pushIn": [1.0, 1.04], "role": "a"},
                 {"from": 90, "durationInFrames": 74, "pushIn": [1.0, 1.04], "role": "endcard", **({"pack": True} if pack else {})}]
        motion.camera(clips, [{"end": (0.2, -4.0)}, {"start": (0.0, 0.0)}], 30, random.Random(3))
        pan = clips[1]["camera"]["pan"]
        assert (pan[3] == 0 and abs(pan[2]) > 0.4) if pack else pan[3] < -0.4


def test_end_card_stands_where_the_case_is_not():
    """Репетиция 22.12 (_xmas_TEST/44): логотип в конце лёг на раскрытый чехол."""
    from types import SimpleNamespace as NS
    from planner.script_video import CARD_H, CARD_TOP, TEXT_GAP, TEXT_LOW, card_spot, drop_card, place_card
    assert card_spot(700, 1300) == (CARD_TOP[1], 1.0, 0)                               # над чехлом — как обычно
    assert card_spot(660, 1300) == (660 - TEXT_GAP - CARD_H, 1.0, 0)                   # чуть выше ради чехла
    assert card_spot(600, 1300) == (int(600 - TEXT_GAP - 0.82 * CARD_H), 0.82, 0)      # ещё теснее — поменьше
    low = card_spot(330, 850)
    assert low == (850 + TEXT_GAP, 1.0, 0) and low[0] + CARD_H <= TEXT_LOW             # чехол вверху — логотип под ним
    assert card_spot(330, 1500) is None                                                # чехол на весь кадр
    y, k, shift = card_spot(330, 1500, plain=True)                                     # ровный фон — картинка едет вниз
    assert y == CARD_TOP[0] and 330 + shift - TEXT_GAP >= y + CARD_H * k and 1500 + shift <= 0.97 * 1920
    assert card_spot(330, 1800, plain=True) is None                                    # ниже некуда: чехол ушёл бы за край
    assert card_spot(600, 1300, plain=True) == (CARD_TOP[0], 1.0, 54)                  # чуть съехать — а не мельчить кнопку

    def plan():
        return NS(props={"fps": 30, "endFrame": {"card": True, "top": 300, "from": 220},
                         "clips": [{"from": 0}, {"from": 100, "pushIn": [1.0, 1.0]}]})
    sg = NS(zoom=None, stabilize=False, world="home")
    p = plan()
    assert "под чехлом" in place_card(p, sg, (0.17, 0.48)) and p.props["endFrame"]["top"] > 900
    assert "гуще" in place_card(p, sg, (0.18, 0.8)) and p.props["endFrame"]["deep"]
    assert place_card(p, sg, None) is None
    sg.world = "gloves"
    place_card(p, sg, (0.18, 0.8))
    c, ef = p.props["clips"][-1], p.props["endFrame"]
    assert not ef["deep"] and c["fill"] and c["slide"]["at"] == 220 - 100 - 6 and c["slide"]["px"] > 100
    assert place_card(p, sg, (0.45, 0.7)) is None                                      # место есть — сдвиг снят
    assert "slide" not in c and "fill" not in c and (ef["top"], ef["size"], ef["deep"]) == (CARD_TOP[1], 1.0, False)
    place_card(p, sg, (0.18, 0.8))
    drop_card(p.props)                                                                 # у ролика своя финал-сцена
    assert p.props["endFrame"] is None and "slide" not in c and "fill" not in c
    q = {"fps": 30, "endFrame": {"card": True, "from": 180, "durationInFrames": 54}, "clips": [{"from": 141, "durationInFrames": 93}],
         "screens": [{"from": 0, "durationInFrames": 94}, {"from": 141, "durationInFrames": 39}]}
    drop_card(q)                                                                       # надпись — снова до конца плана
    assert [s["from"] + s["durationInFrames"] for s in q["screens"]] == [94, 234]


def test_text_and_logo_take_the_part_of_the_take_with_room(monkeypatch):
    """Кусок дубля двигаем туда, где рядом с чехлом есть место под надпись и под логотип в конце."""
    from agents import caster
    from qc import seen
    monkeypatch.setattr(seen, "takes", lambda: {"a.mov": {"path": [[t / 2, 10, 90] if t < 12 else [t / 2, 40, 70]
                                                                     for t in range(20)]}})
    s = {"file": {"name": "a.mov"}, "shot": {"id": "a", "start": 0.0, "end": 10.0, "vision": {"world": "home"}}}
    b = {"on_screen": "", "card_s": 1.2}
    src = caster.roomy_src(b, s, 3.0, 1.0, 0.15, 6.85)
    assert src + 3.0 - 1.2 >= 5.9 and src < 6.0                                        # ближайшее место, а не конец дубля
    assert caster.roomy_src(b, s, 3.0, 1.0, 0.15, 2.0) == 1.0                          # места нет — не двигаем
    assert caster.tight(b, {**s, "shot": {**s["shot"], "end": 5.0}}, 3.0) == 1 and caster.tight(b, s, 3.0) == 0
    txt = {"on_screen": "Looks like a wallet"}
    assert caster.roomy_src(txt, s, 3.0, 1.0, 0.15, 6.85) >= 5.9 and caster.crowd(txt, s, 3.0, 1.0) == 1
    assert caster.roomy_src({"on_screen": ""}, s, 3.0, 1.0, 0.15, 2.0) == 1.0          # писать нечего — не двигаем
    assert seen.span("a.mov", 5.75, 7.0) == (0.25, 0.8) and seen.span("a.mov", 6.0, 8.0) == (0.4, 0.7)      # край — между отметками
    assert seen.span("нет.mov", 0, 1) is None


def test_frame_is_not_zoomed_when_that_gives_the_caption_no_room():
    """22.12: наезд на 14–19 % ради надписи места не давал — «слишком сильный зум», а чехол всё равно под надписью."""
    from planner.script_video import TEXT_LOW, _block, _place_text
    shot = {"file": {"name": "x"}, "shot": {"id": "x", "vision": {"world": "home", "case_bbox": [0, 0.1, 1, 0.6]}}}
    sc, clips = {"text": "Shuts with a click", "layout": "L1"}, [{"pushIn": [1.0, 1.04]}]
    _place_text(sc, shot, clips, 0, "studio_paper", (0.07, 0.68))                      # мир плана главнее мира сценария
    assert clips[0] == {"pushIn": [1.0, 1.04]} and sc["top"] == 300
    _place_text(sc, shot, clips, 0, "home", (0.05, 0.6))
    assert sc["top"] == TEXT_LOW - _block(sc)                                          # внизу под надписью меньше чехла
    shot["shot"]["vision"]["world"] = "gloves"
    _place_text(sc, shot, clips, 0, "home", (0.17, 0.7))
    assert clips[0]["fill"] and clips[0]["pushIn"] == [1.0, 1.04]                      # ровный фон — кадр ниже, без наезда


def test_boxes_under_text_and_card_follow_the_take_direction(monkeypatch):
    from types import SimpleNamespace as NS
    from qc import seen
    from scripts.make_videos import eye_boxes
    sg = NS(name="a.mov", src_start=0.0, src_dur=3.0, reverse=False)
    monkeypatch.setattr(seen, "takes", lambda: {"a.mov": {"path": [[t / 2, *((10, 30) if t < 4 else (50, 80))] for t in range(7)]}})
    assert eye_boxes(sg, 1.0) == ((0.1, 0.8), (0.5, 0.8)) and eye_boxes(sg) == ((0.1, 0.8), None)
    sg.reverse = True                                                                  # конец ролика — начало дубля
    assert eye_boxes(sg, 1.0)[1] == (0.1, 0.3)
