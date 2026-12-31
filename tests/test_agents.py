"""ИИ-агенты (задание 17.12): схема сценария, белый список фактов, отказ при превышении бюджета, переход на шаблон
при сбое API, применение каждого типа правки режиссёра, цена, ротация форматов. Без вызовов Claude."""
import copy
import datetime as dt
import json
import shutil
import subprocess
import types
from pathlib import Path

import pytest

from qc import numbers
from agents import checks, critic, fixes, formats as fm, llm, scenes, scout, writer
from planner import script_video as sv

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BRAND = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
NOW = dt.datetime(2026, 12, 17, 19, 30, tzinfo=dt.timezone.utc)


# ------------------------------------------------------------ подделки SDK
def _msg(payload: dict, inp=1000, out=500, cr=0, cw=0, stop="end_turn", searches=0):
    u = types.SimpleNamespace(input_tokens=inp, output_tokens=out, cache_read_input_tokens=cr,
                              cache_creation_input_tokens=cw, cache_creation=None,
                              server_tool_use=types.SimpleNamespace(web_search_requests=searches))
    return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=json.dumps(payload))],
                                 stop_reason=stop, usage=u)


class FakeClient:
    def __init__(self, reply=None, fail=False, batch_ends=True):
        self.reply, self.fail, self.batch_ends = reply, fail, batch_ends
        self.created = 0
        self.cancelled = False
        outer = self

        class Batches:
            def create(self, requests):
                return types.SimpleNamespace(id="b1", processing_status="ended" if outer.batch_ends else "in_progress")

            def retrieve(self, bid):
                return types.SimpleNamespace(id=bid, processing_status="ended" if outer.batch_ends else "in_progress")

            def results(self, bid):
                return [types.SimpleNamespace(custom_id="x", result=types.SimpleNamespace(type="succeeded",
                                                                                          message=outer.reply))]

            def cancel(self, bid):
                outer.cancelled = True

        class Messages:
            batches = Batches()

            def create(self, **kw):
                outer.created += 1
                if outer.fail:
                    raise RuntimeError("overloaded")
                return outer.reply

        self.messages = Messages()


def _spend(month_usd=0.0, by=None, today_usd=0.0):
    data = {"months": {"2026-12": {"usd": month_usd, "calls": 0, "by": dict(by or {})}},
            "days": {"2026-12-17": today_usd}}
    return llm.Spend(CFG, data, now=NOW)


# ------------------------------------------------------------ цена и бюджет
def test_price_sonnet_batch_cache_and_haiku_long_prompt():
    u = {"input_tokens": 1000, "cache_read_input_tokens": 5000, "cache_creation_input_tokens": 2000,
         "cache_creation_1h": 2000, "output_tokens": 3000}
    want = (1000 * 2.0 + 5000 * 0.1 + 2000 * 4.0 + 3000 * 10.0) / 1e6 * 0.5
    assert llm.price(CFG, "claude-sonnet-5-5", u, batch=True) == pytest.approx(want, abs=1e-6)
    long_ = {"input_tokens": 120_000, "output_tokens": 1000}
    assert llm.price(CFG, "claude-haiku-5-5", long_) == pytest.approx((120_000 * 0.5 + 1000 * 2.5) / 1e6, abs=1e-6)
    assert llm.price(CFG, "claude-haiku-5-5", {"input_tokens": 0, "output_tokens": 0}, searches=5) == pytest.approx(0.05)


def test_budget_refusal_month_day_and_agent_cap():
    assert "месяц" in _spend(month_usd=9.99).refuse("writer", 0.05)
    assert "день" in _spend(month_usd=1.0, today_usd=0.59).refuse("critic", 0.05)
    s = _spend(month_usd=1.6, by={"writer": 1.49})
    assert "лимит агента writer" in s.refuse("writer", 0.05)
    assert s.refuse("critic", 0.05) is None


def test_call_refused_by_budget_never_touches_api():
    c = FakeClient(reply=_msg({}))
    with pytest.raises(llm.AgentOff):
        llm.call(c, _spend(month_usd=9.99), "writer", {"model": "claude-sonnet-5-5"}, est_usd=0.05)
    assert c.created == 0


def test_api_failure_is_agent_failed_and_costs_nothing():
    s = _spend()
    with pytest.raises(llm.AgentFailed):
        llm.call(FakeClient(fail=True), s, "critic", {"model": "claude-sonnet-5-5"}, est_usd=0.01)
    assert s.rows == [] and s.total() == 0


def test_batch_discount_and_timeout_falls_back_to_direct():
    s = _spend()
    msg, via = llm.call(FakeClient(reply=_msg({"a": 1})), s, "writer", {"model": "claude-sonnet-5-5"}, 0.01, batch=True)
    assert via == "batch" and s.rows[-1]["usd"] == pytest.approx((1000 * 2 + 500 * 10) / 1e6 * 0.5)
    t = iter(range(0, 100000, 600))
    c = FakeClient(reply=_msg({"a": 1}), batch_ends=False)
    msg, via = llm.call(c, s, "writer", {"model": "claude-sonnet-5-5"}, 0.01, batch=True,
                        sleep=lambda _: None, clock=lambda: next(t))
    assert via == "direct_after_batch" and c.cancelled and c.created == 1
    assert s.rows[-1]["usd"] == pytest.approx((1000 * 2 + 500 * 10) / 1e6)       # без скидки пакета
    assert "writer" in s.summary()


def test_refusal_and_truncated_answer_are_failures():
    with pytest.raises(llm.AgentFailed):
        llm.parse_json(_msg({}, stop="refusal"))
    with pytest.raises(llm.AgentFailed):
        llm.parse_json(_msg({}, stop="max_tokens"))


