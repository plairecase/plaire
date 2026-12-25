"""Гибридный ролик: одна сцена настоящей съёмки по порядку, 3D продолжает её там, где глазом не увидеть.

Владелец 22.12: «Мне нужно соединять их вместе с настоящими», «Надо придумать логическую цепочку видео… чтобы видео имело
смысл», «И видео должны тоже идти по логике», «Не надо цифры!», «Хочу больше motion текста, чтобы он мог быть и сзади чехла»;
23.12: «Я не хочу чтобы он поднимался», «Мне не нравится как текст уходит вниз, пусть он будет на одной высоте», «открытие двери
на 3д анимации вообще не подходит» (в «Black» — ступени, переход со створками из чехлов — оставить); 24.12: «Убери 3д motion
с водой. Не добавляй ее никогда» — в «Two» чехол раскрывают настоящие руки, из 3D остался переход.

Каждый ролик — описание Film: один чехол, одна мысль, планы в том порядке, в каком всё происходит (достали → раскрыли →
внутри два → закрыли). Основа — один дубль; 3D-сцена начинается в той же позе, в какой чехол в руке, и кончается в позе
следующего настоящего плана. Надписи — плоские (kinetic), все на одной высоте: слова проявляются на своих местах по очереди и
там же гаснут, развязка встаёт со щелчком. Главный удар сцены и щелчок — на долях музыки, звук — из движения, щелчок —
настоящий. Цвет съёмки не меняем (только перевод HDR в обычный). Исходники берутся с Диска при сборке, в репозиторий не
попадают ни они, ни кадры, ни маски, ни ролик.

python -m render3d.hybrid_film --film two --fetch --work work/film      # в CI: принести дубли, клипы 3D-библиотеки и трек
python -m render3d.hybrid_film --film two --masks --work work/film      # маски рук, чехла и сумки (готовые — с Диска)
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

from render3d import film_cut as fc, hero_scenes as hero, kinetic, leather, matte, motion_scenes as mo, transitions as tr
from render3d.kinetic import TOP, Line

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1080, 1920, 30


@dataclass(frozen=True)
class Shot:
    """План: имя исходника или клип 3D-библиотеки, доля склейки (0 — вступление бита), секунда исходника на ней."""
    src: str
    beat: float
    at: float = 0.0                                                # у 3D-сцены — её удар, что стоит на Film.hit (0 — главный)
    move: str = "still"                                            # still — как снято; drift — чуть ближе; end — чуть дальше
    base: tuple = (1.0, 0.0, 0.0)                                  # масштаб и сдвиг кадра, px
    over: float = 1.0                                              # запас размера исходника под увеличение
    shut: float | None = None                                      # секунда исходника, когда створка легла на магнит: щелчок
    glide: tuple = (0.0, 0.0)                                      # сдвиг кадра на склейке, px: за GLIDE с кадр встаёт на своё место
    slow: tuple = ()                                               # секунды исходника, между которыми время идёт вдвое медленнее
    melt: int = 0                                                  # кадров наплыва: поза та же, а свет 3D и съёмки чуть разный
    masks: tuple = ()                                              # что перед надписью: (предмет, секунда исходника, точки — matte)
    hold: tuple = ()                                               # (секунда после склейки, px): кадр плавно едет за чехлом — он под логотипом

    @property
    def three_d(self) -> bool:
        return self.src.startswith("sc_")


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
    hit: float = 0.0                                               # доля главного удара 3D-сцены
    color: str = "cognac"                                          # цвет чехла: на следующий день ролик — с другим
    post: tuple = ()                                               # соцсети: хук описания, третий хэштег, закреплённый комментарий


# что встаёт перед надписями: точки SAM 2.1 — доли кадра, минус — «это не он» (замер 22.12 по кадрам владельца)
TERRACE_PICK = (("bag", 2.848, "0.45,0.72;0.15,0.72;0.8,0.75;0.36,0.457;0.62,0.53;-0.42,0.53;-0.3,0.3;-0.5,0.93"),
                ("hands", 4.015, "0.62,0.6;0.75,0.58;0.88,0.48;-0.6,0.4;-0.3,0.65"), ("case", 2.848, "0.86,0.89;-0.6,0.8"))
TERRACE_OPEN = (("bag", 6.50, "0.15,0.6;0.25,0.7;0.3,0.385;-0.12,0.36;-0.6,0.2;-0.4,0.92"),
                ("hands", 6.50, "0.65,0.43;0.8,0.36;0.93,0.45;0.85,0.75;-0.6,0.2;-0.9,0.6"), ("case", 6.50, "0.45,0.5;0.7,0.7;0.55,0.57"))
TABLE_SHUT = (("case", 7.295, "0.3,0.15;0.75,0.5;0.6,0.63;0.5,0.42"), ("hands", 7.295, "0.1,0.17;0.04,0.4;0.3,0.7;0.65,0.87;0.05,0.62;-0.8,0.1;-0.9,0.7"),
              ("hands", 9.295, "0.2,0.65;0.35,0.5;0.1,0.23;-0.77,0.52;-0.8,0.1"))
CLUB = (("hands", 3.683, "0.62,0.35;0.68,0.6;0.1,0.8;0.2,0.92;-0.3,0.3;-0.35,0.55;-0.9,0.3"),
        ("hands", 2.583, "0.25,0.6;0.08,0.35;0.9,0.33;0.92,0.45;-0.5,0.2;-0.5,0.45"), ("case", 3.683, "0.5,0.88;0.35,0.92;0.75,0.83"))
BAG_OUT = (("hands", 0.876, "0.1,0.37;0.45,0.42;-0.15,0.15;-0.7,0.3"), ("hands", 2.510, "0.25,0.25;0.1,0.2;0.25,0.75;-0.15,0.5;-0.7,0.3"),
           ("case", 2.510, "0.45,0.45;0.3,0.48;-0.7,0.25"), ("dark", 0.876, "0.65,0.1;0.7,0.3;0.4,0.2;0.4,0.55;0.75,0.75;-0.15,0.15;-0.45,0.42;-0.95,0.3"))
BAG_SHUT = (("hands", 8.713, "0.15,0.35;0.4,0.77;0.65,0.76;0.08,0.82;-0.2,0.6;-0.15,0.1"), ("case", 8.713, "0.4,0.33;0.8,0.6;0.55,0.5;-0.65,0.1"),
            ("dark", 8.713, "0.65,0.1;0.8,0.3;0.42,0.2;0.9,0.6;-0.15,0.1;-0.55,0.45;-0.95,0.3"))

FILMS = {f.name: f for f in (
    # один дубль на террасе: вопрос, пока чехол берут со стола; раскрывают его руки — створка распахнулась на вступлении бита:
    # «Two.»; пальцы тянутся к упаковке — и на столе отпускают её: закрыли, «Just in case.», точка на щелчок. 3D — переход
    Film("two", "ssstik.io_1796312864168.mp3", 44.870, 0.4920, (
        Shot("-6741131299191009673.MP4", -6.65, 2.848, masks=TERRACE_PICK + TERRACE_OPEN),
        Shot("IMG_2012.MOV", 3.5, 6.776, shut=8.00, masks=TABLE_SHUT),      # щелчок — на долю 6
        Shot("IMG_1438.MOV", 9, 0.30, "end", base=(1.42, 28.0, 150.0), over=1.5, glide=(-57.0, -158.0),
             hold=((0, 0), (0.6, -8), (1.0, -38), (1.4, -57), (1.8, -66), (2.2, -103))),
    ), 13.5, (("tr_slam", "cognac", 9),), (
        Line("How many condoms", -6.65, -1, size=86, enter="stay"),
        Line("for one date?", -5.65, -1, y=TOP + 95, size=86, steps=(-5.65, -5.15, -4.65)),
        Line("Two.", -0.25, 3.5, size=220),
        Line("Just in", 5, 9, size=100, ink="ink", leave="cut", steps=(5, 5.3)),
        Line("case.", 5.6, 9, x=451, size=100, ink="ink", leave="cut", dot=6),
    ), 9.7, post=("How many condoms for one date?", "#datenight", "One, two or optimistic? 👇")),
    # клуб: рука в кармане, чехол выходит на вступлении бита, открыт — двое; закрыли и отпустили — 3D-чехол пролетает стену и
    # тихо ложится на стол, где его и снимали
    Film("pocket", "ssstik.io_1796313147311.mp3", 4.975, 0.6205, (
        Shot("IMG_7021.MOV", -2.2, 0.73 + 19 / 30, shut=4.45, slow=(3.4633, 4.1967), masks=CLUB),     # щелчок — на долю 4
        Shot("sc_mx_drop_cognac", 4.5),
        Shot("IMG_1438.MOV", 9, 0.0, melt=5),
    ), 14.5, (), (
        Line("One pocket.", -2.2, 0.1, size=120, enter="stay"),
        Line("Two", 1.0, 4.0, size=208),
        Line("condoms.", 1.4, 4.0, y=TOP + 196, size=86),
        Line("Zero drama.", 8, 10.8, size=130, ink="ink", steps=(8, 8.5)),
    ), 10.8, hit=8, post=("One pocket, two condoms, zero drama.", "#edc", "Jeans or jacket? 👇")),
    # чёрный: чехол выходит из сумки — «black.», распахивается — и вокруг поднимаются ступени, как зал, а в списке гостей
    # двое; закрыли — вечеринка закрытая, точка ровно на щелчок
    Film("black", "ssstik.io_1795780819059.mp3", 5.455, 0.6785, (
        Shot("IMG_2007.MOV", -2, 0.843, masks=BAG_OUT),
        Shot("sc_mx_hall_black", 1.75),
        Shot("IMG_2007.MOV", 5.75, 8.58, shut=9.43, masks=BAG_SHUT),        # щелчок — на долю 7, с басом
        Shot("IMG_1384.MOV", 9, 0.30, "end", base=(1.36, -62.0, 180.0), over=1.5,
             hold=((0, -44), (0.5, -38), (1.0, 2), (1.5, 30), (2.0, 38), (2.5, 60), (3.05, 36))),
    ), 13.5, (("tr_doors", "black", 9),), (
        Line("Dress code:", -2, 3.35, size=120, ink="flip", enter="stay"),
        Line("black.", 1.75, 3.35, y=TOP + 130, size=120, ink="flip"),               # со склейкой: до неё это место закрывает рука
        Line("Guest list:", 3.4, 5.75, size=130, ink="ink", steps=(3.4, 3.65)),
        Line("just two.", 4, 5.75, y=TOP + 142, size=130, ink="ink", steps=(4, 4.3)),
        Line("Private", 5.95, 9, size=120, ink="flip", leave="cut"),
        Line("party.", 6.4, 9, y=TOP + 130, size=120, ink="flip", leave="cut", dot=7),
    ), 9.7, hit=3, color="black", post=("Dress code: black.", "#allblack", "All black or a bit of cognac? 👇")),
)}
# конец — как у роликов дня (EndFrame.tsx): логотип, кнопка «Link in bio» (владелец 24.12: «под конец CTA в последние секунды»)
# в стиле кнопок сайта, под ней адрес; px кадра 1080 × 1920 и секунды после логотипа
LOGO_W, LOGO_Y, CTA, CTA_GAP, CTA_H, CTA_PAD, CTA_SIZE, CTA_AFTER = 500, 285, "Link in bio", 36, 96, 54, 50, 0.3
SITE_GAP, SITE_SIZE, SITE_AFTER = 12, 44, 0.5
GLIDE = 0.6                                                        # с
INK, LIGHT = kinetic.INK, np.float32([255, 255, 255])


# ------------------------------------------------------------------ время
def frame_of(m: Film, beat: float) -> int:
    return round((beat - m.shots[0].beat) * m.beat * FPS)


def beat_of(m: Film, f: int) -> float:
    return f / FPS / m.beat + m.shots[0].beat


def total(m: Film) -> int:
    return frame_of(m, m.end)


def scene(s: Shot) -> str:
    return s.src.rsplit("_", 1)[0]


def _of(shot: str):
    """Модуль, где описана 3D-сцена."""
    return hero if shot in hero.SHOTS else mo


def accent(s: Shot) -> float:
    """Секунда клипа 3D-сцены, которая стоит на доле Film.hit."""
    return s.at or _of(scene(s)).SCENES[scene(s)]["accent"]


def _slow(s: Shot) -> tuple[int, int]:
    return tuple(round((v - s.at) * FPS) for v in s.slow) if s.slow else (0, 0)


def shown(s: Shot, n: int) -> list[float]:
    """Какой кадр куска стоит в каждом кадре плана: обычно подряд, а в окне slow — вдвое медленнее (7, 7.5, 8, …)."""
    a, b = _slow(s)
    return [float(j) if j <= a or a == b else a + (j - a) / 2 if j <= 2 * b - a else float(j - (b - a)) for j in range(n)]


def moment(s: Shot, src: float) -> float:
    """Секунда исходника → секунды от начала плана."""
    (a, b), j = _slow(s), (src - s.at) * FPS
    return (j if j <= a or a == b else a + 2 * (j - a) if j <= b else j + b - a) / FPS


def timing(m: Film) -> list[dict]:
    """Планы по кадрам: from, n — место в ролике; src — секунда исходника в первом кадре, take — сколько его кадров нужно. Главный
    удар 3D-сцены — на его доле (с точностью до кадра: клип длиннее плана не бывает)."""
    out = []
    for k, s in enumerate(m.shots):
        a, b = frame_of(m, s.beat), frame_of(m, m.shots[k + 1].beat) if k + 1 < len(m.shots) else total(m)
        src, take = s.at, int(math.ceil(shown(s, b - a)[-1])) + 1
        if s.three_d:
            skip = round(accent(s) * FPS - (frame_of(m, m.hit) - a))
            src = min(max(skip, 0), _of(scene(s)).SHOTS[scene(s)][1] - (b - a)) / FPS
        out.append({"shot": s, "from": a, "n": b - a, "src": src, "take": take})
    return out


def sweeps(m: Film) -> list[dict]:
    return [{"kind": k, "color": c, "at": frame_of(m, b), "pre": tr.CUT[k] - 1, "dur": tr.SHOTS[k][1], "full": True}
            for k, c, b in m.sweeps]


# ------------------------------------------------------------------ камера: (масштаб, сдвиг x, y в px кадра 1080 × 1920)
def _smooth(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def camera(s: Shot, t: float, d: float) -> tuple[float, float, float]:
    """t — секунды после склейки, d — длина плана. На стыках с 3D кадр — как снят: там сходятся позы чехла."""
    k, x, y = s.base
    k *= {"drift": 1 + 0.035 * t / d}.get(s.move, 1.0)
    k -= 0.05 * _smooth(t / d) if s.move == "end" else 0.0         # конец чуть отъезжает
    g = 1 - _smooth(t / GLIDE)
    if s.hold:
        x += float(np.interp(np.linspace(t - 0.2, t + 0.2, 9), *zip(*s.hold)).mean())
    return k, x + s.glide[0] * g, y + s.glide[1] * g


def _place(img: np.ndarray, cam: tuple, size: tuple) -> np.ndarray:
    """Кадр исходника (или маска) → кадр ролика."""
    ww, hh = size
    s, x, y = cam
    z = s * ww / img.shape[1]
    if (img.shape[1], img.shape[0]) == size and cam == (1.0, 0.0, 0.0):
        return img
    M = np.float32([[z, 0, ww / 2 + x * hh / H - z * img.shape[1] / 2], [0, z, hh / 2 + y * hh / H - z * img.shape[0] / 2]])
    return cv2.warpAffine(img, M, (ww, hh), flags=cv2.INTER_CUBIC if z > 0.9 and img.ndim == 3 else cv2.INTER_LINEAR if z > 0.6 else cv2.INTER_AREA,
                          borderMode=cv2.BORDER_REPLICATE)


# ------------------------------------------------------------------ конец: логотип и сайт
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


def pill(w: int, h: int) -> np.ndarray:
    """Кнопка сайта: прямоугольник с круглыми концами, маска 0–1 с гладким краем."""
    z = 4
    m, r = np.zeros((h * z, w * z), np.uint8), h * z // 2
    cv2.rectangle(m, (r, 0), (w * z - r, h * z), 255, -1)
    for x in (r, w * z - r - 1):
        cv2.circle(m, (x, r), r, 255, -1)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def card(img: np.ndarray, m: Film, f: int) -> None:
    """Логотип, кнопка «Link in bio» и сайт — только проявляются (владелец 19.12: без наезда на логотип)."""
    k, t = img.shape[0] / H, (beat_of(m, f) - m.logo) * m.beat
    if t < 0:
        return
    key, h = ("logo", round(LOGO_W * k)), round(CTA_H * k)
    label = _mask(CTA, round(CTA_SIZE * k), 0.0)
    wide = label.shape[1] + 2 * round(CTA_PAD * k)
    for name, make in ((key, lambda: fc.logo_mask(key[1])), (("pill", wide, h), lambda: pill(wide, h))):
        if name not in _M:
            _M[name] = make()
    logo, button, site = _M[key], _M["pill", wide, h], _mask("plaire.eu", round(SITE_SIZE * k), 0.03)
    mid = lambda a: round((img.shape[1] - a.shape[1]) / 2)                                  # noqa: E731
    y = round(LOGO_Y * k)
    _over(img, logo, mid(logo), y, INK, fc.ease(t / 0.5))
    y += logo.shape[0] + round(CTA_GAP * k)
    on = fc.ease((t - CTA_AFTER) / 0.45)
    _over(img, button, mid(button), y, INK, on)
    rows = np.flatnonzero(_mask("L", round(CTA_SIZE * k), 0.0).max(1) > 0.3)                  # по середине прописной буквы
    _over(img, label, mid(label), y + round((h - rows[0] - rows[-1]) / 2), LIGHT, on)
    _over(img, site, mid(site), y + h + round(SITE_GAP * k), INK, fc.ease((t - SITE_AFTER) / 0.45))


# ------------------------------------------------------------------ сборка
def _raw(path: Path, pix: str, skip: int = 0, n: int | None = None, alpha: bool = False):
    """Кадры видео: rgb24 или rgba, как есть (размер — из файла); skip — сколько первых пропустить."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, c = int(p[0]), int(p[1]), len(pix.replace("24", ""))
    cmd = ["ffmpeg", "-nostdin", "-v", "error"] + (["-c:v", "libvpx-vp9"] if alpha else []) + ["-i", str(path)]
    cmd += ["-vf", f"trim=start_frame={skip},setpts=PTS-STARTPTS"] if skip > 0 else []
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


