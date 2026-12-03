"""3D-планы (инструкция 3D, этап 2): вставка в монтаж без нарушения правил fix-02/fix-03."""
import json
import random
from pathlib import Path

from planner import worlds
from planner.templates import Ctx

ROOT = Path(__file__).resolve().parents[1]


def shot(i, color, action, start_state, end_state, inside=False, profile=False, world="gloves"):
    return {"file": {"name": f"IMG_{i}.MOV", "id": f"f{i}", "probe": {"hdr": False}},
            "shot": {"id": f"s{i}", "start": 0.0, "end": 6.0, "dur": 6.0, "metrics": {"text_luma": 0.7},
                     "vision": {"world": world, "color": color, "action": action, "shows_inside": inside,
                                "two_visible": False, "start_state": start_state, "end_state": end_state,
                                "hero_score": 2, "case_bbox": [0.3, 0.4, 0.4, 0.3], "setting": "studio",
                                "shows_profile": profile, "hands": "gloves", "both_colors_in_frame": False}}}


def ctx(force):
    texts = json.loads((ROOT / "texts.json").read_text())["items"]
    shots = [shot(1, "cognac", "open", "open", "open", inside=True), shot(2, "cognac", "close", "open", "closed"),
             shot(3, "cognac", "rotate", "closed", "closed", profile=True), shot(4, "cognac", "static", "closed", "closed"),
             shot(5, "cognac", "static", "closed", "closed")]
    return Ctx(shots, texts, random.Random(1), 30, 8, models={"cognac": "models/cognac.glb", "black": "models/black.glb"},
               tunes={"cognac": {"tint": 0.85}}, force3d=force,
               beats=[round(i * 0.5, 3) for i in range(60)], auto_profile3d=False)


def test_two_segments_inside_video():
    p = worlds.build(ctx(["s_two_colours", "s_profile"]), "p_gloves_pov", "organic")
    assert p is not None
    roles = [x["role"] for x in p.shots]
    threes = [x["three"] for x in p.shots if x.get("three")]
    assert set(threes) == {"s_two_colours", "s_profile"}
    assert not p.shots[0].get("three")                        # хук реальный
    assert roles[-1] == "loop"
    for a, b in zip(p.shots, p.shots[1:]):                    # 3D не подряд
        assert not (a.get("three") and b.get("three"))
    dur = sum(x["dur"] for x in p.shots)
    assert abs(dur / 2.0 - round(dur / 2.0)) < 1e-6          # целые такты (120 BPM: такт 2 с)
    assert p.three["share"] <= 0.3 + 1e-6
    assert p.checks["text_shot_match"] and p.checks["color_consistency"] and p.checks["3d_not_first"]
    layers = [l for l in p.props["threeD"] if l["type"] in ("two_colours", "profile")]
    assert {l["type"] for l in layers} == {"two_colours", "profile"}
    for l in layers:
        assert 1.2 <= l["durationInFrames"] / 30 <= 1.8
    two = next(l for l in layers if l["type"] == "two_colours")
    assert two["model"] != two["model2"]
    texts = {sc["text"] for sc in p.props["screens"] if sc.get("three")}
    assert texts == {"Two colours.", "Ultra-slim."}
    assert len(p.segments) == len(p.props["clips"])          # 3D не режется из исходников


def test_no_3d_by_default():
    p = worlds.build(ctx([]), "p_gloves_pov", "organic")
    assert p is not None and not p.three["segment"]
    c = ctx([])
    c.auto_profile3d = True                                   # нет надёжного кадра с торцом → 3D s_profile
    p = worlds.build(c, "p_gloves_pov", "organic")
    assert p.three["segment"] == ["s_profile"]


def test_3d_stays_in_main_world():
    c = ctx(["s_two_colours", "s_profile"])
    c.shots = [dict(x, shot={**x["shot"], "vision": {**x["shot"]["vision"], "world": "studio_paper"}}) for x in c.shots]
    c.shots.append(shot(9, "cognac", "static", "closed", "closed", world="street_hands"))
    p = worlds.build(c, "p_studio_to_life", "organic")
    assert p is not None
    roles = [x["role"] for x in p.shots]
    if "street" in roles:
        k = roles.index("street")
        assert not any(x.get("three") for x in p.shots[k:])
    assert p.checks["world_consistency"] or p.checks["world_changes"] <= 1
    texts = {sc["text"].lower() for sc in p.props["screens"]}
    assert sum("slim" in t for t in texts) <= 1


