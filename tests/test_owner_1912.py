"""Правки владельца 19.12 (ночь): без наезда на надпись PLAIRE, 3D-переходы в гибриде, открытие чехла в 3D — редко,
больше уличных планов."""
import random

from agents import caster
from planner import hybrid
from tests.test_hybrid import BRAND, _plan
from tests.test_run_unique import HOOK, _ctx, _mk
from tests.test_scenes import _scene_lib


def test_dark_insert_never_zooms_into_logo():
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "Gift ready", "Get yours."]
    for sid in ("a", "b", "c", "x19a", "x20b"):
        p = _plan(texts)
        p.script = {"id": sid}
        hybrid.apply(p, _scene_lib(shots=[]), BRAND, avoid_mid={"scene", "feature_float"})
        assert not any(str(c.get("lib3d", "")) .startswith("dark_macro_logo") for c in p.props["clips"])


def test_no_opening_3d_when_not_allowed():
    # надпись про магнит/открытие тянула выноски на открытом чехле (cut_open) и сцену у стола (sc_table_open)
    texts = ["Bold one.", "Hidden magnet", "Opens in one move", "Holds two", "Get yours."]
    for avoid in (set(), {"scene"}):
        p = _plan(texts)
        hybrid.apply(p, _scene_lib(shots=["sc_table_open"]), BRAND, avoid_mid=avoid, allow_open=False)
        assert "feature_open" not in p.hybrid_mid
        assert not any("table_open" in str(c.get("lib3d", "")) for c in p.props["clips"])
    p = _plan(texts)
    hybrid.apply(p, _scene_lib(shots=["sc_table_open"]), BRAND, avoid_mid={"scene"})
    assert "feature_open" in p.hybrid_mid                              # разрешено — как раньше


def test_mid_insert_keeps_3d_transition_shots_real():
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]
    p = _plan(texts)
    p.props["threeD"] = [{"type": "spin", "clipA": 1, "clipB": 2, "from": 0, "durationInFrames": 20}]
    hybrid.apply(p, _scene_lib(), BRAND)
    ins = [i for i, c in enumerate(p.props["clips"]) if str(c.get("lib3d", "")).startswith(("sc_", "dark_"))]
    assert ins and not set(ins) & {1, 2}


def test_street_shot_gets_into_mixed_video():
    def mk(sid, fname, world, hero):
        s = _mk(sid, fname, world=world, hero=hero)
        return s
    def b(n, k):
        return {"n": n, "beats": [k, k + 1], "role": "a_fact_single", "shot_need": {"need": "any"}}
    shots = [mk("S1#1", "S1.MOV", "studio_paper", 9), mk("S2#1", "S2.MOV", "studio_paper", 9),
             mk("G1#1", "G1.MOV", "gloves", 9), mk("G2#1", "G2.MOV", "gloves", 9),
             mk("U1#1", "U1.MOV", "street_hands", 7)]
    script = {"beats": [HOOK, b(2, 3), b(3, 5), b(4, 7)], "mix": True}
    for seed in range(8):
        r = caster.cast(script, shots, _ctx(rng=random.Random(seed)), 0.5, ["black"])
        worlds = [c["shot"]["shot"]["vision"]["world"] for c in r["chosen"]]
        assert r["ok"] and "street_hands" in worlds, worlds


def test_sweep_on_cut_between_real_shots_prefers_colour_change():
    from tests.test_hybrid import _lib
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "Gift ready", "Get yours."]
    p = _plan(texts)
    p.shots = [{"role": "a", "color": c} for c in ("black", "cognac", "cognac", "black", "black")]
    lib = {**_scene_lib(), **_lib("black")}
    hybrid.apply(p, lib, BRAND)
    sw = p.props["sweeps"]
    assert len(sw) == 1
    k = sw[0]["clip"]
    clips = p.props["clips"]
    assert not clips[k].get("lib3d") and not clips[k - 1].get("lib3d")    # между реальными планами
    assert k != len(clips) - 1                                            # не на финал
    assert sw[0]["at"] == clips[k]["from"] and clips[k]["transitionIn"]["type"] == "whip_blur"
    assert p.shots[k - 1]["color"] != p.shots[k]["color"] and sw[0]["color"] == p.shots[k]["color"]
    assert sw[0]["src"] == f"lib3d/cut_float_{sw[0]['color']}.webm"


