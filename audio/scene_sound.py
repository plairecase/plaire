"""Звук сцен с физикой в роликах дня (render3d/sea_scenes.py): каждый удар — из той же симуляции, что и картинка.

Чехлы падают волной — стук кожи на каждом касании, с его силой и местом в кадре; чехол скользит по камню — шорох,
который стихает вместе с ним. Файл собирается при запуске под кусок клипа, попавший в ролик; готовых звуков нет,
поэтому они и не повторяются. Только numpy.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audio import physics

KIND = "scene"
GAIN = {"sc_sea_domino": -5.0, "sc_sea_slide": -10.0}     # стук слышно поверх музыки, шорох — фоном (замер 22.12)


def track(shot: str, start: float, dur: float, seed: int = 3) -> np.ndarray | None:
    """Звук куска клипа shot с секунды start длиной dur: стерео, пик ≈ 1. None — у этой сцены своего звука нет."""
    from render3d import sea_scenes as sea
    if shot not in sea.SHOTS:
        return None
    mv = sea.motion(shot)
    rng = np.random.default_rng(seed)
    total = sea.SHOTS[shot][1] / 30
    buf = np.zeros((int(total * physics.SR) + physics.SR, 2))
    hits = mv["hits"]
    for k, (at, force, pan) in enumerate(hits):
        u = k / max(len(hits) - 1, 1)
        g = 0.55 + 0.45 * float(force) ** 0.5
        physics._add(buf, physics.tap(rng, 0.92 + 0.22 * u, 0.9 + 0.3 * float(force)), float(at) - 0.001, g, float(pan))
    if len(hits):
        buf = physics._room(buf, rng)
    else:                                                    # бросок: шорох по скорости чехла
        v = np.linalg.norm(np.diff(mv["front"][1:], axis=0), axis=1)
        s = physics.scrape(v / v.max(), total)
        buf[:len(s)] += s
    a = int(round(start * physics.SR))
    x = buf[a:a + int(round(dur * physics.SR))].copy()
    if len(x) < 0.1 * physics.SR or np.abs(x).max() < 1e-3:
        return None
    f = int(0.03 * physics.SR)
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    x[:48] *= np.linspace(0, 1, 48)[:, None]
    return 0.89 * x / np.abs(x).max()


def add(cues: list[dict], clips: list[dict], segments: list, fps: int, sfx_dir: Path, tag: str = "",
        log=print) -> list[str]:
    """Звук сцены — на её бит. → имена собранных файлов (для библиотеки звуков, вид «scene»)."""
    names = []
    for k, (sg, cl) in enumerate(zip(segments, clips)):
        shot = str(cl.get("lib3d") or "").rsplit("_", 1)[0]
        if not shot.startswith("sc_sea_"):
            continue
        dur = cl["durationInFrames"] / fps
        try:
            x = track(shot, float(sg.src_start), dur)
        except (OSError, KeyError) as e:                    # нет движения сцены — бит без своего звука
            log(f"  звук сцены {shot}: нет движения ({type(e).__name__})")
            continue
        if x is None:
            continue
        name = f"scene_{tag or 'v'}_{k}.wav"
        Path(sfx_dir).mkdir(parents=True, exist_ok=True)
        physics.write(x, Path(sfx_dir) / name)
        cues.append({"t": round(cl["from"] / fps, 3), "kind": KIND, "gain_db": GAIN.get(shot, -8.0), "force": True, "file": name,
                     "len": round(dur, 3)})
        log(f"  звук сцены {shot}: из симуляции, {dur:.2f} с")
        names.append(name)
    return names