def mask_file(work: Path, k: int, s: Shot, what: str) -> Path:
    return work / f"{s.src}_v3_matte.mkv" if s.three_d else work / f"mask_{k}_{what}.mkv"


def sweep_file(work: Path, x: dict) -> Path:
    return work / f"{x['kind']}_{x['color']}_v3.webm"


def things(s: Shot) -> list[str]:
    """Предметы, у которых есть маска: чехол 3D-сцены или всё, что размечено в дубле."""
    return ["case"] if s.three_d else list(dict.fromkeys(x[0] for x in s.masks))


def takes(path: Path, c: dict):
    """Кадры плана по порядку. Замедленные — с дорисованным средним кадром (RIFE; без него — смесь соседних)."""
    s: Shot = c["shot"]
    if not s.slow:
        yield from _raw(path, "rgb24", round(c["src"] * FPS) if s.three_d else 0, c["n"])
        return
    from render import slowmo
    (a, b), got = _slow(s), [x.copy() for x in _raw(path, "rgb24", 0, c["take"])]
    part = got[a:b + 1]
    if slowmo.rife_ready():
        mid = [x[:, :, ::-1] for x in slowmo.mid_frames([x[:, :, ::-1] for x in part])]
    else:
        print("  замедление: RIFE нет — соседние кадры смешаны", flush=True)
        mid = [cv2.addWeighted(x, 0.5, y, 0.5, 0) for x, y in zip(part, part[1:])]
    for i in shown(s, c["n"]):
        yield got[int(i)] if i == int(i) else mid[int(i) - a]


