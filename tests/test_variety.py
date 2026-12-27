"""Владелец 22.12: «Используй более разнообразную музыку» — очередь по непохожести, другой кусок, слова, медленные треки."""
import random
import shutil
import subprocess

import numpy as np
import pytest

from audio import lyrics, variety as v
from planner import block2, script_video as sv

A = {"v": v.V, "tempo": 0.1, "low": 0.5, "bright": 0.0, "perc": 0.2, "onsets": 4.0, "timbre": [90, 0, 10, 0, 10, 0, 5, 0]}


def _e(tempo=0.1, dur=60.0, words=(), lang="en", **k):
    return {"dur": dur, "sound": {**A, "tempo": tempo, **k}, "lyrics": {"v": lyrics.V, "lang": lang, "words": [list(w) for w in words]}}


def test_similar_track_waits_and_everyone_gets_a_turn():
    ent = {f"t{i}.mp3": _e(tempo=-0.5 + 0.1 * i, low=0.2 + 0.07 * (i * 5 % 9)) for i in range(9)}
    heard = v.history([{"date": "2026-12-20", "tracks": ["t1.mp3"]}], [{"date": "2026-12-21", "track": "t2.mp3", "start": 8.0}])
    assert [h["track"] for h in heard] == ["t1.mp3", "t2.mp3"] and v.starts(heard, "t2.mp3") == [8.0]
    first, note = v.order(sorted(ent), heard, ent)
    assert v.distance(ent[first[0]]["sound"], ent["t2.mp3"]["sound"]) > 1.0 and "ещё не звучал" in note[first[0]]
    assert first[-2:] == ["t1.mp3", "t2.mp3"]                      # только что звучавшие — в конце
    came = []
    for k in range(27):
        q, _ = v.order(sorted(ent), heard, ent)
        assert q[0] not in came[-4:], came                         # не раньше чем через пять роликов
        near = v.distance(ent[q[0]]["sound"], ent[heard[-1]["track"]]["sound"])
        assert near > 0.3
        came.append(q[0])
        heard.append({"date": f"2027-01-{k + 1:02d}", "track": q[0], "start": None})
    assert set(came[:12]) == set(ent) and min(came.count(n) for n in ent) >= 2      # по кругу проходят все


def test_same_queue_every_time_and_unknown_tracks_are_fine():
    names = ["b.mp3", "a.mp3", "c.mp3"]
    assert v.order(names, [], {})[0] == v.order(names[::-1], [], {})[0] and v.distance(None, A) == 1.2 and v.distance(A, A) == 0


def test_film_music_counts_as_heard_once_per_film(tmp_path):
    p = tmp_path / "heard.json"
    v.film(p, "one", "a.mp3", 24.184, "2026-12-22")
    v.film(p, "two", "b.mp3", 3, "2026-12-22")
    got = v.film(p, "one", "c.mp3", 5, "2026-12-23")
    assert got == [{"date": "2026-12-22", "film": "two", "track": "b.mp3", "start": 3.0},
                   {"date": "2026-12-23", "film": "one", "track": "c.mp3", "start": 5.0}]
    h = v.history([{"date": "2026-12-22", "tracks": ["d.mp3"], "music": [{"track": "d.mp3", "start": 8.5}]}], got)
    assert [x["track"] for x in h] == ["d.mp3", "b.mp3", "c.mp3"] and v.starts(h, "c.mp3") == [5.0] and v.starts(h, "d.mp3") == [8.5]


def test_only_short_tracks_are_unfit_and_swearing_is_fine():
    slur = [(0, 6, "one nigga two"), (12, 14, "three nigga four")]
    ent = {"ok.mp3": _e(), "short.mp3": _e(dur=7.7), "swears.mp3": _e(words=[(0, 60, "oh shit you bitch")]), "slur.mp3": _e(dur=20.0, words=slur),
           "ru.mp3": _e(words=[(0, 9, "раз два три")], lang="ru"), "long.mp3": _e(dur=40.0, words=slur)}
    q = v.order(sorted(ent), [], ent)[0]
    assert set(q[:4]) == {"ok.mp3", "swears.mp3", "ru.mp3", "long.mp3"} and set(q[4:]) == {"short.mp3", "slur.mp3"}
    assert not v.usable(ent["swears.mp3"], False) and v.usable(ent["ru.mp3"], False) and v.usable({}) and not v.usable({"dur": 5.0})