def test_feedback_drops_real_texts_and_adds_eyebrow():
    c = ctx(["s_profile"])
    c.qc_fail = {"text_matches_shot", "first_frame_explains_product"}
    p = worlds.build(c, "p_gloves_pov", "organic")
    scr = p.props["screens"]
    assert scr[0]["eyebrow"]
    assert all(sc.get("three") or sc["role"] in ("loop", "close", "street") for sc in scr[1:])
    gaps = [b["from"] - (a["from"] + a["durationInFrames"]) for a, b in zip(scr, scr[1:])]
    assert max(gaps + [0]) <= 45                               # не больше 1.5 с без текста


def test_3d_share_capped_at_slow_tempo():
    c = ctx(["s_two_colours", "s_profile"])
    c.beats = [round(i * 60 / 89, 3) for i in range(60)]        # 89 BPM: 3 такта = 8.1 с
    p = worlds.build(c, "p_gloves_pov", "organic")
    assert p is not None and p.three["share"] <= 0.3 + 1e-6


def test_transitions_one_per_video_closed_case():
    for kind, layer in (("t_spin_match", "spin"), ("t_flip_profile", "flip")):
        p = worlds.build(ctx([kind]), "p_gloves_pov", "organic")
        assert p is not None
        tl = [l for l in p.props["threeD"] if l["type"] in ("spin", "flip", "fly")]
        assert len(tl) == 1 and tl[0]["type"] == layer         # один переход, без пролёта
        l = tl[0]
        lo, hi = worlds.TRANS3D[kind]["range"]
        assert lo - 0.05 <= l["durationInFrames"] / 30 <= hi + 0.05
        b = p.props["clips"][l["clipB"]]
        assert b["transitionIn"]["type"] == "cut"
        assert l["from"] < b["from"] < l["from"] + l["durationInFrames"]   # склейка внутри перехода
        real = [s for s in p.shots if not s.get("three") and s["role"] not in ("loop",)]
        assert real[l["clipA"]]["role"] != "inside"                   # чехол закрыт в конце A
        for sc in p.props["screens"]:                                 # во время поворота текста нет
            assert not (l["from"] + 3 < sc["from"] < l["from"] + l["durationInFrames"] - 3)
        assert p.checks["text_shot_match"] and p.three["transition"] == kind
    p = worlds.build(ctx(["t_flip_profile"]), "p_gloves_pov", "organic")
    l = next(l for l in p.props["threeD"] if l["type"] == "flip")
    roles = [s["role"] for s in p.shots if not s.get("three")]
    assert "profile" in (roles[l["clipA"]], roles[l["clipB"]])        # переворот — рядом с торцом


def test_fix01_text_gaps_and_loop_hook():
    p = worlds.build(ctx([]), "p_gloves_pov", "organic")
    scr = p.props["screens"]
    assert scr[-1]["role"] == "loop" and scr[-1]["text"] == scr[0]["text"] and scr[-1]["holdEnd"]
    covered = set()
    for sc in scr:
        covered |= set(range(sc["from"], sc["from"] + sc["durationInFrames"]))
    gap = run = 0
    for f in range(p.props["durationInFrames"]):
        run = 0 if f in covered else run + 1
        gap = max(gap, run)
    assert gap <= 45                                            # нет 1.5 с без текста
    assert scr[0]["from"] == 0 and not scr[0]["animateIn"]     # хук на кадре 0
    assert "callout" in scr[0]                                 # открытый чехол → выноска к слоту