class Stage:
    """Что надписи знают о кадре: маски предметов перед ними и где чехол."""

    def __init__(self, m: Film, work: Path, size: tuple):
        self.m, self.size, self.plan, self.mask = m, size, timing(m), {}
        for k, c in enumerate(self.plan):
            s, first = c["shot"], round(c["src"] * FPS) if c["shot"].three_d else 0
            got = {g: mask_file(work, k, s, g) for g in things(s)}
            self.mask[k] = {g: matte.read(p)[first:] for g, p in got.items() if p.exists()}
            if set(got) - set(self.mask[k]):
                print(f"  план {k} ({s.src}): нет масок {sorted(set(got) - set(self.mask[k]))} — надписи поверх", flush=True)

    def _look(self, k: int, j: int, what) -> np.ndarray | None:
        """Маска предметов плана k в его кадре j (кадр исходника, 0 … 255)."""
        i = shown(self.plan[k]["shot"], j + 1)[-1]
        every = [v for g, v in self.mask[k].items() if what(g)]
        if not every:
            return None
        got = [np.maximum.reduce([v[min(q, len(v) - 1)] for v in every]) for q in {int(i), int(math.ceil(i))}]
        return got[0] if len(got) == 1 else cv2.addWeighted(got[0], 0.5, got[1], 0.5, 0)

    def _placed(self, f: int, what) -> np.ndarray | None:
        k = max(i for i, c in enumerate(self.plan) if c["from"] <= f)
        c = self.plan[k]
        x = self._look(k, f - c["from"], what)
        return None if x is None else _place(x, camera(c["shot"], (f - c["from"]) / FPS, c["n"] / FPS), self.size).astype(np.float32) / 255

    def front(self, f: int) -> np.ndarray | None:
        return self._placed(f, lambda g: g != "dark")

    def dark(self, f: int) -> np.ndarray | None:
        return self._placed(f, lambda g: g == "dark")


