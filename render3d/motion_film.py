"""Ролик 3D motion из сцен sc_mo_* (владелец 22.12: «Сделай более естественный 3д motion. Посмотри на мои reference»,
«Также используй в 3д видео открытие чехла»).

Восемь сцен библиотеки под один трек: удар каждой сцены стоит на первой доле такта. Чехол падает на стол в короткой
тишине и раскрывается ровно на вступлении бита — внутри два презерватива.
Слова не наклеены поверх, а лежат на стене или столе декорации: та же камера, что в рендере, свет и тень проходят по
буквам, чехлы пролетают перед ними. Своего рендера нет — только клипы 3D-библиотеки, звук ударов из симуляции, музыка
и «вжухи» владельца. Тексты — английские, факты только из brand.json. Никуда не публикуется: файл идёт в Done/_film_TEST.

python -m render3d.motion_film --clips … --music … --sfx … --out …
"""
from __future__ import annotations

import argparse
import math
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from render3d import film_cut as fc, motion_scenes as mo

W, H, FPS = 1080, 1920, mo.FPS
PAINT = np.array([0.20, 0.13, 0.095], np.float32)                  # «краска» на штукатурке: умножение, фактура остаётся
SUN = np.array([245, 244, 240], np.float32)                        # финал — как солнечный свет на тени ниши (#F5F4F0 сайта)
LEAD = 1.12                                                        # шаг строк в долях кегля


@dataclass(frozen=True)
class Take:
    """Кусок ролика: сцена, цвет главного чехла и слова на декорации."""
    shot: str
    color: str
    lead: float                                                    # долей такта от склейки до главного удара
    lines: tuple = ()                                              # (строка, доля после склейки, когда встаёт)
    at: tuple = (0.0, 0.0)                                         # центр первой строки: (x, z) на стене, (x, y) на столе, см
    size: float = 4.0                                              # кегль, см
    y: float | None = None                                         # стена: расстояние от нуля, см; None — лежит на столе
    z: float = 0.0                                                 # высота стола, см
    deep: float = 1.0                                              # вытянутость букв вглубь стола: на экране — как в шрифте


# Трек, который в фильмах ещё не звучал, 129 ударов в минуту: голос без баса, на 29.4 с музыка замолкает на полсекунды,
# на 29.98 входит бас — там раскрывается чехол. Доли — по атакам ударных (ровная сетка, шаг 0.46515 с). Цвета чехлов —
# наоборот к первому ролику: те же сцены, другие кадры
NAME = "3d_motion_open"
TRACK = "ssstik.io_1796312983625.mp3"
DOWN = (22.540, 24.400, 26.261, 28.121, 29.982, 31.843, 33.703, 35.564)      # первые доли тактов, с
BEAT = 0.46515
FILM = (
    Take("sc_mo_land", "black", 1, (("This isn’t", None), ("a wallet.", None)), (0.0, 22.2), 5.2, y=36.0),
    Take("sc_mo_slide", "cognac", 1, (("Neither", 0.0), ("is this one.", 0.3)), (-1.45, 16.3), 3.88, deep=1.65),
    Take("sc_mo_domino", "black", 1.5, (("Or", 0.0), ("these.", 0.3)), (-10.1, 24.4), 3.2, y=46.0),
    Take("sc_mo_air", "cognac", 1.5, (("They’re", 0.0), ("condom", 0.75), ("cases.", 1.25)), (0.0, 22.6), 3.4, y=13.0),
    Take("sc_mo_open", "black", 2, (("Holds two.", 2.0),), (0.0, 9.6), 2.45, z=mo.OPEN_Z, deep=1.44),
    Take("sc_mo_stack", "cognac", 1.5, (("Ultra-slim.", 0.0),), (0.4, 19.5), 4.25, z=-3.4, deep=2.05),
    Take("sc_mo_table", "black", 1.33, (("Cognac", 0.0), ("or black.", 0.5)), (0.0, 18.9), 4.4, y=45.0),
    Take("sc_mo_rise", "cognac", 1.25, (), (0.0, 19.4), 4.0, y=16.0),
)
LOGO_AT, SITE_AT = 1.3, 1.8                                         # доля после склейки последней сцены: логотип, сайт


