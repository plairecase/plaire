"""Гибридный ролик: настоящая съёмка владельца, одна 3D-сцена между ней и 3D-переходы на склейках.

Владелец 22.12: «Я не хочу полностью 3д ролики. Мне нужно соединять их вместе с настоящими», «…были иногда переходы с
3д моделью и SFX», «И чтобы было разнообразие 3д роликов с 3д переходами!».

Каждый ролик — описание Film: планы по долям музыки, переходы, надписи. 3D занимает меньше трети; раскрытие или удар
3D-сцены стоит ровно на бит, а с неё — на настоящий чехол (в «two» — в той же позе и на том же месте кадра). Цвет съёмки не меняем
(только перевод HDR в обычный). Все склейки — на долях музыки, звук переходов — из их движения, щелчок — настоящий.
Исходники берутся с Диска при сборке, в репозиторий не попадают ни они, ни кадры, ни ролик.

python -m render3d.hybrid_film --film two --fetch --work work/film      # в CI: принести дубли, клипы 3D-библиотеки и трек
python -m render3d.hybrid_film --film two --work work/film              # собрать
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from render3d import film_cut as fc, leather, motion_scenes as mo, transitions as tr

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1080, 1920, 30


@dataclass(frozen=True)
class Shot:
    """План: имя исходника или клип 3D-библиотеки, доля склейки (0 — вступление бита), секунда исходника на ней."""
    src: str
    beat: float
    at: float = 0.0                                                # у 3D-сцены — её удар, что стоит на Film.hit (0 — главный)
    move: str = "drift"                                            # что делает кадр (camera)
    base: tuple = (1.0, 0.0, 0.0)                                  # масштаб и сдвиг кадра, px
    over: float = 1.25                                             # запас размера исходника под увеличение
    shut: float | None = None                                      # секунда исходника, когда створка легла на магнит: щелчок
    glide: tuple = (0.0, 0.0)                                      # сдвиг кадра на склейке, px: за GLIDE с кадр встаёт на своё место

    @property
    def three_d(self) -> bool:
        return self.src.startswith("sc_")


@dataclass(frozen=True)
class Line:
    text: str
    a: float                                                       # доли: встаёт и уходит
    b: float
    row: int = 0
    ink: bool = False                                              # тёмная — на светлом столе и стене


@dataclass(frozen=True)
class Film:
    name: str
    track: str
    drop: float                                                    # вступление бита и доля, с
    beat: float
    shots: tuple
    end: float                                                     # доля конца
    sweeps: tuple                                                  # 3D-переходы: (вид, цвет, доля склейки)
    text: tuple
    logo: float                                                    # доля, на которой проявляется логотип
    whip: tuple = ()                                               # склейки рывком вниз: чехол «падает» из рук в 3D
    hit: float = 0.0                                               # доля главного удара 3D-сцены
    color: str = "cognac"                                          # цвет чехла хука: на следующий день ролик — с другим
    post: tuple = ()                                               # соцсети: хук описания, третий хэштег, закреплённый комментарий


FILMS = {f.name: f for f in (
    # вопрос на улице и у фонтана, ответ раскрывается в 3D на вступлении бита и сменяется настоящим чехлом в той же позе
    Film("two", "ssstik.io_1796312864168.mp3", 44.870, 0.4920, (
        Shot("-6741131299191009673.MP4", -9, 2.75),
        Shot("IMG_8801.MOV", -5, 6.95, base=(1.30, 48.0, -20.0)),
        Shot("sc_mo_open_cognac", -2, move="match_out", over=1.0),
        Shot("IMG_1440.MOV", 2, 1.91, "match_in"),
        Shot("IMG_2012.MOV", 6, 7.02, shut=8.00),                  # щелчок — на долю 8
        Shot("IMG_1955.mov", 10, 5.25, base=(1.16, 60.0, 118.0), glide=(24.0, -118.0)),   # чехол — под упавшим 3D
        Shot("IMG_1438.MOV", 14, 0.30, "end", base=(1.42, 28.0, 150.0), over=1.5),
    ), 19, (("tr_cards", "cognac", -5), ("tr_slam", "black", 10), ("tr_doors", "cognac", 14)), (
        Line("How many condoms", -9, -2), Line("for one date?", -7, -2, 1),
        Line("Two.", 0.25, 6, ink=True), Line("Just in case.", 2.75, 6, 1, True),
        Line("Cognac", 8.4, 14, ink=True), Line("or black.", 10.8, 14, 1, True),
    ), 15, whip=(-2,), post=("How many condoms for one date?", "#datenight", "One, two or optimistic? 👇")),
    # в клубе чехол достают из кармана и открывают — на вступлении раскрывается 3D-чехол, за ним настоящий; под «Zero
    # drama.» чехлы парят, щелчок — настоящий, вместе с басом
    Film("pocket", "ssstik.io_1796313147311.mp3", 4.975, 0.6205, (
        Shot("IMG_7021.MOV", -3, 1.86),
        Shot("IMG_1278.mov", 0, 1.80, base=(1.09, 0.0, 84.0)),
        Shot("sc_mo_air_cognac", 3, over=1.0),
        Shot("IMG_2007.MOV", 6.5, 8.50, shut=9.43),                # щелчок — на долю 8, с басом
        Shot("IMG_2012.MOV", 9, 8.30),
        Shot("IMG_1438.MOV", 13, 0.60, "end", base=(1.42, 28.0, 150.0), over=1.5, glide=(-57.0, -158.0)),
    ), 17.5, (("tr_open", "cognac", 0), ("tr_hover", "black", 9), ("tr_slam", "cognac", 13)), (
        Line("One pocket.", -3, 0), Line("Two condoms.", 0.4, 3),
        Line("Zero drama.", 3.3, 6.5, ink=True), Line("Just a click.", 6.6, 9),
    ), 14.5, hit=4, post=("One pocket, two condoms, zero drama.", "#edc", "Jeans or jacket? 👇")),
    # весь в чёрном, с первого же удара музыки: сумка и чехол, очередь чехлов падает к арке — последний ровно в бочку, внутри
    # двое; настоящий щелчок — и двери из чехлов закрываются вслед за ним
    Film("black", "ssstik.io_1795780819059.mp3", 5.455, 0.6785, (
        Shot("IMG_2007.MOV", -0.5, 1.30),
        Shot("sc_mo_domino_black", 4, at=1.42, over=1.0),
        Shot("IMG_1386.MOV", 7, 1.75, base=(1.05, 0.0, 40.0)),
        Shot("IMG_1393.mov", 11, 2.863, shut=4.22),                # щелчок — на долю 13
        Shot("IMG_1384.MOV", 15, 0.30, "end", base=(1.36, -62.0, 150.0), over=1.5),
    ), 19.5, (("tr_open", "black", 7), ("tr_cards", "black", 11), ("tr_doors", "black", 15)), (
        Line("Dress code:", -0.5, 4), Line("black.", 0, 4, 1),
        Line("Guest list:", 4.5, 11, ink=True), Line("you + 2 condoms.", 7.8, 11, 1, True),
        Line("Doors close", 11.9, 15, ink=True), Line("with a click.", 13, 15, 1, True),
    ), 16, whip=(4,), hit=6, color="black", post=("Dress code: black.", "#allblack", "All black or a bit of cognac? 👇")),
)}
X, Y, SIZE, LEAD = 120, 270, 86, 95                                # крупно, но «How many condoms» — в безопасной зоне TikTok
LOGO_W, LOGO_Y, SITE_SIZE, SITE_AFTER = 520, 300, 58, 0.25         # как карточка конца роликов дня (EndFrame.tsx)
GLIDE = 0.6                                                        # с
SCRIM = 0.38                                                       # затемнение под белой надписью (brand.ts)
INK, WHITE = np.array([18, 18, 18], np.float32), np.array([255, 255, 255], np.float32)


# ------------------------------------------------------------------ время
def frame_of(m: Film, beat: float) -> int:
    return round((beat - m.shots[0].beat) * m.beat * FPS)


def beat_of(m: Film, f: int) -> float:
    return f / FPS / m.beat + m.shots[0].beat


def total(m: Film) -> int:
    return frame_of(m, m.end)


def scene(s: Shot) -> str:
    return s.src.rsplit("_", 1)[0]


def accent(s: Shot) -> float:
    """Секунда клипа 3D-сцены, которая стоит на доле Film.hit."""
    return s.at or mo.SCENES[scene(s)]["accent"]


def timing(m: Film) -> list[dict]:
    """Планы по кадрам: from, n, src — первый кадр исходника. Главный удар 3D-сцены — ровно на его доле."""
    out = []
    for k, s in enumerate(m.shots):
        a, b = frame_of(m, s.beat), frame_of(m, m.shots[k + 1].beat) if k + 1 < len(m.shots) else total(m)
        at = s.at if not s.three_d else accent(s) - (frame_of(m, m.hit) - a) / FPS
        out.append({"shot": s, "from": a, "n": b - a, "src": at})
    return out


def sweeps(m: Film) -> list[dict]:
    return [{"kind": k, "color": c, "at": frame_of(m, b), "pre": tr.CUT[k] - 1, "dur": tr.SHOTS[k][1], "full": True}
            for k, c, b in m.sweeps]


# ------------------------------------------------------------------ камера: (масштаб, сдвиг x, y в px кадра 1080 × 1920)
# стык 3D → съёмка (замер 22.12): у 3D в кадре склейки центр чехла (0,512; 0,992) ширины кадра, длинная сторона 0,857; у
# IMG_1440 на 1,91 с — (0,517; 0,827), 0,814. Обоим — одно место и размер; дальше съёмка сама отъезжает
MATCH = {"scale": 1.08, "up": -76.0}


def _smooth(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def match_in() -> tuple[float, float, float]:
    s3, up = MATCH["scale"], MATCH["up"]
    s = s3 * 0.857 / 0.814
    x = (0.512 - 0.5) * W * s3 - (0.517 - 0.5) * W * s
    y = (0.992 * W - H / 2) * s3 + up - (0.827 * W - H / 2) * s
    return s, x, y


def camera(s: Shot, t: float, d: float) -> tuple[float, float, float]:
    """t — секунды после склейки, d — длина плана."""
    if s.move == "match_out":
        u = _smooth((t - 0.45 * d) / (0.55 * d))
        return 1 + (MATCH["scale"] - 1) * u, 0.0, MATCH["up"] * u
    if s.move == "match_in":
        k, x, y = match_in()
        u = _smooth(t / d)
        return k + (1.06 - k) * u, x * (1 - u), y + (50.0 - y) * u
    k, x, y = s.base
    k = k - 0.05 * _smooth(t / d) if s.move == "end" else k * (1 + 0.035 * t / d)      # конец чуть отъезжает, остальные — чуть ближе
    g = 1 - _smooth(t / GLIDE)
    return k, x + s.glide[0] * g, y + s.glide[1] * g


def _place(img: np.ndarray, cam: tuple, size: tuple, whip: float = 0.0) -> np.ndarray:
    """Кадр исходника → кадр ролика. whip — рывок вниз: −1…0 уходящий план, 0…1 входящий (ClipLayer, whip_blur)."""
    ww, hh = size
    s, x, y = cam
    q = abs(whip)
    s *= 1 + 0.16 * q
    y += -0.07 * H * q if whip < 0 else 0.07 * H * q
    k = hh / H
    z = s * ww / img.shape[1]
    M = np.float32([[z, 0, ww / 2 + x * k - z * img.shape[1] / 2], [0, z, hh / 2 + y * k - z * img.shape[0] / 2]])
    out = cv2.warpAffine(img, M, (ww, hh), flags=cv2.INTER_CUBIC if z > 0.9 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    n = int(170 * k * q)
    return cv2.blur(out, (1, n)) if n > 1 else out


# ------------------------------------------------------------------ слова
_M: dict = {}


def _mask(text: str, px: int, track: float = -0.012) -> np.ndarray:
    if (text, px) not in _M:
        _M[text, px] = fc.text_mask(text, px, 600, track)
    return _M[text, px]


def _over(img: np.ndarray, m: np.ndarray, x: int, y: int, color, op: float = 1.0) -> None:
    h, w = m.shape
    y0, y1, x0, x1 = max(y, 0), min(y + h, img.shape[0]), max(x, 0), min(x + w, img.shape[1])
    if y1 <= y0 or x1 <= x0:
        return
    a = (m[y0 - y:y1 - y, x0 - x:x1 - x] * op)[..., None]
    img[y0:y1, x0:x1] += a * (color - img[y0:y1, x0:x1])


def words(img: np.ndarray, m: Film, f: int) -> None:
    """Надписи на кадр f: строка поднимается из-за своей нижней кромки, вторая — под первой. Гаснет к кадру склейки: на новом
    плане от прежней надписи не остаётся и тени."""
    k, beat = img.shape[0] / H, beat_of(m, f)
    on = [ln for ln in m.text if ln.a - 1e-6 <= beat and f < frame_of(m, ln.b)]

    def left(ln: Line) -> float:
        return min(1.0, (frame_of(m, ln.b) - f) / 4)
    white = [left(ln) * min(1.0, 1.0 if ln.a == m.shots[0].beat else (beat - ln.a) * m.beat / 0.2) for ln in on if not ln.ink]
    if white:                                                      # мягкое затемнение под белой надписью, без видимого края
        y = np.arange(img.shape[0]) / k
        g = np.interp(y, [40, 270, 500, 860], [0, 1, 0.8, 0]) * SCRIM * max(white)
        img *= 1 - g[:, None, None].astype(np.float32)
    for ln in on:
        t = (beat - ln.a) * m.beat
        up = 1.0 if ln.a == m.shots[0].beat else fc.ease(t / 0.30)  # хук читается с первого кадра
        op = left(ln)
        mk = _mask(ln.text, round(SIZE * k))
        if up < 1:
            n = int(round((1 - up) * mk.shape[0]))
            mk = np.vstack([np.zeros((n, mk.shape[1]), np.float32), mk[:mk.shape[0] - n]])
        x, y = round(X * k), round((Y + ln.row * LEAD) * k)
        if not ln.ink:                                             # белая на съёмке: мягкая тень, как в роликах дня
            pad = round(36 * k)
            b = np.pad(mk, pad)
            soft = 0.55 * cv2.GaussianBlur(b, (0, 0), 14 * k) + 0.45 * cv2.GaussianBlur(b, (0, 0), 4 * k)
            _over(img, np.clip(soft, 0, 1), x - pad, y - pad + round(2 * k), np.zeros(3, np.float32), 0.75 * op)
        _over(img, mk, x, y, INK if ln.ink else WHITE, op)


def card(img: np.ndarray, m: Film, f: int) -> None:
    """Логотип и сайт — только проявляются (владелец 19.12: без наезда на логотип)."""
    k, t = img.shape[0] / H, (beat_of(m, f) - m.logo) * m.beat
    if t < 0:
        return
    key = ("logo", round(LOGO_W * k))
    if key not in _M:
        _M[key] = fc.logo_mask(round(LOGO_W * k))
    logo, site = _M[key], _mask("plaire.eu", round(SITE_SIZE * k), 0.03)
    _over(img, logo, round((img.shape[1] - logo.shape[1]) / 2), round(LOGO_Y * k), INK, fc.ease(t / 0.5))
    _over(img, site, round((img.shape[1] - site.shape[1]) / 2), round(LOGO_Y * k) + logo.shape[0] + round(30 * k), INK,
          fc.ease((t - SITE_AFTER) / 0.45))


# ------------------------------------------------------------------ сборка
def _raw(path: Path, pix: str, start: float = 0.0, n: int | None = None, alpha: bool = False):
    """Кадры видео: rgb24 или rgba, как есть (размер — из файла)."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, c = int(p[0]), int(p[1]), len(pix.replace("24", ""))
    cmd = ["ffmpeg", "-nostdin", "-v", "error"] + (["-c:v", "libvpx-vp9"] if alpha else []) + ["-i", str(path)]
    cmd += ["-vf", f"trim=start={start - 0.5 / FPS:.4f},setpts=PTS-STARTPTS"] if start > 0 else []
    cmd += (["-frames:v", str(n)] if n else []) + ["-f", "rawvideo", "-pix_fmt", pix, "-"]
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size, got = w * h * c, 0
    while True:
        b = pr.stdout.read(size)
        if len(b) < size:
            break
        got += 1
        yield np.frombuffer(b, np.uint8).reshape(h, w, c)
    pr.wait()
    if n and got < n:
        raise RuntimeError(f"{path.name}: кадров {got} из {n}")