def test_stage4_plans_and_transitions():
    p = worlds.build(ctx(["s_float_callouts"]), "p_gloves_pov", "organic")
    l = next(l for l in p.props["threeD"] if l["type"] == "float")
    assert l["labels"] == ["Eco-leather", "Hidden magnetic closure"] and abs(l["durationInFrames"] / 30 - 2.0) < 0.15
    assert not any("leather" in sc["text"].lower() or "magnetic" in sc["text"].lower() for sc in p.props["screens"])
    p = worlds.build(ctx(["s_hero_spin"]), "p_gloves_pov", "organic")
    l = next(l for l in p.props["threeD"] if l["type"] == "hero_spin")
    assert 1.4 <= l["durationInFrames"] / 30 <= 2.1 and p.checks["text_shot_match"]
    # «влёт в фактуру» — только на смене мира (студия → улица)
    c = ctx(["t_push_through"])
    c.shots = [dict(x, shot={**x["shot"], "vision": {**x["shot"]["vision"], "world": "studio_paper"}}) for x in c.shots]
    c.shots.append(shot(9, "cognac", "static", "closed", "closed", world="street_hands"))
    p = worlds.build(c, "p_studio_to_life", "organic")
    tl = [l for l in p.props["threeD"] if l["type"] == "push"]
    assert tl
    if tl:
        roles = [s["role"] for s in p.shots if not s.get("three")]
        assert roles[tl[0]["clipB"]] == "street" and p.props["clips"][tl[0]["clipB"]]["transitionIn"]["type"] == "zoom"
    assert worlds.build(ctx(["t_push_through"]), "p_gloves_pov", "organic").three["transition"] != "t_push_through"
    p = worlds.build(ctx(["t_drop_in"]), "p_gloves_pov", "organic")
    assert p.three["transition"] == "t_drop_in"


def test_tall_case_moves_under_text():
    c = ctx([])
    for x in c.shots:
        x["shot"]["vision"]["case_bbox"] = [0.25, 0.12, 0.5, 0.62]      # высокий открытый чехол у верха кадра
    p = worlds.build(c, "p_gloves_pov", "organic")
    c0 = p.props["clips"][0]
    assert c0.get("offsetY", 0) > 0 and (c0["pushIn"][0] > 1.0 or c0.get("fill"))   # кадр сдвинут вниз под текст
    loop = p.props["clips"][-1]
    assert loop.get("offsetY") == c0["offsetY"] and abs(loop["pushIn"][1] - c0["pushIn"][0]) < 1e-6   # луп бесшовный


def test_loop_short_after_editor_review():
    for bpm in (89, 100, 123, 128):
        c = ctx([])
        c.auto_profile3d = True
        c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
        p = worlds.build(c, "p_gloves_pov", "organic")
        loop = [s for s in p.shots if s["role"] == "loop"][0]
        assert loop["dur"] <= 1.4, (bpm, loop["dur"])           # луп не «стоит» на повторе хука


def test_no_long_textless_runs_any_template():
    for tmpl in ("p_gloves_pov", "p_studio_to_life"):
        for purpose in ("organic", "promote"):
            for bpm in (89, 123):
                c = ctx([])
                c.auto_profile3d = True
                c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
                if tmpl == "p_studio_to_life":
                    c.shots = [dict(x, shot={**x["shot"], "vision": {**x["shot"]["vision"], "world": "studio_paper"}})
                               for x in c.shots]
                    c.shots.append(shot(9, "cognac", "static", "closed", "closed", world="street_hands"))
                p = worlds.build(c, tmpl, purpose)
                if p is None:
                    continue
                covered = set()
                for sc in p.props["screens"]:
                    covered |= set(range(sc["from"], sc["from"] + sc["durationInFrames"]))
                end = p.props.get("endFrame")
                if end:
                    covered |= set(range(end["from"], end["from"] + end["durationInFrames"]))
                for l in p.props.get("threeD") or []:
                    if l.get("labels"):
                        covered |= set(range(l["from"], l["from"] + l["durationInFrames"]))
                run = worst = 0
                for f in range(p.props["durationInFrames"]):
                    run = 0 if f in covered else run + 1
                    worst = max(worst, run)
                assert worst <= 46, (tmpl, purpose, bpm, worst)
                if purpose == "promote":
                    assert p.duration_s >= 8.7, (tmpl, bpm, p.duration_s)


def test_holds2_hooks_never_without_two_visible():
    c = ctx([])
    c.avoid_hooks = {"p_hook_19", "p_hook_02", "p_hook_04", "p_hook_07", "p_hook_01", "p_hook_18"}
    for _ in range(10):
        p = worlds.build(c, "p_gloves_pov", "organic")
        hook = next(t for t in c.texts if t["id"] == p.hook_id)
        assert hook.get("shot") != "inside", p.hook_id


def test_studio_plan_checks_pass_with_continuations():
    for bpm in (89, 123):
        c = ctx([])
        c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
        c.shots = [dict(x, shot={**x["shot"], "vision": {**x["shot"]["vision"], "world": "studio_paper"}}) for x in c.shots[:3]]
        c.shots.append(shot(9, "cognac", "static", "closed", "closed", world="street_hands"))
        p = worlds.build(c, "p_studio_to_life", "organic")
        assert p.checks["world_consistency"] and p.checks["text_shot_match"], (bpm, p.checks, [x["role"] for x in p.shots])


