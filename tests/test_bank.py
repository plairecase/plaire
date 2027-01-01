"""Запас готовых сценариев (agents/bank, 22.12): каждый проходит правила текста и фактов, показывается один раз, идёт к
критику вместе с кандидатами сценариста и заменяет одинаковый шаблон, когда победителя нет."""
import copy
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from agents import bank, checks, evening, fixes, formats as fm, llm, scenes, writer
from planner import script_video as sv
from tests.test_agents import CFG, DAY, FakeClient, _msg, _row, _shot, _spend

ITEMS = bank.items()
WORLD = "street_hands"


def _open(sid, colour="black"):
    s = _shot(sid, "closed", "open", True, WORLD, colour)
    s["shot"]["vision"].update(action="open", hands="bare")
    return s


def _shots(colour="black"):
    ins = _shot("I#1", "open", "open", True, WORLD, colour)
    shut = _shot("Z#1", "open", "closed", True, WORLD, colour)
    shut["shot"]["vision"].update(action="close", hands="bare")
    return [_open("H#1", colour), ins, shut]


def _state(**kw):
    return {"shots": _shots(), "archive": [], "used": {"days": []}, "lessons": {}, "trends": {}, "ref_notes": {},
            "bank": {}, **kw}


ALLOWED = [("punchline", "black", WORLD)]


@pytest.mark.parametrize("e", ITEMS, ids=[e["id"] for e in ITEMS])
def test_every_entry_passes_the_same_rules_as_the_writer(e):
    colour = (e.get("colors") or ["black"])[0]
    c = bank.raw(e, CFG, colour, WORLD)
    errs, sc = checks.check(c, writer.to_script(c, CFG, DAY, 0), CFG, None, [("punchline", colour, WORLD)], [])
    assert errs == [], e["id"]
    assert sv.validate(sc, checks.UNIT) == []
    lines = [e["hook"], e["inside"], e["end"]]
    assert all(len(re.findall(r"[\w'’.-]+", x)) <= 6 and x.count("/") <= 1 for x in lines)
    assert any("condom" in x.lower() for x in lines[:2])                    # что это — ясно за первые два экрана
    assert checks.message_errors(sc) == []                                  # вещь названа, в конце не поговорка (26.12)
    assert not any("!" in x for x in lines + [e["caption"]])
    assert sum(b["beats"][1] - b["beats"][0] + 1 for b in sc["beats"]) == 16
    cap = sc["captions"]["tiktok"]
    assert "plaire.eu" in cap and cap.count("#") == 3 and "#fyp" not in cap and len(e["caption"]) <= 60
    assert e["pinned"].endswith("? 👇")


def test_the_bank_names_the_product():
    """Владелец 26.12: «используй иногда больше condom case, чтобы человек понял, что это кейс для презервативов»."""
    said = [" ".join((e["hook"], e["inside"], e["end"])).lower().replace(" / ", " ") for e in ITEMS]
    assert sum("condom case" in s for s in said) >= 0.7 * len(said)
    assert all("condom" in s and ("case" in s or "eco-leather" in s) for s in said)


def test_the_caption_is_one_phrase():
    """В описание идёт первая фраза: у «Your phone has a case. Your condoms should too.» терялась вторая, а с ней и смысл (26.12)."""
    from qc.text_check import caption_hook
    cut = {x["id"]: x["caption"] for x in bank.items() if caption_hook(x["caption"]) != x["caption"].strip()}
    assert not cut, cut


def test_comments_under_the_video_do_not_repeat_each_other():
    """31 декабря «What's first on your list?», 1 января «What's new on your list?» — проверка выпуска назвала это повтором (26.12)."""
    from qc import captions
    alike = [(a["id"], b["id"]) for i, a in enumerate(ITEMS) for b in ITEMS[i + 1:]
             if captions.similarity(a["pinned"], b["pinned"]) >= captions.SIMILAR]
    assert not alike, alike


@pytest.mark.parametrize("line,why", [("Baby steps.", "поговорка"), ("Good talk.", "поговорка"), ("Case closed.", "поговорка"), ("Better prepared.", None)])
def test_a_saying_is_not_a_last_line(line, why):
    e = next(x for x in ITEMS if x["id"] == "newme")
    c = bank.raw({**e, "end": line}, CFG, "black", WORLD)
    errs = checks.message_errors(writer.to_script(c, CFG, DAY, 0))
    assert (errs == []) if why is None else (len(errs) == 1 and why in errs[0])
    nameless = bank.raw({**e, "inside": "Two condoms."}, CFG, "black", WORLD)
    assert any("чехол" in x for x in checks.message_errors(writer.to_script(nameless, CFG, DAY, 0)))


