"""Сцены 3D motion: движение — из симуляции, чехол виден с первого кадра и в конце стоит лицом, верх — под надпись,
цвета — только с сайта, удар попадает в бит музыки."""
import re

import numpy as np
import pytest

from planner import hybrid, script_video as sv
from render3d import case_v3 as cv, library_plan as lp, motion_bake as mb, motion_scenes as mo
from render3d.blender_scenes import TEXT_ZONE

HULL = np.array([float(v) * 100 for v in mb._hull().split()]).reshape(-1, 3)
BAKED = [s for s in mo.SHOTS if mo.MOVES.get(s) == s]
SHUT = [s for s in mo.SHOTS if s != "sc_mo_open"]                   # где чехол закрыт весь клип


def _poses(shot):
    """Главный чехол и остальные: место нижнего ребра и поворот на каждый кадр (0 — до первого, N+1 — после последнего)."""
    if shot in mo.MOVES:
        mv = mo.motion(shot)
        pos, quat = mv["pos"], mv["quat"]
        return (pos[:, ::-1], quat[:, ::-1]) if shot == "sc_mo_stack" else (pos, quat)
    P, Q = [], []
    for t in mb.CLIP:
        if shot == "sc_mo_rise":
            at, (nod, lean, yaw) = mo._rise(t)
            q = mb.mul(mb.axis((1, 0, 0), nod), mb.mul(mb.axis((0, 1, 0), lean), mb.axis((0, 0, 1), yaw)))
            P.append([np.array(at) + mb.MID - mb.spin(q, mb.MID)])
            Q.append([q])
        else:
            a = [mo._table(t) + 60 * k for k in range(6)]
            P.append([(9.8 * np.sin(np.radians(x)), -9.8 * np.cos(np.radians(x)), 0.02) for x in a])
            Q.append([mb.axis((0, 0, 1), x) for x in a])
    return np.array(P), np.array(Q)


def _screen(shot, f, k=0):
    """Углы чехла k в кадре f на экране: доли ширины и высоты."""
    P, Q = _poses(shot)
    v = P[f, k] + mb.spin(np.broadcast_to(Q[f, k], (len(HULL), 4)), HULL)
    return np.array([mo.place(shot, x, (f - 1) / (mo.N - 1)) for x in v])


def _seen(shot, f):
    """Хоть один чехол в кадре — пусть краем или ребром к зрителю (оборот)."""
    for k in range(_poses(shot)[0].shape[1]):
        x, y = _screen(shot, f, k).T
        if min(x.max(), 1) - max(x.min(), 0) > 0.04 and min(y.max(), 1) - max(y.min(), 0) > 0.05:
            return True
    return False


@pytest.mark.parametrize("shot", SHUT)
def test_case_is_seen_in_every_frame_and_ends_facing_the_viewer(shot):
    P, Q = _poses(shot)
    assert len(P) == len(Q) == mo.N + 2 and np.allclose(np.linalg.norm(Q, axis=-1), 1, atol=1e-3)
    assert all(_seen(shot, f) for f in range(1, mo.N + 1, 2))                    # «чехол в каждом плане»
    end = round(mo.SCENES[shot]["end_at"] * mo.N)
    cam, _ = mo.camera(shot, mo.N)
    mid = P[end, 0] + mb.spin(Q[end, 0], mb.MID)
    to = (cam[end] - mid) / np.linalg.norm(cam[end] - mid)
    assert mb.spin(Q[end, 0], (0, -1, 0)) @ to > 0.5                             # лицевая сторона — к камере
    xy = _screen(shot, end)
    x, y = xy.T
    assert 0.02 < x.min() and x.max() < 0.98 and y.max() < 0.93                  # главный целиком в кадре
    assert 0.24 < x.max() - x.min() < 0.62                                       # крупно, но без сильного наезда
    assert y.min() > TEXT_ZONE[0] + 0.17                                         # верх кадра — под надпись
    corner = mb.spin(Q[end, 0], np.array([[-3.0, -0.5, 1.0], [3.0, -0.5, 1.0]])) + P[end, 0]   # слово PLAIRE — слева направо
    a, b = (mo.place(shot, c, (end - 1) / (mo.N - 1)) for c in corner)
    assert b[0] > a[0] + 0.15


