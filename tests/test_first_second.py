"""Первая секунда (planner/first): событие с первого кадра, место из жизни, строка о зрителе, ролик короче.

Бриф владельца 01.01.2027 «Plaire автомонтаж: первая секунда»: «Most viewers stopped watching at 0:01», а самое интересное
начиналось на 1,2–1,4 с.
"""
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pytest

from agents import bank, critic, llm, scenes, stats, writer
from audio import scene_sound
from planner import first, posted, proof, scheme, script_video, story, trial
from qc import seen
from tests.test_scheme import POCKET, made, pocket, table
from tests.test_story import WHOLE, ctx, script, studio, take

CFG = json.loads((Path(__file__).parents[1] / "config.json").read_text(encoding="utf-8"))
DAY = dt.date(2027, 1, 20)
NEW = {"first_second": {**CFG["first_second"], "enabled": True}}
OLD = {"first_second": {**CFG["first_second"], "enabled": False}}


@pytest.fixture
def on():
    assert first.use(NEW)


def film(monkeypatch, go=1.55, see=2.0, zero=None, who="bag", name="a.mov", **more):
    """Отметки дубля WHOLE (1,5 с закрыт, открывают, внутри видно до 7 с): створка пошла в go, внутри видно с see."""
    t = {"spans": [[0.0, go, "c"], [go, see, "o"], [see, 7.0, "i"], [7.0, 8.0, "o"], [8.0, 11.0, "c"]], "who": who,
         "stage": {"id": who}, **({"zero": zero} if zero is not None else {})}
    monkeypatch.setattr(seen, "takes", lambda: {name: t, **more})
    return t


def hooks(s, a=2.0, ib=0.5):
    return story._hooks(script()["beats"][0], s, a, ib, False)


# ------------------------------------------------------------------ включено ли
def test_on_by_the_owners_word():
    """Владелец 02.01.2027: «Включи»."""
    assert CFG["first_second"]["enabled"] is True and CFG["first_second"]["preview"] is True
    assert first.use(CFG) is True and first.use(CFG, trial=True) is True
    assert first.use(OLD) is False and first.use(OLD, trial=True) is True
    assert first.use({}) is False and first.use({}, trial=True) is False
    assert first.get("inside_by_s") == 0.7 and first.get("pack_s") == [1.9, 2.2] and first.get("calm_max_s") == 9.0


@pytest.mark.parametrize("tail", ["calm:first", "calm:first:smooth", "calm:smooth:first"])
def test_trial_says_it_with_a_tail(tail):
    got = trial.parse(f"try:guess@car:{tail}")
    assert got["first"] and bool(got.get("smooth")) == ("smooth" in tail)
    assert not trial.parse("try:guess@car:calm").get("first")


# ------------------------------------------------------------------ событие с первого кадра
def test_closed_for_most_of_a_second_is_not_a_hook_but_the_middle_of_the_opening_is(monkeypatch):
    """Чехол закрыт 0,8 с, открывают ещё 0,45: со старого места «внутри» видно на 1,25 с."""
    film(monkeypatch, go=1.5, see=1.95)
    s, pr = take("a", WHOLE), {"on": 2.0, "off": 7.0, "open": True}
    b1 = script()["beats"][0]
    assert story._hook_at(b1, s, pr, 0.7, 2.0, False)
    old = hooks(s)
    first.use(NEW)
    assert not story._hook_at(b1, s, pr, 0.7, 2.0, False)
    got = hooks(s)
    assert got and old and all(1.95 - 0.55 - 1e-6 <= x <= 1.95 - 0.3 + 1e-6 for _, x in got)            # и закрытым — не дольше 0,1 с
    assert got[0][1] == pytest.approx(1.5, abs=0.101)


def test_a_long_opening_starts_from_its_middle(monkeypatch, on):
    film(monkeypatch, go=0.8, see=2.0)
    x = hooks(take("a", WHOLE))[0][1]
    assert 0.4 <= 2.0 - x <= 0.6


def test_the_limit_is_hard(on):
    assert first.moving("a.mov", 1.3, 1.3, 2.0) is None                          # ровно 0,7 с
    assert "внутри видно только с 0.80 с" in first.moving("a.mov", 1.2, 1.2, 2.0)
    assert "закрыт" in first.moving("a.mov", 1.4, 1.55, 2.0)
    assert first.moving("a.mov", 1.45, 1.55, 2.0) is None                        # 0,1 с закрытым — можно
    assert "открытия не видно" in first.moving("a.mov", 1.9, 1.5, 2.0)


