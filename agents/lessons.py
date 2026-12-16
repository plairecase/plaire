"""Обучение монтажёра на своих ошибках (владелец 16.12: «обучи систему до профессионального монтажёра, кредиты
не трать»). Проверка Claude (одна на ролик) пишет, что не прошло, в `_autoedit_state/editor_lessons.json`;
здесь — доля каждой ошибки за последние ролики. Подбор кадров (agents/caster) усиливает то, что лечит частые
ошибки: статичный первый план, пустой фон, чехол мелко. Новых вызовов Claude нет — учится на уже оплаченных.
"""
from __future__ import annotations

WINDOW = 14                       # последних проверенных роликов
MIN_ITEMS = 3                     # меньше — рано делать выводы


def rates(items: list[dict]) -> dict[str, float]:
    last = [x for x in items if isinstance(x, dict)][-WINDOW:]
    if len(last) < MIN_ITEMS:
        return {}
    out: dict[str, float] = {}
    for x in last:
        for k in set(x.get("failed") or []):
            out[k] = out.get(k, 0.0) + 1
    return {k: round(v / len(last), 2) for k, v in sorted(out.items(), key=lambda kv: -kv[1])}


def shot_bonus(lessons: dict, s_vision: dict, first: bool, w9: float | None) -> float:
    """Добавка к оценке плана по урокам. Всегда (правило монтажёра): первый план — с действием.
    Чем чаще ошибка в последних роликах, тем сильнее поправка."""
    b = 0.0
    act = s_vision.get("action")
    moving = act not in (None, "static") or s_vision.get("hands") in ("bare", "gloves")
    if first:
        b += (0.6 + 2.0 * lessons.get("first_2s_has_motion", 0.0)) * (1 if moving else -1)
        if lessons.get("first_frame_explains_product") and s_vision.get("start_state") in ("open", "opening"):
            b += 2.0 * lessons["first_frame_explains_product"]
    empty = max(lessons.get("empty_background_ratio", 0.0), lessons.get("looks_cheap", 0.0))
    if empty and w9 is not None:
        b += 1.5 * empty * (1 if 0.35 <= w9 <= 0.65 else -1 if w9 < 0.25 else 0)
    if lessons.get("case_visible") and (s_vision.get("case_visible_ratio") or 0) < 0.8:
        b -= 2.0 * lessons["case_visible"]
    return b
