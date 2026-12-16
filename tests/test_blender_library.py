"""3D-библиотека Blender: чистые функции (без bpy — он ставится только в workflow библиотеки)."""
import json

from render3d import blender_library as bl
from render3d import library_plan as lp


def test_open_angles_only_in_open_reveal():
    assert bl.open_angles("turntable", 75) == [0.0] * 75
    a = bl.open_angles("open_reveal", 90)
    assert len(a) == 90 and a[0] == 0.0 and a[10] == 0.0          # первые 25 % — закрыт
    assert abs(a[-1] - 115.0) < 1e-6 and max(a) <= 115.0
    assert all(y >= x - 1e-9 for x, y in zip(a, a[1:]))           # только открывается, без дёрганья


def test_next_tune_moves_towards_real_and_is_json():
    real, got = [45.0, 25.0, 35.0], [66.0, 15.0, 23.0]             # 3D светлее и бледнее
    t = bl.next_tune({}, real, got)
    assert t["value"] < 1.0 and t["sat"] > 1.0
    json.dumps(t)                                                    # без numpy-типов
    dark = bl.next_tune({}, [20.0, 0.5, 0.5], [35.0, 0.4, 0.6])     # чёрный: оттенок не трогаем
    assert "hue" not in dark and dark["value"] < 1.0


def test_clip_ids_and_keys():
    assert lp.clip_id("turntable", "black") == "turntable_black"
    assert lp.clip_id("two_colours", "cognac") == "two_colours"
    k1 = lp.model_key({"Name": "a.glb", "Size": 1, "ModTime": "x"})
    k2 = lp.model_key({"Name": "a.glb", "Size": 2, "ModTime": "x"})
    assert k1 != k2 and len(k1) == 10


def test_all_shots_have_desc_and_length():
    for sid, (desc, n) in bl.SHOTS.items():
        assert desc and 45 <= n <= 120, sid
