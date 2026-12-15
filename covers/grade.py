"""Обработка кадра обложки (covers v3 §4 C/B/L/M, §5).

Чехол не трогаем: никакой дорисовки и замены, цвет на маске чехла остаётся исходным (средний ΔE2000 ≤ 3).
Разрешено: лёгкая резкость при увеличении (unsharp ≤ 0.6). Свет и фон — только на фоне и окружении через маски;
блик L2 — единственный эффект на чехле, он только осветляет (screen ≤ 18 %). Всё детерминировано (seed рецепта).
Холст 1080×1920. Маски считаются в рабочем разрешении 1080×1920 полного кадра 9:16, кадр — в полном разрешении.
"""
from __future__ import annotations

import os
import random
from pathlib import Path

W, H = 1080, 1920
MAX_ZOOM = 1.5
PAPER, SURFACE, STONE = (0xF5, 0xF4, 0xF0), (0xFF, 0xFF, 0xFF), (0xE7, 0xE2, 0xDA)
DARK_IN, DARK_OUT = (0x2A, 0x27, 0x24), (0x0B, 0x0B, 0x0B)

# кадрирование: ширина чехла (доля холста), центр по x, центр по y (диапазон)
CROP = {"C1": ((0.55, 0.65), 0.50, (0.50, 0.58)),
        "C2": ((0.70, 0.85), 0.50, (0.48, 0.62)),
        "C3": ((0.30, 0.40), 0.50, (0.52, 0.68)),
        "C4": ((0.38, 0.48), 0.68, (0.50, 0.64))}
CROP_T3 = (0.27, 0.40)            # с нижней плиткой T3 чехол выше плитки


# Real-ESRGAN для апскейла (движки качества, этап C §4.3): включает covers.run по config.quality
ESR = {"on": False}


class Infeasible(Exception):
    """Рецепт не подходит этому кадру (это не попытка — просто берём следующий рецепт)."""


# ---------------------------------------------------------------- цвет
def _srgb_to_lab(img_bgr_u8):
    import cv2
    return cv2.cvtColor(img_bgr_u8.astype("float32") / 255.0, cv2.COLOR_BGR2LAB)   # L 0..100


