"""Сильное начало ролика (владелец 24.12: «давай добавим сильный хук вначале ролика»): чехол открывают в первые полсекунды-секунду,
отъезд камеры и звук садятся на миг, когда видно, что внутри, а первая строка крупнее остальных."""
import numpy as np
import pytest

from agents import bank
from audio import physics, scene_sound, sfx_plan
from planner import block2, rows, script_video as sv
from qc import seen
from render import front

# --- строка ---------------------------------------------------------------------------------------------------------------------
def test_hook_line_is_bigger_and_keeps_its_words():
    for e in bank.items():
        text = e["hook"].replace(" / ", " ")
        for px, broken in rows.hooks(text):
            assert px > rows.BIG and broken.replace(" / ", " ") == text and broken.count(" / ") <= 1, e["id"]
            assert all(rows.width(r.split(), px) <= rows.WIDTH + 1 for r in broken.split(" / ")), (e["id"], px)


def test_most_hooks_of_the_bank_have_a_big_setting():
    big = [e["id"] for e in bank.items() if any(px >= 108 for px, _ in rows.hooks(e["hook"].replace(" / ", " ")))]
    assert len(big) >= 0.8 * len(bank.items())


def test_words_on_screen_scale_with_the_letters():
    a, b = front.words("Hear me out.", 300), front.words("Hear me out.", 300, 138)
    assert [w[0] for w in a] == [w[0] for w in b]
    assert b[-1][3] - 120 == pytest.approx((a[-1][3] - 120) * 1.5, rel=0.02)            # шире
    assert b[0][4] - 300 == pytest.approx((a[0][4] - 300) * 1.5, abs=1)                  # и выше


# --- миг открытия -----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name,go,on", [("IMG_8801.MOV", 1.1, 1.65), ("IMG_1278.mov", 1.15, 1.6), ("IMG_1955.mov", 0.45, 1.2)])
def test_moment_of_opening_comes_from_the_hand_made_marks(name, go, on):
    assert seen.reveal(name, on + 0.1) == pytest.approx((go, on))
    assert seen.reveal(name, on + 1.5) is None and seen.reveal("нет такого", on) is None


def test_every_hook_take_has_a_marked_opening():
    """Без отметок «створка пошла» и «видно, что внутри» отъезд камеры и удар не попадут на открытие."""
    for name in ("IMG_8801.MOV", "IMG_1278.mov", "IMG_1955.mov", "IMG_2007.MOV", "-6741131299191009673.MP4", "IMG_1393.mov~rev.mp4"):
        sp = seen.takes()[name]["spans"]
        ons = [q[0] for p, q in zip(sp, sp[1:]) if p[2] == "o" and q[2] == "i"]
        assert ons and all(seen.reveal(name, on) for on in ons), name


def test_camera_lands_on_the_opening():
    assert sv.reveal(None, 30) == sv.HOOK_REVEAL                                        # не размечено — как было
    r = sv.reveal(0.5, 30)
    assert r["type"] == "punch" and r["reveal"] and r["frames"] == 15 and r["by"] == sv.REVEAL_BY
    assert sv.reveal(0.1, 30)["frames"] == sv.REVEAL_F[0] and sv.reveal(2.0, 30)["frames"] == sv.REVEAL_F[1]


# --- звук -------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("at,seed", [(0.5, 1), (0.75, 2), (0.95, 3)])
def test_opening_sound_grows_and_hits_when_the_inside_is_seen(at, seed):
    x = scene_sound.opening(at, seed)
    assert x.ndim == 2 and x.shape[1] == 2 and np.abs(x).max() == pytest.approx(0.89, abs=0.01)
    w = int(0.02 * physics.SR)
    e = np.sqrt([np.mean(x[i:i + w] ** 2) for i in range(0, len(x) - w, w)])
    assert abs(np.argmax(e) * 0.02 - at) <= 0.05                                        # громче всего — в миг открытия
    third = int(at / 3 / 0.02)
    assert e[:third].mean() < e[third:2 * third].mean() < e[2 * third:3 * third].mean()   # нарастает
    assert np.abs(x[-20:]).max() < 0.02                                                 # не обрывается
    assert np.array_equal(x, scene_sound.opening(at, seed)) and not np.array_equal(x, scene_sound.opening(at, seed + 1))