# ------------------------------------------------------------ сценарист: схема и перевод в сценарий
WRITTEN = {                                   # так отвечает сценарист: сцена и одна мысль в три строки
    "scene": "black_studio_paper", "format": "studio3d", "hook_mechanic": "pain", "angle": "проблема кошелька",
    "story": "A wallet is the wrong place for condoms, so they get a case and the wallet is free.",
    "hook_options": ["Your wallet crushes condoms."] * 6, "hook": "Wallets crush condoms.",
    "hook_backup": "Stop bending them in your pocket.", "inside": "This condom case doesn't.", "click": "Wallet off duty.",
    "inside_short": "This case won't.", "click_short": "Wallet retired.",
    "pace": "medium",
    "captions": {"tiktok": "A condom case your wallet can't crush. Eco-leather, holds 2. plaire.eu #condomcase #plaire #edc",
                 "instagram": "A slim eco-leather condom case. Holds 2. plaire.eu #condomcase #plaire #edc",
                 "pinned_comment": "Wallet or case?"},
    "why": "боль + ясный продукт",
}
PLACES = [("studio3d", "black", "studio_paper")]
GOOD = writer.expand(WRITTEN, CFG, scenes.plain(PLACES, fm.WORLD_EN))
DAY = dt.date(2026, 12, 18)


def test_writer_schema_is_strict_and_lists_formats():
    s = writer.schema(CFG)
    cand = s["properties"]["candidates"]["items"]
    assert cand["additionalProperties"] is False and set(cand["required"]) == set(cand["properties"]) == set(WRITTEN)          # голос живой: агентов о нём не спрашиваем
    # только форматы, под которые есть кадры; все они — одна цепочка: открыли → внутри два → щелчок
    ids = cand["properties"]["format"]["enum"]
    assert set(ids) == set(writer.visible(CFG)) < set(fm.catalogue(CFG)) and {"studio3d", "punchline"} <= set(ids)
    for f in ids:
        d = fm.catalogue(CFG)[f]
        assert [r for r, _ in d["skeleton"]][1:3] == ["open_inside", "close_click"] and d["how"].count("→") == 2, f
    # сначала сцена и мысль, потом строки: модель пишет поля по порядку
    keys = list(cand["properties"])
    assert keys.index("scene") < keys.index("story") < keys.index("hook") < keys.index("inside") < keys.index("click")


def test_scene_and_three_lines_become_a_full_candidate():
    assert GOOD["color"] == "black" and GOOD["world"] == "studio_paper" and GOOD["as_written"] is WRITTEN
    assert [b["on_screen"] for b in GOOD["beats"]] == [WRITTEN["hook"], WRITTEN["inside"], WRITTEN["click"], ""]
    assert writer.expand(GOOD, CFG, []) is GOOD                                              # полная форма — как есть
    sc = writer.to_script({**GOOD, "scene": "desk", "take": ["IMG_1955.mov"]}, CFG, DAY, 0)
    assert sc["take"] == ["IMG_1955.mov"] and sc["scene"] == "desk" and sc["story_line"] == WRITTEN["story"]
    # сцены нет в списке на завтра — кандидат выбывает
    lost = writer.expand({**WRITTEN, "scene": "moon"}, CFG, scenes.plain(PLACES, fm.WORLD_EN))
    errs, _ = checks.check(lost, writer.to_script(lost, CFG, DAY, 0), CFG, None, PLACES, [])
    assert errs == ["сцены «moon» завтра нет"]


def test_text_that_needs_three_lines_gets_a_smaller_layout():
    # 22.12: «A condom case that stays flat» — 3 строки в L2, и сценарий выбыл целиком; в ролике всё равно L1 (Блок 2)
    from agents.beats import fit_layout, screen_lines
    t = "A condom case that stays flat"
    assert screen_lines(t, "L2") == 3 and screen_lines(t, "L1") == 2
    assert fit_layout([t], "L2") == "L1" and fit_layout(["Holds 2."], "L2") == "L2"
    c = json.loads(json.dumps(GOOD))
    c["visual_pack"]["layout"], c["beats"][1]["on_screen"] = "L2", t
    for block2 in (True, False):
        sc = writer.to_script(c, {**CFG, "block2": {"enabled": block2}}, DAY, 0)
        assert sc["visual_pack"]["layout"] == sc["beats"][0]["layout"] == "L1"
        assert not [e for e in sv.validate(sc, 0.6) if "строки" in e]


def test_to_script_matches_agents_scripts_format_and_validates():
    sc = writer.to_script(GOOD, CFG, DAY, 0)
    sample = json.loads((ROOT / "agents/scripts/pro_0612.json").read_text())["scripts"][0]
    assert set(sample) - {"cover"} <= set(sc)                         # все поля сценария agents/scripts
    assert sc["beats"][0]["on_screen"] == sc["hook"]["text"][0] == "Wallets crush condoms."
    assert [b["beats"] for b in sc["beats"]] == [[1, 5], [6, 9], [10, 14], [15, 16]]
    assert sc["beats"][-1] == {"n": 4, "beats": [15, 16], "role": "a_hard_stop_loop", "match_to": 1}
    assert sc["visual_pack"]["transition_3d"] is None and sc["format"] == "studio3d"
    assert sv.validate({**sc, "max_s": None}, 0.5) == []


def test_prompts_render_with_brand_facts_and_scenes():
    st = writer.static_prompt(CFG, BRAND)
    assert "Hidden magnetic closure" in st and "studio3d" in st and "walletcheck" not in st and "{" not in st
    # одна мысль в три шага, развязка на щелчок, без цифр на экране (владелец 22.12)
    assert "One message in three steps" in st and "No digits at all" in st and '"Holds 2' not in st
    dyn = writer.dynamic_prompt({"date": "2026-12-18", "allowed": PLACES, "scenes": [
        {"id": "desk", "color": "black", "world": "studio_paper", "place": "a table with a watch", "suits": "going out",
         "see": ["hands open the case", "a finger touches the condom", "the case is shut"]},
        {"id": "other", "color": "cognac", "world": "gloves", "place": "x", "see": ["a", "b", "c"]}],
        "closers": ["Case closed."], "recent": [{"date": "2026-12-17", "hook_pattern": "your <X> <V>", "published": True}]})
    assert "### desk — black case" in dyn and "Place: a table with a watch." in dyn and "Formats: studio3d." in dyn
    assert "INSIDE (`inside`): a finger touches the condom." in dyn and "“Case closed.”" in dyn
    assert "other" not in dyn                                                                 # не из разрешённых сегодня
    p = writer.params(CFG, BRAND, {"date": "2026-12-18"})
    assert p["model"] == "claude-sonnet-5-5" and p["system"][0]["cache_control"]["type"] == "ephemeral"


