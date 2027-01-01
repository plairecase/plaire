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


def script():
    """Сценарий «вопрос → внутри → щелчок → луп» на кадрах перчаток (музыка, щелчок магнита — SFX)."""
    return {"id": "t1", "type": "problem_solution", "purpose": "organic", "structure": "problem_hook → reveal_inside → proof → loop",
            "world": "gloves", "color": "black", "hook": {"text": ["Why not a wallet?"], "mechanic": "objection"},
            "beats": [
                {"n": 1, "beats": [1, 3], "role": "problem_hook", "shot_need": {"need": "unwrap"},
                 "on_screen": "Why not a wallet?"},
                {"n": 2, "beats": [4, 6], "role": "reveal_inside", "shot_need": {"need": "open_inside"},
                 "on_screen": "A condom case."},
                {"n": 3, "beats": [7, 10], "role": "close_click", "shot_need": {"need": "close_click"},
                 "on_screen": "Hidden magnet."},
                {"n": 4, "beats": [11, 13], "role": "answer", "shot_need": {"need": "close_click"}, "on_screen": ""},
                {"n": 5, "beats": [14, 16], "role": "loop", "match_to": 1}],
            "audio": {"mode": "music"},
            "visual_pack": {"layout": "L4", "text_anim": "words", "transition_3d": None, "pace": "medium"},
            "captions": {"tiktok": "x #condomcase #plaire #walletcheck"}}


TRACK = Track("x", "x", 100.0, 0.0, [round(i * 0.6, 3) for i in range(40)])


def test_script_builds_on_beat_grid_with_loop():
    p = script_video.build(ctx(), script(), TRACK)
    assert abs(p.duration_s - 9.6) < 0.05                               # 16 долей × 0.6 с
    sc = p.props["screens"]
    assert sc[0]["from"] == 0 and not sc[0]["animateIn"]               # хук целиком с кадра 0
    assert sc[-1]["holdEnd"] and sc[-1]["text"] == sc[0]["text"]       # луп → тот же хук
    assert p.segments[-1].shot_id.endswith("#loop") and not p.segments[-1].reverse
    assert all(p.checks[k] for k in ("world_consistency", "reading_time_ok", "cuts_on_beats"))
    assert not hasattr(p, "src_audio")                                  # живой звук исходника не берём
    assert [c["t"] for c in p.sfx if c["kind"] == "magnet"] == [4.92]   # магнит — только на закрытии (04.12)


def test_text_too_long_for_beat_is_rejected():
    s = script()
    s["beats"][1]["on_screen"] = "This sentence has far too many words here"
    with pytest.raises(script_video.ScriptError, match="слов на экране|читается"):
        script_video.build(ctx(), s, TRACK)


def test_missing_footage_is_infeasible():
    s = script()
    s["beats"][1]["shot_need"]["need"] = "open_shows_2"                 # «видно 2 шт.» — такого кадра нет
    with pytest.raises(script_video.ScriptError, match="нет кадр"):
        script_video.build(ctx(), s, TRACK)


def test_only_allowed_types_series_paces_and_audio():
    # обновление 01: 3 типа, серии walletcheck / packing_order_n, темп slow/medium/fast, звук music / sfx_only
    for patch in ({"type": "old_type"}, {"audio": {"mode": "source"}}, {"series": "click_series"},
                  {"audio": {"mode": "music", "use_source_audio_on": ["close_click"]}},
                  {"visual_pack": {"layout": "L3", "text_anim": "none", "pace": "very_slow"}}):
        with pytest.raises(script_video.ScriptError, match="не из|лишние поля"):
            script_video.build(ctx(), {**script(), **patch}, TRACK)


def test_product_must_be_named_in_first_two_screens():
    s = script()
    assert not any("за продукт" in e for e in script_video.validate(s, 0.6))
    s["beats"][1]["on_screen"] = "Slides right in."                          # «Why not a wallet?» + «Slides right in.»
    assert any("за продукт" in e for e in script_video.validate(s, 0.6))       # — непонятно, что это (владелец 04.12)


def test_manual_scripts_pass_whitelists():
    from agents.beats import unknown
    for s in json.loads((ROOT / "agents/scripts/stage2_manual.json").read_text())["scripts"]:
        assert not unknown(s), s["id"]


def test_loop_repeats_first_clip_framing():
    # луп повторяет кадрирование кадра 0: сдвиг под текст и поле над ним (иначе сверху чёрная полоса)
    sh = [dict(s) for s in SHOTS]
    sh[0] = shot("a", 9.5, 4.75, action="reveal", end_state="open", case_bbox=[0.25, 0.12, 0.75, 0.6], world="studio_paper")
    sh = [shot(s["file"]["id"], s["shot"]["start"], s["shot"]["dur"], **{**s["shot"]["vision"], "world": "studio_paper"})
          if i else s for i, s in enumerate(sh)]
    sc = {**script(), "world": "studio_paper"}
    p = script_video.build(Ctx(sh, [], random.Random(1), 30, 6), sc, TRACK)
    c0, cl = p.props["clips"][0], p.props["clips"][-1]
    assert cl["role"] == "loop"
    assert c0.get("offsetY"), "кадр 0 должен сдвигаться под текст в этом тесте"
    for k in ("offsetY", "fill"):
        assert cl.get(k) == c0.get(k), k