def test_long_answer_has_a_one_row_wording():
    """23.12: у части сцен над чехлом место на одну строку экрана — ответ в две строки туда не встаёт."""
    for e in ITEMS:
        assert scenes.rows(e.get("inside_short") or e["inside"]) == 1, e["id"]
        assert scenes.rows(e["hook"]) <= 2 or e["id"] == "twist", e["id"]
        if e.get("inside_short"):
            c = bank.raw({**e, "inside": e["inside_short"]}, CFG, "black", WORLD)
            assert checks.check(c, writer.to_script(c, CFG, DAY, 0), CFG, None, [("punchline", "black", WORLD)], [])[0] == [], e["id"]


def test_lines_for_the_monitor_scene_are_one_row_each():
    """Стол с монитором (27.12): над экраном стена на одну строку, и шутки там про сайт и настоящий чехол."""
    own = [e for e in ITEMS if e.get("scenes") == ["desk_screen"]]
    assert len(own) >= 4 and all(scenes.one_row(e[k]) for e in own for k in ("hook", "inside", "end"))


def test_short_wording_is_used_where_the_long_one_does_not_fit(monkeypatch):
    e = next(x for x in ITEMS if x["id"] == "deserve")
    monkeypatch.setattr(bank.chk, "check", lambda c, sc, *a: (["нет кадров"] if scenes.rows(sc["beats"][1]["on_screen"]) > 1 else [], sc))
    c, sc = bank.build(CFG, _state(), DAY, e, ALLOWED)
    assert sc["beats"][1]["on_screen"] == e["inside_short"] and sc["bank"] == "deserve" and sc["hook"]["text"] == [e["hook"]]


def test_entries_are_all_different():
    assert len(ITEMS) >= 30
    for k in ("id", "hook", "caption", "pinned"):
        assert len({e[k].lower() for e in ITEMS}) == len(ITEMS), k
    row = [e for e in ITEMS if not e.get("trial")]                          # текст пробы в очереди не стоит: рядом с похожим не выйдет
    seen, texts = [], [e["hook"].replace(" / ", " ") for e in row]
    for e in row:                                                            # и не похожи по правилу архива
        t = e["hook"].replace(" / ", " ")
        # вопросы про кошелёк похожи одним этим словом: рядом их не поставит та же проверка по вышедшим роликам (agents/checks)
        near = [x for x in seen if not ("wallet" in t.lower() and "wallet" in x[1].lower())]
        assert checks.similar(t, near, CFG["agents"]["similarity"]["hook_tfidf"], None, texts) is None, t
        seen.append((e["id"], t))


def _plain():
    """Без правила «каждый второй — с проблемы»: порядок файла."""
    cfg = copy.deepcopy(CFG)
    cfg["agents"]["bank"]["problem_every"] = 0
    return cfg


def test_offer_is_deterministic_and_never_repeats():
    CFG = _plain()
    a = bank.offer(CFG, _state(), DAY, ALLOWED, 2)
    assert [s["bank"] for _, s in a] == [ITEMS[0]["id"], ITEMS[1]["id"]]
    assert a[0][1]["id"] == f"{DAY.isoformat()}_bank_{ITEMS[0]['id']}_black" and a[0][1]["format"] == "punchline"
    assert [s["bank"] for _, s in bank.offer(CFG, _state(), DAY, ALLOWED, 2)] == [s["bank"] for _, s in a]
    # уже вышел по памяти запаса и по used.json — больше не предлагаем
    st = _state(bank={"used": {ITEMS[0]["id"]: "2026-12-01"}},
                used={"days": [{"date": "2026-12-02", "hooks": [f"2026-12-02_bank_{ITEMS[1]['id']}_cognac:hook"]}]})
    assert [s["bank"] for _, s in bank.offer(CFG, st, DAY, ALLOWED, 1)] == [ITEMS[2]["id"]]
    # предлагали и не выбрали — в конец очереди
    st = _state(bank={"offered": {ITEMS[0]["id"]: 1}})
    assert bank.offer(CFG, st, DAY, ALLOWED, 1)[0][1]["bank"] == ITEMS[1]["id"]
    # не его формат — ничего; места для запаса собирает bank.where
    assert bank.offer(CFG, _state(), DAY, [("street_pov", "black", WORLD)], 2) == []


