"""Звук 3D-сцен (render3d/motion_scenes.py, hero_scenes.py, day_scenes.py): каждый удар — из того же движения, что и картинка.

Чехлы падают — стук кожи на каждом касании, с его силой и местом в кадре; чехол скользит по столу — шорох, который
стихает вместе с ним. Файл собирается при запуске под кусок клипа, попавший в ролик; готовых звуков нет,
поэтому они и не повторяются. Только numpy.
"""
from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np

from audio import physics

KIND = "scene"
GAIN = {"sc_mo_domino": -5.0, "sc_mo_stack": -4.0,   # стук слышно поверх
        "sc_mo_slide": -4.0, "sc_mo_open": -4.0, "sc_mo_air": -8.0,                           # музыки (замер 22.12);
        "sc_mx_drop": -5.0, "sc_mx_hall": -4.0,
        **dict.fromkeys(("sc_st_spin", "sc_st_float", "sc_st_sun", "sc_st_lid", "sc_st_toss", "sc_st_push", "sc_st_pile"), -4.0), "sc_st_wave": -5.0, "sc_st_jump": -8.0,
        "sc_st_tip": -4.0, "sc_st_edge": -12.0}
OVER = {"sc_mo_air": -6.0, "sc_mx_drop": -3.0, "sc_st_jump": -6.0,                             # дБ к удару музыки рядом;
        **dict.fromkeys(("sc_st_spin", "sc_st_float", "sc_st_sun", "sc_st_lid"), -3.0)}
INVENTED_GAIN = -4.0                                          # сцены, которые придумала система (render3d/invent): стук слышно поверх музыки
OVER_ALL = -1.0                                               # остальные — столько: главный удар стоит на бите, и трек его глушил (22.12)


def _move(shot: str) -> tuple[np.ndarray, np.ndarray | None, float] | None:
    """Движение сцены: удары (секунда, сила 0…1, панорама, тон), скорость скольжения 0…1 по кадрам (или None) и длина
    клипа, с. Нечему звучать — None."""
    from render3d import day_scenes as day, hero_scenes as hero, motion_scenes as mo
    if shot in day.OPENING:                                  # створка легла (щелчок магнита — отдельно, настоящий) и то, что было до неё
        return ((day.CLICK, 0.95, 0.0, 0.86), *_before(shot)), None, day.SHOTS[shot][1] / 30
    if shot in day.SHOTS:
        got = {"sc_st_jump": ((0.10, 0.5, 0.0, 0.70),), "sc_st_edge": ()}.get(shot, day.hits(shot))    # оттолкнулся от бумаги; стоит
        return got, mo.glide("sc_mo_slide") if shot == "sc_st_push" else day.rubbed(shot), day.SHOTS[shot][1] / 30
    if shot in hero.SHOTS:
        return HERO[shot], None, hero.SHOTS[shot][1] / 30
    hits = mo.hits(shot) if shot in mo.SHOTS else None
    return None if hits is None else (hits, mo.glide(shot), mo.SHOTS[shot][1] / 30)


def _before(shot: str) -> tuple:
    """Чем чехол касается бумаги до щелчка (render3d/day_scenes): лёг после падения."""
    from render3d import day_scenes as day
    return ((day.CLICK + day.LANDS, 0.80, 0.0, 0.62),) if shot == "sc_st_float" else ()


