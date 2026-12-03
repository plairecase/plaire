"""Где ещё нужен звук (владелец 04.12: «SFX должно быть много, но уместных, чтобы держать фокус зрителя»).

Монтаж уже ставит звук на склейки (whoosh), действия (магнит, щелчок) и 3D-переходы. Здесь добавляются
мелкие звуки на то, что происходит с текстом на экране:
- надпись появилась (кроме хука на кадре 0) — короткий «pop» в момент посадки;
- акцент слова (подчёркивание, удар, перекраска) — тихий «tick» на посадке акцента;
- линия света по чехлу — «flicker».
Частоту и приоритет решает audio.mix.pick (не чаще 1 на 0.35 с; действие важнее надписи).
"""
from __future__ import annotations

# громкость относительно музыки, дБ (музыка под звуком приглушается, audio.music.render)
GAIN = {"whoosh": -7, "magnet": -4, "click": -5, "shutter": -8, "pop": -8, "tick": -11, "hit": -6,
        "flicker": -10, "rise": -9}


def enrich(props: dict, cues: list[dict], fps: int, hard_stop: tuple[float, float] | None = None) -> list[dict]:
    out = list(cues)
    for sc in props.get("screens", []):
        if not sc.get("text") or sc.get("role") == "loop":
            continue
        m = sc.get("motion") or {}
        e = m.get("enter") or {}
        if sc["from"] > 0 and e.get("preset") != "settle":
            land = sc["from"] + (e.get("land") if e else round(0.2 * fps)) + (sc.get("enterAfter") or 0)
            out.append({"t": round(land / fps, 2), "kind": "pop", "gain_db": GAIN["pop"]})
        a = m.get("accent") or {}
        if a.get("land") is not None:
            out.append({"t": round((sc["from"] + a["land"]) / fps, 2), "kind": "tick", "gain_db": GAIN["tick"]})
    for l in props.get("threeD", []):
        if l.get("type") == "light_line":
            out.append({"t": round((l["from"] + 0.35 * l["durationInFrames"]) / fps, 2), "kind": "flicker",
                        "gain_db": GAIN["flicker"]})
    if hard_stop:                                         # резкая остановка: 0.3 с тишины SFX (Apple motion §4.3)
        out = [c for c in out if not hard_stop[0] - 0.1 <= c["t"] <= hard_stop[1]]
    for c in out:                                         # громкость по виду, если монтаж не задал свою
        c.setdefault("gain_db", GAIN.get(c["kind"], -8))
    return out
