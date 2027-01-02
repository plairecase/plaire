"""Кошелёк → чехол (planner/problem): первая секунда — проблема зрителя настоящей съёмкой, потом склейка на чехол.

Бриф владельца 01.01.2027, раздел 5: «кошелёк с презервативом будет как случайные видео, которые агенты будут собирать, но должны
оставаться видео и без кошелька с деньгами». Съёмки ещё нет: начала здесь выдуманы, в qc/seen.json их ноль.
"""
import copy
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pytest

from agents import bank, checks, critic, evening, scenes, writer
from audio import scene_sound, sfx_plan
from planner import first, posted, problem, proof, scheme, script_video, story, trial, tune
from qc import claims, seen
from scripts import make_videos as mv
from tests.test_scheme import made
from tests.test_story import WHOLE, script, studio, take

CFG = json.loads((Path(__file__).parents[1] / "config.json").read_text(encoding="utf-8"))
ON = {**CFG, "first_second": {**CFG["first_second"], "enabled": True}}
DAY = dt.date(2027, 1, 20)
BAR = {"scheme": "problem", "id": "wallet_bar", "start": 1.0, "end": 4.0, "what": ["wallet"], "top": 0.36,
       "see": "a hand opens a stuffed wallet, a condom sticks out between the cards"}
JEANS = {"scheme": "problem", "id": "pocket_jeans", "start": 5.0, "end": 8.0, "what": ["pocket", "keys"], "top": 0.4,
         "see": "a hand pulls keys and a condom out of a jeans pocket"}
ASK = "Condoms in / your wallet?"
EYE = {"spans": [[0.0, 1.55, "c"], [1.55, 2.0, "o"], [2.0, 7.0, "i"], [7.0, 8.0, "o"], [8.0, 11.0, "c"]], "who": "car", "stage": {"id": "car"}}


@pytest.fixture(autouse=True)
def as_it_was():
    was = copy.deepcopy(first.STATE), dict(scheme.STATE)
    scheme.use(ON)
    assert first.use(ON)
    yield
    for x, y in zip((first.STATE, scheme.STATE), was):
        x.clear()
        x.update(y)


def film(monkeypatch, *marks, **more):
    """Начала marks в файле wallet.mov и размеченный дубль a.mov, где чехол открывают."""
    t = {"wallet.mov": {"who": "wallet", "openings": list(marks)}, "a.mov": EYE, **more}
    monkeypatch.setattr(seen, "takes", lambda: t)
    return t


def many(monkeypatch, n=8):
    return film(monkeypatch, *({**BAR, "id": f"w{i}", "start": 3.0 * i, "end": 3.0 * i + 2.5} for i in range(1, n + 1)))


def opening(mark):
    """План начала, как его отдаёт seen.openings."""
    return {"file": {"id": "wf", "name": "wallet.mov", "probe": {"hdr": False}},
            "shot": {"id": f"wf#{mark['start']:.2f}-{mark['end']:.2f}", "start": mark["start"], "end": mark["end"], "dur": mark["end"] - mark["start"],
                     "scheme": "problem", "mark": mark, "no_hook": True, "eye": True, "frame": "full", "anchor": None, "metrics": {},
                     "vision": {"setting": "table", "case_bbox": None, "focus_ok": True}}}


def ready(monkeypatch, *marks, hook=ASK, opener="wallet_bar", **k):
    film(monkeypatch, *(marks or (BAR, JEANS)))
    shots = [take("a", WHOLE), *map(opening, marks or (BAR, JEANS)), studio()]
    return shots, script(hook=hook, problem=True, opener=opener, **k)


def was(days, *on):
    """Память: ролики за дни days (сдвиг от DAY), у дней on — начало с кошелька."""
    return [{"date": (DAY + dt.timedelta(days=k)).isoformat(), "first": {"place": "car", **({"opener": dict(on)[k]} if k in dict(on) else {})}} for k in days]


# ------------------------------------------------------------------ съёмки нет — ничего не меняется
def test_sleeps_until_there_is_footage():
    assert problem.stock() == [] and not problem.live()
    assert problem.offer([], DAY, True) == [] and problem.turn([], DAY, True) in (True, False)
    assert CFG["first_second"]["problem_share"] == 0.33 and CFG["first_second"]["problem_max_7_days"] == 3
    brief = {"date": "2027-01-20", "openers": [], "problem": True}
    assert "opener" not in json.dumps(writer.schema(CFG, brief)) and "first second is filmed" not in writer.dynamic_prompt(brief)
    assert writer.schema(CFG, brief) == writer.schema(CFG)