def test_calm_edit_has_no_effects():
    for bpm in (89, 123):
        c = ctx([])
        c.calm, c.auto_profile3d = True, False
        c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
        p = worlds.build(c, "p_gloves_pov", "organic")
        assert p.props["textAnim"] == "reveal"
        assert not [l for l in p.props["threeD"] if l["type"] != "hero"]          # без 3D в organic
        for cl in p.props["clips"][:-1]:
            assert (cl.get("transitionIn") or {"type": "cut"})["type"] == "cut"
            assert not cl.get("cont")
        assert all(cl["pushIn"] in ([1.0, 1.04],) or cl.get("roomFor") or cl.get("fill") for cl in p.props["clips"][:-1])
        lc, ls = p.props["clips"][-1], p.segments[-1]
        assert not ls.reverse or lc.get("freeze")                                 # луп — без обратного хода
        if lc.get("preroll"):                                                     # живой разбег прямо перед кадром 0
            assert not lc.get("freeze") and ls.shot_id.endswith("#loop")
            assert abs(ls.src_start + ls.src_dur - p.segments[0].src_start) < 1e-3
            assert lc["pushIn"][0] == lc["pushIn"][1] == p.props["clips"][0]["pushIn"][0]
        else:
            assert lc.get("freeze")
        assert p.checks["first_cut_s"] <= 1.5 and p.checks["max_shot_s"] <= 2.55
        assert "callout" not in p.props["screens"][0]


def test_calm_loop_preroll_short_take():
    """Короткий первый дубль: луп = стоп-кадр в начале + живой разбег в кадр 0 (шов без скачка)."""
    for dur in (2.4, 3.0, 6.0):
        c = ctx([])
        c.calm, c.auto_profile3d = True, False
        c.beats = [round(i * 60 / 123, 3) for i in range(90)]
        c.shots[0]["shot"]["dur"] = dur
        c.shots[0]["shot"]["end"] = c.shots[0]["shot"]["start"] + dur
        p = worlds.build(c, "p_gloves_pov", "organic")
        lc, ls = p.props["clips"][-1], p.segments[-1]
        assert lc.get("preroll") and not lc.get("freeze") and not ls.reverse
        assert abs(ls.src_start + ls.src_dur - p.segments[0].src_start) < 1e-3
        assert ls.src_start >= c.shots[0]["shot"]["start"] + 0.15 - 1e-6
        assert 0 <= lc["holdStart"] < lc["durationInFrames"]


def test_calm_never_shrinks_frame():
    """Кадр никогда не уменьшается (< 1.0): уменьшенный кадр давал «странные края» по бокам (владелец 30.11)."""
    for tpl in ("p_gloves_pov", "p_studio_to_life"):
        for bpm in (89, 123):
            for purpose in ("organic", "promote"):
                c = ctx([])
                c.calm, c.auto_profile3d = True, False
                c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
                for x in c.shots:                         # высокий чехол: текст сверху не помещается
                    x["shot"]["vision"]["case_bbox"] = [0.25, 0.12, 0.5, 0.6]
                try:
                    p = worlds.build(c, tpl, purpose)
                except Exception:                          # noqa: BLE001 — шаблону не хватает планов в фикстуре
                    continue
                if p is not None:
                    assert all(min(cl["pushIn"]) >= 1.0 for cl in p.props["clips"]), (tpl, bpm, purpose)


def test_trans3d_only_has_only_transitions():
    """3D только в переходах (владелец 30.11): ни 3D-планов, ни 3D-финала; пролёт на склейке разрешён."""
    for tpl in ("p_gloves_pov", "p_studio_to_life"):
        for purpose in ("organic", "promote"):
            c = ctx(["s_two_colours", "s_profile"])
            c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
            c.beats = [round(i * 60 / 123, 3) for i in range(90)]
            try:
                p = worlds.build(c, tpl, purpose)
            except Exception:                              # noqa: BLE001 — шаблону не хватает планов в фикстуре
                continue
            if p is None:
                continue
            kinds = {l["type"] for l in p.props["threeD"]}
            assert kinds <= {"fly", "spin", "flip", "push", "drop"}, (tpl, purpose, kinds)


