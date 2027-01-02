"""3D-переходы поверх живой съёмки (владелец 22.12: «разнообразие 3д роликов с 3д переходами», «с 3д моделью и SFX»)."""
import json
from pathlib import Path

import numpy as np
import pytest

from audio import scene_sound
from planner import block2, hybrid, proof, tr3d
from render3d import library_plan as lp, motion_bake as mb, transitions as tr
from tests.test_hybrid import BRAND, _lib, _plan

ROOT = Path(__file__).resolve().parents[1]
ALL = [(s, c) for s in tr.SHOTS for c in tr.SIDE]


# ------------------------------------------------------------------ движение
@pytest.mark.parametrize("shot,color", ALL)
def test_comes_from_outside_and_leaves_the_frame_empty(shot, color):
    n = tr.SHOTS[shot][1]
    assert tr.cover(shot, color, 1).mean() < 0.01 and tr.cover(shot, color, n).mean() < 0.01   # не «выскакивает» и не пропадает
    v = np.linalg.norm(np.diff(tr.poses(shot, color)["mid"], axis=0), axis=2).max(1)
    assert v.max() < 14.0                                                        # и не телепортируется между кадрами


@pytest.mark.parametrize("shot,color", [x for x in ALL if tr.WORLD[x[0]] == "cover"])
def test_cards_and_doors_hide_the_cut_completely(shot, color):
    """Склейки не видно: чехлы закрывают кадр и на последнем кадре прежнего плана, и на первом нового."""
    for f in (tr.CUT[shot] - 1, tr.CUT[shot]):
        assert 1 - tr.cover(shot, color, f).mean() < 0.0002
    assert len(set(tr.poses(shot, color)["colors"])) == 2                         # оба цвета Plaire


@pytest.mark.parametrize("shot,color", [x for x in ALL if tr.WORLD[x[0]] != "cover"])
def test_single_case_is_whole_and_faces_us_at_the_cut(shot, color):
    """Владелец 19.12: «чтобы чехол был полного размера при переходе»; логотип читается слева направо."""
    p, f = tr.poses(shot, color), tr.CUT[shot]
    c = tr.corners(p["mid"][f, 0], p["quat"][f, 0])
    xy = tr.project(c)
    assert xy.min() > 0.03 and xy.max() < 0.97                                    # целиком в кадре
    assert 0.38 < np.ptp(xy[:, 0]) < 0.75                                         # обычный размер, не наезд
    out = mb.spin(p["quat"][f, 0], np.array([0.0, -1.0, 0.0]))                     # лицо смотрит в камеру
    right = mb.spin(p["quat"][f, 0], np.array([1.0, 0.0, 0.0]))
    assert out[1] < -0.9 and right[0] > 0.9


def test_slam_lands_flat_on_the_cut():
    p, f = tr.poses("tr_slam", "black"), tr.CUT["tr_slam"]
    assert p["mid"][f - 3, 0, 1] < -4 and abs(p["mid"][f, 0, 1]) < 0.05           # падал — и лежит на кадре
    assert set(tr.SHADOW) == {"tr_slam"}


def test_case_really_opens_and_shuts_in_flight():
    a = tr.open_angles("tr_open", tr.SHOTS["tr_open"][1])
    assert max(a) > 140 and a[0] == a[-1] == 0.0 and max(np.abs(np.diff(a))) < 50
    assert all(max(tr.open_angles(s, tr.SHOTS[s][1])) == 0 for s in tr.SHOTS if s != "tr_open")


# ------------------------------------------------------------------ звук
@pytest.mark.parametrize("shot,color", ALL)
def test_every_transition_has_its_own_sound(shot, color):
    x = scene_sound.sweep_track(shot, color)
    assert np.isfinite(x).all() and 0.8 < np.abs(x).max() <= 0.9
    assert abs(len(x) / 48000 - tr.SHOTS[shot][1] / 30 - scene_sound.SWEEP_TAIL) < 0.01