def test_the_stock_never_rests_as_a_format():
    """1.01: десять роликов подряд вышли из запаса, ротация закрыла его формат, и запас к критику не попал: ролик на 11 января
    получил «Creased wrappers / in your bag?» → «Give condoms / a case.» → «Magnet closure.»."""
    assert bank.where([("street_pov", "black", WORLD), ("gloves_story", "black", "gloves"), ("question_answer", "black", WORLD)]) == \
        [("punchline", "black", WORLD), ("punchline", "black", "gloves")]
    days = [{"date": (DAY - dt.timedelta(days=k)).isoformat(), "formats": ["punchline"], "worlds": ["gloves"], "shots": []} for k in range(1, 8)]
    assert "punchline" in fm.options(CFG, _shots(), days, DAY)["blocked"]
    sid = f"{DAY.isoformat()}_bank_{ITEMS[0]['id']}_black"
    c = _client([_msg({"candidates": [], "ideas_for_editor": []}),
                 _msg({"scores": [_row(sid, [3, 3, 3, 3, 3, 3, 3])], "winner": sid, "asks": []})])
    out = evening.run_writer_critic(c, _spend(), CFG, _state(used={"days": days}), DAY, False, [])
    assert out["winner"] == sid and ITEMS[0]["id"] in out["bank_offered"]


def test_colour_only_jokes_respect_the_colour():
    e = next(x for x in ITEMS if x.get("colors") == ["black"])
    others = {x["id"]: "2026-12-01" for x in ITEMS if x["id"] != e["id"]}
    st = _state(shots=_shots("cognac"), bank={"used": others})
    assert bank.offer(CFG, st, DAY, [("punchline", "cognac", WORLD)], 1) == []
    assert bank.offer(CFG, _state(bank={"used": others}), DAY, ALLOWED, 1)[0][1]["bank"] == e["id"]


def _client(replies):
    it = iter(replies)

    class C(FakeClient):
        def __init__(self):
            super().__init__()
            outer = self

            class M:
                batches = None

                def create(self, **kw):
                    outer.created += 1
                    outer.last = kw
                    return next(it)
            self.messages = M()
    return C()


def test_bank_goes_to_the_same_critic_call_and_is_not_rewritten():
    sid = f"{DAY.isoformat()}_bank_{ITEMS[0]['id']}_black"
    c = _client([_msg({"candidates": [], "ideas_for_editor": []}),
                 _msg({"scores": [_row(sid, [3, 2, 3, 3, 3, 1, 3])], "winner": sid, "asks": ["Change the caption."]})])
    log = []
    out = evening.run_writer_critic(c, _spend(), CFG, _state(), DAY, False, log)
    assert c.created == 2                                                   # сценарист и критик, доработки нет
    assert out["winner"] == sid and out["script"]["bank"] == ITEMS[0]["id"] and not out["refined"]
    assert out["bank_offered"] == [e["id"] for e in ITEMS[:CFG["agents"]["bank"]["per_day"]]] and "Из запаса" in " ".join(log)
    assert ITEMS[0]["end"].split(" / ")[0] in json.dumps(c.last["messages"], ensure_ascii=False)
    md = evening.report(out, _spend(), [], None, "evening")
    assert f"из запаса «{ITEMS[0]['id']}»" in md
    mem = bank.remember({}, out["bank_offered"], out["script"], DAY)
    assert mem["used"] == {ITEMS[0]["id"]: DAY.isoformat()} and mem["offered"][ITEMS[1]["id"]] == 1


