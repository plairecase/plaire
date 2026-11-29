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


def check(sheet: Path, purpose: str = "organic", client=None, usage=None, intent: str = "") -> dict:
    """Проверка с повтором: если первая не прошла, проверяем второй раз и считаем ошибкой только то,
    что не прошло оба раза (ответы модели заметно «плавают» от раза к разу)."""
    r1 = _check_once(sheet, purpose, client, usage, intent)
    if r1["pass"]:
        return r1
    r2 = _check_once(sheet, purpose, client, usage, intent)
    both = [k for k in r1["failed"] if k in r2["failed"]]
    r2["issues"] = r1["issues"][:3] + [i for i in r2["issues"] if i not in r1["issues"]][:3]
    r2["failed"], r2["pass"] = both, not both
    r2["first_try_failed"] = r1["failed"]
    return r2


def _check_once(sheet: Path, purpose: str = "organic", client=None, usage=None, intent: str = "") -> dict:
    from analyze import vision as vis

    client = client or vis.make_client()
    data = base64.standard_b64encode(sheet.read_bytes()).decode("ascii")
    model = json.loads((ROOT / "config.json").read_text())["claude"]["model"]
    resp = client.beta.messages.create(
        model=model, max_tokens=3000, system=SYSTEM,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
            {"type": "text", "text": f"Purpose: {purpose}. Editor's intent: {intent or 'one world, one colour'}. "
                                     "One colour per video is intentional (do not ask for the second colour). "
                                     "A planned single world change explained by its text is allowed. Review this video."}]}],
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
    r["pass"] = not fails
    r["failed"] = fails
    return r


COVER = {"type": "object", "properties": {"hook_fully_visible": {"type": "boolean"}, "issues": {"type": "array",
         "items": {"type": "string"}}}, "required": ["hook_fully_visible", "issues"], "additionalProperties": False}


def check_cover(cover: Path, hook_text: str, client=None, usage=None) -> dict:
    """fix-01 §2/§9: обложка = кадр 0 — хук виден полностью, непрозрачный, читается."""
    from analyze import vision as vis

    client = client or vis.make_client()
    data = base64.standard_b64encode(cover.read_bytes()).decode("ascii")
    model = json.loads((ROOT / "config.json").read_text())["claude"]["model"]
    resp = client.beta.messages.create(
        model=model, max_tokens=500,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
            {"type": "text", "text": f"This is the cover (frame 0) of a 9:16 video. The hook text should read: "
                                     f"\"{hook_text}\". Is the whole hook text visible, fully opaque (no fading or "
                                     "half-transparent words), not cut by the edge or covered, and readable? "
                                     "issues in Russian."}]}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": COVER}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if usage:
        usage.add(resp)
    return json.loads("".join(b.text for b in resp.content if b.type == "text"))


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