def take_file(work: Path, k: int, s: Shot) -> Path:
    return work / f"{s.src}_v3.mp4" if s.three_d else work / f"take_{k}.mp4"


def sweep_file(work: Path, x: dict) -> Path:
    return work / f"{x['kind']}_{x['color']}_v3.webm"


def tones(m: Film, work: Path) -> tuple[dict, dict]:
    """Тон 3D-чехла — по настоящему в соседних планах (leather): {номер плана: сдвиг}, {кадр склейки перехода: сдвиги от плана
    до склейки к плану после}. Стык «та же поза» — ровно по кадру, на который он выходит."""
    t = timing(m)
    src = [None if c["shot"].three_d else c["shot"].src for c in t]

    def shift(path: Path, names: list) -> leather.Shift | None:
        want = leather.near([n for n in names if n])
        return want and leather.by(leather.own(list(_raw(path, "rgb24"))[::8]), want)
    shots = {k: shift(take_file(work, k, c["shot"]), src[k + 1:k + 2] if c["shot"].move == "match_out" else src[k - 1:k + 2:2])
             for k, c in enumerate(t) if c["shot"].three_d}
    turns = {}
    for x in sweeps(m):
        k = next(i for i, c in enumerate(t) if c["from"] == x["at"])
        turns[x["at"]] = leather.turn(list(_raw(sweep_file(work, x), "rgba", alpha=True))[::8], src[k - 1], src[k])
    return shots, turns