def test_edge_bands_detects_black_strip(tmp_path):
    """Проба 27.12: полоса в 12 точек под концовкой прошла мимо проверки — та смотрела кадр раз в полсекунды и только широкие полосы."""
    import cv2
    import numpy as np
    from scripts.make_videos import edge_bands

    def write(name, side=None, px=0, at=range(30), shade=False):
        vw = cv2.VideoWriter(str(tmp_path / name), cv2.VideoWriter_fourcc(*"mp4v"), 30, (216, 384))
        for k in range(30):
            f = np.full((384, 216, 3), 200, np.uint8)
            if shade:                                                           # тень и чёрная кожа у края — не полоса
                f[:] = np.clip(np.arange(384) * 2, 0, 200).astype(np.uint8)[:, None, None]
                f[300:, 40:] = 6
            v = {"верх": f, "низ": f[::-1], "лево": f.transpose(1, 0, 2), "право": f.transpose(1, 0, 2)[::-1]}.get(side)
            if v is not None and k in at:
                v[:px] = 0
            vw.write(f)
        vw.release()
        return tmp_path / name
    assert edge_bands(write("ok.mp4")) == [] and edge_bands(write("shade.mp4", shade=True)) == []
    assert edge_bands(write("bad.mp4", "верх", 56)) and edge_bands(write("low.mp4", "низ", 4, range(7, 12))) == ["чёрная полоса у края кадра на 0.2, 0.3, 0.4 с"]
    assert edge_bands(write("left.mp4", "лево", 3)) and edge_bands(write("right.mp4", "право", 3))
    assert edge_bands(tmp_path / "bad.mp4", 30, [(0, 1)]) == []                 # тёмная 3D-вставка: чёрное поле задумано


def test_motion_presets_hook_and_beats():
    from planner import motion
    for style in ("apple", "native"):
        s_ = script()
        s_["visual_pack"] = {**s_["visual_pack"], "motion_style": style}
        p = script_video.build(ctx(), s_, TRACK, motion_on=True)
        sc = p.props["screens"]
        assert p.motion_style == style
        if style == "native":
            assert set(p.text_motion) <= motion.NATIVE_OK, p.text_motion
        m0 = sc[0]["motion"]
        assert m0["enter"]["preset"] == "settle"                         # хук: только settle, виден с кадра 0
        assert sc[0]["from"] == 0 and not sc[0]["animateIn"]
        beat = 0.6 * 30
        for s in sc[1:]:
            land = s["from"] + s["motion"]["enter"]["land"]
            assert abs(land / beat - round(land / beat)) * beat <= 1, (s["text"], land)   # посадка на долю ±1 кадр
        tl = motion.timeline(sc, 30)
        assert all(a["curve"] != "linear" for a in tl)
        assert len(p.text_motion) >= 4
        assert all(a["overshoot"] <= (0.08 if a["spring"] == "magnet" else 0.03) for a in tl)
    assert motion.pick_accent("Hidden magnet. / Ultra-slim.", "slim") == 2


def test_motion_qc_passes_on_built_plan_and_catches_bad_hook():
    from planner import motion
    p = script_video.build(ctx(), script(), TRACK, motion_on=True)
    errs, _ = motion.qc(p.props, 30, p.unit, p.text_motion)
    assert errs == [], errs
    p.props["screens"][0]["motion"]["enter"]["preset"] = "blur_in"
    errs, _ = motion.qc(p.props, 30, p.unit, p.text_motion)
    assert any("хук" in e for e in errs)


def test_camera_continues_motion_across_cut():
    from planner import motion
    clips = [{"from": 0, "durationInFrames": 30, "pushIn": [1.0, 1.04]},
             {"from": 30, "durationInFrames": 30, "pushIn": [1.0, 1.0], "transitionIn": {"type": "whip", "frames": 6}}]
    flows = [{"start": (0, 0), "end": (3.0, 0.0)}, {"start": (0.0, 0.0), "end": (0, 0)}]
    checks = motion.camera(clips, flows, 30, random.Random(1))
    pan = clips[1]["camera"]["pan"]
    assert pan[2] > 0 and abs(pan[3]) < 1e-6 and pan[2] <= motion.PAN_PCT                     # в ту же сторону, ≤ 3 %
    assert clips[1]["camera"]["motionBlur"] == 6                                                # whip — с motion blur
    assert clips[1]["pushIn"][1] >= 1.06
    # кадр к концу плана крупнее сдвига — края не открываются
    assert motion.cover(pan[2], pan[3], 0) <= clips[1]["pushIn"][1]
    assert checks[0]["angle"] == 0.0


