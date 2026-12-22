"""Чехол в каждом плане (владелец 16.12: «некоторые видео фрагменты не имеют чехла»).

Индекс знает только долю дубля, где виден чехол (case_visible_ratio ≥ 0.55), но не где именно — отрезок мог
попасть в часть дубля без чехла. Перед нарезкой проверяем кадры отрезка (4 к/с, кадрирование как в нарезке) детектором
по цвету (analyze.pose3d.case_mask: крупное плотное пятно цвета чехла) + CLIP (qc/case_clip.py: пятно — чехол,
а не ложемент коробки или тень). Виден меньше чем в 80 % кадров — ищем внутри
того же дубля отрезок той же длины, где виден (ближайший к исходному); не нашли — оставляем лучший и пишем в отчёт.
"""
from __future__ import annotations

import datetime as dt

EDGE = 0.15
MIN_SEEN = 0.9            # 16.12 «не хочу видеть глупых ошибок»: чехол виден ≥ 90 % плана
AREA_MIN = 0.006            # пятно чехла ≥ 0.6 % кадра
EDGE_AREA_MIN = 0.04       # у края кадра — только крупное пятно (≥ 4 % кадра)
SOLID_MIN = 0.6             # и плотное (тёмный фон / тени — рыхлые)
MEMORY = "visible_bad.json"  # _autoedit_state: планы, где утренняя проверка не нашла чехла, — вечер их не берёт
MEMORY_DAYS = 30            # старше — забываем: исходники и детектор меняются
BIG_W = 0.8                 # чехол шире 80 % кадра 9:16 — «слишком сильный зум» (16.12); 19.12 предпросмотр: сдвиг
                            # «туда, где чехол виден» увёл план в момент, где чехол на весь кадр и тиснение крупно


def blob(fr, color: str):
    """Пятно цвета чехла на кадре: маска или None (нет пятна / мелкое / рыхлое / уезжает за край кадра).
    color «both» (оба чехла в кадре, владелец 21.12) — виден хотя бы один: берём крупное из двух пятен."""
    if color == "both":
        found = [m for m in (blob(fr, "cognac"), blob(fr, "black")) if m is not None]
        return max(found, key=lambda m: float(m.mean())) if found else None
    import numpy as np
    from analyze.pose3d import case_mask
    hull, solidity = case_mask(fr, color)
    if hull is None:
        return None
    area = float(hull.mean())
    if area < AREA_MIN or solidity < SOLID_MIN:
        return None
    # 16.12 ролик 4: в конце чехол уезжал за край, а «уголок у края» считался чехлом. Пятно у края кадра
    # засчитываем, только если оно крупное (чехол крупно, обрезан краем) — мелкий кусок у края = чехол уходит
    ys, xs = np.nonzero(hull)
    h, w = hull.shape[:2]
    m = 0.01
    edge = xs.min() <= m * w or xs.max() >= (1 - m) * w or ys.min() <= m * h or ys.max() >= (1 - m) * h
    if edge and area < EDGE_AREA_MIN:
        return None
    return hull


def seen(fr, color: str) -> bool:
    if color not in ("black", "cognac"):
        return True
    return blob(fr, color) is not None


def big(frames: list, color: str, masks: list | None = None) -> list[bool]:
    """Чехол на кадре шире BIG_W кадра (пятно цвета чехла)."""
    import numpy as np
    if color not in ("black", "cognac"):
        return [False] * len(frames)
    out = []
    for i, f in enumerate(frames):
        m = masks[i] if masks is not None else blob(f, color)
        if m is None:
            out.append(False)
            continue
        xs = np.nonzero(m.any(axis=0))[0]
        out.append(bool(len(xs)) and (xs.max() - xs.min() + 1) / m.shape[1] > BIG_W)
    return out


def confirm(frames: list, color: str, masks: list | None = None) -> list[bool]:
    """Чехол виден на кадрах: пятно цвета + (если есть) CLIP подтверждает, что пятно — чехол, а не коробка/тень."""
    if color not in ("black", "cognac"):
        return [True] * len(frames)
    from qc import case_clip
    masks = masks if masks is not None else [blob(f, color) for f in frames]
    ok = [m is not None for m in masks]
    idx = [i for i, m in enumerate(masks) if m is not None]
    crops = [case_clip.crop_around(frames[i], masks[i]) for i in idx]
    keep = [(i, c) for i, c in zip(idx, crops) if c is not None and c.size]
    ps = case_clip.p_case([c for _, c in keep])
    if ps is None:
        return ok                                      # CLIP нет — только цвет (как раньше)
    for (i, _), p in zip(keep, ps):
        ok[i] = p >= case_clip.P_MIN
    return ok