def test_slur_lines_are_bypassed_and_swearing_is_only_reported():
    info = _e(words=[(15, 18, "one shit two"), (30, 33, "three nigga four")])["lyrics"]
    assert lyrics.slurs(info) == [(29.0, 34.0)] and lyrics.slurs(None) == []
    assert lyrics.piece(info, 10.0, 10.0)["swears"] and not lyrics.piece(info, 0.0, 10.0)["swears"]


def test_sung_words_are_kept_even_when_whisper_hears_no_speech():
    seg = lambda t, sure, none: {"start": 0.0, "end": 4.0, "text": t, "avg_logprob": sure, "no_speech_prob": none}   # noqa: E731
    got = lyrics.sung([seg("One two three", -0.24, 0.79), seg("hmm is it", -0.9, 0.7), seg("you", -1.3, 0.0),
                       seg("Thanks for watching!", -0.3, 0.1), seg("♪♪", -0.2, 0.1)])
    assert [w[2] for w in got] == ["One two three"]
    long = lambda t: lyrics.sung([{**seg(t, -0.5, 0.0), "end": 30.0}])                        # noqa: E731
    assert not long("Thank you.") and not long("Okay, okay, okay, okay") and long("oh shit yeah") and long("one two three four five six " * 2)
    info = {"v": 2, "lang": "en", "words": [[0.0, 4.0, "one"], [4.0, 8.0, "two"], [30.0, 33.0, "three"]]}
    assert lyrics.piece(info, 3.0, 3.0)["text"] == "one two" and not lyrics.piece(info, 10.0, 12.0)["vocals"]
    assert "skipped" in lyrics.piece(None, 0, 9) and lyrics.spans(info)[0] == (0.0, 4.0) and lyrics.spans(None) is None


def _beat(path, bpm=120, dur=40.0, loud=None, sr=22050):
    sf = pytest.importorskip("soundfile")
    y = np.zeros(int(sr * dur), np.float32)
    k = (np.exp(-np.linspace(0, 40, 1800)) * np.sin(2 * np.pi * 150 * np.arange(1800) / sr)).astype(np.float32)
    for t in np.arange(0, dur - 0.1, 60 / bpm):
        i = int(t * sr)
        y[i:i + 1800] += (loud(t) if loud else 0.5) * k[:len(y) - i]
    sf.write(path, y, sr)
    return path


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нужен ffmpeg")
def test_music_is_read_whatever_the_file_is_called(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    wav = _beat(tmp_path / "a.wav", dur=30.0)
    m4a, lie = tmp_path / "a.m4a", tmp_path / "b.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", str(m4a)], check=True)
    lie.write_bytes(m4a.read_bytes())                              # AAC под именем .mp3 — два таких трека у владельца
    y, sr = music.load(lie)
    assert abs(len(y) / sr - 30.0) < 0.2 and not music.analyze(lie, 11.5, random.Random(0)).looped
    (tmp_path / "c.mp3").write_bytes(b"not music")
    with pytest.raises(ValueError):
        music.load(tmp_path / "c.mp3")