def test_camera_moves_every_real_shot_without_edges():
    from planner import motion
    clips = [{"from": i * 45, "durationInFrames": 45, "pushIn": [1.0, 1.04]} for i in range(6)]
    clips[3]["offsetY"] = 120                                                   # кадр на поле — не двигаем
    motion.camera(clips, [{} for _ in clips], 30, random.Random(3))
    moved = [c for c in clips if c["camera"].get("pan")]
    assert len(moved) == 5 and "pan" not in clips[3]["camera"]
    for c in moved:
        p = c["camera"]["pan"]
        roll = (c["camera"].get("roll") or [0, 0])[1]
        assert abs(p[2]) + abs(p[3]) >= 1.0 or abs(roll) >= 1.0                 # кадр заметно едет
        assert motion.cover(p[2], p[3], roll) <= c["pushIn"][1] + 1e-9 and c["pushIn"][1] <= 1.075 + 1e-9
    assert any(c["camera"].get("roll") for c in moved)                          # палитра: есть и поворот


def test_the_accent_word_carries_the_meaning():
    """Проба 27.12: в «Right here, two.» цветом горело «Right»."""
    from planner import motion
    for text, word in (("Park date: where / is the condom?", "condom?"), ("Right here, two.", "two."), ("Nobody will / know.", "Nobody"),
                       ("New office. Fits two.", "two."), ("Both of them.", "Both"), ("That's a plan.", "plan."), ("That’s the look.", "look."),
                       ("Now you don't.", "don't."), ("Shuts by magnet.", "magnet."), ("Not from here.", "here."),
                       ("Finally, / your own case.", "case."), ("They need a case.", "case."),
                       ("Keeps them / neat and flat.", "flat."), ("And it looks good.", "good."), ("Takes almost / no space.", "space."),
                       ("Now you do.", "Now"), ("Like this one.", "this"), ("One case.", "One"), ("That's all it takes.", "takes.")):                    # 26.12: горит вещь, а не «Finally»
        assert motion.words_of(text)[motion.pick_accent(text, None)] == word, text
    assert motion.pick_accent("", None) is None


def test_drift_of_the_camera_never_opens_the_edge():
    """Проба 27.12: дрейф монтажа сдвинул 3D-концовку, и снизу открылась чёрная полоса в 12 точек."""
    from planner import motion

    def edge(c):                                                                # сколько % кадра не хватает у края (как в ClipLayer.tsx)
        cam, n, (s0, s1), out = c.get("camera") or {}, c["durationInFrames"], c["pushIn"], 0.0
        for f in range(n + 1):
            m = motion.bezier(motion.TOKENS["ease"]["move"], f / n)
            sc = s0 + (s1 - s0) * (m if cam else f / n)
            dr, pan, roll = cam.get("drift") or [0, 0], cam.get("pan") or [0] * 4, cam.get("roll") or [0, 0]
            x, y = (dr[k] * f / 30 + pan[k + 2] * m for k in (0, 1))
            out = max(out, motion.cover(x, y, roll[1] * m) - sc)
        return out
    flows = [{"start": (0.0, 0.0), "end": e} for e in ((0.0, -3.0), (2.0, 1.0), (-1.0, 2.0), (0.4, -0.4))]
    for seed in range(6):
        clips = [{"from": 60 * i, "durationInFrames": 60, "pushIn": [1.0, 1.0]} for i in range(5)]
        clips[2].update(pushIn=[1.45, 1.0], detailPull=True)
        clips[4].update(lib3d="sc_st_toss_cognac", pack=True, cutaway=True)
        motion.camera(clips, flows, 30, random.Random(seed))
        assert all(edge(c) < 1e-3 for c in clips), [round(edge(c), 4) for c in clips]
        assert clips[4]["pushIn"] == [1.0, 1.0] and not clips[4].get("camera")  # у 3D-сцены своя камера: кадр ровно по экрану


