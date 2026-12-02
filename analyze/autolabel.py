"""Разметка планов без Claude (владелец 02.12: «полностью без Claude, автоматизируй»).

По трём кадрам плана (начало, середина, конец) компьютерным зрением определяет то же, что раньше Claude:
цвет чехла и где он, открыт ли (жёлтая упаковка внутри), руки (белые перчатки / кожа), фон (бумага, серый,
улица), «мир» плана и действие. Подсказка — подпапка в Videos (street / studio / gloves / life / packaging):
если она есть, мир берётся из неё.

Возвращает словарь в той же схеме, что analyze/vision.validate (планировщику всё равно, кто разметил).
"""
from __future__ import annotations

from pathlib import Path

HINTS = {"street": "street_hands", "streets": "street_hands", "outdoor": "street_hands", "улица": "street_hands",
         "studio": "studio_paper", "paper": "studio_paper", "студия": "studio_paper",
         "gloves": "gloves", "перчатки": "gloves",
         "life": "lifestyle_other", "lifestyle": "lifestyle_other", "pocket": "lifestyle_other", "bag": "lifestyle_other",
         "жизнь": "lifestyle_other",
         "packaging": "packaging", "box": "packaging", "упаковка": "packaging"}
SETTING = {"gloves": "hands", "studio_paper": "studio", "street_hands": "street", "lifestyle_other": "indoor_lifestyle",
           "packaging": "packaging"}


def two_hint(path_in_videos: str) -> bool:
    """Подпапка Videos/two (или «2», «два»): в кадре видно оба презерватива — можно хуки «Holds 2»."""
    return any(p.lower() in ("two", "2", "два", "holds2") for p in Path(path_in_videos).parts[:-1])


def world_hint(path_in_videos: str) -> str | None:
    """Подпапка в Videos → мир (street/…); файл в корне Videos — None."""
    parts = [p.lower() for p in Path(path_in_videos).parts[:-1]]
    for p in parts:
        if p in HINTS:
            return HINTS[p]
    return None


def _lab(fr):
    import cv2
    import numpy as np
    lab = cv2.cvtColor(fr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a, b = lab[..., 1] - 128, lab[..., 2] - 128
    return L, a, b, np.sqrt(a * a + b * b), np.degrees(np.arctan2(b, a))


def _case(fr, color: str):
    """Самый крупный «прямоугольный» кусок цвета чехла: (маска, площадь-доля, bbox x,y,w,h в долях)."""
    import cv2
    import numpy as np
    L, a, b, chroma, hue = _lab(fr)
    if color == "black":
        m = (L < 28) & (chroma < 14)
    else:
        m = (chroma > 20) & (hue > 20) & (hue < 75) & (L < 62) & (L > 12)
    m = m.astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m)
    h, w = m.shape
    best = None
    for k in range(1, n):
        area = st[k, cv2.CC_STAT_AREA] / (h * w)
        if area < 0.012:
            continue
        comp = (lbl == k).astype(np.uint8)
        cnts, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        (_, _), (rw, rh), _ = cv2.minAreaRect(max(cnts, key=cv2.contourArea))
        rect = (st[k, cv2.CC_STAT_AREA]) / max(1.0, rw * rh)
        x, y, bw, bh = st[k, :4]
        touches = x <= 1 and y <= 1 and x + bw >= w - 1 and y + bh >= h - 1   # весь кадр — это фон, не чехол
        if rect < 0.45 or touches:
            continue
        score = area * rect
        if best is None or score > best[0]:
            best = (score, comp, area, [x / w, y / h, bw / w, bh / h])
    if best is None:
        return None, 0.0, [0.0, 0.0, 0.0, 0.0]
    return best[1], best[2], best[3]


def _foil(fr, bbox) -> float:
    """Доля жёлтой/золотой упаковки презерватива внутри рамки чехла (открыт ли чехол)."""
    import numpy as np
    L, a, b, chroma, hue = _lab(fr)
    h, w = L.shape
    x, y, bw, bh = bbox
    x0, y0 = int(max(0, (x - 0.05) * w)), int(max(0, (y - 0.05) * h))
    x1, y1 = int(min(w, (x + bw + 0.05) * w)), int(min(h, (y + bh + 0.05) * h))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    m = (b[y0:y1, x0:x1] > 38) & (L[y0:y1, x0:x1] > 45) & (hue[y0:y1, x0:x1] > 60) & (hue[y0:y1, x0:x1] < 105)
    return float(m.mean())