def delta_e2000(lab1, lab2):
    """CIEDE2000 по пикселям (массивы N×3, L* a* b*)."""
    import numpy as np
    L1, a1, b1 = lab1[:, 0], lab1[:, 1], lab1[:, 2]
    L2, a2, b2 = lab2[:, 0], lab2[:, 1], lab2[:, 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cb ** 7 / (Cb ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hsum = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) > 180, (hsum + 360) / 2, hsum / 2)
    hbp = np.where(C1p * C2p == 0, hsum, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dtheta = 30 * np.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def case_delta_e(ref_bgr, out_bgr, case, exclude=None) -> float:
    """Средний ΔE2000 на маске чехла (без края 3 px и без исключённых зон: блик L2, точка выноски).
    Оба кадра слегка размыты — зерно и шум не считаются изменением цвета."""
    import cv2
    import numpy as np
    m = cv2.erode((case > 0.5).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    if exclude is not None:
        m &= ~exclude
    if m.sum() < 200:
        return 0.0
    a = _srgb_to_lab(cv2.GaussianBlur(ref_bgr, (0, 0), 1.5))[m]
    b = _srgb_to_lab(cv2.GaussianBlur(out_bgr, (0, 0), 1.5))[m]
    return float(delta_e2000(a, b).mean())


def clipping(img_bgr, case) -> float:
    m = case > 0.5
    px = img_bgr[m]
    if not len(px):
        return 0.0
    return float(((px.max(axis=1) >= 254) | (px.max(axis=1) <= 1)).mean())


# ---------------------------------------------------------------- геометрия
def _bbox(mask):
    import numpy as np
    ys, xs = np.nonzero(mask > 0.5)
    if not len(xs):
        raise Infeasible("пустая маска")
    return float(xs.min()), float(ys.min()), float(xs.max() + 1 - xs.min()), float(ys.max() + 1 - ys.min())


def plan_geometry(recipe: dict, case_w, fg_touch: list[str], text_bottom: float = 0.0, side: str = "right",
                  min_area: float = 0.0) -> dict:
    """Масштаб s (пикселей холста на пиксель рабочего кадра) и начало окна (ox, oy) в рабочих координатах.

    case_w — маска чехла в рабочем кадре 1080×1920. Для B1/B5 окно не выходит за кадр (1 ≤ s ≤ 1.5);
    для B2–B4 вырез ставится свободно (s ≤ 1.5), а край, которым объект упирается в кадр (рука снизу), прижимается
    к тому же краю холста. text_bottom — нижняя граница текста сверху (чехол ниже неё на 40 px)."""
    C, B, T = recipe["C"], recipe["B"], recipe["T"]
    bx, by, bw, bh = _bbox(case_w)
    (w_lo, w_hi), cx_t, cy_rng = CROP[C]
    if C == "C4" and side == "left":
        cx_t = 1 - cx_t
    if T == "T3":
        cy_rng = CROP_T3
    free = B in ("B2", "B3", "B4")
    if free and len(fg_touch) > 1:
        raise Infeasible("объект упирается в два края кадра — вырезать нельзя")
    if B == "B4" and fg_touch:
        raise Infeasible("B4 — вырез без руки у края")
    best = None
    steps = 9
    case_px = float((case_w > 0.5).sum())
    small = 0
    for k in range(steps):
        w_t = w_lo + (w_hi - w_lo) * k / (steps - 1)
        s = w_t * W / bw
        if s > MAX_ZOOM + 1e-6 or (not free and s < 1.0 - 1e-6):
            continue
        if min_area and case_px * s * s / (W * H) < min_area:      # площадь чехла (C1/C2 ≥ 18 %)
            small += 1
            continue
        for cy_t in (sum(cy_rng) / 2, cy_rng[0], cy_rng[1]):
            # начало окна так, чтобы центр чехла встал в цель
            ox = bx + bw / 2 - cx_t * W / s
            oy = by + bh / 2 - cy_t * H / s
            if not free:
                ox = min(max(ox, 0.0), W - W / s)
                oy = min(max(oy, 0.0), H - H / s)
            else:
                if "bottom" in fg_touch:
                    oy = H - H / s
                if "top" in fg_touch:
                    oy = 0.0
                if "left" in fg_touch:
                    ox = 0.0
                if "right" in fg_touch:
                    ox = W - W / s
            cx = (bx + bw / 2 - ox) * s / W
            cy = (by + bh / 2 - oy) * s / H
            top = (by - oy) * s
            bottom = (by + bh - oy) * s
            err = abs(cx - cx_t) * 2 + (0 if cy_rng[0] - 0.005 <= cy <= cy_rng[1] + 0.005 else
                                       min(abs(cy - cy_rng[0]), abs(cy - cy_rng[1])) * 4)
            if text_bottom and top < text_bottom + 40:
                err += (text_bottom + 40 - top) / 100
            if bottom > H - 24 and not ("bottom" in fg_touch and free):
                err += 1
            cand = (err, abs(w_t - sum((w_lo, w_hi)) / 2), {"s": s, "ox": ox, "oy": oy, "cx": cx, "cy": cy,
                                                            "w": w_t, "top": top, "bottom": bottom})
            if best is None or cand[:2] < best[:2]:
                best = cand
    if best is None:
        if small:
            raise Infeasible(f"{C}: чехол меньше {min_area:.0%} площади даже при увеличении")
        raise Infeasible(f"{C}: нужное увеличение вне {'1.0' if not free else '0'}–1.5× (чехол {bw / W:.0%} ширины кадра)")
    err, _, g = best
    if err > 0.12:
        raise Infeasible(f"{C}/{T}: чехол не встаёт в нужное место (центр {g['cx']:.2f}, {g['cy']:.2f})")
    g["zoom"] = g["s"]
    return g


def _place(img, s: float, ox: float, oy: float, src_w: int, interp_up=None, border=0):
    """Кадр (любое разрешение 9:16) → холст 1080×1920: масштаб s относительно рабочих 1080 px, сдвиг (ox, oy)."""
    import cv2
    import numpy as np
    f = W / img.shape[1]                                 # рабочих px на px кадра
    k = s * f
    M = np.float32([[k, 0, -ox * s], [0, k, -oy * s]])
    interp = cv2.INTER_LANCZOS4 if k > 1.0 else cv2.INTER_AREA
    if k < 1.0:                                          # сначала честное уменьшение, потом сдвиг
        small = cv2.resize(img, (max(1, round(img.shape[1] * k)), max(1, round(img.shape[0] * k))),
                           interpolation=cv2.INTER_AREA)
        M = np.float32([[1, 0, -ox * s], [0, 1, -oy * s]])
        return cv2.warpAffine(small, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                              borderValue=border)
    return cv2.warpAffine(img, M, (W, H), flags=interp_up or interp, borderMode=cv2.BORDER_CONSTANT,
                          borderValue=border)


# ---------------------------------------------------------------- фон, свет, настроение
def _vgrad(top, bottom):
    import numpy as np
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    a = np.array(top[::-1], np.float32)[None, None, :]       # RGB → BGR
    b = np.array(bottom[::-1], np.float32)[None, None, :]
    return np.broadcast_to(a * (1 - t) + b * t, (H, W, 3)).copy()


def _radial(cx, cy, inner, outer, r):
    import numpy as np
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.clip(np.hypot(xx - cx, yy - cy) / r, 0, 1)[..., None]
    a = np.array(inner[::-1], np.float32)
    b = np.array(outer[::-1], np.float32)
    return a * (1 - d) + b * d


def _mood(bg, M: str, rng):
    """Настроение цвета — только на фоне: M1 тёплая бумага, M2 нейтральный белый, M3 глубокая ночь, M4 камень."""
    import cv2
    import numpy as np
    lab = cv2.cvtColor(np.clip(bg / 255, 0, 1).astype(np.float32), cv2.COLOR_BGR2LAB)
    if M == "M1":
        lab[..., 1] = lab[..., 1] * 0.85 + 0.0 * 0.15
        lab[..., 2] = lab[..., 2] * 0.85 + 6.0 * 0.15 + 1.0
    elif M == "M2":
        lab[..., 1:] *= 0.75
    elif M == "M4":
        lab[..., 1] = lab[..., 1] * 0.85 + 1.0 * 0.15
        lab[..., 2] = lab[..., 2] * 0.85 + 5.0 * 0.15
        lab[..., 0] = lab[..., 0] * 0.96 + 90 * 0.04
    elif M == "M3":
        lab[..., 0] *= 0.9
        lab[..., 1:] *= 0.9
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255, 0, 255)


def _blinds(rng):
    import cv2
    import numpy as np
    ang = np.radians(rng.uniform(20, 35))
    period = rng.uniform(70, 110)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx * np.sin(ang) + yy * np.cos(ang)
    stripe = (np.sin(u / period * 2 * np.pi) > 0.15).astype(np.float32)
    stripe = cv2.GaussianBlur(stripe, (0, 0), 9)
    fade = np.clip((xx / W) * 1.2 - 0.1, 0, 1)            # тени «от окна» сбоку
    return stripe * fade                                   # 0..1


def _contact_shadow(alpha, rng, strength=0.35):
    """Мягкая эллипсная тень снизу по форме маски + тень от самой маски (без «парящего» чехла)."""
    import cv2
    import numpy as np
    ys, xs = np.nonzero(alpha > 0.5)
    if not len(xs):
        return np.zeros((H, W), np.float32)
    x0, x1, y1 = xs.min(), xs.max(), ys.max()
    sh = np.zeros((H, W), np.float32)
    cv2.ellipse(sh, (int((x0 + x1) / 2), int(min(H - 4, y1 - 4))), (int((x1 - x0) * 0.46), max(6, int((x1 - x0) * 0.05))),
                0, 0, 360, 1.0, -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 14) * strength
    drop = cv2.GaussianBlur(np.roll(alpha, 14, axis=0), (0, 0), 26) * strength * 0.5
    return np.clip(sh + drop, 0, 0.6)


def _esrgan(src_full, s: float, ox: float, oy: float, base, case, upscaler: str):
    """Апскейл видимого окна кадра Real-ESRGAN ×2 и уменьшение на холст; смесь с обычным апскейлом (ESR["mix"]).
    Проверки render.upscale.check (цвет, «пластик», артефакты) не прошли — обычный апскейл, причина в отчёт."""
    import cv2
    import numpy as np
    import time
    from render import upscale as up
    if ESR.get("spent", 0.0) >= ESR.get("budget_s", 150.0):
        return base, upscaler, "Real-ESRGAN: лимит времени обложек исчерпан — обычный апскейл"
    t0 = time.time()
    try:
        sw = src_full.shape[1]
        f = sw / W                                       # px исходника на рабочий px
        x0 = max(0, int(ox * f) - 16)
        y0 = max(0, int(oy * f) - 16)
        x1 = min(sw, int((ox + W / s) * f) + 16)
        y1 = min(src_full.shape[0], int((oy + H / s) * f) + 16)
        win = up.upscale2(np.ascontiguousarray(src_full[y0:y1, x0:x1]))
        ESR["spent"] = ESR.get("spent", 0.0) + time.time() - t0
        k = s / f / 2                                    # холст px на px апскейла
        tx, ty = (x0 / f - ox) * s, (y0 / f - oy) * s
        if k < 1.0:
            small = cv2.resize(win, (max(1, round(win.shape[1] * k)), max(1, round(win.shape[0] * k))),
                               interpolation=cv2.INTER_AREA)
            M = np.float32([[1, 0, tx], [0, 1, ty]])
        else:
            small, M = win, np.float32([[k, 0, tx], [0, k, ty]])
        placed = cv2.warpAffine(small, M, (W, H), flags=cv2.INTER_LINEAR if k < 1.0 else cv2.INTER_LANCZOS4,
                                borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        ok, why, info = up.check(placed, base, case, ESR)
        if not ok:
            return base, upscaler, why
        mix = float(ESR.get("mix", 0.6))
        out = np.clip(placed * mix + base * (1 - mix), 0, 255)
        cdir = os.environ.get("PLAIRE_QCMP_DIR")
        if cdir:                                         # тест «до/после»: чехол крупно — обычный апскейл | Real-ESRGAN
            bx, by, bw, bh = _bbox(case)
            side = int(min(max(bw, bh) * 1.1, 900))
            cx, cy = bx + bw // 2, by + bh // 2
            xa, ya = max(0, min(W - side, cx - side // 2)), max(0, min(H - side, cy - side // 2))
            pair = np.hstack([base[ya:ya + side, xa:xa + side], out[ya:ya + side, xa:xa + side]]).astype(np.uint8)
            n = len(list(Path(cdir).glob("q_cover_*.jpg")))
            cv2.imwrite(str(Path(cdir) / f"q_cover_{n}.jpg"), cv2.resize(pair, (1080, 540)),
                        [cv2.IMWRITE_JPEG_QUALITY, 92])
        return out, "esrgan", f"Real-ESRGAN ×2 (доля {mix:.0%}, ΔE {info['de']}, фактура {info['texture']}×)"
    except Exception as e:                               # noqa: BLE001 — нет torch/весов/памяти: обычный апскейл
        return base, upscaler, f"Real-ESRGAN не сработал: {str(e)[:120]}"


def compose(src_full, mk: dict, recipe: dict, seed: int, geo: dict) -> dict:
    """Обработанный кадр без текста и графики. → {"img" (BGR u8), "ref" (кадр без обработки — для ΔE),
    "case", "fg" (маски на холсте), "sweep" (зона блика L2), "case_box", "upscale"}."""
    import cv2
    import numpy as np
    rng = random.Random(seed)
    B, L, M = recipe["B"], recipe["L"], recipe["M"]
    s, ox, oy = geo["s"], geo["ox"], geo["oy"]
    upscale = s * W / src_full.shape[1]
    if upscale > MAX_ZOOM + 1e-6:
        raise Infeasible(f"апскейл {upscale:.2f}× > 1.5×")
    sharp = _place(src_full, s, ox, oy, src_full.shape[1]).astype(np.float32)
    case = np.clip(_place(mk["case"], s, ox, oy, W).astype(np.float32), 0, 1)
    fg = np.clip(_place(mk["fg"], s, ox, oy, W).astype(np.float32), 0, 1)
    fg = np.maximum(fg, case)
    ref = sharp.copy()
    upscaler, esr_note = "lanczos" if upscale > 1.05 else "", ""
    if upscale > 1.05:                                   # лёгкая резкость после апскейла (unsharp ≤ 0.6)
        blur = cv2.GaussianBlur(sharp, (0, 0), 1.2)
        sharp = np.clip(sharp + 0.5 * (sharp - blur), 0, 255)
        if ESR.get("on"):
            sharp, upscaler, esr_note = _esrgan(src_full, s, ox, oy, sharp, case, upscaler)
    a = fg[..., None]
    cxp, cyp = geo["cx"] * W, geo["cy"] * H
    bx, by, bw, bh = _bbox(case)
    # --- фон
    if B == "B1":
        bg = cv2.GaussianBlur(sharp, (0, 0), rng.uniform(6, 14))
        bg = _mood(bg, M, rng)
    elif B == "B5":
        bg = cv2.GaussianBlur(sharp, (0, 0), rng.uniform(20, 28))
        hi = np.clip((bg - 150) * 1.6, 0, 255)               # боке: яркие точки расплываются кругами
        bg = np.clip(bg + cv2.GaussianBlur(hi, (0, 0), 10) * 0.35, 0, 255)
        bg = _mood(bg, "M3", rng) * rng.uniform(0.55, 0.65)
        lum = lambda x: float((x[..., 0] * 0.114 + x[..., 1] * 0.587 + x[..., 2] * 0.299).mean())  # noqa: E731
        if lum(sharp[case > 0.5]) <= lum(bg[(fg < 0.1)]):
            raise Infeasible("B5: чехол не ярче затемнённого фона")
    elif B == "B2":
        bg = _vgrad(SURFACE, PAPER) if M == "M1" else _vgrad(SURFACE, (0xF8, 0xF8, 0xF7))
    elif B == "B3":
        bg = _radial(cxp, cyp, DARK_IN, DARK_OUT, max(W, H) * 0.75)
    elif B == "B4":
        bg = np.empty((H, W, 3), np.float32)
        bg[:] = np.array(STONE[::-1], np.float32)
        tw, th = min(bw * 1.42, 900), bh * 1.42
        x0, y0 = int(cxp - tw / 2), int(by + bh / 2 - th / 2)
        tile = np.zeros((H, W), np.uint8)
        r = 24
        cv2.rectangle(tile, (x0 + r, y0), (int(x0 + tw) - r, int(y0 + th)), 255, -1)
        cv2.rectangle(tile, (x0, y0 + r), (int(x0 + tw), int(y0 + th) - r), 255, -1)
        for cx_, cy_ in ((x0 + r, y0 + r), (int(x0 + tw) - r, y0 + r), (x0 + r, int(y0 + th) - r),
                         (int(x0 + tw) - r, int(y0 + th) - r)):
            cv2.circle(tile, (cx_, cy_), r, 255, -1, lineType=cv2.LINE_AA)
        t = (tile.astype(np.float32) / 255)[..., None]
        bg = bg * (1 - t) + 255 * t
    else:
        raise Infeasible(f"нет фона {B}")
    if B in ("B2", "B4"):                                # контактная тень
        bg = bg * (1 - _contact_shadow(fg, rng)[..., None])
    elif B == "B3":
        bg = bg * (1 - _contact_shadow(fg, rng, 0.5)[..., None])
    # --- свет (на фоне)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if L == "L1":
        g = 1.07 - 0.15 * np.clip((xx / W * 0.4 + yy / H * 0.6), 0, 1)
        bg = bg * g[..., None]
    elif L == "L4":
        spot = np.exp(-(((xx - cxp) / (bw * 0.9)) ** 2 + ((yy - (by + bh * 0.85)) / (bh * 0.75)) ** 2))
        vig = rng.uniform(0.15, 0.25)
        d = np.clip(np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)) - 0.55, 0, 1) / 0.85
        bg = bg * (1 + 0.14 * spot)[..., None] * (1 - vig * d)[..., None]
    elif L == "L5":
        bg = bg * (1 - rng.uniform(0.08, 0.12) * _blinds(rng))[..., None]
    out = bg * (1 - a) + sharp * a
    # --- контурный свет L3 (снаружи края, без ореола внутри маски)
    if L == "L3":
        ring = cv2.GaussianBlur(cv2.dilate((fg > 0.5).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
                                - (fg > 0.5).astype(np.float32), (0, 0), 4)
        ring = np.clip(ring, 0, 1) * (1 - a[..., 0]) * 0.45
        out = out + (np.array((205, 225, 240), np.float32) - out) * ring[..., None]
    # --- блик L2 (единственный эффект на чехле: screen ≤ 18 %)
    sweep = np.zeros((H, W), np.float32)
    if L == "L2":
        ang = np.radians(rng.uniform(25, 35))
        width = rng.uniform(0.08, 0.12) * W
        off = rng.uniform(-0.2, 0.2) * bw
        u = (xx - cxp - off) * np.cos(ang) + (yy - cyp) * np.sin(ang)
        sweep = np.exp(-(u / (width / 2)) ** 2) * 0.18 * case
        out = 255 - (255 - out) * (1 - sweep[..., None])
    # --- зерно 2–3 % по всему кадру (вырезанный чехол и фон — одно фото)
    nrng = np.random.default_rng(seed)
    grain = nrng.normal(0, rng.uniform(0.02, 0.03) * 255 * 0.5, (H, W)).astype(np.float32)
    out = out + cv2.GaussianBlur(grain, (0, 0), 0.6)[..., None]
    img = np.clip(out, 0, 255).astype(np.uint8)
    ref_u8 = np.clip(ref, 0, 255).astype(np.uint8)
    # зерно и резкость не создают на чехле новых провалов/пересветов: там, где исходник не в 0/255, — и мы нет
    on_case = (case > 0.5)[..., None]
    img = np.where(on_case & (ref_u8 > 1), np.maximum(img, 2), img)
    img = np.where(on_case & (ref_u8 < 254), np.minimum(img, 253), img).astype(np.uint8)
    return {"img": img, "ref": ref_u8, "case": case, "fg": fg,
            "sweep": sweep > 0.01, "case_box": [bx, by, bw, bh], "obj_box": list(_bbox(fg)),
            "upscale": round(upscale, 3), "upscaler": upscaler, "esr_note": esr_note}