# ------------------------------------------------------------ проверки кода до критика
def _cand(**kw):
    c = copy.deepcopy(GOOD)
    c.update(kw)
    return c


def _check(c, archive=(), allowed=None, shots=None):
    allowed = PLACES if allowed is None else allowed
    return checks.check(c, writer.to_script(c, CFG, DAY, 0), CFG, shots, allowed, list(archive))


def test_good_candidate_passes_code_checks():
    errs, _ = _check(_cand())
    assert errs == []


@pytest.mark.parametrize("bad", ["Now €19 only", "Handmade in Italy", "Genuine leather case", "50% off today",
                                 "Loved by 1000 customers"])
def test_fact_whitelist_eliminates(bad):
    c = _cand()
    c["captions"] = {**c["captions"], "tiktok": f"{bad}. A condom case. plaire.eu #condomcase #plaire #edc"}
    errs, _ = _check(c)
    assert any(e.startswith("TikTok") for e in errs), errs
    c2 = _cand()
    c2["beats"][1]["on_screen"] = bad
    assert any(e.startswith("экран 2") for e in _check(c2)[0])


def test_similar_hook_takes_backup_then_eliminates():
    arch = [{"date": "2026-12-10", "hook": "Wallets crush condoms.", "caption_tt": "Something else entirely here"}]
    errs, sc = _check(_cand(), arch)
    assert errs == [] and sc["hook"]["text"][0] == "Stop bending them / in your pocket." == sc["beats"][0]["on_screen"]
    assert "запасной" in sc["agent"]["code_notes"][0]
    arch.append({"date": "2026-12-11", "hook": "Stop bending them in your pocket.", "caption_tt": "x"})
    errs, _ = _check(_cand(), arch)
    assert any(e.startswith("похожесть хука") for e in errs)


def test_wrong_skeleton_units_or_not_allowed_eliminated():
    c = _cand()
    c["beats"] = c["beats"][1:] + c["beats"][:1]
    assert any("не как у формата" in e for e in _check(c)[0])
    c = _cand()
    c["beats"][2]["units"] = 8
    assert any("долей" in e for e in _check(c)[0])
    assert any("не из разрешённых" in e for e in _check(_cand(), allowed=[("street_pov", "black", "street_hands")])[0])


def _shot(sid, st, en, inside=False, world="studio_paper", colour="black"):
    return {"shot": {"id": sid, "dur": 5.0, "start": 0, "end": 5,
                     "vision": {"color": colour, "start_state": st, "end_state": en, "world": world, "hero_score": 8,
                                "shows_inside": inside, "case_bbox": [0.3, 0.3, 0.4, 0.3], "case_visible_ratio": 1.0}},
            "file": {"id": sid.split("#")[0], "name": sid.split("#")[0] + ".MOV"}}


SHOTS = [_shot("A#1", "closed", "closed"), _shot("B#1", "closed", "closed"), _shot("D#1", "open", "closed"),
         _shot("C#1", "open", "open", True)]


def test_feasibility_needs_real_shots():
    shots = SHOTS
    assert _check(_cand(), shots=shots)[0] == []
    errs, _ = _check(_cand(), shots=shots[:3])
    assert any(e.startswith("нет кадров") for e in errs)
    ok, _ = fm.feasible(shots, "studio3d", fm.catalogue(CFG)["studio3d"], "black", "studio_paper")
    assert ok
    assert not fm.feasible(shots[:3], "studio3d", fm.catalogue(CFG)["studio3d"], "black", "studio_paper")[0]
    assert "открытый чехол" in " ".join(fm.missing_needs(shots[:3], fm.catalogue(CFG)["studio3d"], "black",
                                                         "studio_paper"))


# ------------------------------------------------------------ ротация форматов
def test_rotation_rules():
    today = dt.date(2026, 12, 20)
    hist = [("2026-12-18", ["street_pov"], ["street_hands"]), ("2026-12-19", ["street_pov"], ["street_hands"])]
    r = fm.rotation(CFG, hist, today)
    assert "street_pov" in r["blocked"] and r["avoid_world"] == "street_hands" and r["need_studio3d"]
    hist = [(f"2026-12-{d}", ["question_answer"], ["gloves"]) for d in (14, 16, 18)]
    assert "question_answer" in fm.rotation(CFG, hist, today)["blocked"]
    hist = [("2026-12-17", ["studio3d"], ["studio_paper"]), ("2026-12-18", ["studio3d"], ["studio_paper"]),
            ("2026-12-19", ["gloves_story"], ["gloves"])]
    r = fm.rotation(CFG, hist, today)
    assert not r["need_studio3d"] and r["avoid_world"] is None and "studio3d" not in r["blocked"]
    # история used.json: до 18.12 поля formats нет — по шаблонам; праздники — xmas
    assert fm.day_formats({"date": "2026-12-10", "templates": ["p_gloves_pov"]}) == ["gloves_story"]
    assert fm.day_formats({"date": "2026-12-16"}) == ["xmas"]


# ------------------------------------------------------------ критик
def _row(cid, s):
    return {"id": cid, **{k: {"score": v, "why": "-"} for k, v in zip(critic.CRITERIA, s)}}


def test_critic_threshold_winner_and_one_refine_request():
    res = {"scores": [_row("a", [3, 3, 2, 2, 2, 2, 3]), _row("b", [2, 2, 2, 2, 2, 2, 2])], "winner": "a", "asks": []}
    d = critic.decide(CFG, res, ["a", "b"])
    assert d["winner"] == "a" and d["total"] == 17 and d["asks"] == []
    res = {"scores": [_row("a", [1, 3, 3, 3, 3, 3, 3])], "winner": "a", "asks": ["Hook: shorter pain hook"]}
    d = critic.decide(CFG, res, ["a"])
    assert d["weak"] == ["hook"] and d["asks"] == ["Hook: shorter pain hook"]
    d = critic.decide(CFG, {"scores": [_row("a", [2, 2, 2, 2, 2, 2, 2])], "winner": "a", "asks": []}, ["a"])
    assert d["winner"] is None and "daily_format" in d["why"]                    # 14 < 15 — шаблон