def test_first_frame_must_be_readable_by_eye(monkeypatch, on):
    """zero — с какой по какую секунду дубля первый кадр понятен; просмотрено глазами."""
    film(monkeypatch, go=1.3, see=2.0, zero=[1.5, 1.6])
    assert all(1.5 - 1e-6 <= x <= 1.6 + 1e-6 for _, x in hooks(take("a", WHOLE)))
    film(monkeypatch, go=1.3, see=2.0, zero=[])
    assert hooks(take("a", WHOLE)) == []


def test_take_without_exact_marks_is_not_a_hook(monkeypatch, on):
    """Карта «внутри видно» ходит шагом 0,25 с — для порога 0,7 с это грубо."""
    monkeypatch.setattr(seen, "takes", dict)
    assert hooks(take("a", WHOLE)) == []


def test_every_real_opening_was_looked_at():
    """У каждого размеченного открытия есть отметка первого кадра, и она попадает в открытие."""
    n = 0
    for name, t in seen.takes().items():
        if not (t.get("stage") or {}).get("open") or not t.get("spans") or name.endswith("~slow.mp4"):
            continue
        z = seen.zero(name)
        two = [(float(p[0]), float(q[0])) for p, q in zip(t["spans"], t["spans"][1:]) if p[2] == "o" and q[2] == "i"]
        if not z or not two:
            continue
        n += 1
        first.use(NEW)
        fits = [x for go, see in two for lead, _ in first.leads(0.25, go, see) if first.moving(name, x := see - lead, go, see) is None]
        assert fits, name
    assert n >= 8


def test_hand_takes_the_case_out_sooner(on):
    b1, s = {"role": "a_introducing_open", "on_screen": "Loose in / your pocket?", "n": 1}, pocket()
    new = scheme.starts("taken", b1, s, 2.0, False)
    first.STATE["on"] = False
    old = scheme.starts("taken", b1, s, 2.0, False)
    assert new and max(POCKET["out"] - x for _, x in new) <= 0.6 + 1e-6 < max(POCKET["out"] - x for _, x in old)
    assert new[0][1] == max(x for _, x in new) > old[0][1]                      # чем раньше чехол в руке, тем лучше


# ------------------------------------------------------------------ готовый план
def plan(monkeypatch, **k):
    film(monkeypatch)
    p = made([take("a", WHOLE), studio()], script())
    p.script = script()
    first.mark(p)
    return p


def test_finished_plan_passes_the_same_gate(monkeypatch, on):
    p = plan(monkeypatch)
    got = first.check(p, 30)
    assert got["ok"] and 0.3 - 0.04 <= got["at"] <= 0.7 and got["place"] == "bag"
    by = {"a#0.00-11.00": take("a", WHOLE)["shot"]}
    assert not any("первая секунда" in w for w in _whys(proof.measure(p, by, 30)))
    p.segments[0].src_start = 1.0                                               # кто-то сдвинул начало: 0,55 с закрытым
    assert "чехол закрыт" in first.check(p, 30)["why"]
    bad = proof.measure(p, by, 30)
    assert not bad["ok"] and any("первая секунда" in w for w in _whys(bad))
    first.STATE["on"] = False
    assert not any("первая секунда" in w for w in _whys(proof.measure(p, by, 30)))


def _whys(g):
    w = g.get("why") or []
    return [w] if isinstance(w, str) else list(w)


def test_report_says_what_is_in_the_first_frame(monkeypatch, on):
    assert first.line({"kind": "open", "at": 0.5, "place": "car", "ok": True, "why": None}) \
        == "первая секунда: кадр 0 — открывают, внутри видно с 0,5 с, место — машина ✅"
    p = plan(monkeypatch)
    assert first.report(p, 30)[0].endswith("✅")
    first.retreat("сцен нет")
    first.mark(p)
    assert first.report(p, 30) == ["первая секунда: собран по старым правилам — сцен нет"]
    first.again()
    assert first.on()                                                           # следующий ролик — снова по новым
    first.STATE["on"] = False
    first.mark(p)
    assert first.report(p, 30) == []


