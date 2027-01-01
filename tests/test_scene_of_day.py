"""Сцена дня (agents/scenes, владелец 22.12: «Надо придумать логическую цепочку видео для сценариста, чтобы видео имело
смысл», «И видео должны тоже идти по логике»): сценарист пишет под сцену, которая завтра правда соберётся, а утром
монтаж берёт её дубль. Без Диска, API и ffmpeg."""
import datetime as dt
import json
from pathlib import Path

import pytest

from agents import bank, checks, critic, formats as fm, scenes, writer
from planner import daily_format, story
from qc import inside, seen
from tests.test_story import WHOLE, studio, take

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
DAY = dt.date(2027, 1, 5)
OPENS = WHOLE[:28]                                      # открыли, внутри два — и дубль кончился


@pytest.fixture
def base(monkeypatch):
    """Парк и крыша — коньяк (на крыше чехол не закрывают), стол — чёрный. Описания — как stage в qc/seen.json."""
    own = {f"{n}.mov": {"stage": {"id": n, "place": f"the {n}", "open": f"hands open it, {n}", "inside": f"it is open, {n}",
                                  "shut": f"it is shut, {n}", "suits": "a walk"}, "who": n, "shut": [] if n == "roof" else [8.0]}
           for n in ("park", "roof", "desk")}
    monkeypatch.setattr(seen, "takes", lambda: own)
    return [take("park", WHOLE, "cognac"), take("roof", OPENS, "cognac"), take("desk", WHOLE, "black", world="lifestyle_other"),
            studio("st", "c" * 20, color="cognac"), studio("st2", "c" * 20, color="black")]


def _state(shots, **k):
    return {"shots": shots, "archive": [], "used": {"days": []}, "bank": {}, **k}


def test_only_scenes_that_come_together_are_offered(base):
    got = {x["id"]: x for x in scenes.ready(base)}
    assert set(got) == {"park", "roof", "desk"}
    park = got["park"]
    assert park["take"] == ["park.mov"] and park["color"] == "cognac" and park["whole"] and park["joined"]
    assert park["see"] == ["hands open it, park", "it is open, park", "it is shut, park"]           # что под каждой строкой
    # на крыше чехол не закрывают: щелчок — чужие руки в другом месте, такая сцена — только когда другой нет
    assert not got["roof"]["whole"] and not got["roof"]["joined"]
    cognac = [x for x in got.values() if x["color"] == "cognac"]
    assert [x["id"] for x in scenes.fresh(cognac)] == ["park"] and [x["id"] for x in scenes.fresh([got["roof"]])] == ["roof"]
    assert any("коньячный" in x for x in scenes.wanted(list(got.values())))


def test_a_scene_for_short_questions_only_says_so(base, monkeypatch):
    """Створка поднимется раньше, чем дочитают длинный вопрос: сцену предлагаем, но сценарист знает предел."""
    real = scenes.chains
    monkeypatch.setattr(scenes, "chains", lambda sc, sh, ctx, take=None: [] if take == ["park.mov"] and
                        len(sc["hook"]["text"][0].replace("/", "").split()) > scenes.SHORT_WORDS else real(sc, sh, ctx, take))
    got = {x["id"]: x for x in scenes.ready(base)}
    assert got["park"]["words"] == 4 and got["desk"]["words"] is None
    lines = "\n".join(writer.scene_lines({"scenes": list(got.values()), "allowed": [("question_answer", x["color"], x["world"]) for x in got.values()]}))
    park, desk = (lines.split(f"### {n}")[1].split("###")[0] for n in ("park", "desk"))
    assert "at most 4 words" in park and "at most" not in desk


def test_writer_knows_how_long_a_line_each_scene_can_carry(base, monkeypatch):
    """23.12: на 27.12 сценарист написал длиннее, чем держит снятое, — выбыли все. Предел каждой строки он видит заранее."""
    rows = lambda t: 1 if len(t) <= 17 else 2                                             # noqa: E731
    def fits(sc, shots):
        q, inside_, click = sc["hook"]["text"][0], *(b["on_screen"] for b in sc["beats"][1:])
        tight = sc["take"] == ["park.mov"]
        return "нет кадров" if tight and (rows(inside_) > 1 or len(q.replace("/", "").split()) > 5) else None
    monkeypatch.setattr(scenes, "fits", fits)
    x = {"color": "cognac", "take": ["park.mov"], "act3d": False}
    assert scenes.room(x, base) == (5, scenes.ROW, scenes.ROWS) and scenes.room({**x, "take": ["desk.mov"]}, base) == (6, scenes.ROWS, scenes.ROWS)
    text = " ".join(writer.scene_lines({"scenes": [{"id": "park", "color": "cognac", "world": "w", "place": "a park", "see": ["1", "2", "3"], "room": (5, 16, 32)}],
                                        "allowed": [("question_answer", "cognac", "w")]}))
    assert "up to 5 words on two rows" in text and "`inside` one row, 16 characters" in text and "`click` two rows, 17 characters a row" in text
    monkeypatch.setattr(scenes, "fits", lambda sc, shots: "нет кадров" if sc["take"] == ["roof.mov"] else None)
    assert scenes.room({**x, "take": ["roof.mov"]}, base) is None
    got = fm.options(CFG, base, [], DAY)
    assert got["scenes"] and all(s["room"] for s in got["scenes"])                         # сцену, где не встанет ничего, не предлагаем


