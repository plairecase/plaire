"""Общее для фильмов «съёмка + 3D» (hybrid_film.py, kinetic.py): шрифт бренда, строка и логотип как маски, плавность,
лёгкая копия готового ролика."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "remotion" / "public" / "fonts"
LOGO = ROOT / "remotion" / "public" / "brand_logo" / "plaire.png"
FPS = 30


def font(size: int, weight: int = 600):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / f"TikTokSans-{weight}-normal.ttf"), size)


def text_mask(text: str, size: int, weight: int = 600, track: float = -0.012) -> np.ndarray:
    """Строка → маска 0–1 (высота = 1.3 размера шрифта, базовая линия на 0.95), разрядка в долях размера."""
    from PIL import Image, ImageDraw
    f = font(size, weight)
    adv, x = [], 0.0
    for i, c in enumerate(text):
        adv.append(x)
        nxt = text[i:i + 2]
        x += (f.getlength(nxt) - f.getlength(nxt[1:]) if len(nxt) == 2 else f.getlength(c)) + track * size
    im = Image.new("L", (int(math.ceil(x + size * 0.1)), int(round(size * 1.3))), 0)
    d = ImageDraw.Draw(im)
    for c, a in zip(text, adv):
        d.text((a, size * 0.95), c, font=f, fill=255, anchor="ls")
    return np.asarray(im, np.float32) / 255.0


def logo_mask(width: int) -> np.ndarray:
    from PIL import Image
    im = Image.open(LOGO).convert("RGBA").split()[-1]
    im = im.crop(im.getbbox())
    return np.asarray(im.resize((width, int(round(width * im.size[1] / im.size[0]))), Image.LANCZOS), np.float32) / 255


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def small(src: Path, out: Path, mbytes: float = 6.5, seconds: float | None = None) -> Path:
    """Лёгкая копия не больше mbytes (два прохода): показать в чате и проверить глазами — мастер весит втрое больше."""
    seconds = seconds or cv2.VideoCapture(str(src)).get(cv2.CAP_PROP_FRAME_COUNT) / FPS
    kbit = int(mbytes * 8000 * 0.97 / seconds - 160)
    log = out.with_suffix("")
    base = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kbit}k",
            "-pix_fmt", "yuv420p", "-passlogfile", str(log)]
    subprocess.run(base + ["-pass", "1", "-an", "-f", "null", "-"], check=True)
    subprocess.run(base + ["-pass", "2", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)
    for p in out.parent.glob(log.name + "-0.log*"):
        p.unlink()
    return out
