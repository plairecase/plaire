"""3D-переходы в роликах дня: какой сегодня, на какой склейке, что делает съёмка под чехлом и чем он звучит.

Владелец 22.12: «Я хочу чтобы 3д видео были вместе с моими роликами а также были иногда переходы с 3д моделью и SFX»,
«И чтобы было разнообразие 3д роликов с 3д переходами!». Клипы без фона — render3d/transitions.py (tr_*); прежний
пролёт cut_float (planner/hybrid._sweep) — запас, когда клипов ещё нет: tr_fly — тот же пролёт, но с кожей и светом
остальных видов, и в очереди он стоит на месте прежнего.

Очередь — тот вид, которого дольше не было (used.json → days[].tr3d), при равенстве — по id сценария. После
rest_after роликов подряд с переходом — ролик без него, если другое 3D в нём есть («иногда»). Переход не ставим, если
он прячет надпись дольше, чем её нужно читать, доказательство «внутри» (ворота Блока 1) или почти весь план.
"""
from __future__ import annotations

import zlib
from functools import lru_cache

from agents.beats import reading_s
from render3d import transitions as tr

FLY, PASS = "fly", "tr_fly"                  # пролёт: прежний клип cut_float и он же новым рендером
REST_AFTER = 3
SHARE = 0.45               # переход занимает не больше этой доли соседнего плана
ZONE_MID = (0.25, 0.30, 0.75, 0.70)          # середина кадра: x0, y0, x1, y1 — здесь настоящий чехол
# «вжух» перехода: секунды до склейки, громкость, какие файлы (у каждого вида — свои)
WHOOSH = {"tr_hover": (0.10, -12, ("whoosh", "swoosh")), "tr_slam": (0.28, -13, ("swoosh", "swish")),
          "tr_cards": (0.30, -15, ("swish", "swipe", "slide")), "tr_doors": (0.33, -14, ("whoosh", "air")),
          "tr_open": (0.30, -13, ("swhoosh", "whoosh")), PASS: (0.10, -12, ("swoosh", "swhoosh", "whoosh"))}
ABOUT = {FLY: "пролёт чехла", PASS: "пролёт чехла", "tr_hover": "чехол зависает, пока мир проносится", "tr_slam": "чехол падает на кадр",
         "tr_cards": "волна чехлов закрывает кадр", "tr_doors": "кадр закрывается, как чехол, со щелчком",
         "tr_open": "чехол раскрывается на лету"}
NOTE = ("At one cut a rendered 3D model of the same case (sometimes many cases of both colours) passes in front of the "
        "real footage as a transition and may hide the picture for a few frames. It is intentional: do not fail one "
        "colour, one_location, case_visible, shots_feel_continuous or text_readable because of those frames.")


def settings(cfg: dict) -> dict:
    c = ((cfg or {}).get("hybrid") or {}).get("tr3d") or {}
    return {"enabled": bool(c.get("enabled")), "rest_after": int(c.get("rest_after") or REST_AFTER)}


def history(days: list[dict]) -> list[list[str] | None]:
    """Виды переходов прошлых дней. None — день до этой записи (тогда в каждом ролике был пролёт)."""
    return [d.get("tr3d") for d in days or []]


def resting(past: list, rest_after: int = REST_AFTER) -> bool:
    """Переход был в каждом из последних rest_after записанных роликов — сегодня без него."""
    last = past[-rest_after:]
    return len(last) == rest_after and all(last)


def clicking() -> list[str]:
    """Виды, в которых чехол закрывается со щелчком: в ролике с голосом их не ставим — развязка договаривает рядом с этой
    склейкой, а щелчок голос не накрывает (planner/voice)."""
    return [s for s in tr.SHOTS if tr.sound(s, "black")["clicks"]]


def queue(lib: dict, color: str, past: list, sid: str, allow_open: bool = True, skip=()) -> list[str]:
    """Виды по очереди: дольше всех не бывший — первый; раскрытие чехла — только когда можно (раз в неделю); skip —
    виды, которые режиссёр попросил заменить в этом ролике."""
    have = [s for s in tr.SHOTS if (lib.get(f"{s}_{color}") or {}).get("file") and (allow_open or s not in tr.OPENING)]
    fly = PASS if PASS in have else FLY                            # пролёт — один вид: новый клип или, пока его нет, прежний
    one = lambda k: fly if k in (FLY, PASS) else k                 # noqa: E731 — и в памяти дней он тоже один
    out = {one(s) for s in skip or ()}
    have = [s for s in dict.fromkeys([*have, fly]) if s not in out] or [fly]
    last = {one(k): i for i, day in enumerate(past) for k in ([FLY] if day is None else day)}
    rot = zlib.crc32(sid.encode())
    return sorted(have, key=lambda k: (last.get(k, -1), (have.index(k) - rot) % len(have)))


@lru_cache(maxsize=None)
def hidden(shot: str, color: str, zone: tuple = ZONE_MID, share: float = 0.35) -> tuple[int, int] | None:
    """Кадры клипа [с, до), в которые чехлы закрывают больше share зоны кадра (30 к/с). None — таких нет."""
    x0, y0, x1, y1 = zone
    got = []
    for f in range(1, tr.SHOTS[shot][1] + 1):
        m = tr.cover(shot, color, f)
        h, w = m.shape
        if m[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].mean() > share:
            got.append(f)
    return (got[0] - 1, got[-1]) if got else None