def _surroundings(fr, bbox):
    """Руки и фон: белые перчатки, кожа, бумага/серый/улица — по пикселям вне чехла и по краям кадра."""
    import cv2
    import numpy as np
    L, a, b, chroma, hue = _lab(fr)
    h, w = L.shape
    hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
    edge = np.zeros((h, w), bool)
    bw_ = max(2, w // 12)
    edge[:bw_], edge[-bw_:], edge[:, :bw_], edge[:, -bw_:] = True, True, True, True
    eL, eC, eS = float(L[edge].mean()), float(chroma[edge].mean()), float(hsv[..., 1][edge].mean())
    eVar = float(L[edge].std())
    white = float(((L > 82) & (chroma < 10)).mean())
    sk = (hsv[..., 0] < 25) & (hsv[..., 1] > 45) & (hsv[..., 1] < 175) & (hsv[..., 2] > 90) & (chroma > 12) & (L > 45)
    x, y, cw, ch_ = bbox                                   # коньячная кожа чехла похожа на кожу рук — чехол не считаем
    sk[int(max(0, y - 0.04) * h):int(min(1, y + ch_ + 0.04) * h), int(max(0, x - 0.04) * w):int(min(1, x + cw + 0.04) * w)] = False
    skin = float(sk.mean())
    # замеры на наших кадрах: бумага — светлый ровный край (L ≥ 80, разброс < 12); серый фон студии/перчаток —
    # L 60–80, почти без цвета; улица — цветной пёстрый край (C > 12 или насыщенность > 70)
    if eS > 70 or eC > 12:
        bg = "outdoor"
    elif eL >= 80 and eVar < 12:
        bg = "paper"
    elif eC < 9 and 55 <= eL < 82:
        bg = "grey"
    else:
        bg = "other"
    gloves = bg == "grey" and white > 0.08
    hands = "gloves" if gloves else ("bare" if skin > 0.035 else "none")
    return hands, bg


def label(frames: list[Path], hint: str | None = None, sharpness: float | None = None, two: bool = False) -> dict:
    import cv2
    import numpy as np
    from analyze import vision as vis
    imgs = [cv2.imread(str(p)) for p in frames]
    imgs = [im for im in imgs if im is not None]
    if not imgs:
        raise ValueError("нет кадров")
    mid = imgs[len(imgs) // 2]
    found = {}
    for col in ("black", "cognac"):
        found[col] = [_case(im, col) for im in imgs]
    area = {c: float(np.mean([f[1] for f in found[c]])) for c in found}
    vis_frames = {c: sum(1 for f in found[c] if f[1] >= 0.012) for c in found}
    both = False          # «оба цвета» по цвету не отличить от сумки/тени — без Claude не ставим (надёжнее)
    if max(area.values()) < 0.012:
        color = "none"
    else:
        color = "cognac" if area["cognac"] >= area["black"] * 0.8 else "black"
    c = color if color in ("black", "cognac") else "black"
    mid_case = found[c][len(imgs) // 2]
    bbox = mid_case[2] if mid_case[0] is not None else next((f[2] for f in found[c] if f[0] is not None), [0, 0, 0, 0])
    ratio = vis_frames[c] / len(imgs) if color != "none" else 0.0
    foils = [_foil(im, f[2]) if f[0] is not None else 0.0 for im, f in zip(imgs, found[c])]
    state = lambda x: "open" if x > 0.006 else "closed"
    start_state, end_state = state(foils[0]), state(foils[-1])
    shows_inside = max(foils) > 0.006
    cents = [(f[2][0] + f[2][2] / 2, f[2][1] + f[2][3] / 2) for f in found[c] if f[0] is not None]
    move = max((abs(p[0] - q[0]) + abs(p[1] - q[1]) for p in cents for q in cents), default=0.0)
    if start_state == "open" and end_state == "closed":
        action = "close"
    elif start_state == "closed" and end_state == "open":
        action = "open"
    elif move > 0.12:
        action = "carry"
    elif move > 0.04:
        action = "rotate"
    else:
        action = "static"
    hands, bg = _surroundings(mid, bbox)
    if hint:
        world = hint
    elif hands == "gloves":
        world = "gloves"
    elif bg == "outdoor":
        world = "street_hands"
    elif bg in ("paper", "grey") and hands == "none":
        world = "studio_paper"                                   # чистый фон без рук — студия
    else:
        world = "lifestyle_other"
    if world == "gloves" and hands == "none":
        hands = "gloves"
    if world == "street_hands" and hands == "none":
        hands = "bare"
    size = bbox[2] * bbox[3]
    hero = 4 + (2 if 0.03 <= size <= 0.3 else 0) + (2 if abs(bbox[0] + bbox[2] / 2 - 0.5) < 0.2 else 0) \
        + (1 if ratio >= 0.99 else 0) + (1 if shows_inside else 0)
    raw = {"case_visible_ratio": round(ratio, 3), "case_bbox": [float(x) for x in bbox], "color": "both" if both else color,
           "setting": SETTING.get(world, "other"), "action": action, "style_fit": ["premium"], "hero_score": min(10, hero),
           "notes": "auto (без Claude)", "world": world, "hands": hands,
           "background": {"outdoor": "outdoor", "paper": "paper", "grey": "grey"}.get(bg, "other"),
           "both_colors_in_frame": both, "shows_inside": shows_inside, "shows_profile": False,
           "start_state": start_state, "end_state": end_state, "focus_ok": True}
    out = vis.validate(raw)
    out["labeler"] = "auto"
    if two and out["shows_inside"]:
        out["two_visible"] = True                                 # подсказка владельца: видно оба презерватива
    return out
