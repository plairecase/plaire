"""Real-ESRGAN ×2 для стоп-кадров обложек (движки качества, этап C §4.3). В видео не применяется.

Модель RealESRGAN_x2plus (BSD-3, xinntao/Real-ESRGAN), PyTorch CPU. Архитектура RRDBNet описана здесь же
(без basicsr/realesrgan — их зависимости ломаются на новых torchvision). Веса скачиваются при первом запуске
из релиза на GitHub в кэш (~/.cache/plaire/esrgan), в репозиторий не попадают.

Защита: результат сравнивается с обычным апскейлом (lanczos + лёгкая резкость) на чехле —
ΔE среднего цвета ≤ 2 (цвет не меняем) и «фактура» (дисперсия лапласиана) не беднее 0.7× и не богаче 3×
(«пластик» / артефакты) — иначе берётся обычный апскейл, причина в отчёт.
"""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth"
SHA256 = "49fafd45f8fd7aa8d31ab2a22d14d91b536c34494a5cfe31eb5d89c2fa266abb"
CACHE = Path(os.environ.get("PLAIRE_CACHE") or Path.home() / ".cache" / "plaire") / "esrgan"
TILE, PAD = 256, 12                 # плитки входа (после pixel-unshuffle — 128 px): память и скорость на CPU
_model = {}
_memo: dict = {}


def settings(cfg: dict | None) -> dict:
    q = (cfg or {}).get("quality") or {}
    return {"on": bool(q.get("enabled", True)) and bool(q.get("esrgan_stills", True)),
            "texture_lo": float(q.get("esrgan_texture_lo", 0.7)), "texture_hi": float(q.get("esrgan_texture_hi", 3.0)),
            "max_de": float(q.get("esrgan_max_de", 2.0))}


def available() -> bool:
    if os.environ.get("PLAIRE_NO_ESRGAN"):
        return False
    import importlib.util
    return importlib.util.find_spec("torch") is not None


def _net():
    import torch
    from torch import nn
    from torch.nn import functional as F

    class RDB(nn.Module):
        def __init__(self, f=64, g=32):
            super().__init__()
            self.conv1 = nn.Conv2d(f, g, 3, 1, 1)
            self.conv2 = nn.Conv2d(f + g, g, 3, 1, 1)
            self.conv3 = nn.Conv2d(f + 2 * g, g, 3, 1, 1)
            self.conv4 = nn.Conv2d(f + 3 * g, g, 3, 1, 1)
            self.conv5 = nn.Conv2d(f + 4 * g, f, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            x1 = self.lrelu(self.conv1(x))
            x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
            x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
            x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
            x5 = self.conv5(torch.cat((x, x1, x2, x3, x4), 1))
            return x5 * 0.2 + x

    class RRDB(nn.Module):
        def __init__(self, f=64, g=32):
            super().__init__()
            self.rdb1, self.rdb2, self.rdb3 = RDB(f, g), RDB(f, g), RDB(f, g)

        def forward(self, x):
            return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):
        """RRDBNet scale=2 (как в Real-ESRGAN): pixel-unshuffle ×2 → 23 RRDB → два ×2 апсемпла."""
        def __init__(self, f=64, blocks=23, g=32):
            super().__init__()
            self.conv_first = nn.Conv2d(3 * 4, f, 3, 1, 1)
            self.body = nn.Sequential(*[RRDB(f, g) for _ in range(blocks)])
            self.conv_body = nn.Conv2d(f, f, 3, 1, 1)
            self.conv_up1 = nn.Conv2d(f, f, 3, 1, 1)
            self.conv_up2 = nn.Conv2d(f, f, 3, 1, 1)
            self.conv_hr = nn.Conv2d(f, f, 3, 1, 1)
            self.conv_last = nn.Conv2d(f, 3, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            feat = self.conv_first(F.pixel_unshuffle(x, 2))
            feat = feat + self.conv_body(self.body(feat))
            feat = self.lrelu(self.conv_up1(F.interpolate(feat, scale_factor=2, mode="nearest")))
            feat = self.lrelu(self.conv_up2(F.interpolate(feat, scale_factor=2, mode="nearest")))
            return self.conv_last(self.lrelu(self.conv_hr(feat)))

    return RRDBNet()


def weights() -> Path:
    """Веса из кэша; нет — скачать из релиза GitHub и проверить SHA-256."""
    p = CACHE / "RealESRGAN_x2plus.pth"
    if p.exists() and p.stat().st_size > 60_000_000:
        return p
    import urllib.request
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".part")
    urllib.request.urlretrieve(URL, tmp)
    h = hashlib.sha256(tmp.read_bytes()).hexdigest()
    if h != SHA256:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("Real-ESRGAN: контрольная сумма весов не совпала")
    tmp.replace(p)
    return p


