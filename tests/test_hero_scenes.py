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


@pytest.mark.parametrize("shot", sorted(hero.OPENING))
def test_two_packs_fly_whole_and_both_are_home_at_the_end(shot):
    n = hero.SHOTS[shot][1]
    seen = [0, 0]
    for f in range(n + 1):
        t = f / FPS
        m = hero.MOVES[shot](t)
        for k, p in enumerate(m["packs"]):
            x, y = hero.screen(shot, t, [p["at"]])[0]
            whole = p["out"] and 0.13 < x < 0.87 and 0.12 < y < 0.72
            seen[k] += whole and p["flat"] > 0.99
    assert min(seen) >= 7                                           # каждая упаковка видна целиком хотя бы четверть секунды
    assert not any(p["out"] for p in m["packs"]) and all(p.get("in", True) for p in m["packs"])
    assert max(hero.open_angles(shot, n)) > 170


def test_counter_answers_the_guests():
    """Сначала гость зашёл — потом счётчик: до первого гостя цифры лежат, «2» — только после второго."""
    before, one, two_ = hero.guest(hero.IN[0] - 0.3), hero.guest(hero.IN[1] - 0.25), hero.guest(hero.IN[1] + 0.5)
    assert max(before["up"]) < -80 and abs(one["up"][0]) < 12 and not one["front"] and two_["front"]


def test_library_knows_the_scenes_and_shoots_only_the_needed_colour():
    for shot in hero.SHOTS:
        assert lp.module_of(shot) is hero and lp.shot_kind(shot) == "scene" and len(lp.colors_of(shot)) == 1
        assert hero.SCENES[shot]["accent"] and hero.SHOTS[shot][0]
    assert lp.colors_of("sc_mo_rise") == lp.COLORS and lp.colors_of("two_colours") == ("cognac",)
    keys = {s: lp.script_hash(s) for s in hero.SHOTS}
    assert len(set(keys.values())) == 3