def test_switched_off_with_the_rest_of_the_first_second(monkeypatch):
    many(monkeypatch)
    assert problem.live()
    first.use(CFG)
    assert not problem.live() and problem.offer([], DAY, True) == []
    shots, sc = ready(monkeypatch)
    p = made(shots, sc)
    assert getattr(p, "opener", None) is None and p.props["clips"][0]["from"] == 0


# ------------------------------------------------------------------ какой сегодня день
def year(monkeypatch, start, n=60, stock=8):
    many(monkeypatch, stock)
    days, mem, out = [], {}, []
    for k in range(n):
        d = start + dt.timedelta(days=k)
        pain = bank.problem_turn(ON, mem, days, d)
        got = problem.offer(days, d, pain, mem)
        assert [x["id"] for x in problem.offer(days, d, pain, mem)] == [x["id"] for x in got]                     # тот же день — тот же выбор
        op = got[0]["id"] if got else None
        out.append((bool(pain), op))
        mem = bank.remember(mem, None, {"id": "x", "problem": bool(pain), "opener": op}, d)
        days.append({"date": d.isoformat(), "first": {"place": "car", **({"opener": op} if op else {})}})
    return out


@pytest.mark.parametrize("shift", range(0, 300, 23))
def test_about_every_third_video_and_never_two_in_a_row(monkeypatch, shift):
    got = year(monkeypatch, dt.date(2027, 1, 13) + dt.timedelta(days=shift))
    on = [bool(op) for _, op in got]
    assert 0.25 <= sum(on) / 60 <= 0.40
    assert not any(a and b for a, b in zip(on, on[1:]))
    assert all(sum(on[i:i + 7]) <= 3 for i in range(54))
    assert all(pain for pain, op in got if op)                              # кошелёк — только под текст с проблемы
    ids = [op for _, op in got]
    assert all(ids[i] not in ids[i + 1:i + 15] for i in range(60) if ids[i])              # одно начало — раз в две недели
    gaps = {b - a for a, b in zip([i for i, x in enumerate(on) if x], [i for i, x in enumerate(on) if x][1:])}
    assert len(gaps) >= 2                                                   # дни не по расписанию


def test_share_is_one_number_in_config(monkeypatch):
    got = {}
    for share in (0.0, 0.15, 0.33):
        first.STATE["set"]["problem_share"] = share
        got[share] = sum(bool(op) for _, op in year(monkeypatch, dt.date(2027, 2, 1)))
    assert got[0.0] == 0 < got[0.15] < got[0.33]


def test_neighbours_count_on_both_sides_even_if_only_assigned(monkeypatch):
    many(monkeypatch)
    monkeypatch.setattr(problem, "_dice", lambda *a: 0.0)                    # день выпал бы всегда
    assert problem.turn([], DAY, True) and not problem.turn([], DAY, False)
    assert not problem.turn(was([1], (1, "w1")), DAY, True)                 # завтрашний уже назначен
    assert not problem.turn([], DAY, True, {"openers": {(DAY - dt.timedelta(days=1)).isoformat(): "w2"}})           # вчерашний ещё не собран
    assert not problem.turn(was([-6, -4, -2], (-6, "w1"), (-4, "w2"), (-2, "w3")), DAY, True)
    assert problem.turn(was([-7, -4, -2], (-7, "w1"), (-4, "w2"), (-2, "w3")), DAY, True)
    assert not problem.turn(was([-4, -2, 2], (-4, "w1"), (-2, "w2"), (2, "w3")), DAY, True)                         # семь дней — с любого
    assert problem.turn(was([0], (0, "w1")), DAY, True)                     # сам этот день — не сосед: переделываем его же


def test_each_opening_rests_two_weeks_and_an_empty_stock_means_an_ordinary_video(monkeypatch):
    many(monkeypatch, 2)
    monkeypatch.setattr(problem, "_dice", lambda *a: 0.0)
    assert {x["id"] for x in problem.offer([], DAY, True)} == {"w1", "w2"}
    assert [x["id"] for x in problem.offer(was([-14], (-14, "w1")), DAY, True)] == ["w2"]
    assert {x["id"] for x in problem.offer(was([-15], (-15, "w1")), DAY, True)} == {"w1", "w2"}
    both = was([-9, -4], (-9, "w1"), (-4, "w2"))
    assert problem.turn(both, DAY, True) and problem.offer(both, DAY, True) == []


