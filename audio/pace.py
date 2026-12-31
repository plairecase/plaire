"""Характер куска музыки: спокойный, средний или энергичный — и какой под него ролик.

Бриф владельца 31.12: «если более спокойная музыка, то более спокойный темп видео». До этого быстрый трек давал ту же
нарезку, что и медленный. Одного темпа мало: 140 ударов в минуту с редкими мягкими ударами звучат спокойно. Поэтому
складываем атаки в секунду, темп, долю ударных, бас и перепад громкости — по тому куску, который играет в ролике, из карты
трека (audio/accents). Границы и числа ролика — в config.json → music.pace; здесь то, что действует без них.
"""
from __future__ import annotations

KINDS = ("calm", "medium", "energetic")
RU = {"calm": "спокойный", "medium": "средний", "energetic": "энергичный"}
# обычное значение и разброс у 29 треков владельца (31.12), вес в сумме
REF = {"hits": (4.0, 1.9, 0.40), "bpm": (107.0, 22.0, 0.25), "perc": (0.21, 0.09, 0.25), "low": (0.62, 0.19, 0.05),
       "swing": (2.0, 1.6, -0.05)}
EDGES = (-0.35, 0.3)           # ниже первой — спокойный, выше второй — энергичный (примерно трети папки Music)
FEW = 0.7                      # атак на долю меньше — счёт идёт вдвое медленнее
# total_s — длина ролика, first_s — первая склейка, shots — планов не больше, cuts — где режем (bar — первая доля такта, beat —
# 1-я и 3-я, accent — любая доля с акцентом), blur — наезд со смазом на склейке в другое место (null — как всегда), push —
# наезд за план, whoosh — «вжух» склеек
RULES = {
    "calm": {"total_s": [9.5, 10.9], "first_s": [2.4, 3.2], "shots": 4, "cuts": "bar", "blur": False, "push": 1.04, "whoosh": False},
    "medium": {},
    "energetic": {"total_s": [7.2, 9.0], "first_s": [1.85, 2.2], "shots": 6, "cuts": "accent", "blur": True, "push": 1.075, "whoosh": True},
}
WISH = {"slow": "calm", "medium": "medium", "fast": "energetic"}          # поле pace сценариста → какой трек он ищет


def on(cfg: dict | None, trial: bool) -> bool:
    """Включено ли: enabled — везде; preview — только в пробах (videos.yml, preview:try:…), в ролики по датам не попадает."""
    return bool((cfg or {}).get("enabled") or (trial and (cfg or {}).get("preview")))


def settings(cfg: dict, trial: bool = False) -> dict | None:
    """config.music.pace → {"edges", "calm", "medium", "energetic"} или None — выключено."""
    p = ((cfg or {}).get("music") or {}).get("pace") or {}
    if not on(p, trial):
        return None
    return {"edges": tuple(p.get("edges") or EDGES), **{k: {**RULES[k], **{x: v for x, v in (p.get(k) or {}).items() if v is not None}}
                                                         for k in KINDS}}


def describe(chart: dict | None, start: float, need: float) -> dict | None:
    """Как звучит кусок трека: {"bpm", "hits" — атак/с, "perc", "low", "swing" — дБ между громкими и тихими долями, "score"}."""
    import numpy as np
    if not chart:
        return None
    ix = [i for i, b in enumerate(chart["beats"]) if start - 0.02 <= b < start + need]
    if len(ix) < 5:
        return None
    ib = float(np.median(np.diff([chart["beats"][i] for i in ix])))
    of = lambda k: [chart[k][i] for i in ix]                          # noqa: E731
    f = {"hits": sum(of("hits")) / (len(ix) * ib), "bpm": _count(60.0 / ib, sum(of("hits")) / (len(ix) * ib)), "perc": float(np.mean(of("perc"))),
         "low": float(np.mean(of("low"))), "swing": float(np.percentile(of("db"), 90) - np.percentile(of("db"), 10))}
    f["score"] = sum(w * max(-2.0, min(2.0, (f[k] - mid) / wide)) for k, (mid, wide, w) in REF.items())
    return {k: round(float(v), 2) for k, v in f.items()}


def _count(bpm: float, hits: float) -> float:
    """Темп, в котором кусок считают: 75–150, а если ударов на долю почти нет — вдвое медленнее."""
    while bpm < 75:
        bpm *= 2
    while bpm >= 150:
        bpm /= 2
    return bpm / 2 if hits < FEW * bpm / 60 else bpm


def kind(d: dict | None, edges=EDGES) -> str:
    return "medium" if not d else "calm" if d["score"] < edges[0] else "energetic" if d["score"] > edges[1] else "medium"


def of_track(entry: dict, edges=EDGES, need: float = 10.0) -> str | None:
    """Характер трека целиком — для очереди: по самому громкому куску. None — карты ещё нет."""
    c = entry.get("accents") or {}
    if not c.get("beats"):
        return None
    pw = [10 ** (x / 10) for x in c["db"]]
    n = max(1, sum(1 for b in c["beats"] if b < c["beats"][0] + need))
    k = max(range(max(1, len(pw) - n + 1)), key=lambda i: sum(pw[i:i + n]))
    return kind(describe(c, c["beats"][k], need), edges)
