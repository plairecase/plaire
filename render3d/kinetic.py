"""Плоский текст гибрида: слова проявляются там, где будут стоять, а прочитанные уходят вниз, за чехол.

Владелец 23.12: «Мне не нравится, как текст появляется на видео. Раньше было лучше. Я не хочу чтобы он поднимался»; 22.12:
«Хочу больше motion текста, чтобы он мог быть и сзади чехла», «Мне не нравится 3д текст»; 17.12: «убери тряску текста».
Шрифт, вес, цвета и движение — как у надписей роликов дня (TikTok Sans 600, белый на съёмке, чернила на светлом;
remotion/src/components/MotionText.tsx, Letters.tsx). У каждой буквы своя поза:

    приходит  soft — слово за словом из расфокуса, на своём месте; stay — стоит с первого кадра (хук читается сразу);
              точка (dot) встаёт ровно на щелчок, из крупной в обычную
    стоит     неподвижно; go — только вбок: слова сходятся, как створки (snap), или уступают место чехлу
    уходит    case — буквы затягивает вниз, за чехол, ближние первыми; left, right — в сторону; soft — гаснет на месте;
              cut — со склейкой

Вверх строка не едет ни разу: чехол не ниже её — она гаснет на месте. Руки, чехол и сумка закрывают строку, если она за
ними (маски: matte.py у съёмки, hero_scenes.matte у 3D). Быстрые буквы смазаны, как в камере.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from planner.motion import TOKENS, bezier
from render3d import film_cut as fc

W, H, FPS = 1080, 1920, 30
STEPS, SHUTTER = 8, 0.5                                            # шагов движения на кадр; выдержка, кадра
INK, WHITE = np.array([18, 18, 18], np.float32), np.array([255, 255, 255], np.float32)
TRACK, BASE = -0.012, 0.95                                         # разрядка и базовая линия в долях кегля (fc.text_mask)
MID, DOT_MID = 0.35, 0.07                                          # середина буквы и точки над базовой линией, доли кегля
WORD_S, GAP_S, DOT_F = 0.3, 0.08, 4                                # слово становится резким; слово за словом; точка — кадров
SOFT_IN, SOFT_OUT = 12.0, 8.0                                      # расфокус при кегле 92, px (MotionText)
ENTER = ("soft", "stay")
LEAVE = {"case": 0.52, "left": 0.42, "right": 0.42, "soft": 0.25, "cut": 0.0}      # за сколько секунд до b уходит
SCRIM = 0.38                                                       # затемнение под белой надписью (brand.ts)
_U = np.linspace(0, 1, 201)
_CURVE = {k: np.array([0.0] + [bezier(TOKENS["ease"][k], u) for u in _U[1:-1]] + [1.0]) for k in ("enter", "exit")}


@dataclass(frozen=True)
class Line:
    text: str
    a: float                                                       # доли: проявляется первое слово; надписи больше нет
    b: float
    y: float = 270.0                                               # верх и левый край строки, px кадра 1080 × 1920
    x: float = 120.0
    size: float = 92.0
    ink: str = "white"                                             # white, ink; auto — чернила в 3D, белая на съёмке;
    enter: str = "soft"                                            # flip — чернила, а на тёмном предмете белая
    leave: str = "soft"
    steps: tuple = ()                                              # доли прихода слов; пусто — подряд с a
    dot: float | None = None                                       # доля щелчка: на неё встаёт последний знак
    behind: bool = True                                            # руки, чехол и сумка — перед надписью
    hole: tuple = ()                                               # куда уходит, px; пусто — чехол
    go: tuple = ()                                                 # ((доля, dx), …): где строка в эту долю, px вбок от своего места
    snap: bool = False                                             # go — с разгоном до упора, как створка на магнит


@dataclass
class Played:
    """Строка в движении: буквы, их места и позы — (dx, dy, °, масштаб, видимость, расфокус px) на каждый шаг."""
    line: Line
    chars: str
    x: np.ndarray                                                  # середина буквы, px
    y: float                                                       # базовая линия
    mid: np.ndarray                                                # середина буквы над базовой линией, px
    pose: np.ndarray                                               # букв × шагов × 6
    leave: str                                                     # как уходит на самом деле
    span: tuple                                                    # шаги прихода и ухода строки

    def on(self, f: int) -> bool:
        k = f * STEPS
        return k < self.pose.shape[1] and self.pose[:, k, 4].max() > 0

    def here(self, f: int) -> float:
        """0 … 1: насколько строка уже здесь и ещё не ушла (для затемнения под ней — без рывка)."""
        a, b = self.span
        up = 1.0 if self.line.enter == "stay" else (f * STEPS - a) / (0.25 * FPS * STEPS)
        down = (b - f * STEPS) / (max(LEAVE[self.leave], 0.1) * FPS * STEPS) if self.leave != "cut" else 1.0
        u = min(max(min(up, down), 0.0), 1.0)
        return u * u * (3 - 2 * u)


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
    y = ln.y + BASE * ln.size
    return ln.x, y + top / 1000 * ln.size, ln.x + width(ln), y + low / 1000 * ln.size


def _curve(name: str, u: np.ndarray) -> np.ndarray:
    return np.interp(u, _U, _CURVE[name])


def _smooth(u: np.ndarray) -> np.ndarray:
    return u * u * (3 - 2 * u)


def play(ln: Line, sec, n: int, spot: np.ndarray | None = None) -> Played:
    """Движение букв на n кадров. sec(доля) → секунда ролика; spot — середина чехла по кадрам (n × 2, px)."""
    chars, x, _, word = layout(ln)
    L, N, per = len(chars), n * STEPS, FPS * STEPS
    y, t = ln.y + BASE * ln.size, np.arange(N, dtype=float)
    step = lambda beat: int(round(sec(beat) * per))                # noqa: E731
    end, long = step(ln.b), LEAVE[ln.leave] * per
    mid = np.full(L, MID * ln.size)
    out = np.zeros((L, N, 6))
    out[..., 3] = 1.0
    # приход: на своём месте
    soft = max(1.0, (ln.size / 92) ** 0.7)                         # крупному слову — крупнее расфокус: иначе его не видно
    come = np.array([step(ln.steps[min(k, len(ln.steps) - 1)]) for k in word]) if ln.steps else \
        step(ln.a) + np.round((GAP_S if ln.enter == "soft" else 0.0) * per * word)
    if ln.enter == "stay":
        out[..., 4] = t >= come[:, None]
    else:
        p = _curve("enter", np.clip((t - come[:, None]) / (WORD_S * per), 0, 1))
        out[..., 4], out[..., 5] = p, np.where(p < 0.99, SOFT_IN * soft * (1 - p), 0.0)
    if ln.dot is not None:
        q = _curve("exit", np.clip((t - step(ln.dot)) / (DOT_F * STEPS) + 1, 0, 1))
        out[-1, :, 3], out[-1, :, 4], out[-1, :, 5], mid[-1] = 2.4 - 1.4 * q, np.minimum(1.0, 3 * q), 0.0, DOT_MID * ln.size
    # вбок
    keys = [(step(b), dx) for b, dx in ln.go]
    if keys:
        out[..., 0] = keys[0][1]
        for (a0, d0), (a1, d1) in zip(keys, keys[1:]):
            u = np.clip((t - a0) / max(a1 - a0, 1), 0, 1)
            out[..., 0] += (d1 - d0) * (u ** 3 if ln.snap else _smooth(u))
    # уход
    centre = np.tile(np.array(ln.hole, float), (N, 1)) if ln.hole else np.tile([W / 2, 0.62 * H], (N, 1)) if spot is None else \
        np.stack([np.interp(t / STEPS, np.arange(len(spot)), spot[:, c]) for c in (0, 1)], 1)
    leave, k0 = ln.leave, min(max(int(end - long), 0), N - 1)
    if leave == "case" and centre[k0:max(min(end, N), k0 + 1), 1].min() < y + 0.5 * ln.size:
        leave, long = "soft", LEAVE["soft"] * per                  # чехол не ниже строки: пришлось бы подниматься
    if leave == "case":
        yc, m = y - MID * ln.size, float((x[0] + x[-1]) / 2)
        turn = np.argsort(np.argsort(np.hypot(x - centre[k0, 0], yc - centre[k0, 1]))) / max(L - 1, 1)
        d = 0.62 * long                                            # ближние к чехлу — первыми; срываются вниз, всё быстрее
        u = np.clip((t - (end - long) - turn[:, None] * (long - d)) / d, 0, 1)
        fan = (2 * np.arange(L) / max(L - 1, 1) - 1)[:, None]      # −1 … 1: место буквы в строке
        to = centre[None, :, 0] + ((x - m) * 0.2)[:, None] - x[:, None]
        out[..., 0] += (to - out[..., 0]) * _smooth(u)
        out[..., 1] = np.maximum.accumulate((centre[None, :, 1] - yc) * u * u, axis=1)
        out[..., 2], out[..., 3] = 12 * fan * _smooth(u), out[..., 3] * (1 - 0.55 * u * u)
        out[..., 4] *= np.clip((1 - u) / 0.12, 0, 1)
    elif leave in ("left", "right"):
        out[..., 0] += (-1.25 if leave == "left" else 1.25) * W * np.clip((t - end) / long + 1, 0, 1) ** 2.6
    elif leave == "soft":
        r = _curve("exit", np.clip((t - end) / long + 1, 0, 1))
        out[..., 4], out[..., 5] = out[..., 4] * (1 - r), np.maximum(out[..., 5], SOFT_OUT * soft * r)
    out[:, max(end, 0):, 4] = 0
    return Played(ln, chars, x, y, mid, out, leave, (int(come.min()), end))


def speed(lines: list) -> np.ndarray:
    """Как быстро летят буквы, px/с, на каждый шаг: средняя скорость букв самой быстрой строки — по ней звучит текст."""
    out = [np.zeros(1)]
    for p in lines:
        v = np.linalg.norm(np.diff(p.pose[..., :2], axis=1), axis=2) * FPS * STEPS
        out.append((v * (p.pose[:, 1:, 4] > 0) * (p.pose[:, :-1, 4] > 0)).mean(0))      # появилась буква — это не движение
    n = max(map(len, out))
    return np.max([np.pad(v, (0, n - len(v))) for v in out], axis=0)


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
        ImageDraw.Draw(im).text((pad, pad + big * BASE), c, font=f, fill=255, anchor="ls")
        _G[key] = np.asarray(im, np.float32) / 255.0, pad + w / 2, pad + big * BASE, big / px
    return _G[key]


def layer(p: Played, f: int, size: tuple) -> np.ndarray | None:
    """Строка на кадр f: слой 0–1 со смазом движения; None — её в кадре нет."""
    ww, hh = size
    k, ln, a = hh / H, p.line, f * STEPS
    if not p.on(f):
        return None
    b = min(a + round(SHUTTER * STEPS), p.pose.shape[1] - 1)
    out = np.zeros((hh, ww), np.float32)
    for c, x, up, pose in zip(p.chars, p.x, p.mid, p.pose):
        if pose[a, 4] <= 0:
            continue
        m, cx, cy, big = _glyph(c, ln.size * k)
        whole = pose[a:b + 1][pose[a:b + 1, 4] > 0]
        many = int(min(max(math.ceil(np.abs(whole[-1, :2] - whole[0, :2]).max() * k / 3.0), 1), 24))
        for u in (np.arange(many) + 0.5) / many * (len(whole) - 1) if many > 1 else (0.0,):
            i = min(int(u), max(len(whole) - 2, 0))
            dx, dy, r, s, vis, blur = whole[i] + (whole[min(i + 1, len(whole) - 1)] - whole[i]) * (u - i)
            t = math.radians(r)
            z, co, si = s / big, math.cos(t), math.sin(t)
            # поворот и рост — вокруг середины буквы: иначе она качается на ножке
            mx, my = (x + dx) * k, (p.y + dy - up) * k
            A = np.float32([[z * co, -z * si, mx - z * (co * cx - si * (cy - up * k * big))], [z * si, z * co, my - z * (si * cx + co * (cy - up * k * big))]])
            reach = math.hypot(*m.shape) * z / 2 + (MID * ln.size - up + 0.25 * ln.size) * k * s + 3 * blur * k + 3
            x0, x1, y0, y1 = max(int(mx - reach), 0), min(int(mx + reach) + 1, ww), max(int(my - reach), 0), min(int(my + reach) + 1, hh)
            if x1 <= x0 or y1 <= y0:
                continue
            A[:, 2] -= (x0, y0)
            tile = cv2.warpAffine(m, A, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR if z > 0.55 else cv2.INTER_AREA)
            if blur * k > 0.25:
                tile = cv2.GaussianBlur(tile, (0, 0), blur * k, borderType=cv2.BORDER_CONSTANT)
            out[y0:y1, x0:x1] += tile * (vis / many)
    return np.clip(out, 0, 1)


def paint(img: np.ndarray, lines: list, f: int, front: np.ndarray | None = None, dark: np.ndarray | None = None, auto: str = "white",
          veil: bool = True) -> None:
    """Строки (Played) на кадр img (float RGB, на месте). front, dark — маски 0–1: что перед текстом и что под ним тёмное;
    auto — цвет строк «auto» на этом плане; veil — затемнять фон под белой надписью (в 3D не нужно: место под неё там своё)."""
    hh, ww = img.shape[:2]
    k = hh / H
    free = None if front is None else 1 - front
    on = [(p, a, auto if p.line.ink == "auto" else p.line.ink) for p in lines for a in [layer(p, f, (ww, hh))] if a is not None]
    g = np.zeros(hh, np.float32)
    for p, _, ink in on:                                           # мягкое затемнение под белой надписью — только на фоне
        if ink == "white" and veil:
            y0, y1, v = p.line.y, p.line.y + 1.3 * p.line.size, p.here(f) * min(1.0, 110 / p.line.size)
            top = 0.9 if y0 < 480 else 0.0                         # у верхнего края тень идёт от самого края: полосой в небе она видна
            g = np.maximum(g, np.interp(np.arange(hh) / k, [y0 - 230, y0, y1, y1 + 340], [top, 1, 0.85, 0]).astype(np.float32) * SCRIM * v)
    if g.max() > 0:
        img *= 1 - (np.broadcast_to(g[:, None], (hh, ww)) if free is None else g[:, None] * free)[..., None]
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