def test_morning_drops_the_wallet_if_the_neighbours_have_changed(monkeypatch):
    many(monkeypatch)
    sc = {"opener": "w1"}
    assert problem.late(sc, [], DAY) == "" == problem.late({}, was([-1], (-1, "w1")), DAY)
    assert "отдыхает" in problem.late(sc, was([-5], (-5, "w1")), DAY)
    assert "соседний" in problem.late(sc, was([-1], (-1, "w2")), DAY)
    assert "больше нет" in problem.late({"opener": "gone"}, [], DAY)


# ------------------------------------------------------------------ библиотека начал
def test_one_long_file_holds_many_openings(monkeypatch):
    film(monkeypatch, BAR, JEANS, {**BAR, "id": "wallet_bed", "start": 20.0, "end": 23.0})
    assert [(x["id"], x["n"], x["kind"]) for x in problem.stock()] == [("pocket_jeans", 1, "pocket"), ("wallet_bar", 1, "wallet"), ("wallet_bed", 2, "wallet")]
    assert problem.only("wallet.mov") and not problem.only("a.mov") and not problem.only("nope.mov")
    f = {"id": "wf", "name": "wallet.mov", "probe": {"duration": 30.0}, "shots": [{"id": "wf#0", "start": 0, "end": 30, "metrics": {}, "vision": {}}]}
    got = seen.openings(f)
    assert [s["shot"]["mark"]["id"] for s in got] == ["wallet_bar", "pocket_jeans", "wallet_bed"] and all(s["shot"]["scheme"] == "problem" for s in got)
    assert scenes.every([*got, take("a", WHOLE, color="black")]) == scenes.every([take("a", WHOLE, color="black")])            # кошелёк — не сцена с чехлом


def test_wallet_footage_never_gets_into_ordinary_videos(monkeypatch):
    film(monkeypatch, BAR)
    f = lambda n: {"id": n, "name": f"{n}.mov", "size": len(n), "probe": {"duration": 9.0}, "shots": [      # noqa: E731
        {"id": f"{n}#0", "start": 0.0, "end": 9.0, "dur": 9.0, "metrics": {"sharp": 100}, "vision": {}}]}
    monkeypatch.setattr(mv, "usable", lambda *a: True)
    monkeypatch.setattr(mv, "thresholds", lambda *a: {})
    got = mv.load_shots({"files": {"1": f("wallet"), "2": f("other")}}, {**ON, "owner_picks": []})
    assert [(s["file"]["name"], s["shot"].get("scheme")) for s in got] == [("wallet.mov", "problem"), ("other.mov", None)]


# ------------------------------------------------------------------ текст ↔ кадр
def test_lines_speak_only_about_what_is_in_the_shot(monkeypatch):
    film(monkeypatch, BAR, JEANS)
    wallet, pocket = (problem.get(i) for i in ("wallet_bar", "pocket_jeans"))
    by = {e["id"]: e for e in bank.items()}
    assert problem.suits(wallet, by["walletbends"]) and not problem.suits(pocket, by["walletbends"])
    assert problem.suits(pocket, by["loosepocket"]) and problem.suits(pocket, by["keysfoil"]) and not problem.suits(wallet, by["loosepocket"])
    assert not problem.suits(wallet, by["roundmark"]) and problem.suits({"what": ["wallet", "mark"]}, by["roundmark"])          # след ещё должен быть виден
    assert problem.suits(wallet, by["foilonly"]) and problem.suits(pocket, by["oldme"])                     # без чехла вообще
    assert not problem.suits(wallet, by["hotcar"]) and not problem.suits(wallet, by["guess"])
    assert all(e.get("problem") for e in bank.items() if e.get("frame"))
    assert sum(problem.suits({"what": ["wallet", "coins", "thick"]}, e) for e in bank.items() if e.get("problem")) >= 5


def test_writers_line_moves_to_the_opening_it_is_about(monkeypatch):
    film(monkeypatch, BAR, JEANS)
    day = problem.stock()
    c = {"hook": "Loose in / your pocket?", "opener": "wallet_bar", "scene": "car"}
    assert problem.settled(c, day)["opener"] == "pocket_jeans"
    assert problem.settled({**c, "hook": ASK}, day)["opener"] == "wallet_bar"
    assert "opener" not in problem.settled({**c, "hook": "Guess what this is."}, day) and "opener" not in problem.settled(c, [])