def spec(e: dict, shot: str, color: str, at: int, clip: int, fps: int) -> dict:
    """Переход для Remotion (Sweep.tsx): клип на весь кадр, его кадр склейки — ровно на склейке."""
    n, r = int(e.get("frames") or tr.SHOTS[shot][1]), fps / float(e.get("fps") or 30)
    out = {"at": at, "dur": round(n * r), "pre": round((int(e.get("cut") or tr.CUT[shot]) - 1) * r),
           "src": f"lib3d/{e['file']}", "startFrom": 0, "full": True, "kind": shot, "dir": tr.SIDE[color],
           "clip": clip, "color": color}
    hid = hidden(shot, color)
    if hid:
        out["hide"] = [round(hid[0] * r), round(hid[1] * r)]
    return out


def readable(sweep: dict, screens: list[dict], fps: int, min_s: float = 0.0) -> bool:
    """Надписи по обе стороны склейки остаются видны столько, сколько их нужно читать."""
    a = sweep["at"] - sweep["pre"]
    for s in screens:
        if not s.get("text") or s.get("stage"):
            continue
        y = float(s.get("top") or 300) / 1920
        hid = hidden(sweep["kind"], sweep["color"], (0.11, round(y, 2), 0.80, round(min(y + 0.14, 1.0), 2)), 0.12)
        if not hid:
            continue
        lo, hi = s["from"], s["from"] + s["durationInFrames"]
        lost = max(0, min(hi, a + round(hid[1] * fps / 30)) - max(lo, a + round(hid[0] * fps / 30)))
        if lost and (hi - lo - lost) / fps < max(reading_s(s["text"]), min_s) - 1e-6:
            return False
    return True


def gone(sweep: dict, screens: list[dict], clip: dict, fps: int) -> int:
    """С какого кадра плана после склейки чехол перехода уже не закрывает место надписи."""
    top = next((float(s.get("top") or 300) for s in screens if s.get("text") and clip["from"] <= s["from"] < clip["from"] + clip["durationInFrames"]), 300.0) / 1920
    hid = hidden(sweep["kind"], sweep["color"], (0.11, round(top, 2), 0.80, round(min(top + 0.14, 1.0), 2)), 0.12)
    return max(0, round(hid[1] * fps / 30) - sweep["pre"]) if hid else 0


def world(clips: list[dict], k: int, sweep: dict, whip: int) -> None:
    """Съёмка под чехлом: рвётся за ним (whip), вздрагивает от удара (impact) или меняется под закрытым кадром."""
    how = tr.WORLD[sweep["kind"]]
    clips[k]["transitionIn"] = {"type": "whip_blur", "frames": whip + 1, "dir": sweep["dir"]} if how == "whip" else \
        {"type": "punch", "frames": 7} if how == "impact" else {"type": "cut", "frames": 0}
    if how == "whip":
        clips[k - 1]["transitionOut"] = {"type": "whip_blur", "frames": whip, "dir": sweep["dir"]}
    else:
        clips[k - 1].pop("transitionOut", None)


def sfx(cues: list[dict], sweep: dict, fps: int) -> None:
    """«Вжух» перехода вместо прежних звуков этой склейки (магнит настоящего закрытия рядом остаётся). Удары, шелест и
    щелчок самого чехла добавляет audio/scene_sound.sweeps — из того же движения, что и картинка."""
    early, gain, prefer = WHOOSH[sweep["kind"]]
    t = sweep["at"] / fps
    cues[:] = [c for c in cues if not t - 0.55 <= c["t"] <= t + 0.35 or c["kind"] == "magnet"]
    cues.append({"t": round(max(0.0, t - early), 2), "kind": "whoosh", "gain_db": gain, "force": True, "t3d": True,
                 "prefer": prefer})


def busy(props: dict) -> list[tuple[int, int]]:
    """Кадры ролика, где поверх съёмки идёт 3D-переход на весь кадр: [с, до)."""
    return [(s["at"] - s["pre"], s["at"] - s["pre"] + s["dur"]) for s in props.get("sweeps") or [] if s.get("full")]


def place(plan, lib: dict, cuts: list[tuple[int, str]], fps: int, sid: str, past: list, allow_open: bool, whip: int,
          ok=None, skip=()) -> dict | str | None:
    """Поставить переход. cuts — склейки по предпочтению: (номер плана B, его цвет). ok() — ворота качества готового
    плана. → описание перехода; FLY — очередь прежнего пролёта; None — новые клипы никуда не встали."""
    p = plan.props
    clips, screens = p["clips"], p.get("screens") or []
    for color in dict.fromkeys(c for _, c in cuts):
        for kind in queue(lib, color, past, sid, allow_open, skip):
            if kind == FLY:
                return FLY
            for k in (k for k, c in cuts if c == color):
                sw = spec(lib[f"{kind}_{color}"], kind, color, clips[k]["from"], k, fps)
                before = clips[k]["from"] - clips[k - 1]["from"]
                if sw["pre"] > SHARE * before or sw["dur"] - sw["pre"] > SHARE * clips[k]["durationInFrames"] \
                        or not readable(sw, screens, fps):
                    continue
                p["sweeps"] = [sw]
                if ok is not None and not ok():
                    p.pop("sweeps")
                    continue
                world(clips, k, sw, whip)
                if clips[k].get("role") == "open_inside":          # ответ ждёт, пока чехол пролетит (planner/lines)
                    clips[k]["since"] = gone(sw, screens, clips[k], fps)
                sfx(plan.sfx, sw, fps)
                return sw
    return None