def frames(m: Film, work: Path, size: tuple = (W, H)):
    """Готовые кадры ролика по порядку (float RGB)."""
    ww, hh = size
    sw, (tone, tone_sw) = sweeps(m), tones(m, work)
    over = [(x["at"] - x["pre"], x, _raw(sweep_file(work, x), "rgba", alpha=True)) for x in sw]
    whips, slams = [frame_of(m, b) for b in m.whip], [x["at"] for x in sw if x["kind"] == "tr_slam"]
    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        src = _raw(take_file(work, k, s), "rgb24", c["src"] if s.three_d else 0.0, c["n"])
        for j, im in enumerate(src):
            f = c["from"] + j
            cam = camera(s, j / FPS, c["n"] / FPS)
            hit = next((f - a for a in slams if 0 <= f - a < 7), None)
            if hit is not None:                                    # чехол шлёпнулся на кадр — план вздрагивает
                cam = (cam[0] * (1 + 0.10 * (1 - fc.ease(hit / 7))), cam[1], cam[2])
            whip = next((-((f - a + 6) / 6) ** 2 if f < a else 1 - fc.ease((f - a) / 7) for a in whips if a - 6 <= f < a + 7), 0.0)
            im = _place(im, cam, size, whip)
            img = (leather.paint(im, tone[k], wall=s.move == "match_out") if s.three_d else im).astype(np.float32)
            words(img, m, f)
            for start, x, it in over:
                if start <= f < start + x["dur"]:
                    o = next(it)
                    if o.shape[:2] != (hh, ww):
                        o = cv2.resize(o, (ww, hh), interpolation=cv2.INTER_AREA)
                    o = leather.paint(o, leather.at(tone_sw[x["at"]], f - start, x["pre"]))
                    a = o[..., 3:].astype(np.float32) / 255
                    img += a * (o[..., :3] - img)
            card(img, m, f)
            yield f, img