def test_sweep_is_full_size_case_with_whip_behind():
    """Владелец 19.12 днём: «3д пролёт странный, сделай чтобы чехол был полного размера при переходе» — чехол целиком
    (масштаб как в обычном плане), от края до края, тень обрезана; фон рвётся в ту же сторону."""
    from tests.test_hybrid import _lib
    p = _plan(["Bold one.", "Daily carry", "Goes anywhere", "Gift ready", "Get yours."])
    p.shots = [{"role": "a", "color": c} for c in ("black", "cognac", "cognac", "black", "black")]
    hybrid.apply(p, {**_scene_lib(), **_lib("black")}, BRAND)
    s = p.props["sweeps"][0]
    S, k = s["scale"], s["clip"]
    assert 0.9 <= S <= 1.3                                                # чехол целиком, не наезд
    assert hybrid.CASE_HALF_H * S * 2 < 1920 * 0.5                        # по высоте — меньше половины кадра
    assert s["x0"] - hybrid.CASE_HALF_W * S >= 540                        # начало и конец — за краем кадра
    c0, c1 = s["crop"]
    assert c0 < s["cy"] - hybrid.CASE_HALF_H / 1920 and c1 < s["cy"] + hybrid.CASE_HALF_H / 1920 + 0.05
    clips = p.props["clips"]
    assert clips[k]["transitionIn"]["type"] == "whip_blur" == clips[k - 1]["transitionOut"]["type"]
    assert clips[k]["transitionIn"]["dir"] == s["dir"] == clips[k - 1]["transitionOut"]["dir"]


def test_refine_never_moves_into_giant_closeup(monkeypatch):
    """19.12 предпросмотр: в отрезке чехла не видно, сдвиг увёл план туда, где чехол на весь кадр и тиснение
    PLAIRE крупно («слишком сильный зум», 16.12). Такие кадры для сдвига не засчитываются."""
    import types
    from planner import visible
    # 0–2.5 с — чехла нет; 2.5–6 с — чехол виден, но шире 80 % кадра
    tr = [(round(0.125 + i * 0.25, 3), 0.125 + i * 0.25 >= 2.5, 5.0, 5.0, 1.0, 0.125 + i * 0.25 >= 2.5)
          for i in range(24)]
    monkeypatch.setattr(visible, "track", lambda *a, **k: tr)
    sg = types.SimpleNamespace(locked=False, reverse=False, shot_start=0.0, shot_end=6.0, shot_id="f#1",
                               src_start=0.5, src_dur=1.5, hdr=False, bbox=None, color="black", name="a")
    r = visible.refine(sg, None)
    assert r["moved"] == 0.0 and sg.src_start == 0.5 and r["after"] < visible.MIN_SEEN


def test_big_flags_case_wider_than_frame_share():
    import numpy as np
    from planner import visible
    wide = np.full((960, 540, 3), 200, np.uint8)
    wide[200:800, 10:530] = 10
    small = np.full((960, 540, 3), 200, np.uint8)
    small[400:600, 150:390] = 10
    assert visible.big([wide, small], "black") == [True, False]


def test_mixed_xmas_beats_take_any_world_so_street_gets_in():
    """19.12 «больше уличных кадров»: в смеси миров бит после хука — любой план с чехлом крупно (уличные дубли
    в руке тоже), хук — закрытый чехол, надпись с действием — своё действие."""
    import datetime as dt
    from planner import xmas
    scs = xmas.scripts_for(dt.date(2026, 12, 19), None, [])
    assert scs
    for sc in scs:
        if not sc.get("mix"):
            continue
        needs = {b["n"]: (b["shot_need"] or {}).get("need") for b in sc["beats"]}
        assert needs[1] == "hero_closed"
        plain = [b for b in sc["beats"][1:] if b["role"] in ("a_fact_single", "cta")
                 and not (b["shot_need"] or {}).get("color")]
        assert plain and all(b["shot_need"]["need"] == "any" for b in plain)


