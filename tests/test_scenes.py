"""10 сцен Plaire (владелец 18.12: «Давай сделаем еще 10 3д сцен которые подходят для стиля Plaire. Сделай каждую
уникальным»): уникальность, палитра бренда, ключи рендера, выбор в гибриде по очереди давно не бывших."""
import json
from pathlib import Path

from planner import hybrid
from planner.script_video import lib3d_segment
from render3d import blender_library as bl
from render3d import blender_pack as pack
from render3d import blender_scenes as scenes
from render3d import library_plan as lp
from tests.test_hybrid import BRAND, _lib, _plan

ROOT = Path(__file__).resolve().parent.parent


def test_ten_scenes_each_unique():
    assert len(scenes.SHOTS) == 10 and set(scenes.SHOTS) == set(scenes.SCENES)
    assert not set(scenes.SHOTS) & (set(bl.SHOTS) | set(pack.SHOTS))       # имена клипов не пересекаются
    for field in ("set", "light", "camera", "action"):
        vals = [scenes.SCENES[s][field] for s in scenes.SHOTS]
        assert len(set(vals)) == 10, f"{field}: {vals}"
    descs = [d for d, _, _ in scenes.SHOTS.values()]
    assert len(set(descs)) == 10
    for s, (desc, frames, kind) in scenes.SHOTS.items():
        assert s.startswith("sc_") and desc and 60 <= frames <= 120 and kind == "scene"
        assert lp.shot_kind(s) == "scene"


def test_scene_palette_is_brand_and_case_stands_out():
    palette = {v.upper() for v in json.loads((ROOT / "brand.json").read_text())["palette"].values()}
    for s in scenes.SHOTS:
        for col in ("cognac", "black"):
            assert scenes.field_of(s, col).upper() in palette
        # коньячный чехол не на тоне того же цвета (тан, коньяк) — чехол не сливается с декорацией
        assert scenes.SCENES[s]["tone"]["cognac"] not in ("tan", "cognac")
    # декорации не одного цвета: у каждого цвета чехла не меньше трёх тонов
    for col in ("cognac", "black"):
        assert len({scenes.SCENES[s]["tone"][col] for s in scenes.SHOTS}) >= 3


def test_scene_keys_do_not_rerender_old_clips():
    # правка сцен не перерисовывает студийные планы и пакет: их ключи не зависят от blender_scenes.py
    assert lp.script_hash("turntable") == lp.script_hash()
    assert lp.script_hash("sc_ring_float") not in (lp.script_hash(), lp.script_hash("cut_float"))
    assert lp.open_max("sc_table_open") == 112 and lp.open_max("sc_ring_float") == 0
    a = scenes.open_angles("sc_table_open", 90)
    assert a[0] == 0.0 and all(y >= x - 1e-9 for x, y in zip(a, a[1:]))


def test_ink_by_text_zone():
    import numpy as np
    light = np.full((192, 108, 3), 230, np.uint8)
    dark = np.full((192, 108, 3), (23, 54, 125), np.uint8)               # коньячный фон (BGR)
    assert scenes.ink_of([light]) == "#121212"
    assert scenes.ink_of([dark, dark, light]) == "#F5F4F0"


def _scene_lib(color="cognac", shots=None, frames=75, ink="#121212"):
    lib = _lib(color)
    for s in shots or scenes.SHOTS:
        lib[f"{s}_{color}"] = {"file": f"{s}_{color}.mp4", "frames": frames, "fps": 30, "kind": "scene",
                               "shot": s, "ink": ink, "desc": scenes.SHOTS[s][0],
                               **({"end_at": scenes.SCENES[s]["end_at"]} if scenes.SCENES[s]["end_at"] else {})}
    return lib


def test_scene_insert_replaces_middle_beat_without_flashes():
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]
    p = _plan(texts)
    notes = hybrid.apply(p, _scene_lib(), BRAND)
    sc = [c for c in p.props["clips"] if str(c.get("lib3d", "")).startswith("sc_")]
    assert len(sc) == 1 and p.hybrid_mid == ["scene"]
    i = p.props["clips"].index(sc[0])
    assert 0 < i < len(texts) - 1                                         # хук и финал — не сцена
    assert p.segments[i].name.startswith("lib3d/sc_")
    assert p.props["flashes"] == []                                       # вспышки — только у тёмного кино
    assert p.props["screens"][i]["color"] == "ink" and p.props["screens"][i]["text"] == texts[i]
    assert p.hybrid["scenes"] == [sc[0]["lib3d"]] and not p.hybrid["dark"]
    assert any("сцена Plaire" in n for n in notes)


def test_scene_light_ink_on_dark_decor():
    p = _plan(["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."], color="black")
    hybrid.apply(p, _scene_lib("black", ink="#F5F4F0"), BRAND)
    i = next(k for k, c in enumerate(p.props["clips"]) if str(c.get("lib3d", "")).startswith("sc_"))
    assert p.props["screens"][i]["color"] == "white"


