"""Надпись за чехлом: руки и чехол проходят поверх букв (владелец 22.12: «чтобы он мог быть и сзади чехла»).

Раскрытая створка закрывает вопрос, который зритель уже прочёл; сам он при этом стоит на месте. Для этого поверх надписи
идёт тот же план, но только руки и чехол: свои пиксели клипа и прозрачность (ClipLayer → MatteLayer).

Что вырезать, посчитано заранее. SAM 2.1 на лёгкой копии дубля (render3d/matte) просмотрен глазами; маски и копии лежат
на Диске: _autoedit_state/mattes/<дубль>_<начало>.mkv и .mp4 — в репозитории кадров нет. Утром остаётся перенести маску
на кадры клипа: у копии другая фаза кадров, у клипа бывают стабилизация и кроп. Берём ближайший кадр копии, сдвиг каждой
точки даёт оптический поток, край уточняется по самому кадру.

`qc/mattes.json` — какие секунды дублей вырезаны (`pieces`: имя файла, начало, кадров) и где кончается сверху то, что
закрывает надпись (`top`: каждые 0,1 с — верх рук и чехла в тысячных высоты кадра, 18 столбцов по 60 px). По нему
planner/story ещё вечером знает, успеют ли прочитать надпись до того, как её закроет створка.
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from functools import lru_cache
from pathlib import Path

from qc import seen

FILE = Path(__file__).resolve().parents[1] / "qc" / "mattes.json"
FOLDER = "mattes"                                        # папка на Диске рядом с остальной памятью (_autoedit_state)
FPS, STEP = 30, 0.1                                      # кадров в секунду у копии; шаг таблицы top, с
COLS, W, H, SW, SH = 18, 1080, 1920, 540, 960
HIDE = 0.10                                              # пока надпись читают, от слова закрыто не больше этой доли
EARLY_S, OPEN = 0.35, 0.01                               # пальцы ещё сходят со слов: столько надпись стоит поверх них
PUSH = 1.04                                              # наезд камеры за план (script_video.PUSH_END)
EDGE_S = 0.034                                           # маска может кончиться на кадр раньше куска
FIT = 0.30                                               # копия и клип расходятся сильнее (доля контраста) — кадр не тот
BLINK, BLINK_LOW = 0.004, 0.4                            # маска потеряла на один кадр больше этой доли кадра — мигает;
#                                                          смотрим там, где стоят надписи: выше этой доли высоты
PX, LINE, LINE_TOP, LINE_LOW = 92, 104, 14, 90           # буквы L1, строка и буквы в ней, px (MotionText: 92/104)


@lru_cache(maxsize=1)
def takes() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ------------------------------------------------------------------ где на экране руки и чехол
def _raw(name: str, *ts: float) -> tuple:
    """Вырезано по исходнику, а у дубля с замедлением (qc/seen: slow) время своё: → (исходник, секунды в нём)."""
    return (seen.base(name), *(seen.as_source(name, t) for t in ts)) if seen.slowed(name) else (name, *ts)


def ready(name: str, a: float, b: float) -> bool:
    """Весь кусок [a, b] исходника вырезан (стыки кусков — внахлёст)."""
    name, a, b = _raw(name, a, b)
    at = a
    for _, t0, n in sorted((takes().get(name) or {}).get("pieces") or [], key=lambda p: p[1]):
        if t0 - EDGE_S <= at <= t0 + n / FPS + EDGE_S:
            at = max(at, t0 + n / FPS)
    return at >= b - EDGE_S and at > a


def files(name: str, a: float, b: float) -> list[str]:
    """Файлы масок, которые понадобятся куску [a, b] дубля (make): их качают заранее, все вместе."""
    name, a, b = _raw(name, a, b)
    return [f"{stem}{ext}" for stem, at, n in (takes().get(name) or {}).get("pieces") or []
            if at <= b + 0.05 and at + n / FPS >= a - 0.05 for ext in (".mp4", ".mkv")]


def top(name: str, t: float) -> list[float] | None:
    """Верх рук и чехла по столбцам кадра, доли высоты (1 — столбец пуст), в момент t исходника; None — не вырезано."""
    name, t = _raw(name, t)
    d = takes().get(name) or {}
    rows, k = d.get("top") or [], round((t - float(d.get("from") or 0.0)) / STEP)
    row = rows[k] if 0 <= k < len(rows) else None
    return [int(row[3 * i:3 * i + 3]) / 999 for i in range(COLS)] if row else None


@lru_cache(maxsize=4096)
def words(text: str, at: int, px: int | None = None) -> tuple[tuple[str, float, float, float, float], ...]:
    """Слова надписи L1 с верхом at на экране: (слово, x0, y0, x1, y1), px. px — размер букв, если он не обычный."""
    from agents.beats import screen_rows
    z = (px or PX) / PX
    return tuple((w, 120 + x, at + (k * LINE + LINE_TOP) * z, 120 + x + wd, at + (k * LINE + LINE_LOW) * z)
                 for k, row in enumerate(screen_rows(text, "L1", px)) for w, x, wd in row)


def hidden(name: str, t: float, boxes: list, k: float = 1.0, off: float = 0.0) -> list[float] | None:
    """Какая доля каждого слова под руками и чехлом в момент t: план показан в k раз крупнее (от центра) и ниже на off."""
    edge = top(name, t)
    if edge is None:
        return None
    out = []
    for _, x0, y0, x1, y1 in boxes:
        fx0, fx1 = (540 + (x - 540) / k for x in (x0, x1))
        fy0, fy1 = (960 + (y - 960 - off) / k for y in (y0, y1))
        got = 0.0
        for c in range(max(0, int(fx0 * COLS / W) - 1), min(COLS, int(fx1 * COLS / W) + 2)):     # только столбцы под словом
            w = min(fx1, (c + 1) * W / COLS) - max(fx0, c * W / COLS)
            if w > 0:
                got += w * min(1.0, max(0.0, (fy1 - edge[c] * H) / (fy1 - fy0)))
        out.append(got / max(1.0, fx1 - fx0))
    return out


def covered(name: str, a: float, b: float, text: str, at: int, k: float = 1.0, off: float = 0.0, px: int | None = None) -> float | None:
    """Самое закрытое слово надписи за [a, b] исходника, доля; None — где-то не вырезано."""
    boxes, worst = words(text, at, px), 0.0
    if not boxes:
        return 0.0
    for i in range(max(1, math.ceil((b - a) / STEP - 1e-6)) + 1):
        for push in (1.0, PUSH):                         # наезд к концу плана поднимает чехол к надписи
            h = hidden(name, min(b, a + i * STEP), boxes, k * push, off)
            if h is None:
                return None
            worst = max(worst, max(h))
    return round(worst, 3)


def since(name: str, a: float, b: float, text: str, at: int, k: float = 1.0, off: float = 0.0, lim: float = HIDE,
          px: int | None = None) -> float | None:
    """Через сколько секунд после a надпись может стоять за руками и чехлом. 0 — сразу; первые мгновения пальцы бывают
    на словах — до их ухода надпись поверх них (ролик 23.12: в первом кадре рука закрыла начало слова). None — нельзя:
    руки не уходят или потом закрывают слово, пока его читают."""
    boxes = words(text, at, px)
    for i in range(round(EARLY_S / STEP) + 1):
        h = [hidden(name, a + i * STEP, boxes, k * push, off) for push in (1.0, PUSH)] if boxes else [[0.0]]
        if None in h:
            return None
        if max(map(max, h)) <= OPEN:
            late = covered(name, a + i * STEP, max(b, a + i * STEP), text, at, k, off, px)
            return round(i * STEP, 3) if late is not None and late <= lim else None
    return None


# ------------------------------------------------------------------ маска клипа
def profile(m) -> list[str]:
    """Маски n × h × w (0–255) → строки таблицы top через каждые STEP секунд."""
    import numpy as np
    out, each = [], round(STEP * FPS)
    for f in range(0, len(m), each):
        on = m[f] > 127
        edge = np.where(on.any(0), on.argmax(0), on.shape[0]) / on.shape[0]
        out.append("".join(f"{round(float(x.mean()) * 999):03d}" for x in np.array_split(edge, COLS)))
    return out


def solid(m):
    """Маски без дыр: щели между пальцами и чехлом, фольга, которую модель сочла фоном, — это тоже передний план."""
    import cv2
    import numpy as np
    out, disk = m.copy(), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    for i, one in enumerate(m):
        on = np.pad((one > 127).astype(np.uint8), 12)
        shut = cv2.morphologyEx(on, cv2.MORPH_CLOSE, disk)[12:-12, 12:-12]
        n, lab, st, _ = cv2.connectedComponentsWithStats((1 - shut).astype(np.uint8), connectivity=4)
        h, w = shut.shape
        for c in range(1, n):
            x, y, cw, ch, area = st[c]
            if area < 0.04 * h * w and x > 0 and y > 0 and x + cw < w and y + ch < h:
                shut[lab == c] = 1
        out[i] = np.maximum(one, cv2.GaussianBlur(shut * 255, (0, 0), 0.8) * (shut > 0))
    out[out < 10], out[out > 245] = 0, 255
    return out


def _gray(im):
    """Кадр 540×960 → серый с выровненным контрастом: у копии и клипа тон разный."""
    import cv2
    import numpy as np
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1.0).astype(np.float32)
    return np.clip(128 + 50 * (g - g.mean()) / max(4.0, float(g.std())), 0, 255).astype(np.uint8)


def carry(frames: list, times: list[float], light: list) -> tuple[list, list[float]]:
    """Маски копии → на кадры клипа. frames — кадры 540×960 (BGR), times — их секунды в исходнике; light — куски копии:
    (начало, кадры, маски). → (маски 0–255 каждого кадра, несовпадение кадров 0…1)."""
    import cv2
    import numpy as np
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
    memo, out, off = {}, [], []

    def gray(p, k):
        if (p, k) not in memo:
            memo[p, k] = _gray(light[p][1][k])
        return memo[p, k]

    tiny = lambda g: cv2.resize(g, (135, 240), interpolation=cv2.INTER_AREA).astype(np.int16)      # noqa: E731
    for im, t in zip(frames, times):
        g = _gray(im)
        near = [(p, k) for p, (t0, fr, _) in enumerate(light) for k in {round((t - t0) * FPS) + d for d in (-1, 0, 1)}
                if 0 <= k < len(fr)]
        if not near:
            raise RuntimeError(f"{t:.2f} с не вырезана")
        small = tiny(g)
        p, k = min(near, key=lambda q: float(np.abs(tiny(gray(*q)) - small).mean()))
        flow = dis.calc(g, gray(p, k), None)
        mx, my = xx + flow[..., 0], yy + flow[..., 1]
        m = cv2.remap(light[p][2][k], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        back = cv2.remap(gray(p, k), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        rim = cv2.dilate(((m > 12) & (m < 243)).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        diff = np.abs(back.astype(np.float32) - g) / 50
        out.append(m)
        off.append(float(diff[rim].mean()) if rim.any() else 0.0)
    return out, off


def blink(masks: list, frames: list) -> float:
    """Сколько кадра маска теряет на одно мгновение: было кадром раньше, есть кадром позже (соседи перенесены движением),
    а сейчас пусто — худший кадр, доля площади. Край отстал от быстрой створки, и буквы на 1/30 с ложатся поверх чехла
    (превью на 31.12: маски тогда считали через кадр). Щель между пальцами внизу кадра надписи не касается."""
    import cv2
    import numpy as np
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
    g, worst = [_gray(f) for f in frames], 0.0
    for i in range(1, len(masks) - 1):
        gone = masks[i] <= 127
        gone[round(BLINK_LOW * SH):] = False
        for j in (i - 1, i + 1):
            flow = dis.calc(g[i], g[j], None)
            gone &= cv2.remap(masks[j], xx + flow[..., 0], yy + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) > 127
        worst = max(worst, float(cv2.erode(gone.astype(np.uint8), np.ones((5, 5), np.uint8)).sum()) / (SW * SH))
    return round(worst, 4)


def alpha(m, frame):
    """Маска 540×960 → прозрачность 1080×1920 (0…1) с краем по самому кадру: резкий край резкий, смазанный — мягкий."""
    import cv2
    import numpy as np
    from render.matte import _guided
    a = np.clip(cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255, 0, 1)
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    q = np.clip((_guided(g, a, r=7, eps=5e-4) - 0.12) / 0.76, 0, 1)
    rim = cv2.dilate(((a > 0.03) & (a < 0.97)).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    return cv2.GaussianBlur(np.where(rim, q, a), (0, 0), 0.7)


def read_light(path: Path) -> list:
    import cv2
    cap, out = cv2.VideoCapture(str(path)), []
    while True:
        ok, im = cap.read()
        if not ok:
            return out
        out.append(im if im.shape[:2] == (SH, SW) else cv2.resize(im, (SW, SH), interpolation=cv2.INTER_AREA))


def read_mask(path: Path, ff: str = "ffmpeg"):
    import numpy as np
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True, timeout=300)
    n = len(r.stdout) // (SW * SH)
    if r.returncode or not n:
        raise RuntimeError(f"маска {path.name} не читается")
    return np.frombuffer(r.stdout[:n * SW * SH], np.uint8).reshape(n, SH, SW)


def make3d(clip: Path, out: Path, mask: Path, first: int, fps: int, ff: str = "ffmpeg") -> dict:
    """Клип 3D-сцены (с кадра first) → out: только чехол, с прозрачностью. mask — маска чехла всей сцены, снятая вместе с
    кадрами (render3d/library_plan): кадр в кадр, подгонять нечего."""
    import cv2
    import numpy as np
    from render import matte
    from render3d.matte import read
    t0 = time.time()
    n, m = len(matte._frames(clip, ff)[1]), read(mask)
    at = [min(len(m) - 1, first + i) for i in range(n)]
    matte.encode(clip, [np.clip(cv2.resize(m[i], (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255, 0, 1) for i in at],
                 out, fps, ff)
    return {"ok": True, "why": None, "frames": n, "fit": 0.0, "time_s": round(time.time() - t0, 1)}


def make(clip: Path, out: Path, name: str, start: float, fps: int, fetch, slow: float = 1.0,
         ff: str = "ffmpeg") -> dict:
    """Клип плана (кусок дубля name с секунды start) → out: только руки и чехол, с прозрачностью. fetch(файл) → путь к
    файлу из папки mattes. → {"ok", "why", "frames", "fit": несовпадение, "time_s"}."""
    from render import matte
    t0 = time.time()
    full, small = matte._frames(clip, ff)
    (name, *times) = _raw(name, *(start + i / fps * slow for i in range(len(full))))
    end = max(p[1] + (p[2] - 1) / FPS for p in takes()[name]["pieces"])
    times = [min(t, end) for t in times]                 # у клипа бывают лишние кадры в хвосте
    light = []
    for stem, at, n in takes()[name]["pieces"]:
        if at <= times[-1] + 0.05 and at + n / FPS >= times[0] - 0.05:
            light.append((at, read_light(fetch(f"{stem}.mp4")), read_mask(fetch(f"{stem}.mkv"), ff)))
    masks, off = carry(small, times, light)
    bad = sorted(off)[int(0.9 * (len(off) - 1))]
    gone = blink(masks, small)
    res = {"ok": bad <= FIT and gone <= BLINK, "frames": len(full), "fit": round(bad, 3), "blink": gone}
    if not res["ok"]:
        return {**res, "why": f"кадры клипа не похожи на вырезанные ({bad:.2f})" if bad > FIT else
                f"край отстаёт от чехла на отдельных кадрах ({gone:.1%} кадра)", "time_s": round(time.time() - t0, 1)}
    matte.encode(clip, [alpha(m, f) for m, f in zip(masks, full)], out, fps, ff)
    return {**res, "why": None, "time_s": round(time.time() - t0, 1)}