def test_no_winner_takes_the_best_joke_instead_of_the_template():
    a, b = (f"{DAY.isoformat()}_bank_{ITEMS[i]['id']}_black" for i in (0, 1))
    c = _client([_msg({"candidates": [], "ideas_for_editor": []}),
                 _msg({"scores": [_row(a, [2, 1, 2, 2, 2, 1, 2]), _row(b, [2, 2, 2, 2, 2, 2, 2])], "winner": b,
                       "asks": []})])
    out = evening.run_writer_critic(c, _spend(), CFG, _state(), DAY, False, [])
    assert out["winner"] is None
    log = []
    out = bank.fallback(CFG, _state(), DAY, out, log)
    assert out["winner"] == b and out["from_bank"] == ITEMS[1]["id"] and "победителя нет" in log[0]
    # сценарист не ответил вовсе (сбой API) — всё равно не шаблон
    out = bank.fallback(CFG, _state(), DAY, {"winner": None, "script": None, "why": "сбой"}, [])
    assert out["script"]["bank"] == ITEMS[0]["id"]
    # выключено или формат не собрать — как раньше
    off = copy.deepcopy(CFG)
    off["agents"]["bank"]["fallback"] = False
    assert bank.fallback(off, _state(), DAY, {"winner": None}, [])["winner"] is None
    assert bank.fallback(CFG, _state(shots=[]), DAY, {"winner": None}, [])["winner"] is None


def test_rewritten_day_frees_the_joke():
    mem = {"used": {"magic": DAY.isoformat(), "flat": "2026-12-01"}, "offered": {}}
    assert bank.remember(mem, [], {"id": "x"}, DAY)["used"] == {"flat": "2026-12-01"}


def test_morning_without_a_script_uses_the_bank():
    class D:
        files = {f"_autoedit_state/{bank.MEMORY}": {"used": {ITEMS[0]["id"]: "2026-12-01"}}}
        written = {}

        def read_json(self, path, default=None):
            return copy.deepcopy(self.files.get(path, default))

        def write_json(self, path, data):
            self.written[path] = data
    cfg = copy.deepcopy(CFG)
    cfg["drive"]["state"] = "_autoedit_state"
    d = D()
    old = evening.load_state
    evening.load_state = lambda drive, c, day=None: _state(bank=d.read_json(f"_autoedit_state/{bank.MEMORY}"))
    try:
        out = evening.morning_stock(d, cfg, DAY)
    finally:
        evening.load_state = old
    assert out["script"]["bank"] == ITEMS[1]["id"]
    assert d.written[f"_autoedit_state/agents/chosen/{DAY.isoformat()}.json"]["winner"] == out["winner"]
    assert d.written[f"_autoedit_state/{bank.MEMORY}"]["used"][ITEMS[1]["id"]] == DAY.isoformat()


def test_the_case_must_close_under_the_punchline():
    from qc import claims
    sc = bank.offer(CFG, _state(), DAY, ALLOWED, 1)[0][1]
    last = next(b for b in sc["beats"] if b["role"] == "close_click")
    assert claims.by_frames(last["on_screen"]) == [] and claims.of_beat(last) == ["shut"]
    assert claims.of_beat({"on_screen": "Shuts with a click.", "shows": ["shut"]}) == ["click", "shut"]
    # план, где чехол только закрыт (закрытия не видно), под развязку не годится
    still = _shots()[:2] + [_shot("Z#1", "closed", "closed", False, WORLD)]
    assert bank.offer(CFG, _state(shots=still), DAY, ALLOWED, 1) == []


def test_spare_for_the_morning_has_the_same_colour():
    sp = bank.spare(CFG, _state(), DAY, {"id": "x", "color": "black"})
    assert sp["color"] == "black" and sp["bank"] == ITEMS[0]["id"]
    assert bank.spare(CFG, _state(), DAY, {"id": "x", "color": "cognac"}) is None        # коньячных кадров нет
    # сценарий дня сам из запаса — запасным будет другой, а не одинаковый шаблон
    assert bank.spare(CFG, _state(), DAY, {"id": "x", "color": "black", "bank": ITEMS[0]["id"]})["bank"] == ITEMS[1]["id"]


def test_director_cannot_shorten_a_finished_joke():
    sc = bank.offer(CFG, _state(), DAY, ALLOWED, 1)[0][1]
    new, _, notes = fixes.apply(sc, [{"op": "shorten_text", "beat": 1}])
    assert new["beats"][0]["on_screen"].replace(" / ", " ") == ITEMS[0]["hook"].replace(" / ", " ") and "шутка" in " ".join(notes)


def _props(click_scr=(60, 90), text="Now you don't."):
    return {"fps": 30, "clips": [{"from": 0, "durationInFrames": 60}, {"from": 60, "durationInFrames": 120}],
            "screens": [{"from": 0, "durationInFrames": 60, "text": "Now you see / condoms.", "role": "a_introducing_open"},
                        {"from": click_scr[0], "durationInFrames": click_scr[1], "text": text, "role": "close_click"}]}


