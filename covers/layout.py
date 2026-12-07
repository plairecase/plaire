"""Раскладка текста и графики обложки (covers v3 §4 T/G, §6).

Текст пишет только сценарист: `cover_text` (акцентное слово — `*так*`, перенос — « / »), `cover_eyebrow`,
`cover_fact` (факты сайта через « · »). Здесь текст не придумывается и не сокращается — только переносится по
ширине; размеры считаются по тому же шрифту TikTok Sans, которым рисует Remotion.
Безопасные зоны: текст x 120–960, y 270–1248, ниже y 840 — до x 780 (кнопки TikTok справа).
Контраст текста к реальному фону под ним ≥ 4.5:1; не хватает — мягкий градиент под текстом (не плашка).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

W, H = 1080, 1920
FONTS = Path(__file__).resolve().parent.parent / "remotion" / "public" / "fonts"
X0, X1, Y0, Y1, RAIL_Y, RAIL_X = 120, 960, 270, 1248, 840, 780
INK, MUTED, COGNAC, TAN, WHITE = "#121212", "#5C5853", "#7D3617", "#C27F61", "#FFFFFF"
SURFACE = "#FFFFFF"
TRACK_HEAD, TRACK_EYE = -0.02, 0.22


class NoRoom(Exception):
    pass


@lru_cache(maxsize=None)
def _font(weight: int, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / f"TikTokSans-{weight}-normal.ttf"), size)


def text_w(s: str, size: int, weight: int = 500, track: float = TRACK_HEAD) -> float:
    return _font(weight, size).getlength(s) + track * size * max(0, len(s) - 1)


def parse(text: str) -> list[list[dict]]:
    """«Keep them / *flat*.» → строки из слов {t, accent}. Перенос « / » сценариста — обязательный."""
    out = []
    for seg in text.split(" / "):
        words = []
        for w in seg.split():
            acc = w.startswith("*") and "*" in w[1:]
            words.append({"t": w.replace("*", ""), "accent": acc})
        out.append(words)
    return out


def plain(text: str) -> str:
    return " ".join(w["t"] for ln in parse(text) for w in ln)


def wrap(text: str, size: int, width: float, weight: int = 500) -> list[list[dict]] | None:
    lines = []
    for seg in parse(text):
        cur: list[dict] = []
        for w in seg:
            trial = " ".join(x["t"] for x in cur + [w])
            if cur and text_w(trial, size, weight) > width:
                lines.append(cur)
                cur = [w]
            else:
                cur.append(w)
        if cur:
            lines.append(cur)
    if any(text_w(" ".join(x["t"] for x in ln), size, weight) > width for ln in lines):
        return None                                       # одно слово шире колонки
    return lines


def fit(text: str, sizes: range, width: float, max_lines: int) -> tuple[int, list] | None:
    for sz in sizes:
        ln = wrap(text, sz, width)
        if ln and len(ln) <= max_lines:
            return sz, ln
    return None


def _item(kind, lines, x, y, size, weight=500, track=TRACK_HEAD, lh=1.04, align="left", upper=False, width=None):
    widths = [text_w(" ".join(w["t"] for w in ln), size, weight, track) for ln in lines]
    w = max(widths) if widths else 0
    h = round(size * lh * len(lines))
    left = x - w / 2 if align == "center" else x
    return {"kind": kind, "lines": lines, "x": round(x), "y": round(y), "size": size, "weight": weight,
            "track": track, "lh": lh, "align": align, "upper": upper,
            "rect": [round(left), round(y), round(w), h], "width": width}


def _eyebrow(s: str, x, y, size=28, align="left", width=840.0):
    s = s.upper()
    parts = [s]
    if text_w(s, size, 500, TRACK_EYE) > width:          # узкая колонка — перенос по « · »
        parts = [p.strip() for p in s.split("·")]
        parts = [p + (" ·" if i < len(parts) - 1 else "") for i, p in enumerate(parts)]
    lines = [[{"t": p, "accent": False}] for p in parts]
    if any(text_w(p, size, 500, TRACK_EYE) > width for p in parts):
        raise NoRoom("eyebrow не помещается")
    return _item("eyebrow", lines, x, y, size, 500, TRACK_EYE, 1.25, align, True)


def in_safe(rect) -> bool:
    x, y, w, h = rect
    if x < X0 - 1 or x + w > X1 + 1 or y < Y0 - 1 or y + h > Y1 + 1:
        return False
    return not (y + h > RAIL_Y and x + w > RAIL_X + 1)


def text_layout(T: str, cover: dict, case_side: str = "right") -> dict:
    """Текст по раскладке T. → {"items": [...], "card": rect | None, "bottom": низ текста сверху (px)}."""
    text = (cover or {}).get("cover_text", "").strip()
    eyebrow = (cover or {}).get("cover_eyebrow", "").strip()
    items, card = [], None
    if T == "T5" or not text:
        return {"items": [], "card": None, "bottom": 0}
    if T == "T1":
        y = Y0
        if eyebrow:
            e = _eyebrow(eyebrow, X0, y)
            items.append(e)
            y += e["rect"][3] + 18
        f = fit(text, range(112, 71, -4), X1 - X0, 3)
        if not f:
            raise NoRoom("T1: заголовок не помещается")
        items.append(_item("head", f[1], X0, y, f[0]))
    elif T == "T2":
        if len(plain(text).split()) > 2:
            raise NoRoom("T2 — одно крупное слово")
        y = Y0 + 30
        if eyebrow:
            e = _eyebrow(eyebrow, W / 2, y, align="center")
            items.append(e)
            y += e["rect"][3] + 14
        f = fit(text, range(230, 139, -10), X1 - X0, 1)
        if not f:
            raise NoRoom("T2: слово не помещается")
        items.append(_item("head", f[1], W / 2, y, f[0], lh=1.0, align="center"))
    elif T == "T3":
        pad, cw = 44, RAIL_X - X0
        inner = cw - 2 * pad
        f = fit(text, range(84, 55, -4), inner, 3)
        if not f:
            raise NoRoom("T3: заголовок не помещается в плитку")
        e = _eyebrow(eyebrow, X0 + pad, 0, size=24, width=inner) if eyebrow else None
        head_h = round(f[0] * 1.04 * len(f[1]))
        ch = pad + (e["rect"][3] + 16 if e else 0) + head_h + pad
        cy = Y1 - ch
        y = cy + pad
        if e:
            e = _eyebrow(eyebrow, X0 + pad, y, size=24, width=inner)
            e["on_card"] = True
            items.append(e)
            y += e["rect"][3] + 16
        h = _item("head", f[1], X0 + pad, y, f[0])
        h["on_card"] = True
        items.append(h)
        card = [X0, cy, cw, ch]
    elif T == "T4":
        colw = 350
        x = X0 if case_side == "right" else X1 - colw
        y = 470
        if eyebrow:
            e = _eyebrow(eyebrow, x, y, size=24, width=colw)
            items.append(e)
            y += e["rect"][3] + 16
        f = fit(text, range(80, 51, -4), colw, 4)
        if not f:
            raise NoRoom("T4: заголовок не помещается в колонку")
        items.append(_item("head", f[1], x, y, f[0]))
    for it in items:
        if not in_safe(it["rect"]):
            raise NoRoom(f"{T}: текст вне безопасной зоны {it['rect']}")
    bottom = 0 if T in ("T3", "T4") else max(it["rect"][1] + it["rect"][3] for it in items)
    return {"items": items, "card": card, "bottom": bottom}


def _overlap(a, b, m=24) -> bool:
    return not (a[0] + a[2] + m <= b[0] or b[0] + b[2] + m <= a[0] or a[1] + a[3] + m <= b[1] or b[1] + b[3] + m <= a[1])


def graphics(G: str, case_box, case_mask, facts: list[str], series_n, taken: list) -> list[dict]:
    """Графика (не больше одного элемента оси G; с плиткой T3 — не больше двух на обложке)."""
    bx, by, bw, bh = case_box
    out: list[dict] = []
    if G == "G0":
        return out
    if G == "G1":
        return [{"type": "frame", "inset": 48, "stroke": 2}]
    if G == "G3":
        # номер выглядывает из-за верхнего левого угла чехла (8 % непрозрачности)
        txt = f"№ {series_n}"
        size = 200
        w = text_w(txt, size, 300)
        x = max(60, bx - w * 0.35)
        return [{"type": "index", "text": txt, "x": round(x), "y": round(by - size * 0.55), "size": size,
                 "opacity": 0.08, "behind": True}]
    label_size = 30
    lh = round(label_size * 1.2)

    def free(rect, extra=()):
        return in_safe(rect) and not any(_overlap(rect, t) for t in list(taken) + list(extra))

    def on_case(px, py) -> bool:
        x0, y0 = int(px) - 4, int(py) - 4
        return (case_mask[max(0, y0):y0 + 8, max(0, x0):x0 + 8] > 0.5).mean() > 0.9

    if G == "G2":
        fact = facts[0]
        lw = text_w(fact, label_size)
        opts = []
        for fy in (0.3, 0.5, 0.7, 0.2, 0.8):               # сбоку: горизонтальная линия
            ly = by + bh * fy
            opts.append(("right", bx + bw + 70, ly, bx + bw * 0.8, ly))
            opts.append(("left", bx - 70 - lw, ly, bx + bw * 0.2, ly))
        for fx in (0.3, 0.7, 0.5):                          # сверху / снизу: вертикальная линия
            px = bx + bw * fx
            opts.append(("up", px - lw / 2, by - 110, px, by + bh * 0.18))
            opts.append(("down", px - lw / 2, by + bh + 110 - lh, px, by + bh * 0.82))
        for kind, lx, ly, px, py in opts:
            rect = [round(lx), round(ly - lh / 2), round(lw), lh]
            if not free(rect) or not on_case(px, py):
                continue
            if kind in ("right", "left"):
                end = [round(lx - 14 if kind == "right" else lx + lw + 14), round(py)]
            else:
                end = [round(px), round(ly + lh / 2 + 8 if kind == "up" else ly - lh / 2 - 8)]
            return [{"type": "callout", "dot": [round(px), round(py)], "end": end, "label": fact, "lx": rect[0],
                     "ly": rect[1], "size": label_size, "rect": rect,
                     "dot_rect": [round(px) - 10, round(py) - 10, 20, 20]}]
        raise NoRoom("G2: нет места под выноску")
    if G == "G5":
        fact = "Ultra-slim"
        lw = text_w(fact, label_size)
        for side in ("right", "left"):
            x = bx + bw + 44 if side == "right" else bx - 44
            line = [round(x) - 8, round(by), 16, round(bh)]
            lx = x - lw + 8 if side == "right" else x - 8      # подпись над верхней засечкой, к линии
            rect = [round(lx), round(by - 22 - lh), round(lw), lh]
            if not (X0 <= x <= (RAIL_X if by + bh > RAIL_Y else X1)) or not free(rect) or not free(line):
                continue
            return [{"type": "measure", "x": round(x), "y0": round(by), "y1": round(by + bh), "label": fact,
                     "lx": rect[0], "ly": rect[1], "size": label_size, "rect": rect, "line_rect": line}]
        raise NoRoom("G5: нет места под линию размера")
    if G == "G6":
        rows = facts[:3]
        rh, gw = 66, RAIL_X - X0
        hgt = rh * len(rows)
        for y in list(range(Y1 - hgt, Y0 - 1, -20)):
            rect = [X0, y, gw, hgt]
            if free(rect):
                return [{"type": "grid", "x": X0, "y": y, "w": gw, "rows": rows, "row_h": rh, "size": label_size,
                         "rect": rect}]
        raise NoRoom("G6: нет места под спецификацию")
    raise NoRoom(f"{G}: нет такой графики")


# ---------------------------------------------------------------- контраст
def _lum(rgb):
    import numpy as np
    c = rgb / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def _hex(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def contrast_min(img_bgr, rect, colors: list[str]) -> float:
    """Худший контраст текста к фону под прямоугольником (5 % самых неудачных пикселей фона)."""
    import numpy as np
    x, y, w, h = [int(v) for v in rect]
    patch = img_bgr[max(0, y):y + h, max(0, x):x + w][..., ::-1].reshape(-1, 3).astype(np.float32)
    if not len(patch):
        return 21.0
    lb = _lum(patch)
    worst = 21.0
    for c in colors:
        lt = float(_lum(np.array(_hex(c), np.float32)[None])[0])
        bg = np.percentile(lb, 95) if lt >= 0.5 else np.percentile(lb, 5)   # худший пиксель фона для этого цвета
        hi, lo = max(lt, bg), min(lt, bg)
        worst = min(worst, (hi + 0.05) / (lo + 0.05))
    return float(worst)


def colors_for(img_bgr, rect) -> dict:
    """Цвет текста по реальному фону: ink на светлом, белый на тёмном; акцент cognac / tan."""
    import numpy as np
    x, y, w, h = [int(v) for v in rect]
    patch = img_bgr[max(0, y):y + h, max(0, x):x + w][..., ::-1].reshape(-1, 3).astype(np.float32)
    light = float(_lum(patch).mean()) > 0.3 if len(patch) else True
    return {"color": INK if light else WHITE, "accent": COGNAC if light else TAN,
            "muted": MUTED if light else "#E7E2DA", "light": light}


def scrim(img_bgr, rect, fg, light: bool, strength: float):
    """Мягкий локальный градиент под текстом (не плашка): высветление к paper или затемнение к ink."""
    import cv2
    import numpy as np
    m = np.zeros(img_bgr.shape[:2], np.float32)
    x, y, w, h = [int(v) for v in rect]
    cv2.rectangle(m, (x - 40, y - 30), (x + w + 40, y + h + 30), 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), 46) * strength * (1 - fg)
    target = np.array((0xF0, 0xF4, 0xF5) if light else (0x12, 0x12, 0x12), np.float32)
    out = img_bgr.astype(np.float32) * (1 - m[..., None]) + target * m[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def ensure_contrast(img_bgr, fg, items: list[dict], log=print):
    """Цвета текста и проверка контраста ≥ 4.5:1; при нехватке — градиент под текстом. → (img, [(kind, ratio)])."""
    ratios = []
    for it in items:
        if it.get("on_card"):
            it.update(color=INK, accent=COGNAC, muted=MUTED)
            ratios.append((it["kind"], 15.0))
            continue
        c = colors_for(img_bgr, it["rect"])
        it.update(color=c["color"], accent=c["accent"], muted=c["muted"])
        cols = [c["muted"] if it["kind"] == "eyebrow" else c["color"]]
        if any(w["accent"] for ln in it["lines"] for w in ln):
            cols.append(c["accent"])
        r = contrast_min(img_bgr, it["rect"], cols)
        k = 0.25
        while r < 4.5 and k <= 0.75:
            img_bgr = scrim(img_bgr, it["rect"], fg, c["light"], k)
            r = contrast_min(img_bgr, it["rect"], cols)
            it["scrim"] = k
            k += 0.1
        if r < 4.5:
            raise NoRoom(f"контраст «{it['kind']}» {r:.1f} < 4.5 даже с градиентом")
        ratios.append((it["kind"], round(r, 2)))
    return img_bgr, ratios