def tones(m: Film, work: Path, stage: Stage) -> tuple[dict, dict]:
    """Тон 3D-чехла — по настоящему в соседних планах (leather): {номер плана: (сдвиг кожи, фольга)}, {кадр склейки перехода:
    сдвиги от плана до склейки к плану после}. Сцену ведём к плану после неё: на этой склейке поза та же и чехлы сравнивают в упор."""
    t = timing(m)
    src = [None if c["shot"].three_d else c["shot"].src for c in t]

    def shift(k: int, c: dict) -> tuple[leather.Shift | None, leather.Foil | None]:
        after, mask = [n for n in src[k + 1:k + 2] if n], stage.mask[k].get("case")
        want = leather.near(after, m.color)
        got = [x.copy() for x in _raw(take_file(work, k, c["shot"]), "rgb24", round(c["src"] * FPS), c["n"])][::8]
        if mask is not None:                                       # с маской меряем и меняем только сам чехол
            got = [np.dstack([x, cv2.resize(v, (x.shape[1], x.shape[0]))]) for x, v in zip(got, mask[::8])]
        skin = None if want is None or (mask is None and m.color == "black") else \
            leather.by(leather.own(got, m.color), want, m.color, leather.SCENE)
        return skin, leather.foil(got, after, m.color) if mask is not None and scene(c["shot"]) in hero.OPENING else None
    shots = {k: shift(k, c) for k, c in enumerate(t) if c["shot"].three_d}
    turns = {}
    for x in sweeps(m):
        k = next(i for i, c in enumerate(t) if c["from"] == x["at"])
        turns[x["at"]] = leather.turn(list(_raw(sweep_file(work, x), "rgba", alpha=True))[::8], src[k - 1], src[k])
    return shots, turns