def test_drift_leaves_a_frame_moved_under_the_caption_covered():
    """Проба 24.12: кадр крупнее на 6–12 % и опущен под надпись почти до своего верхнего края — дрейф вниз открыл сверху
    чёрные 3–5 точек на 0.6 с. Вбок такой кадр ехать может, а кадр на поле (fill) — куда угодно."""
    from planner import motion

    def gap(c):                                                                 # на сколько точек открыт край (как в ClipLayer.tsx)
        n, (s0, s1), out = c["durationInFrames"], c["pushIn"], 0.0
        dx, dy = (c["camera"].get("drift") or [0.0, 0.0])
        for f in range(n + 1):
            sc = s0 + (s1 - s0) * motion.bezier(motion.TOKENS["ease"]["move"], f / n)
            out = max(out, abs(c["offsetY"] + dy * 19.2 * f / 30) - 960 * (sc - 1), abs(dx) * 10.8 * f / 30 - 540 * (sc - 1))
        return out
    sideways = 0
    for seed in range(8):
        for k in (1.06, 1.09, 1.12):
            for end in ((0.0, 3.0), (2.0, 2.0), (-1.0, -2.0), (1.0, 0.2)):
                clips = [{"from": 66 * i, "durationInFrames": 66, "pushIn": [k, k], "offsetY": round((k - 1) * 960 * 0.96), "roomFor": "text",
                          **({"level": True} if i == 1 else {})} for i in range(3)]
                motion.camera(clips, [{"start": (0.0, 0.0), "end": end}] * 3, 30, random.Random(seed))
                assert all(gap(c) < 0.5 for c in clips), (k, end, [round(gap(c), 1) for c in clips])
                assert (clips[1]["camera"].get("drift") or [0, 0])[1] == 0      # надпись у самого чехла: вверх-вниз кадр не едет
                sideways += bool((clips[1]["camera"].get("drift") or [0])[0])
    assert sideways
    field = {"from": 0, "durationInFrames": 60, "pushIn": [1.0, 1.0], "offsetY": 120, "fill": True}
    assert motion.holds(field, (0.0, 1.0), 30) and not motion.holds({**field, "fill": False}, (0.0, 1.0), 30)


def test_apple_beats_3d_detail_pull_and_hard_stop():
    s = script()
    s["beats"] = [s["beats"][0],
                  {"n": 2, "beats": [4, 7], "role": "a_hero_show_footage", "shot_need": {"need": "open_inside"},
                   "on_screen": "A condom case."},
                  {"n": 3, "beats": [8, 10], "role": "close_click", "shot_need": {"need": "close_click"}},
                  {"n": 4, "beats": [11, 15], "role": "a_hero_show_3d", "shot_need": {"need": "close_click"},
                   "on_screen": "Hidden magnet."},
                  {"n": 5, "beats": [16, 16], "role": "a_hard_stop_loop", "match_to": 1}]
    s["visual_pack"] = {**s["visual_pack"], "motion_style": "apple"}
    c = ctx()
    c.models = {"black": "models/black.glb"}
    p = script_video.build(c, s, TRACK, motion_on=True)
    clips = p.props["clips"]
    assert clips[1]["detailPull"] and clips[1]["pushIn"] == [1.45, 1.0]          # деталь → целый чехол
    assert any(l["type"] == "hero_reveal" for l in p.props["threeD"])            # 3D hero reveal поверх бита
    l3 = next(l for l in p.props["threeD"] if l["type"] == "hero_reveal")
    s3 = next(x for x in p.props["screens"] if x["from"] == l3["from"])
    assert s3["motion"]["enter"]["land"] >= 0.43 * l3["durationInFrames"]       # надпись — после отъезда от макро
    assert s3["color"] == "ink" and p.three["segment"] == ["hero_reveal"]
    assert not any("enterAfter" in x for x in p.props["screens"])
    t0, t1 = p.duck[0]
    assert abs(t1 - t0 - 0.3) < 1e-6 and not [x for x in p.sfx if t0 - 0.1 <= x["t"] <= t1]   # тишина SFX
    p0 = script_video.build(ctx(), s, TRACK, motion_on=False)                    # без флага — как раньше
    assert not p0.props["threeD"] and "detailPull" not in p0.props["clips"][1]
    c2 = ctx()                                                                   # 3D только в переходах (config)
    c2.models, c2.trans3d_only = {"black": "models/black.glb"}, True
    p2 = script_video.build(c2, s, TRACK, motion_on=True)
    assert not p2.props["threeD"] and any("только в переходах" in n for n in p2.notes)


def test_readability_two_lines_not_word_count():
    # обновление 01 §2: не «≤ 6 слов», а ≤ 2 строк при размере раскладки
    from agents.beats import screen_lines
    assert screen_lines("Hidden magnetic closure. / Eco-leather.", "L1") == 3
    assert screen_lines("Hidden magnetic closure. / Eco-leather.", "L3") == 2
    s = script()
    s["beats"][2]["beats"], s["beats"][3]["beats"] = [7, 12], [13, 13]
    s["beats"][3]["role"] = "answer"
    s["beats"][2]["on_screen"] = "Hidden magnetic closure. / Eco-leather."
    s["beats"][2]["layout"] = "L1"
    errs = script_video.validate(s, 0.6)
    assert any("строки на экране" in e for e in errs), errs
    s["beats"][2]["layout"] = "L3"
    assert not any("строки на экране" in e for e in script_video.validate(s, 0.6))


