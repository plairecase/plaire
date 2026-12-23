"""Плоский текст, который двигается вместе с чехлом: выходит из-за него, уходит в него, расступается, как створки.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла», «Мне не нравится 3д текст. Используй прошлый
тип текста и пытайся в него внедрить больше motion». Шрифт, вес и цвета — как у надписей роликов дня (TikTok Sans 600,
белый на съёмке, чернила на светлом), буквы плоские. Новое — движение: у каждой буквы своё место и своя пружина. Буква
летит к нему, чуть проскакивает и садится, поэтому у движения есть причина и вес:

    приходит  case — вылетает из-за чехла; calm — так же, но мягко; rise — поднимается из-за своей нижней кромки, буква за
              буквой; set — стоит с первого кадра (хук читается сразу) и досаживается; stay — просто стоит;
              left, right — въезжает сбоку
    уходит    case — его затягивает за чехол; rise — вверх за свою кромку; left, right — в сторону; fade — гаснет; cut — со
              склейкой

Руки, чехол и сумка закрывают строку, если она за ними (маски: matte.py у съёмки, hero_scenes.matte у 3D). Ход камеры
строка повторяет частично (stick). Дрожи нет: пружина гасит рывки (владелец 17.12: «убери тряску текста»), быстрые буквы
смазаны, как в камере.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from render3d import film_cut as fc

W, H, FPS = 1080, 1920, 30
STEPS, SHUTTER = 8, 0.5                                            # шагов пружины на кадр; выдержка, кадра
INK, WHITE = np.array([18, 18, 18], np.float32), np.array([255, 255, 255], np.float32)
TRACK, BASE = -0.012, 0.95                                         # разрядка и базовая линия в долях кегля (fc.text_mask)
SPRING = {"case": (13.5, 0.70), "calm": (8.0, 1.0), "rise": (19.0, 0.78), "set": (15.0, 0.90), "stay": (15.0, 1.0),
          "left": (12.0, 0.86), "right": (12.0, 0.86)}             # жёсткость, рад/с, и затухание: меньше 1 — с перелётом
LEAVE = {"case": 0.52, "rise": 0.36, "left": 0.42, "right": 0.42, "fade": 0.12, "cut": 0.0}      # за сколько секунд до b уходит
SCRIM = 0.38                                                       # затемнение под белой надписью (brand.ts)
PUSH = 0.022                                                       # пока строка стоит, она чуть растёт — кадр не замирает


@dataclass(frozen=True)
class Line:
    text: str
    a: float                                                       # доли: пошла первая буква; надписи больше нет
    b: float
    y: float = 270.0                                               # верх и левый край строки, px кадра 1080 × 1920
    x: float = 120.0
    size: float = 92.0
    ink: str = "white"                                             # white, ink; auto — чернила в 3D, белая на съёмке;
    enter: str = "rise"                                            # flip — чернила, а на тёмном предмете белая
    leave: str = "rise"
    steps: tuple = ()                                              # доли прихода слов; пусто — подряд с a
    gap: float = 0.024                                             # с между буквами
    behind: bool = True                                            # руки, чехол и сумка — перед надписью
    stick: float = 0.0                                             # какую часть хода камеры повторяет
    anchor: tuple = ()                                             # место 3D-сцены (см), вместе с которым ходит
    hole: tuple = ()                                               # откуда выходит и куда уходит, px; пусто — чехол
    go: tuple = ()                                                 # ((доля, dx, dy), …): куда строку тянет с этой доли, px


@dataclass
class Played:
    """Строка в движении: буквы, их места и позы — (dx, dy, °, масштаб, видимость, сдвиг своей кромки) на каждый шаг."""
    line: Line
    chars: str
    x: np.ndarray                                                  # середина буквы, px
    y: float                                                       # базовая линия
    pose: np.ndarray                                               # букв × шагов × 6
    go: np.ndarray                                                 # шаг, с которого буква уходит
    span: tuple                                                    # шаги прихода и ухода строки

    def on(self, f: int) -> bool:
        k = f * STEPS
        return k < self.pose.shape[1] and self.pose[:, k, 4].max() > 0

    def here(self, f: int) -> float:
        """0 … 1: насколько строка уже здесь и ещё не ушла (для затемнения под ней — без рывка)."""
        a, b = self.span
        up = 1.0 if self.line.enter in ("set", "stay") else (f * STEPS - a) / (0.25 * FPS * STEPS)
        down = (b - f * STEPS) / (max(LEAVE[self.line.leave], 0.1) * FPS * STEPS) if self.line.leave != "cut" else 1.0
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


def play(ln: Line, sec, n: int, spot: np.ndarray | None = None, drift: np.ndarray | None = None) -> Played:
    """Движение букв на n кадров. sec(доля) → секунда ролика; spot — середина чехла по кадрам (n × 2, px); drift — куда ушёл
    фон с прихода строки (n × 2, px)."""
    chars, x, wide, word = layout(ln)
    L, dt, N = len(chars), 1.0 / FPS / STEPS, n * STEPS
    y = ln.y + BASE * ln.size
    step = lambda beat: int(round(sec(beat) / dt))                 # noqa: E731
    first = np.array([int(np.argmax(word == k)) for k in word])
    order, gap = np.arange(L), 0.0 if ln.enter == "stay" else ln.gap / dt
    come = np.array([step(ln.steps[min(k, len(ln.steps) - 1)]) for k in word]) + np.round(gap * (order - first)).astype(int) \
        if ln.steps else step(ln.a) + np.round(gap * order).astype(int)
    end = step(ln.b)
    long = round(LEAVE[ln.leave] / dt)
    away = end - long + np.round(0.40 * long * order / max(L - 1, 1)).astype(int)
    if ln.leave in ("cut", "fade"):
        away[:] = end - long
    fan = 2 * order / max(L - 1, 1) - 1                            # −1 … 1: место буквы в строке
    mid, up = float((x[0] + x[-1]) / 2), 0.35 * ln.size
    w0, z0 = SPRING[ln.enter]
    warm = round(0.17 / dt) + int(come.max() - come.min()) if ln.enter == "set" and step(ln.a) <= 0 else 0      # с первого кадра
    grid = np.arange(N) / STEPS
    at = lambda a, k: np.array([np.interp(k / STEPS, np.arange(len(a)), a[:, 0]), np.interp(k / STEPS, np.arange(len(a)), a[:, 1])])  # noqa: E731
    home = np.zeros((N, 2)) if drift is None or not ln.stick else \
        ln.stick * np.stack([np.interp(grid, np.arange(len(drift)), drift[:, c]) for c in (0, 1)], 1)
    centre = np.array(ln.hole, float) if ln.hole else None
    where = lambda k: centre if centre is not None else at(spot, max(k, 0)) if spot is not None else np.array([W / 2, 0.62 * H])  # noqa: E731
    P, V, R, S = np.zeros((L, 2)), np.zeros((L, 2)), np.zeros((L, 2)), np.tile([1.0, 0.0], (L, 1))
    on, out = np.zeros(L, bool), np.zeros((L, N, 6))
    out[..., 3] = 1.0
    keys = [(step(b), np.array([dx, dy], float)) for b, dx, dy in ln.go]
    for k in range(min(int(come.min()), 0) - warm, min(end, N)):
        new = ~on & (k >= come - warm)
        if new.any():
            on |= new
            shift = next((v for b, v in reversed(keys) if b <= k + warm), np.zeros(2))
            if ln.enter in ("case", "calm"):
                c = where(k)
                P[new] = np.stack([c[0] + (x[new] - mid) * 0.22 - x[new], np.full(new.sum(), c[1] - (y - up))], 1)
                R[new, 0], S[new, 0] = -11.0 * fan[new], 0.42
            elif ln.enter == "left":
                P[new] = np.stack([-x[new] - wide[new], np.zeros(new.sum())], 1)
            elif ln.enter == "right":
                P[new] = np.stack([W - x[new] + wide[new], np.zeros(new.sum())], 1)
            elif ln.enter in ("rise", "set"):
                P[new] = shift + (0.0, 1.24 * ln.size * (0.55 if ln.enter == "set" else 1.0))
            else:
                P[new] = shift
            V[new] = 0
        if not on.any():
            continue
        base = home[max(k, 0)] + next((v for b, v in reversed(keys) if b <= k), np.zeros(2))
        grow = PUSH * min(max((k - come.min()) / max(end - come.min(), 1), 0.0), 1.0) if ln.leave != "cut" or ln.enter != "stay" else 0.0
        goal = np.stack([base[0] + (x - ln.x) * grow, np.full(L, base[1])], 1)      # растёт от левого края: строки не разъезжаются
        size, tilt, w, z = np.full(L, 1.0 + grow), np.zeros(L), np.full(L, w0), np.full(L, z0)
        vis, off = np.ones(L), k >= away
        if off.any() and long:
            u = np.clip((k - away) / np.maximum(end - away, 1), 0, 1)
            if ln.leave == "case":                                 # затягивает за чехол: всё сильнее
                c = where(k)
                goal = np.where(off[:, None], np.stack([c[0] + (x - mid) * 0.14 - x, np.full(L, c[1] - (y - up))], 1), goal)
                size, tilt = np.where(off, 0.34, size), np.where(off, 10.0 * fan, 0.0)
                w, z = np.where(off, 6.0 + 24.0 * u, w), np.where(off, 1.0, z)
                vis = np.where(off, np.minimum(1.0, (1 - u) / 0.2), 1.0)
            elif ln.leave == "rise":
                goal[off] += (0.0, -1.32 * ln.size)
                w, z = np.where(off, 17.0, w), np.where(off, 1.0, z)
            elif ln.leave in ("left", "right"):
                goal[off] += (-1.25 * W if ln.leave == "left" else 1.25 * W, 0.0)
                w, z = np.where(off, 2.5 + 11.0 * u, w), np.where(off, 1.0, z)
            else:
                vis = 1 - u
        V += (w[:, None] ** 2 * (goal - P) - 2 * (z * w)[:, None] * V) * dt
        P += V * dt
        lean = np.clip(-0.0040 * V[:, 0], -9, 9) if ln.enter not in ("rise", "set", "stay") or ln.leave == "case" else 0.0
        R[:, 1] += (w * w * (tilt + lean - R[:, 0]) - 1.6 * w * R[:, 1]) * dt
        R[:, 0] += R[:, 1] * dt
        S[:, 1] += (w * w * (size - S[:, 0]) - 1.8 * w * S[:, 1]) * dt
        S[:, 0] += S[:, 1] * dt
        if k >= 0:
            out[on, k] = np.column_stack([P, R[:, 0], S[:, 0], vis, np.full(L, base[1])])[on]
    return Played(ln, chars, x, y, out, away, (int(come.min()), end))


def speed(lines: list) -> np.ndarray:
    """Как быстро летят буквы, px/с, на каждый шаг пружины: средняя скорость букв самой быстрой строки — по ней звучит текст."""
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
    out, up = np.zeros((hh, ww), np.float32), 0.35 * ln.size
    clip_in, clip_out = ln.enter in ("rise", "set"), ln.leave == "rise"
    soft = max(1.0, 3 * k)
    for c, x, pose, away in zip(p.chars, p.x, p.pose, p.go):
        if pose[a, 4] <= 0:
            continue
        m, cx, cy, big = _glyph(c, ln.size * k)
        whole = pose[a:b + 1][pose[a:b + 1, 4] > 0]
        many = int(min(max(math.ceil(np.abs(whole[-1, :2] - whole[0, :2]).max() * k / 3.0), 1), 24))
        for u in (np.arange(many) + 0.5) / many * (len(whole) - 1) if many > 1 else (0.0,):
            i = min(int(u), max(len(whole) - 2, 0))
            q = whole[i] + (whole[min(i + 1, len(whole) - 1)] - whole[i]) * (u - i)
            dx, dy, r, s, vis, home = q
            t = math.radians(r)
            z, co, si = s / big, math.cos(t), math.sin(t)
            # поворот и рост — вокруг середины буквы: иначе она качается на ножке
            mx, my = (x + dx) * k, (p.y + dy - up) * k
            A = np.float32([[z * co, -z * si, mx - z * (co * cx - si * (cy - up * k * big))], [z * si, z * co, my - z * (si * cx + co * (cy - up * k * big))]])
            reach = math.hypot(*m.shape) * z / 2 + 0.25 * ln.size * k * s + 3
            x0, x1, y0, y1 = max(int(mx - reach), 0), min(int(mx + reach) + 1, ww), max(int(my - reach), 0), min(int(my + reach) + 1, hh)
            if x1 <= x0 or y1 <= y0:
                continue
            A[:, 2] -= (x0, y0)
            tile = cv2.warpAffine(m, A, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR if z > 0.55 else cv2.INTER_AREA)
            row = np.arange(y0, y1, dtype=np.float32)[:, None]
            if clip_in and dy > home and not (ln.leave == "case" and a >= away):
                tile = tile * np.clip(((ln.y + 1.24 * ln.size + home) * k - row) / soft, 0, 1)
            if clip_out and a >= away:
                tile = tile * np.clip((row - (ln.y + 0.10 * ln.size + home) * k) / soft, 0, 1)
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