def play(m: Film) -> list:
    """Все надписи ролика по кадрам."""
    return [kinetic.play(ln, lambda b: frame_of(m, b) / FPS, total(m)) for ln in m.text]


def frames(m: Film, work: Path, size: tuple = (W, H)):
    """Готовые кадры ролика по порядку (float RGB)."""
    ww, hh = size
    sw, stage = sweeps(m), Stage(m, work, size)
    tone, tone_sw = tones(m, work, stage)
    words, last = play(m), None
    over = [(x["at"] - x["pre"], x, _raw(sweep_file(work, x), "rgba", alpha=True)) for x in sw]
    slams = [x["at"] for x in sw if x["kind"] == "tr_slam"]
    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        for j, im in enumerate(takes(take_file(work, k, s), c)):
            f = c["from"] + j
            cam = camera(s, j / FPS, c["n"] / FPS)
            hit = next((f - a for a in slams if 0 <= f - a < 7), None)
            if hit is not None:                                    # чехол шлёпнулся на кадр — план вздрагивает
                cam = (cam[0] * (1 + 0.10 * (1 - fc.ease(hit / 7))), cam[1], cam[2])
            im = _place(im, cam, size)
            img = (leather.paint(im, tone[k][0], mask=stage.front(f), shine=tone[k][1]) if s.three_d and any(tone[k]) else im).astype(np.float32)
            if j < s.melt:
                img = last + (img - last) * _smooth((j + 1) / (s.melt + 1))
            clean = img.copy() if j == c["n"] - 1 else None
            if any(p.on(f) for p in words):
                kinetic.paint(img, words, f, stage.front(f), stage.dark(f), "ink" if s.three_d else "white", not s.three_d)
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
        last = clean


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
    from planner import tr3d
    out = []
    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        if s.three_d:
            shot, dur, name = scene(s), c["n"] / FPS, f"scene_film_{k}.wav"
            physics.write(ss.track(shot, c["src"], dur), sfx / name)
            out.append({"t": c["from"] / FPS, "kind": ss.KIND, "gain_db": ss.GAIN.get(shot, -8.0), "force": True, "file": name, "len": dur,
                        "accent": round(accent(s) - c["src"], 3) if s.at else ss.main_hit(shot, c["src"], dur), "over": ss.OVER.get(shot, ss.OVER_ALL)})
    for x in sweeps(m):
        tr3d.sfx(out, x, FPS)
    ss.sweeps(out, sweeps(m), FPS, sfx, tag="film", log=lambda t: None)
    for c in timing(m):
        if c["shot"].shut is not None:
            out.append({"t": round(c["from"] / FPS + moment(c["shot"], c["shot"].shut), 3), "kind": "magnet", "gain_db": live_click.GAIN, "force": True,
                        "live": True, "shut": True})
    return sorted(out, key=lambda c: c["t"])