def test_sounds_differ_and_hits_stand_on_the_cut():
    s = {k: tr.sound(k) for k in tr.SHOTS}
    assert len({(len(v["taps"]), len(v["clicks"]), len(v["air"])) for v in s.values()}) == len(s)
    for k in ("tr_slam", "tr_doors"):
        hit = max(s[k]["taps"], key=lambda t: t[1])
        assert hit[0] == pytest.approx(tr.CUT[k] / 30, abs=0.012)
    assert s["tr_doors"]["clicks"] and s["tr_open"]["clicks"] and not s["tr_hover"]["clicks"]


# ------------------------------------------------------------------ в ролике
def _tr_lib(color="cognac", shots=tuple(tr.SHOTS)):
    lib = _lib(color)
    for s in shots:
        lib[f"{s}_{color}"] = {"file": f"{s}_{color}_v3.webm", "frames": tr.SHOTS[s][1], "fps": 30, "kind": "alpha", "shot": s,
                               "cut": tr.CUT[s], "world": tr.WORLD[s]}
    return lib


TEXTS = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]


def _run(past, sid="x16a", lib=None, texts=TEXTS, dur=60, **kw):
    p = _plan(texts, dur=dur)
    p.script = {"id": sid}
    hybrid.apply(p, lib or _tr_lib(), BRAND, tr3d={"past": past, "rest_after": 3}, **kw)
    return p


def test_kinds_take_turns_and_none_repeats_until_all_were_shown():
    past = [None, None]                                                          # до 23.12 каждый день был пролёт
    seen = []
    for day in range(24):
        p = _run(past, sid=f"2026-12-{day}")
        k = p.hybrid["tr3d"]
        past.append([k] if k else [])
        seen.append(k)
    rests = [i for i, k in enumerate(seen) if k is None]
    assert rests == [3, 7, 11, 15, 19, 23]                                       # «иногда»: каждый четвёртый — без перехода
    shown = [k for k in seen if k]
    assert set(shown[:6]) == set(tr.SHOTS)                                       # сначала показываются все виды
    assert all(a != b for a, b in zip(shown, shown[1:]))
    assert shown[0] != tr3d.PASS and tr3d.FLY not in shown                       # пролёт был все прошлые дни; он один вид


def test_the_pass_is_one_kind_whatever_clip_draws_it():
    """Владелец 19.12: «Пролёт нравится, оставляй». Новый рендер стоит в очереди на месте прежнего, а не рядом с ним."""
    both, old = _tr_lib(), _tr_lib(shots=tuple(s for s in tr.SHOTS if s != tr3d.PASS))
    past = [["tr_hover"], ["tr_slam"], [tr3d.FLY], ["tr_cards"], ["tr_doors"], ["tr_open"]]
    q = tr3d.queue(both, "cognac", past, "a")
    assert q == ["tr_hover", "tr_slam", tr3d.PASS, "tr_cards", "tr_doors", "tr_open"]
    assert tr3d.queue(old, "cognac", past, "a") == [tr3d.FLY if k == tr3d.PASS else k for k in q]
    for lib, skip in ((both, [tr3d.FLY]), (both, [tr3d.PASS]), (old, [tr3d.FLY])):   # режиссёр просил другой переход — пролёта нет
        assert not {tr3d.FLY, tr3d.PASS} & set(tr3d.queue(lib, "cognac", past, "a", skip=skip))
    assert tr3d.queue({}, "cognac", past, "a", skip=[tr3d.FLY]) == [tr3d.FLY]       # других клипов нет — остаётся он


def test_opening_waits_for_its_week():
    for sid in ("a", "b", "c", "d", "e", "f"):
        assert _run([[k] for k in ("tr_hover", "tr_slam")] + [[]], sid, allow_open=False).hybrid["tr3d"] != "tr_open"


