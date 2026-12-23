"""Маски переднего плана в съёмке владельца: руки, чехол, сумка. По ним слова встают в кадр за ними.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла». Режет SAM 2.1 (Meta, Apache-2.0) по
нескольким точкам на предмет: дальше модель ведёт его по кадрам сама. Край уточняет сама съёмка (guided filter), поэтому
буквы подходят к пальцам вплотную. Кадры никуда не уходят: всё считается на той же машине, маски лежат рядом с дублями и
на Диске владельца.

Ещё здесь — движение камеры по фону (track): надпись «стоит в мире», а не приклеена к экрану. Дрожь рук сглажена
(владелец 17.12: «убери тряску текста»).

python -m render3d.matte --probe дубль.mp4 --points "front:руки@0=0.4,0.5;-0.1,0.1" --sheet проба.jpg --out маска
"""
from __future__ import annotations

import argparse
import hashlib
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/sam2.1_s.pt"
SHA = "60f9e43f1307be192eef341437e02c40f32cd61cf36a97a203a0998a2952873a"
CONFIG = "configs/sam2.1/sam2.1_hiera_s.yaml"
CACHE = Path(os.environ.get("PLAIRE_SAM_DIR", str(Path.home() / ".cache" / "plaire" / "sam")))
FPS = 30
VERSION = 1                                                        # поменялась обработка — прежние маски с Диска не берём


