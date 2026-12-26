"""Строки надписи рвутся по смыслу, а не там, где кончилось место.

Проба 27.12 (24.12): хук встал как «Park date: where / is the condom?» — первая строка обрывалась посреди вопроса, а развязка
«Nobody will / know.» оставляла внизу одно короткое слово, хотя вся помещается в строку. Правила — как у субтитров: перенос
после знака препинания, не после артикля, предлога, «is», «will» или вопросительного слова, без одинокого хвоста; удачный
перенос автора остаётся. Не помещается хорошая разбивка в обычном размере — весь ролик набран чуть мельче (SIZES): размер у всех
надписей ролика один. Работает на входе в монтаж (planner/script_video.build): слова не меняются, только строки.
"""
from __future__ import annotations

import re

from agents.beats import _LAYOUT_FONT, REAL, _text_w

BIG, WIDTH, TRACK = _LAYOUT_FONT["L1"]
SIZES = range(BIG, 81, -2)           # px; мельче — уже заметно другой ролик
GAP = 0.22                           # отступ после каждого слова, em (MotionText)
SPARE = 4                            # px
GLUE = set("a an the my your our his her their its to of no not".split())                    # всегда вместе со следующим словом
SOFT = set("and or but so if than that because in on at for from with by as into about per is are was were be am do does did can could "
           "will would should may must where what who how why when which i you he she it we they".split())
HALF = {"have", "has", "had"}        # то ли сказуемое, то ли вспомогательный глагол
BAD = 2.0                            # с такой ценой перенос режет фразу — пробуем размер поменьше
HOOK = range(136, BIG, -4)           # хук крупнее остальных надписей: первая строка останавливает (владелец 24.12)


def width(words: list[str], px: float) -> float:
    """Ширина строки, как её ставит браузер: слова и отступ после каждого."""
    return sum(REAL["L1"] * _text_w(w, px, TRACK) + GAP * px for w in words)


def _bare(w: str) -> str:
    return re.sub(r"[^\w']", "", w).lower().split("'")[0]


def _stop(w: str) -> bool:
    return w[-1:] in tuple(".,:;?!—…")


def price(words: list[str], cut: int, px: float, own: int | None = None) -> float:
    """Насколько плох перенос после cut слов: 0 — по смыслу; own — где перенёс автор."""
    a, b = words[:cut], words[cut:]
    p = 0.6 * abs(width(a, px) - width(b, px)) / WIDTH - (0.5 if cut == own else 0.0)
    if _stop(a[-1]):
        return p
    if _bare(a[-1]) == "condom" and _bare(b[0]) in ("case", "cases"):       # название вещи — одним куском (владелец 26.12)
        p += 3.0
    p += 3.0 if _bare(a[-1]) in GLUE else 2.0 if _bare(a[-1]) in SOFT else 1.0 if _bare(a[-1]) in HALF else 0.0
    p += 1.5 if any(map(_stop, a[:-1])) or any(map(_stop, b[:-1])) else 0.0     # рядом есть настоящая пауза, а рвём не по ней
    return p + (1.0 if len(b) == 1 and len(_bare(b[0])) <= 5 else 0.0)


def split(text: str, px: float = BIG) -> tuple[float, str] | None:
    """Лучшая разбивка на одну-две строки этим размером: (цена, текст с « / »). None — не помещается."""
    parts = [p.split() for p in str(text or "").split("/")]
    words, room = [w for p in parts for w in p], WIDTH - SPARE
    own = len(parts[0]) if len(parts) == 2 and parts[0] and parts[1] else None
    got = [(0.0, " ".join(words))] if words and width(words, px) <= room else []
    got += [(price(words, k, px, own), f"{' '.join(words[:k])} / {' '.join(words[k:])}") for k in range(1, len(words))
            if width(words[:k], px) <= room and width(words[k:], px) <= room]
    return min(got) if got else None


def fit(texts: list[str]) -> tuple[list[str], int]:
    """Надписи ролика по смыслу и их общий размер: самый крупный, при котором ни одну фразу не режет. Что не помещается в две
    строки ни в каком размере — как было."""
    best = None
    for px in SIZES:
        got = [split(t, px) if t else (0.0, t) for t in texts]
        bad = (sum(g is None for g in got), max(0.0, *(g[0] for g in got if g), 0.0))
        if best is None or bad[0] < best[0][0] or (bad[0] == best[0][0] and best[0][1] >= BAD and bad[1] < min(BAD, best[0][1])):
            best = bad, px, got
    _, px, got = best
    return [t if g is None else g[1] for t, g in zip(texts, got)], px


def hooks(text: str) -> list[tuple[int, str]]:
    """Крупные наборы хука — [(px, строки)], от самого крупного: одна-две строки, и перенос не хуже обычного."""
    base = split(text)
    lim = max(0.8, base[0] + 0.3) if base else BAD
    return [(px, got[1]) for px in HOOK if (got := split(text, px)) and got[0] <= min(lim, BAD)]


def script(sc: dict) -> dict:
    """Сценарий со строками по смыслу; type_px — размер надписей, если он не обычный."""
    beats, hook = sc.get("beats") or [], (sc.get("hook") or {}).get("text")
    if sc.get("locked_text") or not beats:
        return sc
    texts, px = fit([b.get("on_screen") or "" for b in beats])
    out = {**{k: v for k, v in sc.items() if k != "type_px"}, **({"type_px": px} if px != BIG else {}),
           "beats": [{**b, "on_screen": t} if t else b for b, t in zip(beats, texts)]}
    if hook and (beats[0].get("on_screen") or "") == (" / ".join(hook) if isinstance(hook, list) else hook):
        out["hook"] = {**sc["hook"], "text": texts[0] if isinstance(hook, str) else [texts[0]] if len(hook) == 1 else texts[0].split(" / ")}
    return out
