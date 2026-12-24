"""Настоящий щелчок магнита (audio/live_click.py): найти момент закрытия в звуке кадра и поставить звук на него."""
import shutil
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


MAP = {
    "a.mov": {"spans": [[0, 4.9, "i"], [4.9, 5.1, "o"], [5.1, 9, "c"]], "shut": [5.03]},
    "two.mov": {"spans": [[0, 2.0, "i"], [2.0, 4.0, "c"], [4.0, 6.0, "i"], [6.0, 9, "c"]], "shut": [2.0, 6.0]},
    "opens.mov": {"spans": [[0, 3.0, "c"], [3.0, 3.4, "o"], [3.4, 9, "i"]], "shut": []},
    "open.mov": {"spans": [[0, 9, "e"]]}}


@pytest.fixture
def seen_map(monkeypatch):
    from qc import seen
    monkeypatch.setattr(seen, "takes", lambda: MAP)
    monkeypatch.setattr(physics, "load", lambda p: None)


def _sg(name, start, dur, **k):
    return NS(name=name, src_start=start, src_dur=dur, out=k.pop("out", f"clips/{name}"), shot_id=name, **k)


def _run(segs, cues=(), clips=None, props=None, shot_of=None):
    """Ролик из кусков встык, 30 кадров/с → звуки после расстановки щелчков."""
    at, made = 0, []
    for sg in segs:
        n = round(sg.src_dur * 30)
        made.append({"src": sg.out, "from": at, "durationInFrames": n})
        at += n
    out = [dict(c) for c in cues]
    live_click.place(out, {"clips": clips or made, **(props or {})}, segs, 30, lambda n: n, shot_of, log=lambda m: None)
    return out


def _clicks(cues):
    return [c["t"] for c in cues if c.get("shut")]


def test_every_closing_clicks_even_without_a_planned_cue(seen_map):
    """Владелец 22.12: «при каждом закрытии чехла — щелчок» — и второе закрытие, и дубль, где план его не ставил."""
    got = _run([_sg("a.mov", 3.5, 3.0), _sg("two.mov", 1.0, 6.0)], [{"t": 0.4, "kind": "whoosh"}])
    assert _clicks(got) == [pytest.approx(1.53), pytest.approx(3.0 + 1.0), pytest.approx(3.0 + 5.0)]
    assert all(c["force"] and c["kind"] == "magnet" for c in got if c.get("shut")) and got[0]["kind"] == "whoosh"


def test_no_click_when_nothing_closes_on_screen(seen_map):
    """Чехол раскрыт весь кусок, закрытие осталось за склейкой или его не видно под 3D-сценой — щелчка нет."""
    old = {"t": 1.0, "kind": "magnet"}
    assert not _clicks(_run([_sg("open.mov", 3.5, 3.0)], [old]))
    assert _run([_sg("open.mov", 3.5, 3.0)], [old]) == []
    assert not _clicks(_run([_sg("a.mov", 5.0, 3.0)]))                       # створка легла в первом же кадре
    assert not _clicks(_run([_sg("a.mov", 1.0, 3.0)], [old]))
    hidden = {"stages": [{"from": 30, "durationInFrames": 60}]}
    assert not _clicks(_run([_sg("a.mov", 3.5, 3.0)], [old], props=hidden))


def test_slow_motion_split_and_reversed_clips(seen_map):
    assert _clicks(_run([_sg("a.mov", 4.0, 3.0, slow=0.5)])) != _clicks(_run([_sg("a.mov", 4.0, 3.0)]))
    sg = _sg("a.mov", 3.5, 3.0)                                              # один файл клипа, порезанный на два плана
    halves = [{"src": sg.out, "from": 0, "durationInFrames": 30},
              {"src": sg.out, "from": 30, "durationInFrames": 60, "startFrom": 30}]
    assert _clicks(_run([sg], clips=halves)) == [pytest.approx(1.53)]
    back = _sg("opens.mov", 1.5, 3.0, reverse=True)                          # задом наперёд открытие = закрытие
    got = _clicks(_run([back]))
    assert len(got) == 1 and 0 < got[0] < 3.0
    assert not _clicks(_run([_sg("a.mov", 3.5, 3.0, reverse=True)]))         # закрытие задом наперёд = открытие


