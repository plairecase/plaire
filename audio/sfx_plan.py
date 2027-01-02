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

from audio.scene_sound import goes_on

# громкость относительно музыки, дБ
GAIN = {"whoosh": -9, "magnet": -5, "click": -7, "shutter": -9, "pop": -10, "tick": -13, "hit": -6,
        "flicker": -10, "rise": -9}
SWISH = ("swish", "air", "soft")                          # короткий мягкий «вжик» — маркер, подчёркивание
# владелец 17.12: «больше SFX при переходах — именно вжух больше всего, но иногда чередуй с чем-то»
CUT_WHOOSH = ("whoosh", "swoosh")                       # настоящие «вжухи»; air/slide — когда они кончились
CUT_ALT_EVERY = 4                                         # после 3 «вжухов» подряд 4-я склейка — щелчок затвора


def transitions(props: dict, cues: list[dict], fps: int, hard_stop: tuple[float, float] | None = None) -> list[dict]:
    """Звук на КАЖДОЙ склейке (владелец 17.12). Чаще всего — «вжух» (разные файлы), иногда другое:
    склейка со вспышкой (вход в тёмную 3D-вставку) — «флеш», после 3 «вжухов» подряд — затвор (считаются все
    склейки, и наезды со своим «вжухом»).
    Склейка, у которой уже есть свой обязательный звук (магнит, 3D-переход, свайп сцены), не дублируется;
    необязательный «вжух» склейки становится обязательным. Все звуки одной склейки — одна группа (cut):
    audio.mix.pick не разводит их по интервалу (разгон + удар наезда звучат вместе)."""
    fps_ = fps or 30
    out = list(cues)
    clips = props.get("clips") or []
    flash_in = {f["at"] for f in props.get("flashes") or [] if f.get("peak", 1.0) >= 0.95}
    flash_any = {f["at"] for f in props.get("flashes") or []}
    run = 0                                               # «вжухов» подряд — после CUT_ALT_EVERY-1 будет другой звук
    # отъезд камеры на старте хука (script_video.HOOK_REVEAL) — мягкий «вжух», пик к посадке кадра (~0.3 с)
    if clips and (clips[0].get("transitionIn") or {}).get("reveal") and not any(c["t"] < 0.3 for c in out):
        out.append({"t": 0.0, "kind": "whoosh", "gain_db": -14, "force": True, "cut": 0, "soft": True, "prefer": SWISH})
    for i in range(0 if clips and clips[0]["from"] else 1, len(clips)):          # перед первым планом ещё встанет кошелёк (planner/problem)
        f = clips[i]["from"]
        t = f / fps_
        if hard_stop and hard_stop[0] - 0.1 <= t <= hard_stop[1]:
            continue
        if goes_on(clips, i):                             # 3D-сцена идёт дальше — склейки не видно, и звука нет
            continue
        # звук самой сцены (чехол крутится, падает) начинается на склейке, но её не заменяет: мир сменился — «вжух»
        near = [c for c in out if t - 0.35 <= c["t"] <= t + 0.15 and c["kind"] != "scene"]
        forced = [c for c in near if c.get("force") and c["kind"] not in ("pop", "tick")]
        if clips[i].get("same"):
            # склейка внутри дубля (planner/story): место то же, кадр только подъезжает — тихий мягкий «вжик», не «вжух»;
            # щелчок рядом говорит сам за себя. В счёт до затвора не идёт
            if not forced:
                out = [c for c in out if c not in near or c["kind"] != "whoosh"]
                out.append({"t": round(max(0.0, t - 0.05), 2), "kind": "whoosh", "gain_db": -15, "force": True, "cut": f,
                            "soft": True, "prefer": SWISH})
            continue
        # звуки самой склейки-наезда («вжух» разгона и удар) — не особое событие: склейка идёт в общий счёт
        if any(not ((c["kind"] == "whoosh" and c.get("zcut")) or c["kind"] == "hit") for c in forced):
            # своё событие (магнит, 3D-переход, свайп сцены) — его звук и есть звук склейки
            own = [c for c in near if c["kind"] == "whoosh" and not c.get("force")]
            if own and not any(c.get("force") and c["kind"] == "whoosh" for c in near):
                own[0]["force"] = True
            for c in near:
                if c.get("force"):
                    c.setdefault("cut", f)
            if any(c["kind"] == "whoosh" for c in forced):
                run += 1
            continue
        # 17.12 (ролик дня): у наездов свой «вжух», и прежний счёт только «голых» склеек до затвора не доходил —
        # все 5 склеек были «вжух». Теперь считаются все склейки: после 3 «вжухов» подряд — затвор
        if f in flash_in:
            kind, at, prefer, gain = "flicker", t - 0.02, ("flash",), -11
        elif f not in flash_any and run >= CUT_ALT_EVERY - 1:
            kind, at, prefer, gain = "shutter", t - 0.02, ("shutter",), -12
        else:
            kind, at, prefer, gain = "whoosh", t - 0.1, CUT_WHOOSH, -11
        run = run + 1 if kind == "whoosh" else 0
        wh = [c for c in near if c["kind"] == "whoosh"]
        if kind == "whoosh" and wh:                       # свой «вжух» склейки (наезд — с разгоном) — обязательный
            for c in wh[:1]:
                c["force"], c["cut"] = True, f
                c["gain_db"] = max(c.get("gain_db", -13), gain)
            for c in near:
                if c["kind"] == "hit" and c.get("force"):
                    c["cut"] = f
            continue
        # затвор / флеш вместо «вжуха» наезда: разгон убираем, удар (если есть) звучит вместе со щелчком
        out = [c for c in out if c not in near or (c.get("force") and c["kind"] == "hit")]
        for c in out:
            if c in near:
                c["cut"] = f
        out.append({"t": round(max(0.0, at), 2), "kind": kind, "gain_db": gain, "force": True, "cut": f,
                    "prefer": prefer})
    return out


