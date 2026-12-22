"""Звук сцен с физикой: удары на своих кадрах, длина — ровно бит, соседним звукам не мешает."""
import random
from types import SimpleNamespace

import numpy as np

from audio import mix, physics, scene_sound
from planner import block2
from render3d import motion_scenes as mo, sea_scenes as sea


def _seg(start):
    return SimpleNamespace(src_start=start, name="lib3d/x.mp4")


def test_every_hit_is_on_its_frame():
    hits = sea.motion("sc_sea_domino")["hits"]
    assert len(hits) == 11 and (np.diff(hits[:, 0]) > 0.05).all()
    x = scene_sound.track("sc_sea_domino", 0.2, 1.6)
    assert abs(len(x) / physics.SR - 1.6) < 0.001 and 0.85 < np.abs(x).max() <= 0.9
    e = np.abs(physics._band(x.mean(1), 500, 5000))
    for at in hits[(hits[:, 0] > 0.25) & (hits[:, 0] < 1.75), 0] - 0.2:
        i = int(at * physics.SR)
        assert e[i:i + 480].max() > 4 * e[max(i - 960, 0):i - 200].mean()                # удар слышен на своём месте


def test_slide_fades_with_the_motion():
    x = scene_sound.track("sc_sea_slide", 0.0, 2.4)
    r = lambda a, b: np.sqrt((x[int(a * physics.SR):int(b * physics.SR)] ** 2).mean())   # noqa: E731
    assert r(0.05, 0.3) > 3 * r(0.7, 0.9) and r(1.6, 2.3) < 0.02 * r(0.05, 0.3)          # остановился — тихо


def test_motion_scenes_sound_like_their_own_motion():
    for shot in mo.SHOTS:
        x = scene_sound.track(shot, 0.0, 2.4)
        h = mo.hits(shot)
        assert (x is None) == (h is None) and (h is None or shot in scene_sound.GAIN)
        if x is None:
            continue
        e = np.abs(physics._band(x.mean(1), 250, 5000))
        at = float(h[np.abs(h[:, 0] - mo.SCENES[shot]["accent"]).argmin(), 0])                # главный удар
        i = int(at * physics.SR)
        assert e[i:i + 960].max() > 2.5 * e[max(i - 2400, 0):i - 200].mean(), shot
    x = scene_sound.track("sc_mo_slide", 0.0, 2.4)
    r = lambda a, b: np.sqrt((x[int(a * physics.SR):int(b * physics.SR)] ** 2).mean())        # noqa: E731
    assert r(0.35, 0.6) > 5 * r(2.0, 2.3)                                                     # шорох стихает вместе с чехлом


def test_only_physics_scenes_get_it(tmp_path):
    clips = [{"from": 0, "durationInFrames": 45}, {"from": 45, "durationInFrames": 48, "lib3d": "sc_sea_domino_black"},
             {"from": 93, "durationInFrames": 40, "lib3d": "sc_ring_float_black"}]
    cues = [{"t": 1.4, "kind": "whoosh", "force": True, "cut": 1, "gain_db": -9},      # склейка в сцену: звучит сцена
            {"t": 3.1, "kind": "whoosh", "force": True, "cut": 2, "gain_db": -9}, {"t": 1.8, "kind": "magnet"}]
    got = scene_sound.add(cues, clips, [_seg(0.1), _seg(0.3), _seg(0.2)], 30, tmp_path, tag="01", log=lambda m: None)
    assert got == ["scene_01_1.wav"] and (tmp_path / got[0]).exists()
    c = cues[-1]
    assert c["t"] == 1.5 and c["len"] == 1.6 and c["kind"] == "scene"
    kept = block2.events_only(cues, 5)
    assert [(x["kind"], x["t"]) for x in sorted(kept, key=lambda x: x["t"])] == [
        ("scene", 1.5), ("magnet", 1.8), ("whoosh", 3.1)]
    out = mix.pick({"whoosh": ["whoosh a.wav"], "magnet": ["real_magnet_click.wav"]}, kept, random.Random(1), duration=8)
    assert [x["kind"] for x in out] == ["scene", "magnet", "whoosh"]                     # магнит рядом не вытеснил
    assert out[0]["file"] == "scene_01_1.wav" and mix.chain(out[0], tmp_path) == (1500, "atrim=0:1.600")
