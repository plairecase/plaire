"""Обложки v3 (docs/covers-v3.md): рецепт, уникальность, раскладка текста, цвет, тексты сценария."""
import numpy as np

from covers import build, grade, layout, qc, recipe as rcp, run as crun
from planner import daily_format
from qc.text_check import check_screen

CTX = {"clean_mask": True, "street": False, "dark_bg": False, "words": 3, "chars": 14,
       "facts": ["Eco-leather", "Holds 2", "Ultra-slim"], "series_n": None}


def test_recipe_roundtrip_and_diff():
    r = rcp.parse("C1-B2-L1-G0-T1-M1")
    assert rcp.fmt(r) == "C1-B2-L1-G0-T1-M1"
    assert rcp.diff("C1-B2-L1-G0-T1-M1", "C2-B3-L1-G0-T1-M3") == 3


def test_compat_rules():
    ok = lambda s, **kw: rcp.why_not(rcp.parse(s), {**CTX, **kw}) is None          # noqa: E731
    assert ok("C1-B2-L1-G0-T1-M1")
    assert not ok("C1-B2-L1-G4-T1-M1")                       # кольца магнита нет: магнит скрыт внутри
    assert not ok("C1-B2-L1-G0-T3-M1")                       # C1 + T3 нельзя
    assert not ok("C4-B2-L1-G0-T3-M1")                       # C4 — только с T4/T1/T5
    assert not ok("C1-B2-L1-G0-T1-M1", clean_mask=False)     # студийный фон — только с чистой маской
    assert not ok("C1-B2-L1-G0-T1-M1", street=True)          # улица — B1/B5
    assert not ok("C1-B1-L1-G0-T5-M1")                       # T5 — только без текста
    assert ok("C1-B1-L1-G0-T5-M1", words=0, chars=0)
    assert not ok("C1-B2-L1-G3-T1-M1")                       # номер — только у серии
    assert not ok("C1-B2-L1-G5-T1-M1", facts=["Holds 2"])    # мерная линия — только с Ultra-slim
    assert not ok("C2-B3-L1-G0-T1-M3", color="black")        # чёрный на тёмной студии — только с контровым
    assert ok("C2-B3-L3-G0-T1-M3", color="black")


def test_generate_unique_vs_history_and_day():
    hist = ["C1-B2-L1-G0-T1-M1", "C2-B4-L4-G0-T3-M4", "C3-B3-L3-G0-T1-M3"]
    day = ["C1-B2-L4-G2-T1-M2"]
    recs = rcp.generate(CTX, hist, day, seed=5)
    assert recs
    for r in recs[:10]:
        assert rcp.why_not(r, CTX) is None
        assert not rcp.unique_errors(r, hist, day)
        assert rcp.diff(r, day[0]) >= rcp.DAY_MIN_DIFF
    assert rcp.generate(CTX, hist, day, seed=5)[0] == recs[0]      # без случайности: тот же seed — тот же рецепт


def test_unique_errors_rules():
    hist = ["C1-B2-L1-G0-T1-M1"] * 2
    errs = rcp.unique_errors(rcp.parse("C1-B2-L1-G0-T1-M1"), hist, [])
    assert any("последних" in e for e in errs) and any("подряд" in e for e in errs)


def test_facts_only_from_site():
    assert rcp.facts_of({"cover_fact": "Eco-leather · Waterproof · Holds 2"}) == ["Eco-leather", "Holds 2"]


def test_text_layout_in_safe_zone():
    cover = {"cover_text": "Keep them / *flat*.", "cover_eyebrow": "Condom case · Cognac Brown"}
    for T in ("T1", "T3", "T4"):
        tl = layout.text_layout(T, cover, case_side="right")
        assert tl["items"]
        for it in tl["items"]:
            assert layout.in_safe(it["rect"]), (T, it["rect"])
        assert not qc.text_errors(tl["items"], cover["cover_text"])
    assert layout.plain("Keep them / *flat*.") == "Keep them flat."


def test_delta_e_identity_and_shift():
    img = np.full((64, 64, 3), (40, 90, 160), np.uint8)
    mask = np.zeros((64, 64), np.float32)
    mask[16:48, 16:48] = 1
    assert grade.case_delta_e(img, img.copy(), mask) < 0.01
    shifted = np.clip(img.astype(int) + (0, 0, 25), 0, 255).astype(np.uint8)
    assert grade.case_delta_e(img, shifted, mask) > qc.DE_MAX


def test_pick_text_avoids_recent_covers():
    cover = {"cover_text": "Keep them / *flat*.", "cover_options": ["*Discreet*.", "Forget / the *tin*."]}
    idx = {"items": [{"text": "Keep them flat."}, {"text": "Discreet."}]}
    assert build.pick_text(cover, idx)["cover_text"] == "Forget / the *tin*."
    assert build.pick_text({"cover_text": ""}, {"items": []})["cover_text"] == ""     # пусто → T5


def test_daily_cover_block_texts_pass_checks():
    for t in daily_format.COVER_TEXTS:
        assert not check_screen(layout.plain(t)), t
        assert t.count("*") in (0, 2), t                     # одно акцентное слово
    for f in daily_format.COVER_FACTS:
        assert rcp.facts_of({"cover_fact": f}) == [x.strip() for x in f.split("·")], f
    import datetime as dt
    sc = daily_format.scripts_for(dt.date(2026, 12, 7))
    assert sc[0]["cover"]["cover_text"] != sc[1]["cover"]["cover_text"]
    assert all(x["cover"]["cover_eyebrow"].startswith("Condom case · ") for x in sc)


def test_manifest_block_and_trim():
    assert crun.manifest_block({"status": "ok", "recipe": "C1-B2-L1-G0-T1-M1", "frame": "a.mov@1.25",
                                "phash": "ff"}) == {"recipe": "C1-B2-L1-G0-T1-M1", "frame": "a.mov@1.25", "phash": "ff"}
    assert crun.manifest_block({"status": "failed", "reason": "x"})["status"] == "failed"
    idx = crun.trim({"items": [{"id": i, "thumb": "t"} for i in range(500)]})
    assert len(idx["items"]) == crun.KEEP_ITEMS
    assert sum(1 for it in idx["items"] if "thumb" in it) == crun.KEEP_THUMBS