def test_day_hooks_never_repeat():
    """Ролики одного дня — с разными хуками, даже когда круг сильных хуков начинается заново."""
    c = ctx([])
    c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
    c.beats = [round(i * 60 / 123, 3) for i in range(90)]
    first = worlds.build(c, "p_gloves_pov", "organic")
    c.day_hooks.add(first.hook_id)
    c.avoid_hooks = {t["id"] for t in c.texts}           # все хуки «уже были» в прошлые дни
    for _ in range(5):
        p = worlds.build(c, "p_gloves_pov", "organic")
        assert p.hook_id != first.hook_id
    # прошлые дни заняли все, кроме сегодняшнего: всё равно другой хук (а не повтор сегодняшнего)
    c.avoid_hooks = {t["id"] for t in c.texts if t["id"] != first.hook_id}
    for _ in range(5):
        p = worlds.build(c, "p_gloves_pov", "organic")
        assert p.hook_id != first.hook_id


def test_texts_do_not_repeat_hook():
    """Тексты планов не повторяют слова хука (Eco-leather / Ultra-slim / Magnetic …)."""
    keys = ("leather", "slim", "magnet", "wallet", "holds", "pocket", "carry")
    for seed in range(12):
        c = ctx([])
        c.rng.seed(seed)
        c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
        c.beats = [round(i * 60 / 123, 3) for i in range(90)]
        p = worlds.build(c, "p_gloves_pov", "organic")
        hook = p.props["screens"][0]["text"].lower()
        for sc in p.props["screens"][1:]:
            if sc.get("role") == "loop":
                continue
            assert not any(k in hook and k in sc["text"].lower() for k in keys), (hook, sc["text"])


