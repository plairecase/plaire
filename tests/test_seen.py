"""Дубли, просмотренные глазами (qc/seen, 22.12): буквы кадров и планы по действиям главнее автоматической разметки."""
import json
from pathlib import Path

import pytest

from agents.beats import NEEDS
from qc import claims, inside, seen

ROOT = Path(__file__).resolve().parents[1]


def index_file(name="a.mov", dur=8.0, parts=((0.0, 4.0), (4.0, 8.0)), **vision):
    v = {"world": "street_hands", "color": "black", "action": "open", "hands": "bare", "start_state": "open",
         "end_state": "closed", "shows_inside": False, "hero_score": 5, "case_bbox": [0.3, 0.4, 0.4, 0.3],
         "setting": "street", "both_colors_in_frame": False, "case_visible_ratio": 1.0, "focus_ok": True, **vision}
    return {"id": "ID", "name": name, "size": 1, "probe": {"duration": dur, "hdr": False, "has_audio": True},
            "shots": [{"id": f"ID#{a:.2f}-{b:.2f}", "start": a, "end": b, "dur": b - a,
                       "metrics": {"sharpness": 200.0, "clip_high": 0.0, "text_luma": 0.5}, "vision": dict(v)}
                      for a, b in parts]}


@pytest.fixture
def takes(monkeypatch):
    d = {}
    monkeypatch.setattr(seen, "takes", lambda: d)
    return d


def test_open_case_labelled_closed_is_corrected(takes):
    # 6796620381629818176.MP4, 22.12: раскрытый чехол записан закрытым — под него вставала «Shuts with a click»
    f = index_file()
    s = {"shot": f["shots"][1], "file": f}
    e = {"v": inside.VERSION, "fps": 4, "a": 4.0, "st": "eeee" + "c" * 12, "full": [0.0] * 16, "crop": [None] * 16,
         "flow": [9.0] * 16}
    assert inside.merge([s], {s["shot"]["id"]: e}) == 1 and claims.shot_ok("shut", s["shot"], 4.0, 8.0)
    takes["a.mov"] = {"spans": [[0, 3, "c"], [3, 3.5, "o"], [3.5, 8.0, "e"]]}
    assert inside.merge([s], {s["shot"]["id"]: e}) == 1
    got = s["shot"]["inside"]
    assert got["st"] == "e" * 16 and got["flow"] == e["flow"] and e["st"].endswith("c")      # исходная карта цела
    assert not claims.shot_ok("shut", s["shot"], 4.0, 8.0) and not claims.shot_ok("click", s["shot"], 4.0, 8.0)
    assert seen.relabel([s]) == 1
    v = s["shot"]["vision"]
    assert (v["start_state"], v["end_state"], v["action"]) == ("open", "open", "rotate") and not NEEDS["close_click"](s)


@pytest.mark.parametrize("st,start,end,action,see", [
    ("cccooiiii", "closed", "open", "open", True), ("iiiiioccc", "open", "closed", "close", True),
    ("oiiii", "opening", "open", "open", True), ("iiiio", "open", "closing", "close", True),
    ("ccccccc", "closed", "closed", "rotate", False), ("ccoiiiiocc", "closed", "closed", "open", True),
    ("ooccc", "closing", "closed", "close", False), ("cccoo", "closed", "opening", "open", False),
    ("nnccc", "closed", "closed", "rotate", False), ("eeeee", "open", "open", "rotate", False)])
def test_labels_follow_the_frames(st, start, end, action, see):
    v = seen.labels(st, 4, {"action": "close"})
    assert (v["start_state"], v["end_state"], v["action"], v["shows_inside"]) == (start, end, action, see)


def test_cuts_by_action_replace_equal_chunks(takes):
    from scripts.make_videos import load_shots
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    cfg = {**cfg, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {"a.mov": [[7.5, 30.0]]}}
    f = index_file(case_visible_ratio=0.1)                         # автомат забраковал: «чехла почти не видно»
    assert load_shots({"files": {"ID": f}}, cfg) == []
    takes["a.mov"] = {"spans": [[0, 2, "c"], [2, 2.5, "o"], [2.5, 5, "i"], [5, 5.5, "o"], [5.5, 8, "c"]],
                      "cuts": [{"start": 1.0, "end": 4.5, "vision": {"color": "cognac"}}, {"start": 3.5, "end": 7.0},
                               {"start": 6.0, "end": 8.0}]}        # третий — в запрещённом куске
    got = load_shots({"files": {"ID": f}}, cfg)
    assert [(s["shot"]["start"], s["shot"]["end"]) for s in got] == [(1.0, 4.5), (3.5, 7.0)]
    a, b = (s["shot"]["vision"] for s in got)
    assert a["color"] == "cognac" and (a["start_state"], a["end_state"], a["shows_inside"]) == ("closed", "open", True)
    assert NEEDS["close_click"](got[1]) and b["case_visible_ratio"] == 1.0 and b["color"] == "black"
    # карта — без модели: буквы свои, поток считается по кадрам
    calls = []
    inside_scan = inside.scan
    try:
        inside.scan = lambda src, sh, hdr, lab: calls.append(lab([0] * 14)) or {
            "v": inside.VERSION, "fps": 4, "a": sh["start"], "st": calls[-1], "full": [], "crop": [], "flow": []}
        mp = {}
        assert inside.ensure(got, lambda n: n, mp, type("L", (), {"spent": 1.0, "cap": 0.0})()) == 2
    finally:
        inside.scan = inside_scan
    assert calls[0] == "ccccooiiiiiiii" and set(mp) == {s["shot"]["id"] for s in got}
    inside.merge(got, mp)
    assert NEEDS["open_proof"](got[0]) and claims.shot_ok("shut", got[1]["shot"], 3.6, 6.9)