def test_same_opening_looks_for_a_scene_it_has_not_met(monkeypatch):
    film(monkeypatch, BAR, {**BAR, "id": "wallet_bed"})
    day, e = problem.stock(), {"hook": ASK}
    days = [{"date": "2026-12-20", "first": {"opener": "wallet_bar", "place": "car"}}]
    assert problem.match(day, e, "car", days)["id"] == "wallet_bed" and problem.match(day, e, "desk", days)["id"] == "wallet_bar"
    assert problem.match(day[:1], e, "car", days)["id"] == "wallet_bar"                     # новых пар нет — можно и старую


# ------------------------------------------------------------------ монтаж
def test_cut_to_the_moving_flap_is_on_the_beat_near_one_second():
    for bpm in (80, 92, 105, 117, 125, 130, 140):
        ib = 60 / bpm
        s = problem.length(ib)
        assert 0.78 <= s <= 1.22 and abs(2 * s / ib - round(2 * s / ib)) < 1e-3
    assert problem.length(0.5) == 1.0


def test_wallet_then_the_story_as_usual(monkeypatch):
    shots, sc = ready(monkeypatch)
    p = made(shots, sc)
    clips, lead = p.props["clips"], p.props["clips"][0]["from"]
    assert p.opener["id"] == "wallet_bar" and lead == 30 and p.opener["segment"].name == "wallet.mov" and p.opener["segment"].src_start == 1.0
    assert p.segments[0].name == "a.mov" and len(p.segments) == len(clips)                  # планы и съёмка — парами, кошелёк отдельно
    see = lead / 30 + 2.0 - p.segments[0].src_start
    assert see <= problem.INSIDE_S + 0.04 and 1.45 <= p.segments[0].src_start <= 1.7         # створка уже движется
    ask = p.props["screens"][0]
    assert ask["from"] == 0 and ask["from"] + ask["durationInFrames"] > lead + 15            # вопрос стоит и над кошельком, и над чехлом
    assert clips[0]["transitionIn"]["type"] == "cut" and problem.CASE_S <= clips[0]["durationInFrames"] / 30 + 0.02
    assert p.props["durationInFrames"] / 30 <= 9.05
    p.script, p.first = sc, {"on": True}
    got = first.check(p, 30)
    assert got["ok"] and got["at"] <= first.get("inside_by_s") and got["opener"] == "wallet_bar" and got["cut"] == 1.0
    assert first.record(p, 30)["opener"] == "wallet_bar" and first.record(p, 30)["inside_at_s"] == pytest.approx(see, abs=0.05)
    assert "кошелёк №1" in first.report(p, 30)[0] and "✅" in first.report(p, 30)[0]
    by = {s["shot"]["id"]: s["shot"] for s in shots}
    assert proof.measure(p, by, 30)["ok"] and claims.check(p, by, 30) == []


def test_put_adds_the_first_second_right_before_the_render(monkeypatch):
    shots, sc = ready(monkeypatch)
    p = made(shots, sc)
    before = copy.deepcopy(p.props["clips"])
    with pytest.raises(RuntimeError):
        problem.put(p)                                       # не нарезан — молча без него не рендерим
    p.opener["src"] = "clips/c9.mp4"
    assert problem.put(p) == 1.0 and problem.put(p) == 0.0
    w, *rest = p.props["clips"]
    assert rest == before and w["from"] == 0 and w["from"] + w["durationInFrames"] == rest[0]["from"]                 # без дыры и нахлёста
    assert w["part"] and w["src"] == "clips/c9.mp4" and w["transitionIn"].get("reveal")
    p.script, p.first = sc, {"on": True}
    assert first.opened(p, 30) == first.record(p, 30)["inside_at_s"] or abs(first.opened(p, 30) - first.record(p, 30)["inside_at_s"]) < 0.05
    assert problem.put(made(*ready(monkeypatch, opener=None))) == 0.0


