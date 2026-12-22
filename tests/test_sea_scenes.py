"""Сцены у моря с физикой (MuJoCo): движение запечено, чехол виден с первого кадра, место под надпись свободно."""
import re

import numpy as np
import pytest

from render3d import domino, library_plan as lp, sea_scenes as ss
from render3d.blender_scenes import TEXT_ZONE


def _verts(shot, f):
    """Углы всех чехлов в кадре f, см."""
    mv = ss.motion(shot)
    h = np.array([float(v) * 100 for v in domino._hull().split()]).reshape(-1, 3)
    return np.array([[p + ss._axis(q, v) for v in h] for p, q in zip(mv["pos"][f], mv["quat"][f])])


def _screen(shot, f):
    """Те же углы на экране: доли ширины и высоты кадра (0,0 — левый верх)."""
    P, T, _ = ss.camera(shot, ss.motion(shot))
    d = T[f] - P[f]
    d = d / np.linalg.norm(d)
    right = np.cross(d, (0, 0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, d)
    v = _verts(shot, f) - P[f]
    z = v @ d
    half = 36.0 / 2 / 40
    return 0.5 + (v @ right) / z / (2 * half * 1080 / 1920), 0.5 - (v @ up) / z / (2 * half)


@pytest.mark.parametrize("shot", list(ss.SHOTS))
def test_motion_is_real_and_complete(shot):
    mv, n = ss.motion(shot), ss.SHOTS[shot][1]
    assert len(mv["pos"]) == len(mv["quat"]) == len(mv["front"]) == n + 2
    low = min(_verts(shot, f)[..., 2].min() for f in range(0, n + 2, 5))
    assert low > -0.12                                             # чехлы не проваливаются в камень
    assert np.allclose(np.linalg.norm(mv["quat"], axis=-1), 1, atol=1e-3)


def test_domino_everyone_falls_and_text_place_is_free():
    n = ss.SHOTS["sc_sea_domino"][1]
    first, last = _verts("sc_sea_domino", 1), _verts("sc_sea_domino", n)
    assert (first[..., 2].max(1) > 7).all() and (last[..., 2].max(1) < 6.5).all()      # стояли — легли волной
    for f in range(1, n + 1, 6):
        x, y = _screen("sc_sea_domino", f)
        assert y.min() > TEXT_ZONE[1] and y.max() < 0.98 and x.min() > 0.02            # ниже надписи и целиком в кадре


def test_slide_is_seen_from_the_first_frame_and_stops_facing_the_viewer():
    n = ss.SHOTS["sc_sea_slide"][1]
    x, _ = _screen("sc_sea_slide", 1)
    assert x.min() < 0.86                                          # уже въезжает, а не пустой камень
    for f in range(1, n + 1, 6):
        assert _screen("sc_sea_slide", f)[1].min() > TEXT_ZONE[1]
    x, y = _screen("sc_sea_slide", n)
    assert x.min() > 0.08 and x.max() < 0.92 and y.max() < 0.95 and x.max() - x.min() < 0.7
    q = ss.motion("sc_sea_slide")["quat"][n, 0]
    assert ss._axis(q, (0, -1, 0))[2] > 0.99 and ss._axis(q, (0, 0, 1))[1] > 0.97      # логотип вверх, буквы к зрителю


def test_scenes_are_in_the_library():
    for shot in ss.SHOTS:
        assert shot in lp.all_shots() and lp.module_of(shot) is ss and lp.shot_kind(shot) == "scene"
        assert lp.open_max(shot) == 0 and re.fullmatch(r"[0-9a-f]{10}", lp.script_hash(shot))
    assert len({lp.script_hash(s) for s in ss.SHOTS}) == len(ss.SHOTS)
    assert set(ss.SHOTS) == set(ss.SCENES) == set(ss.CAMS) == set(ss.SLOW)
    for field in ("camera", "action"):
        assert len({v[field] for v in ss.SCENES.values()}) == len(ss.SCENES)


def test_key_follows_the_look_but_not_the_film_camera():
    key = ss.source_key("sc_sea_slide")
    assert "def stone" in key and "def build" in key and "CAM = [" not in key and "def bake" not in key