# ------------------------------------------------------------ правки режиссёра
SC = writer.to_script(GOOD, CFG, DAY, 0)
CAST = [{"n": 1, "shot": "A#1", "file": "A.MOV"}, {"n": 2, "shot": "B#1", "file": "B.MOV"},
        {"n": 3, "shot": "C#1", "file": "C.MOV"}]


def test_fix_swap_shot():
    sc, bad, notes = fixes.apply(SC, [{"op": "swap_shot", "beat": 2}], CAST)
    assert bad == {"B#1"} and "B.MOV" in notes[0] and sc["beats"] == SC["beats"]


def test_fix_extend_beat_keeps_total_and_minimums():
    sc, _, _ = fixes.apply(SC, [{"op": "extend_beat", "beat": 2, "ms": 800}], CAST)
    units = [b["beats"][1] - b["beats"][0] + 1 for b in sc["beats"]]
    assert units[1] == 6 and sum(units) == 16 and sc["beats"][-1]["beats"] == [15, 16]
    assert [b["beats"][0] for b in sc["beats"]] == [1, 4, 10, 15]
    assert sv.validate({**sc, "max_s": None}, 0.5) == []


def test_fix_move_text_and_change_transition():
    sc, _, _ = fixes.apply(SC, [{"op": "move_text", "beat": 3, "zone": "bottom"},
                                {"op": "change_transition", "to": "zoom_blur"},
                                {"op": "change_transition", "to": "none"}], CAST)
    assert sc["beats"][2]["text_zone"] == "bottom"
    assert sc["visual_pack"]["cut_style"] == "zoom_blur" and sc["visual_pack"]["transition_3d"] is None
    sc2, _, notes = fixes.apply(SC, [{"op": "change_transition", "to": "flash"}], CAST)
    assert sc2["visual_pack"] == SC["visual_pack"] and "пропущен" in notes[0]


def test_fix_asks_for_another_3d_transition_or_none():
    # репетиция 22.12: «change_transition» писал t_spin_match, а в пересборке стоял тот же tr_slam
    from qc import vision_check as vc
    to = vc.director_schema()["properties"]["fixes"]["items"]["properties"]["to"]["enum"]
    assert set(to) == {"none", fixes.OTHER_3D, *fixes.CUTS}                          # старых переходов в списке нет
    ask = [{"op": "change_transition", "to": fixes.OTHER_3D}]
    sc, _, notes = fixes.apply(SC, ask, CAST, "tr_slam")
    assert sc["tr3d_skip"] == ["tr_slam"] and "другой" in notes[0]
    assert fixes.apply(sc, ask, CAST, "tr_cards")[0]["tr3d_skip"] == ["tr_cards", "tr_slam"]
    assert "tr3d_skip" not in fixes.apply(SC, ask, CAST)[0]
    off = fixes.apply(SC, [{"op": "change_transition", "to": "none"}], CAST, "tr_slam")[0]
    assert off["tr3d_off"] and "tr3d_skip" not in off


def test_director_sees_clean_frames_not_the_3d_case_in_flight():
    from qc import vision_check as vc
    clips = [{"from": 0, "durationInFrames": 94}, {"from": 94, "durationInFrames": 47}, {"n": 3, "from": 141, "durationInFrames": 93}]
    plain = vc.beat_frames(clips)
    assert [n for n, _ in plain] == [1, 1, 2, 2, 3, 3] and plain[2][1] == 107        # посреди падения чехла
    seen = vc.beat_frames(clips, [(87, 112)])
    assert seen[2] == (2, 112) and [seen[i] for i in (0, 1, 3, 4, 5)] == [plain[i] for i in (0, 1, 3, 4, 5)]
    assert vc.beat_frames([{"from": 0, "durationInFrames": 20}], [(0, 40)]) == [(1, 5), (1, 14)]      # чистых нет — как было


def test_fix_move_text_is_dropped_when_the_same_beat_gets_another_shot():
    # репетиция 22.12: место «внизу» выбрано по старому кадру — на новом надпись легла на чехол
    two = [{"op": "move_text", "beat": 2, "zone": "bottom"}, {"op": "swap_shot", "beat": 2}]
    sc, bad, notes = fixes.apply(SC, two, CAST)
    assert bad == {"B#1"} and "text_zone" not in sc["beats"][1] and any("по новому кадру" in n for n in notes)
    assert fixes.apply(SC, two[:1], CAST)[0]["beats"][1]["text_zone"] == "bottom"


def test_fix_shorten_text_uses_only_existing_words():
    sc0 = copy.deepcopy(SC)
    sc0["beats"][2]["on_screen"] = "Holds 2. Hidden magnet."
    sc0["hook_backup"] = "Wallets crush them."
    sc, _, _ = fixes.apply(sc0, [{"op": "shorten_text", "beat": 3}], CAST)
    assert sc["beats"][2]["on_screen"] == "Holds 2."
    sc0["beats"][0]["on_screen"] = sc0["hook"]["text"][0] = "Your wallet slowly crushes your condoms."
    sc, _, _ = fixes.apply(sc0, [{"op": "shorten_text", "beat": 1}], CAST)
    assert sc["beats"][0]["on_screen"] == sc["hook"]["text"][0] == "Wallets crush them."
    sc, _, notes = fixes.apply(SC, [{"op": "shorten_text", "beat": 2}], CAST)
    assert sc["beats"][1]["on_screen"] == SC["beats"][1]["on_screen"] and "оставлено" in notes[0]


def test_text_zone_moves_caption_in_build():
    # правка move_text доходит до монтажа: надпись бита — внизу безопасной зоны
    from planner.script_video import _block
    sc = {"text": "Holds 2.", "layout": "L1"}
    assert max(300, 1248 - _block(sc)) > 900


