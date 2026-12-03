"""Монтажёр по сценарию (раздел 11): сценарий + подобранные кадры → план монтажа для композиции Video.

Монтажёр ничего не выбирает случайно и не меняет тексты: биты, тексты, раскладка, анимация, 3D-переход и
режим звука приходят из сценария. Если что-то не встаёт (текст не успевают прочитать, нет кадра, ролик
не из целых тактов) — план не собирается, причина возвращается (на этапе 3 — критику).

Сетка: «бит» сценария — одна доля трека, приведённая к 0.38–0.66 с (медленный трек — восьмые, быстрый —
половинные), без музыки — темп из `pace`. Склейки ровно на долях.
"""
from __future__ import annotations

import math

from agents import caster
from agents.beats import BEATS, LAYOUTS, PACES, SFX, TEXT_ANIMS, banned, reading_s, words_per_screen
from planner.templates import Plan, bbox, brand, frames, seg
from planner.worlds import COMPAT, TRANS3D, _transition, v

DUR_S = (6.0, 15.0)


class ScriptError(ValueError):
    """Сценарий нельзя смонтировать как есть (причина — для критика / отчёта)."""


def grid_unit(beats: list | None, pace: str) -> tuple[float, float]:
    """→ (длина бита сценария, BPM трека)."""
    if beats and len(beats) > 4:
        diffs = sorted(b - a for a, b in zip(beats, beats[1:]))
        ib = diffs[len(diffs) // 2]
        u = ib
        while u > 0.66:
            u /= 2
        while u < 0.38:
            u *= 2
        return u, 60.0 / ib
    bpm = PACES.get(pace, 104)
    return 60.0 / bpm, bpm


def validate(script: dict, unit: float) -> list[str]:
    errs = banned(script)
    beats = script.get("beats") or []
    if not beats:
        return ["нет битов"]
    k = 1
    for b in beats:
        a_, b_ = b["beats"]
        if a_ != k or b_ < a_:
            errs.append(f"бит {b['n']}: доли {a_}–{b_}, ожидалось начало с {k}")
        k = b_ + 1
        if b["role"] not in BEATS:
            errs.append(f"бит {b['n']}: неизвестная роль «{b['role']}»")
        d = (b_ - a_ + 1) * unit
        txt = b.get("on_screen") or ""
        if txt and b["role"] != "loop":
            if words_per_screen(txt) > 6:
                errs.append(f"бит {b['n']}: {words_per_screen(txt)} слов на экране > 6")
            if d + 1e-6 < reading_s(txt):
                errs.append(f"бит {b['n']}: «{txt}» читается {reading_s(txt):.2f} с, а бит {d:.2f} с — сократить текст")
        if d + 1e-6 < BEATS.get(b["role"], {}).get("min_s", 0.5):
            errs.append(f"бит {b['n']} ({b['role']}) короче {BEATS[b['role']]['min_s']} с")
    n = k - 1
    if n % 4:
        errs.append(f"{n} долей — не целое число тактов")
    total = n * unit
    if not DUR_S[0] <= total <= DUR_S[1]:
        errs.append(f"длина {total:.1f} с вне {DUR_S[0]:.0f}–{DUR_S[1]:.0f} с")
    hook = " / ".join(script["hook"]["text"]) if isinstance(script["hook"]["text"], list) else script["hook"]["text"]
    if (beats[0].get("on_screen") or "") != hook:
        errs.append("текст бита 1 ≠ хук (хук целиком на кадре 0)")
    if beats[-1]["role"] == "loop" and beats[-1].get("match_to", 1) != 1:
        errs.append("луп сводится только к биту 1")
    return errs


def _place_text(sc: dict, shot: dict, clips: list[dict], clip_idx: int, world: str):
    """Текст не ложится на чехол (как в планировщике fix-03): сверху; не помещается — под чехлом;
    иначе кадр сдвигается вниз."""
    layout = sc.get("layout", "L1")
    top, bot = bbox(shot)
    if layout == "L5":                                    # «субтитры» — низ безопасной зоны
        sc["top"] = 1100 if bot * 1920 < 1080 else max(300, int(top * 1920) - 200)
        return
    lines = max(1, len(sc["text"].split(" / ")), math.ceil(len(sc["text"]) / (10 if layout == "L2" else 17)))
    line_h = {"L2": 190, "L3": 80, "L4": 96}.get(layout, 100)
    block = lines * line_h + (48 if layout == "L4" else 0)
    base = 330 if layout == "L3" else 300
    need_top = (base + block + 30) / 1920 + 0.04
    sc["top"] = base
    if top >= need_top:
        return
    y_below = int(bot * 1920 + 40)
    if y_below + block <= 1248:
        sc["top"] = y_below
        return
    c = clips[clip_idx]
    shift_px, scale = 0.0, 1.0
    for _ in range(16):
        scale = 1 + 2 * shift_px / 1920 + 0.02
        if 0.5 + (top - 0.5) * scale + shift_px / 1920 >= need_top or scale > 1.35:
            break
        shift_px += 30
    fill = False
    if 0.5 + (top - 0.5) * scale + shift_px / 1920 < need_top and world in ("studio_paper", "gloves"):
        sh = min((need_top - top) * 1920, (0.97 - bot) * 1920)
        if sh > 40:
            scale, shift_px, fill = 1.0, sh, True
    c["offsetY"] = round(shift_px)
    c["pushIn"] = [round(scale * c["pushIn"][0], 3), round(scale * c["pushIn"][1], 3)]
    c["roomFor"] = "text"
    if fill:
        c["fill"] = True


def build(ctx, script: dict, track=None) -> Plan:
    fps = ctx.fps
    vp = script.get("visual_pack") or {}
    audio = script.get("audio") or {}
    mode = audio.get("mode") or vp.get("audio_mode") or "music"
    pace = vp.get("pace", "medium")
    unit, bpm = grid_unit(track.beats if (track and mode == "music") else None, pace)
    errs = validate(script, unit)
    if errs:
        raise ScriptError("; ".join(errs))
    colors = [script["color"]] if script.get("color") else ["black", "cognac"]
    if not script.get("color") and ctx.avoid_color in colors:
        colors.remove(ctx.avoid_color)
        colors.append(ctx.avoid_color)
    cast = caster.cast(script, ctx.shots, ctx, unit, colors)
    if not cast["ok"]:
        raise ScriptError("нет кадров: " + cast["why"])
    C, W = cast["color"], cast["world"]
    layout0 = vp.get("layout", "L1")
    anim = vp.get("text_anim", "reveal")
    if layout0 not in LAYOUTS or anim not in TEXT_ANIMS:
        raise ScriptError(f"неизвестная раскладка/анимация {layout0}/{anim}")
    calm = pace in ("slow", "asmr", "medium")
    src_on = set(map(str, audio.get("use_source_audio_on") or []))

    def wants_source(b):
        if mode == "source":
            return True
        return bool(src_on & {str(b["n"]), b["role"], str(b.get("sfx"))})

    clips, segments, screens, sfx, src_audio, chosen3 = [], [], [], [], [], []
    t = 0.0
    for i, ch in enumerate(cast["chosen"]):
        b, s, d = ch["beat"], ch["shot"], ch["dur"]
        tin = b.get("transition_in") or ("cut_on_beat" if calm else "punch")
        tr = None
        if i > 0:
            tr = {"cut_on_beat": {"type": "cut", "frames": 0}, "cut": {"type": "cut", "frames": 0},
                  "punch": {"type": "punch", "frames": 4}, "zoom": {"type": "zoom", "frames": 6},
                  "whip": {"type": "whip", "frames": 6}}.get(tin, {"type": "cut", "frames": 0})
        ov = tr["frames"] / fps if tr and tr["type"] in ("zoom", "whip") else 0.0
        segments.append(seg(s, max(s["shot"]["start"] + caster.EDGE, ch["src_start"] - ov), d + ov))
        push = {"punch_in": [1.0, 1.10], "static": [1.0, 1.0], "push_in": [1.0, 1.04],
                "pull_out": [1.06, 1.0]}.get(b.get("motion") or "push_in", [1.0, 1.04])
        clip = {"src": "", "from": frames(t - ov, fps), "durationInFrames": frames(t + d, fps) - frames(t - ov, fps),
                "pushIn": list(push), "role": b["role"]}
        if tr:
            clip["transitionIn"] = tr
            if tr["type"] in ("zoom", "whip"):
                clips[-1]["transitionOut"] = tr
        clips.append(clip)
        chosen3.append((s, b["role"], round(d / unit)))
        live = wants_source(b)
        if live:
            src_audio.append({"name": s["file"]["name"], "file_id": s["file"]["id"], "src_start": round(ch["src_start"], 3),
                              "dur": round(d, 3), "t": round(t, 3),
                              "has_audio": bool((s["file"].get("probe") or {}).get("has_audio"))})
        kind = SFX.get(b.get("sfx"), None) if "sfx" in b else BEATS[b["role"]]["sfx"]
        if kind and not live:
            at = t + (d * 0.55 if kind == "magnet" else 0.0)
            sfx.append({"t": round(at, 2), "kind": kind, "gain_db": -6 if kind == "magnet" else -9,
                        "prefer": ("soft", "swish", "air", "slide") if kind == "whoosh" else None})
        if i > 0 and mode == "music" and not live and not kind:
            sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -11,
                        "prefer": ("soft", "swish", "air", "slide")})
        txt = b.get("on_screen")
        if txt:
            lay = b.get("layout") or layout0
            if i == 0 and lay == "L5":
                lay = "L1"                                  # «субтитры» не на хуке
            screens.append({"from": frames(t, fps), "durationInFrames": frames(t + d, fps) - frames(t, fps),
                            "text": txt, "eyebrow": None, "animateIn": i > 0, "role": b["role"],
                            "shot": s["shot"]["id"], "layout": lay,
                            "anim": "none" if i == 0 else (b.get("text_anim") or anim),
                            "beatFrames": round(unit * fps)})
            _place_text(screens[-1], s, clips, len(clips) - 1, W)
        t += d

    # луп: живой разбег дубля бита 1 прямо перед его кадром 0 (последний кадр ролика = первый)
    loop = cast.get("loop")
    first = cast["chosen"][0]["shot"]
    if loop:
        ld = (loop["beats"][1] - loop["beats"][0] + 1) * unit
        pre = cast["chosen"][0]["preroll"]
        if pre >= ld - 1e-6:
            lp = seg(first, segments[0].src_start - ld, ld)
            lp.shot_id = first["shot"]["id"] + "#loop"
            segments.append(lp)
            clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                          "pushIn": list(clips[0]["pushIn"][:1] * 2), "preroll": True, "freeze": False, "holdStart": 0,
                          "transitionIn": {"type": "cut", "frames": 0}, "role": "loop",
                          "offsetY": clips[0].get("offsetY", 0)})
            if wants_source(loop) or mode == "source":
                src_audio.append({"name": first["file"]["name"], "file_id": first["file"]["id"],
                                  "src_start": round(segments[0].src_start - ld, 3), "dur": round(ld, 3), "t": round(t, 3),
                                  "has_audio": bool((first["file"].get("probe") or {}).get("has_audio"))})
        else:
            # дубль короткий: обратный ход первого плана, стоп-кадр кадра 0 (как в спокойном монтаже)
            segments[0].src_dur = round(max(segments[0].src_dur, ld + 0.05), 3)
            lp = seg(first, segments[0].src_start, ld)
            lp.shot_id, lp.reverse = first["shot"]["id"] + "#loop", True
            segments.append(lp)
            clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                          "pushIn": [1.04, 1.0], "freeze": True, "transitionIn": {"type": "cut", "frames": 0},
                          "role": "loop"})
        if mode == "music":
            sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -11,
                        "prefer": ("soft", "swish", "air", "slide")})
        h = screens[0] if screens and screens[0]["from"] == 0 else None
        if h:
            screens.append({**h, "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                            "animateIn": ld >= 0.8, "anim": "reveal" if ld >= 0.8 else "none", "holdEnd": True,
                            "role": "loop"})
        chosen3.append((first, "loop", round(ld / unit)))
        t += ld
    total = round(t, 3)

    # 3D-переход из визуального пакета (или без него); не встал — обычная склейка, причина в отчёт
    three, trans_used, notes = [], None, []
    kind3 = vp.get("transition_3d")
    model = ctx.models.get(C)
    if kind3 and kind3 not in TRANS3D:
        notes.append(f"3D-переход {kind3} ещё не реализован — склейка")
    elif kind3 and not model:
        notes.append(f"нет 3D-модели цвета {C} — склейка")
    elif kind3:
        roles = [c["role"] for c in clips]
        tl = _transition(kind3, ctx, chosen3, clips, roles, [False] * len(clips), [], screens, unit, fps, model, C)
        if tl:
            three.append(tl)
            trans_used = kind3
            sfx.append({"t": round(tl["from"] / fps, 2), "kind": "whoosh", "gain_db": -6, "force": True})
        else:
            notes.append(f"3D-переход {kind3} не встал: нет склейки, где чехол закрыт в конце A и начале B")

    for sc in screens:                                     # цвет текста по зоне текста плана; уточнит make_videos
        sh = next(x for x, _, _ in chosen3 if x["shot"]["id"] == sc["shot"])
        lum = sh["shot"]["metrics"].get("text_luma") or sh["shot"]["metrics"].get("luma_top") or 0.5
        sc["color"] = "ink" if lum > 0.55 else "white"
        sc["plate"] = sc.get("layout") == "L4"

    plan = Plan("script", "premium", {
        "template": "script", "style": "premium", "fps": fps, "durationInFrames": frames(total, fps),
        "clips": clips, "screens": screens, "textColor": "white", "endFrame": None, "threeD": three,
        "textAnim": "reveal", "textMode": "script"}, segments, sfx,
        f"{script['id']}:hook", total, C, first["shot"]["id"])
    plan.purpose = script.get("purpose", "organic")
    plan.bpm = round(bpm, 1)
    plan.script = script
    plan.audio_mode = mode
    plan.src_audio = src_audio
    plan.text_ids = []
    plan.world = W
    plan.notes = notes
    plan.signature = "|".join(["script", script["id"]] + [f"{sg.shot_id}@{sg.src_start:.1f}" for sg in segments])
    plan.uses3d = bool(three)
    plan.three = {"transition": trans_used, "segment": None, "model": C,
                  "share": round(sum(l["durationInFrames"] for l in three) / fps / max(total, 0.1), 2),
                  "transitions": len(three), "endcard": None}
    plan.shots = [{"shot": s["shot"]["id"], "file": s["file"]["name"], "role": r, "world": v(s).get("world"),
                   "hands": v(s).get("hands"), "color": v(s)["color"], "inside": bool(v(s).get("shows_inside")),
                   "both": bool(v(s).get("both_colors_in_frame")), "dur": round(nb * unit, 3), "three": None}
                  for s, r, nb in chosen3]
    plan.cast = [{"n": ch["beat"]["n"], "role": ch["beat"]["role"], "need": ch["need"], "shot": ch["shot"]["shot"]["id"],
                  "file": ch["shot"]["file"]["name"], "in": ch["src_start"], "out": round(ch["src_start"] + ch["dur"], 3),
                  "fresh_overlap": ch["fresh_overlap"]} for ch in cast["chosen"]]
    plan.missing = []
    plan.checks = checks(plan, unit)
    return plan