@pytest.mark.parametrize("shot", [s for s in BAKED if s in SHUT])
def test_motion_is_the_simulation(shot):
    got, saved = mo.motion(shot), mb.MOTION / f"{shot}.npz"
    assert saved.exists() and got["pos"].shape[0] == mo.N + 2 and got["pos"].shape[2] == 3
    if shot != "sc_mo_air":                                                       # в воздухе стола нет
        for k in range(got["pos"].shape[1]):
            z = got["pos"][:, k, None] + mb.spin(got["quat"][:, k, None], HULL[None])
            assert z[..., 2].min() > -0.3                                        # не проваливается (в миг удара — мм)
    step = np.linalg.norm(np.diff(got["pos"], axis=0), axis=-1)
    calm = step[(got["pos"][1:, :, 2] < 100) & (got["pos"][:-1, :, 2] < 100)]
    assert calm.max() < 9.0                                                      # без скачков между кадрами
    h = mo.hits(shot)
    accent = mo.SCENES[shot]["accent"]
    assert np.abs(h[:, 0] - accent).min() < 0.04                                  # главный удар — там, где картинка


def test_cases_land_on_the_edge_rock_and_stand():
    mv = mo.motion("sc_mo_land")
    up = mb.spin(mv["quat"], (0, 0, 1))[..., 2]
    lean = np.degrees(np.arccos(np.clip(up, -1, 1)))
    for k, (_, to, yaw, at) in enumerate(mb.LAND):
        f = round(at * mo.FPS) + 1
        assert lean[f + 1:f + 24, k].max() > 15 and lean[-1, k] < 3.0             # качнулся и почти замер стоя
        mid = mv["pos"][-1, k] + mb.spin(mv["quat"][-1, k], mb.MID)
        assert np.allclose(mid[:2], to, atol=0.05)


def test_stack_ends_with_the_hero_on_top():
    P, Q = _poses("sc_mo_stack")
    z = (P[-1] + mb.spin(Q[-1], mb.MID))[:, 2]
    assert z.argmax() == 0 and np.allclose(np.sort(z), 0.5 + np.arange(len(z)), atol=0.25)
    assert (mb.spin(Q[-1], (0, -1, 0))[:, 2] > 0.99).all()


def _book(f, inside=False):
    """Точки настоящего чехла (case_v3) сцены с раскрытием в кадре f, см; стол — z = 0."""
    mv = mo.motion("sc_mo_open")
    p = cv.parts(float(mv["flap"][f]), None, 0.25, inside)
    v = p["foil" if inside else "shell"][0].reshape(-1, 3) / 10
    return mv["pos"][f, 0] + mb.spin(np.broadcast_to(mv["quat"][f, 0], (len(v), 4)), v)


def test_case_falls_on_its_spine_and_opens_by_itself():
    mv, on = mo.motion("sc_mo_open"), lambda v, f: np.array([mo.place("sc_mo_open", x + (0, 0, mo.OPEN_Z), (f - 1) / (mo.N - 1)) for x in v[::37]])
    flap, hit, down = mv["flap"], round(mb.OPEN_HIT * mo.FPS) + 1, round(mb.OPEN_AT * mo.FPS) + 1
    assert flap[:hit].max() < 0.05 and flap[down + 1] > 150 and flap.max() < 184      # до удара закрыт, потом раскрыт
    assert 155 < flap[-1] < 176 and np.ptp(flap[-12:]) < 2.0                        # лёг и не качается пружиной
    assert np.ptp(flap[down + 1:]) < 16
    low = np.array([_book(f)[:, 2].min() for f in range(1, mo.N + 1, 2)])
    assert low.min() > -0.05 and np.abs(low[-20:]).max() < 0.05                     # сквозь стол не проходит, в конце лежит
    lo, hi = on(_book(mo.N), mo.N).min(0), on(_book(mo.N), mo.N).max(0)
    assert lo[0] > 0.06 and hi[0] < 0.94 and lo[1] > TEXT_ZONE[0] + 0.17 and hi[1] < 0.86   # раскрытый — весь в кадре, верх под надпись
    for f in range(2, mo.N + 1, 3):                                                 # «чехол в каждом плане»
        xy = on(_book(f), f)
        assert min(xy[:, 1].max(), 1) - max(xy[:, 1].min(), 0) > 0.02
    foil = _book(mo.N, True)                                                        # упаковки внутри — к зрителю, крупно
    x = on(foil, mo.N)[:, 0]
    assert np.ptp(x) > 0.30 and mb.spin(mv["quat"][-1, 0], (0, -1, 0))[2] > 0.95
    h = mo.hits("sc_mo_open")
    assert np.allclose(h[[0, -1], 0], (mb.OPEN_HIT, mb.OPEN_AT), atol=0.01) and h[-1, 1] == h[:, 1].max()
    assert max(mo.open_angles("sc_mo_open", mo.N)) > 150