# ------------------------------------------------------------ режиссёр (схема, листы кадров, разбор ответа)
def test_director_schema_and_answer_filtering(tmp_path):
    from qc import vision_check as vc
    s = vc.director_schema()
    assert set(s["properties"]["fixes"]["items"]["properties"]["op"]["enum"]) == set(fixes.OPS)
    import cv2
    import numpy as np
    if shutil.which("ffmpeg"):                                                # листы 3×3 шириной 768 px
        video = tmp_path / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=270x480:rate=30:duration=3",
                        "-pix_fmt", "yuv420p", str(video)], check=True)
        clips = [{"from": 0, "durationInFrames": 30}, {"from": 30, "durationInFrames": 30},
                 {"from": 60, "durationInFrames": 30}]
        sheets = vc.beat_sheets(video, clips, tmp_path / "dir_x")
        assert len(sheets) == 1 and sheets[0].exists()
        assert cv2.imread(str(sheets[0])).shape[1] == 768
    sheets = [tmp_path / "s.jpg"]
    cv2.imwrite(str(sheets[0]), np.zeros((1365, 768, 3), np.uint8))
    reply = _msg({"pass": False, "score": 5, "failed": ["case_visible"], "issues": ["чехол мелко"],
                  "fixes": [{"op": "swap_shot", "beat": 2, "ms": 0, "zone": "none", "to": "none", "why": "-"}]})
    sp = _spend()
    r = vc.direct(sheets, "-", "-", "-", FakeClient(reply=reply), sp, CFG)
    assert r["failed"] == ["case_visible"] and r["fixes"][0]["op"] == "swap_shot" and r["via"] == "direct"
    assert sp.rows[0]["who"] == "director"
    with pytest.raises(llm.AgentOff):                                         # лимит режиссёра → проверка как раньше
        vc.direct(sheets, "-", "-", "-", FakeClient(reply=reply), _spend(month_usd=5, by={"director": 2.0}), CFG)


# ------------------------------------------------------------ разведчик и вечерний запуск
def test_scout_hints_only_what_editor_can_do_and_schedule():
    t = {"recipes": [{"mechanic": "pov", "structure": "hook → open", "technique": "whip", "source": "u", "can_do": True},
                     {"mechanic": "x", "structure": "y", "technique": "AI avatar", "source": "u", "can_do": False}]}
    h = scout.hints(t)
    assert len(h) == 1 and "whip" in h[0]
    assert scout.due(CFG, {}, dt.date(2026, 12, 17))
    assert not scout.due(CFG, {"date": "2026-12-10"}, dt.date(2026, 12, 17))
    assert scout.due(CFG, {"date": "2026-12-03"}, dt.date(2026, 12, 17))


def test_evening_api_failure_leaves_template_for_morning(monkeypatch):
    from agents import evening
    state = {"shots": SHOTS,
             "archive": [], "used": {"days": []}, "lessons": {}, "trends": {}, "ref_notes": {}}
    log: list = []
    with pytest.raises(llm.AgentFailed):
        evening.run_writer_critic(FakeClient(fail=True), _spend(), CFG, state, DAY, False, log)
    # ни одного годного формата — сценарий не пишем (деньги не тратим), утром шаблон
    out = evening.run_writer_critic(FakeClient(fail=True), _spend(), CFG, {**state, "shots": []}, DAY, False, [])
    assert out["winner"] is None and "daily_format" in out["why"]


def test_evening_full_flow_with_fake_models():
    from agents import evening
    state = {"shots": SHOTS, "archive": [], "used": {"days": []}, "lessons": {}, "trends": {}, "ref_notes": {}}
    bad = _cand(hook="Now 50% off condoms.", hook_backup="Sale on condoms.")
    bad["beats"][0]["on_screen"] = bad["hook"]
    replies = iter([_msg({"candidates": [GOOD, bad], "ideas_for_editor": ["split screen"]}, inp=9000, out=4000),
                    _msg({"scores": [_row(writer.to_script(GOOD, CFG, DAY, 0)["id"], [3, 3, 3, 2, 3, 2, 3])],
                          "winner": writer.to_script(GOOD, CFG, DAY, 0)["id"], "asks": []}, inp=3000, out=900)])

    class C(FakeClient):
        def __init__(self):
            super().__init__()
            outer = self

            class M:
                batches = None

                def create(self, **kw):
                    outer.created += 1
                    return next(replies)
            self.messages = M()
    sp = _spend()
    out = evening.run_writer_critic(C(), sp, CFG, state, DAY, False, [])
    assert out["winner"].endswith("studio3d_black") and out["critic"]["total"] == 19
    assert len(out["eliminated"]) == 1 and "%" in json.dumps(out["eliminated"][0], ensure_ascii=False)
    assert [r["who"] for r in sp.rows] == ["writer", "critic"]
    md = evening.report(out, sp, ["x"], None, "measure")
    assert "Победитель" in md and "writer" in md and "| critic |" in md


def test_evening_refines_once_below_threshold_and_rejudges():
    from agents import evening
    state = {"shots": SHOTS, "archive": [], "used": {"days": []}, "lessons": {}, "trends": {}, "ref_notes": {}}
    sid = writer.to_script(GOOD, CFG, DAY, 0)["id"]
    better = _cand(hook="Pocket-proof condom storage.")
    better["beats"][0]["on_screen"] = better["hook"]
    replies = iter([_msg({"candidates": [GOOD], "ideas_for_editor": []}),
                    _msg({"scores": [_row(sid, [2, 1, 2, 2, 2, 1, 3])], "winner": sid, "asks": ["Say why a case."]}),
                    _msg({"candidates": [better]}),
                    _msg({"scores": [_row(sid, [3, 2, 2, 2, 3, 2, 3])], "winner": sid, "asks": []})])
    calls = []

    class C:
        class messages:                                                       # noqa: N801
            batches = None

            @staticmethod
            def create(**kw):
                calls.append(kw)
                return next(replies)
    sp = _spend()
    out = evening.run_writer_critic(C(), sp, CFG, state, DAY, False, [])
    assert [r["who"] for r in sp.rows] == ["writer", "critic", "writer", "critic"]          # ровно одна доработка
    assert out["refined"] and out["winner"] == sid and out["script"]["hook"]["text"][0] == "Pocket-proof / condom storage."
    assert out["critic_refined"]["total"] == 17
    # доработка не дотянула до порога — шаблон, больше вызовов нет
    replies2 = iter([_msg({"candidates": [GOOD], "ideas_for_editor": []}),
                     _msg({"scores": [_row(sid, [2, 1, 2, 2, 2, 1, 3])], "winner": sid, "asks": ["x"]}),
                     _msg({"candidates": [better]}),
                     _msg({"scores": [_row(sid, [2, 2, 2, 2, 2, 1, 2])], "winner": sid, "asks": []})])
    C.messages.create = staticmethod(lambda **kw: next(replies2))
    sp = _spend()
    out = evening.run_writer_critic(C(), sp, CFG, state, DAY, False, [])
    assert out["winner"] is None and "доработка не помогла" in out["why"] and len(sp.rows) == 4


