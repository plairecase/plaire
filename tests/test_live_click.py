"""Настоящий щелчок магнита (audio/live_click.py): найти момент закрытия в звуке кадра и поставить звук на него."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from audio import live_click, physics


def _shot(clicks, dur=4.0, noise=0.004, seed=3):
    """Звук кадра: ветер и щелчки [(секунда, громкость)]."""
    rng = np.random.default_rng(seed)
    x = noise * rng.standard_normal(int(dur * physics.SR))
    for t, g in clicks:
        n = int(0.012 * physics.SR)
        i = int(t * physics.SR)
        x[i:i + n] += g * rng.standard_normal(n) * np.exp(-np.arange(n) / 120)
    return np.stack([x, x], 1)


def test_finds_the_one_sharp_click(monkeypatch):
    monkeypatch.setattr(physics, "load", lambda p: _shot([(2.3, 0.4)]))
    assert live_click.find("x", 1.0, 3.5) == pytest.approx(2.3, abs=0.003)
    assert live_click.find("x", 2.6, 4.0) is None                           # в куске его нет — только ветер


@pytest.mark.parametrize("clicks", [[], [(1.0, 0.4), (2.0, 0.4)], [(0.03, 0.4)]])
def test_no_guess_without_a_clear_click(monkeypatch, clicks):
    """Тишина, два одинаковых удара (музыка, шаги), удар на самом краю — щелчка «не слышно»."""
    monkeypatch.setattr(physics, "load", lambda p: _shot(clicks, 3.0))
    assert live_click.find("x", 0.0, 3.0) is None


def test_cue_moves_to_the_frame_where_the_case_really_closes(monkeypatch):
    monkeypatch.setattr(physics, "load", lambda p: _shot([(6.9, 0.4)], 9.0))
    seg = [NS(name="a.mov", src_start=0.0, src_dur=2.0), NS(name="b.mov", src_start=6.0, src_dur=1.8)]
    clips = [{"from": 0, "durationInFrames": 60}, {"from": 60, "durationInFrames": 54}]
    cues = [{"t": 0.4, "kind": "whoosh"}, {"t": 2.99, "kind": "magnet"}]
    assert live_click.sync(cues, clips, seg, 30, lambda n: n, log=lambda m: None) == 1
    assert cues[1]["t"] == pytest.approx(2.0 + 0.9, abs=0.004) and cues[0]["t"] == 0.4


def test_click_follows_the_hand_checked_closing(monkeypatch):
    """Дубль просмотрен глазами (qc/seen.json): щелчок — у известного закрытия; закрытия в куске нет — щелчка нет."""
    from qc import seen
    monkeypatch.setattr(seen, "takes", lambda: {
        "a.mov": {"spans": [[0, 4.9, "i"], [4.9, 5.1, "o"], [5.1, 9, "c"]], "shut": [5.03]},
        "open.mov": {"spans": [[0, 9, "e"]]}})
    clip = {"from": 30, "durationInFrames": 90}
    seg = NS(name="a.mov", src_start=3.5, src_dur=3.0)

    def run(sound, sg=seg):
        monkeypatch.setattr(physics, "load", lambda p: sound)
        cues = [{"t": 1.0, "kind": "whoosh"}, {"t": 2.65, "kind": "magnet"}]
        return live_click.sync(cues, [clip], [sg], 30, lambda n: n, log=lambda m: None), cues

    n, cues = run(_shot([(5.06, 0.4), (4.0, 0.9)], 9.0))              # громче — удар по столу за секунду до закрытия
    assert n == 1 and cues[1]["t"] == pytest.approx(1.0 + 5.06 - 3.5, abs=0.004)
    n, cues = run(None)                                               # звука нет — по кадру
    assert n == 1 and cues[1]["t"] == pytest.approx(1.0 + 5.03 - 3.5, abs=0.002)
    n, cues = run(_shot([(5.0, 0.4)], 9.0), NS(name="open.mov", src_start=3.5, src_dur=3.0))
    assert n == 0 and [c["kind"] for c in cues] == ["whoosh"]         # чехол раскрыт весь кусок


def test_3d_and_reversed_shots_keep_their_own_timing(monkeypatch):
    monkeypatch.setattr(physics, "load", lambda p: _shot([(1.2, 0.4)], 3.0))
    clip = {"from": 0, "durationInFrames": 60}
    seg = NS(name="a.mov", src_start=0.5, src_dur=2.0)
    for cue, cl, sg in (({"t": 1.0, "kind": "magnet", "t3d": True}, clip, seg),
                        ({"t": 1.0, "kind": "magnet"}, {**clip, "lib3d": "open_reveal"}, seg),
                        ({"t": 1.0, "kind": "magnet"}, clip, NS(**{**vars(seg), "reverse": True}))):
        assert live_click.sync([cue], [cl], [sg], 30, lambda n: n, log=lambda m: None) == 0 and cue["t"] == 1.0


def test_builds_the_sound_and_the_library_uses_it(monkeypatch, tmp_path):
    import random

    from audio import mix
    monkeypatch.setattr(physics, "load", lambda p: _shot([(1.5, 0.4)], 3.0))
    out = tmp_path / live_click.NAME
    assert live_click.build("x", 1.5, out) and out.stat().st_size > 10_000
    assert not live_click.build("x", 0.6, tmp_path / "no.wav")
    lib = {"click": ["click.wav"], "hit": ["808.wav"], "magnet": [live_click.NAME]}
    got = mix.pick(lib, [{"t": 2.0, "kind": "magnet", "gain_db": -5}], random.Random(1), duration=8,
                   recent={live_click.NAME})
    assert [c["file"] for c in got] == [live_click.NAME]                    # настоящий, без подложенного удара