# большие сцены гибридов: (секунда, сила, панорама, тон) — чехол раскрылся; кольца стены встали и он лёг; ступени встали одна за другой
HERO = {"sc_mx_drop": ((0.62, 0.16, -0.25, 0.50), (0.72, 0.18, 0.25, 0.46), (0.82, 0.20, 0.0, 0.42), (2.17, 0.85, 0.0, 0.80), (2.255, 0.40, 0.1, 0.66)),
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


def _bed(shot: str, total: float, seed: int) -> np.ndarray | None:
    """Всё, что движется без удара: кольца уходят в стену, поднимаются ступени, чехол режет воздух."""
    from render3d import day_scenes as day, hero_scenes as hero
    if shot in day.SHOTS:                                    # створка гонит воздух; крутится по бумаге — шорох; падает — свист
        way = {"sc_st_spin": day.spin_yaw, "sc_st_sun": lambda c: day.day_sun(c)[0],
               "sc_st_edge": lambda c: day.edge_camera(c)[0]}.get(shot, lambda c: day.MOVES[shot](c)["at"])
        if shot in day.TAPES:
            return None
        v = _speed(way, total)
        out = {"sc_st_spin": 0.17}.get(shot, 0.0) * physics.scrape(v[::4], total, seed + 2)
        out = out + {"sc_st_float": 0.12, "sc_st_jump": 0.60, "sc_st_sun": 0.03, "sc_st_edge": 0.60}.get(shot, 0.0) * physics.air(v, total, seed)
        if shot in day.OPENING:
            out = out + 0.10 * physics.air(np.clip(_speed(lambda c: day.MOVES[shot](min(c, day.CLICK))["flap"], total), 0, 1), total, seed + 4)
        return out
    if shot not in hero.SHOTS:
        return None
    fly = physics.air(_speed(lambda c: hero.MOVES[shot](c)["at"] - hero.CAMERA[shot](c)[0], total), total, seed)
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
AIR = {"tr_hover": 1.0, "tr_slam": 0.10, "tr_cards": 0.10, "tr_doors": 0.09, "tr_open": 0.12, "tr_fly": 1.0}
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


# открытие чехла в хуке (владелец 24.12: «давай добавим сильный хук вначале ролика»): к удару музыки рядом, дБ; хвост, с
OPEN_OVER, OPEN_TAIL = -1.0, 0.55


def opening(at: float, seed: int = 3) -> np.ndarray:
    """Воздух набирает скорость вместе со створкой, и в миг at, когда видно, что внутри, — мягкий глубокий удар. Не щелчок:
    магнит звучит только на закрытии (владелец 04.12). От ролика к ролику меняются разгон, высота и сторона.
    Стерео, пик 0.89."""
    rng, total = np.random.default_rng(seed), at + OPEN_TAIL
    t = np.arange(int(total * 120) + 2) / 120
    v = np.where(t <= at, np.clip(t / at, 0, 1) ** rng.uniform(1.8, 2.8), np.exp(-np.maximum(t - at, 0) / rng.uniform(0.06, 0.10)))
    x = 0.30 * physics.air(v, total, seed)
    side = np.interp(np.arange(len(x)) / physics.SR, [0.0, at, total], [-0.5, 0.0, 0.25]) * rng.choice((-1, 1))      # летит через кадр
    x *= np.stack([np.cos((side + 1) * np.pi / 4), np.sin((side + 1) * np.pi / 4)], 1) * np.sqrt(2)
    s, pitch = np.arange(int(0.5 * physics.SR)) / physics.SR, rng.uniform(0.92, 1.10)
    ph = 2 * np.pi * np.cumsum(pitch * (54 + 46 * np.exp(-s / 0.030))) / physics.SR           # низ падает; телефон играет обертоны
    n = len(s)
    thud = np.sin(ph) * physics._env(n, 0.15, 0.004) + 0.45 * np.sin(2 * ph) * physics._env(n, 0.09, 0.003) \
        + 0.28 * np.sin(5 * ph) * physics._env(n, 0.045, 0.002)
    puff = physics._band(rng.standard_normal(n), 260, 1500) * physics._env(n, 0.032, 0.002)
    physics._add(x, 0.62 * thud + 0.50 * puff / np.abs(puff).max(), at - 0.003, 1.0)
    f = int(0.12 * physics.SR)
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    return 0.89 * x / np.abs(x).max()


def hook(cues: list[dict], clips: list[dict], sfx_dir: Path, tag: str = "", log=print, fps: int = 30) -> str | None:
    """Звук открытия — в хук: с первого кадра чехла и до мига, когда видно, что внутри (clip["opens"], planner/story). Громкость —
    от музыки в этот миг, как у главного удара 3D-сцены (audio/live_click)."""
    at, t0 = (clips[0] if clips else {}).get("opens"), clips[0]["from"] / fps if clips else 0.0
    if not at or at < 0.2:
        return None
    x, name = opening(float(at), zlib.crc32(str(tag).encode()) % 9973), f"open_{tag or 'v'}.wav"
    Path(sfx_dir).mkdir(parents=True, exist_ok=True)
    physics.write(x, Path(sfx_dir) / name)
    cues.append({"t": round(t0, 3), "kind": KIND, "gain_db": -12.0, "force": True, "file": name, "len": round(len(x) / physics.SR, 3),
                 "accent": round(float(at), 3), "over": OPEN_OVER})
    log(f"  звук открытия в хуке: разгон {at:.2f} с и мягкий удар" + (f", с {t0:.2f} с" if t0 else ""))
    return name


def _invented(shot: str) -> float | None:
    from render3d import day_scenes as day
    return INVENTED_GAIN if shot in day.PATHS else None


def goes_on(clips: list[dict], i: int) -> bool:
    """План i — та же 3D-сцена дальше (сменилась только надпись): склейки зритель не видит."""
    return 0 < i < len(clips) and bool(clips[i].get("act") and clips[i - 1].get("act")) and clips[i - 1].get("lib3d") == clips[i].get("lib3d")


def add(cues: list[dict], clips: list[dict], segments: list, fps: int, sfx_dir: Path, tag: str = "",
        log=print) -> list[str]:
    """Звук сцены — на её бит. → имена собранных файлов (для библиотеки звуков, вид «scene»)."""
    names = []
    for k, (sg, cl) in enumerate(zip(segments, clips)):
        shot = str(cl.get("lib3d") or "").rsplit("_", 1)[0]
        if not shot.startswith(("sc_mo_", "sc_mx_", "sc_st_")):
            continue
        if goes_on(clips, k):                               # второй бит той же сцены: её звук уже стоит одним файлом
            continue
        dur = cl["durationInFrames"] / fps
        if goes_on(clips, k + 1):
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
        cues.append({"t": round(cl["from"] / fps, 3), "kind": KIND, "gain_db": GAIN.get(shot, _invented(shot) or -8.0), "force": True, "file": name,
                     "len": round(dur, 3)})
        at = main_hit(shot, float(sg.src_start), dur)
        if at is not None:                                    # громкость — от музыки в этот миг (audio/live_click)
            cues[-1] |= {"accent": at, "over": OVER.get(shot, OVER_ALL)}
        log(f"  звук сцены {shot}: из симуляции, {dur:.2f} с")
        names.append(name)
    return names