def test_punchline_comes_with_the_click():
    from planner import block2
    p = _props()
    late = block2.punch(p, [{"kind": "magnet", "t": 3.6}], 0.5)
    sc = p["screens"][1]
    assert late == 1.25 and sc["from"] == 98                                # щелчок 3.6 с, фраза с 3.25 с
    assert sc["from"] + sc["durationInFrames"] == 150                       # до карточки конца, как была
    assert sc["durationInFrames"] / 30 >= block2.TEXT_MIN_S
    # щелчок поздний — фраза раньше него, но стоит не меньше 1.5 с
    p = _props()
    block2.punch(p, [{"kind": "magnet", "t": 4.8}], 0.5)
    assert p["screens"][1]["durationInFrames"] / 30 >= block2.TEXT_MIN_S
    # щелчок сразу после склейки или его нет — не двигаем
    for cues in ([{"kind": "magnet", "t": 2.3}], [{"kind": "whoosh", "t": 3.6}], []):
        p = _props()
        assert block2.punch(p, cues, 0.5) == 0.0 and p["screens"][1]["from"] == 60


def test_same_joke_changes_colour_when_yesterday_was_the_same():
    both = _shots("black") + [{**s, "shot": {**s["shot"], "id": "c" + s["shot"]["id"]},
                               "file": {"id": "c" + s["file"]["id"], "name": "c" + s["file"]["name"]}}
                              for s in _shots("cognac")]
    sc = bank.offer(CFG, _state(shots=both), DAY, ALLOWED, 1)[0][1]
    yesterday = {"days": [{"date": "2026-12-17", "shots": ["H#1"]}]}                      # вчера — чёрный
    new = bank.alternate(CFG, _state(shots=both, used=yesterday), DAY, {**sc, "novelty_score": 3})
    assert new["color"] == "cognac" and new["bank"] == sc["bank"] and new["novelty_score"] == 3
    assert [b["on_screen"] for b in new["beats"][:3]] == [b["on_screen"] for b in sc["beats"][:3]]
    # вчера был другой цвет, кадров другого цвета нет, сценарий не из запаса — без изменений
    assert bank.alternate(CFG, _state(shots=both, used={"days": [{"date": "2026-12-17", "shots": ["cH#1"]}]}), DAY, sc) is sc
    assert bank.alternate(CFG, _state(used=yesterday), DAY, sc) is sc
    # сценарий сценариста — те же тексты и формат с другим чехлом (checks.recolour)
    own = {k: v for k, v in sc.items() if k != "bank"}
    got = bank.alternate(CFG, _state(shots=both, used=yesterday), DAY, own)
    assert got["color"] == "cognac" and got["captions"] == own["captions"] and "bank" not in got
    assert bank.alternate(CFG, _state(used=yesterday), DAY, own) is own


def test_a_joke_that_was_only_tested_is_still_new():
    old = {"date": "2026-12-17", "id": "t", "hook": ITEMS[0]["hook"].replace(" / ", " "), "caption_tt": "", "origin": "test"}
    assert bank.offer(CFG, _state(archive=[old]), DAY, ALLOWED, 1)[0][1]["bank"] == ITEMS[0]["id"]
    assert bank.offer(CFG, _state(archive=[{**old, "origin": "daily"}]), DAY, ALLOWED, 1)[0][1]["bank"] != ITEMS[0]["id"]


# ---------------------------------------------------------------- 01.01.2027 «Начинай с 1,2,3», «Включить новое»: причина купить
def _was(name, back=1, **kw):
    d = (DAY - dt.timedelta(days=back)).isoformat()
    return {"date": d, "hooks": [f"{d}_bank_{name}_black:hook"], **kw}


