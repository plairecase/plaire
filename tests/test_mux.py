"""Звук в готовом файле — не меньше 256 кбит/с (audio/mix.mux): на мягкой музыке первый режим кодировщика не добирает."""
from types import SimpleNamespace

import pytest

from audio import mix


def ran(monkeypatch, rates):
    """mux без ffmpeg: rates — сколько бит вышло у каждого прохода. → команды ffmpeg."""
    cmds, left = [], list(rates)

    def fake(cmd, **k):
        if cmd[0] == "ffmpeg":
            cmds.append(cmd)
            return SimpleNamespace(stdout="")
        return SimpleNamespace(stdout="8.5\n" if "format=duration" in cmd else f"{left.pop(0)}\n")
    monkeypatch.setattr(mix, "run_ff", fake)
    return cmds


@pytest.mark.parametrize("rates,passes", [(["323000"], 1), (["256000"], 1), (["252100", "284000"], 2), (["N/A"], 1)])
def test_soft_music_is_written_again_in_the_other_mode(monkeypatch, tmp_path, rates, passes):
    cmds = ran(monkeypatch, rates)
    out = mix.mux(tmp_path / "v.mp4", tmp_path / "a.wav", tmp_path / "o.mp4")
    assert out == tmp_path / "o.mp4" and len(cmds) == passes
    assert "-aac_coder" not in cmds[0]                                                # плотной музыке первый режим лучше
    assert passes == 1 or cmds[1][cmds[1].index("-aac_coder") + 1] == "fast"
    assert all(c[c.index("-b:a") + 1] == "320k" and "-y" in c for c in cmds)
    assert mix.MUX_BPS == 256_000                                                     # порог тот же, что у проверки файла