def test_yesterdays_takes_go_back_when_fresh_ones_exist():
    """Владелец 19.12: «ролик очень сильно похож на прошлый» — предпросмотры 19.12 и 20.12 из тех же 5 дублей.
    Дубль вчерашнего ролика (даже сильнее по рейтингу и уличный) уступает свежему."""
    import random
    from agents import caster
    from tests.test_run_unique import HOOK, _ctx, _mk

    def b(n, k):
        return {"n": n, "beats": [k, k + 1], "role": "a_fact_single", "shot_need": {"need": "any"}}
    shots = [_mk("h#1", "H.MOV", hero=9), _mk("old#1", "OLD.MOV", hero=9),
             _mk("st#1", "ST.MP4", world="street_hands", hero=9), _mk("new#1", "NEW.MOV", hero=6),
             _mk("new2#1", "NEW2.MOV", world="gloves", hero=6)]
    script = {"beats": [HOOK, b(2, 3), b(3, 5)], "reuse_shots": True, "mix": True}
    for seed in range(8):
        ctx = _ctx(rng=random.Random(seed), recent_shots={"old#1", "st#1"}, recent_files={"OLD.MOV", "ST.MP4"})
        r = caster.cast(script, shots, ctx, 0.5, ["black"])
        files = [c["shot"]["file"]["name"] for c in r["chosen"]][1:]
        assert r["ok"] and set(files) == {"NEW.MOV", "NEW2.MOV"}, files


def test_sweep_cut_and_scene_side_change_with_script():
    """Пролёт не стоит каждый день на одной склейке: среди равных склеек — по кругу от id сценария."""
    from tests.test_hybrid import _lib
    seen = set()
    for sid in ("2026-12-19_x19a_mix_black", "2026-12-20_x20a_mix_cognac", "2026-12-21_x21a_mix_black",
                "2026-12-22_x22a_mix_cognac"):
        p = _plan(["Bold one.", "Daily carry", "Goes anywhere", "Gift ready", "Get yours.", "Hold it."])
        p.script = {"id": sid}
        p.shots = [{"role": "a", "color": "black"} for _ in range(6)]
        hybrid.apply(p, {**_scene_lib(), **_lib("black")}, BRAND)
        sw = p.props.get("sweeps") or []
        seen.add((sw[0]["clip"] if sw else None,
                  next((i for i, c in enumerate(p.props["clips"]) if str(c.get("lib3d") or "").startswith("sc_")), None)))
    assert len(seen) >= 2, seen


def test_xmas_check_script_accepts_short_captions_for_every_day():
    """Сухая проверка праздника сверяет подпись TikTok с тем же short_caption, что и монтаж (17.12): раньше каждый
    день давал «подпись TikTok ≠ план», и настоящая ошибка потерялась бы среди ложных."""
    import datetime as dt
    import json as _json
    from planner import xmas
    for cut, promo in [(None, True), ("2026-12-20", True), ("2026-12-22", False)]:
        cal = _json.loads(_json.dumps(xmas.DEFAULT_CALENDAR))
        cal["xmas_cutoff"] = cut
        cal["promo"]["first20"]["active"] = promo
        for k in range(15, 29):
            d = dt.date(2026, 12, k)
            for sc in xmas.scripts_for(d, None, [], cal):
                assert xmas.check_script(sc, d, cal) == [], (d, sc["plan_id"])


def test_every_holiday_script_validates_with_hook_only_captions():
    """Владелец 21.12 «максимально коротким»: от текста сценария в описании остаётся только первая фраза.
    Праздничный сценарий без слова «condom» в первых двух надписях проходил по описанию — без этого правила 10 из
    28 роликов (x17a, x18b, x22a …) не собрались бы («в первых двух надписях нет слова»)."""
    import datetime as dt
    import json as _json
    from agents.beats import PACES
    from planner import script_video, xmas
    for cut, promo in [(None, True), ("2026-12-20", True), ("2026-12-22", False)]:
        cal = _json.loads(_json.dumps(xmas.DEFAULT_CALENDAR))
        cal["xmas_cutoff"] = cut
        cal["promo"]["first20"]["active"] = promo
        for k in range(15, 29):
            d = dt.date(2026, 12, k)
            for sc in xmas.scripts_for(d, None, [], cal):
                unit = 60.0 / PACES[sc["visual_pack"]["pace"]]
                assert script_video.validate(sc, unit) == [], (d, sc["plan_id"])
                cap = sc["captions"]["tiktok"]
                assert cap.count("#") == 3 and "\n\n#plaire #condomcase #" in cap and "plaire.eu" in cap, cap
                assert len(cap.split("\n\n")[0]) <= 60, cap                            # только хук


