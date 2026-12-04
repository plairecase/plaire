"""Звук на надписях (владелец 04.12: «SFX должно быть много, но уместных»; 04.12 (2): «сейчас перебор SFX» —
«вжух» на переходах, магнит при закрытии, в меру, но чтобы держать фокус).

Монтаж ставит звук на склейки (тихий whoosh), закрытие чехла (магнит) и 3D-переходы (whoosh + магнит).
Здесь — только один короткий «pop» на главной надписи (последняя перед лупом, обычно ответ/факт) и «flicker»
на линии света. Частоту решает audio.mix.pick (не чаще 1 на 0.6 с; действие важнее надписи).
"""
from __future__ import annotations

# громкость относительно музыки, дБ (музыка под звуком приглушается, audio.music.render)
GAIN = {"whoosh": -9, "magnet": -5, "click": -7, "shutter": -9, "pop": -10, "tick": -13, "hit": -6,
        "flicker": -10, "rise": -9}


def enrich(props: dict, cues: list[dict], fps: int, hard_stop: tuple[float, float] | None = None) -> list[dict]:
    out = list(cues)
    texts = [sc for sc in props.get("screens", []) if sc.get("text") and sc.get("role") != "loop" and sc["from"] > 0
             and ((sc.get("motion") or {}).get("enter") or {}).get("preset") != "settle"]
    if texts:                                             # одна надпись со звуком — главная (последняя)
        sc = texts[-1]
        e = (sc.get("motion") or {}).get("enter") or {}
        land = sc["from"] + (e.get("land") if e else round(0.2 * fps)) + (sc.get("enterAfter") or 0)
        out.append({"t": round(land / fps, 2), "kind": "pop", "gain_db": GAIN["pop"]})
    for l in props.get("threeD", []):
        if l.get("type") == "light_line":
            out.append({"t": round((l["from"] + 0.35 * l["durationInFrames"]) / fps, 2), "kind": "flicker",
                        "gain_db": GAIN["flicker"]})
    if hard_stop:                                         # резкая остановка: 0.3 с тишины SFX (Apple motion §4.3)
        out = [c for c in out if not hard_stop[0] - 0.1 <= c["t"] <= hard_stop[1]]
    for c in out:                                         # громкость по виду, если монтаж не задал свою
        c.setdefault("gain_db", GAIN.get(c["kind"], -8))
    return out
