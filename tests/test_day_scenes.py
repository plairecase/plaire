"""3D-сцены — середина истории дня: раскрытый чехол стоит посреди амфитеатра, закрывается, и от щелчка ступени падают."""
import numpy as np
import pytest

from planner import hybrid
from qc import claims
from render3d import day_scenes as day, hero_scenes as hero, library_plan as lp, motion_bake as mb

FPS, SHOT, BALL, POOL = 30, "sc_mx_arena", "sc_mx_ball", "sc_mx_pool"
N, HIT = day.SHOTS[SHOT][1], day.HIT[SHOT]
EACH = pytest.mark.parametrize("shot", sorted(day.SHOTS))
CASE = [(x, y, z) for x in (-3.8, 3.8) for y in (-0.52, 0.52) for z in (-4.0, 4.0)]


def corners(c: float, shot: str = SHOT) -> np.ndarray:
    """Углы закрытой половины и край створки в кадре c, доли кадра."""
    m = day.MOVES[shot](c)
    a = np.radians(m["flap"])
    leaf = [(-3.8 + 7.6 * np.cos(a), -0.52 - 7.6 * np.sin(a), z) for z in (-4.0, 4.0)]
    return np.array(hero.screen(shot, c, [m["at"] + mb.spin(m["q"], np.array(p) - m["pivot"] + hero.MID) for p in CASE + leaf]))


@EACH
def test_case_is_open_until_the_click_and_shut_after_it(shot):
    assert (day.SHOTS[shot][1], day.HIT[shot]) == (N, HIT)                           # монтаж считает на них один и тот же запас
    flap = day.open_angles(shot, N + 1)
    hit = round(HIT * FPS)
    assert min(flap[:round((HIT - day.TAKE) * FPS)]) > 135 and all(abs(b - a) < 4 for a, b in zip(flap[:50], flap[1:]))
    assert flap[hit] < 3 and max(flap[hit:]) < 3 and flap[hit - 3] > 25              # падает на магнит, не подползает
    drop = [a - b for a, b in zip(flap[hit - 24:hit], flap[hit - 23:hit + 1])]
    assert drop[-1] > drop[0] and max(drop) < 40                                     # разгоняется, но не телепорт
    assert day.SCENES[shot]["shut"] == day.SCENES[shot]["accent"] == HIT


@EACH
def test_open_case_is_whole_in_frame_and_the_top_is_free_for_the_caption(shot):
    for f in range(0, N + 1, 3):
        xy = corners(f / FPS, shot)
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


def test_ball_shuts_the_case_and_never_goes_through_it():
    """Причина и следствие: створка трогается ровно когда шар её коснулся, дальше он идёт вплотную за ней, а за вертикалью
    её забирает магнит. Сквозь чехол и пол шар не проходит."""
    meet = HIT + day.touch()
    for f in range(0, N * 4 + 1):
        c = f / FPS / 4
        at, _ = day.ball_at(c - HIT)
        a = np.radians(day.ball_flap(c - HIT))
        p = at[:2] - np.array(day.SPOT)
        along, off = p @ (np.cos(a), -np.sin(a)), p @ (-np.sin(a), -np.cos(a))               # вдоль створки и наружу от неё
        gap = off - day.BALL - np.interp(np.degrees(a), *day.SKIN)
        if 0 < along < 7.4 + day.BALL:
            assert gap > -0.06, c
        if meet + 0.02 < c < HIT - day.PULL:
            assert abs(gap) < 0.06 and 0 < along < 7.4, c                                    # вплотную
        assert at[2] - day.BALL == pytest.approx(-float(day.deep(day.ball_path(c - HIT))), abs=1e-6)     # лежит на дне жёлоба
    flap = [day.ball_flap(meet - HIT + d) for d in (-0.2, 0.0, 0.05)]
    assert flap[0] == flap[1] == pytest.approx(day.WIDE_OPEN, abs=0.1) and flap[2] < day.WIDE_OPEN - 3