def test_sound_and_camera_land_on_the_moment_the_inside_is_seen(monkeypatch, on):
    """При 0,3 с нарастание короче, а не обрезано."""
    p = plan(monkeypatch)
    c0 = p.props["clips"][0]
    at = first.check(p, 30)["at"]
    assert c0["opens"] == pytest.approx(at, abs=0.05)
    assert c0["transitionIn"]["reveal"] and c0["transitionIn"]["frames"] == round(c0["opens"] * 30)
    for x in (0.3, 0.45, 0.7):
        w = scene_sound.opening(x)
        loud = np.abs(w).max(axis=1)
        sr = scene_sound.physics.SR
        assert abs(loud.argmax() / sr - x) <= 0.06                              # удар — на «внутри видно»
        assert loud[: int(0.05 * sr)].max() < 0.35 * loud.max()                 # и к нему набирает, а не начинается с полной
        assert script_video.reveal(x, 30)["frames"] <= max(round(x * 30), script_video.REVEAL_F[0])
    assert script_video.REVEAL_F[0] <= 0.3 * 30 + 1


# ------------------------------------------------------------------ короче
def test_shorter_video_shorter_packshot(monkeypatch):
    old = plan(monkeypatch)
    first.use(NEW)
    new = plan(monkeypatch)
    sec = lambda p: (p.props["durationInFrames"] / 30, p.props["clips"][-1]["durationInFrames"] / 30)             # noqa: E731
    assert sec(old)[0] > 8.2 and 7.2 - 0.05 <= sec(new)[0] <= 8.2 + 0.05
    assert 1.9 - 0.05 <= sec(new)[1] <= 2.2 + 0.05 <= sec(old)[1]
    for c, s in zip(new.props["clips"], new.props["screens"]):
        assert s["durationInFrames"] / 30 >= 1.5 - 0.05                         # надпись успевают прочитать, как и раньше


def test_the_short_length_is_kept_on_an_ordinary_track(on):
    """Проба 1.01 на 120 BPM вышла 8,9 с: логотип за 3D-переходом ждал 0,6 с, и двух секунд на упаковку не хватало, длина росла
    только по полтакта, а удары музыки были дороже лишней секунды."""
    sc = story.shape(script("It's a condom case.", "It only looks / like one.", "Stop calling / it a wallet."))
    hits = lambda *marks: {"marks": [[x, 1.0, "drop"] for x in marks], "weight": 1.0, "rules": first.rules("energetic", {"cuts": "accent"})}    # noqa: E731
    way = lambda *marks: story.layouts(sc, 0.5, 120, 1.5, True, True, False, hits(*marks))[0][1]               # noqa: E731
    assert story.wait(True) == story.CARD_SOON >= 0.4 and story.wait(False) == story.CARD_WAIT[0]
    assert 4 in {d for _, (_, _, _, d) in story.layouts(sc, 60 / 126.6, 126.6, 1.5, True, True, False, hits(4.0))}   # упаковка 1,9 с, а не 2,4
    a, b, c, d = way(4.0)
    assert (a + b + c + d) * 0.5 == 8.0 and d * 0.5 - story.wait(True) >= story.CARD_S - story.SLACK_S
    assert sum(way(4.0, 6.5)) * 0.5 <= 8.5 + 1e-6                            # ради удара под логотипом — ещё доля, не больше
    first.STATE["on"] = False
    assert story.wait(True) == story.CARD_WAIT[1] and way(4.0)[3] * 0.5 >= 2.5 and sum(way(4.0)) % 2 == 0


def test_calm_music_has_its_own_limit(on):
    usual = {"total_s": [9.5, 10.9], "first_s": [2.4, 3.2], "cuts": "bar"}
    assert first.rules("calm", usual) == {**usual, "total_s": [7.2, 9.0]}
    assert first.rules("medium", {})["total_s"] == [7.2, 8.2]
    first.STATE["on"] = False
    assert first.rules("calm", usual) is usual


def test_no_logo_and_no_price_before_the_end(monkeypatch, on):
    """До 60 % ролика на экране нет логотипа, цены и «Link in bio»; по брифу они не раньше 70 %. Тиснение на чехле — не в счёт."""
    p = plan(monkeypatch)
    n, end = p.props["durationInFrames"], p.props["endFrame"]
    assert end["cta"] == "Link in bio" and end["from"] >= 0.7 * n
    early = [s for s in p.props["screens"] if s["from"] < 0.6 * n]
    assert early and not any(w in s["text"].lower() for s in early for w in ("link in bio", "€", "plaire"))
    assert first.early(p) is None
    end["from"] = int(0.5 * n)
    assert "логотип" in first.early(p) and not first.check(p, 30)["ok"]


# ------------------------------------------------------------------ место
def scene(i, color="cognac", age=None, rest=False, tired=False, joined=True):
    return {"id": i, "color": color, "age": age, "rest": rest, "joined": joined, "score": 1.0, **({"tired": tired} if tired else {})}


