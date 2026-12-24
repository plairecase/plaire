"""Большие 3D-сцены гибридов: продолжают действие съёмки, поэтому первый и последний кадр — в позе настоящего чехла."""
import numpy as np
import pytest

from render3d import hero_scenes as hero, library_plan as lp, motion_bake as mb, water

FPS = 30


def middle(m: dict) -> np.ndarray:
    """Середина закрытой (неподвижной) половины чехла, см."""
    return m["at"] + mb.spin(m["q"], hero.MID - m["pivot"])


def turn(a, b) -> float:
    return 2 * np.degrees(np.arccos(min(1.0, abs(float(np.dot(a, b))))))


@pytest.mark.parametrize("shot", list(hero.SHOTS))
def test_scene_starts_and_ends_exactly_where_the_real_case_is(shot):
    end = hero.SHOTS[shot][1] / FPS
    for t, pose in ((0.0, hero.START[shot]), (end, hero.END[shot])):
        at, q = hero.seen(*hero.CAMERA[shot](t), pose)
        m = hero.MOVES[shot](t)
        assert np.abs(middle(m) - at).max() < 0.02 and turn(m["q"], q) < 0.2 and abs(m["flap"] - pose[2]) < 0.2


@pytest.mark.parametrize("shot", list(hero.SHOTS))
def test_motion_never_jumps_and_the_case_stays_in_frame(shot):
    n = hero.SHOTS[shot][1]
    moves = [hero.MOVES[shot](f / FPS) for f in range(n + 1)]
    step = [np.linalg.norm(middle(b) - middle(a)) for a, b in zip(moves, moves[1:])]
    assert max(step) < 6.0                                          # см за кадр: быстро, но не телепорт
    for f, m in enumerate(moves):
        x, y = hero.screen(shot, f / FPS, [m["at"]])[0]
        assert 0.15 < x < 0.85 and 0.2 < y < 0.85
    assert 0.5 < hero.HIT[shot] < n / FPS - 0.5 and hero.SCENES[shot]["accent"] == pytest.approx(hero.HIT[shot], abs=0.01)


@pytest.mark.parametrize("shot", sorted(hero.OPENING & set(hero.SHOTS)))
def test_case_opens_on_the_hit_and_stays_open(shot):
    n, hit = hero.SHOTS[shot][1], hero.HIT[shot]
    flap = hero.open_angles(shot, n + 1)
    assert max(flap[:round((hit - 0.25) * FPS)]) < 5 and flap[round((hit + 0.25) * FPS)] > 160
    assert min(flap[round((hit + 0.25) * FPS):]) > 140              # до склейки не захлопывается: в следующем плане он открыт
    wide = [hero.screen(shot, f / FPS, [hero.MOVES[shot](f / FPS)["at"]])[0] for f in range(round((hit + 0.3) * FPS), round((hit + 0.8) * FPS))]
    assert all(0.3 < x < 0.7 and 0.4 < y < 0.72 for x, y in wide)    # чехол — посередине, верх кадра свободен для надписи


def test_water_answers_the_opening_with_two_rings():
    """Раскрылся — по воде идут два круга, из-под каждой половины; до удара вода лежит, а чехол её не касается."""
    hit, n = hero.HIT["sc_mx_lake"], hero.SHOTS["sc_mx_lake"][1]
    assert water.circle(-0.01, hero.WAVE)[1] == 0 < water.circle(0.2, hero.WAVE)[1] < 0.3
    assert water.circle(0.6, hero.WAVE)[0] - water.circle(0.2, hero.WAVE)[0] == pytest.approx(0.4 * hero.WAVE[0])
    (x0, y0), (x1, y1) = hero.DROPS
    assert 3.0 < x1 == -x0 < 6.0 and y0 == y1
    for f in range(n + 1):
        m = hero.MOVES["sc_mx_lake"](f / FPS)
        a = np.radians(m["flap"])
        half = [(x, y, z) for x in (-3.8, 3.8) for y in (-0.55, 0.55) for z in (0.0, 8.0)]
        flap = [(-3.8 + 7.6 * np.cos(a), -7.6 * np.sin(a) + y, z) for y in (-0.55, 0.55) for z in (0.0, 8.0)]
        low = (m["at"] + mb.spin(m["q"], np.array(half + flap) - m["pivot"]))[:, 2].min()
        assert low > (0.4 if f < n else 0.35), (f, low)             # вода — на нуле, волна — до 0.16 см
    assert 0.8 < hit < 1.1