def test_scenes_rotate_least_recent_first():
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]
    seen, recent = [], {}
    for day in range(10):
        p = _plan(texts)
        hybrid.apply(p, _scene_lib(), BRAND, recent_scenes=recent)
        shot = next(c["lib3d"] for c in p.props["clips"] if str(c.get("lib3d", "")).startswith("sc_")).rsplit("_", 1)[0]
        seen.append(shot)
        recent[shot] = day
    assert sorted(seen) == sorted(scenes.SHOTS)                           # 10 дней — 10 разных сцен


def test_scene_alternates_with_other_techniques():
    # вчера была сцена → сегодня другой приём; вчера другой приём → сегодня сцена
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]
    p = _plan(texts)
    hybrid.apply(p, _scene_lib(), BRAND, avoid_mid={"scene"})
    assert p.hybrid_mid and p.hybrid_mid[0] != "scene"
    p = _plan(texts)
    hybrid.apply(p, _scene_lib(), BRAND, avoid_mid={"dark"})
    assert p.hybrid_mid == ["scene"]


def test_scene_by_meaning_breaks_ties_only():
    lib = _scene_lib()
    cid, e = hybrid.scene_pick(lib, "cognac", 1.5, "Ultra-slim", "x1")
    assert e["shot"] == "sc_slot_slide"
    cid, e = hybrid.scene_pick(lib, "cognac", 1.5, "Opens with a magnet", "x1")
    assert e["shot"] == "sc_table_open"
    # давно не бывшая важнее смысла
    recent = {"sc_slot_slide": 5}
    cid, e = hybrid.scene_pick(lib, "cognac", 1.5, "Ultra-slim", "x1", recent)
    assert e["shot"] != "sc_slot_slide"
    # клип короче бита не берётся; нет клипов своего цвета — нет сцены
    assert hybrid.scene_pick(_scene_lib(frames=30), "cognac", 1.5, "", "x1") is None
    assert hybrid.scene_pick(_scene_lib("black"), "cognac", 1.5, "", "x1") is None


def test_scene_segment_ends_when_action_done():
    e = {"file": "sc_pebble_stack_cognac.mp4", "frames": 75, "fps": 30, "shot": "sc_pebble_stack", "end_at": 0.95}
    sg = lib3d_segment("sc_pebble_stack_cognac", e, 1.5, "cognac")
    assert abs(sg.src_start + sg.src_dur - 0.95 * 2.5) < 0.01              # чехол уже сел к концу бита
    e2 = {"file": "sc_arcade_orbit_cognac.mp4", "frames": 90, "fps": 30, "shot": "sc_arcade_orbit"}
    assert abs(lib3d_segment("sc_arcade_orbit_cognac", e2, 1.5, "cognac").src_start - 0.36) < 0.01


def test_editing_one_scene_rerenders_only_it():
    # владелец 18.12 правил одну сцену («с фонарём выглядит нелепо»): ключ сцены — общий код и своя функция
    keys = {s: scenes.source_key(s) for s in scenes.SHOTS}
    assert "bowl" in keys["sc_table_open"] and "bowl" not in keys["sc_ring_float"]
    assert "torus" in keys["sc_ring_float"] and "torus" not in keys["sc_table_open"]
    common = keys["sc_ring_float"].split("def _sc_ring_float")[0]
    assert "def build(" in common and "def _sc_" not in common             # общий код в ключе каждой сцены
    assert len({lp.script_hash(s) for s in scenes.SHOTS}) == 10
    assert set(scenes.BUILDERS) == set(scenes.SHOTS)
    src = (ROOT / "render3d" / "blender_scenes.py").read_text()
    assert "Emission Strength" not in src.split("def _sc_table_open")[1].split("\ndef ")[0]   # без фонаря-лампы


def test_scene_text_moves_to_clean_top_zone():
    # реальный план ставил надпись под чехлом (top 1100) — на сцене она легла бы на чехол: сверху, где мерили цвет
    texts = ["Bold one.", "Daily carry", "Goes anywhere", "In any pocket", "Get yours."]
    for lay, want in (("L3", 330), ("L1", 300)):
        p = _plan(texts)
        for s in p.props["screens"]:
            s["top"], s["layout"] = 1100, lay
        hybrid.apply(p, _scene_lib(), BRAND)
        i = next(k for k, c in enumerate(p.props["clips"]) if str(c.get("lib3d", "")).startswith("sc_"))
        assert p.props["screens"][i]["top"] == want
        assert scenes.TEXT_ZONE[0] * 1920 <= want <= scenes.TEXT_ZONE[1] * 1920


def test_scene_covers_a_repeated_take_not_the_only_one():
    # предпросмотр x19a 19.12: под сцену уходил единственный план коньяка (C), а дубль хука (A) повторялся
    from planner.templates import Segment
    texts = ["To: him", "An eco-leather case", "Arrives in a box", "Order by Dec 20", "€19 for the first 20", "plaire.eu"]
    p = _plan(texts)
    p.segments = [Segment(f, f"{f}.MOV", f"{f}#{k}", 1.0, 1.5, False, [0, 0, 1, 1])
                  for k, f in enumerate(["A", "B", "C", "A", "B", "A"])]
    hybrid.apply(p, _scene_lib(), BRAND)
    i = next(k for k, c in enumerate(p.props["clips"]) if str(c.get("lib3d", "")).startswith("sc_"))
    assert i == 3                                                         # повтор дубля хука, а не план C