def test_transition_stands_exactly_on_a_cut_between_real_shots():
    for kind in tr.SHOTS:
        p = _run([None], lib=_tr_lib(shots=(kind,)))
        s = p.props["sweeps"][0]
        k = s["clip"]
        assert s["kind"] == kind and s["full"] and s["at"] == p.props["clips"][k]["from"] and s["pre"] == tr.CUT[kind] - 1
        assert not p.props["clips"][k].get("lib3d") and not p.props["clips"][k - 1].get("lib3d")
        tin = p.props["clips"][k]["transitionIn"]
        assert tin["type"] == {"whip": "whip_blur", "impact": "punch", "cover": "cut"}[tr.WORLD[kind]]
        if tin["type"] == "whip_blur":
            assert tin["dir"] == tr.SIDE["cognac"] and p.props["clips"][k - 1]["transitionOut"]["dir"] == tin["dir"]


def test_text_stays_long_enough_and_short_shots_are_left_alone():
    """Карты закрывают надпись: на коротком плане её не успеть прочесть — переход на него не встаёт."""
    lib = _tr_lib(shots=("tr_cards",))
    assert _run([None], lib=lib, dur=60).hybrid["tr3d"] == "tr_cards"
    assert _run([None], lib=lib, dur=34).hybrid["tr3d"] == tr3d.FLY


def test_gate_of_the_hook_is_respected():
    """Переход не закрывает доказательство «внутри видно»: ворота против — остаётся прежний пролёт."""
    p = _plan(TEXTS, dur=60)
    hybrid.apply(p, _tr_lib(), BRAND, tr3d={"past": [None], "ok": lambda: "sweeps" not in p.props})
    assert p.hybrid["tr3d"] == tr3d.FLY and not p.props["sweeps"][0].get("full")
    s = tr3d.spec({"file": "a.webm"}, "tr_doors", "cognac", 90, 1, 30)
    a, b = proof._covered({"sweeps": [s]}, 30)[0]
    assert a < 90 / 30 < b and 0.25 < b - a < 0.7


def test_transition_is_one_sound_event_with_its_click(tmp_path):
    p = _run([None], lib=_tr_lib(shots=("tr_doors",)))
    cues = [c for c in p.sfx if c.get("t3d")]
    assert [c["kind"] for c in cues] == ["whoosh"]
    names = scene_sound.sweeps(cues, p.props["sweeps"], 30, tmp_path, tag="01", log=lambda m: None)
    assert (tmp_path / names[0]).exists()
    click = next(c for c in cues if c["kind"] == "magnet")
    assert click["shut"] and click["t"] == pytest.approx(p.props["sweeps"][0]["at"] / 30 + 1 / 30, abs=0.04)   # на склейке
    own = next(c for c in cues if c["kind"] == "scene")
    assert own["t"] + own["accent"] == pytest.approx(click["t"], abs=0.01)
    others = [{"t": t, "kind": "whoosh", "force": True, "cut": i} for i, t in enumerate((0.2, 5.6, 7.4))]
    got = block2.events_only(cues + others, cap=2)
    assert sum(bool(c.get("t3d")) for c in got) == 3 and len(got) == 4            # переход целиком + ещё одно событие


def test_without_clips_or_flag_everything_is_as_before():
    p, q = _plan(TEXTS), _plan(TEXTS)
    hybrid.apply(p, _lib(), BRAND)
    hybrid.apply(q, _lib(), BRAND, tr3d={"past": []})
    assert p.props == q.props and p.sfx == q.sfx and p.hybrid["tr3d"] == tr3d.FLY


def test_a_video_can_go_without_a_transition_and_says_why():
    for why, said in ((True, "так решил режиссёр"), ("сборка с ним упала", "сборка с ним упала")):
        p = _plan(TEXTS, dur=60)
        p.script = {"id": "a"}
        notes = hybrid.apply(p, _tr_lib(), BRAND, tr3d={"past": [None], "rest_after": 3, "off": why})
        assert p.hybrid["tr3d"] is None and not p.props.get("sweeps") and any(said in n for n in notes)