def test_archive_reads_script_manifests_and_hook_words():
    from agents import archivist, evening
    man = {"date": "2026-12-14", "mode": "daily", "items": [
        {"id": "2026-12-14_01", "type": "premium_product", "script_id": "2026-12-14_gloves_story_black",
         "hook_id": "2026-12-14_gloves_story_black:hook", "template": "script",
         "structure": "a_introducing_open(open) → a_fact_single → close_click → a_hard_stop_loop",
         "files": {"music": "2026-12-14/2/video_music.mp4"},
         "captions": {"tiktok": "your wallet crushes condoms 🖤 two condoms, one case plaire.eu #condomcase #plaire #edc"}},
        {"id": "2026-12-17_01", "type": "problem_solution", "script_id": "2026-12-17_x17b_mix_black",
         "hook_text": "Condom case > wallet.", "season": "xmas_2026", "files": {"clean": "2026-12-17/1/video_clean.mp4"},
         "captions": {"tiktok": "x"}}]}
    recs = archivist.from_manifest(man, "_autoedit_state/manifests/2026-12-14.json", {}, {}, {})
    assert [r["format"] for r in recs] == ["gloves_story", "xmas"]
    assert recs[0]["hook"] == "your wallet crushes condoms" and recs[1]["hook"] == "Condom case > wallet."
    assert recs[0]["structure"] == ["a_introducing_open", "a_fact_single", "close_click", "a_hard_stop_loop"]
    assert recs[1]["type"] == "problem_solution" and recs[0]["folder"] == "2026-12-14/2"
    words = dict(evening.hook_words(recs + recs, 30))
    assert words.get("wallet", 0) >= 2 and "condoms" not in words and "case" not in words
    dyn = writer.dynamic_prompt({"date": "2026-12-18", "allowed": [], "hook_words": [("wallet", 9)]})
    assert "wallet ×9" in dyn


def test_feasibility_on_the_slowest_track_the_montage_accepts():
    # замер 17.12: бит 1 на 5 долей влезал в план 3 с при доле 0.5 с, а утром трек 89–96 BPM (доля 0.62–0.67 с) —
    # «нет кадра для бита 1». Проверка — на самой длинной доле, которую примет монтаж (max_s / доли)
    short = [dict(s, shot={**s["shot"], "dur": 3.0}) if s["shot"]["vision"]["start_state"] == "closed" else s
             for s in SHOTS]
    c = _cand()
    c["beats"][0]["units"], c["beats"][1]["units"], c["beats"][2]["units"] = 5, 3, 6       # 5 × 0.656 = 3.3 с > 2.7
    sc0 = writer.to_script(c, CFG, DAY, 0)
    assert "нет кадр" in checks.feasible(sc0, short, writer.MAX_S / 16)
    # 22.12: длины битов раздаёт код — та же длина ролика и те же тексты, но каждому биту хватает дубля
    errs, s = _check(c, shots=short)
    lens = [b["beats"][1] - b["beats"][0] + 1 for b in s["beats"]]
    assert errs == [] and sum(lens) == 16 and lens[0] <= 4 and lens != [5, 3, 6, 2]
    # тексты те же, только числа — словами (владелец 22.12: «Не надо цифры!»)
    said = lambda sc: [(b.get("on_screen") or "").replace(" / ", " ") for b in sc["beats"]]       # noqa: E731  строки ставит planner/rows
    assert said(s) == said(numbers.script(sc0))
    assert any("длины битов" in n for n in s["agent"]["code_notes"])
    # дубли ещё короче — ни одна раскладка не подходит: кандидат выбывает
    tiny = [dict(x, shot={**x["shot"], "dur": 1.2}) for x in SHOTS]
    assert any("нет кадр" in e for e in _check(c, shots=tiny)[0])
    c["beats"][0]["units"], c["beats"][1]["units"] = 4, 4                                   # 4 × 0.656 = 2.6 с
    assert _check(c, shots=short)[0] == []
    from agents import evening
    inv = evening.inventory(short, set())
    assert inv["black"]["studio_paper"]["hero_closed"][2] == 2.7                             # самый длинный план, с


def test_agents_test_videos_are_not_counted_as_shown():
    from agents import archivist
    man = {"date": "2026-12-18", "mode": "manual", "items": [
        {"id": "1", "type": "problem_solution", "files": {"music": "_agents_TEST/2/video_music.mp4"}, "captions": {}}]}
    assert archivist.from_manifest(man, "_autoedit_state/manifests/_agents_TEST_0045_manual.json", {}, {}, {})[0]["origin"] == "test"


def test_a_rehearsed_script_that_became_the_video_of_the_day_is_remembered():
    # 22.12: день из used.json пропадал, если по его сценарию раньше был тестовый прогон, — цвет чехла не менялся
    from agents import formats as fm
    import scripts.make_videos as mv
    days = [{"date": "2026-12-21", "hooks": ["2026-12-21_x21a_mix_black:hook"]},
            {"date": "2026-12-22", "hooks": ["2026-12-22_ai2_problem_solution_cognac:hook"]}]
    assert fm.last_color(days, [], dt.date(2026, 12, 23)) == "cognac"
    assert not hasattr(mv, "drop_test_days")              # память показанного — как записана: тесты туда не пишут