TAPS = ("phone tap", "tap", "click")                       # тихий тап входа надписи / выноски
TEXT_IN = ("tick", "whoosh")                              # дальше по очереди: тап, короткий мягкий «вжик»


def enrich(props: dict, cues: list[dict], fps: int, hard_stop: tuple[float, float] | None = None) -> list[dict]:
    """Звук надписей, акцентов, выносок, логотипа и света. Владелец 17.12 (вечер): «мало SFX» — у каждой надписи
    свой обязательный звук на посадке (первая «выпрыгивающая» — «поп», дальше по очереди тап и мягкий «вжик»;
    тихо и не ближе 0.3 с к склейке), у каждой выноски — тап, у логотипа финала — нарастание с ударом ровно на
    его появлении (riser into hit, align=peak)."""
    out = list(cues)
    fps_ = fps or 30
    n_in, popped = 0, False
    for k, sc in enumerate(props.get("screens", [])):
        m = sc.get("motion") or {}
        if not sc.get("text") or not m or sc.get("role") == "loop":
            continue
        f0 = sc["from"]
        e = m.get("enter") or {}
        if k > 0 and e.get("preset") and e["preset"] != "settle":
            t_in = (f0 + e.get("land", 0)) / fps_
            if e["preset"] in ("pop_in", "slam_in") and not popped:
                popped = True
                out.append({"t": round(t_in - 0.05, 2), "kind": "pop", "gain_db": -12, "force": True, "text": True})
            else:
                kind = TEXT_IN[n_in % len(TEXT_IN)]
                n_in += 1
                out.append({"t": round(t_in - (0.02 if kind == "tick" else 0.12), 2), "kind": kind,
                            "gain_db": -14 if kind == "tick" else -15, "force": True, "text": True,
                            "prefer": TAPS if kind == "tick" else SWISH})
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
    # сцены гибрида: тап на каждой выноске (точка у детали), нарастание с ударом под логотип финала
    for st in props.get("stages") or []:
        for c in st.get("callouts") or []:
            out.append({"t": round((st["from"] + c["at"]) / fps_, 2), "kind": "tick", "gain_db": -12, "force": True,
                        "text": True, "prefer": TAPS})
        if st.get("logoAt") is not None:
            out.append({"t": round((st["from"] + st["logoAt"]) / fps_, 2), "kind": "rise", "gain_db": -9,
                        "force": True, "t3d": True, "align": "peak", "lead": 1.4, "prefer": ("riser into hit", "riser")})
    for l in props.get("threeD", []):
        if l.get("type") == "light_line":
            out.append({"t": round((l["from"] + 0.35 * l["durationInFrames"]) / fps, 2), "kind": "flicker",
                        "gain_db": GAIN["flicker"]})
    if hard_stop:                                         # резкая остановка: 0.3 с тишины SFX (Apple motion §4.3)
        out = [c for c in out if c.get("shut") or not hard_stop[0] - 0.1 <= c["t"] <= hard_stop[1]]
    for c in out:                                         # громкость по виду, если монтаж не задал свою
        c.setdefault("gain_db", GAIN.get(c["kind"], -8))
    return out