def test_3d_clips_and_still_frames_do_not_click(seen_map):
    clip = {"src": "clips/a.mov", "from": 0, "durationInFrames": 90}
    assert not _clicks(_run([_sg("a.mov", 3.5, 3.0)], clips=[{**clip, "lib3d": "open_reveal"}]))
    assert not _clicks(_run([_sg("a.mov", 3.5, 3.0)], clips=[{**clip, "freeze": True}]))
    fly = {"t": 1.0, "kind": "magnet", "t3d": True, "gain_db": -6}           # приземление 3D-чехла — свой звук
    got = _run([_sg("open.mov", 3.5, 3.0)], [fly])
    assert len(got) == 1 and got[0]["t3d"] and not got[0].get("shut")


def test_no_library_scene_closes_the_lid():
    """В 3D-сценах чехол только открывают — появится сцена с закрытием, щелчок ей надо поставить в closings."""
    from render3d import library_plan
    names = {s if isinstance(s, str) else s.get("shot") or s.get("id") for s in library_plan.all_shots()}
    assert names and not [n for n in names if n and ("close" in n or "shut" in n)]


def test_new_take_without_a_map_keeps_the_planned_click(monkeypatch):
    """Дубль ещё не просмотрен: закрытие ищем по его звуку, не слышно — щелчок там, где его поставил монтаж."""
    from qc import seen
    monkeypatch.setattr(seen, "takes", lambda: {})
    segs = [_sg("n1.mov", 0.0, 2.0), _sg("n2.mov", 6.0, 1.8)]
    cues = [{"t": 0.4, "kind": "whoosh"}, {"t": 2.99, "kind": "magnet"}]
    monkeypatch.setattr(physics, "load", lambda p: _shot([(6.9, 0.4)], 9.0))
    assert _clicks(_run(segs, cues)) == [pytest.approx(2.9, abs=0.004)]
    monkeypatch.setattr(physics, "load", lambda p: None)
    assert _clicks(_run(segs, cues)) == [2.99]


def test_exact_moment_comes_from_the_sound_of_the_take(monkeypatch):
    from qc import seen
    monkeypatch.setattr(seen, "takes", lambda: MAP)
    monkeypatch.setattr(physics, "load", lambda p: _shot([(5.06, 0.4), (4.0, 0.9)], 9.0))    # громче — удар по столу
    assert _clicks(_run([_sg("a.mov", 3.5, 3.0)])) == [pytest.approx(5.06 - 3.5, abs=0.004)]


def test_the_limit_of_sounds_never_drops_a_closing():
    import random

    from audio import mix, sfx_plan
    from planner import block2
    shut = {"t": 4.0, "kind": "magnet", "gain_db": -7, "force": True, "live": True, "shut": True}
    cues = [{"t": t, "kind": "whoosh", "gain_db": -6, "force": True} for t in (1.0, 2.0, 3.0, 3.8, 5.0, 6.0)]
    assert shut in block2.events_only(cues + [shut], 5)
    lib = {"whoosh": ["w1.wav", "w2.wav"], "magnet": [live_click.NAME], "hit": ["808.wav"]}
    got = mix.pick(lib, cues + [shut], random.Random(1), duration=9)
    assert [c["t"] for c in got if c["file"] == live_click.NAME] == [4.0]
    props = {"clips": [{"from": 0, "durationInFrames": 270}], "screens": [], "durationInFrames": 270}
    assert any(c.get("shut") for c in sfx_plan.enrich(props, [shut], 30, hard_stop=(3.8, 4.4)))


def _music(level, seed=1, dur=8.0):
    """Музыка: ровный фон и хлопки каждые полсекунды (в том числе ровно на щелчке)."""
    rng, n = np.random.default_rng(seed), int(dur * physics.SR)
    x = 0.12 * rng.standard_normal(n)
    for k in range(int(dur * 2)):
        i = int(k * 0.5 * physics.SR)
        x[i:i + 2400] += rng.standard_normal(2400) * np.exp(-np.arange(2400) / 500)
    return level * np.stack([x, x], 1) / np.abs(x).max()


def _click(tmp_path):
    n = int(0.03 * physics.SR)
    real = np.random.default_rng(5).standard_normal(n) * np.exp(-np.arange(n) / 160)
    live_click.write(real / np.abs(real).max(), tmp_path / live_click.NAME)


