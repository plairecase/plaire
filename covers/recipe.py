"""Рецепт обложки — источник уникальности (covers v3 §4).

Рецепт = значения шести осей «C-B-L-G-T-M», например «C1-B2-L2-G2-T1-M1»:
    C — кадрирование, B — фон, L — свет, G — графика, T — раскладка текста, M — настроение цвета.
Генератор перебирает все сочетания, отбрасывает несовместимые с кадром и текстом и повторы, остальные сортирует:
сначала значения, которые давно не встречались (порядок детерминирован seed).
"""
from __future__ import annotations

import itertools
import random

ORDER = "CBLGTM"
AXES = {
    "C": ("C1", "C2", "C3", "C4"),            # hero · macro · context · offset
    "B": ("B1", "B2", "B3", "B4", "B5"),      # natural · studio light · studio dark · tile · street night
    "L": ("L1", "L2", "L3", "L4", "L5"),      # soft key · light sweep · rim · spotlight · window
    "G": ("G0", "G1", "G2", "G3", "G4", "G5", "G6"),   # none · frame · callout · index · ring · measure · spec grid
    "T": ("T1", "T2", "T3", "T4", "T5"),      # top-left · center word · bottom card · side column · no text
    "M": ("M1", "M2", "M3", "M4"),            # warm paper · neutral white · deep night · stone
}
NAMES = {
    "C1": "hero", "C2": "macro", "C3": "context", "C4": "offset",
    "B1": "natural", "B2": "studio light", "B3": "studio dark", "B4": "tile", "B5": "street night",
    "L1": "soft key", "L2": "light sweep", "L3": "rim", "L4": "spotlight", "L5": "window",
    "G0": "none", "G1": "frame", "G2": "callout", "G3": "index", "G4": "ring", "G5": "measure", "G6": "spec grid",
    "T1": "top-left", "T2": "center word", "T3": "bottom card", "T4": "side column", "T5": "no text",
    "M1": "warm paper", "M2": "neutral white", "M3": "deep night", "M4": "stone",
}
# факты сайта — единственные подписи графики (G2 / G5 / G6)
SITE_FACTS = ("Eco-leather", "Holds 2", "Hidden magnetic closure", "Ultra-slim", "Looks like a mini wallet",
              "Cognac Brown", "Midnight Black")
# настроение цвета соответствует фону
MOOD_FOR = {"B1": ("M1", "M2", "M4"), "B2": ("M1", "M2"), "B3": ("M3",), "B4": ("M4",), "B5": ("M3",)}

RECENT_FULL = 30          # полный рецепт не повторяется в последних 30
DAY_MIN_DIFF = 3          # две обложки дня различаются минимум в 3 осях
RECENT_MIN_DIFF, RECENT_N = 2, 6   # с каждой из последних 6 — минимум в 2
MAX_RUN = 2               # одно значение оси — не чаще 2 раз подряд


def parse(s: str) -> dict:
    parts = s.split("-")
    return {p[0]: p for p in parts}


def fmt(r: dict) -> str:
    return "-".join(r[a] for a in ORDER)


def diff(a: dict | str, b: dict | str) -> int:
    a, b = (parse(a) if isinstance(a, str) else a), (parse(b) if isinstance(b, str) else b)
    return sum(1 for k in ORDER if a.get(k) != b.get(k))


def facts_of(cover: dict) -> list[str]:
    """Подписи-факты сценариста (`cover_fact`, несколько — через « · »); только факты сайта."""
    raw = (cover or {}).get("cover_fact") or ""
    out = [x.strip() for x in raw.split("·") if x.strip()]
    return [x for x in out if x in SITE_FACTS]