def test_shadow_window_ends_by_itself():
    from agents import evening
    ac = {"enabled": False, "shadow": True, "shadow_until": "2026-12-20"}
    assert evening.shadow_on(ac, dt.date(2026, 12, 18)) and evening.shadow_on(ac, dt.date(2026, 12, 20))
    assert not evening.shadow_on(ac, dt.date(2026, 12, 21)) and not evening.active(ac, dt.date(2026, 12, 21))
    assert evening.active({**ac, "enabled": True}, dt.date(2027, 1, 5))           # включены — тень не нужна
    assert not evening.shadow_on({**ac, "enabled": True}, dt.date(2026, 12, 18))
    assert not evening.active({"enabled": False, "shadow": False}, dt.date(2026, 12, 18))
    cfg_ac = CFG["agents"]
    assert cfg_ac["enabled"] is True                                               # этап 3 — владелец 21.12


def test_short_captions_tail_does_not_count_as_similar():
    from agents import similarity as sim
    from qc import captions as capqc
    a = "Your wallet crushes them. This condom case doesn't. plaire.eu #plaire #condomcase #giftforhim"
    b = "Two condoms, one slim case. plaire.eu #plaire #condomcase #edc"
    assert sim.first_line(a) == "Your wallet crushes them. This condom case doesn't."
    assert capqc.similarity(a, b) < capqc.SIMILAR


def test_writer_caption_example_passes_checks():
    import re
    from qc.text_check import caption_hook, check_caption, short_caption
    txt = (ROOT / "agents" / "prompts" / "writer.md").read_text(encoding="utf-8")
    ex = re.search(r'Example[^"]*"([^"]+)"', txt.split("## Captions", 1)[1]).group(1)
    cap = short_caption(ex)                                                     # сценарист пишет фразу и тег, остальное ставит код
    assert check_caption(cap, "tiktok") == [] and check_caption(cap, "instagram") == []
    assert ex == f"{caption_hook(ex)} {re.findall(r'#[a-z]+', ex)[-1]}" and cap.startswith(caption_hook(ex) + "\n\n")
    assert "#fyp" not in short_caption("Slim condom case.\nHolds 2.\n#fyp #plaire")


def test_caption_novelty_ignores_mandatory_brand_facts():
    from agents import similarity as sim
    from agents.checks import similar
    a = "An ultra-slim condom case in cognac eco-leather."
    b = "secret santa but make it brave ultra-slim eco-leather condom case plaire.eu #plaire"
    assert similar(sim.caption_core(a), [("d", sim.caption_core(b))], 0.2, None, [a, b]) is None
    c = "A condom case that won't bulge in your pocket."
    d = "Crushed in your pocket? Try a condom case"
    assert similar(sim.caption_core(c), [("d", sim.caption_core(d))], 0.2, None, [c, d])


def test_similar_caption_is_replaced_by_code_not_eliminated():
    c = _cand()
    c["captions"] = {**c["captions"], "tiktok": "Calm and tidy, the condom case. plaire.eu #plaire #condomcase #edc"}
    arch = [{"date": "2026-12-10", "hook": "Something unrelated.", "caption_tt": "Calm and tidy, this condom case"}]
    errs, s = _check(c, archive=arch)
    assert errs == [], errs
    new = s["captions"]["tiktok"]
    assert new != c["captions"]["tiktok"] and new.startswith("Wallets crush condoms.")
    assert any("код поставил" in n for n in s["agent"]["code_notes"])
    from qc.text_check import check_caption
    assert check_caption(new, "tiktok") == [] and check_caption(s["captions"]["instagram"], "instagram") == []


def test_evening_attempts_cap_per_day():
    from agents import evening
    assert evening.attempts_of({"winner": None}) == 1          # запись до 18.12 без поля — одна попытка
    assert evening.attempts_of({"attempts": 2}) >= evening.MAX_ATTEMPTS


def test_late_schedule_still_writes_for_the_coming_morning():
    from agents import evening
    at = lambda d, h, m: dt.datetime(2026, 12, d, h, m, tzinfo=dt.timezone.utc)      # noqa: E731
    assert evening.target_day(at(21, 19, 17)) == evening.target_day(at(21, 23, 59)) == dt.date(2026, 12, 22)
    assert evening.target_day(at(22, 1, 27)) == dt.date(2026, 12, 22)                # опоздал за полночь — всё ещё на 22-е
    assert evening.target_day(at(22, 6, 30)) == dt.date(2026, 12, 23)                # ролик дня уже идёт — на завтра


def test_script_does_not_repeat_its_neighbours():
    from agents import evening
    state = {"shots": SHOTS, "archive": [], "used": {"days": []}, "lessons": {}, "trends": {}, "ref_notes": {}}
    free, _ = evening.make_brief(CFG, state, DAY)
    fmt = free["allowed"][0][0]
    sc = writer.to_script(GOOD, CFG, DAY, 0)
    nxt = {"winner": sc["id"], "script": sc, "candidates": [{"id": sc["id"], "format": fmt, "mechanic": "question"}]}
    after = (DAY + dt.timedelta(days=1)).isoformat()
    before = (DAY - dt.timedelta(days=1)).isoformat()
    assert evening.beside(state, DAY, {after: None, before: None}) is state and state["archive"] == []
    st = evening.beside(state, DAY, {after: nxt})
    assert st["near"] == {"formats": {fmt}, "colors": [sc["color"]]} and state["archive"] == []
    assert st["archive"][-1]["hook"] == sc["hook"]["text"][0]
    # вчерашний ролик уже вышел (есть в used.json) — его сценарий второй раз не считаем
    gone = {**state, "used": {"days": [{"date": before}]}}
    assert evening.beside(gone, DAY, {before: nxt}) is gone
    # тестовый прогон в архиве — ещё не ролик дня (22.12: из-за него 23-е снова вышло бы чёрным)
    rec = {"id": "t", "date": before, "hook": "Another hook here", "caption_tt": "", "structure": [], "format": fmt}
    tested, real = ({**state, "archive": [{**rec, "origin": o}]} for o in ("test", "daily"))
    assert evening.beside(tested, DAY, {before: nxt})["near"]["colors"] == [sc["color"]]
    assert evening.beside(real, DAY, {before: nxt}) is real
    brief, _ = evening.make_brief(CFG, st, DAY)
    kinds = {x[0] for x in free["allowed"]}
    assert {x[0] for x in brief["allowed"]} == (kinds - {fmt} or kinds)              # единственный формат — остаётся
    errs, s2 = checks.check(GOOD, sc, CFG, SHOTS, None, st["archive"])
    assert errs or s2["hook"]["text"] != sc["hook"]["text"]                          # тот же хук второй раз не проходит


