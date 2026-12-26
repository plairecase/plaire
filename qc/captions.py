"""Проверки подписей (обновление 01, раздел 2): ничего не обрезаем, повторы не пропускаем.

* Длина — по графемам (то, что человек видит как один символ: 👍🏽, 🇪🇺, «é» из двух кодов), не по байтам.
  Длиннее лимита — подпись возвращается сценаристу; код её не режет.
* Подписи и закреплённые комментарии роликов одного дня и последних 10 роликов не совпадают
  (похожесть текста без хэштегов ниже порога).
"""
from __future__ import annotations

import difflib
import re
import unicodedata

LIMITS = {"tiktok": 2200, "instagram": 2200, "pinned_comment": 150}
SIMILAR = 0.8                      # похожесть ≥ 0.8 — это повтор

_ZWJ, _VS = "‍", ("︎", "️")


def graphemes(text: str) -> int:
    """Число графем: склеиваем комбинирующие знаки, вариационные селекторы, ZWJ-последовательности,
    модификаторы тона кожи и пары региональных индикаторов (флаги)."""
    try:
        import regex                                   # если установлен — точный \\X
        return len(regex.findall(r"\X", text))
    except ImportError:
        pass
    n, prev_zwj, ri_open = 0, False, False
    for ch in text:
        cp = ord(ch)
        joins = (unicodedata.combining(ch) or ch in _VS or ch == _ZWJ or 0x1F3FB <= cp <= 0x1F3FF
                 or prev_zwj or unicodedata.category(ch) == "Me")
        if 0x1F1E6 <= cp <= 0x1F1FF:                    # флаг = 2 региональных индикатора
            if ri_open:
                ri_open = False
                prev_zwj = False
                continue
            ri_open = True
        else:
            ri_open = False
        if not joins:
            n += 1
        prev_zwj = ch == _ZWJ
    return n


def too_long(caps: dict) -> list[str]:
    return [f"подпись {k}: {graphemes(v)} символов > {LIMITS[k]} — вернуть сценаристу (не обрезаем)"
            for k, v in caps.items() if k in LIMITS and v and graphemes(v) > LIMITS[k]]


def _norm(text: str) -> str:
    """Первая фраза описания: строки «что это и где купить» и хэштеги у всех роликов из одного набора — это не повтор."""
    first = next((ln for ln in (text or "").splitlines() if ln.strip()), "")
    t = re.sub(r"#\w+|(?i:\bplaire\.eu\b)", " ", first, flags=re.UNICODE).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w€ ]+", " ", t, flags=re.UNICODE)).strip()


def similarity(a: str, b: str) -> float:
    a_, b_ = _norm(a), _norm(b)
    if not a_ or not b_:
        return 0.0
    return round(difflib.SequenceMatcher(None, a_, b_).ratio(), 3)


def repeats(caps: dict, others: list[dict], label: str = "",
            keys: tuple = ("tiktok", "instagram", "pinned_comment")) -> list[str]:
    """caps / others — {"tiktok", "instagram", "pinned_comment"}; → ошибки «повтор подписи» (каждая — один раз)."""
    out = []
    for o in others:
        for k in keys:
            s = similarity(caps.get(k) or "", o.get(k) or "")
            msg = f"подпись {k} похожа на {o.get('_where', label) or 'прошлый ролик'} ({s:.2f} ≥ {SIMILAR})"
            if s >= SIMILAR and msg not in out:
                out.append(msg)
    return out
