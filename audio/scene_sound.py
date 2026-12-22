"""Звук сцен в роликах дня (render3d/sea_scenes.py, motion_scenes.py): каждый удар — из того же движения, что и картинка.

Чехлы падают — стук кожи на каждом касании, с его силой и местом в кадре; чехол скользит по столу — шорох, который
стихает вместе с ним. Файл собирается при запуске под кусок клипа, попавший в ролик; готовых звуков нет,
поэтому они и не повторяются. Только numpy.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audio import physics

KIND = "scene"
GAIN = {"sc_sea_domino": -5.0, "sc_mo_domino": -5.0, "sc_mo_land": -4.0, "sc_mo_stack": -4.0,   # стук слышно поверх
        "sc_mo_slide": -4.0, "sc_mo_open": -4.0, "sc_mo_air": -8.0,                           # музыки (замер 22.12);
        "sc_sea_slide": -10.0}                                                                # касание и шорох — фоном


OVER = {"sc_mo_air": -6.0}                                    # дБ к удару музыки рядом; остальные — OVER_ALL: главный
OVER_ALL = -1.0                                               # удар стоит на бите музыки, и трек его глушил (22.12)


def _move(shot: str) -> tuple[np.ndarray, np.ndarray | None, float] | None:
    """Движение сцены: удары (секунда, сила 0…1, панорама, тон), скорость скольжения 0…1 по кадрам (или None) и длина
    клипа, с. Нечему звучать — None."""
    from render3d import motion_scenes as mo, sea_scenes as sea
    if shot in sea.SHOTS:
        mv = sea.motion(shot)
        v = None if len(mv["hits"]) else np.linalg.norm(np.diff(mv["front"][1:], axis=0), axis=1)
        return mv["hits"], None if v is None else v / v.max(), sea.SHOTS[shot][1] / 30
    hits = mo.hits(shot) if shot in mo.SHOTS else None
    return None if hits is None else (hits, mo.glide(shot), mo.SHOTS[shot][1] / 30)


def track(shot: str, start: float, dur: float, seed: int = 3) -> np.ndarray | None:
    """Звук куска клипа shot с секунды start длиной dur: стерео, пик ≈ 1. None — у этой сцены своего звука нет."""
    got = _move(shot)
    if got is None:
        return None
    hits, speed, total = got
    rng = np.random.default_rng(seed)
    buf = np.zeros((int(total * physics.SR) + physics.SR, 2))
    for k, (at, force, pan, *tone) in enumerate(hits):
        u = k / max(len(hits) - 1, 1)
        g = float(force) if tone else 0.55 + 0.45 * float(force) ** 0.5
        physics._add(buf, physics.tap(rng, float(tone[0]) if tone else 0.92 + 0.22 * u, 0.9 + 0.3 * float(force)),
                     float(at) - 0.001, g, float(pan))
    if len(hits):
        buf = physics._room(buf, rng)
    if speed is not None:                                    # скользит: шорох по скорости; рядом с ударом — фоном
        s = physics.scrape(speed, total)
        buf[:len(s)] += (0.22 if len(hits) else 1.0) * s
    a = int(round(start * physics.SR))
    x = buf[a:a + int(round(dur * physics.SR))].copy()
    if len(x) < 0.1 * physics.SR or np.abs(x).max() < 1e-3:
        return None
    f = int(0.03 * physics.SR)
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    x[:48] *= np.linspace(0, 1, 48)[:, None]
    return 0.89 * x / np.abs(x).max()


def main_hit(shot: str, start: float, dur: float) -> float | None:
    """Секунда главного удара от начала куска: удар, который монтаж ставит на бит (accent сцены), иначе — самый сильный
    из попавших в кусок. None — ударов в куске нет."""
    from render3d import motion_scenes as mo
    got = _move(shot)
    hits = got[0] if got else ()
    inside = [h for h in hits if start + 0.02 <= h[0] <= start + dur - 0.06]
    if not inside:
        return None
    want = (mo.SCENES.get(shot) or {}).get("accent")
    best = min(inside, key=lambda h: abs(h[0] - want)) if want else max(inside, key=lambda h: h[1])
    return round(float(best[0]) - start, 3)


# 3D-переходы (render3d/transitions): доля воздуха к ударам; громкость главного удара к удару музыки рядом, дБ
AIR = {"tr_hover": 1.0, "tr_slam": 0.10, "tr_cards": 0.10, "tr_doors": 0.09, "tr_open": 0.12}
SWEEP_OVER = {"tr_slam": 0.0, "tr_cards": -3.0, "tr_doors": -3.0, "tr_open": -4.0}
SWEEP_TAIL = 0.30                                              # с: отзвук после последнего кадра перехода


def sweep_track(shot: str, color: str, seed: int = 3) -> np.ndarray:
    """Звук перехода — из движения чехлов: удары кожи, шелест карт, воздух по скорости. Стерео, пик ≈ 0,9. Щелчок
    магнита в файл не входит: он отдельно, настоящий (audio/live_click)."""
    from render3d import transitions as tr
    snd, total = tr.sound(shot, color), tr.SHOTS[shot][1] / 30 + SWEEP_TAIL
    rng, buf = np.random.default_rng(seed), np.zeros((int(total * physics.SR), 2))
    for at, force, pan, tone in snd["taps"]:
        physics._add(buf, physics.tap(rng, float(tone), 0.9 + 0.3 * float(force)), float(at) - 0.001, float(force), float(pan))
    if snd["taps"]:
        buf = physics._room(buf, rng)
        buf /= np.abs(buf).max()
    v = np.concatenate([snd["air"], np.zeros(int(SWEEP_TAIL * 30))])
    x = buf + AIR[shot] * physics.air(v, total, seed)[:len(buf)]
    f = int(0.05 * physics.SR)
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    return 0.89 * x / np.abs(x).max()


def sweeps(cues: list[dict], specs: list[dict], fps: int, sfx_dir: Path, tag: str = "", log=print) -> list[str]:
    """Свой звук 3D-перехода и щелчок там, где в нём закрывается чехол. Вместе с «вжухом» — одно событие (t3d)."""
    from audio import live_click
    from render3d import transitions as tr
    names = []
    for k, s in enumerate(x for x in specs or [] if x.get("full")):
        shot, color = s["kind"], s["color"]
        snd, name = tr.sound(shot, color), f"sweep_{tag or 'v'}_{k}.wav"
        x = sweep_track(shot, color)
        Path(sfx_dir).mkdir(parents=True, exist_ok=True)
        physics.write(x, Path(sfx_dir) / name)
        t = (s["at"] - s["pre"]) / fps
        cue = {"t": round(max(t, 0.0), 3), "kind": KIND, "gain_db": -12.0, "force": True, "t3d": True, "file": name,
               "len": round(len(x) / physics.SR, 3)}
        if shot in SWEEP_OVER:                                # главный удар — вровень с ударом музыки
            cue |= {"accent": round(tr.CUT[shot] / 30 if shot != "tr_open" else snd["accent"], 3), "over": SWEEP_OVER[shot]}
        cues.append(cue)
        for at in snd["clicks"]:                              # владелец 22.12: щелчок — при каждом закрытии чехла
            cues.append({"t": round(t + at, 3), "kind": "magnet", "gain_db": live_click.GAIN, "force": True, "live": True,
                         "shut": True, "t3d": True})
        log(f"  звук 3D-перехода {shot}: из его движения, {cue['len']:.2f} с, ударов {len(snd['taps'])}, щелчков {len(snd['clicks'])}")
        names.append(name)
    return names


def add(cues: list[dict], clips: list[dict], segments: list, fps: int, sfx_dir: Path, tag: str = "",
        log=print) -> list[str]:
    """Звук сцены — на её бит. → имена собранных файлов (для библиотеки звуков, вид «scene»)."""
    names = []
    for k, (sg, cl) in enumerate(zip(segments, clips)):
        shot = str(cl.get("lib3d") or "").rsplit("_", 1)[0]
        if not shot.startswith(("sc_sea_", "sc_mo_")):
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
        at = main_hit(shot, float(sg.src_start), dur)
        if at is not None:                                    # громкость — от музыки в этот миг (audio/live_click)
            cues[-1] |= {"accent": at, "over": OVER.get(shot, OVER_ALL)}
        log(f"  звук сцены {shot}: из симуляции, {dur:.2f} с")
        names.append(name)
    return names