# ------------------------------------------------------------------ время
def timing(film=FILM, down=DOWN, beat: float = BEAT) -> list[dict]:
    """Куски по времени: t — начало в ролике, src — с какой секунды клипа, dur — длина, hit — удар; с. Склейки — на
    кадрах, удар сцены — на первой доле такта."""
    cuts = [d - tk.lead * beat for d, tk in zip(down, film)]
    zero = cuts[0]
    fr = [round((c - zero) * FPS) for c in cuts]
    out = []
    for k, (tk, d) in enumerate(zip(film, down)):
        hit = d - zero
        src = round((mo.SCENES[tk.shot]["accent"] - (hit - fr[k] / FPS)) * FPS)      # целый кадр клипа
        end = fr[k + 1] if k + 1 < len(film) else fr[k] + mo.SHOTS[tk.shot][1] - src
        if src < 0 or src + end - fr[k] > mo.SHOTS[tk.shot][1]:
            raise ValueError(f"{tk.shot}: клип короче куска ({src} + {end - fr[k]} кадров)")
        out.append({"t": fr[k] / FPS, "src": src / FPS, "dur": (end - fr[k]) / FPS, "hit": hit})
    return out


# ------------------------------------------------------------------ слова на декорации
def _project(shot: str, f: int, pts, frame) -> np.ndarray:
    """Точки сцены (см) → пиксели кадра f клипа (с единицы, как в рендере)."""
    P, T = mo.camera(shot, mo.SHOTS[shot][1])
    P, T = P[f], T[f]
    d = (T - P) / np.linalg.norm(T - P)
    r = np.cross(d, (0, 0, 1.0))
    r /= np.linalg.norm(r)
    q = np.asarray(pts, float) - P
    s = frame[1] * mo.CAMS[shot]["lens"] / 36.0 / (q @ d)
    return np.stack([frame[0] / 2 + (q @ r) * s, frame[1] / 2 - (q @ np.cross(r, d)) * s], -1)


def blur_px(shot: str, f: int, at, height: int) -> float:
    """Пятно нерезкости стены в кадре, px: буквы чуть мягче чехла, как и сама штукатурка вокруг них."""
    P, T = mo.camera(shot, mo.SHOTS[shot][1])
    d = (T[f] - P[f]) / np.linalg.norm(T[f] - P[f])
    s1 = float((np.array(mo.FOCUS.get(shot, (0, -0.6, 4.0))) - P[f]) @ d) * mo.CM * 1000
    s2 = float((np.asarray(at, float) - P[f]) @ d) * mo.CM * 1000
    lens = mo.CAMS[shot]["lens"]
    return lens / mo.CAMS[shot]["f"] * lens / (s1 - lens) * abs(s2 - s1) / s2 / 36.0 * height


def leather(img: np.ndarray) -> np.ndarray:
    """Где в кадре чехол, 0…1: кожа темнее или намного насыщеннее штукатурки. Смазанный край — частично."""
    hi, lo = img.max(2), img.min(2)
    sat = (hi - lo) / np.maximum(hi, 1)
    cognac = np.clip((sat - 0.30) / 0.22, 0, 1)
    black = np.clip((105 - hi) / 50, 0, 1)
    return cv2.GaussianBlur(np.maximum(cognac, black).astype(np.float32), (0, 0), 1.2)


def plane(tk: Take):
    """Плоскость слов: вправо по строке, вверх по буквам, начало. На столе строка идёт вдоль экрана, а не вдоль стола."""
    if tk.y is not None:
        return np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), np.array([0, tk.y, 0])
    P, T = mo.camera(tk.shot, mo.SHOTS[tk.shot][1])
    d = (T[38] - P[38])[:2] / np.linalg.norm((T[38] - P[38])[:2])
    return np.array([d[1], -d[0], 0]), np.array([d[0], d[1], 0]) * tk.deep, np.array([0, 0, tk.z])


_CACHE: dict = {}


def _text(s: str, px: int = 300) -> np.ndarray:
    if (s, px) not in _CACHE:
        _CACHE[s, px] = fc.text_mask(s, px)
    return _CACHE[s, px]


def box(tk: Take, f: int, center, size, frame=(W, H)) -> np.ndarray:
    """Углы строки на экране, px: center и size — см в плоскости слов."""
    ex, ey, o = plane(tk)
    c = o + ex * center[0] + ey * center[1]
    ex, ey = ex * size[0] / 2, ey * size[1] / 2
    return _project(tk.shot, f, [c - ex + ey, c + ex + ey, c + ex - ey, c - ex - ey], frame)


