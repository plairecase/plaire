"""Чистка исходников при нарезке (движки качества, этап A — docs/engines-quality.md §2.2, §2.3).

Стабилизация vid.stab: два прохода по брифу; перед финальным — пробный проход с чёрными краями: сколько кадра
съест кроп. Больше `stabilize_max_crop` (8 %) или чехол уйдёт из кадра → план берётся без стабилизации.
Файл движений (.trf) кэшируется по файлу, отрезку и кадрированию (`PLAIRE_CACHE`, в Actions — actions/cache).

Шумоподавление: оценка шума по тёмным местам кадра (метод Иммеркера), только у тёмных планов (exposure ниже
порога) — `hqdn3d=2:1.5:3:3` (nlmeans на CPU слишком медленный); резкость поверх не добавляется. Цвет не трогаем:
среднее Lab по 5 кадрам до/после, ΔE > 2 → откат.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from render.export import FF, FFPROBE

CACHE = Path(os.environ.get("PLAIRE_CACHE") or Path.home() / ".cache" / "plaire") / "stab"
DETECT = "vidstabdetect=shakiness=6:accuracy=15"
TRANSFORM = "vidstabtransform=input={trf}:smoothing=20:zoom=0:optzoom=1:interpol=bicubic"
SHARPEN = "unsharp=5:5:0.4"
HQDN3D = "hqdn3d=2:1.5:3:3"
NLMEANS = "nlmeans=s=2"
W, H = 1080, 1920


def defaults(q: dict | None) -> dict:
    q = dict(q or {})
    q.setdefault("stabilize", True)
    q.setdefault("stabilize_shake_min", 0.0025)
    q.setdefault("stabilize_native_mult", 1.5)
    q.setdefault("stabilize_max_crop", 0.08)
    q.setdefault("denoise", True)
    q.setdefault("denoise_noise_min", 3.0)
    q.setdefault("denoise_exposure_max", 0.42)
    q.setdefault("denoise_max_de", 2.0)
    return q


def want_stab(shake: float | None, style: str, q: dict) -> bool:
    """Премиум — выше порога; нативный — только сильная тряска (порог × 1.5): ручная камера там уместна."""
    if not q.get("stabilize") or shake is None:
        return False
    thr = float(q["stabilize_shake_min"]) * (float(q["stabilize_native_mult"]) if style == "native" else 1.0)
    return shake > thr


def _key(src: Path, start: float, dur: float, base: str) -> str:
    st = src.stat()
    raw = f"{src.name}|{st.st_size}|{int(st.st_mtime)}|{start:.3f}|{dur:.3f}|{base}|{DETECT}"
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


def _src_wh(src: Path) -> tuple[int, int, int]:
    d = json.loads(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height:stream_side_data=rotation", "-of", "json", str(src)],
                                  capture_output=True, text=True, timeout=60).stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    rot = 0
    for sd in s.get("side_data_list") or []:
        rot = int(sd.get("rotation") or rot)
    w, h = int(s.get("width") or 0), int(s.get("height") or 0)
    return (h, w, rot) if abs(rot) in (90, 270) else (w, h, rot)


def bbox_out(bbox: list, sw: int, sh: int, zoom) -> list | None:
    """case_bbox исходника (x, y, w, h в долях) → в кадре 1080×1920 после заполнения 9:16 и кадрирования
    (та же математика, что planner.media.crop_zoom_filter)."""
    if not bbox or not sw or not sh or bbox[2] <= 0:
        return None
    z, x0, y0 = zoom or (1.0, 0.0, 0.0)
    z = max(1.0, float(z))
    zw, zh = W * z, H * z
    s = max(zw / sw, zh / sh)
    cx = bbox[0] + bbox[2] / 2
    xoff = max(0.0, min(sw * s - zw, sw * s * cx - zw / 2))
    yoff = (sh * s - zh) / 2
    ox, oy = xoff + zw * x0, yoff + zh * y0
    x = (bbox[0] * sw * s - ox) / W
    y = (bbox[1] * sh * s - oy) / H
    return [x, y, bbox[2] * sw * s / W, bbox[3] * sh * s / H]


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


def border_frac(frames: list) -> float:
    """Наибольшая доля кадра с одной стороны, залитая чёрным после пробной стабилизации (crop=black)."""
    import numpy as np
    worst = 0.0
    for g in frames:
        h, w = g.shape
        dark_r = (g.max(axis=1) <= 6)
        dark_c = (g.max(axis=0) <= 6)
        def run(v):
            n = 0
            for x in v:
                if not x:
                    break
                n += 1
            return n
        worst = max(worst, run(dark_c) / w, run(dark_c[::-1]) / w, run(dark_r) / h, run(dark_r[::-1]) / h)
    return float(worst)


def stabilize(src: Path, start: float, dur: float, base: str, work: Path, bbox: list | None = None,
              zoom=None, max_crop: float = 0.08) -> tuple[str, dict]:
    """→ (фильтр для финального прохода или "", сведения). "" — без стабилизации (кроп велик, чехол уходит,
    vid.stab нет или упал)."""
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
    meta = trf.with_suffix(".json")
    frac = (json.loads(meta.read_text()).get("frac") if cached and meta.exists() else None)
    if frac is None:
        probe_vf = f"{base},{TRANSFORM.format(trf=trf).replace('optzoom=1', 'optzoom=0')}:crop=black"
        try:
            frac = border_frac(_gray_frames(src, start, dur, probe_vf, 216, 384, n=3))
        except Exception as e:                           # noqa: BLE001
            info["why"] = f"пробный проход: {str(e)[:120]}"
            return "", info
        meta.write_text(json.dumps({"frac": frac}))
    s = 1 + 2 * frac                                     # статичный зум, чтобы скрыть края
    crop = 1 - 1 / s
    info["crop"] = round(crop, 4)
    if crop > max_crop:
        info["why"] = f"кроп {crop:.1%} > {max_crop:.0%}"
        return "", info
    sw, sh, _ = _src_wh(src)
    b = bbox_out(bbox or [], sw, sh, zoom)
    if b:
        # после зума s от центра и сдвига на ≤ frac чехол должен остаться в кадре
        x0 = (b[0] - frac - 0.5) * s + 0.5
        x1 = (b[0] + b[2] + frac - 0.5) * s + 0.5
        y0 = (b[1] - frac - 0.5) * s + 0.5
        y1 = (b[1] + b[3] + frac - 0.5) * s + 0.5
        in_x = (min(x1, 1) - max(x0, 0)) / max(x1 - x0, 1e-6)
        in_y = (min(y1, 1) - max(y0, 0)) / max(y1 - y0, 1e-6)
        if min(in_x, in_y) < 0.9:                        # больше 10 % чехла за краем
            info["why"] = "чехол уходит из кадра после стабилизации"
            return "", info
    info.update(stabilized=True, trf=str(trf))
    return f",{TRANSFORM.format(trf=trf)}", info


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
