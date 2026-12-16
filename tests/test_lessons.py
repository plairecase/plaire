"""Обучение на своих ошибках (16.12): доли ошибок проверки → поправки подбора кадров."""
from agents.lessons import rates, shot_bonus
from qc import vision_check


def test_rates_need_history():
    assert rates([{"failed": ["x"]}]) == {}
    r = rates([{"failed": ["first_2s_has_motion"]}, {"failed": []}, {"failed": ["first_2s_has_motion"]}, {"failed": []}])
    assert r == {"first_2s_has_motion": 0.5}


def test_first_shot_prefers_motion_more_after_lessons():
    moving, still = {"action": "open", "hands": "bare"}, {"action": "static", "hands": "none"}
    assert shot_bonus({}, moving, True, 0.5) > shot_bonus({}, still, True, 0.5)
    gap0 = shot_bonus({}, moving, True, 0.5) - shot_bonus({}, still, True, 0.5)
    gap1 = shot_bonus({"first_2s_has_motion": 0.5}, moving, True, 0.5) - shot_bonus({"first_2s_has_motion": 0.5}, still, True, 0.5)
    assert gap1 > gap0
    assert shot_bonus({}, still, False, 0.5) == 0.0


def test_relaxed_keys_are_advisory(monkeypatch):
    import types
    resp = types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text='{"text_readable": true, '
        '"text_not_cut": true, "case_visible": true, "no_black_endcard": true, "shots_feel_continuous": false, '
        '"text_matches_shot": true, "one_location": false, "first_frame_explains_product": true, '
        '"hook_states_benefit": false, "first_2s_has_motion": true, "empty_background_ratio": 0.2, '
        '"looks_like_ad": false, "looks_cheap": false, "issues": []}')], usage=None)
    client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **k: resp)))
    import tempfile, pathlib
    f = pathlib.Path(tempfile.mkdtemp()) / "s.jpg"
    f.write_bytes(b"x")
    r = vision_check._check_once(f, "organic", client, None, "", {"one_location", "shots_feel_continuous",
                                                                   "hook_states_benefit"}, True)
    assert r["pass"] and set(r["advisory"]) == {"one_location", "shots_feel_continuous", "hook_states_benefit"}