def test_cut_angle_warning_skips_cuts_into_3d_stage():
    """Склейка в 3D-сцену (финал / сцена гибрида): под Stage реальный план не виден — угол движения исходника
    не предупреждение (19.12: «движение на склейке 5: угол 160°» на входе в финал)."""
    from planner import motion
    props = {"clips": [{"from": 0, "durationInFrames": 60}, {"from": 60, "durationInFrames": 60},
                       {"from": 120, "durationInFrames": 60}],
             "stages": [{"from": 114, "durationInFrames": 66}], "screens": [], "durationInFrames": 180}
    _, warns = motion.qc(props, 30, 0.5, [], [{"cut": 1, "angle": 170.0}, {"cut": 2, "angle": 160.0}])
    assert any("склейке 1" in w for w in warns)
    assert not any("склейке 2" in w for w in warns)


def test_day_alternates_follow_the_chosen_script_and_its_spare():
    """Сквозная проверка 19.12: x23a и его запасной не собрались — следом другой ролик дня (x23b и его запасной),
    а не пустой день. Сами сценарии плана не меняются."""
    import datetime as dt
    import json as _json
    from planner import xmas
    cal = _json.loads(_json.dumps(xmas.DEFAULT_CALENDAR))
    cal["xmas_cutoff"] = "2026-12-20"
    d = dt.date(2026, 12, 23)
    day = xmas.scripts_for(d, None, [], cal, one_colour=True)
    pick = xmas.pick_one(day, d, cal)[0]
    chain, x = [], xmas.with_day_alternates(pick, day)
    while x:
        chain.append((x["plan_id"], bool(x.get("day_alt"))))
        x = x.get("fallback")
    assert chain[0] == (pick["plan_id"], False)
    others = {s["plan_id"] for s in day} - {pick["plan_id"]}
    assert others and all(alt for pid, alt in chain if pid in others)
    assert {pid for pid, _ in chain} == {s["plan_id"] for s in day}
    assert "fallback" not in (pick.get("fallback") or {})   # сценарии дня из scripts_for не изменены


def test_post_season_daily_falls_back_to_other_colour():
    """После праздников (29.12+) 1 ролик в день, цвет по дате. Коньячный studio3d на текущих кадрах не собирается
    («один план нужен двум битам», тень агентов 19.12) — следом ролик другого цвета, а не пустой день."""
    import datetime as dt
    from planner import daily_format, xmas
    d = dt.date(2026, 12, 30)
    day = daily_format.scripts_for(d, None, [])
    assert len(day) == 2 and len({s["color"] for s in day}) == 2
    head = xmas.with_day_alternates(day[d.toordinal() % 2], day)
    chain = []
    while head:
        chain.append((head["id"], head["color"], bool(head.get("day_alt"))))
        head = head.get("fallback")
    assert chain[0][2] is False and chain[-1][2] is True
    assert {c for _, c, _ in chain} == {"cognac", "black"}


def test_callout_needs_feature_visible_long_enough_to_read():
    # предпросмотр x20a 20.12: «Ultra-slim» показалась на 0.6 с и пропала (ребро ушло из вида) — такую не ставим
    fps, pre, dur, start = 30, 6, 81, 10
    pts = {}
    for k in range(1, 120):
        pts[str(k)] = {"face": [0.4, 0.4, True], "edge": [0.7, 0.5, start - pre + 20 <= k <= start - pre + 45]}
    e = {"points": pts}
    facts = ["Eco-leather", "Ultra-slim"]
    out = hybrid._callouts(e, ["face", "edge"], facts, "Shipping across the EU", start, pre, dur, fps, post=pre)
    assert [c["label"] for c in out] == ["Eco-leather"]
    # ребро видно до конца сцены — подпись есть
    for k in range(1, 120):
        pts[str(k)]["edge"][2] = k >= start - pre + 20
    out = hybrid._callouts(e, ["face", "edge"], facts, "Shipping across the EU", start, pre, dur, fps, post=pre)
    assert [c["label"] for c in out] == ["Eco-leather", "Ultra-slim"]
    assert all(c["at"] + round(hybrid.CALLOUT_READ_S * fps) <= dur - pre for c in out)


def test_render_crash_retries_slot_without_threejs_model():
    # предпросмотр 30.12: рендер упал на 3D-пролёте Three.js — весь запуск кончался ошибкой (день без ролика).
    # Вызов produce в цикле попыток — под try, и обработчик снимает 3D-модель (ctx.models = {}) и идёт дальше
    import ast
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "scripts" / "make_videos.py").read_text()
    guarded = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Try):
            calls = {getattr(n.func, "id", None) for b in node.body for n in ast.walk(b) if isinstance(n, ast.Call)}
            if "produce" in calls:
                h = ast.unparse(node.handlers[0]) if node.handlers else ""
                guarded.append("ctx.models = {}" in h and "continue" in h)
    assert guarded and all(guarded)


