"""SAM 2.1 — маска чехла на плане хука для эффекта «текст за чехлом» (движки качества, этап C §4.2).

Только премиум, только хук с крупным спокойным планом, не чаще 1 ролика из 3 (решает make_videos).
SAM 2.1 hiera-tiny (Apache-2.0, facebookresearch/sam2), CPU. Подсказка — рамка чехла на первом кадре плана
(analyze.pose3d.case_mask по цвету). Трекинг через кадр (15 к/с) — промежуточные кадры из соседних логитов,
края уточняются guided filter по полному кадру (мягкий край 1–2 px, без ореола).

Выход — clips/mN.webm: те же пиксели плана (без перекодирования цвета: yuv из клипа + альфа, VP9 lossless),
Remotion кладёт его поверх текста с теми же трансформациями (ClipLayer → MatteLayer).
Маска дрожит (IoU соседних кадров < 0.9), чехол теряется или маска не похожа на чехол — эффекта нет,
текст поверх, как обычно. Кэш масок по содержимому клипа (~/.cache/plaire/matte).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

CKPT_URL = "https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt"
CONFIG = "configs/sam2.1/sam2.1_hiera_t.yaml"
CACHE = Path(os.environ.get("PLAIRE_CACHE") or Path.home() / ".cache" / "plaire")
W, H, SW, SH = 1080, 1920, 540, 960
_pred = {}


def settings(cfg: dict | None) -> dict:
    q = (cfg or {}).get("quality") or {}
    return {"on": bool(q.get("enabled", True)) and bool(q.get("sam_text_behind", True)),
            "every": int(q.get("text_behind_every", 3)), "iou_min": float(q.get("text_behind_iou_min", 0.9)),
            "max_s": float(q.get("text_behind_max_s", 3.0)), "case_h_min": float(q.get("text_behind_case_h_min", 0.22)),
            "shake_max": float(q.get("text_behind_shake_max", 0.006)),
            "depth_max": float(q.get("text_behind_depth_max", 0.5)),
            "show_min": float(q.get("text_behind_show_min", 0.3)),
            "layouts": tuple(q.get("text_behind_layouts") or ("L1", "L2", "L3"))}


def available() -> bool:
    if os.environ.get("PLAIRE_NO_SAM"):
        return False
    import importlib.util
    return importlib.util.find_spec("sam2") is not None and importlib.util.find_spec("torch") is not None


def due(history: list[str], today: str, every: int) -> bool:
    """Не чаще 1 ролика из `every`: последний ролик с эффектом — не ближе, чем за every−1 дней до сегодняшнего."""
    from datetime import date
    if not history:
        return True
    last = max(history)
    try:
        return (date.fromisoformat(today) - date.fromisoformat(last)).days >= every
    except ValueError:
        return True


def _ckpt() -> Path:
    p = CACHE / "sam2" / "sam2.1_hiera_tiny.pt"
    if p.exists() and p.stat().st_size > 100_000_000:
        return p
    import urllib.request
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".part")
    urllib.request.urlretrieve(CKPT_URL, tmp)
    tmp.replace(p)
    return p


def _predictor():
    if "p" not in _pred:
        import torch
        from sam2.build_sam import build_sam2_video_predictor
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        _pred["p"] = build_sam2_video_predictor(CONFIG, str(_ckpt()), device="cpu")
    return _pred["p"]


def _frames(clip: Path, ff: str = "ffmpeg") -> tuple[list, list]:
    """Кадры клипа: полные 1080×1920 (BGR) и уменьшенные 540×960."""
    import numpy as np
    r = subprocess.run([ff, "-v", "error", "-i", str(clip), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       capture_output=True, timeout=600)
    n = len(r.stdout) // (W * H * 3)
    if r.returncode != 0 or not n:
        raise RuntimeError(f"кадры {clip.name} не извлеклись")
    arr = np.frombuffer(r.stdout[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)
    import cv2
    return [arr[i] for i in range(n)], [cv2.resize(arr[i], (SW, SH), interpolation=cv2.INTER_AREA) for i in range(n)]


def prompt_box(frame, color: str) -> list[int] | None:
    """Рамка чехла на первом кадре (по цвету), в px 540×960."""
    import numpy as np
    from analyze.pose3d import case_mask
    hull, _ = case_mask(frame, color)
    if hull is None or hull.sum() < 4000:
        return None
    ys, xs = np.nonzero(hull)
    k = SW / frame.shape[1]
    return [int(xs.min() * k), int(ys.min() * k), int(xs.max() * k), int(ys.max() * k)]


def track_logits(small: list, box: list[int], step: int = 2) -> list:
    """SAM 2.1: логиты маски (540×960, float16) для каждого кадра; считаются кадры через `step`,
    промежуточные — среднее соседних."""
    import cv2
    import numpy as np
    import torch
    idx = list(range(0, len(small), step))
    if idx[-1] != len(small) - 1:
        idx.append(len(small) - 1)
    pred = _predictor()
    with tempfile.TemporaryDirectory() as td:
        for j, i in enumerate(idx):
            cv2.imwrite(str(Path(td) / f"{j:05d}.jpg"), small[i], [cv2.IMWRITE_JPEG_QUALITY, 95])
        got = {}
        with torch.inference_mode():
            st = pred.init_state(video_path=td, offload_video_to_cpu=True, offload_state_to_cpu=True)
            pred.add_new_points_or_box(inference_state=st, frame_idx=0, obj_id=1,
                                       box=np.array(box, np.float32))
            for j, _ids, lg in pred.propagate_in_video(st):
                got[idx[j]] = lg[0, 0].float().cpu().numpy().astype(np.float16)
    out = []
    for i in range(len(small)):
        if i in got:
            out.append(got[i])
            continue
        a = max(k for k in got if k < i)
        b = min(k for k in got if k > i)
        w = (i - a) / (b - a)
        out.append((got[a].astype(np.float32) * (1 - w) + got[b].astype(np.float32) * w).astype(np.float16))
    return out


def _guided(I, p, r: int = 6, eps: float = 1e-3):
    """Guided filter (He et al.): край маски по яркости кадра."""
    import cv2
    mean = lambda x: cv2.boxFilter(x, cv2.CV_32F, (2 * r + 1, 2 * r + 1))  # noqa: E731
    mI, mp = mean(I), mean(p)
    a = (mean(I * p) - mI * mp) / (mean(I * I) - mI * mI + eps)
    b = mp - a * mI
    return mean(a) * I + mean(b)


def alpha_of(logit, frame):
    """Логиты 540×960 → альфа 1080×1920 (0..1): апскейл, guided filter, лёгкое растушёвывание 1–2 px."""
    import cv2
    import numpy as np
    lg = cv2.resize(logit.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
    hard = (lg > 0).astype(np.float32)
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    a = np.clip(_guided(g, hard), 0, 1)
    # без ореола: альфа не выходит за маску больше чем на 2 px и не дырявит её сердцевину
    core = cv2.erode(hard, np.ones((5, 5), np.uint8))
    outer = cv2.dilate(hard, np.ones((5, 5), np.uint8))
    a = np.maximum(np.minimum(a, outer), core)
    return cv2.GaussianBlur(a, (0, 0), 0.8)


def iou(a, b) -> float:
    inter = float((a & b).sum())
    uni = float((a | b).sum())
    return inter / uni if uni else 0.0


def stability(logits: list) -> tuple[float, float]:
    """(минимальный IoU соседних кадров, минимальная площадь / площадь первого кадра)."""
    ms = [lg > 0 for lg in logits]
    a0 = float(ms[0].sum()) or 1.0
    ious = [iou(ms[i], ms[i + 1]) for i in range(len(ms) - 1)] or [1.0]
    return min(ious), min(float(m.sum()) / a0 for m in ms)


def text_depth(alphas: list, rect, scales: list[float] | None = None) -> list[float]:
    """Насколько чехол заходит на последнюю строку надписи в каждом кадре, в долях высоты строки (0 — не заходит).
    rect = [x0, верх, x1, низ, высота строки]; scales — масштаб плана в кадре (наезд Remotion от центра кадра)."""
    import numpy as np
    x0, _y0, x1, y1, lh = rect
    out = []
    for i, a in enumerate(alphas):
        s = scales[i] if scales else 1.0
        ys, xs = np.nonzero(a > 0.5)
        if not len(ys):
            out.append(0.0)
            continue
        xs2 = 540 + (xs - 540) * s
        ys2 = 960 + (ys - 960) * s
        sel = (xs2 >= x0) & (xs2 <= x1)
        top = float(ys2[sel].min()) if sel.any() else 1e9
        out.append(max(0.0, (y1 - top) / lh))
    return out


def encode(clip: Path, alphas: list, out: Path, fps: int, ff: str = "ffmpeg") -> None:
    """Альфа-видео: yuv клипа без изменений + альфа (VP9 lossless, yuva420p, теги bt709)."""
    import numpy as np
    cmd = [ff, "-y", "-v", "error", "-i", str(clip),
           "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-filter_complex", "[0:v]format=yuva420p[v];[1:v]format=gray[m];[v][m]alphamerge[o]", "-map", "[o]",
           "-c:v", "libvpx-vp9", "-lossless", "1", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0",
           "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
           "-an", str(out)]
    data = b"".join((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes() for a in alphas)
    r = subprocess.run(cmd, input=data, capture_output=True, timeout=600)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f"альфа-видео: {r.stderr.decode(errors='replace')[-200:]}")


def _key(clip: Path, box) -> str:
    h = hashlib.sha1(clip.read_bytes())
    h.update(repr(box).encode())
    return h.hexdigest()[:20]


def make(clip: Path, out: Path, color: str, fps: int, text_rect: list | None,
         st: dict, ff: str = "ffmpeg", push: list[float] | None = None) -> dict:
    """Маска чехла плана → альфа-видео. → {"ok", "why", "iou_min", "area_min", "cover", "frames", "time_s", "cached"}."""
    import numpy as np
    t0 = time.time()
    full, small = _frames(clip, ff)
    res = {"ok": False, "why": "", "frames": len(full), "cached": False}
    box = prompt_box(full[0], color)
    if box is None:
        res["why"] = "чехол на первом кадре не найден"
        return {**res, "time_s": round(time.time() - t0, 1)}
    cdir = CACHE / "matte"
    cfile = cdir / f"{_key(clip, box)}.npz"
    if cfile.exists():
        logits = list(np.load(cfile)["lg"])
        res["cached"] = True
    else:
        logits = track_logits(small, box)
        cdir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cfile, lg=np.stack(logits))
    imin, amin = stability(logits)
    res.update(iou_min=round(imin, 3), area_min=round(amin, 3))
    # маска похожа на чехол: на первом кадре площадь 50–105 % рамки подсказки
    bw, bh = box[2] - box[0], box[3] - box[1]
    fill = float((logits[0] > 0).sum()) / max(1.0, bw * bh)
    res["fill"] = round(fill, 2)
    if imin < st["iou_min"]:
        res["why"] = f"маска дрожит (IoU соседних кадров {imin:.2f} < {st['iou_min']})"
    elif amin < 0.6:
        res["why"] = f"чехол теряется в плане (площадь до {amin:.0%})"
    elif not 0.5 <= fill <= 1.05:
        res["why"] = f"маска не похожа на чехол ({fill:.0%} рамки)"
    if res["why"]:
        return {**res, "time_s": round(time.time() - t0, 1)}
    alphas = [alpha_of(lg, f) for lg, f in zip(logits, full)]
    if text_rect:
        n = len(alphas)
        s0, s1 = (push or [1.0, 1.0])[:2]
        lh = float(text_rect[4])
        dep = text_depth(alphas, text_rect, [s0 + (s1 - s0) * i / max(1, n) for i in range(n)])
        # надпись сдвигается по вертикали так, чтобы в самом глубоком кадре чехол закрывал ~40 % высоты строки
        # (чехол в плане поднимается/наклоняется — по маске видно, насколько); выше 260 px — нельзя
        dmax = max(dep)
        shift = int(round((st["depth_max"] * 0.8 - dmax) * lh))
        if text_rect[1] + shift < 260:
            shift = 260 - int(text_rect[1])
        dep = [max(0.0, d + shift / lh) for d in dep]
        res["shift"] = shift
        res["cover"] = round(max(dep), 2)                # доля высоты строки под чехлом (максимум)
        shown = sum(1 for d in dep if d > 0.05) / max(1, n)
        if max(dep) > st["depth_max"]:
            res["why"] = f"чехол закрывает {max(dep):.0%} высоты строки — надпись не читается"
        elif shown < st["show_min"]:
            res["why"] = "чехол почти не заходит на надпись — эффекта не видно"
        if res["why"]:
            return {**res, "time_s": round(time.time() - t0, 1)}
    encode(clip, alphas, out, fps, ff)
    res["ok"] = True
    return {**res, "time_s": round(time.time() - t0, 1)}


def has_vp9_alpha(ff: str = "ffmpeg") -> bool:
    exe = shutil.which(ff) or ff
    try:
        r = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30)
        return "libvpx-vp9" in r.stdout
    except Exception:                                    # noqa: BLE001
        return False