def why_not(r: dict, ctx: dict) -> str | None:
    """Причина, по которой рецепт не подходит кадру/тексту (None — подходит).

    ctx: clean_mask — маска чистая (IoU двух моделей ≥ 0.9); street — уличный или «карманный» кадр;
         dark_bg — тёмный фон кадра (ночь); words — слов в cover_text (0 — текста нет); facts — подписи-факты;
         series_n — номер в серии (для G3)."""
    C, B, L, G, T, M = (r[a] for a in ORDER)
    words = ctx.get("words", 0)
    facts = ctx.get("facts") or []
    if (T == "T5") != (words == 0):
        return "T5 — только без текста"
    if T == "T2" and (words > 2 or ctx.get("chars", 0) > 12):
        return "T2 — одно крупное слово"
    if T == "T4" and C != "C4":
        return "T4 — только с C4"
    if C == "C4" and T not in ("T4", "T1", "T5"):
        return "C4 отдаёт вторую половину кадра тексту"
    if C == "C1" and T == "T3":
        return "C1 (центр 0.50–0.58) закрыла бы плитка T3"
    if B in ("B2", "B3", "B4") and (not ctx.get("clean_mask") or ctx.get("street")):
        return "B2–B4 — только при чистой маске и не на улице/в кармане"
    if B == "B5" and not ctx.get("street"):
        return "B5 — для уличных кадров"
    if ctx.get("street") and B not in ("B1", "B5"):
        return "улица — только B1/B5"
    if ctx.get("color") == "black" and B == "B3" and L != "L3":
        return "чёрный чехол на тёмной студии — только с контровым светом L3 (иначе теряется)"
    if L == "L3" and B not in ("B3", "B5"):
        return "L3 — только B3/B5"
    if L == "L5" and B in ("B3", "B5"):
        return "L5 (тени жалюзи) — на светлом фоне"
    moods = ("M3",) if (B == "B1" and ctx.get("dark_bg")) else MOOD_FOR[B]
    if M not in moods:
        return f"{B} — настроение {'/'.join(moods)}"
    if G in ("G2", "G5") and not facts:
        return f"{G} — нужна подпись-факт сценариста"
    if G == "G5" and "Ultra-slim" not in facts:
        return "G5 — только для «Ultra-slim»"
    if G == "G6" and len(facts) < 2:
        return "G6 — 2–3 факта"
    if G == "G6" and T in ("T3", "T4"):
        return "G6 и текст делят одну зону"
    if G == "G3" and not ctx.get("series_n"):
        return "G3 — номер рубрики только у серий"
    if G == "G4":
        return "G4 — нет точки застёжки (магнит скрыт внутри, детектора нет)"
    return None


def unique_errors(r: dict, history: list[str], day: list[str]) -> list[str]:
    """Нарушения правил уникальности §4 (history — рецепты прошлых обложек, новые в конце)."""
    s = fmt(r)
    errs = []
    if s in history[-RECENT_FULL:]:
        errs.append(f"рецепт {s} был в последних {RECENT_FULL}")
    for d in day:
        if diff(r, d) < DAY_MIN_DIFF:
            errs.append(f"с обложкой дня {d} отличается меньше чем в {DAY_MIN_DIFF} осях")
    for h in history[-RECENT_N:]:
        if diff(r, h) < RECENT_MIN_DIFF:
            errs.append(f"с {h} отличается меньше чем в {RECENT_MIN_DIFF} осях")
    seq = [parse(h) for h in (history + day)[-MAX_RUN:]]
    if len(seq) == MAX_RUN:
        for a in ORDER:
            if all(x.get(a) == r[a] for x in seq):
                errs.append(f"{r[a]} уже {MAX_RUN} раза подряд")
    return errs


def generate(ctx: dict, history: list[str], day: list[str], seed: int, series: dict | None = None,
             exclude: set[str] | None = None, limit: int = 40) -> list[dict]:
    """Подходящие рецепты по убыванию предпочтения. series: {"T": "T1"} — серия держит ось T и G3 с номером."""
    rng = random.Random(seed)
    recent = [parse(h) for h in (history + day)[-12:]]
    out = []
    for combo in itertools.product(*(AXES[a] for a in ORDER)):
        r = dict(zip(ORDER, combo))
        if exclude and fmt(r) in exclude:
            continue
        if series and (r["T"] != series.get("T", r["T"]) or (ctx.get("series_n") and r["G"] != "G3")):
            continue
        if why_not(r, ctx) or unique_errors(r, history, day):
            continue
        # давно не встречавшиеся значения — раньше; недавние — штраф по свежести
        pen = sum((12 - i) / 12 for i, h in enumerate(reversed(recent)) for a in ORDER if h.get(a) == r[a])
        out.append((pen + rng.random() * 0.8, r))
    out.sort(key=lambda x: x[0])
    return [r for _, r in out[:limit]]
