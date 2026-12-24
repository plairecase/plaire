"""Тон 3D-чехла — как у настоящего чехла в соседнем кадре (владелец 22.12: «Мне нужно соединять их вместе с настоящими»).

Один и тот же коньячный чехол в дублях владельца разный: в студии темнее, на солнце рыжее, в клубе почти оранжевый — и 3D
одного тона рядом смотрелся вклеенным. Перед монтажом кожа НАШЕГО рендера сдвигается к тону соседних планов. Съёмка не
меняется никогда («никаких фильтров, LUT и цветокоррекции»), стена и магниты рендера — тоже.

Замеры — `qc/leather.json`: медиана Lab кожи чехла по имени дубля, сделаны глазами по кадру (рамка на коже, без рук и бликов).
Дубля нет в таблице или тон и так близок — клип идёт как есть. Чёрная кожа в дублях тоже разная; у переходов без фона 3D-чехол
темнеет до настоящего, если тот темнее (на бумаге он почти чёрный), светлее не становится; в сценах чёрный меняем только по
маске чехла (hero_scenes): без неё тени на стене от него не отличить.
Сцены чистой студии (day_scenes, sc_st_*) от соседей не зависят: в каждом ролике чехол в них один и тот же — как в студийных
дублях владельца (разбор 24.12). Коньячная кожа там и отрендерена в этом тоне; чёрная выходит угольной — ей возвращается
глубина, а блики остаются; фольга и ремешок — как у раскрытого чехла в студии.
Чехол перехода летит из одного плана в другой — и тон его меняется вместе с миром за ним: на склейке он уже как во втором.

Фольга упаковок — так же (разбор 23.12): в дублях она светлая, лимонная или кремовая, а в рендере — тёмная оливковая, над
водой и вовсе зелёная: металл отражает сцену. Её тон — не одна точка, а пять, от складки до блика: рендер отдаёт рисунок
складок, съёмка — чем они светят. Чья фольга не замерена — берётся обычная лимонная.
"""
from __future__ import annotations

import json
import subprocess
import zlib
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

TABLE = Path(__file__).resolve().parents[1] / "qc" / "leather.json"
SKIN = (8.0, 12.0)                                                  # a* кожи: у стен и песка меньше 8, у коньяка — больше 14
DARK = ((8.0, 14.0), (36.0, 56.0))                                  # чёрная кожа: цветность и светлота ниже — фольга и магниты мимо
LIMIT = {"cognac": ((0.75, 1.12), (-6.0, 9.0), (-4.0, 14.0)),       # светлота (доля), a*, b*: дальше рендер теряет объём
         "black": ((0.55, 1.0), (0.0, 1.5), (-2.5, 0.0))}           # чёрный — только темнее и нейтральнее: осветлённый серо-зелёный
SCENE = {**LIMIT, "black": ((0.80, 1.0), (-2.5, 1.5), (-6.0, 0.0))}  # в сцене тёплый свет желтит и чёрную кожу — вернуть нейтральный
NEAR = 4.0                                                         # ΔE: ближе — глаз разницы не видит
STAY = (1.0, 0.0, 0.0)                                             # сдвиг, который ничего не меняет
STEPS = (5, 25, 50, 75, 95)                                        # фольга: на каких процентилях светлоты замерен её тон
GOLD = (72.0, 112.0)                                               # угол цвета фольги: у коньячного ремешка меньше, у зелени больше
FOIL_C = (14.0, 20.0)                                              # цветность: у стен (до 13), магнитов и чёрной кожи меньше
FOIL_PX = 150                                                      # точек фольги на кадр: меньше — её в клипе не видно
HOME = "sc_st_"                                                    # сцены чистой студии (render3d/day_scenes)
DEEP = 0.55                                                        # чёрная кожа в них: темнее этой доли тонут стежки и тиснение
STRAP = ((62.0, 66.0), (73.0, 77.0))                               # угол цвета коньячного ремешка: кожа рыжее (до 60°), фольга желтее
STRAP_L = 0.86                                                     # в студии он золотисто-коричневый, в рендере — светлее фольги
RISE = 2.2                                                         # во сколько раз контраст складок может вырасти: дальше видно зерно


class Shift(NamedTuple):
    light: float                                                   # доля светлоты
    a: float
    b: float
    base: float                                                    # светлота кожи самого рендера
    color: str = "cognac"


