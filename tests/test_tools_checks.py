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
