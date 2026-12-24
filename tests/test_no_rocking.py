"""Владелец 24.12 про 3D-чехол, который качается или ходит: «не нравится». Запрет постоянный: таких сцен нет, движение каждой
сцены роликов дня измеряется, а старые клипы с Диска в ролик не попадут."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from planner import hybrid
from render3d import day_scenes as day, library_plan as lp, motion_bake as mb

ROOT = Path(__file__).resolve().parents[1]
GONE = ("sc_st_rock", "sc_st_walk", "sc_st_stand", "sc_mo_land")
SWAY = re.compile(r"\brock(?:s|ing)?\b|_rock\b|\bwalk|_walk\b|\bsway|\bseesaw|\bswing|\bwobbl|\btoddl|\bwaddl|кача[ею]т|качан|качел|шага[ею]т|"
                  r"\bход(?:ит|ят|ьб)|перевалива|покачива", re.I)


def step(a, b) -> np.ndarray:
    """Поворот от позы a к позе b: ось × угол, °."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    w, x, y, z = mb.mul(b, a * np.array([1, -1, -1, -1]))
    if w < 0:
        w, x, y, z = -w, -x, -y, -z
    s = math.sqrt(x * x + y * y + z * z)
    return np.array([x, y, z]) / (s or 1) * math.degrees(2 * math.atan2(s, w))


def swings(poses: list, level: bool = False) -> list[tuple[int, float]]:
    """Качания: куски поворота в одну сторону — [(кадров, градусов)]. level — только наклоны, без поворота вокруг вертикали:
    ровный поворот волчком прятал покачивание в воздухе."""
    out, k0, way = [], 0, np.zeros(3)
    for i in range(1, len(poses)):
        w = step(poses[i - 1], poses[i]) * ((1, 1, 0) if level else 1)
        if np.linalg.norm(w) < 0.03:
            continue
        if np.linalg.norm(way) > 0 and w @ way < 0:
            out.append((i - 1 - k0, float(np.linalg.norm(way))))
            k0, way = i - 1, np.zeros(3)
        way = way + w
    return [*out, (len(poses) - 1 - k0, float(np.linalg.norm(way)))]


def rocks(poses: list, least: float = 2.0, slow: int = 5, level: bool = False) -> int:
    """Сколько заметных медленных качаний подряд, туда и обратно. Дрожь удара (короче slow кадров) — не качание."""
    run = best = 0
    for n, a in swings(poses, level):
        run = run + 1 if a >= least and n >= slow else 0
        best = max(best, run)
    return best


def _turn(deg: float) -> np.ndarray:
    return mb.axis((1, 0, 0), deg)


@pytest.mark.parametrize("shot", sorted(day.SHOTS))
def test_the_case_goes_one_way_and_stops(shot):
    poses = [day.MOVES[shot](f / day.FPS)["q"] for f in range(day.SHOTS[shot][1])]
    assert rocks(poses) <= 2 and rocks(poses, slow=6, level=True) <= 2


def test_the_open_case_hangs_in_the_air_without_swaying():
    """Висит раскрытый (sc_st_float): клонится одним движением до самой бумаги."""
    poses = [day.floating(f / day.FPS)["q"] for f in range(day.LONG)]
    assert [a for n, a in swings(poses, True) if a >= 1.0] == pytest.approx([55.4], abs=3)


def test_the_measure_sees_rocking_and_does_not_mind_a_turn_or_a_hit():
    assert rocks([_turn(12 * math.sin(2 * math.pi * f / 40)) for f in range(150)]) >= 5                        # качели
    assert rocks([_turn(9 * math.exp(-f / 60) * math.cos(2 * math.pi * f / 30)) for f in range(150)]) >= 4      # затухают
    assert rocks([_turn(360 * f / 150) for f in range(150)]) == 1                                               # оборот
    spun = [mb.mul(mb.axis((0, 0, 1), 4 * f), _turn(9 * math.sin(2 * math.pi * f / 40))) for f in range(150)]
    assert rocks(spun, level=True) >= 4 > rocks(spun)                                                           # качается, пока вертится
    assert rocks([_turn(90 * min(1, f / 20) + (3 * math.sin(f) if 20 < f < 30 else 0)) for f in range(60)]) <= 1  # дрожь удара


def test_no_scene_rocks_or_walks():
    assert not set(GONE) & set(lp.all_shots())
    said = {s: " ".join([s, str(lp.all_shots()[s][0]), *map(str, (day.SEE.get(s) or {}).values()), str(day.SHOWN.get(s, "")),
                         str((getattr(lp.module_of(s), "SCENES", {}).get(s) or {}).get("set", ""))]) for s in lp.all_shots()}
    assert not {s: t for s, t in said.items() if SWAY.search(t)}
    queue = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["3d"]["blender"]["first"]
    assert not [s for s in (*queue, *hybrid.OPEN_SCENES) if s in GONE or SWAY.search(s)]


def test_their_clips_from_drive_never_reach_a_video():
    man = {at: {f"{s}_{c}": {"shot": s, "file": f"{s}_{c}.mp4", "color": c, "kind": "scene"} for s in (*GONE, *day.SHOTS) for c in lp.COLORS}
           for at in ("clips", "twin")}
    for twin in (False, True):
        got = lp.daily_clips(man, twin)
        assert got and not [k for k, v in got.items() if v["shot"] in GONE]


def test_no_trial_script_asks_for_them():
    for p in (ROOT / "agents" / "scripts").glob("*.json"):
        for sc in json.loads(p.read_text(encoding="utf-8")).get("scripts") or []:
            act = sc.get("act3d")
            assert not act or act in day.OPENING, (p.name, sc["id"], act)