def test_every_second_video_starts_with_the_viewers_problem():
    pain, calm = (next(e["id"] for e in ITEMS if bool(e.get("problem")) == k) for k in (True, False))
    turn = lambda days, mem=None: bank.problem_turn(CFG, mem or {}, days, DAY)                                       # noqa: E731
    assert CFG["agents"]["bank"]["problem_every"] == 2
    assert turn([]) is True and turn([_was(calm)]) is True and turn([_was(pain)]) is False
    assert turn([_was(pain, 2), _was(calm)]) is True                                          # считается последний ролик, а не вся неделя
    assert turn([_was(pain), {**_was(calm, -3), "after": (DAY + dt.timedelta(days=3)).isoformat()}]) is False         # что выйдет после — не прошлый
    tomorrow = lambda e: {**_was(e, -1), "after": (DAY + dt.timedelta(days=1)).isoformat()}                          # noqa: E731
    assert turn([_was(calm), tomorrow(pain)]) is False and turn([_was(calm), tomorrow(calm)]) is True         # день освободился посреди готовых
    yesterday = (DAY - dt.timedelta(days=1)).isoformat()
    assert turn([], {"problem": {yesterday: True}}) is False                                  # сценарист: по id не видно, помнит память
    assert turn([_was(calm)], {"problem": {yesterday: True}}) is True                         # вышел другой ролик — верим ролику
    assert turn([{"date": yesterday, "hooks": [f"{yesterday}_ai1_punchline_black:hook"]}], {"problem": {yesterday: True}}) is False
    assert bank.problem_turn(_plain(), {}, [], DAY) is None


def test_the_queue_gives_the_day_to_its_kind():
    pain, calm = (next(e["id"] for e in ITEMS if bool(e.get("problem")) == k) for k in (True, False))
    first = bank.queue({}, DAY, [_was(calm)], CFG)
    other = bank.queue({}, DAY, [_was(pain)], CFG)
    n = sum(bool(e.get("problem")) for e in first)
    assert all(e.get("problem") for e in first[:n]) and not any(e.get("problem") for e in first[n:]) and n >= 14
    assert not any(e.get("problem") for e in other[:-n + 1]) and len(other) == len(ITEMS) - 1 - sum(not bank.in_season(e, DAY) for e in ITEMS)
    sc = bank.offer(CFG, _state(), DAY, ALLOWED, 1)[0][1]
    assert sc["problem"] is True and bank.remember({}, None, sc, DAY)["problem"] == {DAY.isoformat(): True}


def test_problem_texts_name_the_answer_and_promise_no_protection():
    """Проблема → почему плохо → чехол. Что он защищает презервативы, не обещаем: таких данных нет."""
    for e in (x for x in ITEMS if x.get("problem")):
        said = " ".join((e["hook"], e["inside"], e["end"], e["caption"])).lower()
        assert "case" in " ".join((e["inside"], e["end"])).lower(), e["id"]
        assert not re.search(r"protect|safe|secure|prevent|damage|break", said), e["id"]


def test_critic_sees_only_the_kind_of_the_day():
    sid = f"{DAY.isoformat()}_bank_{ITEMS[0]['id']}_black"
    c = _client([_msg({"candidates": [], "ideas_for_editor": []}),
                 _msg({"scores": [_row(sid, [3, 3, 3, 3, 3, 3, 3])], "winner": sid, "asks": []})])
    log = []
    evening.run_writer_critic(c, _spend(), CFG, _state(), DAY, False, log)
    assert any("начинается с проблемы" in x for x in log)
    brief, _ = evening.make_brief(CFG, _state(), DAY)
    assert brief["problem"] is True and "starts with the viewer's problem" in writer.dynamic_prompt(brief)
    brief, _ = evening.make_brief(CFG, _state(used={"days": [_was(ITEMS[0]["id"])]}), DAY)
    assert brief["problem"] is False and "starts with the viewer's problem" not in writer.dynamic_prompt(brief)


def test_every_line_has_a_scene_that_shows_what_it_names():
    """Владелец 01.01 «Делай 3,4 пункт»: «Slim in the pocket», а кармана в кадре нет. Вещь названа — у текста есть сцена, где она
    видна, и в scenes стоят только такие."""
    from qc import claims, seen
    where = {}
    for n, t in seen.takes().items():
        for st in (t.get("stage") or {}, *(m.get("stage") or {} for m in t.get("openings") or [])):
            if st.get("id"):
                where[st["id"]] = seen.about(n)
    for e in ITEMS:
        lacks = lambda w: [x for k in ("hook", "inside", "inside_short", "end") for x in claims.absent(e.get(k) or "", w)]      # noqa: E731
        if e.get("scenes"):
            assert not {i: lacks(where[i]) for i in e["scenes"] if i in where and lacks(where[i])}, e["id"]
        else:
            assert not lacks("the case in the hand"), (e["id"], "назвать сцены, где это видно")
