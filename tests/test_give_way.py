"""Чехол держат у верха кадра, надпись уступает ему место (planner/story.give_way) — только в пробе с хвостом :short.

Владелец 02.01.2027: «почему нет роликов с сумкой?» → «Собрать пробу»."""
import pytest

from agents.beats import reading_s
from planner import lines, story, trial
from qc import seen
from tests.test_story import WHOLE, take

HOOK = {"n": 1, "role": "hook", "on_screen": "Packing light?"}
INSIDE = {"n": 2, "role": "open_inside", "on_screen": "My case."}


@pytest.fixture
def rises(monkeypatch):
    """Дубль, где чехол сначала ниже надписи, с 1,5 с — у самого верха, с 4 с — снова ниже."""
    path = [[0.0, 30, 60], [1.4, 30, 60], [1.5, 8, 60], [3.9, 8, 60], [4.0, 30, 60], [8.0, 30, 60]]
    monkeypatch.setattr(seen, "takes", lambda *_: {"a.mov": {"path": path}})
    monkeypatch.setattr(seen, "span", lambda name, a, b: (min(p[1] for p in path if a <= p[0] <= b or p[0] <= a < path[min(path.index(p) + 1, 5)][0]) / 100, 0.6))
    return take("a", WHOLE, box=(0.08, 0.6))


def test_daily_films_never_give_way(rises):
    assert not story.WAY["on"]
    assert story.places(HOOK, rises, 0.0, 3.0, 0.0, 300) == []


def test_question_fades_when_the_case_comes(rises, monkeypatch):
    monkeypatch.setitem(story.WAY, "on", True)
    got = story.places(HOOK, rises, 0.0, 3.0, 0.0, 300)
    assert got and all(f[2][0] == "till" for f in got)
    till = got[0][2][1]
    assert till >= reading_s(HOOK["on_screen"]) - lines.SEEN_S - lines.FADE_S / 2                # прочесть успели
    assert till + lines.FADE_S / 2 <= 1.5 + 1e-6                                                 # и к приходу чехла почти погас
    assert story.places(HOOK, rises, 0.9, 3.0, 0.0, 300) == []                                   # чехол придёт раньше — так нельзя


def test_answer_waits_until_the_place_is_free(rises, monkeypatch):
    monkeypatch.setitem(story.WAY, "on", True)
    got = story.places(INSIDE, rises, 2.0, 4.0, 0.0, 300)
    assert got and got[0][2][0] == "from" and got[0][2][1] >= 1.9
    assert story.places(INSIDE, rises, 2.0, 2.3, 0.0, 300) == []                                 # места осталось на миг — не прочесть
    assert story.places({**INSIDE, "n": 3}, rises, 2.0, 4.0, 0.0, 300) == []                     # развязка стоит до конца: ей место нужно всегда


def test_trial_tail():
    got = trial.parse("try:packlight@from_bag:1798113981820:smooth:first:short")
    assert got["short"] and got["first"] and got["smooth"] and got["tracks"] == ["1798113981820"] and got["scene"] == "from_bag"
    assert not trial.parse("try:packlight@from_bag:calm").get("short")


def test_take_is_marked_in_order():
    """Точный путь чехла: по времени, верх выше низа."""
    path = seen.takes()["IMG_1945.mov"]["path"]
    assert [p[0] for p in path] == sorted({p[0] for p in path}) and all(0 < p[1] < p[2] < 100 for p in path)
