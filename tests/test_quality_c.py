"""Движки качества, этап C: «текст за чехлом» (раскладка, откат, частота, проверки маски), Real-ESRGAN-проверки,
проверка маски BiRefNet."""
import numpy as np

from planner import script_video as sv
from render import matte, upscale


def test_due_every_third_day():
    assert matte.due([], "2026-12-16", 3)
    assert not matte.due(["2026-12-15"], "2026-12-16", 3)
    assert not matte.due(["2026-12-14"], "2026-12-16", 3)
    assert matte.due(["2026-12-13"], "2026-12-16", 3)


class _Seg:
    shake = 0.001


def _shot(top=0.45, bot=0.85):
    return {"shot": {"bbox": None}, "_bbox": (top, bot)}


def test_text_behind_places_and_fallback(monkeypatch):
    monkeypatch.setattr(sv, "bbox", lambda s: s["_bbox"])
    st = matte.settings({})
    sc = {"text": "Still in his wallet?", "layout": "L1", "top": 300}
    clips = [{"pushIn": [1.2, 1.25], "offsetY": 60, "roomFor": "text"}]
    before = {"pushIn": [1.0, 1.04]}
    sv._text_behind(sc, _shot(), _Seg(), clips, before, 2.0, st)
    assert sc["behind"] and clips[0]["matteWanted"]
    block = sv._block(sc)
    assert sc["top"] + block > 0.45 * 1920 > sc["top"] + block - 100      # заходит за чехол только низом
    assert clips[0]["pushIn"] == [1.0, 1.04] and "offsetY" not in clips[0]
    props = {"screens": [sc, {**sc, "role": "loop"}],
             "clips": clips + [{"role": "loop", "freeze": True, "pushIn": [1.04, 1.0], "matteWanted": True,
                                "loopOfBehind": True}]}
    sv.apply_fallback(props)
    assert props["screens"][0]["top"] == 300 and props["screens"][1]["top"] == 300
    assert props["clips"][0]["pushIn"] == [1.2, 1.25] and props["clips"][0]["offsetY"] == 60
    assert props["clips"][1]["pushIn"] == [round(1.2 * 1.04, 3), 1.2]
    assert not any(c.get("matteWanted") or c.get("matte") for c in props["clips"])


def test_text_behind_skips_small_or_long(monkeypatch):
    monkeypatch.setattr(sv, "bbox", lambda s: s["_bbox"])
    st = matte.settings({})
    sc = {"text": "Hook", "layout": "L1", "top": 300}
    clips = [{"pushIn": [1.0, 1.04]}]
    sv._text_behind(sc, _shot(0.5, 0.6), _Seg(), clips, {"pushIn": [1.0, 1.04]}, 2.0, st)
    assert "behind" not in sc and "мелкий" in sc["behindSkip"]
    sc = {"text": "Hook", "layout": "L1", "top": 300}
    sv._text_behind(sc, _shot(), _Seg(), clips, {"pushIn": [1.0, 1.04]}, 3.5, st)
    assert "behind" not in sc and "план хука" in sc["behindSkip"]
    sc = {"text": "Hook", "layout": "L4", "top": 300}
    sv._text_behind(sc, _shot(), _Seg(), clips, {"pushIn": [1.0, 1.04]}, 2.0, st)
    assert "раскладка" in sc["behindSkip"]


def test_matte_stability_and_cover():
    a = np.full((960, 540), -5, np.float16)
    a[400:700, 100:400] = 5
    b = a.copy()
    b[400:700, 400:430] = 5                                   # чуть шире — IoU высокий
    c = np.full((960, 540), -5, np.float16)
    c[100:200, 0:50] = 5                                      # прыжок маски
    assert matte.stability([a, b])[0] > 0.9
    assert matte.stability([a, c])[0] < 0.5
    al = np.zeros((1920, 1080), np.float32)
    al[850:, 300:800] = 1
    d = matte.text_depth([al, al], [340, 700, 740, 900, 100], [1.0, 1.0])
    assert abs(d[0] - 0.5) < 0.01
    far = np.zeros_like(al)
    far[850:, 0:200] = 1                                      # чехол сбоку от надписи — на буквы не заходит
    assert matte.text_depth([far], [340, 700, 740, 900, 100])[0] == 0.0


def test_esrgan_check_rejects_color_and_plastic():
    rng = np.random.default_rng(0)
    base = (rng.random((200, 200, 3)) * 80 + 80).astype(np.float32)
    m = np.ones((200, 200), np.float32)
    st = upscale.settings({})
    assert upscale.check(base.copy(), base, m, st)[0]
    tinted = base.copy()
    tinted[..., 2] += 25                                      # краснее
    assert not upscale.check(tinted, base, m, st)[0]
    import cv2
    plastic = cv2.GaussianBlur(base, (0, 0), 3)
    ok, why, _ = upscale.check(plastic, base, m, st)
    assert not ok and "пластик" in why


def test_cover_mask_check_holes_and_size(monkeypatch):
    from covers import segment
    import analyze.pose3d as pose
    hull = np.zeros((1920, 1080), np.uint8)
    hull[600:1400, 300:800] = 1
    monkeypatch.setattr(pose, "case_mask", lambda fr, color: (hull, 0.95))
    case = hull.astype(np.float32)
    ok, _ = segment.mask_check({"case": case}, None, "black")
    assert ok
    holed = case.copy()
    holed[800:1100, 400:700] = 0                              # дыра 22 %
    ok, why = segment.mask_check({"case": holed}, None, "black")
    assert not ok and "дыры" in why
    small = np.zeros_like(case)
    small[600:1000, 300:800] = 1                              # половина рамки
    ok, why = segment.mask_check({"case": small}, None, "black")
    assert not ok and "размеру" in why
