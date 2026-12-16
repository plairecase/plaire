"""Логотип владельца для финала (владелец 16.12: «Открой в Shopify images, там много разных логотипов»).

Берём вордмарк PLAIRE из файлов магазина (публичный CDN Shopify, только чтение): тёмные буквы на белом JPEG →
альфа-маска по яркости, обрезка по буквам. В репозиторий файл не кладём — качаем при запуске; не скачался —
финал рисует векторный PLAIRE (remotion Wordmark). Цвет логотипа задаёт сцена (маска), сам PNG — белый.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path


def alpha_from_white(img):
    """BGR/серый с тёмным логотипом на белом → RGBA (белый цвет, альфа = темнота), обрезка по логотипу."""
    import cv2
    import numpy as np
    g = img if img.ndim == 2 else cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
    a = np.clip((235.0 - g.astype(np.float32)) / 175.0, 0, 1)
    ys, xs = np.where(a > 0.05)
    if len(xs) == 0:
        return None
    pad = 4
    y0, y1 = max(0, ys.min() - pad), min(a.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(a.shape[1], xs.max() + pad + 1)
    a = a[y0:y1, x0:x1]
    out = np.zeros((*a.shape, 4), np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = (a * 255).round().astype(np.uint8)
    return out


def fetch(url: str, out: Path, timeout: float = 20.0) -> dict | None:
    """URL → out (PNG с альфой). {"path", "aspect"} или None (нет сети / не картинка / пусто)."""
    import cv2
    import numpy as np
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "plaire-autoedit"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(8_000_000)
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return None
        rgba = alpha_from_white(img)
        if rgba is None or rgba.shape[1] < 200:
            return None
        out.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out), rgba)
        return {"path": out, "aspect": round(rgba.shape[0] / rgba.shape[1], 4)}
    except Exception as e:                                   # noqa: BLE001 — финал с векторным логотипом
        print(f"  логотип не скачался ({type(e).__name__}) — финал с векторным PLAIRE", flush=True)
        return None
