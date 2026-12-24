"""3D-сцены роликов дня: чистая студия и только чехол; у каждой сцены своё движение (владелец 23.12)."""
import re

import numpy as np
import pytest

from planner import hybrid
from qc import claims
from render3d import day_scenes as day, hero_scenes as hero, library_plan as lp, motion_bake as mb

FPS, N, HIT = 30, day.LONG, day.CLICK
MIDDLE, ENDS = sorted(day.OPENING), sorted(set(day.SHOTS) - day.OPENING)
EACH, MIDDLES, LAST = (pytest.mark.parametrize("shot", s) for s in (sorted(day.SHOTS), MIDDLE, ENDS))
CASE = [(x, y, z) for x in (-3.8, 3.8) for y in (-0.52, 0.52) for z in (-4.0, 4.0)]


def frames(shot: str) -> range:
    return range(day.SHOTS[shot][1] + 1)


def body(shot: str, c: float) -> np.ndarray:
    """Углы закрытой половины и край створки, см."""
    m = day.MOVES[shot](c)
    a = np.radians(m["flap"])
    leaf = [(-3.8 + 7.6 * np.cos(a), -0.52 - 7.6 * np.sin(a), z) for z in (-4.0, 4.0)]
    return np.array([m["at"] + mb.spin(m["q"], np.array(p) - m["pivot"] + hero.MID) for p in CASE + leaf])


def corners(shot: str, c: float) -> np.ndarray:
    return np.array(hero.screen(shot, c, body(shot, c)))


# ---------------------------------------------------------------- студия: ни декораций, ни букв, ни летающих упаковок
def test_studio_has_nothing_but_paper_sun_and_the_case():
    """«Домики с деревьями тоже…», «Шар не подходит», двери — тоже нет: «Сделай просто как студию»."""
    src = open(day.__file__, encoding="utf-8").read()
    assert set(re.findall(r"\bkit\.(\w+)\(", src)) == {"_g", "_paint", "rgb", "sky", "card", "mesh", "direction"}
    assert src.count("kit.mesh(") == 1 and "FONT" not in src and "pack_object" not in src and "hero.moved" not in src
    assert not any(w in " ".join(map(str, day.SEE.values())) + str(day.SHOWN) for w in ("stone", "steps", "water", "ball", "door", "arch"))
    for shot in day.SHOTS:
        assert "студия" in day.SCENES[shot]["set"] and all("packs" not in day.MOVES[shot](t) for t in (0.0, 1.0, 2.4))
        for c in day.PAL[shot].values():
            r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
            assert min(r, g, b) > 190 and r >= g >= b and r - b < 34                      # бумага: светлая, чуть тёплая, не пёстрая


@EACH
def test_sun_shines_from_the_front_and_above_the_paper(shot):
    """Лампа за изгибом бумаги светила бы в её изнанку: кадр чёрный."""
    for c in (0.0, 0.7, 1.5, 2.3, HIT, 4.5):
        az, el = day.day_sun(c) if shot == "sc_st_sun" else day.LIGHT[shot]["sun"]
        y = day.LIGHT[shot].get("aim", (0, 4, 2))[1] + day.FAR * np.sin(np.radians(az)) * np.cos(np.radians(el))
        assert y < day.BACK - 10 and 28 <= el <= 60                                        # солнечно: ни сумерек, ни зенита
    assert 50 <= abs(az + 90) <= 85                                                        # закрытый чехол — в боковом свете: зерно, строчка, тиснение


def test_every_case_wears_the_studio_skin_and_a_highlight_only_in_reflections():
    """24.12: рядом с настоящим чехлом 3D-кожа была плоской, чёрная — серой. Свет и тени сцены софтбокс не меняет."""
    src = open(day.__file__, encoding="utf-8").read()
    assert src.count("hero._act(") == src.count("skin(hero._act(") == 8 and src.count("hero.rig(") == src.count("skin(hero.rig(") == 1
    assert src.count("visible_diffuse = False") == 1 and all("def skin" in day.source_key(s) and "def gloss" in day.source_key(s) for s in day.SHOTS)
    assert all(t["black"]["value"] == 1.0 for t in day.TONE.values())                      # чёрная кожа — чёрная, серой её делает только блик
    assert day.SKIN["cognac"].keys() - day.SKIN["black"].keys() == {"strap", "tone"}


