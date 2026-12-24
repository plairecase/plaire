"""Плоский текст гибрида: слова проявляются там, где стоят, и там же гаснут. Все надписи ролика — на одной высоте.

Владелец 23.12: «Я не хочу чтобы он поднимался», «Мне не нравится как текст уходит вниз, пусть он будет на одной высоте»;
22.12: «чтобы он мог быть и сзади чехла», «Мне не нравится 3д текст»; 17.12: «убери тряску текста». Шрифт, вес, цвета и
движение — как у надписей роликов дня (TikTok Sans 600, белый на съёмке, чернила на светлом; MotionText.tsx):

    приходит  soft — слово за словом из расфокуса, на своём месте; stay — стоит с первого кадра (хук читается сразу);
              последний знак (dot) встаёт ровно на щелчок: точка — из крупной в обычную, «?» — из расфокуса
    стоит     неподвижно; верх букв первой строки — TOP
    уходит    soft — гаснет на месте; cut — со склейкой

Ни сдвига, ни поворота у букв нет вовсе. Руки, чехол и сумка закрывают строку, если она за ними (маски: matte.py у съёмки,
hero_scenes.matte у 3D).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from planner.motion import TOKENS, bezier
from render3d import film_cut as fc

W, H, FPS = 1080, 1920, 30
INK, WHITE = np.array([18, 18, 18], np.float32), np.array([255, 255, 255], np.float32)
TRACK, CAP = -0.012, 0.705                                         # разрядка и высота заглавной буквы в долях кегля
TOP = 278.0                                                        # верх заглавных первой строки, px: один на все надписи. Выше 270 — меню
#                                                                    ленты, а «J» и «l» выше заглавных на 7 px; ниже — буквы закрывают руки
DOT_MID = 0.07                                                     # середина точки над базовой линией, доли кегля
WORD_S, GAP_S, DOT_F = 0.3, 0.08, 4                                # слово становится резким; слово за словом; точка — кадров
SOFT_IN, SOFT_OUT = 12.0, 8.0                                      # расфокус при кегле 92, px (MotionText)
ENTER = ("soft", "stay")
LEAVE = {"soft": 0.25, "cut": 0.0}                                 # за сколько секунд до b уходит
SHADE, STROKE, SPREAD = 0.42, 0.30, 0.50                           # тень вокруг белых букв: сила; обвод и размытие в долях
#                                                                    кегля (те же, что в роликах дня: Shade.tsx)
_U = np.linspace(0, 1, 201)
_CURVE = {k: np.array([0.0] + [bezier(TOKENS["ease"][k], u) for u in _U[1:-1]] + [1.0]) for k in ("enter", "exit")}


@dataclass(frozen=True)
class Line:
    text: str
    a: float                                                       # доли: проявляется первое слово; надписи больше нет
    b: float
    y: float = TOP                                                 # верх букв и левый край строки, px кадра 1080 × 1920
    x: float = 120.0
    size: float = 92.0
    ink: str = "white"                                             # white, ink; auto — чернила в 3D, белая на съёмке;
    enter: str = "soft"                                            # flip — чернила, а на тёмном предмете белая
    leave: str = "soft"
    steps: tuple = ()                                              # доли прихода слов; пусто — подряд с a
    dot: float | None = None                                       # доля щелчка: на неё встаёт последний знак
    behind: bool = True                                            # руки, чехол и сумка — перед надписью

    @property
    def base(self) -> float:
        """Базовая линия, px."""
        return self.y + CAP * self.size


@dataclass
class Played:
    """Строка по кадрам: буквы, их места и вид — видимость, расфокус (px) и размер на каждый кадр."""
    line: Line
    chars: str
    x: np.ndarray                                                  # середина буквы, px
    look: np.ndarray                                               # букв × кадров × 3
    span: tuple                                                    # кадры прихода и ухода строки

    def on(self, f: int) -> bool:
        return f < self.look.shape[1] and self.look[:, f, 0].max() > 0


def layout(ln: Line) -> tuple[str, np.ndarray, np.ndarray, np.ndarray]:
    """Строка → буквы без пробелов, середины, ширины (px) и номер слова у каждой."""
    f = fc.font(1000, 600)
    x, word, got = ln.x, 0, []
    for i, c in enumerate(ln.text):
        two, own = ln.text[i:i + 2], f.getlength(c)
        if c == " ":
            word += 1
        else:
            got.append((c, x + own / 2000 * ln.size, own / 1000 * ln.size, word))
        x += ((f.getlength(two) - f.getlength(two[1:]) if len(two) == 2 else own) / 1000 + TRACK) * ln.size
    c, m, w, k = zip(*got)
    return "".join(c), np.array(m), np.array(w), np.array(k)


def width(ln: Line) -> float:
    """Правый край строки минус левый, px."""
    _, m, w, _ = layout(ln)
    return float(m[-1] + w[-1] / 2 - ln.x)


def box(ln: Line) -> tuple[float, float, float, float]:
    """Где стоит краска строки: слева, сверху, справа, снизу, px кадра."""
    _, top, _, low = fc.font(1000, 600).getbbox(ln.text, anchor="ls")
    return ln.x, ln.base + top / 1000 * ln.size, ln.x + width(ln), ln.base + low / 1000 * ln.size


def _curve(name: str, u: np.ndarray) -> np.ndarray:
    return np.interp(u, _U, _CURVE[name])


def play(ln: Line, sec, n: int) -> Played:
    """Строка на n кадров. sec(доля) → секунда ролика."""
    chars, x, _, word = layout(ln)
    t, frame = np.arange(n, dtype=float), lambda beat: int(round(sec(beat) * FPS))
    end, long = frame(ln.b), LEAVE[ln.leave] * FPS
    look = np.zeros((len(chars), n, 3))
    look[..., 2] = 1.0
    soft = max(1.0, (ln.size / 92) ** 0.7)                         # крупному слову — крупнее расфокус: иначе его не видно
    come = np.array([frame(ln.steps[min(k, len(ln.steps) - 1)]) for k in word]) if ln.steps else \
        frame(ln.a) + np.round((GAP_S if ln.enter == "soft" else 0.0) * FPS * word)
    if ln.enter == "stay":
        look[..., 0] = t >= come[:, None]
    else:
        p = _curve("enter", np.clip((t - come[:, None] + 1) / (WORD_S * FPS), 0, 1))
        look[..., 0], look[..., 1] = p, np.where(p < 0.99, SOFT_IN * soft * (1 - p), 0.0)
    if ln.dot is not None:
        q = _curve("exit", np.clip((t - frame(ln.dot)) / DOT_F + 1, 0, 1))
        if chars[-1] == ".":
            look[-1] = np.stack([np.minimum(1.0, 3 * q), np.zeros(n), 2.4 - 1.4 * q], -1)
        else:                                                      # крупный «?» выше всей строки: он — из расфокуса, как слова
            look[-1] = np.stack([q, np.where(q < 0.99, SOFT_IN * soft * (1 - q), 0.0), np.ones(n)], -1)
    if ln.leave == "soft":
        r = _curve("exit", np.clip((t - end + 1) / long + 1, 0, 1))
        look[..., 0], look[..., 1] = look[..., 0] * (1 - r), np.maximum(look[..., 1], SOFT_OUT * soft * r)
    look[:, max(end, 0):, 0] = 0
    return Played(ln, chars, x, look, (int(come.min()), end))


# ------------------------------------------------------------------ рисование
_G: dict = {}


def _glyph(c: str, px: float) -> tuple[np.ndarray, float, float, float]:
    """Буква вдвое крупнее нужного: маска, её середина, базовая линия и во сколько раз она крупнее."""
    from PIL import Image, ImageDraw
    key = (c, round(px, 2))
    if key not in _G:
        big = max(12, round(px * 2))
        f = fc.font(big, 600)
        w, pad = f.getlength(c), round(big * 0.16) + 2
        im = Image.new("L", (int(math.ceil(w)) + 2 * pad, int(round(big * 1.34)) + 2 * pad), 0)
        ImageDraw.Draw(im).text((pad, pad + big * 0.95), c, font=f, fill=255, anchor="ls")
        _G[key] = np.asarray(im, np.float32) / 255.0, pad + w / 2, pad + big * 0.95, big / px
    return _G[key]


def layer(p: Played, f: int, size: tuple) -> np.ndarray | None:
    """Строка на кадр f: слой 0–1; None — её в кадре нет."""
    ww, hh = size
    k, ln = hh / H, p.line
    if not p.on(f):
        return None
    out = np.zeros((hh, ww), np.float32)
    for i, (c, x) in enumerate(zip(p.chars, p.x)):
        vis, blur, s = p.look[i, f]
        if vis <= 0:
            continue
        m, cx, cy, big = _glyph(c, ln.size * k)
        z, my = s / big, (ln.base - (DOT_MID * ln.size if s != 1 else 0.0)) * k         # точка растёт вокруг своей середины
        up = DOT_MID * ln.size * k * big if s != 1 else 0.0
        A = np.float32([[z, 0, x * k - z * cx], [0, z, my - z * (cy - up)]])
        reach = math.hypot(*m.shape) * z + 3 * blur * k + 3
        x0, x1, y0, y1 = max(int(x * k - reach), 0), min(int(x * k + reach) + 1, ww), max(int(my - reach), 0), min(int(my + reach) + 1, hh)
        if x1 <= x0 or y1 <= y0:
            continue
        A[:, 2] -= (x0, y0)
        tile = cv2.warpAffine(m, A, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR if z > 0.55 else cv2.INTER_AREA)
        if blur * k > 0.25:
            tile = cv2.GaussianBlur(tile, (0, 0), blur * k, borderType=cv2.BORDER_CONSTANT)
        out[y0:y1, x0:x1] += tile * vis
    return np.clip(out, 0, 1)


def _halo(a: np.ndarray, px: float) -> np.ndarray:
    """Мягкая тень вокруг букв a (0–1) кегля px: у самых букв — почти вся сила, за 90 px сходит на нет. Считается вчетверо мельче."""
    hh, ww = a.shape
    r = max(1, round(STROKE * px / 4))
    q = cv2.dilate(cv2.resize(a, (ww // 4, hh // 4), interpolation=cv2.INTER_AREA),
                   cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    return cv2.resize(cv2.GaussianBlur(q, (0, 0), SPREAD * px / 4), (ww, hh), interpolation=cv2.INTER_LINEAR) * SHADE


def paint(img: np.ndarray, lines: list, f: int, front: np.ndarray | None = None, dark: np.ndarray | None = None, auto: str = "white",
          veil: bool = True) -> None:
    """Строки (Played) на кадр img (float RGB, на месте). front, dark — маски 0–1: что перед текстом и что под ним тёмное;
    auto — цвет строк «auto» на этом плане; veil — мягкая тень вокруг белых букв (в 3D не нужна: место под неё там своё)."""
    hh, ww = img.shape[:2]
    k = hh / H
    free = None if front is None else 1 - front
    on = [(p, a, auto if p.line.ink == "auto" else p.line.ink) for p in lines for a in [layer(p, f, (ww, hh))] if a is not None]
    white = [(p.line.size, a) for p, a, ink in on if ink == "white"]
    if white and veil:                                             # только у букв: полоса на весь верх кадра гасила солнечное небо
        halo = _halo(np.max([a for _, a in white], axis=0), max(size for size, _ in white) * k)
        img *= 1 - (halo if free is None else halo * free)[..., None]
    for ln, a, ink in ((p.line, a, ink) for p, a, ink in on):
        room = free if ln.behind else None
        if ink == "white":                                         # мягкая тень, как в роликах дня
            soft = 0.55 * cv2.GaussianBlur(a, (0, 0), 14 * k) + 0.45 * cv2.GaussianBlur(a, (0, 0), 4 * k)
            soft = np.roll(np.clip(soft, 0, 1), round(2 * k), 0) * 0.75
            img *= 1 - (soft if room is None else soft * room)[..., None]
        color = WHITE if ink == "white" else INK
        if ink == "flip" and dark is not None:
            color = INK + dark[..., None] * (WHITE - INK)
        if room is not None and ink != "ink":                      # предмет бросает на буквы лёгкую тень — видно, что они за ним
            near = cv2.GaussianBlur(cv2.resize(front, (ww // 4, hh // 4), interpolation=cv2.INTER_AREA), (0, 0), 4.5 * k)
            color = color * (1 - 0.28 * cv2.resize(near, (ww, hh), interpolation=cv2.INTER_LINEAR))[..., None]
        img += (a if room is None else a * room)[..., None] * (color - img)