def test_one_row_scene_takes_only_short_questions(base, monkeypatch):
    """27.12, стол с монитором: ровная стена — 400 px сверху, вторая строка легла бы на рамку экрана и белую страницу."""
    monkeypatch.setattr(seen, "things", lambda name: 0.207 if name == "park.mov" else None)
    got = {x["id"]: x for x in scenes.ready(base)}
    assert got["park"]["words"] == scenes.FLAT_WORDS and got["park"]["whole"] and got["desk"]["words"] is None
    x = {**got["park"], "room": scenes.room(got["park"], base)}
    assert x["room"] == (3, scenes.ROW, scenes.ROW) and scenes.room(got["desk"], base) == (6, scenes.ROWS, scenes.ROWS)
    text = " ".join(writer.scene_lines({"scenes": [x], "allowed": [("question_answer", x["color"], x["world"])]}))
    assert "`hook` and `hook_backup` one row, 3 words and 18 characters" in text
    sc = lambda *lines: {**scenes._script("cognac", lines), "take": ["park.mov"]}                        # noqa: E731
    assert scenes.fits(sc("Spot the difference.", "Same condom case.", "Only one clicks."), base) is None
    assert "нет кадров" in scenes.fits(sc("Where do / condoms live?", "Same condom case.", "Only one clicks."), base)
    assert [scenes.over((3, 16, 16), h, "Two inside.", "It clicks.") for h in ("Spot the difference.", "Look / closer.", "Condoms, but organised?", "What is in here?")] == [0, 1, 1, 1]
    for trio in (g["chosen"] for g in scenes.chains(sc("Spot the difference.", "Same condom case.", "Only one clicks."), base, scenes.context(base), ["park.mov"])):
        ks = [c["frame"][0] for c in trio]
        assert {c["frame"][2] for c in trio} == {270} and all(abs(a - b) >= story.STEP for a, b in zip(ks, ks[1:]))        # куски видны как куски


def test_rows_of_a_line_are_counted_like_on_screen():
    assert [scenes.rows(t) for t in ("Two, to be exact.", "Two works, on loan", "Packing: phone, / keys, condoms.", "Packing light: / keys, phone, condoms.",
                                     "Tonight's collection is complete.")] == [1, 2, 2, 3, 3]
    assert scenes.over((4, scenes.ROW, scenes.ROWS), "Exhibit one: / the condom case", "Two, well kept.", "Tonight's collection is complete.") == 2
    assert scenes.over(None, "a", "b", "c") == 0 == scenes.over((6, 32, 32), "Where do condoms / go on dates?", "Always ready for two.", "And nobody ever knows.")


def test_one_long_line_does_not_lose_the_whole_script(base, monkeypatch):
    """23.12: сценарист написал развязку в три строки экрана и вопрос без слова «condom» — выбыли два сценария из трёх, хотя его
    же другие варианты вставали. Теперь код берёт их: сначала как написано, потом то, что помещается, с меньшим числом замен."""
    from agents import evening
    from tests.test_agents import WRITTEN
    raw = {**WRITTEN, "scene": "park", "format": "question_answer", "hook": "Exhibit one: / the condom case", "hook_backup": "Exhibit one: / condoms",
           "hook_options": ["Exhibit one: / the condom case", "A museum piece"], "inside": "Two, on loan.", "inside_short": "Two, on loan.",
           "click": "Tonight's collection is complete.", "click_short": "Museum closed."}
    ways = writer.wordings(raw, (4, scenes.ROW, scenes.ROW))
    assert ways[0] is raw and len(ways) == 1 + 3 * 2 - 1                                                            # одинаковые строки не повторяются
    assert (ways[1]["hook"], ways[1]["click"]) == ("Exhibit one: / condoms", "Museum closed.")                     # помещается всё
    assert writer.wordings({"beats": []}) == [{"beats": []}]                                                        # запас: строки одни
    seen = []
    def check(c, sc, *a):
        lines = [b["on_screen"] for b in sc["beats"][:3]]; seen.append(lines)
        return (["нет кадров: длинно"] if scenes.over((4, scenes.ROW, scenes.ROW), *lines) else []), sc
    monkeypatch.setattr(evening.chk, "check", check)
    brief = {"allowed": [], "scenes": [{"id": "park", "color": "cognac", "world": "w", "take": ["park.mov"], "place": "p", "see": ["1", "2", "3"], "room": (4, 16, 16)}]}
    errs, c, sc, why = evening.settle(raw, CFG, {"shots": base, "archive": []}, brief, DAY, 1)
    assert errs == [] and len(seen) == 2 and why == "нет кадров: длинно" and "_ai2_" in sc["id"] and c["as_written"]["click"] == "Museum closed."
    assert sc["hook"]["text"] == ["Exhibit one: / condoms"] and sc["beats"][2]["on_screen"] == "Museum closed." and sc["take"] == ["park.mov"]
    monkeypatch.setattr(evening.chk, "check", lambda c, sc, *a: (["нет кадров: никак"], sc))
    monkeypatch.setattr(evening, "TRIES", 3)
    errs, c, sc, why = evening.settle(raw, CFG, {"shots": base, "archive": []}, brief, DAY, 1)
    assert errs == ["нет кадров: никак"] and why == "" and sc["hook"]["text"] == [raw["hook"]]                     # причина — о том, что написано