def test_grain_is_round_pebbles_and_not_crumpled_foil():
    """24.12, IMG_1438 в тройном увеличении: у настоящей кожи плотные округлые бугорки и тёмные складки, а у 3D белыми чёрточками
    бликовали прямые границы ячеек. Высота зерна — доли миллиметра, нить темнее кожи."""
    src = open(day.__file__, encoding="utf-8").read()
    grain = src[src.index("def pebbles("):src.index("def skin(")]
    assert '"SMOOTH_F1", "2D"' in grain and all("def pebbles" in day.source_key(s) for s in day.SHOTS)
    for k in day.SKIN.values():
        assert 0.08 <= k["grain"] <= 0.15 and 0.2 <= k["dark"] <= 0.5 and max(k["thread"]) <= 0.06
    assert day.SKIN["black"]["grain"] < day.SKIN["cognac"]["grain"]                        # на чёрной блик и так резче


# ---------------------------------------------------------------- раскрыт → закрылся
@MIDDLES
def test_case_is_open_until_the_click_and_shut_after_it(shot):
    assert (day.SHOTS[shot][1], day.HIT[shot]) == (N, HIT)                           # монтаж считает на них один и тот же запас
    flap, hit = day.open_angles(shot, N + 1), round(HIT * FPS)
    assert min(flap[:round((HIT - 0.9) * FPS)]) > 95 and all(abs(b - a) < 4 for a, b in zip(flap[:50], flap[1:]))
    assert flap[hit] < 3 and max(flap[hit:]) < 3 and flap[hit - 3] > 25              # падает на магнит, не подползает
    drop = [a - b for a, b in zip(flap[hit - 24:hit], flap[hit - 23:hit + 1])]
    assert drop[-1] > drop[0] and max(drop) < 48                                     # разгоняется, но не телепорт
    assert day.SCENES[shot]["shut"] == day.SCENES[shot]["accent"] == HIT


@MIDDLES
def test_open_case_is_whole_in_frame_and_the_top_is_free_for_the_caption(shot):
    for f in frames(shot)[::3]:
        xy = corners(shot, f / FPS)
        assert xy[:, 0].min() > 0.03 and xy[:, 0].max() < 0.95 and xy[:, 1].max() < 0.85, f
        assert xy[:, 1].min() * 1920 > 620, f                                        # три строки надписи (300 … 612) — выше чехла
    wide = np.ptp(corners(shot, N / FPS)[:, 0])
    assert 0.56 < wide < 0.67                                                        # закрытый чехол в конце — крупно


@EACH
def test_nothing_jumps_and_the_picture_never_freezes(shot):
    eye = np.array([day.CAMERA[shot](f / FPS)[0] for f in frames(shot)])
    step = np.linalg.norm(np.diff(eye, axis=0), axis=1)
    assert step.min() > 0.02 and step.max() < 2.0 and eye[:, 2].min() > 5                  # камера едет всё время, без рывков, над бумагой
    low = min(body(shot, f / FPS)[:, 2].min() for f in frames(shot))
    assert low > (-0.4 if shot in day.TAPES else -0.05)                                    # чехол не проходит сквозь бумагу
    if shot in day.OPENING:
        at = np.array([body(shot, f / FPS)[:4].mean(0) for f in frames(shot)])
        assert np.linalg.norm(np.diff(at, axis=0), axis=1).max() < 3.2                      # см за кадр


# ---------------------------------------------------------------- у каждой сцены — своя причина
def test_top_slows_down_and_stops_with_the_logo_to_the_viewer():
    yaw = np.array([day.spin_yaw(f / FPS) for f in range(N + 1)])
    v = np.diff(yaw) * FPS
    assert yaw[round(HIT * FPS)] - yaw[0] > 200 and v[0] > 180 and (np.diff(v[:round(HIT * FPS) - 1]) < 0).all()
    assert v[round(HIT * FPS) - 2] < 25 and abs(yaw[-1]) < 12


def test_floating_case_hangs_then_lands_right_before_the_click():
    high = lambda c: body("sc_st_float", c)[:, 2].min()                                    # noqa: E731
    assert min(high(c) for c in np.arange(0, HIT - 0.45, 0.1)) > 5
    assert high(HIT + day.LANDS - day.FALLS / 2) > 1.5 and high(HIT + day.LANDS + 0.005) < 0.6 and high(HIT + 0.5) < 0.1


def test_sun_goes_round_the_case_and_stops_at_the_click():
    az = np.array([day.day_sun(f / FPS)[0] for f in range(N + 1)])
    k = round(HIT * FPS)
    assert az[k] - az[0] > 130 and (np.diff(az[:k]) >= -1e-9).all() and np.abs(az[k + 25:] - az[k]).max() < 0.6
    assert np.diff(az[2:k]).max() < 3 * np.diff(az[2:k]).mean()                             # тень ползёт, а не прыгает