def test_seen_file_is_well_formed():
    """Файл: имена исходников (без id Диска), отрезки подряд, буквы — из кода карты, планы внутри размеченного."""
    d = json.loads((ROOT / "qc/seen.json").read_text(encoding="utf-8"))
    for name, t in d.items():
        if name.startswith("_"):
            continue
        assert name.lower().endswith((".mov", ".mp4")), name
        if "spans" not in t:                                 # студия крутит открытый чехол: карты нет, только что в кадре
            assert t.get("note") and not t.get("cuts"), name
            continue
        sp = t["spans"]
        assert all(a < b and c in inside.CODE.values() for a, b, c in sp), name
        assert all(abs(x[1] - y[0]) < 1e-6 for x, y in zip(sp, sp[1:])), name
        for c in t.get("cuts") or []:
            assert sp[0][0] - 1e-6 <= c["start"] < c["end"] <= sp[-1][1] + 1e-6 and c["end"] - c["start"] >= 1.0, (name, c)


def _pool_shot(name, a, b, st, world="gloves", color="black", hero=6, a0=None):
    """План с картой кадров: st — буквы по 4 к/с от начала плана."""
    v = {"world": world, "color": color, "hands": "bare", "hero_score": hero, "case_bbox": [0.2, 0.35, 0.5, 0.3],
         "setting": "hands", "case_visible_ratio": 1.0, "focus_ok": True, **seen.labels(st, 4, {"action": "rotate"})}
    return {"shot": {"id": f"{name}#{a:.2f}-{b:.2f}", "start": a, "end": b, "dur": b - a, "vision": v,
                     "inside": {"v": inside.VERSION, "fps": 4, "a": a, "st": st, "full": [float(c == "i") for c in st],
                                "crop": [float(c == "i") for c in st], "flow": [9.0] * len(st)}},
            "file": {"id": name, "name": name, "probe": {"width": 1080, "height": 1920}}}


def test_same_moment_of_a_take_is_not_shown_twice():
    from agents import caster
    a, b = _pool_shot("x", 0.0, 4.0, "c" * 16), _pool_shot("x", 3.0, 7.0, "c" * 16)
    assert caster.clash(a, b) and not caster.clash(a, a) and not caster.clash(a, _pool_shot("x", 3.8, 7.0, "c" * 13))
    assert not caster.clash(a, _pool_shot("y", 0.0, 4.0, "c" * 16))
    ok = lambda x: True                                                                     # noqa: E731
    assert caster.dodge(2.0, 0.0, 6.0, 2.0, [], ok) == 2.0
    assert caster.dodge(2.0, 0.0, 6.0, 2.0, [(1.0, 3.0)], ok) == 3.0                      # ближайшее свободное
    assert caster.dodge(2.0, 0.0, 6.0, 2.0, [(1.0, 3.0)], lambda x: x < 1) == 2.0           # надпись не подходит — как было
    assert caster.dodge(1.4, 0.0, 6.0, 2.0, [(2.0, 4.0)], ok) == 0.0


def test_named_action_comes_from_another_place_before_a_spare_shot():
    """22.12: в студии чехол не закрывают — под «Shuts with a click» вставал закрытый чехол, и надпись снимали."""
    import random
    from types import SimpleNamespace as NS

    from agents import caster
    hook = _pool_shot("hook", 0.0, 4.0, "ccccoooiiiiiiiii", world="studio_paper")
    still = _pool_shot("still", 0.0, 4.0, "c" * 16, world="studio_paper", hero=9)
    shut = _pool_shot("shut", 2.0, 6.0, "iiiiiiiioocccccc", world="gloves")
    script = {"id": "s", "world": "studio_paper", "beats": [
        {"n": 1, "role": "problem_hook", "beats": [1, 4], "on_screen": "Tired?", "shot_need": {"need": "any"}},
        {"n": 2, "role": "feature", "beats": [5, 8], "on_screen": "Shuts with a click",
         "shot_need": {"need": "close_click", "alt": ["hero_closed"]}}]}
    ctx = NS(rng=random.Random(1), gates={"relaxed": False}, avoid_first=set(), recent_shots=set(), avoid_segments={},
             bad_shots=set(), hybrid_on=False)
    got = caster.cast(script, [hook, still, shut], ctx, 0.5, ["black"])
    assert got["ok"] and got["chosen"][1]["shot"] is shut and got["chosen"][1]["guest"]
    src = got["chosen"][1]["src_start"]
    assert src < 4.5 < src + 2.0 and got["chosen"][1]["claim_win"]                            # сам момент — в куске