def test_colours_are_only_from_the_site():
    site = {mo.STONE, mo.CREAM, mo.SAND, mo.DUNE, mo.SAGE}
    assert {c for p in mo.PAL.values() for v in p.values() for c in v.values()} <= site
    for code in site:                                                             # спокойные, не яркие
        c = np.array([int(code[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        assert (c.max() - c.min()) / c.max() < 0.20


def test_scenes_are_in_the_library():
    for shot in mo.SHOTS:
        assert shot in lp.all_shots() and lp.module_of(shot) is mo and lp.shot_kind(shot) == "scene"
        assert (lp.open_max(shot) == 0) == (shot in SHUT) and (shot in SHUT) == (shot not in hybrid.OPEN_SCENES)
        assert re.fullmatch(r"[0-9a-f]{10}", lp.script_hash(shot))
    assert len({lp.script_hash(s) for s in mo.SHOTS}) == len(mo.SHOTS)
    for t in (mo.SCENES, mo.CAMS, mo.PAL, mo.SUN, mo.TONE, mo.BUILD):
        assert set(t) == set(mo.SHOTS)
    for field in ("camera", "action"):
        assert len({v[field] for v in mo.SCENES.values()}) >= len(mo.SCENES) - 2


def test_key_changes_only_with_its_own_scene(monkeypatch):
    before = {s: mo.source_key(s) for s in mo.SHOTS}
    assert "def sc_mo_land" in before["sc_mo_land"] and "def sc_mo_stack" not in before["sc_mo_land"]
    assert "def opening" in before["sc_mo_land"] and "def puck" not in before["sc_mo_land"]
    monkeypatch.setitem(mo.PAL["sc_mo_land"]["cognac"], "wall", mo.STONE)
    assert mo.source_key("sc_mo_land") != before["sc_mo_land"] and mo.source_key("sc_mo_air") == before["sc_mo_air"]


def test_the_hit_falls_on_the_beat():
    for bpm in (108, 120, 128):
        beat = 60 / bpm
        for shot, about in mo.SCENES.items():
            e = {"file": f"{shot}_cognac_v3.mp4", "frames": mo.N, "fps": 30, "shot": shot, "end_at": about["end_at"],
                 "accent": about["accent"]}
            sg = sv.lib3d_segment(f"{shot}_cognac", e, 4 * beat, "cognac", beat)          # перебивка — один такт
            assert -1e-6 <= sg.src_start and sg.src_start + 4 * beat <= mo.N / 30 + 0.01
            k = (about["accent"] - sg.src_start) / beat
            assert round(k) >= 1 and abs(k - round(k)) < 0.02, (shot, bpm)              # на бит и не на саму склейку
    plain = {"file": "x.mp4", "frames": 75, "fps": 30, "end_at": 0.9}
    assert sv.on_beat(plain, 0.4, 1.8, 0.5) == 0.4                                       # нет удара — как раньше
    assert sv.on_beat({**plain, "accent": 0.9}, 0.4, 1.8, 0.0) == 0.4                    # темп неизвестен — тоже
    assert sv.on_beat({**plain, "accent": 0.2}, 0.4, 1.8, 0.5) == 0.4                    # удар раньше первого бита
