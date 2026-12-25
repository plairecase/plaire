"""3D-сцена короче последнего плана: действие идёт как снято, а тихий хвост — чехол уже лёг, плывёт только камера — плавно
замедляется, чтобы логотип, кнопка «Link in bio» и сайт успели прочесться (владелец 24.12: «под конец CTA в последние
секунды»). Кадры между кадрами строятся по движению (оптический поток OpenCV): картинка не застывает и не двоится. Начало
клипа не меняется, поэтому удар сцены и её звук остаются на своих местах.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np

MORE = 1.0                   # на сколько секунд сцену можно продлить
EASE = 0.5                   # за столько темп падает, с
CALM, QUIET = 1.35, 0.3      # хвост начинается, где кадры меняются не сильнее, чем в самом конце клипа (во столько раз)
AFTER = 0.3                  # и не раньше, чем через столько после удара сцены (accent), с
SLOW = 0.2                   # медленнее этого темпа хвост уже стоит


def still(diffs, fps: int, accent: float | None = None) -> int:
    """Кадр, с которого сцена успокоилась; diffs[i] — насколько кадр i + 1 отличается от кадра i (в уровнях яркости)."""
    d = np.asarray(diffs, float)
    calm = CALM * max(float(np.median(d[-12:])), QUIET)
    loud = np.flatnonzero(d > calm)
    first = int(loud[-1]) + 1 if len(loud) else 0
    if accent:
        first = max(first, math.ceil((float(accent) + AFTER) * fps))
    return min(first, max(0, len(d) - round(0.4 * fps)))      # не успокоилась совсем — замедляем последние полсекунды


def places(n: int, first: int, want: int, fps: int) -> np.ndarray:
    """Какой кадр клипа (дробный номер) стоит на каждом из want кадров удлинённого: до first — как снято, дальше темп
    плавно падает и держится, последний кадр — последний."""
    if want <= n:
        return np.arange(want, dtype=float)
    have, need = n - 1 - first, want - 1 - first
    ease = min(EASE * fps, have)
    rate = (have - ease / 2) / (need - ease / 2)
    x = np.arange(need + 1, dtype=float)
    u = np.minimum(x / ease, 1.0)
    tail = np.where(x <= ease, x - (1 - rate) * ease * (u ** 3 - u ** 4 / 2), ease * (1 + rate) / 2 + rate * (x - ease))
    return np.concatenate([np.arange(first, dtype=float), first + tail])


def flow(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Движение от кадра a к кадру b, px яркостной плоскости. Сглажено: у камеры, которая плывёт, рывков в поле нет."""
    import cv2
    h, w = a.shape
    small = [cv2.resize(x, (w // 2, h // 2), interpolation=cv2.INTER_AREA) for x in (a, b)]
    f = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(small[0], small[1], None)
    return 2.0 * cv2.resize(cv2.GaussianBlur(f, (0, 0), 5), (w, h), interpolation=cv2.INTER_LINEAR)


def between(a: list[np.ndarray], b: list[np.ndarray], t: float, f: np.ndarray) -> list[np.ndarray]:
    """Кадр между a и b (плоскости Y, U, V): ближний из двух сдвинут по движению f. Смеси двух кадров нет — резкость ровная."""
    import cv2
    src, k = (a, -t) if t <= 0.5 else (b, 1 - t)
    out = []
    for p in src:
        h, w = p.shape
        g = f if f.shape[:2] == (h, w) else cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA) * (w / f.shape[1])
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        out.append(cv2.remap(p, x + k * g[..., 0], y + k * g[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE))
    return out


def _planes(raw: np.ndarray, w: int, h: int) -> list[np.ndarray]:
    a, c = w * h, (w // 2) * (h // 2)
    return [raw[:a].reshape(h, w), raw[a:a + c].reshape(h // 2, w // 2), raw[a + c:].reshape(h // 2, w // 2)]


def frames(path: Path) -> tuple[int, int, int]:
    """Кадров, ширина, высота клипа."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    got = tuple(int(cap.get(k)) for k in (cv2.CAP_PROP_FRAME_COUNT, cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return got


def ensure(src: Path, need: float, fps: int = 30, accent: float | None = None) -> Path:
    """Клип не короче need секунд: сам src, если его хватает, иначе удлинённая копия рядом с ним."""
    n, w, h = frames(src)
    want = math.ceil(need * fps - 1e-6) + 1
    if want <= n or n < fps:
        return src
    out = src.with_name(f"{src.stem}~{want}.mp4")
    if out.exists():
        return out
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                         capture_output=True, check=True, timeout=300).stdout
    raw = np.frombuffer(raw, np.uint8).reshape(-1, w * h * 3 // 2)
    n = len(raw)
    luma = [raw[i, :w * h].reshape(h, w)[::2, ::2].astype(np.int16) for i in range(n)]
    at = places(n, still([float(np.abs(luma[i + 1] - luma[i]).mean()) for i in range(n - 1)], fps, accent), want, fps)
    tmp = out.with_suffix(".part.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", str(fps),
                            "-color_range", "tv", "-colorspace", "bt709", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "10",
                            "-pix_fmt", "yuv420p", "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
                            "-colorspace", "bt709", str(tmp)], stdin=subprocess.PIPE)
    pair, f = None, None
    for x in at:
        i = min(int(x + 1e-6), n - 1)
        t = float(x) - i
        if t < 1e-3 or i + 1 >= n:
            enc.stdin.write(raw[i].tobytes())
            continue
        a, b = _planes(raw[i], w, h), _planes(raw[i + 1], w, h)
        if pair != i:
            pair, f = i, flow(a[0], b[0])
        enc.stdin.write(b"".join(p.tobytes() for p in between(a, b, t, f)))
    enc.stdin.close()
    if enc.wait(timeout=300):
        raise RuntimeError(f"удлинить {src.name} до {want} кадров не вышло")
    tmp.rename(out)
    print(f"  3D-сцена {src.name}: {n / fps:.1f} с → {want / fps:.1f} с, хвост медленнее (темп {at[-1] - at[-2]:.2f})", flush=True)
    return out