def test_fast_tempo_short_screens_keep_accent():
    # 152 BPM: доля 11.8 кадра, надпись 1.6 с — вход сжимается до 1 доли, акцент помещается (§7: без акцента ≤ 1.5 с)
    from planner import motion
    unit = 60 / 152
    for seed in range(10):
        sc = [{"from": 47 * k, "durationInFrames": 47, "text": t, "role": r}
              for k, (t, r) in enumerate([("Black. Slim. / Yours.", "hook"), ("Hidden magnetic closure.", "answer"),
                                          ("Ultra-slim. / Eco-leather.", "answer"), ("Black. Slim. / Yours.", "loop")])]
        motion.assign(sc, "apple", unit, 30, random.Random(seed))
        assert all(s["motion"]["accent"] for s in sc[1:3]), [s["motion"] for s in sc]


def test_daily_studio3d_format_two_distinct_valid_scripts():
    """Закреплённый формат (владелец 04.12): 2 сценария в день, продукт назван в хуке, 3D-переход поворот/ребро,
    пакеты отличаются ≥ 3 полями, подписи проходят проверку, по дням тексты меняются."""
    import datetime as dt
    from agents.beats import LOOP_ALIASES
    from planner import daily_format
    from planner.worlds import DAILY3D
    from qc import text_check
    seen = set()
    for k in range(7):
        sc = daily_format.scripts_for(dt.date(2026, 12, 5) + dt.timedelta(k))
        assert [s["color"] for s in sc] == ["cognac", "black"]
        a, b = (s["visual_pack"] for s in sc)
        assert sum(a.get(x) != b.get(x) for x in set(a) | set(b)) >= 3
        assert a["transition_3d"] != b["transition_3d"]                   # у двух роликов дня разные 3D-переходы
        assert {a["transition_3d"], b["transition_3d"]} <= set(DAILY3D)
        for s in sc:
            s2 = {**s, "beats": [({**x, "role": "loop", **LOOP_ALIASES[x["role"]]} if x["role"] in LOOP_ALIASES else x)
                                 for x in s["beats"]]}
            assert script_video.validate(s2, 0.55) == []
            screens = [x["on_screen"] for x in s["beats"] if x.get("on_screen")]
            for pl in ("tiktok", "instagram"):
                assert [e for e in text_check.check_caption(s["captions"][pl], pl, screens)
                        if not e.startswith("эмодзи")] == []
            seen.add(s["beats"][0]["on_screen"])
    assert len(seen) >= 6                                   # хуки по кругу, не один и тот же



def test_energy_smooth_push_no_jumps_and_zoom_cuts_with_sfx():
    """06.12: «слишком дёрганное» — без скачков и толчков: плавный наезд за план, луп и кадр 0 как были;
    склейки — радиальный смаз (zoom_blur / zoom_spin) с «вжухом» до склейки и мягким ударом на ней."""
    p = script_video.build(ctx(), script(), TRACK)
    clips = p.props["clips"]
    assert not any("jump" in c or "bounce" in c for c in clips)
    assert clips[-1]["role"] == "loop" and clips[-1]["pushIn"][0] == clips[0]["pushIn"][0]
    assert all(c["pushIn"][1] > c["pushIn"][0] for c in clips[:-1] if not c.get("detailPull"))
    zt = {c["transitionIn"]["type"] for c in clips[1:-1]}
    # 17.12 вечер: склейки чередуются — наезд сквозь склейку (один стиль на ролик) ↔ рывок вбок
    assert zt <= {"zoom_blur", "zoom_spin", "whip_blur"} and len(zt - {"whip_blur"}) == 1
    if len(clips) > 3:
        assert "whip_blur" in zt
    # 16.12 «SFX перегружен»: «вжух» на каждой склейке-наезде (обязательный — на каждой второй), удар — один
    for k, c in enumerate(clips[1:-1]):
        t = c["from"] / 30
        assert any(x["kind"] == "whoosh" and bool(x.get("force")) == (k % 2 == 0) and abs(x["t"] - (t - 0.2)) < 0.02
                   for x in p.sfx)
    hits = [x for x in p.sfx if x["kind"] == "hit"]
    assert len(hits) == 1 and hits[0]["force"] and abs(hits[0]["t"] - clips[1]["from"] / 30) < 0.02
    kinds = {script_video.build(ctx(), {**script(), "id": i}, TRACK).props["clips"][1]["transitionIn"]["type"]
             for i in ("t1", "t2", "t3", "t4")}
    assert kinds == {"zoom_blur", "zoom_spin"}                            # оба стиля, по id — без случайности
    sc2 = {**script(), "visual_pack": {**script()["visual_pack"], "energy": False}}
    assert script_video.build(ctx(), sc2, TRACK).props["clips"][0]["pushIn"] == [1.0, 1.04]


def test_energy_push_keeps_case_off_text():
    """Крупный чехол под хуком — наезд не заводит его на надпись (меньше или без наезда)."""
    sc = [{"from": 0, "durationInFrames": 72, "text": "Your wallet crushes condoms.", "top": 300, "layout": "L1"}]
    big = [{"from": 0, "durationInFrames": 72, "role": "a", "pushIn": [1.0, 1.0]}]
    script_video.energize(big, [], 0.6, 30, sc, [(504 / 1920, 1519 / 1920)])
    assert big[0]["pushIn"] == [1.0, 1.0]
    small = [{"from": 0, "durationInFrames": 72, "role": "a", "pushIn": [1.0, 1.04]}]
    script_video.energize(small, [], 0.6, 30, sc, [(760 / 1920, 1250 / 1920)])
    e = small[0]["pushIn"][1]
    assert 1.0 < e <= 1.04 and 960 + (760 - 960) * e >= 530 - 1