def test_rocking_case_touches_the_paper_with_each_half_in_turn():
    for k in range(4):
        z = body("sc_st_rock", HIT - day.OVER - k * day.BEAT / 2)[:, 2]
        half, leaf = z[4:8].mean(), z[8:].mean()                                             # дальние от корешка края обеих половин
        assert (half < 0.7 and leaf > 3) if k % 2 == 0 else (leaf < 1.5 and half > 3), k


def test_walking_case_never_slides_and_comes_to_the_viewer():
    """Каждый шаг — вокруг ноги, которая стоит: она не едет. Все шаги — ближе к зрителю."""
    a = np.radians(day.LEGS)
    feet = np.array([(3.8, 0.0, 0.0), (-3.8 + 7.6 * np.cos(a), -7.6 * np.sin(a), 0.0)])

    def on(c):
        m = day.walking(c)
        return np.array([m["at"] + mb.spin(m["q"], p - m["pivot"]) for p in feet])
    for i in range(day.STEPS):
        t0 = day.FIRST + i * (day.STEP + day.REST)
        got = np.array([on(t0 + u * day.STEP) for u in (0.0, 0.25, 0.5, 0.75, 1.0)])
        assert np.abs(got[:, i % 2] - got[0, i % 2]).max() < 1e-6                           # стоит
        assert got[2, 1 - i % 2, 2] > 0.4 and np.linalg.norm(got[-1, 1 - i % 2] - got[0, 1 - i % 2]) > 4     # другая — в воздухе и шагнула
    assert day.walking(0.0)["at"][1] - day.walking(HIT)["at"][1] > 5
    assert day.FIRST + day.STEPS * (day.STEP + day.REST) < HIT - 0.5                        # дошёл — и закрывается


def test_lid_goes_over_the_top_and_the_base_lies_still():
    base = [body("sc_st_lid", f / FPS)[:8, 2].mean() for f in range(round(HIT * FPS))]
    assert np.ptp(base) < 0.01 and 95 < min(day.open_angles("sc_st_lid", 70)) and day.lid(HIT - 0.13)["flap"] < 90


# ---------------------------------------------------------------- упаковки: движение из записей физики
@LAST
def test_packshot_comes_to_rest_with_room_for_the_logo(shot):
    n = day.SHOTS[shot][1]
    assert n == day.SHORT and "shut" not in day.SCENES[shot] and day.SCENES[shot]["accent"] == day.HIT[shot]
    for f in range(round((day.HIT[shot] + 0.35) * FPS), n + 1, 3):
        assert corners(shot, f / FPS)[:, 1].min() * 1920 > 620, f                          # логотип и адрес — над чехлом
    end = np.array([body(shot, f / FPS) for f in range(n - 9, n + 1)])
    assert np.linalg.norm(np.diff(end, axis=0), axis=-1).max() < (0.12 if shot in day.TAPES else 0.2)
    if shot in day.TAPES:
        at = day.hits(shot)[:, 0]
        assert np.abs(at - day.HIT[shot]).min() < 0.01 and at.max() < n / FPS
    m = day.MOVES[shot](n / FPS)
    face, up = mb.spin(m["q"], (0, -1.0, 0)), mb.spin(m["q"], (0, 0, 1.0))
    look = np.subtract(*day.CAMERA[shot](n / FPS)[::-1])
    assert face @ -look / np.linalg.norm(look) > 0.45 and up @ (0, 0.6, 0.8) > 0.5              # логотип к зрителю, не вверх ногами
    assert np.ptp(corners(shot, n / FPS)[:, 0]) > (0.42 if shot in ("sc_st_push", "sc_st_wave") else 0.55)       # крупно; где чехлов много — вместе


@LAST
def test_every_case_of_the_packshot_ends_whole_in_frame_above_the_app_buttons(shot):
    """Второй чехол «Толчка» подрезал край кадра; «Волна» стояла у самого низа, под подписью приложения."""
    n = day.SHOTS[shot][1]
    crowd = range(day.tape(day.TAPES[shot][0])["pos"].shape[1]) if shot in day.TAPES and shot not in day.ALONE else [None]
    for k in crowd:
        m = day.MOVES[shot](n / FPS) if k is None else day.recorded(shot, n / FPS, k)
        xy = np.array(hero.screen(shot, n / FPS, np.array([m["at"] + mb.spin(m["q"], np.array(p) - m["pivot"] + hero.MID) for p in CASE])))
        assert xy[:, 0].min() > 0.02 and xy[:, 0].max() < 0.98, (k, xy[:, 0].min(), xy[:, 0].max())
        assert xy[:, 1].min() * 1920 > 580 and xy[:, 1].max() * 1920 < 1640, (k, xy[:, 1].min() * 1920, xy[:, 1].max() * 1920)