class Home(NamedTuple):
    """Чехол в чистой студии: чёрная кожа светлоты base темнеет до доли deep; коньячному — свой ремешок."""
    color: str
    deep: float = 1.0
    base: float = 20.0


class Foil(NamedTuple):
    """Фольга: угол цвета, с которого начинается, и тон (L, a, b) на STEPS — в рендере и в съёмке."""
    cut: float
    have: tuple
    want: tuple


@lru_cache(maxsize=1)
def _json() -> dict:
    try:
        return json.loads(TABLE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def table() -> dict:
    return _json().get("takes") or {}


def near(names, color: str = "cognac") -> tuple | None:
    """Средний тон кожи соседних планов; None — чехла этого цвета там нет или дубль не замерен."""
    got = [table()[n][color] for n in names if color in (table().get(n) or {})]
    return tuple(float(x) for x in np.mean(got, axis=0)) if got else None


def studio(color: str, inside: bool = False) -> list[str]:
    """Студийный дубль этого цвета (каким чехол видят на сайте): закрытый, inside — раскрытый; нет такого — пусто."""
    return [n for n in [((_json().get("studio") or {}).get(color) or {}).get("open" if inside else "shut")] if n]


def _lab(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img[..., :3].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)


def _step(v: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _dark(lab: np.ndarray) -> np.ndarray:
    return (1 - _step(np.hypot(lab[..., 1], lab[..., 2]), *DARK[0])) * (1 - _step(lab[..., 0], *DARK[1]))


def own(frames, color: str = "cognac") -> tuple | None:
    """Тон освещённой кожи самого рендера по кадрам RGB или RGBA (полоска и фольга внутри — не кожа): замеры съёмки —
    тоже по свету, а тень на боку чехла тянула бы медиану вниз, и рендер выходил пересвеченным."""
    got = []
    for f in frames:
        lab = _lab(f).reshape(-1, 3)
        if color == "black" and f.shape[2] != 4:
            continue
        keep = (_dark(lab) == 1) & (lab[:, 0] > 4) if color == "black" else \
            (lab[:, 1] > SKIN[1]) & (lab[:, 2] < 38) & (lab[:, 0] > 12)
        if f.shape[2] == 4:
            keep &= f[..., 3].reshape(-1) > 250
        if keep.sum() > 0.004 * len(lab):
            got.append(lab[keep][::7])
    if not got:
        return None
    lab = np.vstack(got)
    lo, hi = np.percentile(lab[:, 0], (50, 95))
    return tuple(float(x) for x in np.median(lab[(lab[:, 0] >= lo) & (lab[:, 0] <= hi)], axis=0))


def by(have: tuple | None, want: tuple | None, color: str = "cognac", limit: dict = LIMIT) -> Shift | None:
    """Сдвиг от тона рендера к нужному (в пределах limit); None — менять нечего."""
    if not have or not want or float(np.linalg.norm(np.subtract(want, have))) < NEAR:
        return None
    raw = want[0] / have[0], want[1] - have[1], want[2] - have[2]
    s = Shift(*(float(np.clip(x, *lim)) for x, lim in zip(raw, limit[color])), float(have[0]), color)
    return None if s[:3] == STAY else s


def turn(frames, before: str | None, after: str | None) -> dict:
    """Переход из плана before в план after: {цвет кожи: (сдвиг в начале, сдвиг в конце)}. Замера одного из планов нет —
    тон весь полёт по другому; нет обоих или менять нечего — цвета в ответе нет."""
    out = {}
    for c in LIMIT:
        want = [near([n], c) if n else None for n in (before, after)]
        have = own(frames, c) if any(want) else None
        if have:
            ends = [by(have, w or want[1 - i], c) for i, w in enumerate(want)]
            if any(ends):
                out[c] = tuple(e or Shift(*STAY, have[0], c) for e in ends)
    return out


def at(ends: dict, k: int, cut: int) -> list[Shift]:
    """Сдвиги turn() на кадре перехода k; cut — кадр, на котором план за чехлом сменился."""
    t = float(_step(np.float64(k), cut - 6.0, cut + 2.0))
    return [Shift(*(p + (q - p) * t for p, q in zip(a[:4], b[:4])), c) for c, (a, b) in ends.items()]


# ------------------------------------------------------------------ фольга упаковок
def _hue(lab: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.degrees(np.arctan2(lab[..., 2], lab[..., 1])), np.hypot(lab[..., 1], lab[..., 2])


def _is_foil(lab: np.ndarray, cut: float, mask: np.ndarray | None = None) -> np.ndarray:
    """Где фольга, 0…1: золотой угол цвета и цветность выше, чем у стены. Край мягкий, одиночные точки сжатия сглажены."""
    hue, c = _hue(lab)
    w = _step(hue, cut - 2.0, cut + 2.5) * (1 - _step(hue, GOLD[1], GOLD[1] + 8)) * _step(c, *FOIL_C) * _step(lab[..., 0], 4.0, 12.0)
    w = w if mask is None else w * mask
    return cv2.blur(w.astype(np.float32), (3, 3)) if w.ndim == 2 else w


def foil_like(names) -> tuple:
    """Тон настоящей фольги: из первого замеренного дубля по порядку, иначе — обычная лимонная."""
    t = _json().get("foil") or {}
    return tuple(tuple(x) for x in next((t[n] for n in names if n in t), t.get("") or ()))


def foil_of(frames, color: str = "cognac") -> tuple[float, tuple] | None:
    """Фольга рендера по кадрам RGB или RGBA (альфа — где чехол): (угол, с которого она начинается; тон на STEPS). Коньячный
    ремешок тоже желтоватый: граница — самое пустое место между ним и фольгой. None — внутри чехла не видно."""
    got, n = [], 0
    for f in frames:
        lab, n = _lab(f), n + 1
        hue, c = _hue(lab)
        keep = (hue > 60) & (hue < GOLD[1]) & (c > FOIL_C[1]) & (lab[..., 0] > 12)
        if f.shape[2] == 4:
            keep &= f[..., 3] > 250
        got.append(lab[keep])
    lab = np.vstack(got) if got else np.zeros((0, 3), np.float32)
    if len(lab) < FOIL_PX * max(n, 1):
        return None
    hue, cut = _hue(lab)[0], 62.0
    if color != "black":                                           # у чёрного ремешок чёрный — делить не с чем
        h = np.convolve(np.histogram(hue, bins=np.arange(60, 113))[0], (1, 2, 3, 2, 1), "same")
        cut = 60.5 + GOLD[0] - 62 + int(np.argmin(h[int(GOLD[0]) - 62:81 - 60]))    # между 70° и 81°
    lab = lab[hue > cut]
    if len(lab) < FOIL_PX * n:
        return None
    rows = []
    for v in np.percentile(lab[:, 0], STEPS):
        w = np.exp(-((lab[:, 0] - v) / 4.0) ** 2 / 2)
        rows.append(tuple(float((lab[:, j] * w).sum() / w.sum()) for j in range(3)))
    return cut, tuple(rows)


def foil(frames, names, color: str = "cognac") -> Foil | None:
    """Как перевести фольгу этого рендера в фольгу соседних дублей; None — её не видно или она и так такая."""
    have, want = foil_of(frames, color), foil_like(names)
    if not have or not want or float(np.linalg.norm(np.subtract(have[1][2], want[2]))) < 2 * NEAR:
        return None
    mid, light = have[1][2][0], np.array([w[0] for w in want])     # от середины к краям контраст растёт не больше чем в RISE раз
    room = RISE * (np.array([h[0] for h in have[1]]) - mid)
    light = np.where(room < 0, np.maximum(light, light[2] + room), np.minimum(light, light[2] + np.maximum(room, 1e-3)))
    return Foil(have[0], have[1], tuple((float(v), *w[1:]) for v, w in zip(light, want)))


def _shine(lab: np.ndarray, x: Foil) -> np.ndarray:
    """Те же складки, но светят как настоящие: светлота — с кривой рендера на кривую съёмки, цвет — тот, что у съёмки на ней."""
    h, w = np.array(x.have), np.array(x.want)
    low, high = np.r_[0.0, h[:, 0], 100.0], np.r_[0.0, w[:, 0], 100.0]
    low, high = np.maximum.accumulate(low + np.arange(7) * 1e-3), np.maximum.accumulate(high + np.arange(7) * 1e-3)
    L = np.interp(lab[..., 0], low, high)
    ab = [np.interp(L, w[:, 0], w[:, j]) + 0.4 * (lab[..., j] - np.interp(lab[..., 0], h[:, 0], h[:, j])) for j in (1, 2)]
    dim = np.clip(L / max(w[0, 0], 1.0), 0, 1)                     # темнее самой тёмной складки — и цвета меньше
    return np.stack([L, ab[0] * dim, ab[1] * dim], -1)


def _strap(lab: np.ndarray) -> np.ndarray:
    """Где коньячный ремешок, 0…1: ровная полоса своего цвета (фольга того же угла — в складках), кромка — вместе с ней."""
    hue, c = _hue(lab)
    m, m2 = cv2.blur(lab[..., 0], (9, 9)), cv2.blur(lab[..., 0] ** 2, (9, 9))
    own_ = _step(hue, *STRAP[0]) * (1 - _step(hue, *STRAP[1])) * _step(c, 38.0, 45.0)
    flat = own_ * (1 - _step(np.sqrt(np.maximum(m2 - m * m, 0)), 2.0, 4.0))
    return cv2.GaussianBlur((cv2.dilate(flat.astype(np.float32), np.ones((13, 13), np.uint8)) * own_).astype(np.float32), (0, 0), 1.2)


def _deepen(lab: np.ndarray, x: Home) -> np.ndarray:
    """Светлота чёрной кожи студийной сцены: матовое — глубже, а широкий блик остаётся. Искры зерна темнеют вместе с кожей
    вокруг: сама по себе светлая точка осталась бы, и кожа искрила бы, как наждак."""
    L, grey = lab[..., 0], 1 - _step(np.hypot(lab[..., 1], lab[..., 2]), *DARK[0])
    w = (grey * (1 - _step(L, 34.0, 46.0))).astype(np.float32)      # тень на стене — от 45
    near_ = cv2.blur((L * w).astype(np.float32), (25, 25)) / np.maximum(cv2.blur(w, (25, 25)), 1e-3)
    w = np.maximum(w, grey * (1 - _step(L, 62.0, 75.0)) * _step(cv2.blur(w, (15, 15)), 0.3, 0.55))
    return L * (1 - (1 - x.deep) * w * (1 - _step(near_, x.base, 2.2 * x.base)))


def paint(img: np.ndarray, shift: Shift | list[Shift] | None, wall: bool = False, mask: np.ndarray | None = None,
          shine: Foil | None = None, home: Home | None = None) -> np.ndarray:
    """Кадр рендера RGB(A) → он же с кожей в нужном тоне и фольгой shine. wall — и тёплую стену сделать нейтральнее, как фон
    студийных дублей (только на стыке, где кадры сравнивают в упор); mask (0–1) — где чехол: вне её не меняется ничего;
    home — кадр сцены чистой студии."""
    some = shift if isinstance(shift, list) else [shift] if shift else []
    if not some and not wall and not shine and not home:
        return img
    lab = _lab(img)
    if home and home.color == "black":
        lab[..., 0] = _deepen(lab, home)
    elif home:
        band = _strap(lab)[..., None]
        lab = lab * (1 - band) + (lab * np.float32([STRAP_L, 1, 1]) + np.float32([0, 1.5, 3.0])) * band
    if shine:
        gold = _is_foil(lab, shine.cut, mask)[..., None]
        lab = lab + (_shine(lab, shine).astype(np.float32) - lab) * gold
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    w = _step(a, *SKIN) * (1 - gold[..., 0] if shine else 1.0)
    bg = (1 - w) * (1 - _step(b, 18.0, 28.0)) if wall else 0.0
    out = [L, a - 0.5 * a * bg, b - 0.42 * b * bg]
    for x in some:
        skin = (w if x.color == "cognac" else _dark(lab)) * (1.0 if mask is None else mask)
        lit = skin * np.clip(L / x.base, 0, 1)                      # в тени цвета меньше, чем на свету
        out = [out[0] - L * (1 - x.light) * skin, out[1] + x.a * lit, out[2] + x.b * lit]
    rgb = np.clip(cv2.cvtColor(np.dstack(out).astype(np.float32), cv2.COLOR_LAB2RGB) * 255 + 0.5, 0, 255).astype(np.uint8)
    return np.dstack([rgb, img[..., 3]]) if img.shape[2] == 4 else rgb


# ------------------------------------------------------------------ клип целиком (ролик дня)
def read(path: Path):
    """Кадры клипа: RGB, у .webm — RGBA (чехол без фона)."""
    alpha = path.suffix == ".webm"
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate", "-of",
                        "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, c = int(p[0]), int(p[1]), 4 if alpha else 3
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", *(["-c:v", "libvpx-vp9"] if alpha else []), "-i", str(path), "-f", "rawvideo",
                           "-pix_fmt", "rgba" if alpha else "rgb24", "-"], stdout=subprocess.PIPE)
    out = []
    while len(b := pr.stdout.read(w * h * c)) == w * h * c:
        out.append(np.frombuffer(b, np.uint8).reshape(h, w, c))
    pr.wait()
    return out, p[2]


def write(frames: list, rate: str, out: Path) -> None:
    h, w, c = frames[0].shape
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    how = ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "12",
           "-b:v", "0", "-auto-alt-ref", "0", "-deadline", "good", "-cpu-used", "5", "-row-mt", "1"] if c == 4 else \
        ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "8", "-movflags",
         "+faststart"]
    out.parent.mkdir(parents=True, exist_ok=True)
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba" if c == 4 else "rgb24", "-s", f"{w}x{h}",
                           "-r", rate, "-i", "-", *how, *tags, "-an", str(out)], stdin=subprocess.PIPE)
    for f in frames:
        pr.stdin.write(f.tobytes())
    pr.stdin.close()
    if pr.wait():
        raise RuntimeError(f"{out.name}: клип в новом тоне не собрался")