# ------------------------------------------------------------------ модель
def weights() -> Path:
    """Веса SAM 2.1 small: из кэша или из релиза; чужой файл под этим именем не примем (сумма закреплена)."""
    import urllib.request
    p = CACHE / "sam2.1_s.pt"
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        urllib.request.urlretrieve(URL, tmp)
        tmp.replace(p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        p.unlink()
        raise RuntimeError("веса SAM 2.1: сумма не сошлась")
    return p


def points(text: str) -> tuple[np.ndarray, np.ndarray]:
    """«0.4,0.5;-0.1,0.2» → места (доли кадра) и метки: 1 — предмет, 0 (минус впереди) — не он."""
    xy, on = [], []
    for part in text.split(";"):
        part = part.strip()
        on.append(0 if part.startswith("-") else 1)
        xy.append([float(v) for v in part.lstrip("-").split(",")])
    return np.array(xy, np.float32), np.array(on, np.int32)


def short_floats() -> bool:
    """Умеет ли процессор bfloat16 сам (AMX или AVX-512 BF16). Без этого torch считает его в обход: 23.12 на одной из машин
    GitHub кадр шёл 100 с вместо 10, и сборку «Two» остановил лимит времени. Там считаем в обычных float32."""
    import torch
    return any(bool(getattr(torch.cpu, n, bool)()) for n in ("_is_avx512_bf16_supported", "_is_amx_tile_supported"))


def cut(frames: list, prompts: tuple, step: int = 1, log=print) -> dict[str, np.ndarray]:
    """Кадры RGB и точки ((группа, номер кадра, "x,y;-x,y"), …) → {группа: маски n × h × w, uint8}. Предметы одной группы —
    строки prompts с одним именем до «:» (front:рука, front:чехол). step — считать каждый такой кадр (черновик)."""
    import torch
    from sam2.build_sam import build_sam2_video_predictor
    t0, n = time.time(), len(frames)
    keep = list(range(0, n, step))
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(keep):
            cv2.imwrite(f"{tmp}/{i:05d}.jpg", frames[f][:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        net = build_sam2_video_predictor(CONFIG, str(weights()), device="cpu")
        names = list(dict.fromkeys(p[0] for p in prompts))
        short = short_floats()
        if not short:                                              # память прошлых кадров модель держит в bfloat16
            attend = net.memory_attention.forward
            net.memory_attention.forward = lambda **k: attend(**{**k, "memory": k["memory"].float()})
        with torch.inference_mode(), torch.autocast("cpu", dtype=torch.bfloat16, enabled=short):
            st = net.init_state(tmp)
            h, w = frames[0].shape[:2]
            for name, f, text in prompts:
                xy, on = points(text)
                net.add_new_points_or_box(st, frame_idx=min(round(f / step), len(keep) - 1), obj_id=names.index(name), points=xy * (w, h), labels=on)
            soft = {}
            first = min(min(round(p[1] / step), len(keep) - 1) for p in prompts)
            for back in (False, True):                             # точки могут стоять не в первом кадре — идём в обе стороны
                if back and first == 0:
                    continue
                for i, ids, lg in net.propagate_in_video(st, start_frame_idx=first, reverse=back):
                    soft[i] = {names[o]: lg[k, 0].float().numpy() for k, o in enumerate(ids)}
    got = {g: np.zeros((n, h, w), np.uint8) for g in dict.fromkeys(x.split(":")[0] for x in names)}
    for f in range(n):
        i, a = f // step, (f % step) / step
        j = min(i + 1, len(keep) - 1)
        for g in got:
            every = [soft[i][x] * (1 - a) + soft[j][x] * a for x in names if x.split(":")[0] == g and x in soft[i] and x in soft[j]]
            if every:
                got[g][f] = edge(np.maximum.reduce(every), frames[f])
    log(f"маски: {n} кадров, предметов {len(names)}, {time.time() - t0:.0f} с ({'bfloat16' if short else 'float32'})")
    return got


def edge(logits: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """Уверенность модели → край по самой съёмке: маска 0–255."""
    k = rgb.shape[0] / 1920
    p = 1 / (1 + np.exp(-np.clip(logits, -12, 12) * 0.9)).astype(np.float32)
    p = cv2.GaussianBlur(p, (0, 0), 1.6 * k + 0.2)
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    r = max(2, round(9 * k))
    size, eps = (2 * r + 1, 2 * r + 1), 6e-4
    mg, mp = cv2.blur(g, size), cv2.blur(p, size)
    a = (cv2.blur(g * p, size) - mg * mp) / (cv2.blur(g * g, size) - mg * mg + eps)
    b = mp - a * mg
    q = cv2.blur(a, size) * g + cv2.blur(b, size)
    far = cv2.dilate((np.abs(p - 0.5) < 0.47).astype(np.uint8), np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0
    q = np.where(far, q, p)
    return (np.clip((q - 0.22) / 0.62, 0, 1) * 255 + 0.5).astype(np.uint8)


# ------------------------------------------------------------------ файлы
def write(path: Path, m: np.ndarray) -> Path:
    n, h, w = m.shape
    path.parent.mkdir(parents=True, exist_ok=True)
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                           "-c:v", "ffv1", "-level", "3", "-pix_fmt", "gray", str(path)], stdin=subprocess.PIPE)
    pr.communicate(np.ascontiguousarray(m).tobytes())
    if pr.returncode:
        raise RuntimeError(f"{path.name}: ffmpeg не записал маску")
    return path


def read(path: Path) -> np.ndarray:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True).stdout.strip().split(",")
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, int(p[1]), int(p[0]))


def key(src: str, start: float, n: int, size: tuple, prompts: tuple, step: int = 1) -> str:
    """Имя маски на Диске: тот же кусок с теми же точками второй раз не считаем."""
    return hashlib.sha1(repr((VERSION, src, round(start, 3), n, size, prompts, step)).encode()).hexdigest()[:12]


# ------------------------------------------------------------------ камера
def track(frames: list, front: np.ndarray | None = None, calm: float = 7.0) -> np.ndarray:
    """Движение фона: n × 2 × 3 — куда уходит точка первого кадра в каждом следующем (px кадра). calm — сглаживание, кадров:
    остаётся ход камеры, дрожь рук уходит."""
    small = 540 / frames[0].shape[1]
    gray = [cv2.cvtColor(cv2.resize(f, None, fx=small, fy=small, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for f in frames]
    path = [np.zeros(4)]                                           # x, y середины кадра, угол, ln масштаба
    h, w = gray[0].shape
    for i in range(1, len(gray)):
        free = None
        if front is not None:
            m = cv2.resize(front[i - 1], (w, h), interpolation=cv2.INTER_AREA)
            free = ((cv2.dilate(m, np.ones((25, 25), np.uint8)) < 30) * 255).astype(np.uint8)
        p0 = cv2.goodFeaturesToTrack(gray[i - 1], 400, 0.01, 8, mask=free)
        step = np.zeros(4)
        if p0 is not None and len(p0) >= 12:
            p1, ok, _ = cv2.calcOpticalFlowPyrLK(gray[i - 1], gray[i], p0, None, winSize=(25, 25), maxLevel=4)
            good = ok[:, 0] == 1
            if good.sum() >= 12:
                M, _ = cv2.estimateAffinePartial2D(p0[good] - (w / 2, h / 2), p1[good] - (w / 2, h / 2), ransacReprojThreshold=1.0)
                if M is not None:
                    s = math.hypot(M[0, 0], M[1, 0])
                    step = np.array([M[0, 2] / small, M[1, 2] / small, math.atan2(M[1, 0], M[0, 0]), math.log(max(s, 1e-3))])
        path.append(path[-1] + step)
    a = np.array(path)
    if calm > 0 and len(a) > 3:
        r = int(3 * calm)
        g = np.exp(-0.5 * (np.arange(-r, r + 1) / calm) ** 2)
        pad = np.vstack([2 * a[0] - a[r:0:-1] if len(a) > r else np.repeat(a[:1], r, 0), a, 2 * a[-1] - a[-2:-r - 2:-1] if len(a) > r + 1 else np.repeat(a[-1:], r, 0)])
        a = np.stack([np.convolve(pad[:, c], g / g.sum(), "valid") for c in range(4)], 1)[:len(a)]
    a = a - a[0]
    out, (cx, cy) = [], (frames[0].shape[1] / 2, frames[0].shape[0] / 2)
    for x, y, r, s in a:
        c, d = math.exp(s) * math.cos(r), math.exp(s) * math.sin(r)
        out.append([[c, -d, cx + x - c * cx + d * cy], [d, c, cy + y - d * cx - c * cy]])
    return np.array(out)


def main() -> int:
    from render3d.hybrid_film import _raw
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", type=Path, required=True)
    ap.add_argument("--points", action="append", required=True, help="группа[:предмет]@номер кадра=x,y;-x,y")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--sheet", type=Path)
    ap.add_argument("--out", type=Path, help="куда положить маски: <out>_<группа>.mkv")
    a = ap.parse_args()
    frames = [f.copy() for f in _raw(a.probe, "rgb24")]
    prompts = tuple((p.split("@")[0], int(p.split("@")[1].split("=")[0]), p.split("=")[1]) for p in a.points)
    got = cut(frames, prompts, a.step)
    for g, m in got.items():
        if a.out:
            write(a.out.with_name(f"{a.out.name}_{g}.mkv"), m)
    if a.sheet:
        cells = []
        for f in np.linspace(0, len(frames) - 1, 12).astype(int):
            im = frames[f].astype(np.float32)
            for g, c in zip(got, ((255, 0, 90), (0, 120, 255), (0, 200, 80))):
                m = got[g][f][..., None] / 255.0 * 0.55
                im = im * (1 - m) + np.array(c, np.float32) * m
            cells.append(cv2.resize(im.astype(np.uint8), (180, 320), interpolation=cv2.INTER_AREA)[:, :, ::-1])
        cv2.imwrite(str(a.sheet), np.hstack(cells), [1, 85])
    return 0


if __name__ == "__main__":
    sys.exit(main())