def test_text_after_3d_lands_with_case():
    """Монтажная правка 06.12: надпись после 3D-перехода садится на первую долю после приземления чехла
    (не через 0.6 с), не налезая на прошлую надпись; удар лупа — только на долю или без акцента."""
    from planner import motion
    for seed in range(6):
        sc = [{"from": 0, "durationInFrames": 47, "text": "Condoms, carried right.", "role": "hook"},
              {"from": 70, "durationInFrames": 47, "text": "Ultra-slim eco-leather.", "role": "a", "landOn": 69},
              {"from": 117, "durationInFrames": 88, "text": "Holds 2.", "role": "b"}]
        motion.assign(sc, "apple", 60 / 123, 30, random.Random(seed))
        m = sc[1]["motion"]
        la, bt = sc[1]["from"] + m["enter"]["land"], 60 / 123 * 30
        assert 69 <= la <= 69 + 5 and abs(la - round(la / bt) * bt) <= 1, (sc[1]["from"], m["enter"])   # с чехлом, на долю
        assert sc[1]["from"] >= 47 and sc[1]["from"] + sc[1]["durationInFrames"] == 117
        assert "landOn" not in sc[1]

    for seed in range(6):
        sc = [{"from": 0, "durationInFrames": 47, "text": "A home for your condoms.", "role": "hook"},
              {"from": 47, "durationInFrames": 57, "text": "Holds 2.", "role": "b"},
              {"from": 104, "durationInFrames": 57, "text": "A home for your condoms.", "role": "loop",
               "holdEnd": True}]
        motion.assign(sc, "apple", 60 / 126, 30, random.Random(seed))
        a = sc[2]["motion"]["accent"]
        bt = 60 / 126 * 30
        if a:
            al = sc[2]["from"] + a["land"]
            assert a["preset"] == "scale_punch" and abs(al - round(al / bt) * bt) <= 1


def test_second_video_of_day_uses_different_text_presets():
    """§3.1 (06.12 «исправь все ошибки»): у второго ролика дня ≥ 3 пресета текста, которых нет у первого."""
    for seed in range(5):
        c1 = Ctx(SHOTS, [], random.Random(seed), 30, 6)
        sc_ = {**script(), "visual_pack": {**script()["visual_pack"], "motion_style": "apple"}}
        a = script_video.build(c1, sc_, TRACK, motion_on=True)
        c2 = Ctx(SHOTS, [], random.Random(seed), 30, 6)
        c2.avoid_motion = set(a.text_motion)
        b = script_video.build(c2, {**sc_, "id": "t2"}, TRACK, motion_on=True)
        assert len(set(a.text_motion) ^ set(b.text_motion)) >= 3, (a.text_motion, b.text_motion)


def test_daily_format_rejects_slow_track_and_underline_is_not_a_line():
    """06.12: формат дня ≤ 9 с — на медленном треке (10+ с, вялые планы) — другой трек; подчёркивание акцента
    в проверке HyperFrames не считается строкой."""
    import datetime as dt
    from agents.beats import LOOP_ALIASES
    from planner import daily_format
    s = daily_format.scripts_for(dt.date(2026, 12, 9))[0]
    s2 = {**s, "beats": [({**x, "role": "loop", **LOOP_ALIASES[x["role"]]} if x["role"] in LOOP_ALIASES else x)
                         for x in s["beats"]]}
    assert script_video.validate(s2, 0.5) == []
    assert any("медленный трек" in e for e in script_video.validate(s2, 0.66))
    assert not any("медленный трек" in e for e in script_video.validate({**s2, "max_s": None}, 0.66))


def test_sfx_pick_cap_one_hit_no_repeats():
    """16.12: один удар, файлы в ролике не повторяются; 17.12 (вечер): «мало SFX» — до 1 звука на секунду ролика."""
    import random
    from audio import mix
    lib = {"whoosh": ["a whoosh.wav", "b swoosh.wav", "c sweep.wav", "d air.wav", "e swish.wav"], "hit": ["end hit.wav", "808 hit.wav"],
           "pop": ["pop.wav"], "click": ["tap.wav"]}
    cues = []
    for k in range(5):
        cues += [{"t": 2.0 * k + 1.8, "kind": "whoosh", "force": k % 2 == 0},
                 {"t": 2.0 * k + 2.0, "kind": "hit", "force": True}]
    cues += [{"t": 0.3, "kind": "pop"}, {"t": 5.1, "kind": "tick"}]
    out = [c for c in mix.pick(lib, cues, random.Random(1), duration=11.5, recent={"end hit.wav"}) if not c.get("layer")]
    assert 7 <= len(out) <= 11
    assert sum(1 for c in out if c["kind"] == "hit") == 1
    assert [c for c in out if c["kind"] == "hit"][0]["file"] == "808 hit.wav"
    files = [c["file"] for c in out]
    assert len(files) == len(set(files))


