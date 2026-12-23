"""Звук 3D-сцен (render3d/sea_scenes.py, motion_scenes.py, hero_scenes.py, day_scenes.py): каждый удар — из того же движения, что и картинка.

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
        "sc_sea_slide": -10.0,                                                                # касание и шорох — фоном
        "sc_mx_lake": -4.0, "sc_mx_drop": -5.0, "sc_mx_hall": -4.0, "sc_mx_arena": -4.0, "sc_mx_ball": -4.0, "sc_mx_pool": -4.0}
OVER = {"sc_mo_air": -6.0, "sc_mx_drop": -3.0, "sc_mx_arena": -3.0, "sc_mx_ball": -3.0, "sc_mx_pool": -3.0}   # дБ к удару музыки рядом;
OVER_ALL = -1.0                                               # остальные — столько: главный удар стоит на бите, и трек его глушил (22.12)


def _move(shot: str) -> tuple[np.ndarray, np.ndarray | None, float] | None:
    """Движение сцены: удары (секунда, сила 0…1, панорама, тон), скорость скольжения 0…1 по кадрам (или None) и длина
    клипа, с. Нечему звучать — None."""
    from render3d import day_scenes as day, hero_scenes as hero, motion_scenes as mo, sea_scenes as sea
    if shot == "sc_mx_ball":                                 # шар ткнулся в створку, створка легла
        return ((day.HIT[shot] + day.touch(), 0.17, -0.3, 0.60), (day.HIT[shot], 0.95, 0.0, 0.86)), None, day.SHOTS[shot][1] / 30
    if shot == "sc_mx_pool":                                 # створка легла; вода отвечает в _bed
        return ((day.HIT[shot], 0.95, 0.0, 0.86),), None, day.SHOTS[shot][1] / 30
    if shot in day.SHOTS:                                    # створка легла (щелчок магнита — отдельно, настоящий), камни упали
        steps = [(day.landing(k), 0.62 * 0.88 ** (k - 1), 0.4 * (-1) ** k, 0.52 - 0.025 * k) for k in range(1, 6)]
        return ((day.HIT[shot], 0.95, 0.0, 0.86), *steps), None, day.SHOTS[shot][1] / 30
    if shot in hero.SHOTS:
        return HERO[shot], None, hero.SHOTS[shot][1] / 30
    if shot in sea.SHOTS:
        mv = sea.motion(shot)
        v = None if len(mv["hits"]) else np.linalg.norm(np.diff(mv["front"][1:], axis=0), axis=1)
        return mv["hits"], None if v is None else v / v.max(), sea.SHOTS[shot][1] / 30
    hits = mo.hits(shot) if shot in mo.SHOTS else None
    return None if hits is None else (hits, mo.glide(shot), mo.SHOTS[shot][1] / 30)


# большие сцены гибридов: (секунда, сила, панорама, тон) — чехол раскрылся; кольца стены встали и он лёг; ступени встали одна за другой
HERO = {"sc_mx_lake": ((0.984, 1.0, 0.0, 1.06),),
        "sc_mx_drop": ((0.62, 0.16, -0.25, 0.50), (0.72, 0.18, 0.25, 0.46), (0.82, 0.20, 0.0, 0.42), (2.17, 0.85, 0.0, 0.80), (2.255, 0.40, 0.1, 0.66)),
        "sc_mx_hall": ((0.848, 1.0, 0.0, 1.06), *((0.958 + 0.055 * k, 0.24 * 0.92 ** k, 0.35 * (-1) ** k, 0.52 - 0.02 * k) for k in range(5)))}


def _speed(way, total: float, fps: int = 120) -> np.ndarray:
    """Скорость по времени, 0 … 1: way(секунда) → место (число или точка)."""
    x = np.array([np.atleast_1d(way(k / fps)) for k in range(int(total * fps) + 1)], float)
    v = np.linalg.norm(np.diff(x, axis=0), axis=1)
    return v / v.max()


def _rumble(v: np.ndarray, total: float, lo: float, hi: float, seed: int) -> np.ndarray:
    """Тяжёлое едет: низкий гул по скорости. Стерео, пик ≈ 1."""
    n = int(round(total * physics.SR))
    g = np.interp(np.linspace(0, len(v) - 1, n), np.arange(len(v)), v) ** 1.2
    x = np.stack([physics._band(np.random.default_rng(seed + c).standard_normal(n), lo, hi) * g for c in (0, 1)], 1)
    return x / np.abs(x).max()


def _plip(low: float, tau: float) -> np.ndarray:
    """Вода булькнула: чистый тон, который чуть поднимается и быстро гаснет. Моно, пик ≈ 1."""
    t = np.arange(int(8 * tau * physics.SR)) / physics.SR
    return np.sin(2 * np.pi * low * (t + 0.9 * t ** 2 / tau / 8)) * np.exp(-t / tau) * np.clip(t / 0.0015, 0, 1)


def _wet(total: float, hit: float, high, plips: tuple, seed: int) -> np.ndarray:
    """Тихая вода: плещет сама, после удара отвечает, пока по ней идёт круг. high(с после удара) → высота круга 0 … 1;
    plips — капли: (позже удара на, тон, громкость, панорама)."""
    at = np.arange(int(total * 120) + 1) / 120
    calm = 0.5 + 0.3 * np.sin(2 * np.pi * 0.43 * at) + 0.2 * np.sin(2 * np.pi * 0.71 * at + 1.0)
    out = 0.016 * _rumble(calm, total, 240, 1500, seed) + 0.09 * _rumble(np.array([high(c - hit) for c in at]), total, 200, 1100, seed + 2)
    for late, low, much, pan in plips:
        physics._add(out, _plip(low, 0.045), hit + late, much, pan)
    return out


def _bed(shot: str, total: float, seed: int) -> np.ndarray | None:
    """Всё, что движется без удара: вода отвечает кругами, кольца уходят в стену, поднимаются ступени, чехол режет воздух."""
    from render3d import day_scenes as day, hero_scenes as hero, water
    if shot == "sc_mx_ball":                                 # камень катится по камню: гул и шорох, ближе — громче
        hit = day.HIT[shot]
        far = lambda c: float(np.linalg.norm(day.ball_at(c - hit)[0] - day.ball_camera(c)[0]))                                # noqa: E731
        v = _speed(lambda c: day.ball_path(c - hit), total)
        v = v * np.interp(np.arange(len(v)) / 120, np.arange(0, total, 0.1), [(42.0 / far(c)) ** 1.5 for c in np.arange(0, total, 0.1)])
        flap = np.clip(_speed(lambda c: day.ball_flap(min(c - hit, 0.0)), total), 0, 1)
        return 0.22 * _rumble(v / v.max(), total, 70, 480, seed) + 0.12 * physics.scrape((v / v.max())[::4], total, seed + 2) + 0.08 * physics.air(flap, total, seed + 4)
    if shot == "sc_mx_pool":                                 # тихо плещет; от щелчка вода отвечает дважды, как и круги в кадре
        hit = day.HIT[shot]
        flap = np.clip(_speed(lambda c: day.pool_case(min(c, hit))["flap"], total), 0, 1)
        out = _wet(total, hit, lambda t: max(h for _, h in day.rings(t)) / day.RING[3], ((0.07, 560.0, 0.20, -0.2), (0.49, 720.0, 0.10, 0.25)), seed)
        return physics._room(out + 0.08 * physics.air(flap, total, seed + 4), np.random.default_rng(seed + 6))
    if shot in day.SHOTS:                                    # пол поднимается ступенями — низкий гул; створка гонит воздух
        rise = np.sum([_speed(lambda c, k=k: day.level(k, min(c, day.HIT[shot])), total) * k for k in range(1, 6)], axis=0)
        flap = np.clip(_speed(lambda c: day.arena(min(c, day.HIT[shot]))["flap"], total), 0, 1)
        return 0.24 * _rumble(rise / rise.max(), total, 50, 320, seed) + 0.10 * physics.air(flap, total, seed + 4)
    if shot not in hero.SHOTS:
        return None
    fly = physics.air(_speed(lambda c: hero.MOVES[shot](c)["at"] - hero.CAMERA[shot](c)[0], total), total, seed)
    if shot == "sc_mx_lake":                                 # раскрылся — вода отвечает дважды: от каждой половины свой круг
        out = _wet(total, hero.HIT[shot], lambda t: water.circle(t, hero.WAVE)[1] / hero.WAVE[3], ((0.06, 520.0, 0.24, -0.35), (0.20, 660.0, 0.18, 0.35)), seed)
        return physics._room(out, np.random.default_rng(seed + 6)) + 0.055 * fly
    if shot == "sc_mx_drop":
        v = np.max([_speed(lambda c, k=k: hero.crit(c - 0.12 - 0.09 * k, 0.17), total) for k in range(3)], axis=0)
        return 0.20 * _rumble(v, total, 55, 340, seed) + 0.10 * physics.scrape(v[::4], total, seed + 2) + 0.085 * fly
    v = np.sum([_speed(lambda c, k=k: hero.row(k, c), total) * k for k in range(1, hero.ROWS["n"] + 1)], axis=0)       # камень поднимается
    return 0.30 * _rumble(v / v.max(), total, 50, 340, seed) + 0.05 * fly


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
    bed = _bed(shot, total, seed)
    if bed is not None:
        buf[:len(bed)] += bed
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
    from render3d import day_scenes as day, hero_scenes as hero, motion_scenes as mo
    got = _move(shot)
    hits = got[0] if got else ()
    inside = [h for h in hits if start + 0.02 <= h[0] <= start + dur - 0.06]
    if not inside:
        return None
    want = ((mo.SCENES | hero.SCENES | day.SCENES).get(shot) or {}).get("accent")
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
        if not shot.startswith(("sc_sea_", "sc_mo_", "sc_mx_")):
            continue
        after = lambda i: clips[i].get("act") and i > 0 and clips[i - 1].get("act") and clips[i - 1]["lib3d"] == clips[i]["lib3d"]      # noqa: E731
        if after(k):                                        # второй бит той же сцены: её звук уже стоит одним файлом
            continue
        dur = cl["durationInFrames"] / fps
        if k + 1 < len(clips) and after(k + 1):
            dur += clips[k + 1]["durationInFrames"] / fps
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
