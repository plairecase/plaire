"""Спокойная музыка — спокойный ролик (audio/pace, planner/tune): владелец 31.12."""
import copy
import random
from functools import lru_cache

import numpy as np
import pytest

from audio import accents, pace, sfx_plan, variety
from planner import motion, tune
from tests.test_accents import CFG, SR, song, track, tuned
from tests.test_story import studio, take

ST = tune.settings({"music": {"accents": {"enabled": True}, "pace": CFG["music"]["pace"] | {"enabled": True}}})
FEEL = {"calm": -0.8, "medium": 0.0, "energetic": 0.9}
LONG = "cccccc" + "oo" + "i" * 40 + "oooo" + "c" * 12


@lru_cache(None)
def even(bpm):
    y, beats = song(bpm, dur=16.0)
    return accents.chart(y, SR, beats), beats


def video(kind, bpm=120.0, shots=None):
    c, beats = copy.deepcopy(even(bpm))
    c["score"] = [0.9 if i % 2 == 0 else 0.2 for i in range(len(beats))]
    tr = track(c, 0.0, feel={"hits": 2.0, "bpm": bpm, "score": FEEL[kind]})
    return tuned(shots or [take("a", LONG), studio()], tr, ST), tr


def cuts(p):
    return [c["from"] / 30 for c in p.props["clips"] if c["from"]]


# ---------------------------------------------------------------- характер
def test_half_time_hits_are_not_energetic():
    """140 ударов в минуту с редкими мягкими ударами звучат спокойно."""
    y, beats = song(140.0, hits=0.3, every=4)
    d = pace.describe(accents.chart(y, SR, beats), 4.0, 12.0)
    assert d["bpm"] < 80 and pace.kind(d) != "energetic"
    y, beats = song(128.0)
    rng = np.random.default_rng(2)
    for b in beats:                                                                  # тарелочки на каждую половину и четверть
        for k in (0.25, 0.5, 0.75):
            a = int((b + k * 60 / 128) * SR)
            y[a:a + 900] += 0.7 * rng.normal(size=len(y[a:a + 900])).astype("float32") * np.exp(-np.arange(len(y[a:a + 900])) / 150)
    fast = pace.describe(accents.chart(y, SR, beats), 4.0, 12.0)
    assert fast["score"] > d["score"] and pace.kind(fast) == "energetic"


def test_the_character_is_of_the_piece_that_plays():
    y, beats = song(drop=15.0, dur=40.0)
    c = accents.chart(y, SR, beats)
    assert pace.describe(c, 2.0, 11.0) != pace.describe(c, 20.0, 11.0)
    assert pace.describe(None, 0.0, 10.0) is None and pace.kind(None) == "medium"
    assert pace.of_track({}) is None and pace.of_track({"accents": c}) in pace.KINDS


# ---------------------------------------------------------------- один сценарий на разной музыке
def test_energetic_has_more_shots_and_cuts_sooner_than_calm():
    (calm, _), (fast, _) = video("calm"), video("energetic")
    assert cuts(fast)[0] < cuts(calm)[0] and fast.duration_s < calm.duration_s
    assert 2.4 - 0.05 <= cuts(calm)[0] <= 3.2 + 0.05 and calm.duration_s >= 9.4
    assert cuts(fast)[0] <= 2.25 and not calm.extra and fast.extra
    n = len(fast.props["clips"])
    assert tune.split(fast.props, fast.extra) == len(fast.extra)
    assert len(fast.props["clips"]) == n + len(fast.extra) > len(calm.props["clips"])
    assert calm.tuned["kind"] == "calm" and fast.tuned["kind"] == "energetic"
    for p in (calm, fast):
        assert p.checks["reading_time_ok"]


def test_an_early_first_cut_beats_one_more_hit():
    """Проба 31.12: ради одного удара энергичный ролик начинал резать на 2,8 с — позже спокойного."""
    marks = [(5.08, 1.0, "H"), (7.40, 1.0, "H")]
    t = {"marks": marks, "weight": 1.0, "kind": "energetic", "rules": dict(pace.RULES["energetic"]), "room": None}
    unit = 0.4622
    late, early = (tune.layout(t, unit, p, 2, 4) for p in ((6, 5, 5, 4), (4, 5, 7, 4)))
    assert early > late


