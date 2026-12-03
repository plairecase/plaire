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
