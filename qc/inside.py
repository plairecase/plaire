"""Бит доказательства и движение хука — по кадрам, а не по разметке плана (Блок 1 «ворота качества», 21.12).

Разбор 21.12: товар не показан в деле. 19.12 внутрь чехла не заглянули ни разу; 21.12 презерватив виден 0,3 с
в первом кадре, потом чехол закрывается. Разметка индекса знает про план только «внутри видно» (shows_inside)
целиком, а не когда именно. Здесь — по кадрам дубля (4 к/с, кадрирование 9:16 как в нарезке):

- `p` — CLIP (тот же ViT-B/32, qc/case_clip): вероятность группы описаний «открытый чехол, внутри фольга
  презервативов» против «закрытый чехол, ребро, пустой». Два вида кадра: весь кадр (вписан в квадрат — CLIP
  иначе режет верх и низ) и вырезка вокруг пятна цвета чехла; берём больший;
- `flow` — оптический поток Farneback на 160 px, % ширины кадра в секунду (та же мера, что у референсов
  в analyze/style_metrics: motion_first_2s) — «измеренное движение» для хука.

Карта по планам — `_autoedit_state/inside_map.json` (id планов содержат id файлов Диска — только там, не в лог
и не в репозиторий). Считается один раз на план (версия VERSION), утром — только недостающие.
"""
from __future__ import annotations

VERSION = 1
FPS = 4
MAP = "inside_map.json"
YES = ["a photo of an open leather case with condom packets inside",
       "an open leather wallet with two square foil packets inside",
       "a close-up of foil condom wrappers in an open leather holder",
       "a hand opening a small leather case to show condoms inside"]
NO = ["a photo of a closed leather card wallet",
      "a closed slim leather case held in a hand",
      "a closed leather card holder lying on a table",
      "the thin edge of a closed leather case",
      "an empty open leather case"]
TH = 0.5            # кадр «внутри видно»: p ≥ TH (калибровка — лист проверки inside_probe)
MIN_RUN = 1.0       # бит доказательства: внутри видно ≥ 1 с подряд
OPEN_LEAD = 0.25    # до первого кадра «внутри видно» в плане — хотя бы 0.25 с закрытого / открывающегося чехла


def square(fr):
    """Кадр 9:16 → квадрат с полями цвета края (CLIP видит весь кадр, а не середину)."""
    import numpy as np
    h, w = fr.shape[:2]
    if h == w:
        return fr
    s = max(h, w)
    fill = np.median(np.concatenate([fr[:, 0], fr[:, -1]]), axis=0).astype(np.uint8)
    out = np.empty((s, s, 3), np.uint8)
    out[:] = fill
    y, x = (s - h) // 2, (s - w) // 2
    out[y:y + h, x:x + w] = fr
    return out


