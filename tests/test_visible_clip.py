"""Чехол в кадре (16.12): пятно цвета без подтверждения CLIP — не чехол; без CLIP — как раньше (только цвет)."""
import numpy as np

from planner import visible
from qc import case_clip


def _frame(dark: bool):
    fr = np.full((960, 540, 3), 200, np.uint8)
    if dark:
        fr[400:600, 150:390] = 10                      # тёмное плотное пятно (чехол или ложемент коробки)
    return fr


def test_clip_rejects_dark_blob_that_is_not_case(monkeypatch):
    monkeypatch.setattr(case_clip, "p_case", lambda crops: [0.1] * len(crops))
    assert visible.confirm([_frame(True), _frame(False)], "black") == [False, False]


def test_clip_confirms_case(monkeypatch):
    monkeypatch.setattr(case_clip, "p_case", lambda crops: [0.9] * len(crops))
    assert visible.confirm([_frame(True), _frame(False)], "black") == [True, False]


def test_without_clip_colour_only(monkeypatch):
    monkeypatch.setattr(case_clip, "p_case", lambda crops: None)
    assert visible.confirm([_frame(True), _frame(False)], "black") == [True, False]


def test_crop_is_around_blob():
    fr = _frame(True)
    m = np.zeros(fr.shape[:2], np.uint8)
    m[400:600, 150:390] = 1
    c = case_clip.crop_around(fr, m)
    assert c is not None and c.shape[0] >= 200 and c.shape[1] >= 240


def test_caster_skips_bad_shots():
    import types
    from agents import caster
    ctx = types.SimpleNamespace(bad_shots={"x#1"}, rng=__import__("random").Random(0), recent_shots=set(),
                                avoid_first=set(), avoid_segments={})
    r = caster.cast({"beats": [{"n": 1, "beats": [1, 2], "role": "a_fact_single", "shot_need": {"need": "any"}}]},
                    [{"shot": {"id": "x#1", "dur": 5.0, "start": 0, "end": 5}, "file": {"id": "x", "name": "a"},
                      "vision": {"color": "black"}}], ctx, 0.5, ["black"])
    assert not r["ok"]