def test_history_reads_old_days():
    assert tr3d.history([{"day": 1}, {"tr3d": ["tr_slam"]}, {"tr3d": []}]) == [None, ["tr_slam"], []]
    assert not tr3d.resting([None, None, None]) and tr3d.resting([["a"], ["b"], ["c"]]) and not tr3d.resting([["a"], [], ["c"]])


# ------------------------------------------------------------------ библиотека
def test_library_knows_transitions_and_redraws_only_what_changed(monkeypatch):
    before = {s: lp.script_hash(s) for s in lp.all_shots()}
    assert set(tr.SHOTS) <= set(before) and all(lp.module_of(s) is tr and lp.shot_kind(s) == "alpha" for s in tr.SHOTS)
    assert lp.open_max("tr_open") > 140 and lp.open_max("tr_hover") == 0
    monkeypatch.setitem(tr.MOVE, "tr_slam", lambda t, d: ((0.0, 0.0, 60.0 * t), tr._q()))
    after = {s: lp.script_hash(s) for s in lp.all_shots()}
    assert {s for s in before if before[s] != after[s]} == {"tr_slam"}


def test_config_turns_them_on():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert tr3d.settings(cfg) == {"enabled": True, "rest_after": 3}
    assert not tr3d.settings({})["enabled"]


def test_the_director_can_have_another_transition_or_none():
    def go(**ask):
        p = _plan(TEXTS, dur=60)
        p.script = {"id": "d1"}
        return p, hybrid.apply(p, _tr_lib(), BRAND, tr3d={"past": [None], "rest_after": 3, **ask})
    first = go()[0].hybrid["tr3d"]
    assert go(skip=[first])[0].hybrid["tr3d"] not in (None, first)
    q, notes = go(off=True)
    assert q.hybrid["tr3d"] is None and not q.props.get("sweeps") and any("режиссёр" in n for n in notes)


def test_frames_under_a_transition_are_known():
    p = _run([None], sid="d1")
    s = p.props["sweeps"][0]
    want = [(s["at"] - s["pre"], s["at"] - s["pre"] + s["dur"])] if s.get("full") else []
    assert tr3d.busy(p.props) == want and tr3d.busy({"sweeps": [{"at": 5}]}) == [] and tr3d.busy({}) == []


def test_flying_cases_wear_the_same_living_leather():
    """24.12: чехол, упавший на настоящий, был гладким пластиком. Кожа — как в студийных сценах, лампу видно только бликом на ней."""
    src = open(tr.__file__, encoding="utf-8").read()
    build, light = src[src.index("def build("):src.index("def render(")], src[src.index("def _light("):src.index("def build(")]
    assert build.count("day.skin(cl.") == build.count("cl.opening(") + build.count("cl.mesh(") == 2 and "lamp.visible_diffuse = False" in light
    assert tr.TONE["black"]["value"] < 2 and tr.TONE["cognac"]["sat"] >= 0.97


# ------------------------------------------------------------------ переход в середине: с рук на открытый чехол
def test_transition_may_open_the_middle_shot():
    """Владелец 02.01.2027: «почему ты так редко используешь 3д переходы». Ролик кончается 3D-чехлом — за ним перехода не бывает, а на
    склейке к открытому чехлу в студии место меняется: там и летит чехол, а ответ ждёт, пока он пролетит."""
    for ask, where in ((False, 3), (True, 1)):
        p = _plan(TEXTS[:4], dur=60)
        for k, c in enumerate(p.props["clips"][:4]):
            c["role"] = ("hook", "open_inside", "close_click", "pack")[k]
        p.props["clips"][3]["pack"] = True
        p.script = {"id": "a", **({"sweep_inside": True} if ask else {})}
        hybrid.apply(p, _tr_lib(), BRAND, tr3d={"past": [[tr3d.PASS]], "rest_after": 3})
        sw = p.props["sweeps"][0]
        assert sw["clip"] == where and sw["at"] == p.props["clips"][where]["from"]
        wait = p.props["clips"][1].get("since")
        assert (wait is not None) == ask and (not ask or 0 <= wait <= sw["dur"] - sw["pre"])