def test_lines_that_push_the_click_to_another_place_are_refused(base, monkeypatch):
    c = writer.expand(_written(), CFG, scenes.ready(base))
    sc = writer.to_script(c, CFG, DAY, 0)
    assert scenes.fits(sc, base) is None
    real = scenes.chains
    monkeypatch.setattr(scenes, "chains", lambda *a: [{**g, "elsewhere": True} for g in real(*a)])
    assert "закрывается в другом месте" in scenes.fits(sc, base)


def test_a_scene_rests_after_its_day(base):
    yesterday = (DAY - dt.timedelta(days=2)).isoformat()
    days = [{"date": yesterday, "shots": ["park#0"], "segments": [], "first_shots": ["park#0"]}]
    got = {x["id"]: x for x in scenes.ready(base, days, DAY)}
    assert got["park"]["rest"] and not got["roof"]["rest"]
    assert [x["id"] for x in scenes.fresh([got["park"], got["roof"]])] == ["roof"]


def test_tomorrow_is_described_by_scenes(base):
    o = fm.options(CFG, base, [], DAY)
    assert {x["id"] for x in o["scenes"]} == {"park", "desk"} and not o["need_studio3d"]
    assert {(c, w) for _, c, w in o["allowed"]} == {("cognac", "street_hands"), ("black", "lifestyle_other")}
    assert {f for f, _, _ in o["allowed"]} <= set(writer.visible(CFG))
    # цвет — через день, как раньше
    days = [{"date": (DAY - dt.timedelta(days=1)).isoformat(), "shots": ["desk#0"], "hooks": ["x_black:hook"]}]
    assert [x["id"] for x in fm.options(CFG, base, days, DAY)["scenes"]] == ["park"]
    # карты «внутри видно» нет — по видам кадра, как раньше
    blind = [{**s, "shot": {k: v for k, v in s["shot"].items() if k != "inside"}} for s in base]
    assert not scenes.on(CFG, blind) and fm.options(CFG, blind, [], DAY)["scenes"] == []


def _written(**k):
    return {"scene": "park", "format": "question_answer", "hook_mechanic": "question", "angle": "a compliment",
            "story": "Somebody likes the wallet, and the truth is even better.", "hook_options": [], "hook": "Is that / a condom case?",
            "hook_backup": "Where did you / buy that wallet?", "inside": "Two, right here.", "click": "Good eye.", "pace": "medium",
            "captions": {"tiktok": "Compliments are always welcome. plaire.eu #plaire #condomcase #edc",
                         "instagram": "Compliments are always welcome. plaire.eu #plaire #condomcase #edc", "pinned_comment": "City or beach? 👇"},
            "why": "a real question", **k}


def _check(c, shots, archive=()):
    o = fm.options(CFG, shots, [], DAY)
    x = writer.expand(c, CFG, o["scenes"])
    return checks.check(x, writer.to_script(x, CFG, DAY, 0), CFG, shots, o["allowed"], list(archive))


def test_written_lines_are_checked_against_the_scene(base):
    errs, sc = _check(_written(), base)
    assert errs == [], errs
    assert sc["take"] == ["park.mov"] and [b.get("on_screen") for b in sc["beats"][:3]] == ["Is that / a condom case?", "Two, right here.", "Good eye."]
    line = critic.brief_line(sc)
    assert "scene park" in line and "as it clicks shut (it is shut, park): «Good eye.»" in line and "the thought:" in line
    # строка про закрытие, пока чехол открыт; про содержимое — когда он уже закрыт; пустая развязка; вчерашняя развязка
    assert any("ещё открыт" in e for e in _check(_written(inside="It clicks shut."), base)[0])
    assert any("уже закрыт" in e for e in _check(_written(click="Two inside."), base)[0])
    assert any("пустая" in e for e in _check(_written(click=" "), base)[0])
    old = [{"id": "o", "date": "2027-01-03", "hook": "Another one entirely.", "caption_tt": "", "on_screen": ["Another one entirely.", "Two.", "Good eye"]}]
    assert any("уже была" in e for e in _check(_written(), base, old)[0])
    # сцены нет в списке — кандидат выбывает
    assert _check(_written(scene="roof"), base)[0] == ["сцены «roof» завтра нет"]


