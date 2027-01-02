"""Этап «pins»: настоящий кадр или фото с сайта → пин 1000×1500. Чехол и фон не перерисовываются."""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "remotion/public/fonts"
FONT = FONTS / "TikTokSans-500-normal.ttf"
WIDE = FONTS / "TikTokSans-500-expanded.ttf"                  # Medium 500, wdth 125 — eyebrow
W, H, SAFE, BOTTOM = 1000, 1500, 60, 120
INK, WHITE, PAPER, RED = "#121212", "#FFFFFF", "#F5F4F0", "#D30909"
BLOCK_H = 262                                                 # заголовок + подзаголовок + строка с логотипом


def rgb(x: str) -> tuple[int, int, int]:
    return tuple(int(x[i:i + 2], 16) for i in (1, 3, 5))


def contrast(a, b) -> float:
    def lum(c):
        v = [x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def load(path: Path):
    """Картинка в sRGB: встроенный профиль фото переводится, а не отбрасывается."""
    from PIL import Image, ImageCms, ImageOps
    im = ImageOps.exif_transpose(Image.open(path))
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    if icc:
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"))
    return im


def scaled(im, box, size):
    """Кроп box → size, Lanczos и лёгкая резкость (amount 0.4)."""
    from PIL import Image, ImageFilter
    return im.crop(tuple(round(v) for v in box)).resize(size, Image.LANCZOS).filter(ImageFilter.UnsharpMask(0.8, 40, 2))


def window(size, aspect: float, bbox, width: float | None = None):
    """Самый большой (или шириной width) кроп пропорции aspect (ш/в) с центром на чехле. None — чехол не помещается."""
    w, h = size
    cw = min(w, h * aspect, width or w)
    ch = cw / aspect
    x0, y0, x1, y1 = [v * s for v, s in zip(bbox, (w, h, w, h))] if bbox else (w / 2, h / 2, w / 2, h / 2)
    left = min(max((x0 + x1) / 2 - cw / 2, 0), w - cw)
    top = min(max((y0 + y1) / 2 - ch / 2, 0), h - ch)
    if bbox and (x0 < left - 1 or x1 > left + cw + 1 or y0 < top - 1 or y1 > top + ch + 1):
        return None
    return left, top, left + cw, top + ch


@lru_cache(maxsize=4)
def logo(color: str, width: int = 240):
    import cairosvg
    from PIL import Image
    f = ROOT / "pins/assets" / f"plaire-wordmark-{'white' if color == WHITE else 'black'}.svg"
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=f.read_bytes(), output_width=width))).convert("RGBA")


def fit(text: str, size: int, least: int, width: int):
    from PIL import ImageFont
    for s in range(size, least - 1, -1):
        f = ImageFont.truetype(str(FONT), s)
        if f.getlength(text) <= width:
            return f
    raise ValueError(f"не помещается в строку: {text}")


def block(im, y: int, color: str, head: str, sub: str) -> None:
    """Заголовок, подзаголовок, вордмарк слева и «• PLAIRE.EU» справа; y — верх блока, высота BLOCK_H."""
    from PIL import Image, ImageDraw, ImageFont
    d = ImageDraw.Draw(im)
    width = W - 2 * SAFE
    d.text((SAFE, y + 60), head, color, fit(head, 64, 40, width), anchor="ls")
    d.text((SAFE, y + 122), sub, color, fit(sub, 34, 26, width), anchor="ls")
    mark = logo(color)
    top = y + BLOCK_H - mark.height
    im.paste(mark, (SAFE, top), mark)
    f = ImageFont.truetype(str(WIDE), 24)
    text, gap = "PLAIRE.EU", 24 * 0.3
    x = W - SAFE - sum(f.getlength(c) + gap for c in text) + gap
    base = top + mark.height / 2 + f.getbbox("E", anchor="ls")[1] / -2
    cy = top + mark.height / 2
    dot = Image.new("L", (80, 80))                            # точка сглажена: рисуем крупно и уменьшаем
    ImageDraw.Draw(dot).ellipse((0, 0, 79, 79), 255)
    dot = dot.resize((10, 10), Image.LANCZOS)
    im.paste(rgb(RED), (round(x - 26), round(cy - 5)), dot)
    for c in text:
        d.text((x, base), c, color, f, anchor="ls")
        x += f.getlength(c) + gap


def panel(im, y: int, head: str, sub: str) -> None:
    block(im, y + 78, INK, head, sub)


def site(path: Path, variant: str, head: str, sub: str):
    """Фото с сайта 1000×1000 сверху, плашка 1000×500: A — цвет угла фото, B — бумага бренда."""
    from PIL import Image
    im = load(path)
    side = min(im.size)
    top = scaled(im, (0, 0, side, side), (W, W))
    out = Image.new("RGB", (W, H), top.getpixel((3, W - 4)) if variant == "A" else rgb(PAPER))
    out.paste(top, (0, 0))
    panel(out, W, head, sub)
    return out


def calm(im, y: int, taken) -> str | None:
    """Цвет текста для полосы y…y+BLOCK_H, если она спокойная и без чехла (taken — верх и низ чехла); иначе None."""
    import cv2
    import numpy as np
    if taken and y < taken[1] + 24 and y + BLOCK_H > taken[0] - 24:
        return None
    a = np.asarray(im.crop((0, y - 20, W, y + BLOCK_H + 20)))
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    if cv2.GaussianBlur(gray, (0, 0), 6).std() > 16 or cv2.Laplacian(gray, cv2.CV_64F).var() > 60:
        return None
    lo, hi = np.percentile(a.reshape(-1, 3), 3, axis=0), np.percentile(a.reshape(-1, 3), 97, axis=0)
    for color in (INK, WHITE):
        if min(contrast(rgb(color), lo), contrast(rgb(color), hi)) >= 4.5:
            return color
    return None


def video(path: Path, bbox, head: str, sub: str, max_up: float = 1.25, close: bool = False, plate: bool = False):
    """Стоп-кадр → (пин, вид). На весь пин, если есть спокойное место под текст; иначе кадр 1000×1000 и плашка.

    plate — сразу плашка; close — плашка и кроп поближе к чехлу (он мелкий в кадре), не крупнее max_up."""
    from PIL import Image
    im = load(path)
    box = window(im.size, W / H, bbox)
    if box and not (close or plate) and W / (box[2] - box[0]) <= max_up:
        full = scaled(im, box, (W, H))
        k = W / (box[2] - box[0])
        taken = ((bbox[1] * im.height - box[1]) * k, (bbox[3] * im.height - box[1]) * k) if bbox else None
        if taken:                                            # где чехол, неизвестно — текст поверх кадра не ставим
            for y in (H - BOTTOM - BLOCK_H, SAFE + 20):
                color = calm(full, y, taken)
                if color:
                    block(full, y, color, head, sub)
                    return full, "кадр целиком"
    near = max(W / max_up, 1.3 * max((bbox[2] - bbox[0]) * im.width, (bbox[3] - bbox[1]) * im.height)) if close else None
    box = window(im.size, 1.0, bbox, near)
    if not box:
        raise ValueError("чехол не помещается в кроп целиком")
    if W / (box[2] - box[0]) > max_up + 1e-6:
        raise ValueError("кадр мал: увеличение больше 1,25×")
    out = Image.new("RGB", (W, H), rgb(PAPER))
    out.paste(scaled(im, box, (W, W)), (0, 0))
    panel(out, W, head, sub)
    return out, "кадр + плашка"


def save(im, out: Path) -> None:
    from PIL import ImageCms
    im.save(out, "JPEG", quality=90, subsampling=0, icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