def test_only_the_main_case_waits_out_of_frame_at_the_depth_of_the_pile():
    """До своего падения верхний чехол стоит за краем кадра: резкость (hero_scenes.build) остаётся на стопке."""
    for c in np.arange(0.0, 0.6, 0.1):
        m, (P, T) = day.pile_case(c), day.CAMERA["sc_st_pile"](c)
        d = (T - P) / np.linalg.norm(T - P)
        assert hero.screen("sc_st_pile", c, [m["at"]])[0][0] > 1.5 and abs((m["at"] - (0, 0, 4.0)) @ d) < 4


# ---------------------------------------------------------------- библиотека, проверки, выбор
def test_library_knows_the_scenes_and_each_has_its_own_key(monkeypatch):
    for shot in day.SHOTS:
        assert lp.module_of(shot) is day and lp.shot_kind(shot) == "scene" and lp.colors_of(shot) == lp.COLORS
        assert (shot in lp.opening()) == (shot in day.OPENING) and shot not in hero.SHOTS          # список больших сцен прежний
        assert set(day.PAL[shot]) == set(day.TONE[shot]) == {"cognac", "black"}
    assert set(day.SEE) == set(day.SHOWN) == set(day.OPENING) == set(claims.DAY_3D) == {s for s in hybrid.OPEN_SCENES if s.startswith("sc_st_")}
    assert all(set(x) == {"inside", "shut"} for x in day.SEE.values())
    keys = {s: lp.script_hash(s) for s in (*hero.SHOTS, *day.SHOTS)}
    assert len(set(keys.values())) == len(keys)
    spin, walk, pile = (day.source_key(f"sc_st_{n}") for n in ("spin", "walk", "pile"))
    assert all("def studio" in k and "def paper" in k and "def matte" in k and "def sc_mx_lake" not in k for k in (spin, walk, pile))
    assert "def stride" in walk and "def stride" not in spin + pile and "def spin_yaw" in spin and "def spin_yaw" not in walk + pile
    assert "def crew" in pile and "def crew" not in spin + walk                                    # правка одной сцены другие не перерисует
    monkeypatch.setitem(day.LIGHT, "sc_st_walk", {**day.LIGHT["sc_st_walk"], "reach": 1.0})
    assert {s for s in day.SHOTS if lp.script_hash(s) != keys[s]} == {"sc_st_walk"}


def test_scene_is_the_middle_of_the_story_and_never_a_packshot():
    """Раскрыт → закрылся: такую сцену берёт только planner/story; в очередь упаковок и перебивок она не попадает."""
    e = {"file": "a.mp4", "kind": "scene", "shot": "sc_st_spin", "color": "black", "frames": N, "fps": FPS, "shut": HIT}
    assert hybrid.scene_pick({"sc_st_spin_black": e}, "black", 1.8, "", "x") is None


def test_daily_video_takes_the_studio_and_forgets_the_scenes_with_decor():
    clip = lambda shot, **k: (f"{shot}_black", {"file": f"{shot}.mp4", "shot": shot, "kind": "scene", "color": "black", **k})       # noqa: E731
    old = dict([clip(f"sc_mo_{n}") for n in ("land", "stack", "air", "rise")] + [clip("sc_mx_hall"), clip("sc_mx_arena", shut=HIT),
                                                                                clip("sc_mx_ball", shut=HIT)])
    middle, ends = dict([clip("sc_st_spin", shut=HIT), clip("sc_st_walk", shut=HIT)]), dict(clip(s) for s in ENDS)
    few = dict(list(ends.items())[:lp.MIN_MOTION - 1])
    assert set(lp.daily_clips({"twin": {**old, **middle}}, True)) == {k for k in old if "_mo_" in k} | set(middle)
    assert set(lp.daily_clips({"twin": {**old, **middle, **few}}, True)) == {k for k in old if "_mo_" in k} | set(middle)
    assert set(lp.daily_clips({"twin": {**old, **middle, **ends}}, True)) == set(middle) | set(ends)


@MIDDLES
@pytest.mark.parametrize("text, ok", [("Two inside.", True), ("One click, done.", True), ("Now shut the case.", True)])
def test_captions_about_inside_click_and_closing_fit_the_scene(text, ok, shot):
    assert claims.fits_3d(text, shot) is ok