def test_the_morning_takes_the_scene_the_lines_were_written_for(base):
    other = take("beach", WHOLE, "cognac", hero_score=9)
    ctx = scenes.context(base)
    sc = story.shape(scenes._script("cognac"))
    first = lambda s: story.cast(s, base + [other], ctx, 0.5, 120)["chosen"][0]["shot"]["file"]["name"]      # noqa: E731
    assert first(sc) == "beach.mov" and first({**sc, "take": ["park.mov"]}) == "park.mov"
    got = story.cast(sc, base + [other], ctx, 0.5, 120, only=["park.mov"])
    assert got["ok"] and got["chosen"][0]["shot"]["file"]["name"] == "park.mov"


def test_lines_written_for_a_scene_do_not_move_to_another_case(base):
    errs, sc = _check(_written(), base)
    assert errs == [] and checks.recolour(sc, CFG, base, "black") is None              # строки написаны под свою сцену
    # шутка из запаса — другое дело: ей ищут сцену с другим чехлом
    joke = next(s for _, s in bank.offer(CFG, _state(base), DAY, [("punchline", "cognac", "street_hands")], len(bank.items()))
                if not next(e for e in bank.items() if e["id"] == s["bank"]).get("scenes"))                       # не привязана к одной съёмке
    days = [{"date": (DAY - dt.timedelta(days=1)).isoformat(), "shots": ["park#0"], "hooks": ["x_cognac:hook"]}]
    got = bank.alternate(CFG, _state(base, used={"days": days}), DAY, joke)
    assert got["bank"] == joke["bank"] and got["color"] == "black" and got["scene"] == "desk"


def test_jokes_are_told_where_they_belong(base):
    o = fm.options(CFG, base, [], DAY)
    got = dict((s["bank"], s) for _, s in bank.offer(CFG, _state(base), DAY, o["allowed"], len(bank.items()), o["scenes"]))
    assert len(got) > 20 and all(s["take"] in (["park.mov"], ["desk.mov"]) and s["scene"] in ("park", "desk") for s in got.values())
    assert not {"bagmatch", "whitegloves", "citybreak"} & set(got) and got["essentials"]["scene"] == "desk"      # сумки и перчаток здесь нет, часы — на столе
    assert got["blackcase"]["color"] == "black"
    # запасной выход: места — из сцен, цвет — не вчерашний
    places, found = bank.anywhere(CFG, _state(base), "black", DAY)
    assert {p[1] for p in places} == {"cognac"} and {x["id"] for x in found} == {"park", "desk"}


def test_every_scene_named_in_the_bank_is_described():
    named = {x["stage"]["id"]: x["stage"] for t in seen.takes().values() for x in (t, *(t.get("openings") or ())) if x.get("stage")}
    assert all(i in named for e in bank.items() for i in e.get("scenes") or [])
    for st in named.values():                                      # текст — для модели: по-английски, без цифр
        assert all(v.isascii() and not any(ch.isdigit() for ch in v) for v in st.values()), st


def test_the_template_of_the_day_answers_its_own_hook():
    assert set(daily_format.STORY_LINES) == set(daily_format.HOOKS)
    for sc in (x for k in range(7) for x in daily_format.scripts_for(DAY + dt.timedelta(days=k))):
        got = story.shape(sc)
        assert [b["on_screen"] for b in got["beats"]] == [sc["hook"]["text"][0], *daily_format.STORY_LINES[sc["hook"]["text"][0]]]
        assert not [e for e in checks.texts_errors(got) if e.startswith("экран")], sc["id"]


def test_context_carries_the_memory_of_the_morning(base):
    d = lambda n: (DAY - dt.timedelta(days=n)).isoformat()                                                # noqa: E731
    days = [{"date": d(3), "shots": ["roof#0"], "first_shots": ["roof#0"]}, {"date": d(1), "shots": ["desk#0"], "segments": ["st#1"], "first_shots": ["desk#0"]}]
    c = scenes.context(base, days, DAY)
    assert c.recent_shots == {"desk#0", "st#1"} and c.avoid_first == {"roof#0", "desk#0"}
    assert c.recent_files == {"desk.mov", "st.mov"} and c.first_files == {"roof.mov", "desk.mov"}
    assert inside.proof(base[0]["shot"]["inside"])["open"]