def test_sfx_forced_respect_gap_but_keep_3d_layers():
    import random
    from audio import mix
    lib = {"whoosh": [f"w{i}.wav" for i in range(8)], "hit": ["end hit.wav"], "magnet": ["m.wav"]}
    cues = [{"t": t, "kind": "whoosh", "force": True} for t in (2.5, 3.0, 3.8, 4.2, 6.0, 6.9)]
    cues += [{"t": 8.0, "kind": "whoosh", "force": True, "t3d": True},
             {"t": 8.4, "kind": "whoosh", "force": True, "t3d": True},
             {"t": 8.8, "kind": "magnet", "force": True, "t3d": True}]
    out = mix.pick(lib, cues, random.Random(0), duration=14.0)
    plain = sorted(c["t"] for c in out if not c.get("t3d"))
    assert all(b - a >= mix.FORCED_GAP for a, b in zip(plain, plain[1:]))
    assert sum(1 for c in out if c.get("t3d")) == 3            # переход звучит целиком


def test_sfx_every_cut_mostly_whoosh_sometimes_other():
    """Владелец 17.12: «больше SFX при переходах — именно вжух больше всего, но иногда чередуй с чем-то»."""
    import random
    from audio import mix, sfx_plan
    fps, beat = 30, 45
    clips = [{"from": i * beat, "durationInFrames": beat} for i in range(8)]
    props = {"clips": clips, "flashes": [{"at": 3 * beat, "up": 2, "down": 6},
                                         {"at": 4 * beat, "up": 2, "down": 5, "peak": 0.7}], "screens": []}
    cues = [{"t": round(2 * beat / fps - 0.2, 2), "kind": "whoosh", "gain_db": -8, "zcut": True, "force": False},
            {"t": round(2 * beat / fps, 2), "kind": "hit", "force": True},
            {"t": round(5 * beat / fps + 0.6, 2), "kind": "magnet", "force": True}]
    cues = sfx_plan.transitions(props, cues, fps)
    cuts = {c["cut"] for c in cues if c.get("cut") is not None}
    assert cuts == {c["from"] for c in clips[1:]}                    # звук на каждой склейке
    lib = {"whoosh": ["soft whoosh 1.wav", "soft whoosh 2.wav", "swoosh 1.wav", "swoosh 2.wav", "harsh whoosh 1.wav",
                      "harsh whoosh 2.wav", "air.wav", "box slide 1.wav"],
           "shutter": ["shutter 1.wav", "shutter 2.wav"], "flicker": ["flash flicker.wav"], "hit": ["hit 808.wav"],
           "click": ["click.wav"]}
    out = mix.pick(lib, cues, random.Random(0), duration=len(clips) * beat / fps)
    by_cut = {}
    for c in out:
        if c.get("cut") is not None:
            by_cut.setdefault(c["cut"], []).append(c["kind"])
    assert set(by_cut) == {c["from"] for c in clips[1:]}             # ни одна склейка не выпала из-за лимита
    main = [ks[0] if "whoosh" not in ks else "whoosh" for ks in by_cut.values()]
    assert main.count("whoosh") >= len(main) / 2 + 1                 # «вжух» — больше всего
    assert {"flicker", "shutter"} & set(main)                        # и иногда другое
    assert by_cut[3 * beat] == ["flicker"]                           # вход во вспышку — «флеш»
    assert sorted(by_cut[2 * beat]) == ["hit", "whoosh"]             # наезд: разгон + удар вместе
    files = [c["file"] for c in out if c["kind"] == "whoosh"]
    assert len(files) == len(set(files))                             # «вжухи» разные
    assert any(c["kind"] == "magnet" for c in out)


def test_transition_skips_case_filling_frame_b():
    from planner import worlds
    shot = lambda bb: {"shot": {"id": "x", "vision": {"case_bbox": bb}}, "file": {"probe": {"width": 1080, "height": 1920}}}
    w, cx, h = worlds._fit3d(shot([0.0, 0.2, 1.0, 0.65]))
    assert w > 0.85 and h > 0.62                              # 17.12: чехол на весь кадр — посадка 3D не сядет
    w, cx, h = worlds._fit3d(shot([0.35, 0.4, 0.3, 0.3]))
    assert 0.18 <= cx <= 0.82 and h <= 0.62