def test_steps_rise_one_after_another_around_the_opening_case():
    """Пол ровный, пока чехол закрыт; ступени встают по очереди, каждая выше ближней, и к концу стоят."""
    hit, rows = hero.HIT["sc_mx_hall"], range(1, hero.ROWS["n"] + 1)
    assert all(abs(hero.row(k, 0.0)) < 0.35 for k in rows)
    half = [next(c for c in np.arange(0, 2.7, 1 / 60) if hero.row(k, c) > hero.ROWS["high"] * k / 2) for k in rows]
    assert all(a < b for a, b in zip(half, half[1:])) and abs(half[2] - hit) < 0.15
    last = [hero.row(k, hero.T_HALL) for k in rows]
    assert last == pytest.approx([hero.ROWS["high"] * k for k in rows], abs=0.12)
    assert all(hero.row(k + 1, c) > hero.row(k, c) + 2 for k in list(rows)[:-1] for c in np.arange(hit + 0.35, 2.7, 1 / 30))


def test_no_doors_in_the_sets():
    """Владелец 23.12: «открытие двери на 3д анимации вообще не подходит» — выбрал воду и ступени."""
    src = open(hero.__file__, encoding="utf-8").read()
    assert not any(f"def {f}(" in src for f in ("leaf", "wheel", "slab", "doors"))
    assert not any(w in " ".join(map(str, hero.SCENES[s].values())) + hero.SHOTS[s][0] for s in hero.SHOTS for w in ("двер", "створк"))


def test_scenes_have_no_letters_digits_or_flying_packs():
    """Владелец 22.12: «Не надо цифры!», «Мне не нравится 3д текст», «убери летающие презервативы»."""
    src = open(hero.__file__, encoding="utf-8").read()
    assert '"FONT"' not in src and "pack_object" not in src
    assert all("packs" not in hero.MOVES[s](0.5) for s in hero.SHOTS)


def test_library_knows_the_scenes_and_shoots_only_the_needed_colour():
    for shot in hero.SHOTS:
        assert lp.module_of(shot) is hero and lp.shot_kind(shot) == "scene" and len(lp.colors_of(shot)) == 1
        assert hero.SCENES[shot]["accent"] and hero.SHOTS[shot][0]
    assert lp.colors_of("sc_mo_rise") == lp.COLORS and lp.colors_of("two_colours") == ("cognac",)
    keys = {s: lp.script_hash(s) for s in hero.SHOTS}
    assert len(set(keys.values())) == 3


def test_scenes_are_sunny():
    """Владелец 23.12: «добавь больше солнечного» света «в 3д клипах»: яркое тёплое солнце с чёткой тенью, а не ровный свет;
    у воды и ступеней — голубое небо. Полос и узоров на стенах нет (17.12): сетка света — только на дне под водой."""
    src = open(hero.__file__, encoding="utf-8").read()
    body = {s: src[src.index(f"def {s}("):src.index("return dress(_act(", src.index(f"def {s}("))] for s in hero.SHOTS}
    suns = {"sc_mx_lake": 7.4, "sc_mx_drop": 8.0, "sc_mx_hall": 8.8}
    assert all(f", {p}, SUNLIT" in body[s] for s, p in suns.items()) and "kit.shade(" not in "".join(body.values())
    r, _, b = hero.SUNLIT
    assert r == 1.0 and 0.7 < b < 0.85                               # тёплое, но не оранжевое
    assert "kit.sun(az, el, power, warm, 2.6)" in src                # солнце почти точка: край тени чёткий
    low, high = (hero.kit.rgb(c) for c in hero.SKY)
    assert high[2] > high[0] + 0.15 and low[0] > low[2]              # вверху голубое, у горизонта светлое тёплое
    assert "seaside(" in body["sc_mx_lake"] and "water.bed(" in body["sc_mx_lake"] and "shot, SKY," in body["sc_mx_hall"]


def test_film_leather_is_as_alive_as_in_the_studio_scenes():
    """24.12: рядом с настоящим чехлом 3D был гладким и плоским. Зерно и блик — как у студийных сцен; лампу видно только в коже, и
    стоит она перед чехлом, а не за стеной."""
    src = open(hero.__file__, encoding="utf-8").read()
    dress = src[src.index("def dress("):src.index("def _act(")]
    assert set(hero.LAMP) == set(hero.SHOTS) and src.count("return dress(_act(") == len(hero.SHOTS)
    assert "day.skin(" in dress and "lamp.visible_diffuse = False" in dress
    assert set(hero.WEAR) <= hero.OPENING                            # поправки подклада — только там, где он виден
    for shot, (c, up, side, glow) in hero.LAMP.items():
        assert hero.HIT[shot] < c <= hero.SHOTS[shot][1] / FPS + 0.01 and 3 < glow < 25 and up > 0
        m, (P, _) = hero.MOVES[shot](c), hero.CAMERA[shot](c)
        n = mb.spin(m["q"], np.array([0.0, -1.0, 0.0]))
        v = (P - m["at"]) / np.linalg.norm(P - m["at"])
        assert abs(float(n @ v)) > 0.6                              # чехол к нам лицом: отражению есть где лечь
    tone = hero.TONE["sc_mx_hall"]["black"]
    assert tone["value"] < 2 and hero.TONE["sc_mx_lake"]["cognac"]["sat"] >= 0.97      # чёрный — чёрный, коньяк — не розовый