def test_the_sound_of_the_opening_starts_at_the_cut(monkeypatch, tmp_path):
    shots, sc = ready(monkeypatch)
    p = made(shots, sc)
    cues = []
    scene_sound.hook(cues, p.props["clips"], tmp_path, "x", log=lambda *_: None)
    assert cues[0]["t"] == 1.0 and cues[0]["accent"] == pytest.approx(p.props["clips"][0]["opens"], abs=0.01)
    got = sfx_plan.transitions(p.props, [], 30)
    assert any(0.8 <= c["t"] <= 1.05 for c in got)                                            # и на склейке свой звук
    plain = made(*ready(monkeypatch, opener=None))
    assert not any(0.5 <= c["t"] <= 1.05 for c in sfx_plan.transitions(plain.props, [], 30))


def test_words_do_not_lie_on_the_wallet(monkeypatch):
    assert problem.places(BAR, ASK, 300)[0] == (1.0, 0)
    high = {**BAR, "top": 0.05}
    assert problem.places(high, ASK, 300) == [] and problem.places({**BAR, "top": 0.25}, ASK, 270)[0][0] > 1.0       # кадр чуть ближе и ниже
    shots, sc = ready(monkeypatch, {**BAR, "top": 0.27})
    p = made(shots, sc)
    k, off = p.opener["frame"]
    p.opener["src"] = "x.mp4"
    problem.put(p)
    w, sc0 = p.props["clips"][0], p.props["screens"][0]
    low = sc0["top"] + script_video._block({"text": sc0["text"], "layout": "L1", "size": sc0.get("size")})
    assert w["pushIn"] == [k, k] and low <= 960 + (0.27 * 1920 - 960) * k + off


def test_not_from_the_studio_and_not_for_other_starts(monkeypatch):
    """Над перчатками и студией надпись тёмная, над кошельком — белая."""
    film(monkeypatch, BAR, **{"a.mov": {**EYE, "who": "gloves", "stage": {"id": "gloves"}}})
    found = [{"id": "car"}, {"id": "gloves"}, {"id": "studio_white"}, {"id": "club_pocket", "scheme": "taken"}]
    assert [x["id"] for x in problem.scenes(found)] == ["car"]
    shots = [take("a", WHOLE, world="gloves"), opening(BAR), studio()]
    with pytest.raises(script_video.ScriptError, match="из жизни"):
        made(shots, script(hook=ASK, opener="wallet_bar", world="gloves"))
    with pytest.raises(ValueError):
        problem.lead({"opener": "wallet_bar", "scheme": "taken"}, shots, 0.5)


def test_missing_or_short_opening_is_a_reason_not_a_crash(monkeypatch):
    shots, sc = ready(monkeypatch)
    with pytest.raises(script_video.ScriptError, match="нет в съёмке"):
        made([s for s in shots if s["file"]["name"] != "wallet.mov"], sc)
    shots, sc = ready(monkeypatch, {**BAR, "end": 1.5})
    with pytest.raises(script_video.ScriptError, match="короче"):
        made(shots, sc)
    assert made(shots, problem.bare(sc)).props["clips"][0]["from"] == 0
    assert "opener" not in mv.after_crash(sc, 1)


def test_colour_of_the_line_is_white_over_both_shots(monkeypatch):
    shots, sc = ready(monkeypatch)
    p = made(shots, sc)
    p.opener["src"] = "w.mp4"
    grey = np.full((1920, 1080, 3), 225, np.uint8)
    asked = []
    for c in p.props["clips"]:
        c["src"] = c.get("src") or "c.mp4"
    mv.text_colors(p, read=lambda c, f: asked.append(c["src"]) or grey)
    assert "w.mp4" in asked and p.props["screens"][0]["color"].upper() not in ("#121212", "INK")


# ------------------------------------------------------------------ агенты
def test_director_and_critic_know_it_is_on_purpose(monkeypatch):
    _, sc = ready(monkeypatch)
    said = story.act_note(None, sc)
    assert "stuffed wallet" in said and all(x in said for x in ("first_frame_explains_product", "one_location", "case_visible"))
    assert "stuffed wallet" not in story.act_note(None, problem.bare(sc))
    full = {**sc, "see": ["a", "b", "c"], "scene": "car", "place": "a car"}
    assert "stuffed wallet" in critic.brief_line(full) and "stuffed" not in critic.brief_line(problem.bare(full))


