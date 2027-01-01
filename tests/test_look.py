"""Новый дубль система смотрит сама (qc/look; владелец 25.12: «Также я буду загружать свои новые ролики»)."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from planner import story
from qc import inside, look, seen

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
NAME = {v: k for k, v in look.STATE.items()}
BAR = {"color": "black", "second_case": False, "edited": False, "faces": [], "rivals": [], "labels": [], "world": "lifestyle_other",
       "setting": "indoor_lifestyle", "hands": "bare", "alive": False, "hands_look": "short nails, a silver ring", "like": "new", "same_hands": False, "score": 7, "id": "Bar 2", "place": "a dark bar counter",
       "open": "hands open the black case", "inside": "two condoms under the strap", "shut": "the flap falls shut",
       "suits": "a night out", "scene": "hands open a black case at a bar and shut it"}


@pytest.fixture(autouse=True)
def forget():
    yield
    seen.AUTO.clear()
    getattr(seen.takes, "cache_clear", lambda: None)()


def at(sp, t):
    return next((c for a, b, c in sp if a <= t < b), sp[-1][2])


def take(name="NEW_1.MOV", D=8.0, **kw):
    v = {"world": "street_hands", "color": "cognac", "action": "open", "hands": "bare", "start_state": "closed", "end_state": "closed",
         "shows_inside": True, "hero_score": 5, "case_bbox": [0.3, 0.4, 0.4, 0.3], "setting": "street", "both_colors_in_frame": False,
         "case_visible_ratio": 1.0, "focus_ok": True}
    return {"id": f"ID_{name}", "name": name, "path": name, "size": 100, "modtime": "2026-12-25T18:00:00Z",
            "probe": {"duration": D, "hdr": False, "has_audio": True, "width": 1080, "height": 1920},
            "shots": [{"id": f"ID_{name}#{a:.2f}-{a + 4:.2f}", "start": a, "end": a + 4, "dur": 4.0,
                       "metrics": {"sharpness": 200.0, "clip_high": 0.0, "text_luma": 0.5}, "vision": dict(v)} for a in (0.0, 4.0)], **kw}


class Eyes:
    """Модель, которая видит дубль так, как записано в truth; fast — если второй раз видит иначе."""

    def __init__(self, truth, fast=None, holds="filled", reads="", stop="end_turn", **about):
        self.truth, self.fast, self.holds, self.reads, self.stop, self.about, self.asked = truth, fast or truth, holds, reads, stop, about, []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.asked.append(kw)
        ts = [t for kind, t in SHOWN if kind == "small"]
        big = [t for kind, t in SHOWN if kind == "big"]
        SHOWN.clear()
        if "color" in kw["output_config"]["format"]["schema"]["properties"]:
            out = {**BAR, **self.about, "frames": [{"k": i, "state": NAME[at(self.truth, t)], "box": [20, 40, 70, 80]} for i, t in enumerate(ts)]}
        else:
            out = {"frames": [{"k": i, "state": NAME[at(self.fast, t)]} for i, t in enumerate(ts)],
                   "big": [{"b": i, "holds": self.holds, "reads": self.reads} for i in range(len(big))]}
        return NS(content=[NS(type="text", text=json.dumps(out))], stop_reason=self.stop,
                  usage=NS(input_tokens=9000, output_tokens=2000, cache_read_input_tokens=0, cache_creation_input_tokens=0, server_tool_use=None))


SHOWN = []


@pytest.fixture
def film(monkeypatch):
    """Кадры без ffmpeg: запоминаем, какие моменты показали модели."""
    def frames(src, a, b, fps, probe, side=look.SIDE):
        n = max(1, round((b - a) * fps))
        SHOWN.extend([("big", a)] if side == look.BIG else [("small", a + (i + 0.5) / fps) for i in range(n)])
        rng = np.random.default_rng(1)
        return [rng.integers(0, 255, (64, 36, 3), np.uint8) for _ in range(n)]
    from audio import live_click
    monkeypatch.setattr(look, "frames", frames)
    monkeypatch.setattr(live_click, "find", lambda src, a, b: None)
    SHOWN.clear()


def cfg(**kw):
    c = copy.deepcopy(CFG)
    c["index"]["look"] = {**c["index"]["look"], "enabled": True, **kw}
    return c


def spend(c):
    from agents import llm
    return llm.Spend(c, {})


WHOLE = [[0, 1.6, "c"], [1.6, 2.3, "o"], [2.3, 4.6, "i"], [4.6, 5.1, "o"], [5.1, 8.0, "c"]]


# ------------------------------------------------------------------ ответы → разметка
def test_letters_need_an_answer_for_almost_every_frame():
    rows = [{"k": i, "state": "closed" if i < 20 else "inside"} for i in range(40) if i != 25]
    assert look.letters(rows, 40) == "c" * 20 + "i" * 20
    assert look.letters(rows[:30], 40) is None and look.letters([], 0) is None


def test_one_odd_frame_is_a_slip_of_the_answer():
    assert look.clean("cccicccooiiieiii") == "cccccccooiiiiiii"
    assert look.clean("ccoiicc") == "ccoiicc"


def test_borders_lie_between_frames():
    assert look.spans([(0.125, "c"), (0.375, "c"), (0.625, "o"), (0.875, "i")], 1.0) == [[0.0, 0.5, "c"], [0.5, 0.75, "o"], [0.75, 1.0, "i"]]


def test_second_look_only_where_the_flap_moves():
    pts = [(k * 0.25 + 0.125, c) for k, c in enumerate("nncccooiiiiiiiiiiiicccnn")]
    got = look.windows(pts, 6.0)
    assert len(got) == 2                                            # появление и уход чехла — не створка
    assert got[0][0] <= 1.0 and got[0][1] >= 2.0 and got[1][0] <= 4.6 <= got[1][1]


def test_two_answers_about_open_and_shut_are_compared():
    slow = [(k / 4, "c") for k in range(8)]
    assert look.differ(slow, [(k / 12, "c") for k in range(24)])[0] == 0
    bad, n = look.differ(slow, [(k / 12, "i") for k in range(24)])
    assert bad == n == 8
    assert look.differ([(1.0, "o")], [(1.0, "i")]) == (0, 0)        # на переходе сходиться незачем


def test_forbidden_piece_leaves_the_case_out():
    assert look.without([[0, 2, "c"], [2, 5, "i"]], [(3.0, 3.5)]) == [[0, 2, "c"], [2, 3.0, "i"], [3.0, 3.5, "n"], [3.5, 5, "i"]]
    assert look.without([[0, 2, "c"]], [(0.0, 9.0)]) == [[0, 2, "n"]]


# ------------------------------------------------------------------ планы — как нарезано глазами
@pytest.mark.parametrize("name", ["IMG_8801.MOV", "IMG_1278.mov", "IMG_1955.mov", "IMG_2007.MOV", "IMG_1945.mov", "IMG_2012.MOV"])
def test_cuts_show_the_same_as_cuts_made_by_eye(name):
    t = seen._eye()[name]
    got = look.cuts(look.without(t["spans"], [tuple(x) for x in CFG["exclude_ranges"].get(name) or []]))
    st = lambda a, b: "".join(at(t["spans"], a + (i + 0.5) / 4) for i in range(round((b - a) * 4)))      # noqa: E731
    entry = lambda a, x: {"v": inside.VERSION, "fps": 4, "a": a, "st": x, "full": [float(c == "i") for c in x], "crop": [None] * len(x)}      # noqa: E731
    pr = [inside.proof(entry(c["start"], st(c["start"], c["end"]))) for c in got]
    assert any(p and p["open"] for p in pr)                         # план, где чехол открывают и видно два
    for s in t["shut"]:                                             # щелчок — внутри плана: видно, что закрывают, и что закрыт
        assert any(c["start"] <= s - 0.6 and s + 0.8 <= c["end"] for c in got), (name, s, got)
    assert all(1.2 <= c["end"] - c["start"] <= 8.1 for c in got)


def test_case_that_goes_into_the_bag_is_shown_to_the_end():
    """25.12: на террасе чехол закрывают и кладут в сумку, а план кончался, когда его только несли."""
    sp = [[0, 1.0, "c"], [1.0, 1.6, "o"], [1.6, 3.2, "i"], [3.2, 3.8, "o"], [3.8, 5.4, "c"], [5.4, 7.0, "n"]]
    shut = lambda bad=(): next(c for c in look.cuts(look.without(sp, bad), bad) if c["start"] < 3.2 < 3.8 < c["end"])        # noqa: E731
    assert shut()["end"] == 5.7
    assert shut([(5.5, 7.0)])["end"] == 5.4 and shut([(5.0, 7.0)])["end"] == 5.0                 # дальше — запрещённое: не показываем
    stays = [*sp[:4], [3.8, 7.4, "c"], [7.4, 9.0, "n"]]                                         # долго держат в руках — это уже не одно действие
    assert max(c["end"] for c in look.cuts(stays) if c["start"] < 3.8) <= 7.2


def test_take_without_its_own_click_runs_backwards():
    only = [[0, 3.4, "n"], [3.4, 5.4, "c"], [5.4, 6.05, "o"], [6.05, 7.65, "i"], [7.65, 8.4, "e"]]             # здесь чехол только открывают
    b = look.backwards(only, {"id": "terrace", "place": "a terrace", "inside": "two condoms"}, "hands open a case")
    assert b["shut"] == [5.4] and b["from"] <= 4.4 and 7.0 <= b["to"] <= 7.65 and "shut" in b["stage"] and "open" not in b["stage"]
    eye = seen._eye()["IMG_1393.mov"]                                # здесь чехол только закрывают
    b = look.backwards(eye["spans"], {"id": "gloves", "place": "grey"}, "gloves shut a case")
    assert b["shut"] == [] and b["from"] < 1.5 and 4.9 <= b["to"] <= 6.4 and "open" in b["stage"]
    assert look.backwards(WHOLE, {}, "") is None                     # есть и открытие, и щелчок


# ------------------------------------------------------------------ дубль целиком
def test_new_take_becomes_a_scene(film):
    f, eyes = take(), Eyes(WHOLE)
    got, pics = look.describe(Path("x.mov"), f, eyes, spend(cfg()), cfg(), {"fountain": {"place": "a fountain", "spot": "a fountain", "who": "bracelet", "hands": None}})
    t = got["take"]
    assert [c for _, _, c in t["spans"]] == ["c", "o", "i", "o", "c"]
    assert all(abs(a - x) <= 0.09 for (a, _, _), (x, _, _) in zip(t["spans"], WHOLE))           # точность — кадр из 12
    assert len(t["shut"]) == 1 and abs(t["shut"][0] - 5.1) <= 0.09 and t["dur"] == 8.0
    assert t["stage"] == {"id": "bar", "place": "a dark bar counter", "suits": "a night out", "open": "hands open the black case",
                          "inside": "two condoms under the strap", "shut": "the flap falls shut"}
    assert t["who"] == "take:NEW_1.MOV" and "back" not in t and t["path"][2] == [1.0, 40 - look.SPARE, 80 + look.SPARE]
    assert all(c["vision"]["color"] == "black" and c["vision"]["case_bbox"] == [0.2, 0.4, 0.5, 0.4] for c in t["cuts"])
    first, second = eyes.asked
    assert first["model"] == CFG["claude"]["qc_model"] and first["fallbacks"] == "default" and "tool_choice" not in first
    pictures = [sum(x["type"] == "image" for x in q["messages"][0]["content"]) for q in eyes.asked]
    assert pictures[0] == 32 and 10 <= pictures[1] <= look.MOST
    # монтаж видит дубль как просмотренный глазами: открывают, внутри, закрывают
    seen.learn({"files": {"1": {**f, "look": got}}})
    assert seen.auto("NEW_1.MOV") and [s["shot"]["vision"]["color"] for s in seen.cuts(f)] == ["black"] * len(t["cuts"])


def test_known_place_rests_and_known_hands_close_the_case(film):
    known = {"bar": {"place": "a bar", "spot": "a bar", "who": "ring", "hands": "a silver ring"}}
    see = lambda **kw: look.describe(Path("x.mov"), take(), Eyes(WHOLE, **kw), spend(cfg()), cfg(), known)[0]["take"]             # noqa: E731
    t = see(like="bar", same_hands=True)
    assert (t["stage"]["id"], t["stage"]["spot"], t["who"]) == ("bar_a", "a bar", "ring")
    assert t["stage"]["place"] == "a dark bar counter"               # слова — свои: чужие рассказали бы, чего в кадре нет
    assert see(like="bar")["who"] == see(like="new", same_hands=True)["who"] == "take:NEW_1.MOV"
    assert "spot" not in see()["stage"]
    seen.learn({"files": {"1": {**take(), "look": {"take": t}}}})
    assert look.places()["bar_a"] == {"place": "a dark bar counter", "spot": "a bar", "who": "ring", "hands": "short nails, a silver ring"}


def test_click_is_later_than_the_flap_looks_shut(film, monkeypatch):
    """Экзамен 25.12: на вид створка легла, а магнит щёлкнул через треть секунды — пока её прижимала рука. Перчатки — +0,43."""
    from audio import live_click
    for real in (5.29, 5.43, 5.53):
        asked = []
        monkeypatch.setattr(live_click, "find", lambda src, a, b: asked.append((a, b)) or (real if a < real < b - live_click.EDGE else None))
        got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE), spend(cfg()), cfg(), {})
        assert got["take"]["shut"] == [real] and all(a < 5.1 - 0.2 for a, _ in asked)
    monkeypatch.setattr(live_click, "find", lambda src, a, b: None)                              # не слышно — момент по кадрам
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE), spend(cfg()), cfg(), {})
    assert abs(got["take"]["shut"][0] - 5.1) <= 0.09


def test_louder_knock_after_the_click_is_not_the_magnet(monkeypatch):
    """Экзамен 26.12, стол с часами: магнит щёлкнул в 5,10 с, а в 5,56 с был стук погромче — щелчок ролика опоздал бы."""
    from audio import physics
    sr, n = physics.SR, int(8 * physics.SR)
    x, noise = np.zeros((n, 2)), np.random.default_rng(3).normal(0, 1, n)
    for t, loud in ((5.10, 0.10), (5.56, 0.30)):
        k = int(t * sr)
        x[k:k + 480] += (loud * noise[:480] * np.exp(-np.arange(480) / 90))[:, None]
    x += 1e-5 * noise[:, None]
    monkeypatch.setattr(physics, "load", lambda path: x)
    assert abs(look.click(Path("x.mov"), 4.91) - 5.10) < 0.01
    assert look.click(Path("x.mov"), 1.0) == 1.0


def _sounds(monkeypatch, *hits):
    """Дорожка, где слышно только hits: [(секунда, громкость)]."""
    from audio import physics
    sr, n = physics.SR, int(8 * physics.SR)
    x, noise = np.zeros((n, 2)), np.random.default_rng(3).normal(0, 1, n)
    for t, loud in hits:
        k = int(t * sr)
        x[k:k + 480] += (loud * noise[:480] * np.exp(-np.arange(480) / 90))[:, None]
    x += 1e-5 * noise[:, None]
    monkeypatch.setattr(physics, "load", lambda path: x)


def test_faint_rustle_of_the_flap_is_not_the_magnet(monkeypatch):
    """27.12, первая новая съёмка владельца: модель увидела «закрыт» в 3,99 с, в 4,10 с створка шуршит, магнит щёлкает в 4,73 с —
    в сто раз громче. Щелчок ролика встал бы на полуоткрытый чехол."""
    _sounds(monkeypatch, (4.10, 0.002), (4.73, 0.20))
    assert abs(look.click(Path("x.mov"), 3.992) - 4.73) < 0.01
    _sounds(monkeypatch, (4.95, 0.20))                               # рядом тихо, а стук почти через секунду — не щелчок
    assert look.click(Path("x.mov"), 4.0) == 4.0


def test_flap_is_still_closing_until_the_magnet_clicks():
    sp = [[0.0, 1.2, "c"], [1.2, 1.4, "o"], [1.4, 3.9, "i"], [3.9, 3.992, "o"], [3.992, 5.25, "c"], [5.25, 6.0, "n"]]
    got = look.landed(sp, [(3.992, 4.73)])
    assert got[3] == [3.9, 4.69, "o"] and got[4] == [4.69, 5.25, "c"] and got[:3] == sp[:3] and got[5] == sp[5]
    assert sp[4][0] == 3.992                                         # исходная разметка не тронута
    assert look.landed(sp, [(3.992, 4.3)]) == sp                     # треть секунды прижимает рука — чехол уже закрыт
    assert look.landed(sp, [(3.992, 5.6)]) == sp                     # звук после того, как чехол убрали, — не его


SCREEN = [[0.0, 1.241, "c"], [1.241, 1.409, "o"], [1.409, 3.909, "i"], [3.909, 4.689, "o"], [4.689, 5.25, "c"], [5.25, 6.015, "n"]]


def test_short_take_is_stretched_by_its_own_frames():
    """27.12: новая съёмка — 6 с на 60 к/с. Без замедления «внутри» брали из студии, а закрытый чехол убирали через полсекунды."""
    inside_, shut = look.easier(SCREEN, 56.7)
    assert (inside_["from"], shut["to"]) == (1.409, 5.25) and inside_["to"] < 3.909 and 4.689 < shut["from"] < 4.8
    assert {inside_["speed"], shut["speed"]} == {0.5}                  # 60 к/с на половине — ровно 30 настоящих кадров
    s = seen.ramps([inside_, shut])
    assert seen._later(5.25, s) - seen._later(4.689, s) >= story.AFTER_S and seen._later(5.25, s) - 0.64 == pytest.approx(look.NEED, abs=0.01)
    assert seen._later(1.409, s) == 1.409 and seen._later(4.689, s) - seen._later(3.909, s) == pytest.approx(0.78)       # раскрытие и щелчок — как сняты
    assert look.easier(SCREEN, 30.0) == look.easier(SCREEN, None) == []                                       # 30 к/с — кадры бы задвоились
    assert look.easier(SCREEN[:3], 60.0) == []                                                                # не закрывают
    for name in ("IMG_2007.MOV", "IMG_1955.mov", "IMG_8801.MOV"):
        assert look.easier(seen._eye()[name]["spans"], 60.0) == [], name                                      # и так хватает


def _wall(edge, h=512, w=288):
    rng = np.random.default_rng(5)
    fr = np.full((h, w, 3), (40, 120, 235), np.uint8)
    if edge < 1:
        fr[round(edge * h):] = rng.integers(0, 255, (h - round(edge * h), w, 3), dtype=np.uint8) // 40 * 40
        fr[round(edge * h):round(edge * h) + 12] = 20                  # рамка монитора
    return fr


def test_caption_stays_on_the_wall_above_the_monitor():
    assert look.calm([_wall(0.215)] * 8) == pytest.approx(0.21, abs=0.012)
    assert look.calm([_wall(1.0)] * 8) is None and look.calm([_wall(0.05)] * 8) is None and look.calm([_wall(0.6)] * 8) is None
    assert look.calm([]) is None
    assert look.calm([_wall(0.3)] * 6 + [_wall(0.215)] * 6) == pytest.approx(0.21, abs=0.012)                 # камера плывёт — по самому низкому месту


@pytest.fixture
def as_filmed():
    """Без плавного замедления: скорости — только те, что дал сам дубль (плавное — tests/test_slowed.py)."""
    seen.smooth(False)
    yield
    seen.smooth(None)


def test_short_new_take_makes_the_whole_story(film, as_filmed):
    f = take(D=6.015)
    f["probe"]["fps"] = 56.7
    t = look.describe(Path("x.mov"), f, Eyes(SCREEN), spend(cfg()), cfg(), {})[0]["take"]
    assert len(t["slow"]) == 2 and "things" not in t
    seen.learn({"files": {"1": {**f, "look": {"take": t}}}})
    lazy = seen.takes()["NEW_1.MOV~slow.mp4"]
    assert lazy["cuts"][-1]["end"] > t["cuts"][-1]["end"] + 1.5 and {s["file"]["name"] for s in seen.cuts(f)} == {"NEW_1.MOV~slow.mp4"}
    mp = {}                                                            # движение — в секундах съёмки, копия берёт его оттуда
    assert look.maps(f, [(k / 10, 3.0 if k < 45 else 9.0) for k in range(61)], mp) == len(mp) == len(seen.cuts(f))
    assert max(inside.times(e)[-1] for e in mp.values()) < 6.015
    got = seen.cuts(f)
    assert inside.merge(got, mp) == len(got)
    last, x = got[-1]["shot"], seen.as_take("NEW_1.MOV~slow.mp4", 4.6)
    assert inside.mean_flow(last["inside"], x - 1.2, x - 0.4) == 3.0 and last["inside"]["flow"][-1] == 9.0


def test_case_is_closed_only_when_both_answers_say_so(film):
    """Экзамен 26.12, терраса: пальцы легли на окошко, частые кадры назвали открытый чехол закрытым — щелчок пришёлся бы на
    открытый чехол, а дубль распался бы на два открытия."""
    first = [[0, 1.0, "c"], [1.0, 1.5, "o"], [1.5, 3.0, "i"], [3.0, 3.8, "o"], [3.8, 5.0, "i"], [5.0, 5.3, "o"], [5.3, 8.0, "c"]]
    second = [[a, b, "c" if a == 3.0 else c] for a, b, c in first]
    got, _ = look.describe(Path("x.mov"), take(), Eyes(first, fast=second), spend(cfg()), cfg(), {})
    t = got["take"]
    assert [c for _, _, c in t["spans"]] == ["c", "o", "i", "o", "i", "o", "c"] and len(t["shut"]) == 1 and t["shut"][0] > 5.0
    # короткое настоящее закрытие, которое редкие кадры не застали, остаётся
    assert look.agreed([(1.0, "i"), (1.1, "c"), (1.2, "c")], [(0.9, "i"), (1.35, "c")]) == [(1.0, "i"), (1.1, "c"), (1.2, "c")]


def test_one_packet_in_sight_is_a_note_and_an_empty_case_is_no_scene(film):
    """Экзамены 25 и 26.12: про полный чехол модель отвечала «один» и «одно место пустое» — хороший дубль пропадал."""
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, holds="half"), spend(cfg()), cfg(), {})
    assert "i" in {c for _, _, c in got["take"]["spans"]} and "open" in got["take"]["stage"]
    assert "посмотреть глазами" in look.tell("NEW_1.MOV", got) and "два внутри" not in look.tell("NEW_1.MOV", got)
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE), spend(cfg()), cfg(), {})
    assert "два внутри" in look.tell("NEW_1.MOV", got) and "глазами" not in look.tell("NEW_1.MOV", got)
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, holds="empty"), spend(cfg()), cfg(), {})
    assert "i" not in {c for _, _, c in got["take"]["spans"]} and "open" not in got["take"]["stage"]


def test_edited_video_and_empty_take_are_left_out(film):
    for kw, why in (({"edited": True}, "монтаж"), ({"color": "none"}, "чехла")):
        got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, **kw), spend(cfg()), cfg(), {})
        assert why in got["skip"] and "take" not in got


def test_answers_that_disagree_are_not_used(film):
    other = [[0, 8.0, "i"]]
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, fast=other), spend(cfg()), cfg(), {})
    assert "не сошлись" in got["doubt"] and "take" not in got


def test_faces_and_foreign_brands_are_cut_out(film):
    for what in ("faces", "rivals", "labels"):
        got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, **{what: [{"from": 26, "to": 31}]}), spend(cfg()), cfg(), {})
        assert got["bad"][0][0] <= 6.5 and all(c["end"] <= 6.5 for c in got["take"]["cuts"]) and got["take"]["cuts"]
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, reads="Skyn"), spend(cfg()), cfg(), {})
    assert got["reads"] == ["Skyn"] and not any(c["start"] < 3.0 < c["end"] for c in got["take"]["cuts"])
    assert look.ours("PLAIRE") and look.ours("Plair") and look.ours("") and not look.ours("Durex")
    # часы, ключ от машины, духи в кадре — не повод выбросить дубль: на экзамене 25.12 так пропал весь чёрный чехол на белом столе
    assert "doesn't count" in look.OVERVIEW and "watch" in look.OVERVIEW


def test_durex_and_cars_are_fine(film):
    """Владелец 26.12: «Ничего страшного если есть логотип дюрекса. Также если есть логотип машины»."""
    whole, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE), spend(cfg()), cfg(), {})
    for read in ("Durex", "dure", "ex", "DUREX Classic", "BMW", "Mercedes-Benz", "RANGE ROVER"):
        got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE, reads=read), spend(cfg()), cfg(), {})
        assert "bad" not in got and got["take"]["cuts"] == whole["take"]["cuts"], read
    assert not any(look.fine(x) for x in ("Trojan", "Skyn", "Absolut", "Dior"))
    assert "Durex is fine" in look.OVERVIEW and "name of a car doesn't count" in look.OVERVIEW
    assert "Durex" in look.OPENED and "badge of a car" in look.OPENED
    assert not {k for k in CFG["exclude_ranges"] if not k.startswith("_")}                         # и в старых дублях запретов больше нет


def test_owner_ban_stays(film):
    c = cfg()
    c["exclude_ranges"] = {"NEW_1.MOV": [[6.0, 30.0]]}
    got, _ = look.describe(Path("x.mov"), take(), Eyes(WHOLE), spend(c), c, {})
    assert max(x["end"] for x in got["take"]["cuts"]) <= 6.0 and "закрыли 5.1" in look.tell("NEW_1.MOV", got)


def test_backwards_only_when_nothing_else_moves(film):
    half = [[0, 2.5, "c"], [2.5, 3.2, "o"], [3.2, 8.0, "i"]]
    got, _ = look.describe(Path("x.mov"), take(), Eyes(half), spend(cfg()), cfg(), {})
    f = {**take(), "look": got}
    seen.learn({"files": {"1": f}})
    names = {s["file"]["name"] for s in seen.cuts(f)}
    assert names == {"NEW_1.MOV", "NEW_1.MOV~rev.mp4"} and seen.shuts("NEW_1.MOV~rev.mp4")
    got, _ = look.describe(Path("x.mov"), take(), Eyes(half, alive=True), spend(cfg()), cfg(), {})
    assert "back" not in got["take"]


# ------------------------------------------------------------------ какие дубли смотреть
def test_only_takes_nobody_has_seen():
    eye = take("IMG_8801.MOV", 9.677, size=1)
    files = [eye, take("IMG_8801.MOV", 5.0, size=2), take("IMG_1384.MOV", 6.055, size=3), take("GONE.MOV", size=4, deleted=True),
             take("OLD.MOV", size=5, look={"v": look.VERSION, "take": {}}), take("OLD 2.MOV", size=5), take("BAD.MOV", size=6, look={"tries": 3}),
             take("A.MOV", size=7, modtime="2026-12-26T09:00:00Z"), take("A 2.MOV", size=7), take("B.MOV", size=8, look={"tries": 1})]
    got = [(f["name"], f["probe"]["duration"]) for f in look.wanted({"files": {str(i): f for i, f in enumerate(files)}}, CFG)]
    assert got[0] == ("A.MOV", 8.0) and sorted(got[1:]) == [("B.MOV", 8.0), ("IMG_8801.MOV", 5.0)]


def test_same_name_is_not_the_same_take():
    old, new = take("IMG_8801.MOV", 9.677), take("IMG_8801.MOV", 5.0)
    assert seen.mine(old) and not seen.mine(new)
    seen.learn({"files": {"1": old, "2": new}})
    assert seen.takes()["IMG_8801.MOV"]["stage"]["id"] == "fountain" and seen.alien(new) and not seen.alien(old)
    seen.learn({"files": {"1": {**old, "deleted": True}, "2": new}})                 # прежнего больше нет — его описание не годится
    assert not seen.takes()["IMG_8801.MOV"] and not seen.alien(new)


class Disk:
    def __init__(self, tmp):
        self.files, self.up, self.tmp = {}, [], tmp

    def read_json(self, path, default=None):
        return copy.deepcopy(self.files.get(path, default))

    def write_json(self, path, x):
        self.files[path] = copy.deepcopy(x)

    def upload(self, src, dst):
        self.up.append(dst)

    def download(self, root, rel, dst, size=None, fid=None):
        p = self.tmp / Path(rel).name
        p.write_bytes(b"x")
        return p


def test_run_describes_keeps_the_map_and_counts_the_money(film, tmp_path, monkeypatch):
    monkeypatch.setattr(look, "sheet", lambda pics, out: out)
    monkeypatch.setattr(look, "ROOT", tmp_path)
    disk, c = Disk(tmp_path), cfg()
    a, twin = take("A.MOV"), {**take("A 2.MOV"), "id": "ID_twin"}
    index = {"files": {"1": a, "2": twin}}
    out = look.run(disk, c, index, client=Eyes(WHOLE), log=lambda x: None)
    assert len(out) == 1 and "открывают" in out[0] and index["files"]["2"]["look"] == index["files"]["1"]["look"]
    m = disk.files[f"{c['drive']['state']}/{inside.MAP}"]["shots"]
    assert {k.split("#")[0] for k in m} == {"ID_A.MOV", "ID_twin"}
    for s in seen.cuts(a):                                          # вечером сценарист предлагает только сцены с замером движения
        e = m[s["shot"]["id"]]
        assert len(e["flow"]) == len(e["st"]) == len(seen._ts(s["shot"]))
    by = next(iter(disk.files[f"{c['drive']['state']}/agents_budget.json"]["months"].values()))["by"]
    assert by["look"] == pytest.approx(2 * (9000 * 2 + 2000 * 10) / 1e6, rel=0.01)
    assert disk.up == [f"{c['drive']['state']}/peek/look_A.MOV.jpg"]
    assert look.run(disk, c, index, client=Eyes(WHOLE), log=lambda x: None) == []                     # второй раз не платим


def test_money_of_the_daily_video_comes_first(film, tmp_path, monkeypatch):
    monkeypatch.setattr(look, "sheet", lambda pics, out: out)
    c = cfg(max_usd_run=0.0)
    index = {"files": {"1": take("A.MOV")}}
    out = look.run(Disk(tmp_path), c, index, client=Eyes(WHOLE), log=lambda x: None)
    assert "следующий запуск" in out[0] and "look" not in index["files"]["1"]
    assert look.afford(cfg(max_usd_month=0.01), {}) and look.afford(cfg(keep_usd_day=5.0), {})
    assert look.run(Disk(tmp_path), cfg(enabled=False), index, client=Eyes(WHOLE)) == []


def test_failed_answer_is_tried_again_later(film, tmp_path, monkeypatch):
    monkeypatch.setattr(look, "sheet", lambda pics, out: out)
    monkeypatch.setattr(look, "ROOT", tmp_path)
    index = {"files": {"1": take("A.MOV")}}
    for k in range(1, look.TRIES + 1):
        out = look.run(Disk(tmp_path), cfg(), index, client=Eyes(WHOLE, stop="refusal"), log=lambda x: None)
        assert "не вышло" in out[0] and index["files"]["1"]["look"] == {"tries": k}
    assert look.wanted(index, cfg()) == []


# ------------------------------------------------------------------ монтаж и сценарист
def test_editor_skips_edited_videos_and_bad_pieces():
    from scripts.make_videos import load_shots
    c = {**CFG, "owner_picks": {}, "exclude_sources": {}}
    a = take("A.MOV", size=1, look={"v": 1, "skip": "это готовый монтаж"})
    b = take("B.MOV", size=2, look={"v": 1, "take": {"dur": 8.0, "spans": [], "cuts": []}, "bad": [[5.0, 8.0]]})
    got = {(s["file"]["name"], s["shot"]["start"], s["shot"]["end"]) for s in load_shots({"files": {"1": a, "2": b}}, c)}
    assert not any(n == "A.MOV" or e > 5.0 for n, _, e in got)


def test_new_footage_goes_first():
    from agents import scenes
    old = {"id": "desk", "rest": False, "joined": True, "age": None, "score": 9, "new": False}
    new = {"id": "bar", "rest": False, "joined": True, "age": None, "score": 3, "new": True}
    assert [x["id"] for x in scenes.fresh([old, new])] == ["bar"]
    assert [x["id"] for x in scenes.fresh([old, {**new, "joined": False}])] == ["desk"]                  # закрыть нечем — ждёт
    assert {x["id"] for x in scenes.fresh([old, {**new, "new": False}])} == {"desk", "bar"}


def test_words_for_the_writer():
    assert look.plain("A woman shows a tan handbag, then she shuts the leather case.") == "someone shows a tan handbag, then someone shuts the eco-leather case"
    assert look.plain("The young man's hand puts his case away") == "the hand puts the case away"
    st = look.words({**BAR, "id": "Bar 2!", "suits": "summer dates, a night out, a secret, small talk"}, WHOLE, {"bar": {"place": "x"}, "bar_a": {"place": "y"}})
    assert st["id"] == "bar_b" and st["suits"] == "a night out, small talk"


def test_ruler_leaves_the_picture_readable():
    fr = np.full((512, 288, 3), 128, np.uint8)
    out = look.ruler(fr)
    assert out.shape == fr.shape and (fr == 128).all() and 0.02 < (out != fr).any(axis=2).mean() < 0.2


def test_places_lists_what_was_filmed():
    got = look.places()
    assert got["fountain"]["hands"] == "leather bracelets" and "terrace" in got and all(x["place"] and x["spot"] for x in got.values())