def test_style_lock_params():
    """Закреплённая модель (docs/STYLE_LOCK.md, владелец 01.12): параметры меняются только по просьбе владельца."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    assert (worlds.FLY_S, worlds.FLY_CUT) == (2.2, 0.8)
    cfg = json.loads((root / "config.json").read_text())
    assert cfg["edit"]["style"] == "calm" and cfg["edit"]["three_d"] == "transitions"
    case3d = (root / "remotion/src/components/Case3D.tsx").read_text()
    assert "const FLY_K = [0, 0.22, 0.72, 0.8, 1];" in case3d
    assert "toneMappingExposure: 1.15" in case3d and "normalScale: 0.3, roughness: 0.42" in case3d
    hook = (root / "remotion/src/components/Hook.tsx").read_text()
    assert "STAGGER_MS = 70, IN_MS = 650, OUT_MS = 260" in hook and "DISPLAY_FAMILY" in hook


def test_style_lock_plan():
    """Ролик по образцу 01: спокойные склейки, наезд 1.00→1.04, один 3D-пролёт, текст reveal, живой луп."""
    c = ctx([])
    c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
    c.beats = [round(i * 60 / 123, 3) for i in range(90)]
    p = worlds.build(c, "p_gloves_pov", "organic")
    assert p.props["textAnim"] == "reveal"
    assert [l["type"] for l in p.props["threeD"]] in ([], ["fly"])
    assert all((cl.get("transitionIn") or {"type": "cut"})["type"] == "cut" for cl in p.props["clips"])
    assert all(min(cl["pushIn"]) >= 1.0 for cl in p.props["clips"])
    assert p.props["clips"][-1].get("preroll") or p.props["clips"][-1].get("freeze")


def test_hooks_unique_across_days():
    """Ежедневный запуск: 2 ролика в день, хуки не повторяются минимум 5 дней подряд (банк хуков-выгод)."""
    c = ctx([])
    c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
    c.beats = [round(i * 60 / 123, 3) for i in range(90)]
    seen = []
    for day in range(5):
        c.day_hooks = set()
        c.avoid_hooks = set(seen[-14:])
        for _ in range(2):
            p = worlds.build(c, "p_gloves_pov", "organic")
            assert p.hook_id not in seen, (day, p.hook_id, seen)
            seen.append(p.hook_id)
            c.day_hooks.add(p.hook_id)
            c.avoid_hooks.add(p.hook_id)


def test_fly_never_covers_hook():
    """3D-пролёт не стоит на склейке хук → план 2 (хук остаётся чистым)."""
    for tpl in ("p_gloves_pov", "p_studio_to_life"):
        for bpm in (89, 123):
            c = ctx([])
            c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
            c.beats = [round(i * 60 / bpm, 3) for i in range(90)]
            p = worlds.build(c, tpl, "organic")
            if p is None:
                continue
            hook_end = p.props["clips"][1]["from"]
            for l in p.props["threeD"]:
                if l["type"] == "fly":
                    assert l["from"] + round(0.8 * l["durationInFrames"]) > hook_end + 5, (tpl, bpm)


def test_cover_templates_and_texts():
    """Обложки (covers v2): шаблон не повторяет предыдущий; тексты ≤ 6 слов, одно акцентное слово, «condom case»."""
    import random
    from planner import cover
    from qc.text_check import check_screen
    assert cover.pick_template("p_gloves_pov", "organic", "loop") == "statement"
    assert cover.pick_template("p_studio_to_life", "organic", "statement") == "loop"
    assert cover.pick_template("p_gloves_pov", "promote", None) == "objection"
    rng = random.Random(1)
    for tpl in ("statement", "loop", "objection"):
        for hook in ("No more crushed wrappers.", "Eco-leather. Magnetic. Ultra-slim.", "Your wallet crushes condoms."):
            t = cover.content(tpl, hook, rng, set())
            assert "CONDOM CASE" in t["eyebrow"]
            parts = [p for ln in t.get("headline", []) for p in ln] + t.get("word", [])
            text = "".join(p["t"] for p in parts)
            assert len(text.split()) <= 6 and sum(1 for p in parts if p.get("accent")) == 1, (tpl, text)
            assert not check_screen(text), text
            for x in t.get("list", []):
                assert not check_screen(x), x


def test_segments_avoid_previous_days():
    """Уникальность кадров по дням: отрезок дубля выбирается подальше от отрезков прошлых дней (used.json)."""
    c = ctx([])
    c.calm, c.auto_profile3d, c.trans3d_only = True, False, True
    c.beats = [round(i * 60 / 123, 3) for i in range(90)]
    p1 = worlds.build(c, "p_gloves_pov", "organic")
    for sg in p1.segments:
        c.avoid_segments.setdefault(sg.file_id, []).append((sg.src_start, sg.src_start + sg.src_dur))
    p2 = worlds.build(c, "p_gloves_pov", "organic")
    same = sum(1 for a in p1.segments for b in p2.segments
               if a.file_id == b.file_id and abs(a.src_start - b.src_start) < 0.05 and not a.shot_id.endswith("#loop"))
    assert same < len(p1.segments) - 1, (same, [(s.file_id, s.src_start) for s in p1.segments],
                                         [(s.file_id, s.src_start) for s in p2.segments])


def test_two_hooks_only_when_two_visible():
    """Хуки про «два» (two / 2) — только на кадре, где видно оба презерватива (правило fix-03)."""
    import json, re
    from pathlib import Path
    items = json.loads((Path(__file__).resolve().parent.parent / "texts.json").read_text())["items"]
    for x in items:
        if x.get("kind") == "hook" and x.get("style") == "premium" and re.search(r"\btwo\b|\b2\b", " ".join(x["screens"]).lower()):
            assert x.get("shot") == "inside", x["screens"]


def test_framing_variants_keep_case_whole():
    """03.12: разные кадрирования одного плана — чехол целиком в кадре, окно внутри кадра."""
    from planner import templates as tp
    s = {"shot": {"id": "x#0-3", "vision": {"case_bbox": [0.3, 0.35, 0.45, 0.3], "action": "rotate"}},
         "file": {"probe": {"width": 2160, "height": 3840}}}
    vs = tp.framing_variants(s)
    assert len(vs) >= 2
    for z, x0, y0 in vs:
        assert 0 <= x0 <= 1 - 1 / z + 1e-6 and 0 <= y0 <= 1 - 1 / z + 1e-6
        assert 0.45 * z <= 0.85 and 0.3 * z <= 0.6
    tp.FRAMING_OVERRIDE["x#0-3"] = vs[-1]
    try:
        assert tp.framing(s) == vs[-1]
    finally:
        tp.FRAMING_OVERRIDE.clear()
    small = dict(s, file={"probe": {"width": 720, "height": 1280}})
    assert all(z <= tp.ZOOM_MAX + 1e-6 for z, _, _ in tp.framing_variants(small))   # 720p — без крупных планов
