"""Сухая сборка: всё, что make_videos.produce делает между планом и рендером, — на каждом виде концовки ролика дня.

24.12: подгонка тона падала на прежнем пролёте (у него нет поля pre), а очередь пролёта была бы 1 января: ошибка ждала бы
своего дня, и день остался бы без ролика. Владелец: «Я БОЛЬШЕ НЕ ХОЧУ ВИДЕТЬ ГЛУПЫЕ ОШИБКИ!» — новый вид перехода или
сцены проходит здесь весь путь сразу, а не в свой день."""
import json
import random
from pathlib import Path

import pytest

from audio import live_click, mix, scene_sound, sfx_plan
from planner import block2, hybrid, lines, motion, proof, tr3d
from qc import vision_check
from render3d import day_scenes as day, leather, transitions as tr
from scripts import make_videos as mv
from tests.test_hybrid import _lib
from tests.test_story import LIB, WHOLE, build, studio, take
from tests.test_story_act import OPENED, SCENE, build as build_act

BRAND = json.loads((Path(__file__).resolve().parent.parent / "brand.json").read_text(encoding="utf-8"))
SFX = {"whoosh": [f"whoosh {i}.wav" for i in range(5)], "click": ["click.wav"], "magnet": ["_magnet_real.wav"], "pop": ["pop.wav"],
       "shutter": ["shutter.wav"], "scene": [], "hit": ["hit.wav"], "rise": ["rise.wav"]}


def _clip(kind, color="black"):
    return {"shot": kind, "file": f"{kind}_{color}_v3.webm", "color": color, "frames": tr.SHOTS[kind][1], "fps": 30, "kind": "alpha",
            "alpha": True, "cut": tr.CUT[kind], "world": tr.WORLD[kind], "dir": -1}


def _with(kind):
    """Ролик, который кончается студией за 3D-переходом kind; для tr3d.FLY в библиотеке есть только прежний клип пролёта."""
    p = build([take("a", WHOLE), studio()], past=[[], []])
    lib = {**LIB, **_lib("black"), **({} if kind == tr3d.FLY else {f"{kind}_black": _clip(kind)})}
    skip = [] if kind in (tr3d.FLY, tr3d.PASS) else [tr3d.FLY]
    hybrid.apply(p, lib, BRAND, tr3d={"past": [], "rest_after": 3, "skip": skip})
    assert [s.get("kind") or tr3d.FLY for s in p.props.get("sweeps") or []] == [kind]
    return p


def _steps(p, tmp, monkeypatch):
    """Шаги produce по порядку. Клипов на диске нет: подгонка тона доходит до чтения файла и оставляет клип как есть."""
    fps, log, bad = p.props["fps"], [], []
    for k, c in enumerate(p.props["clips"]):
        c["src"] = f"clips/c{k}.mp4"                                             # имя после нарезки
    monkeypatch.setattr(leather, "adapt_turn", lambda a, b, names, cut, inside: 0 < cut < 90 and None)
    monkeypatch.setattr(leather, "adapt", lambda *a, **k: None)
    motion.camera(p.props["clips"], [{"start": (0.3, 0.1), "end": (0.2, 0.0)} for _ in p.props["clips"]], fps, random.Random(2))
    live_click.place(p.sfx, p.props, p.segments, fps, lambda n: tmp / n, lambda i: None, log=log.append)
    if mv.told(p):
        lines.assign(p.props, p.segments, p.sfx, 120.0)
        p.text_motion = lines.presets(p.props)
    scene_sound.add(p.sfx, p.props["clips"], p.segments, fps, tmp, tag="t", log=log.append)
    scene_sound.sweeps(p.sfx, p.props.get("sweeps"), fps, tmp, tag="t", log=log.append)
    p.sfx = block2.events_only(sfx_plan.transitions(p.props, sfx_plan.enrich(p.props, p.sfx, fps), fps), 5)
    p.sfx = mix.pick(SFX, p.sfx, random.Random(1), duration=p.props["durationInFrames"] / fps, recent=set())
    leather.montage(p.props, p.segments, tmp, p.color, log=log.append)
    motion.qc(p.props, fps, 0.5, p.text_motion, [])
    bad += mv.text_timeline(p.props, gaps=False)
    vision_check.beat_frames(p.props["clips"], busy=tr3d.busy(p.props))
    mv.shot_notes(p), mv.moves_place(p), proof._covered(p.props, fps)
    return bad, log


def _heard(p, at, near=0.5):
    return [c for c in p.sfx if c["kind"] in ("whoosh", "scene") and abs(c["t"] - at) <= near]


@pytest.mark.parametrize("kind", [tr3d.FLY, *tr.SHOTS])
def test_every_kind_of_transition_goes_all_the_way(kind, tmp_path, monkeypatch):
    p = _with(kind)
    bad, _ = _steps(p, tmp_path, monkeypatch)
    assert not bad
    assert _heard(p, p.props["sweeps"][0]["at"] / p.props["fps"])                # переход слышно


@pytest.mark.parametrize("shot", [s for s, v in day.SHOTS.items() if v[1] == day.LONG])
def test_every_3d_middle_goes_all_the_way(shot, tmp_path, monkeypatch):
    n, cid = day.SHOTS[shot][1], f"{shot}_black"
    sc = {**SCENE, "shot": shot, "file": f"{cid}_v3.mp4", "matte": f"{cid}_v3_matte.mkv", "frames": n, "accent": day.HIT[shot], "shut": day.HIT[shot]}
    p = build_act([take("a", OPENED), studio()], scene=sc)
    bad, _ = _steps(p, tmp_path, monkeypatch)
    assert not bad and any(c["kind"] == "magnet" for c in p.sfx)                 # чехол закрылся — щелчок
