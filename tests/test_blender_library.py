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
    assert t["value"] < 1.0 and t["sat"] > 1.0 and t["spec"] < 1.0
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


def test_lib3d_pick_and_segment():
    from planner.script_video import lib3d_pick, lib3d_segment
    lib = {"light_sweep_cognac": {"file": "light_sweep_cognac.mp4", "frames": 75, "fps": 30},
           "turntable_black": {"file": "turntable_black.mp4", "frames": 75, "fps": 30},
           "hero_push_black": {"file": "hero_push_black.mp4", "frames": 75, "fps": 30}}
    assert lib3d_pick(lib, "light_line", "cognac", 2.0, "x")[0] == "light_sweep_cognac"
    assert lib3d_pick(lib, "light_line", "black", 2.0, "x") is None            # нет клипа цвета
    assert lib3d_pick(lib, "light_line", "cognac", 2.6, "x") is None           # клип короче бита
    a = lib3d_pick(lib, "hero_reveal", "black", 2.0, "s1")
    assert a == lib3d_pick(lib, "hero_reveal", "black", 2.0, "s1")             # без случайности
    sg = lib3d_segment("turntable_black", lib["turntable_black"], 2.0, "black")
    assert sg.locked and sg.name == "lib3d/turntable_black.mp4" and sg.src_start + sg.src_dur <= 2.5 + 1e-6


def test_lib3d_pick_by_meaning():
    from planner.script_video import lib3d_pick, lib3d_segment
    e = {"frames": 75, "fps": 30}
    lib = {f"{s}_cognac": {**e, "shot": s, "file": f"{s}_cognac.mp4"}
           for s in ("turntable", "hero_push", "float_spin", "edge_reveal")}
    lib["open_reveal_cognac"] = {"frames": 90, "fps": 30, "shot": "open_reveal", "file": "open_reveal_cognac.mp4"}
    assert lib3d_pick(lib, "hero_reveal", "cognac", 2.0, "x", text="Ultra-slim, eco-leather")[0] == "edge_reveal_cognac"
    assert lib3d_pick(lib, "hero_reveal", "cognac", 2.0, "x", text="Hidden magnetic closure")[0] == "open_reveal_cognac"
    assert lib3d_pick(lib, "hero_reveal", "cognac", 2.0, "x", text="A condom case",
                      hint="чехол крупно, медленный поворот, открытие")[0] == "open_reveal_cognac"
    # надпись важнее подсказки; light_line смысл не трогает
    assert lib3d_pick(lib, "hero_reveal", "cognac", 2.0, "x", text="thin", hint="открытие")[0] == "edge_reveal_cognac"
    assert lib3d_pick(lib, "light_line", "cognac", 2.0, "x", text="slim") is None
    # открытие: бит кончается уже открытым чехлом (створка 25–80 % клипа)
    sg = lib3d_segment("open_reveal_cognac", lib["open_reveal_cognac"], 2.0, "cognac")
    assert sg.src_start + sg.src_dur >= 0.8 * 3.0 and sg.src_start + sg.src_dur <= 3.0


def test_pack_shots_keys_kinds_and_open():
    from render3d import blender_pack as pack
    assert not set(pack.SHOTS) & set(bl.SHOTS)                       # имена клипов не пересекаются
    for s, (desc, frames, kind) in pack.SHOTS.items():
        assert desc and 45 <= frames <= 120 and kind in ("alpha", "dark")
        assert lp.shot_kind(s) == kind
    assert lp.shot_kind("turntable") == "studio"
    # правка пакета не перерисовывает студийную библиотеку: у её планов ключ только от blender_library.py
    assert lp.script_hash("turntable") == lp.script_hash()
    assert lp.script_hash("cut_float") != lp.script_hash()
    assert lp.open_max("cut_float") == 0 and lp.open_max("cut_open") == 115
    a = pack.open_angles("dark_macro_open", 90)
    assert a[0] == 0.0 and all(y >= x - 1e-9 for x, y in zip(a, a[1:]))
    from render3d import blender_scenes as scenes, day_scenes as day, hero_scenes as hero, motion_scenes as mo, sea_scenes as sea, transitions as tr
    parts = [set(m.SHOTS) for m in (bl, pack, scenes, sea, mo, tr, hero, day)]
    assert set(lp.all_shots()) == set().union(*parts) and len(lp.all_shots()) == sum(map(len, parts))
