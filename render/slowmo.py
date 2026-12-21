"""Слоумо одного бита с действием (Блок 4, критик 21.12): щелчок магнита / закрытие — в 2 раза медленнее.

Бит идёт свою длину d на таймлайне; показывается середина его куска дубля (d × speed секунд), растянутая на d.
Окна проверок (надпись ↔ кадр, чехол в кадре) — внутри исходного куска, середину проверяет script_video.

Как растягиваем:
* исходник ≥ 60 fps (fps ролика / speed) — настоящими кадрами (setpts), без дорисовки;
* иначе — RIFE (Practical-RIFE 4.25, hzwer; код и веса MIT): между соседними кадрами дорисовывается средний.
  Код и веса скачивает workflow (шаг «RIFE (слоумо)») в ~/.cache/plaire/rife и держит в кэше Actions — в
  репозитории их нет;
* ни то ни другое — бит с обычной скоростью (причина в отчёт).
Цвет и разрешение не меняются (без фильтров, без апскейла).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RIFE_DIR = Path(os.environ.get("PLAIRE_RIFE_DIR", str(Path.home() / ".cache" / "plaire" / "rife")))
SPEED = 0.5
SCALE = 0.5                 # поток RIFE на половинном разрешении (как у авторов для больших кадров) — быстрее на CPU
_MODEL = None


def src_fps(path: Path) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=avg_frame_rate,r_frame_rate", "-of", "json", str(path)],
                           capture_output=True, text=True, timeout=60)
        st = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
        for k in ("avg_frame_rate", "r_frame_rate"):
            num, _, den = (st.get(k) or "0/1").partition("/")
            if float(den or 1) and float(num) / float(den or 1) > 1:
                return float(num) / float(den or 1)
    except Exception:                                     # noqa: BLE001
        pass
    return 0.0


def method(fps_src: float, fps: int, speed: float = SPEED) -> str | None:
    """frames — хватает настоящих кадров; rife — дорисовка; None — без слоумо."""
    if fps_src >= fps / speed - 1.0:
        return "frames"
    if abs(speed - 0.5) < 1e-6 and rife_ready():
        return "rife"
    return None


def window(src_start: float, src_dur: float, speed: float = SPEED) -> tuple[float, float]:
    """Середина куска дубля, которая растягивается на весь бит: (начало, длина) в исходнике."""
    part = src_dur * speed
    return src_start + (src_dur - part) / 2, part


def rife_ready() -> bool:
    return (RIFE_DIR / "train_log" / "flownet.pkl").exists() and (RIFE_DIR / "model").is_dir()


def _model():
    global _MODEL
    if _MODEL is None:
        import torch
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        sys.path.insert(0, str(RIFE_DIR))
        from train_log.RIFE_HDv3 import Model             # noqa: E402 — код авторов из кэша
        m = Model()
        if not hasattr(m, "version"):
            m.version = 0
        m.load_model(str(RIFE_DIR / "train_log"), -1)
        m.eval()
        m.device()
        _MODEL = m
    return _MODEL


def mid_frames(frames: list, scale: float = SCALE) -> list:
    """Средний кадр между каждой парой соседних (BGR uint8 H×W×3) → список длины len(frames) − 1."""
    import numpy as np
    import torch
    from torch.nn import functional as F
    m = _model()
    h, w = frames[0].shape[:2]
    tmp = max(128, int(128 / scale))
    ph, pw = ((h - 1) // tmp + 1) * tmp, ((w - 1) // tmp + 1) * tmp
    dev = next(iter(m.flownet.parameters())).device if hasattr(m, "flownet") else "cpu"

    def T(f):
        t = torch.from_numpy(np.ascontiguousarray(f[:, :, ::-1].transpose(2, 0, 1))).to(dev).unsqueeze(0).float() / 255.0
        return F.pad(t, (0, pw - w, 0, ph - h))
    out = []
    with torch.no_grad():
        prev = T(frames[0])
        for f in frames[1:]:
            cur = T(f)
            mid = m.inference(prev, cur, 0.5, scale) if getattr(m, "version", 0) >= 3.9 else m.inference(prev, cur, scale)
            a = (mid[0].clamp(0, 1) * 255.0).round().byte().cpu().numpy().transpose(1, 2, 0)[:h, :w, ::-1]
            out.append(np.ascontiguousarray(a))
            prev = cur
    return out


def double(src: Path, out: Path, fps: int, crf: int) -> Path:
    """Клип (уже кадрированный 1080×1920) → в 2 раза длиннее: кадр, дорисованный средний, кадр, … (RIFE)."""
    import cv2
    cap = cv2.VideoCapture(str(src))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if len(frames) < 2:
        raise RuntimeError("слоумо: в клипе меньше 2 кадров")
    mids = mid_frames(frames)
    seq = [x for pair in zip(frames, mids) for x in pair] + [frames[-1], frames[-1]]
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
                          "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-colorspace", "bt709", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for f in seq:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait(timeout=600) != 0:
        raise RuntimeError("слоумо: ffmpeg не записал клип")
    return out


def selftest() -> str:
    """Проверка в workflow: модель грузится и считает средний кадр (без исходников владельца)."""
    if not rife_ready():
        return "нет кода/весов"
    import numpy as np
    a = np.zeros((256, 256, 3), np.uint8)
    b = np.full((256, 256, 3), 200, np.uint8)
    m = mid_frames([a, b])[0]
    return f"ок, средний кадр {m.shape[1]}×{m.shape[0]}, яркость {float(m.mean()):.0f} (ждём ≈ 100)"