LIFT = (6.0, 9.0)                                                  # дБ: насколько вступление тише бита и насколько его можно поднять


def lift(m: Film, music: Path, out: Path) -> tuple[Path, float]:
    """Трек с начала ролика, где тихое вступление поднято. Хук звучал на 10–18 дБ тише бита — в ленте первые секунды казались
    немыми (владелец 15.12: «Не было музыки»). Усиление одно на всё вступление и спадает за миг до удара: громкость по ходу не
    гуляет («музыка волнами», 04.12), а вступление бита остаётся ударом. → (файл, на сколько дБ поднято)"""
    from audio import music as ms, physics
    x = physics.load(music)[round((m.drop + m.shots[0].beat * m.beat) * physics.SR):]
    k = round(-m.shots[0].beat * m.beat * physics.SR)
    quiet, loud = physics.lufs(x[:k]), physics.lufs(x[k:k + 6 * physics.SR])
    up = min(max(loud - LIFT[0] - quiet, 0.0), LIFT[1])
    if up >= 0.5:
        n = round(0.12 * physics.SR)
        g = np.ones(len(x))
        g[:k - n] = 10 ** (up / 20)
        g[k - n:k] = 1 + (10 ** (up / 20) - 1) * (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n)))
        x = x * g[:, None]
    ms._write_f32(x[:round((total(m) / FPS + 1) * physics.SR)], out)
    return out, up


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
    tune, up = lift(m, music, out.with_name("music_lift.wav"))
    print(f"  вступление музыки: +{up:.1f} дБ", flush=True)
    r = ms.render(ms.Track(file=music.name, title="", bpm=60 / m.beat, start_s=0.0), tune, got, sfx, long, out)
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
            if scene(s) in hero.SHOTS:                             # маска чехла: слова встают за ним
                drive.download(f"{dcfg['state']}/3d_library", f"{s.src}_v3_matte.mkv", mask_file(work, k, s, "case"))
            continue
        src, probe = bring(s.src)
        tm = media.TONEMAP[cfg["render"]["hdr_tonemap"]] + "," if probe.get("hdr") else ""
        big = min(s.over, max(1.0, min(int(probe.get("width") or W), int(probe.get("height") or W)) / W))
        w, h = 2 * round(W * big / 2), 2 * round(H * big / 2)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{c['src']:.4f}", "-i", str(src), "-vf",
                        f"fps={FPS},{tm}scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}", "-frames:v", str(c["take"]),
                        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "8", "-pix_fmt", "yuv420p", str(take_file(work, k, s))], check=True)
        print(f"{s.src}: {c['src']:.2f} с, {c['take']} кадров, {w}×{h}", flush=True)
    if rc.get("file"):                                             # настоящий щелчок магнита — из съёмки владельца
        live_click.build(bring(rc["file"])[0], float(rc["at"]), work / "sfx" / live_click.NAME)
    for x in sweeps(m):
        drive.download(f"{dcfg['state']}/3d_library", sweep_file(work, x).name, sweep_file(work, x))
    drive.download(dcfg["music"], m.track, work / "music.mp3")


