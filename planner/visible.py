"""Чехол в каждом плане (владелец 16.12: «некоторые видео фрагменты не имеют чехла»).

Индекс знает только долю дубля, где виден чехол (case_visible_ratio ≥ 0.55), но не где именно — отрезок мог
попасть в часть дубля без чехла. Перед нарезкой проверяем кадры отрезка (4 к/с, кадрирование как в нарезке) детектором
по цвету (analyze.pose3d.case_mask: крупное плотное пятно цвета чехла). Виден меньше чем в 80 % кадров — ищем внутри
того же дубля отрезок той же длины, где виден (ближайший к исходному); не нашли — оставляем лучший и пишем в отчёт.
"""
from __future__ import annotations

EDGE = 0.15
MIN_SEEN = 0.8
AREA_MIN = 0.006            # пятно чехла ≥ 0.6 % кадра
SOLID_MIN = 0.6             # и плотное (тёмный фон / тени — рыхлые)


def seen(fr, color: str) -> bool:
    from analyze.pose3d import case_mask
    if color not in ("black", "cognac"):
        return True
    hull, solidity = case_mask(fr, color)
    if hull is None:
        return False
    return float(hull.mean()) >= AREA_MIN and solidity >= SOLID_MIN


def track(src, a: float, b: float, hdr: bool, bbox, color: str, fps: int = 4) -> list[tuple[float, bool]]:
    """(время, виден ли чехол) по кадрам дубля [a, b] — 4 к/с, кроп 9:16 как в нарезке, 540×960."""
    import subprocess
    import numpy as np
    from covers.select_frame import _crop916, _cx, _tm
    from planner.media import band_crop
    w, h = 540, 960
    vf = f"{_tm(hdr)}{band_crop(src, (a + b) / 2)}{_crop916(_cx(bbox))},scale={w}:{h}:flags=area,fps={fps}"
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(src), "-t", f"{b - a:.3f}", "-vf", vf,
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=600)
    n = len(r.stdout) // (w * h * 3)
    if r.returncode != 0 or not n:
        return []
    arr = np.frombuffer(r.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
    return [(round(a + (i + 0.5) / fps, 3), seen(arr[i], color)) for i in range(n)]


def share(tr: list[tuple[float, bool]], a: float, b: float) -> float:
    xs = [ok for t, ok in tr if a <= t <= b]
    return sum(xs) / len(xs) if xs else 0.0


def refine(sg, src) -> dict | None:
    """Проверить отрезок и при нужде сдвинуть его внутри дубля. → {"before", "after", "moved"} или None (не проверяли)."""
    if sg.locked or sg.reverse or sg.shot_start is None or sg.shot_end is None or sg.shot_id.endswith("#loop"):
        return None
    lo, hi = sg.shot_start + EDGE, sg.shot_end - EDGE - sg.src_dur
    tr = track(src, max(sg.shot_start, lo - 0.1), sg.shot_end, sg.hdr, sg.bbox, sg.color)
    if not tr:
        return None
    before = share(tr, sg.src_start, sg.src_start + sg.src_dur)
    res = {"before": round(before, 2), "after": round(before, 2), "moved": 0.0}
    if before >= MIN_SEEN or hi <= lo:
        return res
    best, best_t = before, sg.src_start
    k = 0
    while lo + k * 0.25 <= hi + 1e-6:
        t = lo + k * 0.25
        sh = share(tr, t, t + sg.src_dur)
        if sh > best + 1e-6 or (abs(sh - best) < 1e-6 and abs(t - sg.src_start) < abs(best_t - sg.src_start)):
            best, best_t = sh, t
        k += 1
    if best > before:
        res["moved"] = round(best_t - sg.src_start, 2)
        sg.src_start = round(best_t, 3)
        res["after"] = round(best, 2)
    return res