def test_format_colours_only_from_daily_prefix():
    # предпросмотр 30.12 («xmas:2026-12-30») отфильтровал сценарии по «цвету» 2026-12-30 и ушёл в шаблоны p_*
    from scripts import make_videos as mv
    assert mv.format_colours("daily:black") == ["black"]
    assert mv.format_colours("daily:black,cognac") == ["black", "cognac"]
    assert mv.format_colours("xmas:2026-12-30") == []
    assert mv.format_colours("xmas:2026-12-21:x21a") == []
    assert mv.format_colours(None) == [] and mv.format_colours("daily") == []


def test_studio_daily_script_falls_back_to_same_colour_other_world(monkeypatch):
    # предпросмотр 30.12: коньячная студия не встаёт («один план нужен двум битам») — сначала коньяк в другом мире,
    # потом (with_day_alternates) другой цвет; запасной в другом мире не тянет за собой студию второй раз
    import datetime as dt
    from planner import daily_format
    monkeypatch.setattr(daily_format, "worlds_for",
                        lambda colour, shots: [("studio_paper", "open_inside"), ("gloves", "open_inside")])
    monkeypatch.setattr(daily_format, "last_world_use", lambda shots, history: {})
    d = dt.date(2026, 12, 30)
    studio = [sc for sc in daily_format.scripts_for(d, [], []) if sc["world"] == "studio_paper"]
    assert studio
    for sc in studio:
        fb = sc.get("fallback")
        assert fb and fb["color"] == sc["color"] and fb["world"] == "gloves" and fb["id"] != sc["id"]
        assert not fb.get("fallback")


def test_hybrid_finale_never_covers_the_reveal_beat():
    # предпросмотр 30.12 (формат дня после праздников): сцена финала легла на открытый чехол, «Holds 2.» стояла
    # на закрытом. Последний бит — раскрытие (open_inside, потом луп) — остаётся реальным кадром
    from tests.test_hybrid import _lib
    p = _plan(["Your condoms deserve better.", "Midnight Black eco-leather.", "Holds 2."], color="black", loop=True)
    p.script = {"id": "2026-12-30_studio3d_black",
                "beats": [{"role": "a_introducing_open"}, {"role": "a_fact_single"}, {"role": "open_inside"},
                          {"role": "a_hard_stop_loop"}]}
    notes = hybrid.apply(p, _lib("black"), BRAND)
    assert not any(st["kind"] == "end" for st in p.props.get("stages", []))
    assert any("раскрытие чехла" in n for n in notes)
    # праздничный сценарий с CTA в конце — финал на месте
    p2 = _plan(["Bold one.", "Daily carry", "Hidden magnet", "Get yours."])
    p2.script = {"id": "x22a", "beats": [{"role": "a_introducing_open"}, {"role": "a_detail_light_line"},
                                         {"role": "open_inside"}, {"role": "cta"}]}
    hybrid.apply(p2, _lib(), BRAND)
    assert any(st["kind"] == "end" for st in p2.props["stages"])


def test_closed_case_inserts_stay_off_reveal_beats():
    # предпросмотры 24.12 и 28.12: тёмная вставка (закрытый чехол) легла на бит open_inside — «Room for two» на
    # закрытом чехле, открытого чехла в ролике нет. Бит раскрытия — в середине ролика, куда вставка идёт первой
    from tests.test_hybrid import _lib
    texts = ["Hook", "A condom case", "Room for two", "Free EU shipping", "Gift-ready", "plaire.eu"]
    for at in (2, 3):
        roles = ["a_introducing_open", "a_detail_light_line", "a_fact_single", "a_fact_single", "a_fact_single", "cta"]
        roles[at] = "open_inside"
        for sid in ("x28a", "x24a", "x22b", "x26a"):
            for avoid in ({"scene", "feature_float"}, {"scene", "dark"}):
                p = _plan(texts)
                p.script = {"id": sid, "beats": [{"role": r} for r in roles]}
                hybrid.apply(p, _lib(), BRAND, allow_open=False, avoid_mid=avoid)
                cl = p.props["clips"]
                on = [i for i, c in enumerate(cl) if str(c.get("lib3d") or "").startswith("dark_")]
                on += [i for i, c in enumerate(cl) for st in p.props.get("stages", [])
                       if st["kind"] == "feature" and abs(st["from"] - c["from"]) < 10]
                assert on and at not in on, (at, sid, avoid, on)