def test_the_thing_may_be_named_if_the_first_second_shows_it(monkeypatch):
    film(monkeypatch, JEANS)
    sc = script(hook=ASK, mid="Keys can tear the foil.", end="Give them a case.", scene="car", place="a car", see=["x", "y", "z"], take=["a.mov"])
    assert any("назыв" in e for e in checks.story_errors(sc, []))
    assert not any("назыв" in e for e in checks.story_errors({**sc, "opener": "pocket_jeans"}, []))


def test_writer_sees_the_openings_only_on_their_day(monkeypatch):
    film(monkeypatch, BAR, JEANS)
    brief = {"date": "2027-01-20", "openers": problem.stock(), "problem": True}
    said, sch = writer.dynamic_prompt(brief), json.dumps(writer.schema(CFG, brief))
    assert "wallet_bar: a hand opens a stuffed wallet" in said and "pocket_jeans" in said and '"enum": ["pocket_jeans", "wallet_bar"]' in sch
    c = {"format": bank.FORMAT, "color": "cognac", "world": "street_hands", "hook": ASK, "opener": "wallet_bar", "beats": []}
    assert writer.to_script(c, CFG, DAY, 0)["opener"] == "wallet_bar" and "opener" not in writer.to_script(problem.bare(c), CFG, DAY, 0)


FOUND = [{"id": i, "color": c, "world": "street_hands", "take": [f"{i}.mov"], "place": f"the {i}", "see": ["a", "b", "c"], "act3d": False, **k}
         for i, c, k in (("desk", "black", {}), ("car", "cognac", {}), ("club_pocket", "cognac", {"scheme": "taken"}))]
PLACES = [(bank.FORMAT, "black", "street_hands"), (bank.FORMAT, "cognac", "street_hands")]


@pytest.fixture
def easy(monkeypatch):
    """Проверки кода — только «надпись называет то, что видно»: съёмки в тестах нет."""
    monkeypatch.setattr(bank.chk, "check", lambda c, sc, cfg, shots, allowed, old: (
        [e for e in checks.story_errors(sc, []) if "назыв" in e], sc))


def test_bank_puts_any_scene_after_the_wallet(monkeypatch, easy):
    film(monkeypatch, BAR, JEANS)
    state = {"shots": [], "archive": [], "used": {"days": []}, "bank": {}, "openers": [problem.get("wallet_bar")]}
    by = {e["id"]: e for e in bank.items()}
    _, sc = bank.build(ON, state, DAY, by["walletbends"], PLACES, FOUND)                       # без кошелька — только карман клуба
    assert sc["opener"] == "wallet_bar" and sc["scene"] in ("desk", "car")
    _, sc = bank.build(ON, {**state, "openers": None}, DAY, by["walletbends"], PLACES, FOUND)
    assert "opener" not in sc and sc["scene"] == "club_pocket"
    _, sc = bank.build(ON, state, DAY, by["loosepocket"], PLACES, FOUND)
    assert "opener" not in sc                                                                  # строка про карман, а в кадре кошелёк
    got = bank.offer(ON, state, DAY, PLACES, 2, FOUND)
    assert all(s.get("opener") == "wallet_bar" and s["problem"] for _, s in got) and len(got) == 2


def test_by_hand_the_opening_is_named_after_a_plus(monkeypatch, easy):
    film(monkeypatch, BAR, JEANS)
    monkeypatch.setattr(scenes, "ready", lambda *a: copy.deepcopy(FOUND))
    state = {"shots": [], "archive": [], "used": {"days": []}, "bank": {}}
    sc = bank.choose(ON, state, DAY, "walletbends+wallet_bar", "car")
    assert sc["opener"] == "wallet_bar" and sc["scene"] == "car"
    for name, why in (("walletbends+nope", "нет"), ("walletbends+pocket_jeans", "не о том"), ("guess+wallet_bar", "не о том")):
        with pytest.raises(ValueError, match=why):
            bank.choose(ON, state, DAY, name, "car")
    assert trial.parse("try:walletbends+wallet_bar@car:energetic:first") == {"bank": "walletbends+wallet_bar", "scene": "car", "tracks": ["energetic"], "first": True}
    assert evening.picks("2027-01-20=walletbends+wallet_bar@car") == [(DAY, "walletbends+wallet_bar", "car")]
    first.use(CFG)
    with pytest.raises(ValueError, match="выключены"):
        bank.choose(CFG, state, DAY, "walletbends+wallet_bar", "car")