def test_hook_gets_the_sound_only_when_the_opening_is_known(tmp_path):
    cues = []
    assert scene_sound.hook(cues, [{"from": 0}], tmp_path, "a", log=lambda *_: None) is None and cues == []
    name = scene_sound.hook(cues, [{"from": 0, "opens": 0.6}], tmp_path, "2026-12-27_x", log=lambda *_: None)
    assert (tmp_path / name).exists() and len(cues) == 1
    c = cues[0]
    assert c["t"] == 0.0 and c["kind"] == "scene" and c["accent"] == 0.6 and c["len"] > 1.0
    # это открытие, а не закрытие: щелчка магнита в нём нет, и правило «не больше пяти событий» его не выбрасывает
    more = [{"t": float(t), "kind": "whoosh"} for t in range(2, 9)] + [{"t": 6.5, "kind": "magnet"}]
    kept = block2.events_only(sorted(cues + more, key=lambda x: x["t"]), cap=5)
    assert c in kept and any(x["kind"] == "magnet" for x in kept)


def test_no_second_whoosh_under_the_opening_sound():
    clip = lambda **k: {"from": 0, "durationInFrames": 60, **k}                          # noqa: E731
    props = {"clips": [clip(transitionIn=sv.reveal(0.6, 30), opens=0.6), clip(**{"from": 60}, transitionIn={"type": "cut"})]}
    alone = sfx_plan.transitions(props, [], 30)
    both = sfx_plan.transitions(props, [{"t": 0.0, "kind": "scene", "file": "open_x.wav"}], 30)
    starts = lambda cs: [c for c in cs or [] if c["t"] < 0.3 and c["kind"] == "whoosh"]   # noqa: E731
    assert len(starts(alone)) == 1 and not starts(both)


# --- запас строк ------------------------------------------------------------------------------------------------------------------
def test_new_year_lines_live_only_in_their_days():
    import datetime as dt
    only = [e for e in bank.items() if e.get("only")]
    assert {e["id"] for e in only} >= {"countdown", "newme"}
    for e in only:
        assert all(len(x) == 5 and x[2] == "-" for x in e["only"]) and e["only"][0] <= e["only"][1]
    ids = lambda d: {e["id"] for e in bank.queue({}, d)}                                 # noqa: E731
    assert "countdown" in ids(dt.date(2026, 12, 31)) and "newme" not in ids(dt.date(2026, 12, 31))
    assert "newme" in ids(dt.date(2027, 1, 1)) and "countdown" not in ids(dt.date(2027, 1, 1))
    assert not {"countdown", "newme", "resolution"} & ids(dt.date(2027, 2, 1))


def test_the_best_chain_is_found_whatever_length_fits_first(monkeypatch):
    """25.12: своя сцена одна давала больше, чем граница поиска, и подбор кончался на первой же подошедшей длине — в белых
    перчатках чехол открывался через 1,6 с, хотя с хуком на долю короче — через секунду."""
    from planner import story
    from tests import test_story as S
    shots = [S.take("a", "cccc" + "ooo" + "i" * 14 + "oo" + "c" * 8), S.studio()]
    sc = S.script(take=["a.mov"])
    whole = story.layouts
    for bpm in (96, 128):                                                          # на этих темпах граница и обрывала
        unit = 60.0 / bpm
        got = story.cast(sc, shots, S.ctx(shots), unit, bpm)
        lay = whole(sc, unit, bpm, 1.5, False, True, False)
        each = []
        for x in lay:                                                              # по одной длине: поиску нечего обрывать
            with monkeypatch.context() as m:
                m.setattr(story, "layouts", lambda *a, x=x, **k: [x])
                one = story.cast(sc, shots, S.ctx(shots), unit, bpm)
            each.append(one["score"] if one["ok"] else -99.0)
        assert got["ok"] and got["score"] == max(each), bpm


def test_the_coloured_word_is_the_one_the_line_stands_on():
    """25.12: в «Stop calling it a wallet.» цветом выделялось самое длинное слово, «calling», а смысл — в «wallet»."""
    import datetime as dt
    import json
    import random
    from pathlib import Path

    from planner import motion
    e = next(x for x in bank.items() if x["id"] == "notawallet")
    cfg = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text(encoding="utf-8"))
    sc = bank.script(e, bank.raw(e, cfg, "cognac", "street_hands"), cfg, dt.date(2026, 12, 27))
    assert sc["beats"][0]["accent"] == "wallet" and not any(b.get("accent") for b in sc["beats"][1:])
    screens = [{"text": "Stop calling / it a wallet.", "from": 0, "durationInFrames": 66, "role": "problem_hook", "beatFrames": 15,
                "layout": "L1", "stress": "wallet", "top": 300}]
    motion.assign(screens, "apple", 0.5, 30, random.Random(1), sc["beats"], uniform=True)
    assert motion.words_of(screens[0]["text"])[screens[0]["motion"]["accent"]["word"]] == "wallet."
    for x in bank.items():                                                          # слово стоит в своей строке
        if x.get("accent"):
            i = motion.pick_accent(x["hook"], x["accent"])
            assert x["accent"] in motion.words_of(x["hook"])[i].lower(), x["id"]