@pytest.mark.parametrize("level", [0.05, 0.3, 0.99])
def test_level_of_the_click_follows_the_track(tmp_path, monkeypatch, level):
    """Владелец 22.12: «иногда его перебивает музыка» — треки отличаются на 13 дБ, щелчок стоял на одном уровне."""
    import wave

    def load(p):                                                             # на машине проверок нет ffmpeg
        with wave.open(str(p)) as w:
            return np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()) / 32768.0
    monkeypatch.setattr(physics, "load", load)
    _click(tmp_path)
    music = _music(level)
    cue = {"t": 4.0, "kind": "magnet", "gain_db": live_click.GAIN, "file": live_click.NAME, "shut": True}
    other = {"t": 1.0, "kind": "whoosh", "gain_db": -6, "file": "w.wav"}
    (got, same), bed = live_click.over_music([cue, other], music, tmp_path, log=lambda m: None)
    assert same == other
    x = load(tmp_path / (got.get("wav") or live_click.NAME)) * 10 ** (got["gain_db"] / 20)
    peak = 20 * np.log10(np.abs(x).max()) - 14 - physics.lufs(music)         # каким он будет в ролике −14 LUFS
    assert peak <= live_click.PEAK + 0.1                                     # ограничителю пиков нечего прижимать
    i = int(4.0 * physics.SR)
    bed = bed.copy()
    bed[i:i + len(x)] += x[:len(bed) - i]
    b = live_click._Band(bed)
    assert max(b.at(t) for t in np.arange(3.99, 4.05, 0.004)) > live_click._Band(music).hit(4.0)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
@pytest.mark.parametrize("level", [0.05, 0.3, 0.99])
def test_click_is_louder_than_the_music_in_the_finished_sound(tmp_path, level):
    from audio import mix, music
    _click(tmp_path)
    physics.write(_music(level), tmp_path / "track.wav")
    cue = {"t": 4.0, "kind": "magnet", "gain_db": live_click.GAIN, "file": live_click.NAME, "shut": True}
    got = music.render(music.Track(file="t", title="t", bpm=120, start_s=0.0), tmp_path / "track.wav", [cue], tmp_path,
                       7.0, tmp_path / "out.wav")
    assert got["clicks"][0]["over"] >= 2                  # цель — OVER_HIT; превью на 30.12: ограничитель оставил от неё 0 дБ
    assert got["lufs"] == pytest.approx(-14, abs=0.6) and got["true_peak"] <= -1.0
    m = mix._measure(tmp_path / "out.wav")
    assert float(m["input_i"]) == pytest.approx(got["lufs"], abs=0.05)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
@pytest.mark.parametrize("level", [0.05, 0.3, 0.99])
def test_main_hit_of_a_3d_scene_stands_level_with_the_beat(tmp_path, level):
    """Удар 3D-сцены стоит на бите музыки: на любом треке он почти вровень с её ударами, но не громче щелчка."""
    from audio import scene_sound
    x = scene_sound.track("sc_mo_stack", 0.2, 2.0)
    physics.write(x, tmp_path / "scene.wav")
    at = scene_sound.main_hit("sc_mo_stack", 0.2, 2.0)
    assert at == pytest.approx(1.28 - 0.2, abs=0.03)
    music = _music(level)
    cue = {"t": 3.0, "kind": "scene", "gain_db": -4.0, "file": "scene.wav", "accent": at, "over": -1.0}
    (got,), bed = live_click.over_music([cue], music, tmp_path, log=lambda m: None)
    band = live_click._Band(music, live_click.TAP_BAND)
    own = live_click._Band(physics.load(tmp_path / "scene.wav") * 10 ** (got["gain_db"] / 20), live_click.TAP_BAND)
    hit = max(own.at(at + d) for d in np.arange(-0.01, 0.03, 0.005))
    beat = max(band.hit(3.0 + at), max(band.at(3.0 + at + d) for d in np.arange(-0.02, 0.07, 0.01)) - live_click.DIP_DB)
    assert -1.3 <= hit - beat <= -0.7
    assert len(bed) == len(music) and not np.allclose(bed, music)                 # музыка на миг уступает


def test_music_keeps_its_level_around_the_click(tmp_path):
    """Уступка музыки — сотые доли секунды: через 0,2 с до и после щелчка она та же (владелец 04.12: «волнами»)."""
    d = live_click._dip(physics.SR * 2, 1.0)
    at = lambda t: float(d[int(t * physics.SR)])                             # noqa: E731
    assert at(1.02) == pytest.approx(10 ** (-live_click.DIP_DB / 20), abs=0.01)
    assert at(0.8) == pytest.approx(1.0) and at(1.25) > 0.99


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