def test_hook_opens_with_camera_reveal_unless_loop():
    """Владелец 17.12: хук — реальный кадр без 3D, и он не стоит: первые кадры — отъезд камеры 112 % → 100 %
    и мягкий «вжух». В ролике с лупом — без отъезда: шов конец → кадр 0 прыгал бы по масштабу."""
    from audio import sfx_plan
    s = script()
    s["beats"] = s["beats"][:3] + [{**s["beats"][3], "beats": [11, 16]}]   # без лупа, целые такты
    p = script_video.build(ctx(), s, TRACK)
    c0 = p.props["clips"][0]
    assert c0["transitionIn"] == script_video.HOOK_REVEAL and c0["transitionIn"]["frames"] <= 12
    cues = sfx_plan.transitions(p.props, p.sfx, 30)
    first = [c for c in cues if c["t"] < 0.3]
    assert len(first) == 1 and first[0]["kind"] == "whoosh" and first[0]["force"]
    looped = script_video.build(ctx(), script(), TRACK)
    assert "transitionIn" not in looped.props["clips"][0]
    assert not [c for c in sfx_plan.transitions(looped.props, looped.sfx, 30) if c["t"] < 0.3 and c.get("cut") == 0]


def test_sfx_zoom_cuts_also_alternate():
    """Ролик дня 17.12: 5 склеек-наездов, у каждой свой «вжух» (обязательный через одну) — звучали только «вжухи».
    Чередование считает все склейки: после 3 «вжухов» подряд — затвор; удар первого наезда остаётся."""
    import random
    from audio import mix, sfx_plan
    fps, beat = 30, 60
    clips = [{"from": i * beat, "durationInFrames": beat} for i in range(6)]
    cues = []
    for k, c in enumerate(clips[1:]):
        t = c["from"] / fps
        cues.append({"t": round(t - 0.2, 2), "kind": "whoosh", "gain_db": -8, "force": k % 2 == 0, "zcut": True})
        if k == 0:
            cues.append({"t": round(t, 2), "kind": "hit", "gain_db": -15, "force": True})
    cues = sfx_plan.transitions({"clips": clips, "screens": []}, cues, fps)
    lib = {"whoosh": ["soft whoosh 1.wav", "swoosh 1.wav", "swoosh 2.wav", "harsh whoosh 1.wav", "swhoosh.wav"],
           "shutter": ["shutter 1.wav"], "hit": ["hit 808.wav"]}
    out = mix.pick(lib, cues, random.Random(0), duration=len(clips) * beat / fps)
    by_cut = {}
    for c in out:
        if c.get("cut") is not None:
            by_cut.setdefault(c["cut"], []).append(c["kind"])
    assert set(by_cut) == {c["from"] for c in clips[1:]}
    main = ["whoosh" if "whoosh" in ks else ks[0] if ks[0] != "hit" else ks[-1] for ks in
            (by_cut[c["from"]] for c in clips[1:])]
    assert main == ["whoosh", "whoosh", "whoosh", "shutter", "whoosh"], by_cut
    assert "hit" in by_cut[clips[1]["from"]]


def test_every_caption_fades_where_it_stands():
    """Владелец 23.12: «пусть он будет на одной высоте» — уход у надписи один, на своём месте, в любой раскладке."""
    from planner import motion
    for lay in ("L1", "L3"):
        for seed in range(12):
            sc = [{"from": 70 * k, "durationInFrames": 70, "text": t, "role": r, "layout": lay}
                  for k, (t, r) in enumerate([("Why not just a wallet?", "hook"), ("01 — Holds 2, flat", "answer"),
                                              ("02 — Hidden magnetic closure", "answer"), ("plaire.eu", "cta")])]
            motion.assign(sc, "apple", 60 / 100, 30, random.Random(seed))
            assert {(s["motion"].get("exit") or {}).get("preset") for s in sc} <= {"blur_out", None}


def test_beat_step_does_not_drift_by_the_end_of_the_video():
    """22.12: доли известны с точностью 0,02 с — медиана промежутков уводила склейки от удара до 0,2 с к концу ролика."""
    from planner.templates import beat_step
    for bpm in (77.0, 98.0, 110.0, 117.2, 127.3, 133.0):
        true = [k * 60 / bpm for k in range(28)]
        beats = [round(round(t / 0.02) * 0.02, 3) for t in true if t < 11]
        step = beat_step(beats)
        assert max(abs(k * step - t) for k, t in enumerate(true) if t < 11) < 0.03, bpm
        gap = [b for i, b in enumerate(beats) if i != 7]                      # нейросеть пропустила долю
        assert abs(beat_step(gap) - 60 / bpm) < 0.003
        u, got = script_video.grid_unit(beats, "medium")
        assert abs(got - bpm) < 0.6 and min(abs(60 / bpm / u - x) for x in (0.5, 1, 2)) < 0.01


def test_beat_step_keeps_the_old_way_when_the_tempo_floats():
    from planner.templates import beat_step
    b = [0.0]
    for i in range(20):
        b.append(b[-1] + (0.5 if i < 11 else 0.62))
    assert beat_step(b) == pytest.approx(0.5)
