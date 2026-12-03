"""Проверки 03.12: Whisper (слова в музыке) и HyperFrames (готовый ролик) — без самих моделей."""
from pathlib import Path

from audio import lyrics
from qc import hf_check


def test_explicit_words_catch_swears_not_lookalikes():
    assert lyrics.explicit_words("Fucking bitches, cumbersome cockpit, class pass") == ["bitches", "fucking"]
    assert lyrics.explicit_words("hold me close tonight") == []


def test_hf_check_skips_without_hyperframes(monkeypatch):
    monkeypatch.setattr(hf_check.shutil, "which", lambda _: None)
    assert hf_check.check(Path("x.mp4"), {"fps": 30, "clips": [], "screens": []}) == {"skipped": "hyperframes не установлен"}


def test_pick_models_prefers_open_rig_and_skips_clay():
    from render3d.pick import pick_models
    ls = [{"Name": n} for n in ("plaire-case-cognac-brown.glb", "plaire-case-cognac-brown-open-rig.glb",
                               "plaire-case-midnight-black.glb", "plaire-case-clay-open-rig.glb", "plaire-3d-open-rig.md")]
    got = {c: f["Name"] for c, f in pick_models(ls).items()}
    assert got == {"cognac": "plaire-case-cognac-brown-open-rig.glb", "black": "plaire-case-midnight-black.glb"}


def test_sfx_many_but_spaced_and_prioritized():
    """Владелец 04.12: звуков много, но уместных — надписи и акценты, не чаще 1 на 0.35 с, действие важнее."""
    import random
    from audio import mix, sfx_plan
    lib = mix.library([{"Name": n} for n in ("soft whoosh 1.wav", "pop.wav", "tap.wav", "phone tap 1.wav",
                                             "keyboard typing 1.wav", "shutter 1.wav", "shutter clicks 1.wav")])
    assert "shutter clicks 1.wav" in lib["shutter"] and "pop.wav" in lib["pop"]
    props = {"screens": [
        {"from": 0, "durationInFrames": 60, "text": "Hook", "motion": {"enter": {"preset": "settle", "land": 24}}},
        {"from": 60, "durationInFrames": 60, "text": "Two", "motion": {"enter": {"preset": "blur_rise", "land": 20},
                                                                       "accent": {"land": 45}}}]}
    cues = sfx_plan.enrich(props, [{"t": 1.92, "kind": "whoosh"}, {"t": 2.7, "kind": "magnet"}], 30)
    kinds = {c["kind"] for c in cues}
    assert {"pop", "tick"} <= kinds and not any(c["kind"] == "pop" and c["t"] < 1 for c in cues)   # хук — без pop
    out = mix.pick(lib, cues, random.Random(0))
    ts = sorted(c["t"] for c in out)
    assert all(b - a >= 0.35 - 1e-9 for a, b in zip(ts, ts[1:]))
    assert any(c["kind"] == "magnet" for c in out)                          # действие не вытеснено надписью
    assert not any("keyboard" in c["file"] for c in out)