def test_ball_rolls_without_slipping_and_settles():
    q = [day.ball_at(f / FPS - HIT) for f in range(N + 1)]
    way = [day.ball_path(f / FPS - HIT) for f in range(N + 1)]
    for (a, qa), (b, qb), x, y in zip(q, q[1:], way, way[1:]):
        assert 2 * np.degrees(np.arccos(min(1.0, abs(float(qa @ qb))))) == pytest.approx(np.degrees(abs(y - x) / day.BALL), abs=0.6)
        assert np.linalg.norm(b[:2] - a[:2]) == pytest.approx(abs(y - x), abs=0.02)
    v = np.diff(way) * FPS
    assert v[:round((HIT - 0.4) * FPS)].min() > 10 and np.abs(np.diff(v)).max() < 4            # катится ровно, без рывков
    assert np.abs(v[-6:]).max() < 0.6                                                         # к концу стоит
    door = float(q[0][0][1])
    assert door > day.BACK + day.BALL and hero.screen(BALL, 0.0, [q[0][0]])[0][0] > 0.2        # вначале ещё в арке, арка в кадре


def test_floor_is_carved_where_the_ball_rolls(monkeypatch):
    got = {}
    monkeypatch.setattr(day.kit, "mesh", lambda name, V, F, mat=None, soft=True: got.update(V=np.asarray(V), F=np.asarray(F)))
    day.carved(None)
    V = got["V"]
    flat = V[np.hypot(V[:, 0], V[:, 1] + 30) < 12]
    assert len(flat) and np.abs(flat[:, 2]).max() < 1e-3 and V[:, 2].max() <= 0
    assert np.abs(V[np.abs(V[:, 1]) < 0.52][:, 2][np.abs(V[np.abs(V[:, 1]) < 0.52][:, 0]) < 3.6]).max() < 0.02      # под чехлом пол ровный
    for s in (-20.0, -5.0, 0.5, 4.0, 9.0, day.arc(day.REST)):
        p = day.way(s)[0]
        k = np.argmin(np.hypot(V[:, 0] - p[0], V[:, 1] - p[1]))
        assert -V[k, 2] == pytest.approx(float(day.deep(s)), abs=0.04), s
    assert got["F"].max() < len(V)


def test_ring_leaves_the_stone_on_the_click_and_reaches_the_gate_before_it_dies():
    """Вода до щелчка спокойна; после него от камня идёт круг, за ним второй, слабее; к концу клипа вода снова тихая."""
    before = [h for f in range(round(HIT * FPS) + 1) for _, h in day.rings(f / FPS - HIT)]
    assert max(before) == 0.0
    way = np.array([[r for r, _ in day.rings(k / FPS)] for k in range(1, N + 1 - round(HIT * FPS))])
    high = np.array([[h for _, h in day.rings(k / FPS)] for k in range(1, N + 1 - round(HIT * FPS))])
    assert (np.diff(way[:, 0]) > 0).all() and way[0, 0] < 2.0                                # от самого камня
    back = day.GATE[3] - day.ISLE[3]
    there = int(np.argmax(way[:, 0] >= back))
    assert way[-1, 0] >= back and high[there, 0] > 0.1 * high[:, 0].max()                      # дошёл до ворот ещё видимым
    assert np.argmax(high[:, 0]) / FPS < 0.3 and high[:, 1].max() < 0.7 * high[:, 0].max()
    assert high[-1].max() < 0.3 * high[:, 0].max()


def test_case_stands_on_the_stone_above_the_water():
    x0, x1, y0, y1 = day.ISLE
    assert day.BED < day.SEA < 0 and all(day.SEA + 0.35 < 0 for _ in day.STONES)
    for f in range(0, N + 1, 2):
        m = day.pool_case(f / FPS)
        foot = np.array([m["at"] + mb.spin(m["q"], np.array(p) - m["pivot"] + hero.MID) for p in CASE if p[2] < 0])
        assert foot[:, 0].min() > x0 and foot[:, 0].max() < x1 and foot[:, 1].min() > y0 and foot[:, 1].max() < y1, f
        eye, _ = day.pool_camera(f / FPS)
        assert eye[2] > 8 and eye[1] < y0 - 20                                               # камера над водой и перед камнем


