"""Звук на надписях (владелец 04.12: «SFX должно быть много, но уместных»; 04.12 (2): «сейчас перебор SFX» —
«вжух» на переходах, магнит при закрытии, в меру, но чтобы держать фокус; 05.12: «нужно больше SFX, который
будет в тему»).

Монтаж ставит звук на склейки (whoosh; у наезда сквозь склейку — громче и с разгоном), закрытие чехла (магнит)
и 3D-переходы (whoosh + магнит). Здесь — звук того, что делает текст и свет, тише основных:
  слова выпрыгивают (pop_in) — pop; плашка-маркер под словом — короткий swish; удар акцента — тап;
  остальные входы надписи — тихий тап; вспышка 3D-перехода — flicker; линия света — flicker.
Частоту решает audio.mix.pick (не чаще 1 на 0.3 с; действие и склейка важнее надписи).
"""
from __future__ import annotations

# громкость относительно музыки, дБ
GAIN = {"whoosh": -9, "magnet": -5, "click": -7, "shutter": -9, "pop": -10, "tick": -13, "hit": -6,
        "flicker": -10, "rise": -9}
SWISH = ("swish", "air", "soft")                          # короткий мягкий «вжик» — маркер, подчёркивание


def enrich(props: dict, cues: list[dict], fps: int, hard_stop: tuple[float, float] | None = None) -> list[dict]:
    out = list(cues)
    fps_ = fps or 30
    for k, sc in enumerate(props.get("screens", [])):
        m = sc.get("motion") or {}
        if not sc.get("text") or not m or sc.get("role") == "loop":
            continue
        f0 = sc["from"]
        e = m.get("enter") or {}
        if k > 0 and e.get("preset") and e["preset"] != "settle":
            t_in = (f0 + e.get("land", 0)) / fps_
            if e["preset"] in ("pop_in", "slam_in"):
                out.append({"t": round(t_in - 0.05, 2), "kind": "pop", "gain_db": -13})
            else:
                out.append({"t": round(t_in, 2), "kind": "tick", "gain_db": -16})
        a = m.get("accent") or {}
        if a.get("preset") in ("highlight_box", "underline_draw", "color_sweep"):
            out.append({"t": round((f0 + a["start"]) / fps_, 2), "kind": "whoosh", "gain_db": -15 if k else -14,
                        "prefer": SWISH})
        elif a.get("preset") == "scale_punch" and k > 0:
            out.append({"t": round((f0 + a["land"]) / fps_, 2), "kind": "tick", "gain_db": -14})
    for l in props.get("threeD", []):
        if l.get("bgSharp") and l.get("type") in ("spin", "flip", "tumble", "spiral", "toss"):
            # вспышка света на смене фона (Case3D: пик на середине пути до позы B)
            T3 = max(1, l["durationInFrames"] - 1 - (l.get("fade") or 0))
            out.append({"t": round((l["from"] + 0.5 * T3) / fps_, 2), "kind": "flicker", "gain_db": -15,
                        "force": True})
    for l in props.get("threeD", []):
        if l.get("type") == "light_line":
            out.append({"t": round((l["from"] + 0.35 * l["durationInFrames"]) / fps, 2), "kind": "flicker",
                        "gain_db": GAIN["flicker"]})
    if hard_stop:                                         # резкая остановка: 0.3 с тишины SFX (Apple motion §4.3)
        out = [c for c in out if not hard_stop[0] - 0.1 <= c["t"] <= hard_stop[1]]
    for c in out:                                         # громкость по виду, если монтаж не задал свою
        c.setdefault("gain_db", GAIN.get(c["kind"], -8))
    return out
