"""Большие 3D-сцены гибридов: продолжают действие съёмки, поэтому первый и последний кадр — в позе настоящего чехла."""
import numpy as np
import pytest

from render3d import hero_scenes as hero, library_plan as lp, motion_bake as mb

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


def test_scenery_opens_together_with_the_case():
    """Дверь-колесо и створки арки: в начале закрыты, к удару открыты, катится — значит проворачивается."""
    (x0, _, _), _ = hero.wheel(0.0)
    (x1, _, _), (_, turned, _) = hero.wheel(hero.HIT["sc_mx_two"])
    assert x0 == 0 and x1 > hero.HOLE[0] and np.radians(turned) * hero.WHEEL["r"] == pytest.approx(x1)
    assert abs(hero.leaf(0.0)) < 1 and hero.leaf(hero.HIT["sc_mx_doors"]) > 60 and hero.leaf(hero.T_DOORS) > 115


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