@EACH
def test_nothing_jumps_and_the_picture_never_freezes(shot):
    k = range(len(day.PAL[SHOT]["cognac"]["steps"]) + 1)
    lev = np.array([[day.level(i, f / FPS) for i in k] for f in range(N + 1)])
    assert np.abs(np.diff(lev, axis=0)).max() < 2.5                                        # см за кадр
    mid = np.array([corners(f / FPS, shot).mean(0) for f in range(N + 1)]) * (1080, 1920)
    eye = np.array([day.CAMERA[shot](f / FPS)[0] for f in range(N + 1)])
    step = np.linalg.norm(np.diff(eye, axis=0), axis=1)
    assert step.min() > 0.02 and step.max() < 2.0                                          # камера едет всё время, без рывков
    calm = np.linalg.norm(np.diff(mid, axis=0), axis=1)[:round((HIT - 1) * FPS)]
    assert calm.max() < 14


@EACH
def test_no_letters_digits_or_flying_packs(shot):
    """Владелец 22.12: «Не надо цифры!», «Мне не нравится 3д текст», «убери летающие презервативы»."""
    src = open(day.__file__, encoding="utf-8").read()
    assert '"FONT"' not in src and "pack_object" not in src and all("packs" not in day.MOVES[shot](t) for t in (0.0, 1.0, HIT, 4.0))


def test_library_knows_the_scenes_and_each_has_its_own_key():
    for shot in day.SHOTS:
        assert lp.module_of(shot) is day and lp.shot_kind(shot) == "scene" and lp.colors_of(shot) == lp.COLORS
        assert shot in lp.opening() and shot not in hero.SHOTS                             # список больших сцен прежний
        assert {"inside", "shut"} == set(day.SEE[shot]) and shot in hybrid.OPEN_SCENES and shot in claims.DAY_3D
        assert set(day.PAL[shot]) == set(day.TONE[shot]) == {"cognac", "black"}
    keys = {s: lp.script_hash(s) for s in (*hero.SHOTS, *day.SHOTS)}
    assert len(set(keys.values())) == len(keys)
    key = day.source_key(SHOT)
    assert "def level" in key and "def arena_camera" in key and "def sc_mx_lake" not in key and "def tier" not in key
    ball = day.source_key(BALL)
    assert all(f"def {f}" in ball and f"def {f}" not in key for f in ("ball_path", "ball_flap", "carved", "marble", "ball_camera"))
    assert "def level" not in ball and "def arena" not in ball                              # правка шара не перерисует амфитеатр
    pool = day.source_key(POOL)
    assert all(f"def {f}" in pool and f"def {f}" not in key + ball for f in ("surface", "circle", "dawn", "pool_camera", "pool_case"))
    assert "def ball_path" not in pool and "def level" not in pool


def test_scene_is_the_middle_of_the_story_and_never_a_packshot():
    """Раскрыт → закрылся: такую сцену берёт только planner/story; в очередь упаковок и перебивок она не попадает."""
    e = {"file": "a.mp4", "kind": "scene", "shot": SHOT, "color": "black", "frames": N, "fps": FPS, "shut": HIT}
    land = {**e, "file": "b.mp4", "shot": "sc_mo_land", "frames": 75, "shut": None}
    assert hybrid.scene_pick({f"{SHOT}_black": e}, "black", 1.8, "", "x") is None and SHOT in hybrid.OPEN_SCENES
    man = {"twin": {f"{SHOT}_black": e, **{f"sc_mo_{n}_black": {**land, "shot": f"sc_mo_{n}"} for n in "abcd"},
                    "sc_mx_hall_black": {**land, "shot": "sc_mx_hall"}}}
    assert set(lp.daily_clips(man, True)) == {f"{SHOT}_black", *(f"sc_mo_{n}_black" for n in "abcd")}


@EACH
@pytest.mark.parametrize("text, ok", [("Two inside.", True), ("One click, done.", True), ("Now shut the case.", True)])
def test_captions_about_inside_click_and_closing_fit_the_scene(text, ok, shot):
    assert claims.fits_3d(text, shot) is ok