def model():
    if "m" not in _model:
        import torch
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        net = _net()
        sd = torch.load(weights(), map_location="cpu", weights_only=True)
        sd = sd.get("params_ema") or sd.get("params") or sd
        net.load_state_dict(sd, strict=True)
        net.eval()
        _model["m"] = net
    return _model["m"]


def upscale2(img_bgr):
    """BGR u8 → BGR u8 ×2 (плитками с перекрытием). Повтор того же кадра — из памяти."""
    import numpy as np
    import torch
    key = hashlib.sha1(img_bgr.tobytes()).hexdigest()
    if key in _memo:
        return _memo[key]
    net = model()
    h, w = img_bgr.shape[:2]
    x = torch.from_numpy(img_bgr[..., ::-1].astype(np.float32) / 255.0).permute(2, 0, 1)[None]
    out = np.zeros((h * 2, w * 2, 3), np.float32)
    with torch.inference_mode():
        for y0 in range(0, h, TILE):
            for x0 in range(0, w, TILE):
                y1, x1 = min(h, y0 + TILE), min(w, x0 + TILE)
                py0, px0 = max(0, y0 - PAD), max(0, x0 - PAD)
                py1, px1 = min(h, y1 + PAD), min(w, x1 + PAD)
                # pixel-unshuffle требует чётных сторон
                py1 -= (py1 - py0) % 2
                px1 -= (px1 - px0) % 2
                t = net(x[:, :, py0:py1, px0:px1]).clamp_(0, 1)[0].permute(1, 2, 0).numpy()
                oy, ox = (y0 - py0) * 2, (x0 - px0) * 2
                out[y0 * 2:y1 * 2, x0 * 2:x1 * 2] = t[oy:oy + (y1 - y0) * 2, ox:ox + (x1 - x0) * 2]
    res = (out[..., ::-1] * 255.0 + 0.5).clip(0, 255).astype(np.uint8)
    if len(_memo) > 4:
        _memo.clear()
    _memo[key] = res
    return res


def texture(img, mask) -> float:
    """Дисперсия лапласиана яркости внутри маски (мера мелкой фактуры)."""
    import cv2
    import numpy as np
    g = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    lap = cv2.Laplacian(g, cv2.CV_32F, ksize=3)
    m = mask > 0.5
    return float(lap[m].var()) if m.sum() > 100 else float(lap.var())


def mean_de(a, b, mask) -> float:
    """ΔE76 средних Lab двух кадров внутри маски."""
    import cv2
    import numpy as np
    m = mask > 0.5
    if m.sum() < 100:
        m = np.ones(mask.shape, bool)
    la = cv2.cvtColor(np.clip(a, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)[m].mean(0)
    lb = cv2.cvtColor(np.clip(b, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)[m].mean(0)
    d = (la - lb) * np.array([100 / 255, 1, 1], np.float32)
    return float(np.sqrt((d * d).sum()))


def check(esr, base, mask, st: dict) -> tuple[bool, str, dict]:
    """esr — апскейл Real-ESRGAN, base — обычный (lanczos + резкость), оба на холсте. → (годен, почему, цифры)."""
    de = mean_de(esr, base, mask)
    tb = texture(base, mask)
    ratio = texture(esr, mask) / tb if tb > 1e-6 else 1.0
    info = {"de": round(de, 2), "texture": round(ratio, 2)}
    if de > st["max_de"]:
        return False, f"Real-ESRGAN меняет цвет (ΔE {de:.1f} > {st['max_de']:.0f})", info
    if ratio < st["texture_lo"]:
        return False, f"Real-ESRGAN сглаживает фактуру («пластик», {ratio:.2f}×)", info
    if ratio > st["texture_hi"]:
        return False, f"Real-ESRGAN даёт артефакты фактуры ({ratio:.2f}×)", info
    return True, "", info


def timed(img_bgr) -> tuple[object, float]:
    t = time.time()
    return upscale2(img_bgr), time.time() - t
