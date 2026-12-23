"""3D-сцены — середина истории дня: раскрытый чехол стоит посреди амфитеатра, закрывается, и от щелчка ступени падают."""
import numpy as np
import pytest

from planner import hybrid
from qc import claims
from render3d import day_scenes as day, hero_scenes as hero, library_plan as lp, motion_bake as mb

FPS, SHOT = 30, "sc_mx_arena"
N, HIT = day.SHOTS[SHOT][1], day.HIT[SHOT]
CASE = [(x, y, z) for x in (-3.8, 3.8) for y in (-0.52, 0.52) for z in (-4.0, 4.0)]


def corners(c: float) -> np.ndarray:
    """Углы закрытой половины и край створки в кадре c, доли кадра."""
    m = day.arena(c)
    a = np.radians(m["flap"])
    leaf = [(-3.8 + 7.6 * np.cos(a), -0.52 - 7.6 * np.sin(a), z) for z in (-4.0, 4.0)]
    return np.array(hero.screen(SHOT, c, [m["at"] + mb.spin(m["q"], np.array(p) - m["pivot"] + hero.MID) for p in CASE + leaf]))


def test_case_is_open_until_the_click_and_shut_after_it():
    flap = day.open_angles(SHOT, N + 1)
    hit = round(HIT * FPS)
    assert min(flap[:round((HIT - day.TAKE) * FPS)]) > 135 and all(abs(b - a) < 4 for a, b in zip(flap[:50], flap[1:]))
    assert flap[hit] < 3 and max(flap[hit:]) < 3 and flap[hit - 3] > 25              # падает на магнит, не подползает
    drop = [a - b for a, b in zip(flap[hit - 24:hit], flap[hit - 23:hit + 1])]
    assert drop[-1] > drop[0] and max(drop) < 40                                     # разгоняется, но не телепорт
    assert day.SCENES[SHOT]["shut"] == day.SCENES[SHOT]["accent"] == HIT


def test_open_case_is_whole_in_frame_and_the_top_is_free_for_the_caption():
    for f in range(0, N + 1, 3):
        xy = corners(f / FPS)
        assert xy[:, 0].min() > 0.03 and xy[:, 0].max() < 0.9 and xy[:, 1].max() < 0.85, f
        assert xy[:, 1].min() * 1920 > 700, f                                        # две-три строки надписи — выше чехла


def test_steps_rise_one_after_another_and_fall_from_the_click():
    n = len(day.PAL[SHOT]["cognac"]["steps"])
    up = [day.level(k, HIT - 0.05) for k in range(1, n + 1)]
    assert up == sorted(up) and all(b - a == pytest.approx(day.RISE, abs=0.1) for a, b in zip(up, up[1:]))
    assert all(day.level(k, 0.0) == pytest.approx(0, abs=0.05) for k in range(n + 1))      # в начале — ровный пол
    lands = [day.landing(k) for k in range(1, n + 1)]
    assert lands == sorted(lands) and HIT < lands[0] and lands[-1] < HIT + 0.6
    assert all(abs(day.level(k, N / FPS)) < 0.03 for k in range(n + 1))                    # в конце — снова ровный


def test_nothing_jumps_and_the_picture_never_freezes():
    k = range(len(day.PAL[SHOT]["cognac"]["steps"]) + 1)
    lev = np.array([[day.level(i, f / FPS) for i in k] for f in range(N + 1)])
    assert np.abs(np.diff(lev, axis=0)).max() < 2.5                                        # см за кадр
    mid = np.array([corners(f / FPS).mean(0) for f in range(N + 1)]) * (1080, 1920)
    eye = np.array([day.arena_camera(f / FPS)[0] for f in range(N + 1)])
    step = np.linalg.norm(np.diff(eye, axis=0), axis=1)
    assert step.min() > 0.02 and step.max() < 2.0                                          # камера едет всё время, без рывков
    calm = np.linalg.norm(np.diff(mid, axis=0), axis=1)[:round((HIT - 1) * FPS)]
    assert calm.max() < 14


def test_no_letters_digits_or_flying_packs():
    """Владелец 22.12: «Не надо цифры!», «Мне не нравится 3д текст», «убери летающие презервативы»."""
    src = open(day.__file__, encoding="utf-8").read()
    assert '"FONT"' not in src and "pack_object" not in src and all("packs" not in day.arena(t) for t in (0.0, 1.0, HIT, 4.0))


def test_library_knows_the_scene_and_the_big_scenes_keep_their_keys():
    assert lp.module_of(SHOT) is day and lp.shot_kind(SHOT) == "scene" and lp.colors_of(SHOT) == lp.COLORS
    assert SHOT in lp.opening() and SHOT not in hero.SHOTS                                 # список больших сцен прежний
    keys = {s: lp.script_hash(s) for s in (*hero.SHOTS, SHOT)}
    assert len(set(keys.values())) == len(keys)
    key = day.source_key(SHOT)
    assert "def level" in key and "def arena_camera" in key and "def sc_mx_two" not in key and "def wheel" not in key


def test_scene_is_the_middle_of_the_story_and_never_a_packshot():
    """Раскрыт → закрылся: такую сцену берёт только planner/story; в очередь упаковок и перебивок она не попадает."""
    e = {"file": "a.mp4", "kind": "scene", "shot": SHOT, "color": "black", "frames": N, "fps": FPS, "shut": HIT}
    land = {**e, "file": "b.mp4", "shot": "sc_mo_land", "frames": 75, "shut": None}
    assert hybrid.scene_pick({f"{SHOT}_black": e}, "black", 1.8, "", "x") is None and SHOT in hybrid.OPEN_SCENES
    man = {"twin": {f"{SHOT}_black": e, **{f"sc_mo_{n}_black": {**land, "shot": f"sc_mo_{n}"} for n in "abcd"},
                    "sc_mx_two_black": {**land, "shot": "sc_mx_two"}}}
    assert set(lp.daily_clips(man, True)) == {f"{SHOT}_black", *(f"sc_mo_{n}_black" for n in "abcd")}


@pytest.mark.parametrize("text, ok", [("Two inside.", True), ("One click, done.", True), ("Now shut the case.", True)])
def test_captions_about_inside_click_and_closing_fit_the_scene(text, ok):
    assert claims.fits_3d(text, SHOT) is ok
