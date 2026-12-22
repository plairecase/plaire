#!/usr/bin/env python3
"""Визуальная проверка ролика через Claude (раздел 13 + fix-02 §7 + fix-03).

На вход — лист 3×3 кадров ролика. Ответ — строгий JSON по чек-листу.
organic проваливается, если: выглядит как реклама, первый кадр не объясняет товар, кадры не
продолжают друг друга, текст не про кадр, разные локации, текст нечитаем/обрезан, чёрная карточка.

    python3 -m qc.vision_check --fixtures      # старые ролики теста 1450 должны НЕ пройти
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CHECKS = ["text_readable", "text_not_cut", "case_visible", "no_filters_look", "no_black_endcard",
          "first_frame_explains_product", "hand_present", "shots_feel_continuous", "text_matches_shot",
          "one_location", "looks_like_ad", "looks_cheap", "hook_states_benefit", "first_2s_has_motion"]
SCHEMA = {
    "type": "object",
    "properties": {
        "issues": {"type": "array", "items": {"type": "string"}},
        **{k: {"type": "boolean"} for k in CHECKS},
        "empty_background_ratio": {"type": "number"},
        "matches_style": {"type": "string", "enum": ["premium", "native"]},
    },
    "required": ["issues", *CHECKS, "empty_background_ratio", "matches_style"],
    "additionalProperties": False,
}
SYSTEM = """You are a strict senior TikTok / Instagram video editor reviewing an auto-edited 9:16 product video \
for Plaire (a slim eco-leather condom case that looks like a mini wallet, holds 2 condoms, two colours: \
Cognac Brown and Midnight Black). You get a 3×3 contact sheet: 9 frames in time order (left→right, top→bottom).

