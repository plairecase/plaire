"""Влияние профиля стиля референсов на монтаж (бриф 20.12, часть A4) — ТОЛЬКО при `config.json style.enabled_bonus`.

Пока флаг выключен (тень: 3 дня только отчёт), `bias_from` возвращает None и монтаж не меняется ни на кадр.
После слова владельца:
- длина планов сценария тянется к медиане профиля `avg_shot_s`, но не дальше ±30 % от текущей (`retime`: доли
  планов растягиваются или сжимаются, остаются целые доли и целые такты; не проходит проверку сценария — без
  изменений);
- первому плану с движением в подборе (agents/caster) — бонус пропорционально `motion_first_2s` профиля.
Жёсткие правила владельца главнее профиля: чехол в кадре большую часть времени, один стиль текста, без фильтров,
свет как есть — профиль их не трогает (яркость, насыщенность и громкость только в отчёте).
"""
from __future__ import annotations

LOOP_ROLES = ("loop", "a_hard_stop_loop")


def bias_from(cfg: dict, profile: dict | None) -> dict | None:
    """Поправки монтажа из профиля; None — флаг выключен или профиля нет («рано»)."""
    sc = cfg.get("style") or {}
    if not sc.get("enabled_bonus") or not profile or profile.get("status") != "ok":
        return None
    pm = profile.get("metrics") or {}
    b = sc.get("bonus") or {}
    out: dict = {"shot_clamp": float(b.get("shot_clamp", 0.3))}
    if (pm.get("avg_shot_s") or {}).get("median"):
        out["avg_shot_s"] = float(pm["avg_shot_s"]["median"])
    if (pm.get("motion_first_2s") or {}).get("median") is not None:
        m = float(pm["motion_first_2s"]["median"])
        out["motion_first_2s"] = m
        out["motion_bonus"] = round(min(float(b.get("motion_max", 3.0)), float(b.get("motion_per_pct", 0.1)) * m), 2)
    return out if len(out) > 1 else None


def first_motion_bonus(bias: dict | None, s_vision: dict) -> float:
    """Добавка к оценке первого плана: с движением (действие или руки) — +бонус профиля, статичный — −половина."""
    if not bias or not bias.get("motion_bonus"):
        return 0.0
    moving = s_vision.get("action") not in (None, "static") or s_vision.get("hands") in ("bare", "gloves")
    return float(bias["motion_bonus"]) * (1.0 if moving else -0.5)


def _spread(spans: list[int], total: int) -> list[int] | None:
    """Распределить total долей пропорционально spans (≥ 1 на план), метод наибольших остатков."""
    s = sum(spans)
    if total < len(spans) or s <= 0:
        return None
    raw = [x * total / s for x in spans]
    out = [max(1, int(r)) for r in raw]
    left = total - sum(out)
    order = sorted(range(len(spans)), key=lambda i: raw[i] - int(raw[i]), reverse=True)
    i = 0
    while left > 0:
        out[order[i % len(order)]] += 1
        left -= 1
        i += 1
    while left < 0:                                       # перебор из-за «≥ 1»: снимаем с самых длинных
        j = max(range(len(out)), key=lambda k: out[k])
        if out[j] <= 1:
            return None
        out[j] -= 1
        left += 1
    return out


def retime(script: dict, unit: float, target_avg_s: float, clamp: float = 0.3, validate=None) -> tuple[dict, str | None]:
    """Сценарий с долями планов, растянутыми к целевой длине плана. → (сценарий, заметка или None).
    Сдвиг не больше ±clamp от текущей длины, итог — целые такты (кратно 4 долям); луп не трогаем.
    Не проходит `validate(script, unit)` (время чтения, мин. длина бита, 6–15 с) — исходный сценарий."""
    beats = script.get("beats") or []
    if not beats or not target_avg_s or unit <= 0:
        return script, None
    spans = [b["beats"][1] - b["beats"][0] + 1 for b in beats]
    n_all = sum(spans)
    cur = n_all * unit / len(beats)
    f = max(1.0 - clamp, min(1.0 + clamp, float(target_avg_s) / cur))
    fixed = [i for i, b in enumerate(beats) if b.get("role") in LOOP_ROLES]
    free = [i for i in range(len(beats)) if i not in fixed]
    if not free:
        return script, None
    # целые такты (кратно 4 долям) строго в пределах ±clamp; ближайший к цели; не прошёл проверку — следующий ближе
    # к исходной длине (меньший сдвиг). Цель в пределах такта от исходной длины — ничего не меняем.
    lo, hi, target = n_all * (1.0 - clamp), n_all * (1.0 + clamp), n_all * f
    opts = [t for t in range(4, int(hi) + 1, 4) if lo - 1e-9 <= t <= hi + 1e-9]
    if not opts:
        return script, None
    want = min(opts, key=lambda t: (abs(t - target), abs(t - n_all)))
    if want == n_all:
        return script, None
    tries = sorted((t for t in opts if (t - n_all) * (want - n_all) > 0 and abs(t - n_all) <= abs(want - n_all)),
                   key=lambda t: -abs(t - n_all))
    for total in tries:
        rest = total - sum(spans[i] for i in fixed)
        new_free = _spread([spans[i] for i in free], rest)
        if not new_free:
            continue
        new_spans = list(spans)
        for i, v in zip(free, new_free):
            new_spans[i] = v
        k, nb = 1, []
        for b, v in zip(beats, new_spans):
            nb.append({**b, "beats": [k, k + v - 1]})
            k += v
        cand = {**script, "beats": nb}
        if validate is not None and validate(cand, unit):
            continue
        return cand, (f"стиль референсов: доли {n_all} → {total} (план в среднем {cur:.2f} → "
                      f"{total * unit / len(beats):.2f} с, профиль {float(target_avg_s):.2f} с)")
    return script, None