def checks(plan: Plan, unit: float) -> dict:
    fps = plan.props["fps"]
    shots = [x for x in plan.shots if x["role"] != "loop"]
    total = sum(x["dur"] for x in plan.shots) or 1
    worlds = [x["world"] for x in shots]
    main = max(set(worlds), key=worlds.count)
    share = sum(x["dur"] for x in plan.shots if x["world"] == main) / total
    hands = [x["hands"] for x in shots if x["hands"] in ("bare", "gloves")]
    colors = [x["color"] for x in shots if x["color"] in ("black", "cognac")]
    cuts = [c["from"] for c in plan.props["clips"][1:]]
    on_grid = all(abs(f / fps / unit - round(f / fps / unit)) * unit * fps <= 1.01 for f in cuts)
    reading = all(sc["durationInFrames"] / fps + 1e-6 >= reading_s(sc["text"]) or sc.get("role") == "loop"
                  for sc in plan.props["screens"])
    return {"world": main, "world_share": round(share, 2),
            "world_consistency": share >= 0.75 and sum(1 for a, b in zip(worlds, worlds[1:]) if a != b) <= 1,
            "hands_consistency": sum(1 for a, b in zip(hands, hands[1:]) if a != b) <= 1,
            "color_consistency": len(set(colors)) <= 1,
            "reading_time_ok": reading, "cuts_on_beats": on_grid, "whole_bars": True,
            "first_cut_s": round(cuts[0] / fps, 2) if cuts else None,
            "max_shot_s": round(max(x["dur"] for x in shots), 2),
            "price_on_screen": False, "3d_share": plan.three["share"],
            "3d_share_ok": plan.three["share"] <= 0.3 + 1e-6}
