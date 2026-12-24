"""Владелец 24.12: «Убери 3д motion с водой. Не добавляй ее никогда». Запрет постоянный: ни сцены, ни кода воды в 3D нет,
а старый клип с водой с Диска в ролик не попадёт. Настоящая съёмка у фонтана и у моря — кадры владельца, их это не касается."""
import json
import re
from pathlib import Path

import pytest

from planner import hybrid
from render3d import day_scenes as day, hero_scenes as hero, hybrid_film as hf, library_plan as lp, motion_scenes as mo

ROOT = Path(__file__).resolve().parents[1]
WATER = re.compile(r"water|ocean|beach|lake|pool|\bsea|_sea_|wet\b|вод[аеоуы]|мор[еяюё]|озер|океан|пляж|пруд|бассейн", re.I)


def _texts(shot: str) -> str:
    mod = lp.module_of(shot)
    return " ".join([shot, str(lp.all_shots()[shot][0]), *map(str, (getattr(mod, "SCENES", {}).get(shot) or {}).values()),
                     *map(str, (getattr(mod, "SEE", {}).get(shot) or {}).values())])


def test_no_3d_scene_has_water():
    assert len(lp.all_shots()) > 40
    assert not [s for s in lp.all_shots() if WATER.search(_texts(s))]
    queue = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["3d"]["blender"]["first"]
    assert not [s for s in (*queue, *hybrid.OPEN_SCENES) if WATER.search(s)]


def test_nobody_can_draw_water():
    """Ни модуля, ни функции, ни материала воды: сцену с ней нельзя собрать даже случайно."""
    code = {p.name: p.read_text(encoding="utf-8") for p in [*(ROOT / "render3d").glob("*.py"), ROOT / "audio" / "scene_sound.py"]}
    assert not {"water.py", "sea_scenes.py"} & set(code)
    made = [f"{n}: {x}" for n, src in code.items() for x in re.findall(r"^def (\w*(?:water|sea|lake|pool|ripple|wet|plip)\w*)\(", src, re.M)]
    assert not [x for x in made if "season" not in x and "seam" not in x and "search" not in x]
    assert not [n for n, src in code.items() if "venice_sunset" in src or "import water" in src or "sea_scenes" in src]


def test_old_water_clips_from_drive_never_reach_a_video():
    """Клипы с водой ещё лежат на Диске. Сцены нет в коде — в ролик не попадёт ни один."""
    gone = ("sc_mx_lake", "sc_sea_domino", "sc_sea_slide", "sc_mx_doors", "sc_mx_two", "sc_mx_arena")
    man = {at: {f"{s}_{c}": {"shot": s, "file": f"{s}_{c}.mp4"} for s in (*gone, *day.SHOTS, *mo.SHOTS) for c in lp.COLORS} for at in ("clips", "twin")}
    for twin in (False, True):
        got = lp.daily_clips(man, twin)
        assert got and not [k for k, v in got.items() if v["shot"] in gone]
    assert not [k for k in lp.daily_clips({"twin": {f"{s}_cognac": {"file": "x.mp4"} for s in gone}}, True)]        # и без поля shot


def test_films_cannot_ask_for_it():
    assert not [s for m in hf.FILMS.values() for x in m.shots if x.three_d for s in [hf.scene(x)] if WATER.search(s)]
    assert not set(hero.SHOTS) & {"sc_mx_lake", "sc_mx_doors"} and all(hf._of(hf.scene(x)) for m in hf.FILMS.values() for x in m.shots if x.three_d)
    with pytest.raises(Exception):                                 # фильм с такой сценой не соберётся
        hf._of("sc_mx_lake").SHOTS["sc_mx_lake"]