def build(m: Film, work: Path, audio: Path | None, out: Path, sheet: Path | None = None, size: tuple = (W, H), crf: int = 14) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-"]
    cmd += ["-i", str(audio)] if audio else []
    # поток — как у роликов дня (render/export): Instagram не берёт больше 25 Мбит/с
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
            "-maxrate", "20M", "-bufsize", "40M", "-profile:v", "high", "-level", "4.2", "-g", str(2 * FPS),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    cmd += ["-c:a", "aac", "-b:a", "320k", "-shortest"] if audio else []
    pr = subprocess.Popen(cmd + ["-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    cells = []
    for f, img in frames(m, work, size):
        im = np.clip(img + 0.5, 0, 255).astype(np.uint8)
        pr.stdin.write(im.tobytes())
        if sheet is not None and f % 6 == 0:
            s = cv2.resize(im, (216, 384), interpolation=cv2.INTER_AREA)[:, :, ::-1].copy()
            cv2.putText(s, f"{f / FPS:.2f}", (5, 378), 0, 0.42, (0, 0, 255), 1, cv2.LINE_AA)
            cells.append(s)
    pr.stdin.close()
    if pr.wait():
        raise RuntimeError("ffmpeg не собрал ролик")
    if cells:
        cells += [np.zeros_like(cells[0])] * (-len(cells) % 12)
        cv2.imwrite(str(sheet), np.vstack([np.hstack(cells[i:i + 12]) for i in range(0, len(cells), 12)]), [cv2.IMWRITE_JPEG_QUALITY, 84])
    return out


# ------------------------------------------------------------------ звук
def cues(m: Film, sfx: Path) -> list[dict]:
    """Удары 3D-сцены, «вжух» и свой звук каждого перехода, настоящий щелчок на закрытии чехла в руках."""
    from audio import live_click, physics, scene_sound as ss
    from audio.sfx_plan import CUT_WHOOSH
    from planner import tr3d
    out = []
    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        if s.three_d:
            shot, dur, name = scene(s), c["n"] / FPS, f"scene_film_{k}.wav"
            physics.write(ss.track(shot, c["src"], dur), sfx / name)
            out.append({"t": c["from"] / FPS, "kind": ss.KIND, "gain_db": ss.GAIN.get(shot, -8.0), "force": True, "file": name, "len": dur,
                        "accent": round(accent(s) - c["src"], 3) if s.at else ss.main_hit(shot, c["src"], dur), "over": ss.OVER.get(shot, ss.OVER_ALL)})
    for b in m.whip:
        out.append({"t": round(frame_of(m, b) / FPS - 0.10, 3), "kind": "whoosh", "gain_db": -10.0, "force": True, "prefer": CUT_WHOOSH})
    for x in sweeps(m):
        tr3d.sfx(out, x, FPS)
    ss.sweeps(out, sweeps(m), FPS, sfx, tag="film", log=lambda t: None)
    for c in timing(m):
        if c["shot"].shut is not None:
            out.append({"t": round(c["from"] / FPS + c["shot"].shut - c["src"], 3), "kind": "magnet", "gain_db": live_click.GAIN, "force": True,
                        "live": True, "shut": True})
    return sorted(out, key=lambda c: c["t"])


def sound(m: Film, music: Path, sfx: Path, out: Path, listing: list[str], fetch=None, seed: int = 22) -> dict:
    """Звук ролика. listing — имена файлов папки SFX; fetch(имя) — принести файл в sfx (в CI — с Диска)."""
    from audio import live_click, mix, music as ms
    sfx.mkdir(parents=True, exist_ok=True)
    long = total(m) / FPS
    lib = mix.library([{"Name": n} for n in listing])
    if (sfx / live_click.NAME).exists():
        lib["magnet"] = [live_click.NAME]
    got = mix.pick(lib, cues(m, sfx), random.Random(seed), duration=long)
    for name in {c["file"] for c in got if c["kind"] != "scene"}:
        if fetch and not (sfx / name).exists():
            fetch(name)
    got = [c for c in got if (sfx / c["file"]).exists()]
    track = ms.Track(file=music.name, title="", bpm=60 / m.beat, start_s=m.drop + m.shots[0].beat * m.beat)
    r = ms.render(track, music, got, sfx, long, out)
    return {"lufs": r["lufs"], "peak": r["true_peak"], "sfx": [(round(c["t"], 2), c["kind"], c["file"]) for c in got]}


# ------------------------------------------------------------------ исходники (только в CI)
def fetch(m: Film, work: Path) -> None:
    """Дубли владельца → нужные куски (30 к/с, без изменения цвета: только HDR → обычный), клипы 3D-библиотеки, трек."""
    from analyze import drive
    from audio import live_click
    from planner import media
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    dcfg, rc = cfg["drive"], cfg.get("real_click") or {}
    (work / "sfx").mkdir(parents=True, exist_ok=True)
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    files = {f["name"]: f for f in (index.get("files") or {}).values() if not f.get("deleted")}

    def bring(name: str) -> tuple[Path, dict]:
        f = files[name]
        return drive.download(dcfg["sources"], f.get("path") or f["name"], work / "src" / f["name"], f.get("size"), f.get("id")), f.get("probe") or {}

    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        if s.three_d:
            drive.download(f"{dcfg['state']}/3d_library", f"{s.src}_v3.mp4", take_file(work, k, s))
            continue
        src, probe = bring(s.src)
        tm = media.TONEMAP[cfg["render"]["hdr_tonemap"]] + "," if probe.get("hdr") else ""
        big = min(s.over, max(1.0, min(int(probe.get("width") or W), int(probe.get("height") or W)) / W))
        w, h = 2 * round(W * big / 2), 2 * round(H * big / 2)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{c['src']:.4f}", "-i", str(src), "-vf",
                        f"fps={FPS},{tm}scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}", "-frames:v", str(c["n"]),
                        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "8", "-pix_fmt", "yuv420p", str(take_file(work, k, s))], check=True)
        print(f"{s.src}: {c['src']:.2f} с, {c['n']} кадров, {w}×{h}", flush=True)
    if rc.get("file"):                                             # настоящий щелчок магнита — из съёмки владельца
        live_click.build(bring(rc["file"])[0], float(rc["at"]), work / "sfx" / live_click.NAME)
    for x in sweeps(m):
        drive.download(f"{dcfg['state']}/3d_library", sweep_file(work, x).name, sweep_file(work, x))
    drive.download(dcfg["music"], m.track, work / "music.mp3")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", choices=sorted(FILMS), required=True)
    ap.add_argument("--fetch", action="store_true", help="только принести исходники в папку --work")
    ap.add_argument("--work", type=Path, default=Path("work/film"))
    ap.add_argument("--sfx-list", type=Path, help="имена файлов папки SFX, по одному в строке")
    ap.add_argument("--sfx-from", default="", help="откуда rclone берёт выбранные звуки, например gdrive:SFX")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--sheet", type=Path)
    ap.add_argument("--small", type=Path, help="ещё и лёгкая копия (до 6.5 МБ)")
    ap.add_argument("--heard", type=Path, help="только записать музыку фильма сюда (audio/variety: ролики дня её пока не берут)")
    ap.add_argument("--scale", type=float, default=1.0, help="для быстрых проб: доля размера кадра")
    ap.add_argument("--silent", action="store_true")
    a = ap.parse_args()
    m = FILMS[a.film]
    if a.fetch:
        fetch(m, a.work)
        return 0
    if a.heard:                                                    # фильмы собираются рядом — запись отдельным шагом, в конце
        from audio import variety
        variety.film(a.heard, f"hybrid_{m.name}", m.track, m.drop + m.shots[0].beat * m.beat)
        return 0
    out, wav, sfx = a.out or a.work / f"hybrid_{m.name}.mp4", None, a.work / "sfx"
    if not a.silent:
        wav = out.with_suffix(".wav")
        names = a.sfx_list.read_text(encoding="utf-8").splitlines() if a.sfx_list else [p.name for p in sorted(sfx.glob("*"))]
        bring = (lambda n: subprocess.run(["rclone", "copyto", f"{a.sfx_from}/{n}", str(sfx / n)], check=False)) if a.sfx_from else None
        info = sound(m, a.work / "music.mp3", sfx, wav, names, bring)
        print(f"звук: {info['lufs']} LUFS, пик {info['peak']} дБ; " + ", ".join(f"{t:.2f} {k} {n}" for t, k, n in info["sfx"]))
    build(m, a.work, wav, out, a.sheet, (2 * round(W * a.scale / 2), 2 * round(H * a.scale / 2)), 14 if a.scale == 1 else 20)
    if a.small:
        fc.small(out, a.small)
    print(f"{out.name}: {total(m) / FPS:.2f} с, {math.ceil(out.stat().st_size / 1e5) / 10} МБ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