Answer strictly in JSON:
- text_readable: every on-screen text is easy to read (contrast, size).
- text_not_cut: no text is cut by the frame edge or covered by the product.
- case_visible: the case is visible in almost every frame.
- no_filters_look: colours look natural, no heavy filters.
- no_black_endcard: the video does not end on a black frame / black card.
- first_frame_explains_product: from frame 1 alone a viewer understands this is a case for condoms: an open case with a \
condom visible inside, or the case plus on-screen text that names it. Two condoms visible is ideal, one is enough. \
Judge only what frame 1 shows; do not require claims the text does not make.
- hand_present: a hand is visible in at least one frame.
- shots_feel_continuous: consecutive frames feel like one continuous action (not random unrelated clips).
- text_matches_shot: each text describes what is visible in its frame (e.g. "Two colours" only when both colours are visible, "Holds 2" only on an open case with 2 inside).
- one_location: the video stays in one "world" (same location / light / hands style); at most one meaningful change.
- looks_like_ad: it looks like a catalogue ad rather than content a person would post.
- looks_cheap: it looks cheap (clutter, bad cuts, unreadable text, blur).
- hook_states_benefit: the first on-screen text (hook) names a benefit or a problem (e.g. wallet crushes condoms, \
slim, holds 2, condom case) rather than a mood.
- first_2s_has_motion: something visibly happens in the first 2 seconds (frames 1–2: a hand moves, the case opens/closes, \
the camera moves) — not a static product lying still.
- empty_background_ratio: 0–1, the average share of the frame that is empty background with nothing of interest.
- matches_style: premium or native.
- issues: short list of concrete problems, in Russian."""


def check(sheet: Path, purpose: str = "organic", client=None, usage=None, intent: str = "",
          relax: set | None = None, mixed: bool = False) -> dict:
    """Проверка с повтором: если первая не прошла, проверяем второй раз и считаем ошибкой только то,
    что не прошло оба раза (ответы модели заметно «плавают» от раза к разу)."""
    r1 = _check_once(sheet, purpose, client, usage, intent, relax, mixed)
    if r1["pass"]:
        return r1
    r2 = _check_once(sheet, purpose, client, usage, intent, relax, mixed)
    both = [k for k in r1["failed"] if k in r2["failed"]]
    r2["issues"] = r1["issues"][:3] + [i for i in r2["issues"] if i not in r1["issues"]][:3]
    r2["failed"], r2["pass"] = both, not both
    r2["first_try_failed"] = r1["failed"]
    return r2


def _check_once(sheet: Path, purpose: str = "organic", client=None, usage=None, intent: str = "",
                relax: set | None = None, mixed: bool = False) -> dict:
    from analyze import vision as vis

    client = client or vis.make_client()
    data = base64.standard_b64encode(sheet.read_bytes()).decode("ascii")
    cc = json.loads((ROOT / "config.json").read_text())["claude"]
    model = cc.get("qc_model") or cc["model"]
    resp = client.beta.messages.create(
        model=model, max_tokens=3000, system=SYSTEM,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
            {"type": "text", "text": f"Purpose: {purpose}. Editor's intent: {intent or 'one world, one colour'}. " + (
                # владелец 16.12: «мешай чехлы разного цвета, уличные и студийные» — смесь задумана
                "Mixing locations (studio paper, street with bare hands, white gloves) and both case colours across "
                "shots is intentional (a fast-cut montage); judge each shot on its own, not continuity between shots. "
                if mixed else
                "One colour per video is intentional (do not ask for the second colour). "
                "A planned single world change explained by its text is allowed. ") + "Review this video."}]}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if usage:
        usage.add(resp)
    r = json.loads("".join(b.text for b in resp.content if b.type == "text"))
    must_true = ["text_readable", "text_not_cut", "case_visible", "no_black_endcard",
                 "shots_feel_continuous", "text_matches_shot", "one_location"]
    if purpose == "organic":
        must_true += ["first_frame_explains_product"]
    must_true += ["hook_states_benefit", "first_2s_has_motion"]                 # fix-01 §9
    fails = [k for k in must_true if not r.get(k)]
    if float(r.get("empty_background_ratio", 0)) > 0.45:
        fails.append("empty_background_ratio")
    if purpose == "organic" and r.get("looks_like_ad"):
        fails.append("looks_like_ad")
    if r.get("looks_cheap"):
        fails.append("looks_cheap")
    # не ошибки этого ролика: смесь мест задумана (mixed), текст утверждён владельцем и не меняется (locked) —
    # повтор проверки и пересборка их не исправят, только потратят кредит. В отчёт — как замечание
    r["advisory"] = [k for k in fails if relax and k in relax]
    fails = [k for k in fails if not (relax and k in relax)]
    r["pass"] = not fails
    r["failed"] = fails
    return r



# ------------------------------------------------------------ режиссёр-контролёр (задание 17.12 §2.3)
FIX_OPS = ("swap_shot", "extend_beat", "move_text", "shorten_text", "change_transition")
FAIL_KEYS = CHECKS + ["empty_background_ratio"]
DIRECTOR_SYSTEM = """You are the supervising director of a small product studio. You review an auto-edited 9:16 \
video (6–10 s, TikTok / Reels, watched without sound) for Plaire: a slim eco-leather condom case that looks like a \
mini wallet (holds 2 condoms, hidden magnetic closure; Cognac Brown or Midnight Black). The edit mixes real footage \
with intentional 3D shots of the same case (a 3D case on a coloured field, dark cinematic 3D macro inserts, a logo end \
card) and fast transitions (push/whip blur, a 3D case falling, opening or flying over the footage at a cut) — those are \
the house style, not errors.

You get 1–2 contact sheets (3×3 frames, left→right, top→bottom; two frames per beat, labelled by beat number), the \
on-screen text timeline in seconds, the script one line per beat and the results of the automatic code checks.
Judge like a senior editor: would this stop a scroll, is the product clear in 3 s, is every text readable and about \
its shot, is the case visible and well framed, does it feel premium and alive (not static, not cheap).