def test_rewrite_without_a_winner_keeps_the_old_script():
    from agents import evening
    assert evening.keeps_old({"winner": "a", "script": {}}, {"winner": None, "why": "x"})
    assert not evening.keeps_old({"winner": "a"}, {"winner": "b"}) and not evening.keeps_old(None, {"winner": None})
    assert not evening.keeps_old({"winner": None}, {"winner": None})


def test_case_colour_alternates_by_day(monkeypatch):
    # 22.12: ролики 21, 22 и 23.12 подряд вышли бы чёрными
    monkeypatch.setattr(fm, "feasible", lambda *a, **k: (True, ""))
    monkeypatch.setattr(fm, "evening_ok", lambda *a, **k: True)
    black = next(s["shot"]["id"] for s in SHOTS if s["shot"]["vision"]["color"] == "black")
    days = [{"date": (DAY - dt.timedelta(days=1)).isoformat(), "shots": [black + "#loop0"], "formats": ["street_pov"]}]
    assert fm.last_color(days, SHOTS, DAY) == "black" and fm.last_color(days, SHOTS, DAY + dt.timedelta(days=3)) is None
    # цвет — из id сценария: планы дубля могли перерезать, и первым узнаётся план другого цвета
    mixed = [{**days[0], "hooks": ["2026-12-17_x17a_mix_cognac:hook"]}]
    assert fm.last_color(mixed, SHOTS, DAY) == "cognac"
    same_day = [{**days[0], "hooks": ["a_cognac:hook"]}, {**days[0], "hooks": ["b_black:hook"]}]
    assert fm.last_color(same_day, SHOTS, DAY) == "black"                                  # два за день — последний
    o = fm.options(CFG, SHOTS, days, DAY)
    assert o["avoid_color"] == "black" and {a[1] for a in o["allowed"]} == {"cognac"}
    # сценарий соседнего дня, ролика которого ещё нет, важнее старого ролика
    o2 = fm.options(CFG, SHOTS, days, DAY, {"colors": ["cognac"], "formats": {"studio3d"}})
    assert {a[1] for a in o2["allowed"]} == {"black"} and not any(a[0] == "studio3d" for a in o2["allowed"])
    # другого цвета нет — пишем тем, что есть
    monkeypatch.setattr(fm, "feasible", lambda sh, f, fmt, colour, world, unit=0.5: (colour == "black", "нет"))
    assert {a[1] for a in fm.options(CFG, SHOTS, days, DAY)["allowed"]} == {"black"}


def test_writer_is_offered_only_what_can_pass(monkeypatch):
    # 22.12: «studio3d black» предлагали пять вечеров подряд — зонд на быстром треке проходил, а сценарий выбывал
    monkeypatch.setattr(fm, "feasible", lambda *a, **k: (True, ""))
    monkeypatch.setattr(fm, "evening_ok", lambda cfg, sh, f, fmt, colour, world: f == "punchline" and colour == "black")
    assert {(a[0], a[1]) for a in fm.options(CFG, SHOTS, [], DAY)["allowed"]} == {("punchline", "black")}
    monkeypatch.setattr(fm, "evening_ok", lambda *a, **k: False)                          # ничего — прежний список
    assert len(fm.options(CFG, SHOTS, [], DAY)["allowed"]) > 10


def test_evening_ok_looks_at_the_slowest_track():
    f = fm.catalogue(CFG)["studio3d"]
    assert fm.evening_ok(CFG, SHOTS, "studio3d", f, "black", "studio_paper")
    tiny = [dict(x, shot={**x["shot"], "dur": 1.2}) for x in SHOTS]
    assert not fm.evening_ok(CFG, tiny, "studio3d", f, "black", "studio_paper")


def test_same_script_with_the_other_case():
    sc = writer.to_script(GOOD, CFG, DAY, 0)
    old, new = sc["color"], "cognac" if sc["color"] == "black" else "black"
    other = [{**s, "shot": {**s["shot"], "id": "x" + s["shot"]["id"], "vision": {**s["shot"]["vision"], "color": new}}}
             for s in SHOTS]
    r = checks.recolour(sc, CFG, SHOTS + other, new)
    assert r["color"] == new and r["id"].endswith(new) and r["format"] == sc["format"]
    assert [b.get("on_screen") for b in r["beats"]] == [b.get("on_screen") for b in sc["beats"]] and r["captions"] == sc["captions"]
    assert checks.recolour(sc, CFG, SHOTS, new) is None                                    # кадров нет
    assert checks.recolour(sc, CFG, SHOTS + other, old) is None                            # уже этот цвет
    said = {**sc, "captions": {**sc["captions"], "tiktok": f"The {old} one. plaire.eu"}}
    assert checks.recolour(said, CFG, SHOTS + other, new) is None                          # цвет назван в тексте


def test_too_long_hook_swaps_to_fitting_backup():
    c = _cand()
    c["hook"] = "Where do your condoms go / on a long night out?"
    c["beats"][0]["on_screen"] = c["hook"]
    errs, s = _check(c)
    assert errs == [], errs
    assert s["hook"]["text"] == [s["beats"][0]["on_screen"]] and s["beats"][0]["on_screen"].replace(" / ", " ") == c["hook_backup"]
    assert any("не влезает" in n for n in s["agent"]["code_notes"])
    c["hook_backup"] = "Where do your condoms go on a long night out?"
    errs2, _ = _check(c)
    assert any(e.startswith("экран 1") for e in errs2)