def test_description_hears_tempo_bass_and_brightness(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    y, sr = music.load(_beat(tmp_path / "d.wav", bpm=120, dur=20.0))
    t = np.arange(len(y)) / sr
    dark, bright = v.describe(y + 0.3 * np.sin(2 * np.pi * 60 * t), sr, 120), v.describe(y + 0.3 * np.sin(2 * np.pi * 5000 * t), sr, 81)
    assert dark["tempo"] == 0 and bright["tempo"] == v.describe(y, sr, 162)["tempo"] == pytest.approx(-0.567, abs=0.002)
    assert dark["low"] > bright["low"] + 0.2 and bright["bright"] > dark["bright"] + 1 and len(dark["timbre"]) == 8
    assert v.distance(dark, bright) > 1.0 and v.distance(dark, dark) == 0


def test_returning_track_plays_another_piece_and_skips_slur_lines(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    p = _beat(tmp_path / "t.wav", dur=60.0, loud=lambda t: 0.9 if 20 <= t < 34 else 0.5)
    a = music.analyze(p, 11.5, random.Random(0))
    b = music.analyze(p, 11.5, random.Random(0), heard=[a.start_s])
    assert abs(a.start_s - b.start_s) >= 0.6 * 12.5 and b.room_s >= 12.5
    c = music.analyze(p, 11.5, random.Random(0), never=[(15.0, 40.0)])
    assert c.start_s + 12.5 <= 15.0 or c.start_s >= 40.0
    with pytest.raises(ValueError):
        music.analyze(p, 11.5, random.Random(0), never=[(0.0, 60.0)])
    gap = [(0.0, 20.0), (30.6, 60.0)]                             # между такими строками меньше запаса, но ролик уместится
    d = music.analyze(p, 11.5, random.Random(0), never=gap, once=True)
    assert d.start_s >= 20.0 and 8.4 <= d.room_s <= 10.6 and d.start_s + d.room_s <= 30.61
    with pytest.raises(ValueError):
        music.analyze(p, 11.5, random.Random(0), never=gap)


def test_short_sound_plays_once_and_never_loops(tmp_path):
    pytest.importorskip("librosa")
    from audio import music
    p = _beat(tmp_path / "s.wav", bpm=129, dur=11.9)
    assert music.analyze(p, 11.5, random.Random(0)).looped                          # шаблонам длины не хватит
    tr = music.analyze(p, 11.5, random.Random(0), once=True)
    assert not tr.looped and 8.4 <= tr.room_s <= 11.9 and tr.beats[0] == 0 and tr.start_s + tr.beats[-1] <= 11.9


def test_song_opens_at_full_voice_not_in_its_swell(tmp_path):
    """27.12: ролик на 10 января шёл с самого начала песни, а она там полсекунды только нарастает."""
    pytest.importorskip("librosa")
    sf = pytest.importorskip("soundfile")
    from audio import music

    def song(name, dur, voice, sr=22050):                         # 120 BPM: удары поверх ровной ноты, громкость — voice(t)
        y, _ = music.load(_beat(tmp_path / name, bpm=120, dur=dur))
        t = np.arange(len(y)) / sr
        sf.write(tmp_path / name, (y + 0.2 * np.sin(2 * np.pi * 220 * t)) * voice(t), sr)
        beats = [round(0.5 * i, 3) for i in range(int(dur * 2) - 1)]
        return lambda seed=0, **kw: music.analyze(tmp_path / name, 11.5, random.Random(seed), neural=True, cache={
            "engine": "beat_this", "beats": beats, "downbeats": beats[::4]}, **kw)
    slow = lambda t: np.where(t < 0.9, 0.3, 1.0)                   # noqa: E731
    tr = song("w.wav", 15.0, slow)(once=True)
    assert tr.start_s == pytest.approx(2.0, abs=0.05) and tr.swell <= music.SWELL_DB and tr.room_s >= 11.5 and tr.beats[0] == 0
    k = song("k.wav", 12.0, slow)(once=True)
    assert k.start_s < 0.1 and k.swell > music.SWELL_DB           # после громкой доли музыки на ролик не хватит — как раньше
    g = song("g.wav", 60.0, lambda t: np.where(t % 4 < 0.6, 0.2, np.where((t > 16) & (t < 40), 1.0, 0.5)))
    assert all(g(i).swell <= music.SWELL_DB and g(i).start_s % 4 == pytest.approx(2.0, abs=0.05) for i in range(4))


BANK = {"id": "x", "max_s": 10.5, "beats": [
    {"n": 1, "role": "hook", "beats": [1, 5], "on_screen": "Now you see condoms."}, {"n": 2, "role": "open_inside", "beats": [6, 9], "on_screen": "Both of them."},
    {"n": 3, "role": "close_click", "beats": [10, 14], "on_screen": "Now you don't."}, {"n": 4, "role": "loop", "beats": [15, 16], "on_screen": ""}]}


def test_slow_track_gets_a_shorter_cut_instead_of_a_rejection():
    unit, bpm = sv.grid_unit([round(60 / 81 * k, 3) for k in range(20)], "medium")
    assert bpm == pytest.approx(81, abs=0.5) and 16 * unit > 10.5
    out = block2.fit_bars(BANK, unit)
    us = [b["beats"][1] - b["beats"][0] + 1 for b in out["beats"]]
    assert sum(us) == 12 and out["beats"][0]["beats"][0] == 1 and [b["on_screen"] for b in out["beats"]] == [b["on_screen"] for b in BANK["beats"]]
    assert all(u * unit >= block2.need_s(b) - 1e-6 for u, b in zip(us[:3], out["beats"])) and us[0] * unit >= 2.0
    assert block2.fit_bars(BANK, 0.5) is BANK and block2.fit_bars({**BANK, "max_s": None}, unit)["beats"] == BANK["beats"]


def test_fast_beat_gets_one_more_bar_so_shots_do_not_flash_by():
    out = block2.fit_bars(BANK, 0.388)                            # 77 BPM: доля пополам — 16 долей всего 6.2 с
    assert [b["beats"] for b in out["beats"]] == [[1, 6], [7, 11], [12, 18], [19, 20]]
    assert block2.fit_bars({**BANK, "max_s": 7.0}, 0.388)["beats"] == BANK["beats"]     # такт не влезает — как был
