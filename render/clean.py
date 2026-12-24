"""Чистка исходников при нарезке (движки качества, этап A — docs/engines-quality.md §2.2, §2.3).

Стабилизация vid.stab: два прохода. Она следит за всем, что движется, — и на съёмке со штатива принимала за дрожь
руки с чехлом: кадр ездил на ±100 px, крутился на 6° и становился крупнее на 11–15 % (проба 24.12, перчатки), а
надпись, посчитанная по дублю, ложилась на чехол. Проверка этого не видела: искала чёрные края целыми строками, а у
повёрнутого кадра край косой. Теперь: миры со штатива (TRIPOD) не стабилизируем; у остальных тот же файл движений
сначала применяется к нарисованной сетке точек (moves) — видно, на сколько он сдвинет и повернёт каждый кадр. Берём самое
сильное сглаживание, которому хватает наезда `stabilize_max_crop` (3 %) и поворота MAX_TURN; наезд ставим ровно
такой, чтобы края закрылись на каждом кадре. Не вышло — план идёт как снят.
Файл движений (.trf) кэшируется по файлу, отрезку и кадрированию (`PLAIRE_CACHE`, в Actions — actions/cache).

Шумоподавление: оценка шума по тёмным местам кадра (метод Иммеркера), только у тёмных планов (exposure ниже
порога) — `hqdn3d=2:1.5:3:3` (nlmeans на CPU слишком медленный); резкость поверх не добавляется. Цвет не трогаем:
среднее Lab по 5 кадрам до/после, ΔE > 2 → откат.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

from render.export import FF

CACHE = Path(os.environ.get("PLAIRE_CACHE") or Path.home() / ".cache" / "plaire") / "stab"
DETECT = "vidstabdetect=shakiness=6:accuracy=15"
TRANSFORM = "vidstabtransform=input={trf}:smoothing={smooth}:zoom={zoom:.2f}:optzoom=0:interpol=bicubic"
SMOOTH = (20, 10, 5)        # сглаживание пути камеры, кадров в каждую сторону: от сильного к слабому
MAX_TURN = 1.0              # поворот кадра, градусы: у дрожи рук он меньше, больше — vid.stab пошла за руками
TRIPOD = ("studio_paper", "gloves")     # миры, снятые со штатива: движутся только руки и чехол
SHARPEN = "unsharp=5:5:0.4"
HQDN3D = "hqdn3d=2:1.5:3:3"
NLMEANS = "nlmeans=s=2"
W, H = 1080, 1920


def defaults(q: dict | None) -> dict:
    q = dict(q or {})
    q.setdefault("stabilize", True)
    q.setdefault("stabilize_shake_min", 0.0025)
    q.setdefault("stabilize_native_mult", 1.5)
    q.setdefault("stabilize_max_crop", 0.03)
    q.setdefault("denoise", True)
    q.setdefault("denoise_noise_min", 3.0)
    q.setdefault("denoise_exposure_max", 0.42)
    q.setdefault("denoise_max_de", 2.0)
    return q


def want_stab(shake: float | None, style: str, q: dict, world: str | None = None) -> bool:
    """Премиум — выше порога; нативный — только сильная тряска (порог × 1.5): ручная камера там уместна. Штатив — никогда."""
    if not q.get("stabilize") or shake is None or world in TRIPOD:
        return False
    thr = float(q["stabilize_shake_min"]) * (float(q["stabilize_native_mult"]) if style == "native" else 1.0)
    return shake > thr


def _key(src: Path, start: float, dur: float, base: str) -> str:
    st = src.stat()
    raw = f"{src.name}|{st.st_size}|{int(st.st_mtime)}|{start:.3f}|{dur:.3f}|{base}|{DETECT}"
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


def _gray_frames(src: Path, start: float, dur: float, vf: str, w: int, h: int, n: int | None = None) -> list:
    import numpy as np
    sel = f",select='not(mod(n\\,{n}))'" if n else ""
    res = subprocess.run([FF, "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
                          "-vf", f"{vf}{sel},scale={w}:{h}:flags=area,format=gray", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-"], capture_output=True, timeout=300)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode(errors="ignore")[-300:])
    buf = np.frombuffer(res.stdout, np.uint8)
    k = len(buf) // (w * h)
    return [buf[i * w * h:(i + 1) * w * h].reshape(h, w) for i in range(k)]


STEP, DOT = 200, 16         # сетка точек: шаг и радиус, px
DOTS = [(x, y) for y in range(STEP * 4 // 5, H, STEP) for x in range(STEP * 7 // 10, W, STEP)]


def pose(g) -> tuple[float, float, float] | None:
    """Кадр с сеткой точек (вдвое меньше ролика, серый) → (сдвиг x, сдвиг y, поворот): px ролика и градусы. None — сетка не
    узнаётся: сдвиг больше полушага."""
    import cv2
    import numpy as np
    n, _, st, mid = cv2.connectedComponentsWithStats((g < 130).astype(np.uint8))
    got = np.float32([mid[i] * 2 + 0.5 for i in range(1, n) if 60 < st[i, 4] < 600])      # у края точка срезана — её не берём
    want, m = np.float32(DOTS), np.float32([[1, 0, 0], [0, 1, 0]])
    for near in (STEP * 0.45, STEP * 0.2, STEP * 0.06):
        if len(got) < 12:
            return None
        d = np.linalg.norm(got[:, None] - (want @ m[:, :2].T + m[:, 2])[None], axis=2)
        ok = d.min(1) < near
        if ok.sum() < 12:
            return None
        m, _ = cv2.estimateAffinePartial2D(want[d.argmin(1)[ok]], got[ok], method=cv2.LMEDS)
        if m is None:
            return None
    x, y = m @ np.array([W / 2, H / 2, 1.0]) - (W / 2, H / 2)
    return float(x), float(y), float(np.degrees(np.arctan2(m[1, 0], m[0, 0])))


def cover(x: float, y: float, turn: float) -> float:
    """Во сколько раз увеличить кадр, чтобы сдвиг (px) и поворот (градусы) не открыли края."""
    import math
    c, s = math.cos(math.radians(turn)), abs(math.sin(math.radians(turn)))
    return max((c + H / W * s) / max(1e-6, 1 - 2 * abs(x) / W), (c + W / H * s) / max(1e-6, 1 - 2 * abs(y) / H))


def moves(trf: Path, n: int, smooth: int) -> list:
    """Что стабилизация сделает с кадрами плана: pose каждого из n кадров без наезда."""
    import cv2
    import numpy as np
    grid = np.full((H, W), 235, np.uint8)
    for x, y in DOTS:
        cv2.circle(grid, (x, y), DOT, 30, -1, cv2.LINE_AA)
    vf = f"format=yuv420p,{TRANSFORM.format(trf=trf, smooth=smooth, zoom=0)},scale={W // 2}:{H // 2}:flags=area,format=gray"
    res = subprocess.run([FF, "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                          "-vf", vf, "-f", "rawvideo", "-"], input=grid.tobytes() * n, capture_output=True, timeout=300)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode(errors="ignore")[-160:])
    return [pose(g) for g in np.frombuffer(res.stdout, np.uint8).reshape(-1, H // 2, W // 2)]


def settle(trf: Path, n: int, max_crop: float, moves=moves) -> dict:
    """Самое сильное сглаживание, которое почти не меняет кадр: {"smooth", "zoom", "turn"}; {"why"} — ни одно."""
    for smooth in SMOOTH:
        ps = moves(trf, n, smooth)
        if not ps or None in ps:
            why = "кадр ушёл бы больше чем на 90 px"
            continue
        turn, zoom = max(abs(p[2]) for p in ps), max(cover(*p) for p in ps)
        if turn <= MAX_TURN and 1 - 1 / zoom <= max_crop:
            return {"smooth": smooth, "zoom": round(zoom, 4), "turn": round(turn, 2)}
        why = f"кроп {1 - 1 / zoom:.1%}, поворот {turn:.1f}°"
    return {"why": f"похоже на движение рук, а не камеры: {why}"}


def stabilize(src: Path, start: float, dur: float, base: str, max_crop: float = 0.03, fps: int = 30) -> tuple[str, dict]:
    """→ (фильтр для финального прохода или "", сведения). "" — план идёт как снят (кадр ушёл бы заметно, vid.stab нет
    или упал)."""
    info: dict = {"stabilized": False}
    CACHE.mkdir(parents=True, exist_ok=True)
    trf = CACHE / f"{_key(src, start, dur, base)}.trf"
    cached = trf.exists() and trf.stat().st_size > 0
    if not cached:
        det = subprocess.run([FF, "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
                              "-vf", f"{base},{DETECT}:result={trf}", "-f", "null", "-"],
                             capture_output=True, text=True, timeout=300)
        if det.returncode != 0 or not trf.exists():
            info["why"] = "vid.stab: " + (det.stderr.strip()[-160:] or "нет файла движений")
            return "", info
    info["cache"] = cached
    try:
        got = settle(trf, max(2, round(dur * fps)), max_crop)
    except Exception as e:                               # noqa: BLE001
        got = {"why": f"пробный проход: {str(e)[:120]}"}
    if "why" in got:
        info["why"] = got["why"]
        return "", info
    info.update(stabilized=True, trf=str(trf), crop=round(1 - 1 / got["zoom"], 4), smooth=got["smooth"], turn=got["turn"])
    return f",{TRANSFORM.format(trf=trf, smooth=got['smooth'], zoom=(got['zoom'] - 1) * 100 + 0.1)}", info


def noise_level(src: Path, start: float, dur: float, base: str) -> float | None:
    """Шум (σ, уровни 0–255) по тёмным местам трёх кадров плана; тёмных мест нет → по всему кадру."""
    import cv2
    import numpy as np
    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    vals = []
    for t in (0.2, 0.5, 0.8):
        try:
            fr = _gray_frames(src, start + dur * t, 0.05, base, 540, 960)
        except Exception:                                # noqa: BLE001
            continue
        if not fr:
            continue
        g = fr[0].astype(np.float32)
        r = np.abs(cv2.filter2D(g, -1, k, borderType=cv2.BORDER_REFLECT))[1:-1, 1:-1]
        dark = g[1:-1, 1:-1] < 80
        m = r[dark] if dark.sum() > 0.05 * dark.size else r.ravel()
        vals.append(float(np.sqrt(np.pi / 2) / 6 * m.mean()))
    return round(float(np.median(vals)), 2) if vals else None


def want_denoise(noise: float | None, exposure: float | None, q: dict) -> bool:
    if not q.get("denoise") or noise is None:
        return False
    return (exposure is not None and exposure < float(q["denoise_exposure_max"])) and noise > float(q["denoise_noise_min"])


def denoise_filter(dur: float) -> str:
    """hqdn3d для всех планов: nlmeans на CPU — около 1 с на кадр 1080×1920 (секунда плана ≈ 45 с), в лимит
    этапа A (6 мин в день) не помещается."""
    return f",{HQDN3D}"


def mean_lab(path: Path, start: float, dur: float, vf: str = "") -> list | None:
    """Среднее Lab пяти кадров (по тегам цвета файла)."""
    import cv2
    import numpy as np
    labs = []
    for i in range(5):
        t = start + dur * (0.1 + 0.2 * i)
        res = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                              "-vf", f"{vf}scale=135:240:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                             capture_output=True, timeout=120)
        if res.returncode != 0 or len(res.stdout) != 135 * 240 * 3:
            continue
        rgb = np.frombuffer(res.stdout, np.uint8).reshape(-1, 1, 3).astype(np.float32) / 255
        labs.append(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3).mean(axis=0))
    return [float(x) for x in np.mean(labs, axis=0)] if labs else None


def delta_e(a: list | None, b: list | None) -> float | None:
    if a is None or b is None:
        return None
    return round(sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5, 2)