def test_gloves_are_not_taken_twice_a_week_when_there_is_another_scene(on):
    scheme.STATE.update(on=True, rest_days=14)
    try:
        both = [scene("gloves", tired=True), scene("car")]
        assert [x["id"] for x in scheme.awake(both)] == ["car"]
        assert [x["id"] for x in scheme.awake([scene("gloves"), scene("car")])] == ["car", "gloves"]     # на этой неделе ещё не были: можно, но после
        # из жизни не отдохнул никто: перчатки — только если на этой неделе их не было, и самая давняя сцена из жизни (строка в отчёт)
        early = [scene("desk", age=3, rest=True), scene("creek", age=9, rest=True)]
        got = scheme.awake([scene("gloves"), *early])
        assert [x["id"] for x in got][:2] == ["gloves", "creek"] and got[1]["early"]
        got = scheme.awake([scene("gloves", tired=True), *early])
        assert got[0]["id"] == "creek" and got[0]["early"] and "gloves" not in [x["id"] for x in got]
        assert [x["id"] for x in scheme.awake([scene("gloves", tired=True)])] == ["gloves"]              # больше ничего нет
    finally:
        scheme.STATE.update(on=False, rest_days=0)


def test_week_is_counted_both_ways_and_for_all_plain_places_together():
    g, s, life = take("g", WHOLE, world="gloves", hands="gloves"), studio(), take("a", WHOLE)
    day = lambda n, fid: {"date": (DAY + dt.timedelta(days=n)).isoformat(), "first_shots": [f"{fid}#0.00-1.00"]}  # noqa: E731
    shots = [g, s, life]
    assert first.worn([day(-6, "g")], shots, DAY) and first.worn([day(3, "st")], shots, DAY)
    assert not first.worn([day(-7, "g"), day(-2, "a")], shots, DAY)
    assert first.worn([{"date": (DAY - dt.timedelta(days=2)).isoformat(), "first": {"place": "gloves_black"}, "first_shots": ["a#0"]}], shots, DAY)


def test_life_wins_over_the_grey_background(monkeypatch, on):
    film(monkeypatch, who="bag")
    marks = {**seen.takes(), "b.mov": {**seen.takes()["a.mov"], "who": "gloves", "stage": {"id": "gloves"}}}
    monkeypatch.setattr(seen, "takes", lambda: marks)
    a, b = take("a", WHOLE), take("b", WHOLE, world="gloves", hands="gloves", hero_score=9)
    assert not first.plain(a) and first.plain(b)
    c = ctx([a, b, studio()])
    got = story.pick(story.shape(script()), c.shots, c, 0.5, 120)
    assert got["ok"] and got["chosen"][0]["shot"]["file"]["id"] == "a"
    c.story["tired"] = True                                                     # сцена, выбранная для сценария, остаётся
    got = story.pick(story.shape(script(take=["b.mov"])), c.shots, c, 0.5, 120)
    assert got["chosen"][0]["shot"]["file"]["id"] == "b"


def test_day_without_a_good_first_second_is_built_the_old_way(monkeypatch, on):
    monkeypatch.setattr(scenes, "ready", lambda *a: [] if first.on() else [scene("gloves")])
    assert [x["id"] for x in scenes.awake([], [], DAY)] == ["gloves"] and not first.on()
    assert "не открывают с первого кадра" in first.why()


def test_shooting_list_is_the_one_from_the_brief(on):
    text = " ".join(scenes.wanted([]))
    assert "кошелёк" in text and "чёрный чехол в жизни" in text and "глазами презерватива" in text and "60 к/с" in text


# ------------------------------------------------------------------ строка
def row(i, hook, rest=3):
    return {"id": i, **{k: {"score": hook if k == "hook" else rest, "why": ""} for k in critic.CRITERIA}}


def test_weak_hook_does_not_win_whatever_the_sum(on):
    k = critic.CRITERIA
    weak = {**row("a", 1), k[-1]: {"score": 2, "why": ""}}
    assert sum(weak[x]["score"] for x in k) == 18
    got = critic.decide(CFG, {"scores": [weak], "winner": "a", "asks": []}, ["a"])
    assert got["winner"] is None and "слабый хук" in got["why"]
    good = row("b", 2, 2)
    got = critic.decide({**CFG, "agents": {**CFG["agents"], "critic_min_score": 14}}, {"scores": [weak, good], "winner": "a", "asks": []}, ["a", "b"])
    assert got["winner"] == "b"
    first.STATE["on"] = False
    assert critic.decide(CFG, {"scores": [weak], "winner": "a", "asks": []}, ["a"])["winner"] == "a"