def cut_masks(m: Film, work: Path, step: int = 1, store=None) -> None:
    """Маски предметов всех планов → work/mask_*.mkv. store — (модуль Диска, папка): готовые берём оттуда, новые кладём туда."""
    have = {f["Name"] for f in store[0].list_files(store[1], missing_ok=True)} if store else set()
    for k, c in enumerate(timing(m)):
        s: Shot = c["shot"]
        out = {g: mask_file(work, k, s, g) for g in things(s)}
        if s.three_d or not out or all(p.exists() for p in out.values()):
            continue
        key = matte.key(s.src, c["src"], c["take"], (W, H), s.masks, step)
        if all(f"{key}_{g}.mkv" in have for g in out):
            for g, p in out.items():
                store[0].download(store[1], f"{key}_{g}.mkv", p)
            print(f"{s.src}: маски с Диска", flush=True)
            continue
        got = [cv2.resize(x, (W, H), interpolation=cv2.INTER_AREA) if x.shape[1] > W else x.copy()
               for x in _raw(take_file(work, k, s), "rgb24", 0, c["take"])]
        asks = tuple((g, round((sec - s.at) * FPS), xy) for g, sec, xy in s.masks)
        for g, v in matte.cut(got, asks, step, log=lambda t, s=s: print(f"{s.src}: {t}", flush=True)).items():
            matte.write(out[g], v)
            if store:
                store[0].upload(out[g], f"{store[1]}/{key}_{g}.mkv")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", choices=sorted(FILMS), required=True)
    ap.add_argument("--fetch", action="store_true", help="только принести исходники в папку --work")
    ap.add_argument("--masks", action="store_true", help="только маски рук, чехла и сумки: SAM 2.1; готовые — с Диска")
    ap.add_argument("--local", action="store_true", help="маски — без Диска, каждый второй кадр (черновик)")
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
    if a.masks:
        from analyze import drive
        state = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["drive"]["state"]
        cut_masks(m, a.work, 2 if a.local else 1, None if a.local else (drive, f"{state}/mattes"))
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