Return JSON:
- pass: true if you would publish it as is.
- score: 0–10 overall.
- failed: the check keys that fail, only from this list: %s. \
hook_states_benefit passes when the first text names a benefit OR an everyday problem the case solves (a problem hook \
is fine when the next beats show the answer); it fails only for a mood or an empty phrase.
- issues: up to 5 concrete problems, in Russian.
- fixes: up to 3 MACHINE fixes the editor can apply automatically (no wishes). Allowed ops:
  swap_shot (beat n: use a different shot for this beat — wrong/weak/blurred shot, case not visible),
  extend_beat (beat n, ms: make this beat longer — text not readable in time or the payoff is too short),
  move_text (beat n, zone top|bottom: the text covers the case or sits on a busy area),
  shorten_text (beat n: the text is too long for its beat),
  change_transition (to: zoom_blur | zoom_spin = the style of plain cuts; other_3d = another kind of 3D transition;
  none = no 3D transition).
  Unused fields: beat 0, ms 0, zone "none", to "none". If pass is true, fixes may be empty.""" % ", ".join(CHECKS + ["empty_background_ratio"])


def director_schema() -> dict:
    fix = {"type": "object", "properties": {
        "op": {"type": "string", "enum": list(FIX_OPS)}, "beat": {"type": "integer"}, "ms": {"type": "integer"},
        "zone": {"type": "string", "enum": ["top", "bottom", "none"]},
        "to": {"type": "string", "enum": ["none", "zoom_blur", "zoom_spin", "other_3d"]},
        "why": {"type": "string"}},
        "required": ["op", "beat", "ms", "zone", "to", "why"], "additionalProperties": False}
    return {"type": "object", "properties": {
        "pass": {"type": "boolean"}, "score": {"type": "integer"},
        "failed": {"type": "array", "items": {"type": "string", "enum": FAIL_KEYS}},
        "issues": {"type": "array", "items": {"type": "string"}},
        "fixes": {"type": "array", "items": fix}},
        "required": ["pass", "score", "failed", "issues", "fixes"], "additionalProperties": False}


def beat_frames(clips: list[dict], busy: list[tuple[int, int]] | None = None) -> list[tuple[int, int]]:
    """Кадры для режиссёра: по 2 на бит (30 % и 75 % его длины) → [(номер бита, кадр)]. busy — кадры, где поверх съёмки
    летит 3D-чехол перехода: стоп-кадр со шлейфом выглядит браком (репетиция 22.12), берём ближайший чистый."""
    out = []
    for k, c in enumerate(clips):
        a, b = c["from"], c["from"] + max(1, c["durationInFrames"]) - 1
        for frac in (0.3, 0.75):
            f = int(a + frac * (b - a))
            for x, y in busy or []:
                if x <= f < y:
                    f = min([g for g in (y, x - 1) if a <= g <= b] or [f], key=lambda g: abs(g - f))
            out.append((c.get("n") or (k + 1), f))
    return out


def beat_sheets(video: Path, clips: list[dict], out_prefix: Path, width: int = 768,
                busy: list[tuple[int, int]] | None = None) -> list[Path]:
    """1–2 листа 3×3 (≈ 768 px по ширине): кадры beat_frames, подпись — номер бита."""
    import cv2
    import numpy as np
    picks = beat_frames(clips, busy)[:18]
    cap = cv2.VideoCapture(str(video))
    tw = width // 3
    th = int(tw * 16 / 9)
    tiles = []
    for n, f in picks:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, fr = cap.read()
        if not ok:
            continue
        t = cv2.resize(fr, (tw, th))
        cv2.rectangle(t, (0, 0), (64, 30), (0, 0, 0), -1)
        cv2.putText(t, f"b{n}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        tiles.append(t)
    cap.release()
    out = []
    for s in range(0, len(tiles), 9):
        part = tiles[s:s + 9]
        while len(part) % 3:
            part.append(np.full_like(part[0], 255))
        sheet = np.vstack([np.hstack(part[i:i + 3]) for i in range(0, len(part), 3)])
        path = out_prefix.with_name(f"{out_prefix.name}_{len(out) + 1}.jpg")
        cv2.imwrite(str(path), sheet, [cv2.IMWRITE_JPEG_QUALITY, 82])
        out.append(path)
    return out[:2]


def text_timeline(props: dict) -> str:
    fps = props.get("fps", 30)
    return "\n".join(f"- {sc['from'] / fps:.2f}–{(sc['from'] + sc['durationInFrames']) / fps:.2f} s, "
                     f"layout {sc.get('layout', 'L1')}, top {sc.get('top', '?')} px: «{sc.get('text', '')}»"
                     for sc in props.get("screens") or [] if sc.get("text"))


def direct(sheets: list[Path], timeline: str, script_lines: str, code_checks: str, client, spend, cfg: dict) -> dict:
    """Один вызов режиссёра. → {"pass", "score", "failed", "issues", "fixes", "via"}; AgentOff/AgentFailed — наружу."""
    from agents import llm
    ac = cfg.get("agents") or {}
    content = []
    for i, sh in enumerate(sheets[:2], 1):
        content.append({"type": "text", "text": f"Contact sheet {i}:"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                     "data": base64.standard_b64encode(sh.read_bytes()).decode("ascii")}})
    content.append({"type": "text", "text": f"On-screen text timeline:\n{timeline}\n\nScript (one line per beat):\n"
                                            f"{script_lines}\n\nCode checks:\n{code_checks or '-'}\n\nReview this video."})
    params = {"model": ac.get("director_model", "claude-sonnet-5-5"),
              "max_tokens": int((ac.get("max_tokens") or {}).get("director", 3500)),
              "system": llm.system_blocks(DIRECTOR_SYSTEM),
              "messages": [{"role": "user", "content": content}],
              "output_config": {"effort": (ac.get("effort") or {}).get("director", "low"),
                                "format": {"type": "json_schema", "schema": director_schema()}}}
    est = 0.02 + params["max_tokens"] * 10 / 1e6
    msg, via = llm.call(client, spend, "director", params, est_usd=est, batch=False)
    r = llm.parse_json(msg)
    r["failed"] = [k for k in r.get("failed") or [] if k in FAIL_KEYS]
    r["fixes"] = [f for f in r.get("fixes") or [] if f.get("op") in FIX_OPS][:3]
    r["via"] = via
    return r


# владелец 21.12: «1951 должен остаться. Это показывает размеры чехла». Ролик x21a: режиссёр счёл этот план
# ошибкой («кейс мелкий и затерян среди ключей, часов и слитка») — предметы рядом и есть масштаб
SIZE_NOTE = ("A shot with the case next to everyday objects (keys, a watch, perfume) is an intentional size "
             "reference chosen by the owner: the case looking small among them is the point, not clutter; judge only "
             "whether its text is readable.")


def script_lines(script: dict, cast: list[dict] | None = None) -> str:
    size = {c.get("n") for c in cast or [] if c.get("size")}
    return "\n".join(f"- beat {b['n']} {b['role']} [{(b.get('shot_need') or {}).get('need', 'loop')}]: "
                     f"«{b.get('on_screen', '')}»" + (" [size reference shot, intended]" if b["n"] in size else "")
                     for b in script.get("beats") or [])

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", action="store_true")
    ap.add_argument("sheets", nargs="*", type=Path)
    a = ap.parse_args(argv)
    sheets = sorted((ROOT / "qc/fixtures/test_1450").glob("*.jpg")) if a.fixtures else a.sheets
    from analyze import vision as vis
    client = vis.make_client()
    ok_all_fail = True
    for sh in sheets:
        purpose = "promote" if "promote" in sh.name else "organic"
        r = check(sh, purpose, client)
        print(f"{sh.name}: {'ПРОШЁЛ' if r['pass'] else 'НЕ ПРОШЁЛ'} — {', '.join(r['failed']) or '-'}")
        for i in r.get("issues", [])[:5]:
            print(f"   · {i}")
        ok_all_fail &= not r["pass"]
    if a.fixtures:
        print("Старые ролики отклонены: " + ("да ✅" if ok_all_fail else "НЕТ ❌ — проверки слабые"))
        return 0 if ok_all_fail else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
