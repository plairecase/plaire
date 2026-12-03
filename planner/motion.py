"""Apple-style motion для текста роликов по сценарию (docs/apple-motion.md §2–3).

Код решает только КАК двигается текст сценария: пресет входа, слово-акцент (из сценария или по правилу),
акцент и выход, — и КОГДА: посадки на долях сетки темпа. Слова не меняет и не придумывает.
Remotion (`remotion/src/components/MotionText.tsx`) рисует по этим числам; `timeline()` из них же
собирает timeline.json для проверок QC (§7).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

TOKENS = json.loads((Path(__file__).resolve().parent.parent / "brand" / "motion.json").read_text(encoding="utf-8"))

# пресеты: вид (enter / accent / exit), кривая или пружина, длительность, мс
PRESETS = {
    "settle":          {"kind": "enter", "spring": "smooth"},
    "blur_rise":       {"kind": "enter", "ease": "enter", "ms": 600},
    "mask_up":         {"kind": "enter", "ease": "enter", "ms": 550},
    "word_cascade":    {"kind": "enter", "spring": "snappy"},
    "letter_rise":     {"kind": "enter", "ease": "enter", "ms": 600},
    "tracking_settle": {"kind": "enter", "ease": "enter", "ms": 700},
    "line_wipe":       {"kind": "enter", "ease": "move", "ms": 500},
    "scale_punch":     {"kind": "accent", "spring": "snappy"},
    "underline_draw":  {"kind": "accent", "ease": "enter", "ms": 400},
    "color_sweep":     {"kind": "accent", "ease": "move", "ms": 500},
    "weight_pulse":    {"kind": "accent", "spring": "smooth"},
    "width_morph":     {"kind": "accent", "spring": "smooth"},
    "blur_out_up":     {"kind": "exit", "ease": "exit", "ms": 300},
    "depth_push":      {"kind": "exit", "ease": "exit", "ms": 400},
    "split_reveal":    {"kind": "exit", "ease": "move", "ms": 450},
}
HEAVY = {"morph_to_next", "split_reveal", "word_roll", "kinetic_burst"}
NATIVE_OK = {"settle", "word_cascade", "scale_punch", "underline_draw", "word_roll", "blur_out_up", "follow_object"}
ENTER_APPLE = ("blur_rise", "mask_up", "line_wipe", "tracking_settle", "word_cascade", "letter_rise")
ACCENT_APPLE = ("underline_draw", "color_sweep", "scale_punch", "weight_pulse")
NARROW = {"slim", "ultra-slim", "flat", "thin", "narrow", "slimmer", "flatter"}   # «шрифт изображает смысл»: сжимается
_STRIP = re.compile(r"[^\w€'-]+", re.UNICODE)


def spring_s(name: str, threshold: float | None = None) -> float:
    """Время до покоя пружины Apple (как springFrames в remotion/src/motion/spring.ts), с."""
    p = TOKENS["spring"][name]
    d, b = p["duration"], p["bounce"]
    w = 2 * math.pi / d                                   # собственная частота; затухание ζ = 1 − bounce
    z = 1 - b
    thr = TOKENS["rest_threshold"] if threshold is None else threshold

    def x(t):                                             # точное решение пружины (масса 1, старт 0 → цель 1)
        if z >= 1:
            return 1 - (1 + w * t) * math.exp(-w * t)
        wd = w * math.sqrt(1 - z * z)
        return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))
    last_out, t, dt = 0.0, 0.0, 1 / 2000
    while t < 6 * d:
        t += dt
        if abs(x(t) - 1) >= thr:
            last_out = t
    return last_out


def dur_frames(preset: str, fps: int) -> int:
    p = PRESETS[preset]
    s = spring_s(p["spring"]) if "spring" in p else p["ms"] / 1000
    return max(1, round(s * fps))


def words_of(text: str) -> list[str]:
    return [w for w in text.replace(" / ", " ").split(" ") if w]


def pick_accent(text: str, wanted: str | None) -> int | None:
    """Индекс слова-акцента: из сценария (`on_screen.accent`), иначе — самое длинное значимое слово."""
    ws = [_STRIP.sub("", w).lower() for w in words_of(text)]
    if wanted:
        key = _STRIP.sub("", wanted).lower()
        for i, w in enumerate(ws):
            if w == key or (key and key in w):
                return i
    if not ws:
        return None
    stop = {"a", "an", "the", "it", "this", "that", "your", "you", "is", "in", "of", "to", "and", "or", "not", "why"}
    best = max(range(len(ws)), key=lambda i: (ws[i] not in stop, len(ws[i]), i))
    return best


def _next_beat(f: float, beat: float) -> int:
    return int(math.ceil(f / beat - 1e-6) * beat + 0.5) if beat > 0 else int(round(f))


def assign(screens: list[dict], style: str, unit: float, fps: int, rng, script_beats: list[dict] | None = None) -> list[str]:
    """Пресеты и времена для экранов ролика по сценарию; → список пресетов ролика (visual_pack.text_motion).

    Хук (экран 0): вход только `settle`, виден целиком на кадре 0, акцент через 0.2–0.3 с.
    Каждая надпись: вход + акцент + выход/переход; посадки на долях; тяжёлых пресетов ≤ 2; ≥ 4 разных пресета.
    """
    beat = unit * fps
    tm = TOKENS["timing"]
    used: list[str] = []
    heavy = 0
    acc_pool = [a for a in ACCENT_APPLE if style == "apple" or a in NATIVE_OK]
    ent_pool = [e for e in ENTER_APPLE if style == "apple" or e in NATIVE_OK]
    rng.shuffle(acc_pool)
    rng.shuffle(ent_pool)
    by_text = {}
    for b in script_beats or []:
        os_ = b.get("on_screen")
        if isinstance(os_, dict):
            by_text[os_.get("text", "")] = os_
    hook_acc = None
    for i, sc in enumerate(screens):
        n = sc["durationInFrames"]
        meta = by_text.get(sc["text"], {})
        loop = sc.get("role") == "loop"
        # вход
        if i == 0:
            enter = "settle"
        elif loop:
            enter = "blur_rise" if style == "apple" else "word_cascade"
        else:
            enter = meta.get("motion") if meta.get("motion") in PRESETS and PRESETS[meta["motion"]]["kind"] == "enter" \
                else ent_pool[(i - 1) % len(ent_pool)]
            if style == "native" and enter not in NATIVE_OK:
                enter = "word_cascade"
        ef = dur_frames(enter, fps)
        if i == 0:
            land = ef                                       # хук уже на месте: лёгкая посадка scale 1.02 → 1.00
        else:
            land = _next_beat(ef, beat)                     # встаёт ровно на долю
            land = min(land, max(ef, n - 2))
        e_start = max(0, land - ef)
        # слово-акцент
        widx = pick_accent(sc["text"], meta.get("accent"))
        accent = None
        if widx is not None:
            ws = _STRIP.sub("", words_of(sc["text"])[widx]).lower()
            if loop:
                accent = "scale_punch"                      # луп кончается как кадр 0: масштаб 1.0, без следов акцента
            elif meta.get("accent_motion") in PRESETS and PRESETS[meta["accent_motion"]]["kind"] == "accent":
                accent = meta["accent_motion"]
            elif ws in NARROW and style == "apple":
                accent = "width_morph"
            else:
                accent = acc_pool[i % len(acc_pool)]
            if i == 0:
                hook_acc = accent
        a_delay = round(rng.uniform(*tm["accent_delay_ms"]) / 1000 * fps)
        a_start0 = land + a_delay if i else round(rng.uniform(0.2, 0.3) * fps)
        # выход: 60–70 % входа, кончается с планом; у лупа выхода нет (держится до конца)
        exit_ = None
        if not sc.get("holdEnd") and i < len(screens) - 1:
            nxt_loop = screens[i + 1].get("role") == "loop"
            if style == "apple" and heavy < 2 and not nxt_loop and n >= 1.6 * fps and rng.random() < 0.35:
                exit_ = "split_reveal"
                heavy += 1
            elif style == "apple" and i == len(screens) - 2 and rng.random() < 0.3:
                exit_ = "depth_push"
            else:
                exit_ = "blur_out_up"
        xf = dur_frames(exit_, fps) if exit_ else 0
        x_start = n - xf
        limit = x_start - 1 if exit_ else n - 2
        # акцент: удар (scale_punch) — на ближайшую долю, если помещается; иначе сразу после паузы;
        # не помещается и так — короче (underline_draw); совсем нет места — без акцента
        a_start = a_land = None
        for cand in ([accent, "underline_draw"] if accent and accent != "underline_draw" else [accent]):
            if not cand:
                break
            af = dur_frames(cand, fps)
            st, ld = a_start0, a_start0 + af
            if cand == "scale_punch":
                snap = _next_beat(ld, beat)
                if snap <= limit:
                    st, ld = snap - af, snap
            if ld <= limit:
                accent, a_start, a_land = cand, st, ld
                break
        else:
            accent = None
        if a_start is None:
            accent = None
        sc["motion"] = {
            "style": style,
            "enter": {"preset": enter, "start": e_start, "land": land, "frames": ef},
            "accent": {"preset": accent, "word": widx, "start": a_start, "land": a_land} if accent else None,
            "exit": {"preset": exit_, "start": x_start, "end": n} if exit_ else None,
            # луп кончается как кадр 0 — без бокового дрейфа (живёт микро-масштабом)
            "drift": {"dir": -1 if i % 2 == 0 else 1,
                      "pct_per_s": 0.0 if loop else round(rng.uniform(*tm["text_drift_pct_per_s"]), 2)},
            "stagger": round(rng.uniform(*tm["word_stagger_ms"]) / 1000 * fps, 2),
        }
        for p in (enter, accent, exit_):
            if p:
                used.append(p)
    _ = hook_acc
    return sorted(set(used), key=used.index)


def timeline(screens: list[dict], fps: int) -> list[dict]:
    """Анимации текста в абсолютных кадрах ролика → timeline.json (§6.4) для проверок §7."""
    out = []
    for k, sc in enumerate(screens):
        m = sc.get("motion")
        if not m:
            continue
        f0 = sc["from"]
        for part in ("enter", "accent", "exit"):
            a = m.get(part)
            if not a or not a.get("preset"):
                continue
            p = PRESETS[a["preset"]]
            end = a.get("land", a.get("end"))
            out.append({"element": f"text{k}" + (f".w{a['word']}" if part == "accent" else ""), "part": part,
                        "preset": a["preset"], "start": f0 + a["start"], "land": f0 + end,
                        "curve": p.get("ease"), "spring": p.get("spring"),
                        "overshoot": spring_overshoot(p["spring"]) if p.get("spring") else 0.0})
        out.append({"element": f"text{k}", "part": "drift", "preset": "drift", "start": f0, "land": f0 + sc["durationInFrames"],
                    "curve": "move", "spring": None, "overshoot": 0.0})
    return out


def spring_overshoot(name: str) -> float:
    b = TOKENS["spring"][name]["bounce"]
    if b <= 0:
        return 0.0
    z = 1 - b
    return round(math.exp(-math.pi * z / math.sqrt(1 - z * z)), 4)