def paint(img: np.ndarray, tk: Take, f: int, mask: np.ndarray, center, size, up: float = 1.0, sun: bool = False) -> None:
    """Маска шириной и высотой size — краской на стене или столе. up — сколько строки уже поднялось из-за своей
    нижней кромки, 0…1. sun — не краска, а солнечный свет. Чехлы, которые пролетают перед надписью, её закрывают."""
    if up <= 0:
        return
    hh, ww = img.shape[:2]
    dst = box(tk, f, center, size, (ww, hh))
    m = fc._mip(mask, 2 * np.linalg.norm(dst[1] - dst[0]))
    h, w = m.shape
    if up < 1:
        n = int(round((1 - up) * h))
        m = np.vstack([np.zeros((n, w), np.float32), m[:h - n]])
    x0, y0 = np.floor(np.maximum(dst.min(0) - 14, 0)).astype(int)
    x1, y1 = np.ceil(np.minimum(dst.max(0) + 14, (ww, hh))).astype(int)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    go = cv2.getPerspectiveTransform(np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32), ((dst - (x0, y0)) * 2).astype(np.float32))
    m = cv2.warpPerspective(m, go, (2 * (x1 - x0), 2 * (y1 - y0)), flags=cv2.INTER_LINEAR)      # вдвое крупнее, потом 2 × 2
    m = cv2.resize(m, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
    ex, ey, o = plane(tk)
    s = 0.25 * blur_px(tk.shot, f, o + ex * center[0] + ey * center[1], hh)      # диск размытия ≈ гауссу с σ в четверть диаметра
    if s > 0.3:
        m = cv2.GaussianBlur(m, (0, 0), s)
    part = img[y0:y1, x0:x1]
    m = np.clip(m, 0, 1) * (1 - leather(part)) * 0.95
    if sun:
        part += m[..., None] * (SUN - part)
    else:
        part *= 1 - m[..., None] * (1 - PAINT)


def rows(tk: Take) -> list[tuple]:
    """Строки куска: (маска, центр, ширина и высота — см, доля после склейки или None, логотип ли)."""
    x, v = tk.at
    if tk is FILM[-1]:                                             # финал: логотип и сайт
        logo, site = fc.logo_mask(900), _text("plaire.eu")
        return [(logo, (x, v), (10.6, 10.6 * logo.shape[0] / logo.shape[1]), LOGO_AT, True),
                (site, (x, v - 2.5), (6.4, 6.4 * site.shape[0] / site.shape[1]), SITE_AT, True)]
    out = []
    for i, (s, when) in enumerate(tk.lines):
        m = _text(s)
        out.append((m, (x, v - i * LEAD * tk.size), (tk.size * m.shape[1] / 300, tk.size * m.shape[0] / 300), when, False))
    return out


def letter(img: np.ndarray, tk: Take, f: int, beats: float) -> None:
    """Все слова куска на кадр f клипа; beats — сколько долей прошло после склейки."""
    for m, center, size, when, logo in rows(tk):
        t = 9.0 if when is None else (beats - when) * BEAT
        if logo:                                                   # логотип только проявляется, без движения (19.12)
            if t > 0:
                paint(img, tk, f, m * fc.ease(t / 0.35), center, size, sun=True)
        else:
            paint(img, tk, f, m, center, size, fc.ease(t / 0.30))


# ------------------------------------------------------------------ сборка
def clip_name(tk: Take) -> str:
    return f"{tk.shot}_{tk.color}_v3.mp4"


def _frames(path: Path, first: int, n: int):
    cap = cv2.VideoCapture(str(path))
    for k in range(first + n):
        ok, im = cap.read()
        if not ok:
            raise RuntimeError(f"{path.name}: нет кадра {k}")
        if k >= first:
            if im.shape[:2] != (H, W):
                im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
            yield im[:, :, ::-1].astype(np.float32)
    cap.release()


def build(clips: Path, audio: Path | None, out: Path, sheet: Path | None = None, crf: int = 14) -> Path:
    cuts = timing()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ["-i", str(audio)] if audio else []
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
            "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-g", str(FPS)]
    cmd += ["-c:a", "aac", "-b:a", "320k", "-shortest"] if audio else []
    pr = subprocess.Popen(cmd + ["-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    cells, k = [], 0
    for tk, c in zip(FILM, cuts):
        first, n = round(c["src"] * FPS), round(c["dur"] * FPS)
        for j, img in enumerate(_frames(clips / clip_name(tk), first, n)):
            letter(img, tk, first + j + 1, j / FPS / BEAT)
            im = np.clip(img + 0.5, 0, 255).astype(np.uint8)
            pr.stdin.write(im.tobytes())
            if sheet is not None and k % 6 == 0:
                s = cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA)[:, :, ::-1].copy()
                cv2.putText(s, f"{k / FPS:.2f}", (6, 474), 0, 0.45, (0, 0, 0), 1)
                cells.append(s)
            k += 1
    pr.stdin.close()
    if pr.wait():
        raise RuntimeError("ffmpeg не собрал ролик")
    if cells:
        cells += [np.zeros_like(cells[0])] * (-len(cells) % 10)
        cv2.imwrite(str(sheet), np.vstack([np.hstack(cells[i:i + 10]) for i in range(0, len(cells), 10)]), [cv2.IMWRITE_JPEG_QUALITY, 84])
    return out


def cues(sfx: Path) -> list[dict]:
    """Звук: удары каждой сцены из симуляции (в папку sfx) и «вжух» на каждой склейке."""
    from audio import physics, scene_sound as ss
    from audio.sfx_plan import CUT_WHOOSH
    out = []
    for k, (tk, c) in enumerate(zip(FILM, timing())):
        x = ss.track(tk.shot, c["src"], c["dur"])
        if x is not None:
            physics.write(x, sfx / f"scene_film_{k}.wav")
            out.append({"t": c["t"], "kind": ss.KIND, "gain_db": ss.GAIN.get(tk.shot, -8.0), "force": True, "file": f"scene_film_{k}.wav",
                        "len": c["dur"], "accent": ss.main_hit(tk.shot, c["src"], c["dur"]), "over": ss.OVER.get(tk.shot, ss.OVER_ALL)})
        if k:                                                      # предмет влетает сразу после склейки — вжух на ней
            out.append({"t": round(c["t"] + 0.05, 3), "kind": "whoosh", "gain_db": -9.0, "force": True, "cut": k,
                        "prefer": CUT_WHOOSH})
    return out


def sound(music: Path, sfx: Path, out: Path, listing: list[str] | None = None, fetch=None, seed: int = 22) -> dict:
    """Звук ролика. listing — имена файлов папки SFX; fetch(имя) — принести файл в sfx (в CI — с Диска)."""
    from audio import mix, music as ms
    sfx.mkdir(parents=True, exist_ok=True)
    total = timing()[-1]["t"] + timing()[-1]["dur"]
    lib = mix.library([{"Name": n} for n in listing or []])
    got = mix.pick(lib, cues(sfx), random.Random(seed), duration=total)
    for name in {c["file"] for c in got if c["kind"] != "scene"}:
        if fetch and not (sfx / name).exists():
            fetch(name)
    got = [c for c in got if (sfx / c["file"]).exists()]
    tr = ms.Track(file=music.name, title="", bpm=60 / BEAT, start_s=DOWN[0] - FILM[0].lead * BEAT)
    r = ms.render(tr, music, got, sfx, total, out)
    return {"lufs": r["lufs"], "peak": r["true_peak"], "whoosh": [c["file"] for c in got if c["kind"] != "scene"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", type=Path, required=True, help="клипы 3D-библиотеки")
    ap.add_argument("--music", type=Path)
    ap.add_argument("--sfx", type=Path, default=Path("work/film/sfx"))
    ap.add_argument("--sfx-list", type=Path, help="имена файлов папки SFX, по одному в строке")
    ap.add_argument("--sfx-from", default="", help="откуда rclone берёт выбранные звуки, например gdrive:SFX")
    ap.add_argument("--out", type=Path, default=Path("work/film/3d_motion.mp4"))
    ap.add_argument("--sheet", type=Path)
    ap.add_argument("--small", type=Path, help="ещё и лёгкая копия (до 6.5 МБ)")
    ap.add_argument("--heard", type=Path, help="куда записать музыку фильма (audio/variety: ролики дня её пока не берут)")
    a = ap.parse_args()
    wav = None
    if a.music:
        wav = a.out.with_suffix(".wav")
        names = a.sfx_list.read_text(encoding="utf-8").splitlines() if a.sfx_list else [p.name for p in sorted(a.sfx.glob("*"))]
        bring = (lambda n: subprocess.run(["rclone", "copyto", f"{a.sfx_from}/{n}", str(a.sfx / n)], check=False)) if a.sfx_from else None
        info = sound(a.music, a.sfx, wav, names, bring)
        print(f"звук: {info['lufs']} LUFS, пик {info['peak']} дБ, вжухов {len(info['whoosh'])}")
    build(a.clips, wav, a.out, a.sheet)
    if a.small:
        fc.small(a.out, a.small)
    if a.heard:
        from audio import variety
        variety.film(a.heard, a.out.stem, TRACK, DOWN[0] - FILM[0].lead * BEAT)
    c = timing()
    print(f"{a.out.name}: {c[-1]['t'] + c[-1]['dur']:.2f} с, {len(c)} сцен, {math.ceil(a.out.stat().st_size / 1e5) / 10} МБ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