def test_no_good_script_for_the_wallet_means_an_ordinary_video(monkeypatch, easy):
    film(monkeypatch, BAR)
    monkeypatch.setattr(bank, "anywhere", lambda *a: (PLACES, FOUND))
    monkeypatch.setattr(bank.fm, "options", lambda *a: {"avoid_color": None})
    state = {"shots": [], "archive": [], "used": {"days": []}, "bank": {}, "openers": [problem.get("wallet_bar")]}
    good = {"id": "2027-01-20_bank_walletbends_cognac", "bank": "walletbends", "opener": "wallet_bar", "hook_kind": "viewer", "beats": []}
    out = {"candidates": [{"passed": True, "script": good}], "critic": {"scores": {good["id"]: {"hook": {"score": 1}}}}, "why": "слабый хук"}
    got = bank.fallback(ON, state, DAY, out, [])
    assert got["script"] and not got["script"].get("opener")
    mem = bank.remember({}, None, {**good}, DAY)
    assert mem["openers"] == {"2027-01-20": "wallet_bar"} and bank.remember(mem, None, got["script"], DAY)["openers"] == {"2027-01-20": ""}
    assert "openers" not in bank.remember({}, None, got["script"], DAY)                        # пока кошельков нет, память прежняя


def test_evening_gives_the_wallet_day_to_wallet_scripts(monkeypatch, easy):
    film(monkeypatch, BAR)
    opts = {"allowed": PLACES, "need_studio3d": False, "blocked": [], "avoid_world": None, "scenes": [*FOUND, {**FOUND[0], "id": "gloves"}], "shoot": []}
    monkeypatch.setattr(evening.fm, "options", lambda *a: dict(opts))
    monkeypatch.setattr(bank, "problem_turn", lambda *a: True)
    state = {"shots": [], "archive": [], "used": {"days": []}, "bank": {}, "lessons": {}, "trends": {}, "ref_notes": {}}
    for lot, n in ((0.0, 1), (0.99, 0)):
        monkeypatch.setattr(problem, "_dice", lambda *a, lot=lot: lot)
        brief, got = evening.make_brief(ON, state, DAY)
        assert len(brief["openers"]) == n and ("gloves" in [x["id"] for x in brief["scenes"]]) == (n == 0)
        assert got["scenes"] == brief["scenes"]
    row = lambda k: {"score": k, "why": ""}                                                      # noqa: E731
    monkeypatch.setattr(problem, "_dice", lambda *a: 0.0)
    monkeypatch.setattr(writer, "write", lambda *a, **k: ({"candidates": [], "ideas_for_editor": []}, "direct"))
    judged = []
    monkeypatch.setattr(critic.llm, "call", lambda client, spend, who, p, **k: (judged.append(p["messages"][0]["content"]) or "msg", "direct"))
    monkeypatch.setattr(critic.llm, "parse_json", lambda m: {"scores": [{"id": i, **{k: row(3) for k in critic.CRITERIA}} for i in ids(judged[-1])], "winner": "", "asks": []})
    ids = lambda text: [x.split(" ")[1] for x in text.splitlines() if x.startswith("id ")]      # noqa: E731
    log = []
    out = evening.run_writer_critic(None, None, ON, state, DAY, False, log)
    assert out["script"]["opener"] == "wallet_bar" and len(judged) == 1 and "stuffed wallet" in judged[0]           # и ни одного лишнего вызова
    assert any("кошелёк №1" in x for x in log)
    shown = evening.as_shown(out["script"], [], DAY)
    assert shown["first"] == {"opener": "wallet_bar", "place": out["script"]["scene"]}                                # соседний день его уже видит


def test_report_says_which_opening_and_what_is_left(monkeypatch):
    many(monkeypatch)
    days = was([-20, -10, -5, -2, 0], (-20, "w1"), (-10, "w2"), (-5, "w4"), (-2, "w5"), (0, "w3"))
    assert problem.tell({"opener": "w3"}, days, DAY) == "начало: кошелёк №3 (в запасе 8, отдохнули 4; за 7 дней — 3)"
    assert problem.tell({"scheme": "open"}, days, DAY) == "начало: обычное, открывают" and "достают" in problem.tell({"scheme": "taken"}, days, DAY)


def test_memory_of_published_videos_keeps_the_opening():
    got = posted.remembered({"script_id": "x", "first": {"on": True, "opener": "w3", "place": "car"}}, "2027-01-20")
    assert problem.history([got]) == {"2027-01-20": ("w3", "car")}