def flow(frames: list, fps: int = FPS) -> list[float]:
    """Поток между соседними кадрами, % ширины кадра в секунду; первый кадр — как второй."""
    import cv2
    import numpy as np
    out, prev = [], None
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        small = cv2.resize(g, (160, max(2, int(round(h * 160 / w)))), interpolation=cv2.INTER_AREA)
        if prev is not None:
            fl = cv2.calcOpticalFlowFarneback(prev, small, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            out.append(float(np.sqrt((fl ** 2).sum(axis=2)).mean()) * 100.0 * fps / 160)
        prev = small
    if out:
        out.insert(0, out[0])
    elif frames:
        out = [0.0]
    return [round(x, 2) for x in out]


def scores(frames: list, color: str) -> tuple[list[float] | None, list[float | None] | None]:
    """→ (p по всему кадру, p по вырезке вокруг пятна чехла — None, где пятна нет); None — CLIP недоступен."""
    from planner.visible import blob
    from qc import case_clip
    full = case_clip.group_p([square(f) for f in frames], YES, NO)
    if full is None:
        return None, None
    crops, idx = [], []
    for i, f in enumerate(frames):
        m = blob(f, color) if color in ("black", "cognac", "both") else None
        c = case_clip.crop_around(f, m) if m is not None else None
        if c is not None and c.size:
            crops.append(c)
            idx.append(i)
    pc = case_clip.group_p(crops, YES, NO) or []
    crop: list[float | None] = [None] * len(frames)
    for i, p in zip(idx, pc):
        crop[i] = p
    return [round(p, 3) for p in full], [None if p is None else round(p, 3) for p in crop]


def scan(src, shot: dict, hdr: bool) -> dict | None:
    """Карта плана: кадры [start, end] по 4 к/с. → {"v", "fps", "a", "full", "crop", "flow"} или None."""
    from planner.visible import frames916
    v = shot.get("vision") or {}
    a, b = float(shot["start"]), float(shot["end"])
    frames = frames916(src, a, b, hdr, v.get("case_bbox"), FPS)
    if not frames:
        return None
    full, crop = scores(frames, str(v.get("color") or ""))
    if full is None:
        return None
    return {"v": VERSION, "fps": FPS, "a": round(a, 3), "full": full, "crop": crop, "flow": flow(frames)}


def p_of(entry: dict) -> list[float]:
    return [max(f, c if c is not None else 0.0) for f, c in zip(entry["full"], entry["crop"])]


def times(entry: dict) -> list[float]:
    return [round(entry["a"] + (i + 0.5) / entry["fps"], 3) for i in range(len(entry["full"]))]


def runs(entry: dict, th: float = TH) -> list[tuple[float, float]]:
    """Отрезки дубля (секунды исходника), где внутри видно подряд: [(начало, конец)]."""
    step = 1.0 / entry["fps"]
    out, on = [], None
    for t, p in zip(times(entry), p_of(entry)):
        if p >= th and on is None:
            on = t - step / 2
        elif p < th and on is not None:
            out.append((round(on, 3), round(t - step / 2, 3)))
            on = None
    if on is not None:
        out.append((round(on, 3), round(times(entry)[-1] + step / 2, 3)))
    return out


def proof(entry: dict | None, th: float = TH) -> dict | None:
    """Окно доказательства в плане: первый отрезок «внутри видно» ≥ MIN_RUN с. open — перед ним в плане есть
    ≥ OPEN_LEAD с, где внутри ещё не видно (зритель видит, как чехол открывается). → {"on", "off", "open"} или None."""
    if not entry or entry.get("v") != VERSION:
        return None
    for on, off in runs(entry, th):
        if off - on >= MIN_RUN - 1e-6:
            return {"on": on, "off": off, "open": on - entry["a"] >= OPEN_LEAD - 1e-6}
    return None


def mean_flow(entry: dict | None, a: float, b: float) -> float | None:
    """Средний поток в отрезке [a, b] исходника; None — карты нет."""
    if not entry or entry.get("v") != VERSION:
        return None
    xs = [f for t, f in zip(times(entry), entry["flow"]) if a - 1e-6 <= t <= b + 1e-6]
    return round(sum(xs) / len(xs), 2) if xs else None


# ------------------------------------------------------------------ ворота: хук с доказательством и движением
LEAD = 0.8          # до первого кадра «внутри видно» показываем открытие (не больше 0.8 с)
FIRST_BY = 2.0      # внутри видно не позже 2.0 с от начала ролика → ≥ 1 с внутри первых 3 с
WINDOW = 3.0        # окно бита доказательства, с от начала ролика
MIN_HOOK_S = 2.0    # хук-доказательство: открытие (≥ 0.75 с) + внутри видно 1.25 с
SHOW_S = 1.25       # сколько «внутри видно» ставим в хук (запас к MIN_RUN: кадры карты — через 0.25 с)
FLOW_MIN = 4.0      # хук «с движением»: средний поток первых 1.5 с хука, % ширины кадра в секунду (калибровка)
HOOK_FLOW_S = 1.5


def merge(shots: list[dict], mp: dict | None) -> int:
    """Карту — к планам в памяти: s["shot"]["inside"] (только своей версии). → сколько планов с картой."""
    n = 0
    for s in shots:
        e = (mp or {}).get(s["shot"]["id"])
        if e and e.get("v") == VERSION:
            s["shot"]["inside"] = e
            n += 1
        else:
            s["shot"].pop("inside", None)
    return n


def proof_src(shot: dict, d: float, edge: float = 0.15) -> float | None:
    """Начало отрезка длины d в дубле, при котором ролик открывается на закрытом/открывающемся чехле, внутри видно
    не позже FIRST_BY с и не меньше MIN_RUN с в первые WINDOW с. Нет такого — None."""
    pr = proof(shot.get("inside"))
    if not pr or not pr["open"]:
        return None
    lo, hi = float(shot["start"]) + edge, float(shot["end"]) - edge - d
    if hi < lo - 1e-6:
        return None
    lead = max(OPEN_LEAD, min(LEAD, d - SHOW_S))
    src = min(max(lo, pr["on"] - lead), hi)
    if pr["on"] - src < OPEN_LEAD - 1e-6 or pr["on"] - src > FIRST_BY + 1e-6:
        return None
    if min(src + d, pr["off"], src + WINDOW) - pr["on"] < MIN_RUN - 1e-6:
        return None
    return round(src, 3)


def hook_flow(shot: dict, src: float, d: float) -> float | None:
    """Измеренное движение хука: средний поток первых HOOK_FLOW_S с отрезка; None — карты нет."""
    return mean_flow(shot.get("inside"), src, src + min(d, HOOK_FLOW_S))


def visible_s(entry: dict | None, a: float, b: float, th: float = TH) -> float:
    """Сколько секунд отрезка [a, b] исходника внутри видно (по кадрам карты)."""
    if not entry or entry.get("v") != VERSION:
        return 0.0
    step = 1.0 / entry["fps"]
    return round(sum(step for t, p in zip(times(entry), p_of(entry)) if p >= th and a - 1e-6 <= t <= b + 1e-6), 3)


def ensure(shots: list[dict], get_src, mp: dict, log=print, budget_s: float = 300.0) -> int:
    """Досчитать карту для планов без неё (новые дубли): кадры + CLIP + поток. Виртуальные дубли (задом наперёд,
    3D-библиотека) — без карты. Время ограничено budget_s: остальное — в следующий запуск. → сколько досчитано."""
    import time
    t0, n = time.time(), 0
    for s in shots:
        f, sh = s["file"], s["shot"]
        if sh["id"] in mp and (mp[sh["id"]] or {}).get("v") == VERSION:
            continue
        if f.get("reverse_of") or str(f.get("name", "")).startswith("lib3d/") \
                or (sh.get("vision") or {}).get("color") not in ("black", "cognac", "both"):
            continue
        if time.time() - t0 > budget_s:
            log(f"  карта «внутри видно»: время вышло, досчитаю в следующий запуск (досчитано {n})")
            break
        try:
            e = scan(get_src(f["name"]), sh, bool((f.get("probe") or {}).get("hdr")))
        except Exception as ex:                            # noqa: BLE001 — один дубль не роняет монтаж
            log(f"  карта «внутри видно» {f['name']}: {str(ex)[:100]}")
            continue
        if e is not None:
            mp[sh["id"]] = e
            n += 1
    return n
