"""Монтаж фильма: кадры рендера + титры + звук физики → mp4 1080×1920.

Титры двух видов: счётчик падений в верхней безопасной зоне (число растёт с каждым ударом) и надписи, «напечатанные»
на камне, — они лежат в сцене и двигаются вместе с камерой (проекция той же камерой, что и рендер, смаз движения —
тот же). Логотип только проявляется, без наезда. Тексты — английские, без обещаний и цифр, которых нет в кадре:
чехлов в сцене ровно столько, сколько показывает счётчик.
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from render3d import domino, domino_film as scene

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "remotion" / "public" / "fonts"
LOGO = ROOT / "remotion" / "public" / "brand_logo" / "plaire.png"
W, H, FPS = scene.W, scene.H, scene.FPS
INK = np.array([34, 20, 12], np.float32)                            # тёмный кофе — на светлом небе и камне
COGNAC = np.array([134, 62, 26], np.float32)
PAINT = np.array([0.20, 0.13, 0.095], np.float32)                   # «краска» на камне: умножение, фактура остаётся
PAINT_N = np.array([0.66, 0.33, 0.16], np.float32)                  # цифра счётчика — коньяк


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


def fade(t: float, a: float, b: float, up: float = 0.13, down: float = 0.13) -> float:
    """Видимость: появление с a за up, уход к b за down (секунды)."""
    if t < a or t >= b:
        return 0.0
    return min(ease((t - a) / up) if up > 0 else 1.0, 1 - ease((t - b + down) / down) if down > 0 else 1.0)


# ------------------------------------------------------------------ надписи на камне
class Camera:
    def __init__(self, film: dict):
        self.P, self.T, self.L, self.k = scene.camera_path(film, len(film["pos"]), dense=True)

    def at(self, t: float):
        x = min(max(t * FPS * self.k, 0), len(self.P) - 1.001)
        i, u = int(x), x - int(x)
        return tuple(a[i] * (1 - u) + a[i + 1] * u for a in (self.P, self.T, self.L))

    def project(self, t: float, pts: np.ndarray) -> np.ndarray:
        P, T, L = self.at(t)
        d = (T - P) / np.linalg.norm(T - P)
        r = np.cross(d, [0, 0, 1])
        r /= np.linalg.norm(r)
        u = np.cross(r, d)
        q = np.asarray(pts, float) - P
        z = q @ d
        s = H / (36.0 / L)
        return np.stack([W / 2 + (q @ r) / z * s, H / 2 - (q @ u) / z * s], -1)


_MIPS: dict = {}


def _mip(mask: np.ndarray, want: float) -> np.ndarray:
    """Маска, уменьшенная вдвое сколько нужно, чтобы на экране не было ряби (ширина ≤ 1.7 от видимой)."""
    k, m = 0, mask
    while m.shape[1] > 1.7 * want and min(m.shape) > 8:
        k += 1
        key = (id(mask), k)
        if key not in _MIPS:
            _MIPS[key] = (mask, cv2.resize(m, (max(m.shape[1] // 2, 1), max(m.shape[0] // 2, 1)),
                                           interpolation=cv2.INTER_AREA))
        m = _MIPS[key][1]
    return m


def printed(cam: Camera, t: float, mask: np.ndarray, center, width: float, angle: float, stretch: float = 1.0
            ) -> np.ndarray:
    """Маска, лежащая на столе: центр и ширина — см, angle — поворот строки, stretch — вытянутость вглубь.
    Смаз — среднее по затвору (полкадра, как в рендере), отсчётов столько, чтобы не было «призраков»."""
    h, w = mask.shape
    a = math.radians(angle)
    ex, ey = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
    hh = width * h / w * stretch
    c = np.array([center[0], center[1], 0.0])
    corn = np.array([c - ex * width / 2 + ey * hh / 2, c + ex * width / 2 + ey * hh / 2,
                     c + ex * width / 2 - ey * hh / 2, c - ex * width / 2 - ey * hh / 2])
    out = np.zeros((H, W), np.float32)
    ends = [cam.project(max(t + o / FPS, 0), corn) for o in (-0.25, 0.25)]
    allp = np.vstack(ends)
    x0, y0 = np.floor(np.maximum(allp.min(0) - 2, 0)).astype(int)
    x1, y1 = np.ceil(np.minimum(allp.max(0) + 2, [W, H])).astype(int)
    if x1 - x0 < 2 or y1 - y0 < 2 or np.abs(allp).max() > 20 * H:
        return out
    n = int(np.clip(np.linalg.norm(ends[1] - ends[0], axis=1).max() / 1.2, 2, 64)) + 1
    m = _mip(mask, max(np.linalg.norm(ends[0][1] - ends[0][0]), np.linalg.norm(ends[0][2] - ends[0][3])) * 2)
    mh, mw = m.shape
    src = np.array([[0, 0], [mw, 0], [mw, mh], [0, mh]], np.float32)
    big = np.zeros((2 * (y1 - y0), 2 * (x1 - x0)), np.float32)      # вдвое крупнее, потом усреднение 2 × 2
    for o in np.linspace(-0.25, 0.25, n):
        dst = ((cam.project(max(t + o / FPS, 0), corn) - [x0, y0]) * 2).astype(np.float32)
        big += cv2.warpPerspective(m, cv2.getPerspectiveTransform(src, dst), (big.shape[1], big.shape[0]),
                                   flags=cv2.INTER_LINEAR)
    out[y0:y1, x0:x1] = cv2.resize(big / n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    return out


def paint(img: np.ndarray, m: np.ndarray, op: float, color=PAINT) -> None:
    a = (np.clip(m, 0, 1) * op)[..., None]
    img *= 1 - a * (1 - color)


def ink(img: np.ndarray, m: np.ndarray, x: float, y: float, op: float, color=INK) -> None:
    """Экранная надпись: маска m левым верхним углом в (x, y), дробные координаты."""
    x0, y0 = math.floor(x), math.floor(y)
    h, w = m.shape
    mm = cv2.warpAffine(m, np.float32([[1, 0, x - x0], [0, 1, y - y0]]), (w + 1, h + 1), flags=cv2.INTER_LINEAR)
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w + 1, W), min(y0 + h + 1, H)
    if xa >= xb or ya >= yb:
        return
    a = (mm[ya - y0:yb - y0, xa - x0:xb - x0] * op)[..., None]
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - a) + color * a


# ------------------------------------------------------------------ титры
class Titles:
    X, Y, SIZE, LEAD = 84, 168, 98, 112

    def __init__(self, film: dict, texts: dict | None = None):
        self.ev, self.click = [e["t"] for e in film["events"]], film["click"]
        self.total = film["n"] + 1
        self.cam = Camera(film)
        tx = {"push": "One push.", "one": "condom case", "many": "condom cases", "click": "One click.",
              "site": "plaire.eu", **(texts or {})}
        s = self.SIZE
        self.push = text_mask(tx["push"], s)
        self.one, self.many = text_mask(tx["one"], s), text_mask(tx["many"], s)
        self.dig = {c: text_mask(c, s) for c in "0123456789"}
        self.dw = max(font(s).getlength(c) for c in "0123456789")   # цифры одной ширины — строка не дрожит
        self.big = text_mask(tx["click"], 300)
        # счётчик на камне перед открытым чехлом: цифры одной ширины, строка не сдвигается от числа к числу
        q = 170
        wd = max(font(q).getlength(c) for c in "0123456789")
        self.sum_w = int(2 * wd + q * 0.24 + text_mask(tx["many"] + ".", q).shape[1])
        self.sum = {}
        for k in range(self.total + 1):
            tail = text_mask(tx["one"] if k == 1 else tx["many"] + ("." if k == self.total else ""), q)
            num, rest = np.zeros((tail.shape[0], self.sum_w), np.float32), np.zeros((tail.shape[0], self.sum_w), np.float32)
            for i, c in enumerate(f"{k:2d}"):
                if c != " ":
                    g = text_mask(c, q)
                    x = int(round(i * wd + (wd - font(q).getlength(c)) / 2))
                    num[:, x:x + g.shape[1]] = np.maximum(num[:, x:x + g.shape[1]], g[:, :self.sum_w - x])
            x = int(round(2 * wd + q * 0.24))
            rest[:, x:x + tail.shape[1]] = tail[:, :self.sum_w - x]
            self.sum[k] = (num, rest)
        self.logo = logo_mask(900)
        self.site = text_mask(tx["site"], 170, 600, 0.01)
        # надпись щелчка: на камне перед закрытым чехлом, лицом к камере
        a = math.radians(film["final_deg"])
        self.case = np.array(film["final"], float) + 3.8 * np.array([math.cos(a), math.sin(a)])
        P, T, _ = self.cam.at(self.click + 0.30)
        self.face = (P - np.append(self.case, 0.0))[:2]
        self.face /= np.linalg.norm(self.face)
        self.yaw = math.degrees(math.atan2(-self.face[1], -self.face[0])) - 90
        self.beat = self.click / 8

    def count(self, t: float) -> int:
        n = sum(e <= t + 0.5 / FPS for e in self.ev)
        return self.total if t >= self.click - 0.5 / FPS else n

    def draw(self, img: np.ndarray, f: int) -> None:
        t = f / FPS
        out = self.click - 1.05                                     # дальше чехлы поднимаются в кадре к надписи
        op = fade(t, 0.0, out, 0.0, 0.13)
        if op > 0:
            ink(img, self.push, self.X, self.Y, op)
            n = self.count(t)
            if n:
                k = max(i for i, e in enumerate(self.ev) if e <= t + 0.5 / FPS)
                age = (t - self.ev[k]) * FPS
                pop = 1.0 if k > 14 else ease((age + 1) / 3)         # пока удары редкие — цифра встаёт за 2–3 кадра
                a0 = ease((t - self.ev[0]) * FPS / 4 + 0.25)
                y = self.Y + self.LEAD
                s = str(n)
                for i, c in enumerate(s):
                    m = self.dig[c]
                    dx = (self.dw - font(self.SIZE).getlength(c)) / 2
                    ink(img, m, self.X + i * self.dw + dx, y + (1 - pop) * 12, op * a0 * (0.35 + 0.65 * pop), COGNAC)
                x = self.X + self.dw * len(s) + self.SIZE * 0.24
                ink(img, self.one if n == 1 else self.many, x, y, op * a0)
        # на камне перед чехлом: счётчик добегает до 39, щелчок — «40 condom cases. One click.»
        end = self.click + 1.9 * self.beat
        op = fade(t, self.click - 1.5, end, 0.0, 0.20)
        if op > 0:
            for m, col in zip(self.sum[self.count(t)], (PAINT_N, PAINT)):
                paint(img, printed(self.cam, t, m, self.case + self.face * 6.95, 8.4, self.yaw, 1.32), op * 0.95, col)
        op = fade(t, self.click - 0.5 / FPS, end, 0.07, 0.20)
        if op > 0:
            paint(img, printed(self.cam, t, self.big, self.case + self.face * 9.35, 9.6, self.yaw, 1.32), op * 0.95)
        # сердце целиком: логотип и сайт внутри
        t0 = self.click + 4 * self.beat
        op = fade(t, t0 - 0.5 / FPS, 99, 0.20)
        if op > 0:
            paint(img, printed(self.cam, t, self.logo, (0.0, 25.6), 21.0, 0.0, 1.62), op * 0.97)
        op = fade(t, t0 + 0.5 * self.beat, 99, 0.25)
        if op > 0:
            paint(img, printed(self.cam, t, self.site, (0.0, 18.4), 12.5, 0.0, 1.62), op * 0.95)


# ------------------------------------------------------------------ сборка
def frame(path: Path) -> np.ndarray:
    im = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if im is None:
        raise FileNotFoundError(path)
    if im.shape[:2] != (H, W):
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    return im[:, :, ::-1].astype(np.float32)


def build(film: dict, frames: Path, audio: Path | None, out: Path, titles: bool = True, crf: int = 14,
          sheet: Path | None = None, only: list[int] | None = None) -> Path:
    n = len(film["pos"])
    todo = only if only is not None else list(range(n))
    miss = [f for f in todo if not (frames / f"f{f:04d}.png").exists()]
    if miss:
        raise FileNotFoundError(f"нет кадров: {len(miss)} (первый {miss[0]})")
    tt = Titles(film) if titles else None
    rng = np.random.default_rng(4)
    cells = []
    pr = None
    if only is None:
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-"]
        cmd += ["-i", str(audio)] if audio else []
        cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
                "-crf", str(crf), "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
                "-color_trc", "bt709", "-color_range", "tv", "-g", str(FPS)]
        cmd += ["-c:a", "aac", "-b:a", "320k", "-shortest"] if audio else []
        pr = subprocess.Popen(cmd + ["-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    noise = rng.normal(0, 0.9, (H + 64, W + 64)).astype(np.float32)  # чуть зерна: закатное небо без полос
    for f in todo:
        img = frame(frames / f"f{f:04d}.png")
        if tt:
            tt.draw(img, f)
        dy, dx = rng.integers(0, 64, 2)
        img = np.clip(img + noise[dy:dy + H, dx:dx + W, None] + 0.5, 0, 255).astype(np.uint8)
        if pr:
            pr.stdin.write(img.tobytes())
        if sheet is not None and (only is not None or f % 10 == 0 or f == n - 1):
            c = cv2.resize(img, (270, 480), interpolation=cv2.INTER_AREA)[:, :, ::-1].copy()
            cv2.putText(c, f"{f / FPS:.2f}", (6, 474), 0, 0.45, (255, 255, 255), 2)
            cv2.putText(c, f"{f / FPS:.2f}", (6, 474), 0, 0.45, (0, 0, 0), 1)
            cells.append(c)
    if pr:
        pr.stdin.close()
        if pr.wait():
            raise RuntimeError("ffmpeg не собрал фильм")
    if sheet is not None and cells:
        per = 8
        cells += [np.zeros_like(cells[0])] * (-len(cells) % per)
        cv2.imwrite(str(sheet), np.vstack([np.hstack(cells[i:i + per]) for i in range(0, len(cells), per)]),
                    [cv2.IMWRITE_JPEG_QUALITY, 86])
    return out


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


def camera_speed(film: dict) -> np.ndarray:
    """Скорость взгляда: сдвиг камеры за секунду в долях расстояния до точки, куда она смотрит. Только взлёт после
    щелчка — до него звучат удары."""
    cam = Camera(film)
    v = np.linalg.norm(np.diff(cam.P, axis=0), axis=1) * FPS * cam.k / np.linalg.norm(cam.T - cam.P, axis=1)[1:]
    t = np.arange(len(v)) / (FPS * cam.k)
    v = v * domino._smooth01((t - film["click"] - 0.25) / 0.5)
    return np.maximum(v - 0.12 * v.max(), 0)


def sound(film: dict, music: Path | None, start: float, click_src: Path | None, click_at: float, out: Path) -> dict:
    from audio import physics
    total = len(film["pos"]) / FPS
    beat = film["click"] / 8
    real = physics.recorded_click(click_src, click_at) if click_src else None
    snap = film.get("snap", film["click"])
    fx = physics.chain(film["events"], snap, total, beat, real=real, speed=camera_speed(film))
    x = physics.mix(physics.load(music) if music else None, fx, start, total, film["click"], snap)
    physics.write(x, out)
    return {"lufs": round(physics.lufs(x), 1), "peak": round(20 * math.log10(float(np.abs(x).max()) + 1e-9), 1),
            "click": "записанный магнит" if real is not None else "синтез"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="work/film/plan.npz")
    ap.add_argument("--frames", default="work/film/frames")
    ap.add_argument("--music", default="")
    ap.add_argument("--drop", type=float, default=0.0, help="секунда дропа в треке — на неё приходится щелчок")
    ap.add_argument("--heard", default="", help="куда записать музыку фильма (audio/variety: ролики дня её пока не берут)")
    ap.add_argument("--track", default="", help="имя трека для этой записи")
    ap.add_argument("--click-src", default="", help="видео, где чехол закрывают на магнит")
    ap.add_argument("--click-at", type=float, default=0.0, help="секунда щелчка в этом видео")
    ap.add_argument("--out", default="work/film/film.mp4")
    ap.add_argument("--sheet", default="")
    ap.add_argument("--small", default="", help="ещё и лёгкая копия (до 6.5 МБ)")
    ap.add_argument("--only", default="", help="только эти кадры — лист для проверки титров")
    ap.add_argument("--clean", action="store_true", help="без титров")
    a = ap.parse_args()
    film = domino.load(Path(a.plan))
    out = Path(a.out)
    if a.only:
        build(film, Path(a.frames), None, out, not a.clean, sheet=Path(a.sheet or out.with_suffix(".jpg")),
              only=[int(x) for x in a.only.split(",")])
        return 0
    wav = out.with_suffix(".wav")
    info = sound(film, Path(a.music) if a.music else None, a.drop - film["click"],
                 Path(a.click_src) if a.click_src else None, a.click_at, wav)
    build(film, Path(a.frames), wav, out, not a.clean, sheet=Path(a.sheet) if a.sheet else None)
    if a.small:
        print(f"{small(out, Path(a.small)).name}: {Path(a.small).stat().st_size / 1e6:.1f} МБ")
    if a.heard and a.track:
        from audio import variety
        variety.film(Path(a.heard), out.stem, a.track, max(0.0, a.drop - film["click"]))
    print(f"{out.name}: {len(film['pos']) / FPS:.2f} с, звук {info['lufs']} LUFS, пик {info['peak']} дБ, щелчок: {info['click']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