def test_beat_window_holds_the_action_even_if_the_caption_does_not_name_it():
    import random
    from types import SimpleNamespace as NS

    from agents import caster
    hook = _pool_shot("hook", 0.0, 4.0, "ccccoooiiiiiiiii")
    shut = _pool_shot("shut", 0.0, 8.0, "iiiiiioo" + "c" * 24)                               # закрывают на 2-й секунде
    script = {"id": "s", "world": "gloves", "beats": [
        {"n": 1, "role": "problem_hook", "beats": [1, 4], "on_screen": "Tired?", "shot_need": {"need": "any"}},
        {"n": 2, "role": "close_click", "beats": [5, 8], "on_screen": "Slim. Quiet. Yours."}]}
    ctx = NS(rng=random.Random(1), gates={"relaxed": False}, avoid_first=set(), recent_shots=set(), avoid_segments={},
             bad_shots=set(), hybrid_on=False)
    got = caster.cast(script, [hook, shut], ctx, 0.5, ["black"])
    c = got["chosen"][1]
    assert c["shot"] is shut and c["src_start"] < 2.0 < c["src_start"] + 2.0


def test_recent_takes_are_known_after_a_new_cut():
    """Память роликов хранит id планов; нарезка изменилась — дубль всё равно узнаём по id файла."""
    from scripts.make_videos import take_names
    shots = [_pool_shot("x", 2.0, 5.0, "c" * 12), _pool_shot("y", 0.0, 4.0, "c" * 16), _pool_shot("z~rev", 0.0, 4.0, "c" * 16)]
    assert take_names(["x#0.00-3.00", "z~rev#1.00-2.00", "gone#0.00-1.00", "lib3d#0.00-2.00"], shots) == {"x", "z~rev"}
    assert take_names(["y"], shots) == {"y"}


def test_a_pulled_out_condom_is_shown():
    """Владелец 26.12: «Ничего страшного если есть логотип дюрекса». Секунды, где презерватив вытягивают из-под ремешка (на
    фольге читается Durex), больше не запрещены: куски идут через них и продолжаются до щелчка."""
    for name, at in (("IMG_2007.MOV", 7.5), ("-6741131299191009673.MP4", 9.6), ("IMG_2012.MOV", 6.0)):
        t = seen.takes()[name]
        assert next(c for a, b, c in t["spans"] if a <= at < b) == "i", name
        whole = [c for c in t["cuts"] if c["start"] + 0.3 <= at <= c["end"] - 0.3]
        assert len(whole) == 2 and any(c["end"] > t["shut"][0] + 0.8 for c in whole), name


def test_fingers_over_the_condoms_are_marked():
    """Чехол открыт, а презервативы закрыли пальцы — «внутри» не видно: строка ждёт (planner/lines), кусок хуже (planner/story)."""
    for n, t in seen.takes().items():
        for a, b in t.get("hidden") or []:
            assert a < b and seen.letter(n, (a + b) / 2) in "ioe", (n, a, b)
            assert seen.sees(n, (a + b) / 2) is False
    assert seen.sees("IMG_2007.MOV", 5.2) and not seen.sees("IMG_2007.MOV", 6.2) and seen.sees("IMG_2007.MOV", 7.5)
    assert seen.sees("нет такого.mov", 1.0) is None
    back = next(n for n in seen.takes() if n.startswith("IMG_1393") and seen.REV in n)            # в дубле задом наперёд — там же
    at = seen.as_take(back, 2.3)
    assert seen.sees(back, at) is False


def test_the_description_of_a_take_names_what_is_in_it():
    assert "pocket" in seen.about("IMG_7027.MOV") and "handbag" in seen.about("IMG_2007.MOV")
    assert "pocket" not in seen.about("IMG_1278.mov") and seen.about("нет такого.mov") == ""


def test_another_place_is_not_taken_for_the_same_hands():
    """Проба 1.01: открыли на сером фоне, а щёлкнули у растения — руки в перчатках те же, место другое."""
    takes = json.loads((ROOT / "qc/seen.json").read_text(encoding="utf-8"))
    assert takes["IMG_1278.mov"]["who"] == takes["IMG_1393.mov"]["who"] != takes["IMG_1948.MOV"]["who"]
    assert "leaves" in takes["IMG_1948.MOV"]["stage"]["place"]
    assert takes["IMG_2012.MOV"]["who"] != takes["-6741131299191009673.MP4"]["who"]          # белый стол и терраса
