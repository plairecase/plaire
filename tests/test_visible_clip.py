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


def _sg(start=1.0):
    import types
    return types.SimpleNamespace(locked=False, reverse=False, shot_start=0.0, shot_end=6.0, shot_id="f#1",
                                 src_start=start, src_dur=1.5, hdr=False, bbox=None, color="black", name="a")


def test_refine_moves_to_better_moment_nearby(monkeypatch):
    # чехол виден везде; с 1.75 с кадры красивее и резче → сдвиг вперёд (в пределах 1 с)
    tr = [(round(0.125 + i * 0.25, 3), True, 6.0 if 0.125 + i * 0.25 >= 1.75 else 4.0, 5.0, 1.0) for i in range(24)]
    monkeypatch.setattr(visible, "track", lambda *a, **k: tr)
    sg = _sg(1.0)
    r = visible.refine(sg, None)
    assert r["moved"] > 0 and r["better"] >= 0.35 and abs(sg.src_start - 1.0) <= 1.0


def test_refine_keeps_cut_when_no_real_gain(monkeypatch):
    tr = [(round(0.125 + i * 0.25, 3), True, 5.0, 5.0, 1.0) for i in range(24)]
    monkeypatch.setattr(visible, "track", lambda *a, **k: tr)
    sg = _sg(1.0)
    assert visible.refine(sg, None)["moved"] == 0.0 and sg.src_start == 1.0


def test_hook_prefers_motion(monkeypatch):
    tr = [(round(0.125 + i * 0.25, 3), True, 5.0, 5.0, 3.0 if 2.0 <= 0.125 + i * 0.25 <= 3.0 else 0.2)
          for i in range(24)]
    assert visible.quality(tr, 2.0, 3.5, first=True) > visible.quality(tr, 0.5, 2.0, first=True)


def test_caster_alt_need_when_opening_shot_rejected():
    """Тест x16a 17.12: хук с открытием — единственный план с открытием отброшен («чехла не видно») → запасной
    вид кадра (alt: hero_closed), ролик собирается."""
    import types
    from agents import caster
    ctx = types.SimpleNamespace(bad_shots={"op#1"}, rng=__import__("random").Random(0), recent_shots=set(),
                                avoid_first=set(), avoid_segments={})
    mk = lambda sid, st, en: {"shot": {"id": sid, "dur": 5.0, "start": 0, "end": 5,                  # noqa: E731
                                       "vision": {"color": "cognac", "start_state": st, "end_state": en}},
                              "file": {"id": sid.split("#")[0], "name": sid}}
    shots = [mk("op#1", "closed", "open"), mk("hc#1", "closed", "closed")]
    beat = {"n": 1, "beats": [1, 2], "role": "a_introducing_open",
            "shot_need": {"need": "open_action", "alt": ["hero_closed"]}}
    r = caster.cast({"beats": [beat]}, shots, ctx, 0.5, ["cognac"])
    assert r["ok"], r.get("why")
    assert r["chosen"][0]["shot"]["shot"]["id"] == "hc#1"
    r2 = caster.cast({"beats": [{**beat, "shot_need": {"need": "open_action"}}]}, shots, ctx, 0.5, ["cognac"])
    assert not r2["ok"]                                   # без запасного вида — как раньше