def frame_scores(frames: list) -> tuple[list[float], list[float], list[float]]:
    """По кадрам дубля: эстетика (LAION поверх CLIP; нет — нули), резкость (лог дисперсии Лапласиана),
    движение (средняя разница с прошлым кадром) — «глаз оператора»."""
    import cv2
    import numpy as np
    from qc import case_clip
    aes = case_clip.aesthetic(frames) or [0.0] * len(frames)
    sharp, motion, prev = [], [], None
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        c = g[h // 6:5 * h // 6, w // 6:5 * w // 6]
        sharp.append(float(np.log1p(cv2.Laplacian(c, cv2.CV_64F).var())))
        small = cv2.resize(g, (135, 240), interpolation=cv2.INTER_AREA).astype(np.float32)
        motion.append(float(np.abs(small - prev).mean()) if prev is not None else 0.0)
        prev = small
    if len(motion) > 1:
        motion[0] = motion[1]
    return aes, sharp, motion


def frames916(src, a: float, b: float, hdr: bool, bbox, fps: int = 4) -> list:
    """Кадры дубля [a, b] (BGR, 540×960) с кадрированием 9:16 как в нарезке; кадр i — момент a + (i + 0.5) / fps."""
    import subprocess
    import numpy as np
    from covers.select_frame import _crop916, _cx, _tm
    from planner.media import band_crop
    w, h = 540, 960
    vf = f"{_tm(hdr)}{band_crop(src, (a + b) / 2)}{_crop916(_cx(bbox))},scale={w}:{h}:flags=area,fps={fps}"
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(src), "-t", f"{b - a:.3f}", "-vf", vf,
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=600)
    n = len(r.stdout) // (w * h * 3)
    if r.returncode != 0 or not n:
        return []
    arr = np.frombuffer(r.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
    return [arr[i] for i in range(n)]


def track(src, a: float, b: float, hdr: bool, bbox, color: str, fps: int = 4) -> list[tuple]:
    """(время, виден ли чехол, эстетика, резкость, движение) по кадрам дубля [a, b] — 4 к/с, кроп 9:16 как в
    нарезке, 540×960."""
    frames = frames916(src, a, b, hdr, bbox, fps)
    n = len(frames)
    if not n:
        return []
    masks = [blob(f, color) for f in frames] if color in ("black", "cognac") else None
    oks = confirm(frames, color, masks)
    bigs = big(frames, color, masks)
    aes, sharp, mot = frame_scores(frames)
    # где чехол по вертикали на кадре (доли кадра 9:16 до кадрирования framing) — для надписи (case_box)
    ext = [extent(masks[i]) if masks is not None and oks[i] else None for i in range(n)]
    return [(round(a + (i + 0.5) / fps, 3), oks[i], aes[i], sharp[i], mot[i], bigs[i], ext[i]) for i in range(n)]


def extent(mask) -> tuple[float, float] | None:
    """Верх и низ пятна чехла на кадре (доли высоты)."""
    import numpy as np
    if mask is None:
        return None
    rows = np.nonzero(np.asarray(mask).any(axis=1))[0]
    if not len(rows):
        return None
    h = np.asarray(mask).shape[0]
    return round(float(rows[0]) / h, 4), round(float(rows[-1] + 1) / h, 4)


def case_box(tr: list[tuple], a: float, b: float) -> tuple[float, float] | None:
    """Верх и низ чехла по всем кадрам отрезка [a, b], где он виден: чехол поворачивается и поднимается — надпись
    должна стоять вне всего его пути, а не только первого кадра (ролик 20.12 x20a)."""
    ex = [x[6] for x in tr if a - 0.13 <= x[0] <= b + 0.13 and len(x) > 6 and x[6]]
    if not ex:
        return None
    return min(e[0] for e in ex), max(e[1] for e in ex)


def share(tr: list[tuple], a: float, b: float, nobig: bool = False) -> float:
    """Доля кадров [a, b] с чехлом; конец плана (последние 0.5 с) без чехла — штраф: зритель видит
    уходящий чехол прямо перед склейкой (16.12 ролик 4). nobig — кадр, где чехол на весь кадр, не засчитываем
    (для сдвига: в такой момент план не уводим)."""
    def ok(x):
        return x[1] and not (nobig and len(x) > 5 and x[5])
    xs = [ok(x) for x in tr if a <= x[0] <= b]
    if not xs:
        return 0.0
    tail = [ok(x) for x in tr if b - 0.5 <= x[0] <= b]
    return sum(xs) / len(xs) - (0.5 if tail and not all(tail) else 0.0)


def _z(vals: list[float]) -> list[float]:
    import statistics
    if len(vals) < 2:
        return [0.0] * len(vals)
    m, sd = statistics.fmean(vals), statistics.pstdev(vals)
    return [(v - m) / sd if sd > 1e-6 else 0.0 for v in vals]


def quality(tr: list[tuple], a: float, b: float, first: bool = False) -> float:
    """Оценка момента [a, b] внутри дубля (относительно самого дубля, z-оценки): эстетика + 0.5 × резкость;
    у первого плана (хук) — ещё движение в первую секунду (правило монтажёра: в первые 2 с что-то происходит)."""
    if not tr:
        return 0.0
    za, zs, zm = _z([x[2] for x in tr]), _z([x[3] for x in tr]), _z([x[4] for x in tr])
    idx = [i for i, x in enumerate(tr) if a <= x[0] <= b]
    if not idx:
        return 0.0
    q = sum(za[i] + 0.5 * zs[i] for i in idx) / len(idx)
    if first:
        head = [i for i in idx if tr[i][0] <= a + 1.0] or idx[:1]
        q += 0.5 * sum(zm[i] for i in head) / len(head)
    return q


def refine(sg, src, first: bool = False, entry: dict | None = None, card_s: float = 0.0) -> dict | None:
    """Проверить отрезок и при нужде сдвинуть его внутри дубля: сначала чехол в кадре (≥ MIN_SEEN), потом —
    лучший момент («глаз оператора»: красивее, резче, у хука — с движением), не дальше ±1 с от выбранного
    (действие бита — открытие, поворот — остаётся). entry — карта кадров плана (qc/inside): где она есть, «чехол
    в кадре» — по меткам Claude, а не по пятну цвета. card_s — последние секунды под карточкой конца: у них своя рамка
    чехла. → {"before", "after", "moved", "better", "box", "card"} или None."""
    if sg.locked or sg.reverse or sg.shot_start is None or sg.shot_end is None or sg.shot_id.endswith("#loop"):
        return None
    lo, hi = sg.shot_start + EDGE, sg.shot_end - EDGE - sg.src_dur
    tr = track(src, max(sg.shot_start, lo - 0.1), sg.shot_end, sg.hdr, sg.bbox, sg.color)
    if not tr:
        return None
    if entry:
        from qc import inside
        tr = [(x[0], x[1] if (cs := inside.case_seen(entry, x[0])) is None else cs) + tuple(x[2:]) for x in tr]
    res = _refine(sg, tr, lo, hi, first)
    end = sg.src_start + sg.src_dur                                       # после сдвига — по кадрам ролика
    res["box"] = case_box(tr, sg.src_start, end - card_s)
    res["card"] = case_box(tr, end - card_s, end) if card_s else None
    return res


def _refine(sg, tr: list[tuple], lo: float, hi: float, first: bool) -> dict:
    t0 = sg.src_start
    before = share(tr, t0, t0 + sg.src_dur)
    q0 = quality(tr, t0, t0 + sg.src_dur, first)
    res = {"before": round(max(0.0, before), 2), "after": round(max(0.0, before), 2), "moved": 0.0, "better": 0.0}
    if hi <= lo:
        return res
    cands = []
    k = 0
    while lo + k * 0.25 <= hi + 1e-6:
        t = lo + k * 0.25
        cands.append((t, share(tr, t, t + sg.src_dur, nobig=True), quality(tr, t, t + sg.src_dur, first)))
        k += 1
    if before >= MIN_SEEN:
        # чехол виден — ищем момент лучше рядом (±1 с), только с заметным выигрышем (иначе не трогаем монтаж)
        near = [c for c in cands if abs(c[0] - t0) <= 1.0 + 1e-6 and c[1] >= MIN_SEEN]
        best = max(near, key=lambda c: c[2], default=None)
        if best and best[2] - q0 >= 0.35 and abs(best[0] - t0) >= 0.2:
            res["moved"], res["better"] = round(best[0] - t0, 2), round(best[2] - q0, 2)
            res["after"] = round(max(0.0, best[1]), 2)
            sg.src_start = round(best[0], 3)
        return res
    # чехла мало — сначала видимость, при равной — лучший момент, при равном — ближе к исходному
    best = max(cands, key=lambda c: (round(c[1], 3), round(c[2], 2), -abs(c[0] - t0)))
    if best[1] > before:
        res["moved"], res["better"] = round(best[0] - t0, 2), round(best[2] - q0, 2)
        sg.src_start = round(best[0], 3)
        res["after"] = round(max(0.0, best[1]), 2)
    return res



def remember(mem: dict | None, bad: set, ok: set, day: dt.date) -> dict:
    """Память проверки «чехол в кадре» для вечера агентов (тень 20–21.12: вечером кадров «хватало», утром монтаж
    отбрасывал эти планы — «чехла не видно» — и сценарий агентов не вставал). bad — в дубле чехла не нашли,
    ok — нашли (план снова годен; если в этом запуске план был и там и там — как утром, не годен).
    → {"shots": {id плана: {"day", "times"}}}; id — с id файла Диска, поэтому только в _autoedit_state, не в лог."""
    shots = {k: dict(v) for k, v in ((mem or {}).get("shots") or {}).items()}
    for sid in set(ok) - set(bad):
        shots.pop(sid, None)
    for sid in bad:
        shots[sid] = {"day": day.isoformat(), "times": int((shots.get(sid) or {}).get("times", 0)) + 1}
    cut = (day - dt.timedelta(days=MEMORY_DAYS)).isoformat()
    return {"shots": {k: v for k, v in sorted(shots.items()) if str(v.get("day", "")) >= cut}}


def remembered_bad(mem: dict | None, day: dt.date) -> set:
    """Планы без чехла по утренним проверкам последних MEMORY_DAYS дней."""
    cut = (day - dt.timedelta(days=MEMORY_DAYS)).isoformat()
    return {k for k, v in ((mem or {}).get("shots") or {}).items() if str(v.get("day", "")) >= cut}
