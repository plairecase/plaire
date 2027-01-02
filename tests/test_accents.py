"""Музыка под переходы (audio/accents, planner/tune): владелец 31.12 «хочу чтобы музыка попадала под переходы»."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from audio import accents, pace
from audio.music import Track
from planner import script_video, trial, tune
from tests.test_story import WHOLE, build, ctx, script, studio, take

CFG = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text(encoding="utf-8"))
SR = 22050


def song(bpm=120.0, dur=30.0, drop=None, hits=1.0, quiet=0.12, every=1):
    """Трек с тихим ударом на доле; с секунды drop вступает бас и громкие удары. → (звук, доли)."""
    y, ib, rng = np.zeros(int(dur * SR)), 60.0 / bpm, np.random.default_rng(1)
    t = np.arange(int(0.12 * SR)) / SR
    beats = [round(i * ib, 4) for i in range(int(dur / ib))]
    for i, b in enumerate(beats):
        loud = drop is not None and b >= drop - 1e-3
        if i % every == 0 or loud:
            a, k = int(b * SR), (hits if loud or drop is None else quiet)
            y[a:a + len(t)] += k * rng.normal(size=len(t))[:len(y) - a] * np.exp(-t * 60)[:len(y) - a]
    if drop is not None:
        a = int(drop * SR)
        y[a:] += 0.6 * np.sin(2 * np.pi * 55 * np.arange(len(y) - a) / SR)
    y += 0.02 * np.sin(2 * np.pi * 440 * np.arange(len(y)) / SR)
    return (y / np.abs(y).max()).astype(np.float32), beats


def track(chart, start=0.0, need=12.5, down=4, feel=None):
    rel = [round(b - start, 3) for b in chart["beats"] if start - 0.02 <= b < start + need]
    return Track("x.mp3", "x", 60.0 / (rel[1] - rel[0]), start, rel, rel[::down], room_s=30.0, marks=accents.piece(chart, start, need),
                 feel=feel or pace.describe(chart, start, need))


def tuned(shots, tr, st, sc=None):
    c = ctx(shots)
    c.tune = st
    return script_video.build(c, sc or script(), tr, motion_on=True)


ONLY = {"weight": 1.0, "pace": None}


# ---------------------------------------------------------------- карта ударов
def test_a_beat_on_the_border_has_a_name():
    """Оценка 0,498 в карте — 0,5, «удар», а вид был «.»: строка отчёта падала, и ролик на этом треке не собирался (проба 2.01)."""
    marks = accents.piece({"beats": [0.0, 0.5, 1.0], "score": [0.3, 0.5, 0.8], "kind": "..D"}, 0.0, 9.0)
    assert [m[2] for m in marks] == [".", "H", "D"] and [m[1] for m in marks] == [0.3, 0.5, 0.8]
    h = tune.hits({"clips": [{"from": 0, "durationInFrames": 15}, {"from": 15, "durationInFrames": 15, "pack": True}]}, marks, [], 30)
    assert tune.met(h) and "1 из 1 на акцентах" in tune.line(h)
    assert accents._kind(round(0.498, 2), 0.0, (0.0, 0.0, 0.0)) == "H"


def test_the_drop_is_found_where_it_is():
    y, beats = song(drop=12.0)
    c = accents.chart(y, SR, beats)
    k = beats.index(12.0)
    assert c["score"][k] >= accents.STRONG and c["kind"][k] in "DL"
    assert max(range(4, len(beats) - 8), key=lambda i: c["score"][i]) == k          # сильнее всех остальных
    assert accents.fits(json.loads(json.dumps(c)), beats) and not accents.fits({**c, "v": -1}, beats)
    assert not accents.fits(c, [b + 0.4 for b in beats])                             # сетку пересчитали — карта старая


def test_music_that_steps_back_is_a_break():
    y, beats = song(drop=12.0)
    c = accents.chart(y[::-1].copy(), SR, beats)                                     # задом наперёд: громко, потом тихо
    near = [c["kind"][i] for i, b in enumerate(beats) if 17.0 <= b <= 19.0]
    assert "B" in near and "D" not in near


def test_an_even_track_has_no_drop():
    y, beats = song()
    assert "D" not in accents.chart(y, SR, beats)["kind"][4:-4]


# ---------------------------------------------------------------- склейка на логотип — в самый сильный удар
@pytest.mark.parametrize("at", [6.0, 7.0])
def test_the_packshot_lands_on_the_drop(at):
    y, beats = song(drop=12.0)
    tr = track(accents.chart(y, SR, beats), start=12.0 - at)
    p = tuned([take("a", WHOLE), studio()], tr, ONLY)
    pack = next(c for c in p.props["clips"] if c.get("pack"))
    assert abs(pack["from"] / 30 - at) <= 1 / 30 + 1e-6
    h = tune.hits(p.props, tr.marks, p.sfx, 30)
    assert h["pack"] and "drop" in tune.line(h) or "lift" in tune.line(h)


def test_the_best_piece_of_the_track_plays():
    """Первый кусок без ударов, второй — с дропом под логотип: играет второй, и трек теперь начинается с него."""
    y, beats = song(drop=20.0, dur=40.0)
    c = accents.chart(y, SR, beats)
    tr, good = track(c, 2.0), track(c, 14.0)
    tr.others, tr.why = [good], "ещё не звучал"
    p = tuned([take("a", WHOLE), studio()], tr, ONLY)
    assert tr.start_s == 14.0 and tr.why == "ещё не звучал" and tr.beats == good.beats
    assert tune.met(tune.hits(p.props, tr.marks, p.sfx, 30))


def test_a_cut_is_on_the_accent_only_within_one_frame():
    marks = [(2.0, 0.9, "H"), (4.0, 0.4, "H"), (6.0, 1.0, "D")]
    clips = [{"from": 0, "durationInFrames": 61}, {"from": 61, "durationInFrames": 59}, {"from": 120, "durationInFrames": 60},
             {"from": 180, "durationInFrames": 60, "pack": True}]
    h = tune.hits({"clips": clips}, marks, [], 30)
    assert [c[3] for c in h["cuts"]] == [True, False, True] and h["pack"] and tune.met(h)
    assert tune.line(h) == "музыка и переходы: 2 из 3 на акцентах (2,0 с hit · 4,0 с мимо удара · 6,0 с drop)"
    late = tune.hits({"clips": clips}, marks, [], 30, late=0.08)                     # звук в файле опоздал на 2.5 кадра
    assert not late["pack"] and not tune.met(late)


def test_the_words_stay_readable_whatever_the_music_does():
    y, beats = song(drop=12.0)
    c = accents.chart(y, SR, beats)
    for start in (5.0, 6.0, 7.5):
        p = tuned([take("a", WHOLE), studio()], track(c, start), {"weight": 5.0, "pace": None})
        assert p.checks["reading_time_ok"]


# ---------------------------------------------------------------- выключено — ничего не меняется
def test_switched_off_builds_the_same_video():
    y, beats = song(drop=12.0)
    c = accents.chart(y, SR, beats)
    was = track(c, 5.0)
    was.marks = was.feel = None
    now = track(c, 5.0)
    now.others = [track(c, 7.0)]
    a, b = (tuned([take("a", WHOLE), studio()], t, None) for t in (was, now))
    assert a.props == b.props and a.sfx == b.sfx and now.start_s == 5.0
    assert not getattr(b, "tuned", None) and not getattr(b, "extra", None)


def test_only_trials_use_it_until_the_owner_says_so():
    """config: enabled — только по слову владельца; preview — только пробы, превью по датам собирают ролики к выходу."""
    m = CFG["music"]
    assert m["accents"]["preview"] and m["pace"]["preview"]
    off = copy.deepcopy(CFG)
    off["music"]["accents"]["enabled"] = off["music"]["pace"]["enabled"] = False
    assert tune.settings(off) is None and tune.settings(off, True)["weight"] == m["accent_weight"]
    assert set(tune.settings(off, True)["pace"]) == {"edges", *pace.KINDS}
    assert tune.settings({}) is None and tune.settings({}, True) is None
    one = copy.deepcopy(off)
    one["music"]["accents"]["enabled"] = True                                        # включаются по отдельности
    assert tune.settings(one) == {"weight": m["accent_weight"], "pace": None}


def test_a_trial_plays_only_the_music_it_asked_for():
    y, beats = song(drop=12.0)
    tr = track(accents.chart(y, SR, beats), 5.0, feel={"hits": 1.0, "bpm": 80, "score": -0.9})
    st = tune.settings(CFG, True)
    assert [i for i, _ in tune.asked(tr, {**st, "only": "calm"})] == [0] == [i for i, _ in tune.asked(tr, st)]
    with pytest.raises(script_video.ScriptError, match="не того характера"):
        tuned([take("a", WHOLE), studio()], tr, {**st, "only": "energetic"})


def test_a_short_track_gets_a_video_that_fits():
    y, beats = song(drop=12.0)
    tr = track(accents.chart(y, SR, beats), 5.0)
    tr.room_s = 8.6
    p = tuned([take("a", WHOLE), studio()], tr, ONLY)
    assert p.tuned and p.duration_s <= 8.7


def test_a_trial_is_one_script_on_several_tracks():
    from scripts import make_videos as mv
    arg, preview = mv.split_preview("preview:try:phone@black_desk:calm,Song")
    t = trial.parse(arg)
    assert preview and t == {"bank": "phone", "scene": "black_desk", "tracks": ["calm", "Song"]}
    assert mv.agents_source(arg) == "try" and mv.preview_day(arg) is None            # без даты: в выпуск не попадает
    assert trial.parse("try:phone")["tracks"] == list(pace.KINDS)
    assert trial.parse("agents:2027-01-05") is None and trial.parse(None) is None
    two = trial.scripts(t, {"id": "s", "beats": [1]})
    assert [x["try_track"] for x in two] == ["calm", "Song"] and len({x["id"] for x in two}) == 2
    assert all(x["compare_group"] and x["beats"] == [1] for x in two)
    kinds = {"a.mp3": "energetic", "b song.mp3": "calm", "c.mp3": "calm"}
    assert trial.queue("calm", list(kinds), kinds) == ["b song.mp3", "c.mp3"]
    assert trial.queue("Song", list(kinds), kinds) == ["b song.mp3"]
    assert trial.pinned("Song", ["b song.mp3"]) == ["b song.mp3"]                     # назвали трек — играет он, и только он
    assert trial.pinned("calm", ["b song.mp3", "c.mp3"]) == [] == trial.pinned(None, [])
    with pytest.raises(ValueError, match="нет"):
        trial.pinned("nope", [])


def test_a_trial_stays_in_the_scene_it_names():
    """1.01: пара «машина, старое начало — машина, новое» собралась в машине и у экрана."""
    assert all(x["stay"] for x in trial.scripts({"scene": "car", "tracks": ["calm"]}, {"id": "s"}))
    assert "stay" not in trial.scripts({"scene": None, "tracks": ["calm"]}, {"id": "s"})[0]
    shots = [take("car", WHOLE, box=(0.02, 0.9)), take("desk", WHOLE), studio()]              # в машине надписи тесно
    hook = lambda **k: build(shots, script(take=["car.mov"], **k)).segments[0].name                               # noqa: E731
    assert hook() == "desk.mov" and hook(stay=True) == "car.mov"
    with pytest.raises(script_video.ScriptError, match="нет дубля"):
        build(shots[1:], script(take=["car.mov"], stay=True))


def test_the_file_is_checked_not_the_plan(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("нет ffmpeg")
    import soundfile as sf
    rng = np.random.default_rng(3)
    y = np.zeros(20 * SR, np.float32)
    for t in np.cumsum(rng.uniform(0.2, 0.7, 40)):
        a = int(t * SR)
        if a + 2000 < len(y):
            y[a:a + 2000] += rng.normal(size=2000).astype(np.float32) * np.exp(-np.arange(2000) / 300)
    sf.write(tmp_path / "x.wav", np.concatenate([np.zeros(int(0.06 * SR), np.float32), y[4 * SR:14 * SR]]) * 0.3, SR)
    assert abs(accents.lag(tmp_path / "x.wav", y, SR, 4.0, 9.0) - 0.06) <= 0.004
