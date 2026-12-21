"""Стиль монтажа в цифрах (бриф 20.12, часть A): один ролик → числа. Только FFmpeg, numpy и OpenCV, без Claude.

Замер одинаков для чужого ролика из Reference и для нашего рендера. Чужие ролики — только для анализа: ни кадр,
ни звук, ни текст из них не попадают в наш рендер (кадры живут в памяти во время замера, файл удаляют после разбора).

    python -m analyze.style_metrics ролик.mp4 [ещё.mp4 …]      # замер в JSON

Что меряем (`measure`):
- `duration_s`; `cuts`, `avg_shot_s`, `cuts_per_10s`, `first_cut_s` — склейки по FFmpeg `scdet` (оценка разницы
  соседних кадров на полном fps; склейка — локальный максимум выше порога, не ближе 0.25 с к другой);
- `motion_first_2s`, `motion_avg` — оптический поток Farneback на 160 px по ширине, 10 кадров/с, в % ширины кадра
  за секунду (пары кадров через склейку не считаются);
- `zooms` (и `zooms_per_10s`) — отрезки ≥ 0.4 с с устойчивым масштабированием кадра (радиальная часть потока);
- `text_frames_ratio`, `text_changes` (и `text_changes_per_10s`) — крупный текст: плотные строки резких краёв в
  горизонтальных полосах (без OCR); смена — новое устойчивое (≥ 0.4 с) состояние текста;
- `loudness_lufs`, `onsets_per_s` — FFmpeg `ebur128` и пики огибающей звука; звука нет — `None`;
- `brightness`, `saturation` — медианы по кадрам (0…1).
Время: ~9 с на ролик 60 с 1080×1920 (один проход декодера на видео и два коротких на звук); у длинного ролика
меряются первые 2 минуты (`MAX_S`).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

# порог склейки scdet (0–100): подобран на наших роликах, где склейки известны из плана (agents.style_profile
# calibrate); config.json style.scd_threshold главнее
SCD_THRESHOLD = 12.0
SCD_FLOOR = 6.0              # ниже этого пик — не склейка, как бы тихо ни было вокруг (калибровка 20.12)
SCD_RATIO = 4.0              # пик между FLOOR и THRESHOLD — склейка, если в столько раз выше фона вокруг
MIN_CUT_GAP_S = 0.25
MAX_S = 120.0                # длинный чужой ролик меряем по первым 2 минутам (стиль виден, время замера ограничено)
FLOW_FPS = 10
FLOW_W = 160
TEXT_W = 270
ZOOM_MIN = 0.0015            # масштаб за 0.1 с (≈ 1.5 % в секунду): слабее — не зум
ZOOM_EXPLAINED = 0.3         # доля потока, которую объясняет масштабирование (иначе это движение предмета)
ZOOM_MIN_RUN = 4             # пар кадров подряд (0.4 с)
TEXT_STABLE = 4              # кадров (0.4 с) — текст считается новой надписью, если держится столько
TEXT_EDGE = 60               # перепад яркости, который считается краем буквы (0–255)


def _probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,"
                        "avg_frame_rate:stream_tags=rotate:stream_side_data=rotation", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe: {r.stderr.strip()[-300:]}")
    d = json.loads(r.stdout or "{}")
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video"]
    if not vs:
        raise RuntimeError("в файле нет видео")
    num, _, den = (vs[0].get("avg_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    sw, sh = int(vs[0].get("width") or 1080), int(vs[0].get("height") or 1920)
    rot = 0
    for sd in vs[0].get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = rot or int(float((vs[0].get("tags") or {}).get("rotate") or 0))
    if abs(rot) % 180 == 90:                            # телефонное видео: на экране ширина и высота меняются местами
        sw, sh = sh, sw
    return {"duration": float((d.get("format") or {}).get("duration") or 0.0), "fps": fps or 30.0,
            "width": sw, "height": sh, "audio": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def _parse_scores(text: str) -> tuple[list[float], list[float]]:
    """metadata=print: «frame:N pts:… pts_time:T» и «lavfi.scd.score=S» → (времена, оценки)."""
    times, scores, t = [], [], None
    for line in text.splitlines():
        if line.startswith("frame:"):
            t = None
            for part in line.split():
                if part.startswith("pts_time:"):
                    try:
                        t = float(part[9:])
                    except ValueError:
                        t = None
        elif line.startswith("lavfi.scd.score=") and t is not None:
            times.append(t)
            scores.append(float(line.split("=", 1)[1]))
    return times, scores


def cuts_from_scores(times: list[float], scores: list[float], threshold: float = SCD_THRESHOLD,
                     min_gap: float = MIN_CUT_GAP_S, floor: float = SCD_FLOOR, ratio: float = SCD_RATIO) -> list[float]:
    """Склейки: локальный максимум оценки (±2 кадра), который либо выше порога, либо выше `floor` и в `ratio` раз
    выше фона вокруг (медиана ±0.5 с без самого пика: склейка двух похожих планов даёт пик скромный, но резкий).
    Из близких (< min_gap) остаётся сильнейшая. Кадр 0 — не склейка."""
    cand = []
    n = len(scores)
    arr = np.asarray(scores, np.float32)
    for i in range(1, n):
        s = scores[i]
        if s < min(threshold, floor):
            continue
        lo, hi = max(1, i - 2), min(n, i + 3)
        if s < max(scores[lo:hi]):
            continue
        if s < threshold:
            ctx = np.concatenate([arr[max(0, i - 15):max(0, i - 2)], arr[i + 3:i + 16]])
            base = float(np.median(ctx)) if ctx.size else 0.0
            if s < ratio * max(base, 0.5):
                continue
        cand.append((times[i], s))
    out: list[tuple[float, float]] = []
    for t, s in cand:
        if out and t - out[-1][0] < min_gap:
            if s > out[-1][1]:
                out[-1] = (t, s)
            continue
        out.append((t, s))
    return [round(t, 3) for t, _ in out]


# ------------------------------------------------------------------ текст на кадре (без OCR)
def _letters_ok(gray: np.ndarray, x: int, y: int, w: int, h: int) -> bool:
    """Проверка строки на «буквы»: после порога Оцу в одной из полярностей ≥ 3 пятен высотой с букву, стоящих
    на общей линии и покрывающих большую часть строки. Листва, ткань, блики так не выглядят."""
    import cv2

    H, W = gray.shape[:2]
    y0, y1 = max(0, y - 2), min(H, y + h + 2)
    crop = gray[y0:y1, x:x + w]
    if crop.size < 30 or float(crop.std()) < 12.0:
        return False
    _t, bw = cv2.threshold(crop, 0, 1, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    ch = crop.shape[0]
    for mask in (bw, 1 - bw):
        n, _l, st, _c = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        lets = []
        for i in range(1, n):
            cx, cy, cw, chh, area = st[i]
            if cy == 0 and cy + chh >= ch:                  # пятно через всю высоту — фон или плашка, не буква
                continue
            if not (0.35 * h <= chh <= 1.15 * h) or cw > 1.6 * h or area < 0.08 * chh * max(cw, 1):
                continue
            lets.append((cx, cy + chh, cw))
        if len(lets) < 3:
            continue
        bottoms = np.array([b for _, b, _ in lets], np.float32)
        base = float(np.median(bottoms))
        on_line = [l for l in lets if abs(l[1] - base) <= 0.2 * h + 1]
        if len(on_line) < 3:
            continue
        span = max(cx + cw for cx, _, cw in on_line) - min(cx for cx, _, _ in on_line)
        if span >= 0.55 * w:
            return True
    return False


def text_lines(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Строки крупного текста на кадре (x, y, w, h): плотные горизонтальные полосы резких краёв, внутри которых
    видны отдельные буквы на общей линии (`_letters_ok`). Порог по ширине: строка ≥ 18 % кадра — «крупный текст»,
    мелкие надписи на предметах — нет. Строка, упёршаяся в край кадра, — не текст (надписи держат поля)."""
    import cv2

    H, W = gray.shape[:2]
    k3 = np.ones((3, 3), np.uint8)
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, k3)
    strong = (grad >= TEXT_EDGE).astype(np.uint8)
    # буквы строки — в одно пятно: склеиваем по горизонтали, а не по вертикали (строки не сливаются)
    kx = max(5, W // 40)
    joined = cv2.morphologyEx(strong, cv2.MORPH_CLOSE, np.ones((1, kx), np.uint8))
    joined = cv2.morphologyEx(joined, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, _lab, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (0.012 * H <= h <= 0.11 * H) or w < 0.18 * W or w < 2.5 * h:
            continue
        if x <= 1 or x + w >= W - 1:
            continue
        box = strong[y:y + h, x:x + w]
        dens = float(box.mean())
        if not 0.10 <= dens <= 0.70:
            continue
        if not _letters_ok(gray, int(x), int(y), int(w), int(h)):
            continue
        out.append((int(x), int(y), int(w), int(h)))
    return out


TEXT_SAME_IOU = 0.4             # рамки надписей пересекаются хотя бы так — «то же место»
TEXT_SAME_NCC = 0.7             # корреляция яркости внутри рамок: та же надпись ≥ 0.87, другие слова ≤ 0.5 (замер)


def _text_signature(gray: np.ndarray, lines: list[tuple[int, int, int, int]]) -> tuple | None:
    """Рамка всех строк и яркость внутри неё (с полем 2 px): по ним видно, та же надпись на кадре или уже другая."""
    if not lines:
        return None
    H, W = gray.shape[:2]
    x0 = min(x for x, _, _, _ in lines)
    y0 = min(y for _, y, _, _ in lines)
    x1 = max(x + w for x, _, w, _ in lines)
    y1 = max(y + h for _, y, _, h in lines)
    crop = gray[max(0, y0 - 2):min(H, y1 + 2), max(0, x0 - 2):min(W, x1 + 2)].astype(np.float32)
    return (x0, y0, x1, y1), crop


def _ncc(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum()) / d if d > 0 else 0.0


def _same_text(a: tuple | None, b: tuple | None) -> bool:
    """Та же надпись: рамки на том же месте, и картинка внутри рамки совпадает (корреляция яркости, рамка второго
    кадра приводится к размеру первой, сдвиг до 1 px). Так надпись остаётся «той же», когда под ней едет фон, она
    плавно растёт, проявляется или дрейфует вместе с рамкой; другие слова на том же месте — уже другая надпись."""
    import cv2

    if a is None or b is None:
        return a is None and b is None
    (ax0, ay0, ax1, ay1), ca = a
    (bx0, by0, bx1, by1), cb = b
    ix0, iy0, ix1, iy1 = max(ax0, bx0), max(ay0, by0), min(ax1, bx1), min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    inter = (ix1 - ix0) * (iy1 - iy0)
    union = (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter
    if inter / max(union, 1) < TEXT_SAME_IOU:
        return False
    h, w = ca.shape[:2]
    if h < 3 or w < 3 or cb.shape[0] < 3 or cb.shape[1] < 3:
        return False
    rb = cv2.resize(cb, (w, h), interpolation=cv2.INTER_AREA) if cb.shape[:2] != (h, w) else cb
    best = -1.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            pa = ca[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)]
            pb = rb[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]
            best = max(best, _ncc(pa, pb))
            if best >= TEXT_SAME_NCC:
                return True
    return False


def count_text_changes(sigs: list, stable: int = TEXT_STABLE) -> int:
    """Число новых устойчивых надписей: состояние текста держится ≥ stable кадров. Исчезновение текста — не смена;
    анимация появления по словам (< 0.4 с) — не отдельные надписи."""
    changes = 0
    cur = None                                           # устойчивое состояние (None — текста нет)
    cand = None
    cand_set, run = False, 0
    for s in sigs:
        if _same_text(s, cur):
            cand_set, run = False, 0
            continue
        if cand_set and _same_text(s, cand):
            run += 1
        else:
            cand, cand_set, run = s, True, 1
        if run >= stable:
            if cand is not None:
                changes += 1
            cur, cand_set, run = cand, False, 0
    return changes


# ------------------------------------------------------------------ поток и зум
def _zoom_rate(flow: np.ndarray) -> tuple[float, float]:
    """(масштаб за пару кадров, доля потока, которую он объясняет) по радиальной части потока вокруг центра."""
    h, w = flow.shape[:2]
    my, mx = int(h * 0.1), int(w * 0.1)
    f = flow[my:h - my:2, mx:w - mx:2]
    ys, xs = np.mgrid[my:h - my:2, mx:w - mx:2].astype(np.float32)
    xs -= (w - 1) / 2
    ys -= (h - 1) / 2
    u = f[..., 0] - f[..., 0].mean()
    v = f[..., 1] - f[..., 1].mean()
    rr = float((xs * xs + ys * ys).sum()) or 1.0
    s = float((xs * u + ys * v).sum()) / rr
    tot = float((u * u + v * v).sum())
    expl = (s * s * rr) / tot if tot > 1e-6 else 0.0
    return s, expl


def count_zooms(rates: list[tuple[float, float] | None], min_rate: float = ZOOM_MIN, min_run: int = ZOOM_MIN_RUN) -> int:
    n, run, sign = 0, 0, 0
    for r in rates + [None]:
        sg = 0
        if r is not None and abs(r[0]) >= min_rate and r[1] >= ZOOM_EXPLAINED:
            sg = 1 if r[0] > 0 else -1
        if sg and sg == sign:
            run += 1
        else:
            if sign and run >= min_run:
                n += 1
            run, sign = (1, sg) if sg else (0, 0)
    return n


# ------------------------------------------------------------------ звук
def loudness(path: Path) -> float | None:
    r = subprocess.run(["ffmpeg", "-nostdin", "-nostats", "-hide_banner", "-t", f"{MAX_S:g}", "-i", str(path), "-map", "0:a:0",
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, timeout=300)
    val = None
    for line in r.stderr.splitlines():
        s = line.strip()
        if s.startswith("I:") and "LUFS" in s:
            try:
                val = float(s.split()[1])
            except (IndexError, ValueError):
                pass
    return None if val is None or val <= -69.5 else round(val, 1)


def onsets(path: Path, sr: int = 11025) -> float | None:
    """Удары в секунду по звуку файла (см. `onsets_from_samples`)."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-t", f"{MAX_S:g}", "-i", str(path), "-map", "0:a:0",
                        "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, timeout=300)
    return onsets_from_samples(np.frombuffer(r.stdout, dtype=np.float32), sr)


def onsets_from_samples(x: np.ndarray, sr: int = 11025) -> float | None:
    """Удары в секунду: спектральный поток (рост лог-мощности по частотам, окно ~93 мс, шаг ~23 мс) и выбор пиков
    как у librosa.onset: локальный максимум за 30 мс, выше среднего соседних ±0,1 с на 0,07 нормированной огибающей,
    не чаще 1 на 30 мс. Сверено с librosa 20.12 на 7 референсах и 2 треках: разница ≤ 0,5 удара в секунду.
    (Прежний счёт по общей громкости недосчитывал плотную сжатую музыку в 2–4 раза.)"""
    if x.size < sr // 2:
        return None
    win = 1 << int(round(np.log2(0.093 * sr)))
    hop = win // 4
    nfr = 1 + (x.size - win) // hop
    if nfr < 4:
        return None
    if float(np.max(np.abs(x))) < 3e-4:                  # тишина (≈ −70 dBFS)
        return None
    idx = np.arange(win)[None, :] + hop * np.arange(nfr)[:, None]
    frames = x[idx].astype(np.float64) * np.hanning(win)[None, :]
    lp = 10.0 * np.log10(np.abs(np.fft.rfft(frames, axis=1)) ** 2 + 1e-10)
    lp = np.maximum(lp, lp.max() - 80.0)
    flux = np.maximum(0.0, np.diff(lp, axis=0)).mean(axis=1)
    rng = float(flux.max() - flux.min())
    if rng <= 0:
        return 0.0
    env = (flux - flux.min()) / rng
    fps = sr / hop
    pre_max, avg, wait = int(0.03 * fps), int(0.10 * fps), int(0.03 * fps)
    peaks, last = 0, -10 ** 9
    for n in range(env.size):
        v = env[n]
        if v < env[max(0, n - pre_max):n + 1].max():
            continue
        if v < env[max(0, n - avg):n + avg + 1].mean() + 0.07:
            continue
        if n - last <= wait:
            continue
        peaks += 1
        last = n
    return round(peaks / (x.size / sr), 2)


# ------------------------------------------------------------------ кадры → числа
class FrameStats:
    """Копит числа по кадрам 10 кадров/с (RGB, ширина 270): яркость, насыщенность, текст, движение, зум.
    Отдельно от FFmpeg — чтобы проверять на кадрах из numpy."""

    def __init__(self, fps: int = FLOW_FPS):
        self.fps = fps
        self.lum: list[float] = []
        self.sat: list[float] = []
        self.text_on: list[bool] = []
        self.sigs: list = []
        self.motion: list[tuple[float, float]] = []
        self.rates: list[tuple[float, tuple[float, float]]] = []
        self._prev = None
        self.k = 0

    def add(self, fr: np.ndarray) -> None:
        import cv2

        h, w = fr.shape[:2]
        gray = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        hsv = cv2.cvtColor(fr, cv2.COLOR_RGB2HSV)
        self.lum.append(float(gray.mean()) / 255.0)
        self.sat.append(float(hsv[..., 1].mean()) / 255.0)
        lines = text_lines(gray)
        self.text_on.append(bool(lines))
        self.sigs.append(_text_signature(gray, lines))
        small = cv2.resize(gray, (FLOW_W, max(2, int(round(h * FLOW_W / w)))), interpolation=cv2.INTER_AREA)
        if self._prev is not None:
            fl = cv2.calcOpticalFlowFarneback(self._prev, small, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            t = self.k / self.fps
            self.motion.append((t, float(np.sqrt((fl ** 2).sum(axis=2)).mean())))
            self.rates.append((t, _zoom_rate(fl)))
        self._prev = small
        self.k += 1

    def summary(self, cut_t: list[float]) -> dict:
        # пара кадров потока (t − 1/fps, t] через склейку — не движение, а смена плана
        step = 1.0 / self.fps
        across = lambda t: any(t - step - 1e-6 < c <= t + 1e-6 for c in cut_t)   # noqa: E731
        mv = [(t, m) for t, m in self.motion if not across(t)]
        to_pct = 100.0 * self.fps / FLOW_W                # px за кадр на 160 px → % ширины кадра в секунду
        m_all = [m for _, m in mv]
        m_2s = [m for t, m in mv if t <= 2.0]
        zr = [None if across(t) else r for t, r in self.rates]
        return {
            "motion_first_2s": round(float(np.mean(m_2s)) * to_pct, 2) if m_2s else 0.0,
            "motion_avg": round(float(np.mean(m_all)) * to_pct, 2) if m_all else 0.0,
            "zooms": count_zooms(zr),
            "text_frames_ratio": round(sum(self.text_on) / len(self.text_on), 3) if self.text_on else 0.0,
            "text_changes": count_text_changes(self.sigs),
            "brightness": round(float(np.median(self.lum)), 3) if self.lum else None,
            "saturation": round(float(np.median(self.sat)), 3) if self.sat else None,
        }


# ------------------------------------------------------------------ замер
def measure(path: str | Path, scd_threshold: float | None = None, keep_scores: bool = False,
            scd: dict | None = None) -> dict:
    """Замер одного ролика. `scd` — пороги склейки из config.json style.scd ({threshold, floor, ratio})."""
    path = Path(path)
    pr = _probe(path)
    sc = {"threshold": SCD_THRESHOLD, "floor": SCD_FLOOR, "ratio": SCD_RATIO, **(scd or {})}
    if scd_threshold is not None:
        sc["threshold"] = float(scd_threshold)
    with tempfile.TemporaryDirectory() as td:
        scd_file = Path(td) / "scd.txt"
        # один проход декодера: ветка a — scdet на полном fps (уменьшено до 270 px), ветка b — 10 кадров/с в память
        w = TEXT_W
        h = max(2, int(round(pr["height"] * w / pr["width"] / 2)) * 2)
        graph = (f"[0:v]split=2[a][b];[a]scale={w}:{h},scdet=threshold=0,"
                 f"metadata=mode=print:key=lavfi.scd.score:file={scd_file}[ao];"
                 f"[b]fps={FLOW_FPS},scale={w}:{h}:flags=area,format=rgb24[bo]")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-t", f"{MAX_S:g}", "-i", str(path), "-filter_complex", graph,
               "-map", "[ao]", "-f", "null", os.devnull, "-map", "[bo]", "-f", "rawvideo", "pipe:1"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        fsize = w * h * 3
        st = FrameStats()
        while True:
            buf = proc.stdout.read(fsize)
            if not buf or len(buf) < fsize:
                break
            st.add(np.frombuffer(buf, np.uint8).reshape(h, w, 3))
        proc.wait(timeout=600)
        times, scores = _parse_scores(scd_file.read_text(encoding="utf-8", errors="ignore") if scd_file.exists() else "")
    if not st.k:
        raise RuntimeError("FFmpeg не отдал ни одного кадра")
    dur = pr["duration"] or (st.k / FLOW_FPS)
    span = min(dur, MAX_S)                               # всё «на 10 с» и средний план — по замеренной части
    cut_t = cuts_from_scores(times, scores, float(sc["threshold"]), floor=float(sc["floor"]), ratio=float(sc["ratio"]))
    n_cuts = len(cut_t)
    vis = st.summary(cut_t)
    out = {
        "duration_s": round(dur, 2),
        "cuts": n_cuts,
        "avg_shot_s": round(span / (n_cuts + 1), 2),
        "cuts_per_10s": round(n_cuts / span * 10, 2) if span else 0.0,
        "first_cut_s": round(cut_t[0], 2) if cut_t else round(span, 2),
        "motion_first_2s": vis["motion_first_2s"],
        "motion_avg": vis["motion_avg"],
        "zooms": vis["zooms"],
        "text_frames_ratio": vis["text_frames_ratio"],
        "text_changes": vis["text_changes"],
        "loudness_lufs": loudness(path) if pr["audio"] else None,
        "onsets_per_s": onsets(path) if pr["audio"] else None,
        "brightness": vis["brightness"],
        "saturation": vis["saturation"],
        "cut_times": cut_t,
    }
    out["zooms_per_10s"] = round(out["zooms"] / span * 10, 2) if span else 0.0
    out["text_changes_per_10s"] = round(out["text_changes"] / span * 10, 2) if span else 0.0
    if keep_scores:
        out["_scores"] = {"times": [round(t, 3) for t in times], "scores": [round(s, 2) for s in scores]}
    return out


def main(argv=None) -> int:
    for p in (argv if argv is not None else sys.argv[1:]):
        print(json.dumps({"file": Path(p).name, **measure(p)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