def test_hooks_about_the_thing_stay_in_the_stock():
    items = bank.items()
    assert all(e["hook_kind"] in (first.VIEWER, first.PRODUCT) for e in items)
    kinds = {e["id"]: e["hook_kind"] for e in items}
    assert kinds["softtouch"] == kinds["elegant"] == kinds["smalldesign"] == "product"          # примеры из брифа
    assert kinds["walletbends"] == kinds["loosepocket"] == kinds["backpocket"] == kinds["guess"] == "viewer"
    old = [e["id"] for e in bank.queue({}, DAY)]
    first.use(NEW)
    new = [e["id"] for e in bank.queue({}, DAY)]
    assert new == [i for i in old if kinds[i] == "viewer"] and len(new) >= 40
    assert not any(kinds[i] == "product" for i in new) and any(kinds[i] == "product" for i in old)


def test_fallback_takes_only_a_hook_about_the_viewer(monkeypatch, on):
    c = lambda i, kind: {"passed": True, "script": {"id": i, "bank": i, "hook_kind": kind, "color": "black", "beats": []}}        # noqa: E731
    out = {"winner": None, "candidates": [c("p", "product"), c("weak", "viewer"), c("v", "viewer")],
           "critic": {"scores": {"p": row("p", 3), "weak": row("weak", 1), "v": row("v", 2, 2)}}}
    got = bank.fallback(CFG, {"bank": {}, "used": {"days": []}, "shots": []}, DAY, out, [])
    assert got["winner"] == "v"


def test_writer_hears_about_the_first_second_only_when_it_is_on():
    text = (Path(writer.__file__).parent / "prompts/writer.md").read_text(encoding="utf-8")
    off, new = llm.section(text, "first", False), llm.section(text, "first", True)
    assert "first second" in new.lower() and len(new) > len(off) and "<!-- first" not in off + new and "\n\n\n" not in off


# ------------------------------------------------------------------ память и статистика
def test_video_remembers_its_first_second(monkeypatch, on):
    p = plan(monkeypatch)
    p.script = {**script(), "hook_kind": "viewer"}
    got = first.record(p, 30)
    assert got["on"] is True and got["place"] == "bag" and got["hook_kind"] == "viewer" and got["scheme"] == "open"
    assert 0.25 <= got["inside_at_s"] <= 0.7 and 7.1 <= got["length_s"] <= 8.3
    assert posted.remembered({"first": got}, "2027-01-20")["first"] == got and "first" not in posted.remembered({}, "2027-01-20")


def _post(i, start, watch, full=0.1, age=7, **k):
    d = dt.date(2027, 1, 1) + dt.timedelta(days=i)
    return {"video": f"v{start}{i}", "platform": "tiktok", "start": start, "date": d.isoformat(), "watch_s": watch, "full": full,
            "taken": (d + dt.timedelta(days=age)).isoformat(), **k}


def test_old_start_against_the_new_one_in_seconds():
    old, new = [_post(i, "old", 4.0 + i / 10) for i in range(5)], [_post(i, "new", 5.0 + i / 10, 0.2) for i in range(5)]
    got = stats.starts(old + new)
    assert len(got) == 1 and "4,2 с" in got[0] and "5,2 с" in got[0] and "рано судить" not in got[0]
    assert "рано судить" in stats.starts(old + new[:4])[0]                       # меньше пяти — это не вывод
    assert stats.starts(old) == []                                              # нового ещё нет — молчим
    ads = [_post(9, "new", 30.0, promote=True), _post(8, "new", 30.0, age=1)]    # реклама и только что вышедшие — не в счёт
    assert stats.starts(old + new + ads) == got
    late = [{**_post(0, "new", 50.0), "taken": "2027-03-01"}]                    # один ролик — одна строка, ближе к неделе
    assert stats.starts(old + new + late) == got


def test_old_rules_are_back_word_for_word(monkeypatch):
    """enabled: false → тот же план, что и без блока в config."""
    film(monkeypatch)
    shots = [take("a", WHOLE), table(), studio()]
    same = lambda p: json.dumps([p.props, p.sfx, [(s.name, s.src_start, s.src_dur) for s in p.segments]], sort_keys=True, default=str)  # noqa: E731
    first.use({})
    bare = same(made(shots, script()))
    first.use(OLD)
    assert same(made(shots, script())) == bare
    first.use(NEW)
    assert same(made(shots, script())) != bare
    first.use(OLD)
    assert same(made(shots, script())) == bare