def at_home(run, color: str, inside: bool) -> tuple[Home | None, Foil | None]:
    """Кадры всей студийной сцены → что в ней поправить: (кожа или ремешок, фольга). Чёрная кожа меряется на закрытом чехле —
    как и студийный дубль, с которым её сравнят на следующей склейке."""
    shine = foil(run[:: max(1, len(run) // 12)], studio(color, True), color) if inside else None
    if color != "black":
        return Home(color) if inside else None, shine
    want, got = near(studio(color), color), []
    for f in [f for f in run[len(run) // 2:] if not inside or foil_of([f], color) is None] or run:
        lab = _lab(f).reshape(-1, 3)
        got.append(lab[(np.hypot(lab[:, 1], lab[:, 2]) < 7) & (lab[:, 0] > 4) & (lab[:, 0] < 34), 0][::7])
    L = np.concatenate(got)
    if not want or len(L) < 0.0005 * len(got) * run[0].shape[0] * run[0].shape[1]:
        return None, shine
    base = float(np.percentile(L, 72))                             # середина освещённой половины, как в own()
    deep = float(np.clip(want[0] / base, DEEP, 1.0))
    return Home(color, deep, base) if deep < 0.97 else None, shine


def adapt(src: Path, out: Path, names, color: str = "cognac", inside: bool = False, run=(), home: bool = False) -> Shift | Home | Foil | None:
    """Сцена рендера → out в тоне соседних планов; inside — чехол в ней раскрыт, видна фольга; run — все куски этой сцены подряд
    (между ними только сменилась надпись): тон у них один и меряется по всем вместе; home — сцена чистой студии: тон студийный.
    None — менять нечего, берётся src."""
    want = near(names, color)
    if want is None and not inside:
        return None
    frames, rate = read(src)
    seen = [f for p in (run or [src]) for f in (frames if p == src else read(p)[0])[::4]]
    if home:
        case, shine = at_home(seen, color, inside)
        if case or shine:
            write([paint(f, None, shine=shine, home=case) for f in frames], rate, out)
        return case or shine
    shift = by(own(seen[:: max(1, len(seen) // 6)], color), want, color)
    shine = foil(seen[:: max(1, len(seen) // 12)], names, color) if inside else None
    if shift is None and shine is None:
        return None
    write([paint(f, shift, shine=shine) for f in frames], rate, out)
    return shift or shine


def adapt_turn(src: Path, out: Path, before: str | None, after: str | None, cut: int, inside: bool = False) -> dict | Foil | None:
    """Клип перехода → out: тон идёт от плана before к плану after, склейка — на кадре cut. None — менять нечего, берётся src."""
    if not inside and not any(near([n], c) for n in (before, after) if n for c in LIMIT):
        return None
    frames, rate = read(src)
    ends = turn(frames[:: max(1, len(frames) // 6)], before, after)
    shine = foil(frames[:: max(1, len(frames) // 12)], [n for n in (after, before) if n]) if inside else None
    if not ends and shine is None:
        return None
    write([paint(f, at(ends, k, cut), shine=shine) for k, f in enumerate(frames)], rate, out)
    return ends or shine


def montage(props: dict, segments: list, public: Path, color: str, name_of=lambda n: n, memo: dict | None = None, log=print) -> list[str]:
    """Ролик дня: 3D-планы (sc_st_*, sc_mo_*) и 3D-переходы — в тоне настоящих планов рядом. Меняет только src наших клипов; memo —
    {новый файл: исходный клип}: вторая сборка того же ролика красит исходный клип, а не уже покрашенный. → что подогнано."""
    from render3d.library_plan import opening
    memo, shows = {} if memo is None else memo, opening()          # shows — клипы, где чехол раскрыт: в них ещё и фольга
    clips, done = props.get("clips") or [], []
    real = [None if str(sg.name).startswith("lib3d/") else name_of(sg.name) for sg in segments]

    def fit(it: dict, names: list, how, inside: bool) -> None:
        src = memo.get(it["src"], it["src"])
        tones = [near([n], c) for n in names if n for c in LIMIT] + ([foil_like([n for n in names if n])] if inside else [])
        if not any(tones):
            return
        out = f"{src.rsplit('.', 1)[0]}_t{zlib.crc32(repr((names, tones)).encode()):08x}.{src.rsplit('.', 1)[1]}"
        try:
            got = how(public / src, public / out, names)
        except Exception as e:                                     # noqa: BLE001 — ролик выходит и с клипом как есть
            log(f"  тон 3D-чехла: {Path(src).name} — как есть ({str(e)[:120]})")
            return
        if got:
            memo[out], it["src"] = src, out
            done.append(", ".join(dict.fromkeys(n for n in names if n)))
            log(f"  тон 3D-чехла: {Path(src).name} — как в {done[-1]} ({say(got)})")
    scene = [str(c.get("lib3d") or "") for c in clips[:len(real)]]
    for k, c in enumerate(clips[:len(real)]):
        if scene[k].startswith((HOME, "sc_mo_")):
            open_, i, j = scene[k].rsplit("_", 1)[0] in shows, k, k
            while i and scene[i - 1] == scene[k]:                  # сцена разрезана между надписями: проба 24.12 — тон мерился по
                i -= 1                                             # кускам, и на невидимой склейке чехол светлел рывком (×0.80 → ×1.04)
            while j + 1 < len(real) and scene[j + 1] == scene[k]:
                j += 1
            run = [public / memo.get(clips[n]["src"], clips[n]["src"]) for n in range(i, j + 1)]
            home = scene[k].startswith(HOME)
            names = [] if home else [real[n] for n in (i - 1, j + 1) if 0 <= n < len(real) and real[n]]
            names += studio(color) if home or color != "black" else []      # чёрный в сценах с декорацией — как в рендере
            fit(c, list(dict.fromkeys(names)), lambda a, b, n, o=open_, r=run, h=home: adapt(a, b, n, color, o, r, h), open_)
    for x in props.get("sweeps") or []:
        k = next((i for i, c in enumerate(clips[:len(real)]) if c["from"] == x["at"]), None)
        if k:
            open_ = str(x.get("kind") or Path(x["src"]).name.rsplit("_", 2)[0]) in shows
            fit(x, [real[k - 1], real[k]], lambda a, b, n, cut=x["pre"], i=open_: adapt_turn(a, b, *n, cut, i), open_)
    return done


def say(got) -> str:
    """Сдвиг тона словами — в лог."""
    if isinstance(got, Home):
        return f"студийный: кожа ×{got.deep:.2f}" if got.color == "black" else "студийный: ремешок и фольга"
    if isinstance(got, Foil):
        return f"фольга: светлота {got.have[2][0]:.0f} → {got.want[2][0]:.0f}"
    if isinstance(got, dict):
        return "; ".join(f"{c}: светлота ×{p[0]:.2f} → ×{q[0]:.2f}" for c, (p, q) in got.items())
    return f"светлота ×{got[0]:.2f}, a {got[1]:+.0f}, b {got[2]:+.0f}"