def test_added_cuts_keep_the_action_and_the_click():
    p, _ = video("energetic")
    whole = [(c["from"], c["from"] + c["durationInFrames"]) for c in p.props["clips"]]
    screens = copy.deepcopy(p.props["screens"])
    shut = next(x["t"] for x in p.sfx if x["kind"] == "magnet")
    tune.split(p.props, p.extra)
    cl = p.props["clips"]
    assert [c["from"] for c in cl][1:] == [c["from"] + c["durationInFrames"] for c in cl][:-1]          # без дыр
    assert (cl[0]["from"], cl[-1]["from"] + cl[-1]["durationInFrames"]) == (whole[0][0], whole[-1][1])
    assert p.props["screens"] == screens                                                               # надпись идёт сквозь склейку
    for a, b in zip(cl, cl[1:]):
        if not b.get("part"):
            continue
        assert b["src"] == a["src"] if "src" in a else True
        assert b["startFrom"] == a["durationInFrames"] and b["same"]                                    # тот же дубль, дальше по времени
        assert min(a["durationInFrames"], b["durationInFrames"]) >= tune.PART_S * 30 - 1
        assert abs(b["pushIn"][0] / a["pushIn"][1] - 1) >= tune.PUNCH - 0.002                              # видно склейку, а не дрожь
        assert b["transitionIn"]["type"] == "cut"
        at = b["from"] / 30
        assert not shut - tune.BEFORE_S + 0.02 < at < shut + tune.AFTER_S - 0.02


def test_calm_cuts_are_plain_and_silent():
    p, _ = video("calm")
    r = p.tuned["rules"]
    assert all((c.get("transitionIn") or {}).get("type") in (None, "cut") and not c.get("transitionOut") for c in p.props["clips"][1:])
    sfx = tune.hush(sfx_plan.transitions(p.props, p.sfx, 30), r)
    assert not [x for x in sfx if x["kind"] in ("whoosh", "shutter") and x.get("cut")]
    assert [x for x in sfx if x["kind"] == "magnet"]                                                    # щелчок остаётся
    clips = [{"durationInFrames": 90, "pushIn": [1.0, 1.0]} for _ in range(4)]
    motion.camera(clips, [{}] * 4, 30, random.Random(1), "apple", r["push"])
    assert all(c["pushIn"][1] <= 1.04 + 1e-6 for c in clips)
    loud = [{"t": 2.0, "kind": "whoosh", "cut": 60}]
    assert tune.hush(loud, {}) == loud                                                                 # средний — как всегда


def test_energetic_goes_to_the_logo_with_a_blur():
    p, _ = video("energetic")
    k = next(k for k, c in enumerate(p.props["clips"]) if c.get("pack"))
    assert p.props["clips"][k]["transitionIn"]["type"] in ("zoom_blur", "whip_blur")


def test_report_lines():
    p, tr = video("calm")
    s = tune.pace_line(tr.feel, p.tuned, p.props, 30)
    assert s.startswith("характер: calm (120 BPM, 2,0 атаки/с) → ") and "первая склейка" in s
    b = tune.brief(tune.hits(p.props, tr.marks, p.sfx, 30), "calm")
    assert b["pace"] == "calm" and b["accents"]["of"] == len(cuts(p))
    assert tune.brief(None, None) == {}


# ---------------------------------------------------------------- сценарий просит, музыка ведёт
def test_the_script_only_nudges_the_queue():
    snd = lambda t: {"tempo": t, "low": 0.5, "bright": 0.0, "perc": 0.2, "onsets": 3.0, "timbre": [0.0] * 8}      # noqa: E731
    e = {"last": {"sound": snd(0.0)}, "near": {"sound": snd(0.5)}, "twin": {"sound": snd(0.5)}, "far": {"sound": snd(3.0)}}
    heard = [{"date": "2026-12-30", "track": "last", "start": 0.0}]
    kinds = {"last": "calm", "near": "energetic", "twin": "calm", "far": "energetic"}
    plain, _ = variety.order(list(e), heard, e)
    assert plain == variety.order(list(e), heard, e, True, None, kinds)[0] and plain[:3] == ["far", "near", "twin"]
    asked, _ = variety.order(list(e), heard, e, True, "calm", kinds)
    assert asked[:3] == ["far", "twin", "near"]                      # из похожих — нужный, но самый непохожий всё равно первый


@pytest.mark.parametrize("bpm", [92.0, 104.0, 128.0])
def test_captions_are_readable_at_any_character(bpm):
    for kind in pace.KINDS:
        p, _ = video(kind, bpm, [take("a", LONG), studio(letters="c" * 30)])
        assert p.checks["reading_time_ok"], (kind, bpm)
