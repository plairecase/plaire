"""Числа на экране — словами (владелец 22.12: «Не надо цифры!»).

`spell("Fits 2.")` → «Fits two.», `spell("2 on board.")` → «Two on board.»; цена — «twenty-nine euros». Что словами не
читается (время, дроби, артикулы, хэштеги), остаётся как было: такую надпись находит `digits`, и сценарий агентов с ней
не проходит (agents/checks). Перевод идёт на входе в монтаж (planner/script_video.build) — цифре неоткуда взяться, кто
бы ни написал текст: шаблон, запас, сценарист или правка режиссёра. Факты проверяются до перевода: придуманную цену или
скидку qc/text_check узнаёт по цифрам.
"""
from __future__ import annotations

import re

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_NUM = re.compile(r"(?<![\w#@.,:/€-])(?P<pre>€\s?)?(?P<n>\d{1,2})(?P<post>\s?[€%])?(?![\w:/€%]|[.,]\d)")
SPELLED = ("on_screen", "hook_backup")


def word(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return _TENS[n // 10 - 2] + (f"-{_ONES[n % 10]}" if n % 10 else "")


def spell(text: str) -> str:
    """Числа до 99 — словами; в начале фразы — с большой буквы."""
    def one(m: re.Match) -> str:
        n, sign = int(m["n"]), (m["pre"] or "") + (m["post"] or "")
        w = word(n) + (" percent" if "%" in sign else (" euro" if n == 1 else " euros") if "€" in sign else "")
        before = text[:m.start()].rstrip(" /*\n")
        return w[:1].upper() + w[1:] if not before or before[-1] in ".!?…" else w
    return _NUM.sub(one, text or "")


def digits(text: str) -> bool:
    return bool(re.search(r"\d", text or ""))


def script(sc: dict) -> dict:
    """Все экранные тексты сценария — без цифр (хук, запасной хук, надписи битов)."""
    fix = lambda d: {k: spell(v) if k in SPELLED and isinstance(v, str) else v for k, v in d.items()}   # noqa: E731
    hook = sc.get("hook") or {}
    return {**fix(sc), "beats": [fix(b) for b in sc.get("beats") or []],
            **({"hook": {**hook, "text": [spell(t) for t in hook.get("text") or []]}} if hook else {}),
            **({"hook_options": [spell(t) for t in sc["hook_options"]]} if sc.get("hook_options") else {})}
