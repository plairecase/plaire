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
    "blur_in":         {"kind": "enter", "ease": "enter", "ms": 600},
    "word_cascade":    {"kind": "enter", "spring": "snappy"},
    "tracking_settle": {"kind": "enter", "ease": "enter", "ms": 700},
    "line_wipe":       {"kind": "enter", "ease": "move", "ms": 500},
    "pop_in":          {"kind": "enter", "spring": "magnet"},      # TikTok: слова выпрыгивают 0.5 → 1 с отскоком
    # владелец 16.12: «качественный motion как в reference video» — слово «влетает» с 1.4× (с размытием) и бьёт на долю
    "slam_in":         {"kind": "enter", "spring": "snappy"},
    "scale_punch":     {"kind": "accent", "spring": "snappy"},
    "highlight_box":   {"kind": "accent", "ease": "enter", "ms": 450},  # TikTok: плашка-маркер под словом
    "underline_draw":  {"kind": "accent", "ease": "enter", "ms": 400},
    "color_sweep":     {"kind": "accent", "ease": "move", "ms": 500},
    "weight_pulse":    {"kind": "accent", "spring": "smooth"},
    "width_morph":     {"kind": "accent", "spring": "smooth"},
    "blur_out":        {"kind": "exit", "ease": "exit", "ms": 300},
    "click_in":        {"kind": "enter", "ease": "enter", "ms": 300},       # развязка — на щелчок (planner/lines)
}
# Владелец 23.12: «Я не хочу чтобы он поднимался», «Мне не нравится как текст уходит вниз, пусть он будет на одной высоте»:
# надписи не ездят — ни вверх, ни вниз. Слова проявляются на своём месте, а уход один — blur_out, там же
SELF_ACCENT = {"click_in"}          # вход сам и есть акцент: слово отдельно не выделяем
NATIVE_OK = {"settle", "word_cascade", "scale_punch", "underline_draw", "word_roll", "blur_out", "follow_object",
             "pop_in", "highlight_box"}
# владелец 04.12: «на текст больше анимации» (под TikTok) — в пулах pop_in и highlight_box, у хука — плашка-маркер.
# Владелец 17.12 (вечер): «убери тряску текста» — толчков в такт (pulse) и дрейфа больше нет: после посадки надпись
# стоит неподвижно (движение — во входе, акценте и выходе)
ENTER_APPLE = ("slam_in", "pop_in", "blur_in", "word_cascade", "line_wipe", "tracking_settle")
ACCENT_APPLE = ("highlight_box", "color_sweep", "scale_punch", "underline_draw", "weight_pulse")
OUT_ROOM_S = 0.45                   # сколько после акцента остаётся надписи на уход
PULSE = 0.0                         # толчок масштаба на долю: выключен (17.12 «тряска текста»; было 2.5 %)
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


# слова без смысла сами по себе: цветом не выделяем (проба 27.12: в «Right here, two.» горело «Right»)
PLAIN = set("a an the it its this that these those your you my me we our us he she his her they them their i is are am was were be been do does "
            "did has have had will would can could should may might in of to on at by for from with into out up as and or but if so not why how "
            "what when where who which than then now here there right just only even still also too very about any some all get got like".split())
NUMBERS = {"one", "two", "both", "three", "zero", "pair", "double"}
# и слабые: сами по себе почти ничего не говорят, берём, когда рядом нет слова сильнее (1.01: в «Keeps them neat and flat.» горело «Keeps»,
# а не «flat», в «Takes almost no space.» — «almost»)
WEAK = set("keep keeps look looks looking take takes give gives make makes come comes close closes shut shuts leave leaves let without "
           "almost either way every everything own always actually ahead thing things".split())
PRONOUNS = set("it its you your i me my we our us he she him his her they them their yourself itself".split())


def _weight(word: str) -> int:
    """Сколько слово говорит само: 3 — значимое, 2 — слабое, 1 — служебное, 0 — местоимение."""
    return 0 if word in PRONOUNS else 1 if word in PLAIN else 2 if word in WEAK else 3


def pick_accent(text: str, wanted: str | None) -> int | None:
    """Индекс слова-акцента: из сценария (`on_screen.accent`), иначе — по смыслу: презерватив, потом число словом, потом самое
    длинное значимое слово."""
    ws = [_STRIP.sub("", w).lower() for w in words_of(text)]
    root = [_STRIP.sub("", re.split("['’]", w)[0]).lower() for w in words_of(text)]                      # «That's» — то же «that»
    if wanted:
        key = _STRIP.sub("", wanted).lower()
        for i, w in enumerate(ws):
            if w == key or (key and key in w):
                return i
    if not ws:
        return None
    # «Like this one.» — не число, а «такой»: числом «one» считается перед словом
    count = [w in NUMBERS and not (w == "one" and (i + 1 == len(ws) or words_of(text)[i][-1] in ".,:;?!")) for i, w in enumerate(ws)]
    return max(range(len(ws)), key=lambda i: (ws[i] in ("condom", "condoms"), count[i], ws[i] in ("case", "cases"),
                                              _weight(root[i]) if ws[i] != "one" else 1, len(ws[i]), i))


def name_pair(text: str, i: int | None) -> int | None:
    """«condom case» — название вещи: цвет ложится на оба слова (владелец 26.12: «чтобы человек понял, что это кейс для
    презервативов»). → индекс второго слова или None."""
    ws = words_of(text)
    if i is None or i + 1 >= len(ws) or ws[i].lower() != "condom" or _STRIP.sub("", ws[i + 1]).lower() not in ("case", "cases"):
        return None
    return i + 1


def _next_beat(f: float, beat: float) -> int:
    return int(math.ceil(f / beat - 1e-6) * beat + 0.5) if beat > 0 else int(round(f))


def assign(screens: list[dict], style: str, unit: float, fps: int, rng, script_beats: list[dict] | None = None,
           avoid: set | None = None, uniform: bool = False) -> list[str]:
    """Пресеты и времена для экранов ролика по сценарию; → список пресетов ролика (visual_pack.text_motion).

    Хук (экран 0): вход только `settle`, виден целиком на кадре 0, акцент через 0.2–0.3 с.
    Каждая надпись: вход + акцент + уход на месте; посадки на долях; ≥ 4 разных пресета.
    uniform (Блок 2, одна система шрифта): у всех надписей один вход, один акцент и один уход (planner/block2); заказ
    пресетов сценаристом не действует.
    """
    beat = unit * fps
    tm = TOKENS["timing"]
    used: list[str] = []
    acc_pool = [a for a in ACCENT_APPLE if style == "apple" or a in NATIVE_OK]
    ent_pool = [e for e in ENTER_APPLE if style == "apple" or e in NATIVE_OK]
    rng.shuffle(acc_pool)
    rng.shuffle(ent_pool)
    if uniform:
        from planner import block2
        acc_pool, ent_pool, avoid = [block2.ACCENT], [block2.ENTER], None
    if avoid:
        # ролик дня уже взял эти пресеты — сначала другие (§3.1: у двух роликов ≥ 3 разных пресетов)
        acc_pool.sort(key=lambda p: p in avoid)
        ent_pool.sort(key=lambda p: p in avoid)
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
        if i == 0:
            sc.pop("enterAfter", None)
        # вход
        if i == 0:
            enter = "settle"
        elif loop:
            lp = ent_pool if uniform else (["blur_in", "word_cascade"] if style == "apple" else ["word_cascade"])
            enter = next((x for x in lp if not avoid or x not in avoid), lp[0])
        else:
            if not uniform and meta.get("motion") in PRESETS and PRESETS[meta["motion"]]["kind"] == "enter":
                enter = meta["motion"]                      # сценарист заказал пресет
            else:
                # по кругу пула, но так, чтобы после посадки на долю осталось место для акцента и выхода
                k0 = (i - 1) % len(ent_pool)
                order = ent_pool[k0:] + ent_pool[:k0]
                room = n - 15 - round(0.2 * fps) - dur_frames("underline_draw", fps)
                fits = [e for e in order if _next_beat(dur_frames(e, fps), beat) <= room]
                enter = fits[0] if fits else min(order, key=lambda e: dur_frames(e, fps))
            if style == "native" and enter not in NATIVE_OK and not uniform:
                enter = "word_cascade"
        ef = dur_frames(enter, fps)
        espring = None
        off = sc["from"]
        # доли — по таймлайну ролика: надпись после 3D-перехода начинается не на доле (с посадкой 3D)
        nb = lambda x: _next_beat(off + x, beat) - off                       # noqa: E731
        if i == 0:
            land = ef                                       # хук уже на месте: лёгкая посадка scale 1.02 → 1.00
        else:
            land = nb(ef)                                   # встаёт ровно на долю
            # место после посадки: пауза акцента (до 0.3 с) + короткий акцент + уход с запасом
            need_after = round(tm["accent_delay_ms"][1] / 1000 * fps) + dur_frames("underline_draw", fps) \
                + (math.ceil(OUT_ROOM_S * fps) if not loop else 0) + 1
            wait = sc.pop("enterAfter", 0)
            if wait:
                # 3D hero reveal: надпись садится, когда камера уже отъехала от макро (иначе чехол под текстом)
                cap = int(math.floor((off + max(0, n - need_after)) / beat) * beat + 0.5) - off
                land = max(land, min(nb(wait + ef), cap))
            if land + need_after > n:
                # короткая надпись (быстрый темп): вход сжимается до первой доли ≥ 0.4 с — место для акцента и выхода
                lb = nb(round(0.4 * fps) - 1)                   # −1 кадр: доля 11.8 кадра не должна стать двумя
                if lb < land:
                    land, ef = lb, lb
                    if PRESETS[enter].get("spring"):
                        sp = TOKENS["spring"][PRESETS[enter]["spring"]]
                        espring = {"duration": round(lb / fps / 1.01, 3), "bounce": sp["bounce"]}
        lo = sc.pop("landOn", None)
        if lo is not None and i and not loop:
            # монтажная правка 06.12: надпись после 3D-перехода садится вместе с чехлом — на первую долю после
            # его посадки (≤ 4 кадров, вместе со щелчком), без секунды пустого кадра; вход — на хвосте посадки 3D,
            # но не раньше конца прошлой надписи
            land = nb(lo - off)
            prev_end = screens[i - 1]["from"] + screens[i - 1]["durationInFrames"]
            if land - ef < 0:
                shift = min(ef - land, max(0, off - prev_end))
                sc["from"] -= shift
                sc["durationInFrames"] += shift
                n = sc["durationInFrames"]
                off = sc["from"]
                land += shift
                nb = lambda x: _next_beat(off + x, beat) - off               # noqa: E731
                if land < ef:                                                # места не хватило — короче вход
                    ef = max(6, land)
                    land = max(land, ef)
                    if PRESETS[enter].get("spring"):
                        sp = TOKENS["spring"][PRESETS[enter]["spring"]]
                        espring = {"duration": round(ef / fps / 1.01, 3), "bounce": sp["bounce"]}
        e_start = max(0, land - ef)
        # слово-акцент
        widx = pick_accent(sc["text"], meta.get("accent") or sc.get("stress"))
        accent = None
        if widx is not None:
            ws = _STRIP.sub("", words_of(sc["text"])[widx]).lower()
            if loop:
                accent = "scale_punch"                      # луп кончается как кадр 0: масштаб 1.0, без следов акцента
            elif uniform:
                accent = acc_pool[0]                        # одна система: один акцент у всех надписей
            elif meta.get("accent_motion") in PRESETS and PRESETS[meta["accent_motion"]]["kind"] == "accent":
                accent = meta["accent_motion"]
            elif ws in NARROW and style == "apple":
                accent = "width_morph"
            elif i == 0:
                accent = "highlight_box"                    # хук: ключевое слово под маркером (TikTok)
            else:
                accent = acc_pool[i % len(acc_pool)]
            if i == 0:
                hook_acc = accent
        a_delay = round(rng.uniform(*tm["accent_delay_ms"]) / 1000 * fps)
        a_start0 = land + a_delay if i else round(rng.uniform(0.2, 0.3) * fps)
        # выход: 60–70 % входа, кончается с планом; у лупа выхода нет (держится до конца)
        exit_ = None
        if not sc.get("holdEnd") and i < len(screens) - 1:
            exit_ = "blur_out"
        xf = dur_frames(exit_, fps) if exit_ else 0
        x_start = n - xf
        limit = x_start if exit_ else n - 2
        # акцент: удар (scale_punch) — на ближайшую долю, если помещается; иначе сразу после паузы;
        # не помещается и так — короче (underline_draw); совсем нет места — без акцента
        a_start = a_land = None
        # луп кончается как кадр 0 — только удар масштаба (без следов), и только на долю; не встал — без акцента
        cands = [accent] if loop else ([accent, "underline_draw"] if accent and accent != "underline_draw" else [accent])
        # сначала с обычной паузой 0.2–0.3 с, потом с минимальной (короткая надпись на быстром темпе)
        for st0 in ([a_start0, land + 2] if i and a_start0 > land + 2 else [a_start0]):
            for cand in cands:
                if not cand:
                    break
                af = dur_frames(cand, fps)
                st, ld = st0, st0 + af
                if cand == "scale_punch":
                    snap = nb(ld)
                    if snap > limit:
                        continue                            # удар только на долю — иначе следующий вариант
                    st, ld = snap - af, snap
                if ld <= limit:
                    accent, a_start, a_land = cand, st, ld
                    break
            if a_start is not None:
                break
        if a_start is None:
            accent = None
        sc["motion"] = {
            # одна система (Блок 2): мягкий градиент под белым текстом в любом стиле (MotionText рисует его у apple)
            "style": "apple" if uniform else style,
            "enter": {"preset": enter, "start": e_start, "land": land, "frames": ef, **({"spring": espring} if espring else {})},
            "accent": {"preset": accent, "word": widx, **({"pair": pair} if (pair := name_pair(sc["text"], widx)) else {}),
                       "start": a_start, "land": a_land} if accent else None,
            "exit": {"preset": exit_, "start": x_start, "end": n} if exit_ else None,
            # 17.12 (вечер): без дрейфа — медленный сдвиг на доли пикселя за кадр читался как дрожание букв
            "drift": {"dir": -1 if i % 2 == 0 else 1, "pct_per_s": 0.0},
            "stagger": round(rng.uniform(*tm["word_stagger_ms"]) / 1000 * fps, 2),
        }
        # толчок в такт: после посадки (у хука — после акцента) до выхода; луп последнюю долю стоит (= кадр 0)
        p_start = land if i else (a_land if a_land is not None else round(beat))
        p_end = x_start if exit_ else (n - round(beat) if loop or sc.get("holdEnd") else n)
        sc["motion"]["pulse"] = {"beat": round(beat, 3), "start": int(p_start), "end": int(p_end), "amp": PULSE} \
            if PULSE and beat >= 6 and p_end - p_start >= beat else None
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


# ── виртуальная камера и непрерывность движения (§4.1) ─────────────────────────────────────────────────

def flow_dir(video: Path, start_s: float, end_s: float, fps: int = 30) -> tuple[float, float]:
    """Среднее движение картинки (оптический поток Фарнебэка) на отрезке клипа → (dx, dy) в % кадра/с."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    a, b = max(0, int(start_s * fps)), min(n - 1, int(end_s * fps))
    frames = []
    for i in range(a, b + 1, 2):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if ok:
            frames.append(cv2.cvtColor(cv2.resize(f, (135, 240)), cv2.COLOR_BGR2GRAY))
    cap.release()
    if len(frames) < 2:
        return 0.0, 0.0
    vs = []
    for f0, f1 in zip(frames, frames[1:]):
        fl = cv2.calcOpticalFlowFarneback(f0, f1, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        vs.append((float(np.median(fl[..., 0])), float(np.median(fl[..., 1]))))
    dx, dy = (sum(v[k] for v in vs) / len(vs) for k in (0, 1))
    step_s = 2 / fps
    return round(dx / 135 * 100 / step_s, 3), round(dy / 240 * 100 / step_s, 3)


def angle(a: tuple[float, float], b: tuple[float, float]) -> float | None:
    """Угол между направлениями движения, град.; None — если одно из движений почти нулевое."""
    na, nb = math.hypot(*a), math.hypot(*b)
    if na < 0.3 or nb < 0.3:
        return None
    c = max(-1.0, min(1.0, (a[0] * b[0] + a[1] * b[1]) / (na * nb)))
    return round(math.degrees(math.acos(c)), 1)


# движение камеры по плану (владелец 17.12 вечер: «больше MOTION в видео, я уже куча раз умолял»): каждый реальный
# план всё время едет — проезд вбок, подъём кадра, лёгкий поворот — по кривой move, без толчков (06.12: «слишком
# дёрганное»). Палитра идёт по кругу с номера плана; если прошлый план кончился движением — едем туда же (§4.1)
MOVES = ({"pan": (-1.0, 0.0)}, {"pan": (0.6, 0.0), "roll": 1.0}, {"pan": (1.0, 0.0)}, {"pan": (0.0, 1.0)},
         {"pan": (-0.6, 0.0), "roll": -1.0})
PAN_PCT = 3.0          # проезд за план, % кадра (≈ 32 px по ширине)
ROLL_DEG = 1.2         # поворот за план, градусы
PUSH_MOVE = (1.06, 1.075)   # кадр к концу плана крупнее — проезд и поворот не открывают края (владелец 16.12:
#                             «слишком сильный зум» — не больше 1.075)


def cover(px: float, py: float, roll_deg: float) -> float:
    """Во сколько раз кадр должен быть крупнее, чтобы сдвиг (px, py — % ширины/высоты) и поворот не открыли края
    (кадр 9:16, поворот вокруг центра)."""
    th = math.radians(abs(roll_deg))
    c, sn = math.cos(th), math.sin(th)
    return max(c + 16 / 9 * sn + 2 * abs(px) / 100, c + 9 / 16 * sn + 2 * abs(py) / 100)


def drop(c: dict, scale: float) -> float:
    """Насколько кадр плана опущен при крупности scale, px (то же считает ClipLayer.tsx: drop). Наезд обычно идёт от центра,
    и чехол, который ниже надписи, едет вверх — на неё (проба 24.12: вторая строка легла на край чехла в первом кадре). С
    pivot — высотой строки под надписью — кадр растёт от неё: чехол от надписи только отъезжает."""
    r = scale / (c.get("pushIn") or [1.0])[0] if c.get("pivot") else 1.0
    return float(c.get("offsetY") or 0) * r + (960 - (c.get("pivot") or 960)) * (r - 1)


def pose(c: dict, f: float, fps: int) -> tuple[float, float]:
    """(крупность, насколько картинка ниже обычного, px) в кадре f плана — как рисует ClipLayer.tsx: наезд, его опора,
    проезд и дрейф камеры. Сдвиг под карточку конца (slide) не входит."""
    cam, (s0, s1) = c.get("camera"), c.get("pushIn") or [1.0, 1.0]
    x = min(1.0, max(0.0, f / max(1, c["durationInFrames"])))
    e = bezier(TOKENS["ease"]["move"], x)
    k = s0 + (s1 - s0) * (x if cam is None else e)
    pan, way = (cam or {}).get("pan"), (cam or {}).get("drift")
    dy = (pan[1] + (pan[3] - pan[1]) * e if pan else 0.0) + (way[1] * f / fps if way else 0.0)
    return k, drop(c, k) + dy * 19.2                                             # проезд — в % высоты кадра


def holds(c: dict, drift: tuple[float, float], fps: int) -> bool:
    """Дрейф не открывает край: в любой момент плана кадр крупнее сдвига. Кадр, сдвинутый под надпись (offsetY), уже стоит
    у самого своего края — запас считается от него (проба 24.12: дрейф вниз открыл сверху чёрные 3–5 точек). У кадра на
    поле (fill) по вертикали можно: поле на то и есть."""
    s0, s1 = c.get("pushIn") or [1.0, 1.0]
    n, field = max(1, c["durationInFrames"]), bool(c.get("fill") or c.get("fillColor"))
    off = float(c.get("offsetY") or 0) / 19.2                                    # % высоты кадра
    for f in range(n + 1):
        room = (s0 + (s1 - s0) * bezier(TOKENS["ease"]["move"], f / n) - 1.0) * 50 + 1e-6
        if abs(drift[0]) * f / fps > room or not field and abs(off + drift[1] * f / fps) > room:
            return False
    return True


def camera(clips: list[dict], flows: list[dict], fps: int, rng, style: str = "apple", most: float | None = None) -> list[dict]:
    """Виртуальная камера на реальных планах: наезд 1.00 → 1.06–1.075 (кривая move) и движение за план — проезд
    ≤ 3 % кадра и/или поворот ≤ 1.2° (camera.pan / camera.roll), в сторону движения конца прошлого плана, если оно
    было; иначе — по палитре MOVES. Кадр к концу плана крупнее ровно настолько, чтобы края не открылись.
    Не трогает луп, стоп-кадр, медленный показ детали, кадр на поле (offsetY / fill) и 3D-сцены: у них своя камера.
    flows[i] = {"start": (dx, dy), "end": (dx, dy)} в % кадра/с. most — наезд за план не больше (спокойная музыка, audio/pace).
    → проверки склеек: [{"cut": i, "angle": град | None}]."""
    tm = TOKENS["timing"]
    lo, hi = tm["camera_push"]
    vmax = tm["drift_max_pct_per_s"]
    has_loop = any(c.get("role") == "loop" for c in clips)
    checks = []
    vel: dict[int, tuple[float, float]] = {}             # движение камеры плана, % кадра/с (для проверки склеек)
    for i, c in enumerate(clips):
        if c.get("role") == "loop" or c.get("freeze") or c.get("act") or c.get("lib3d"):
            # луп кончается кадром 0 — его камеру не трогаем; у сцены 3D камера своя, кадр ровно по экрану (проба 27.12:
            # дрейф монтажа открыл под концовкой чёрную полосу в 12 точек)
            continue
        s0 = (c.get("pushIn") or [1.0, 1.0])[0]
        cam = {"motionBlur": 6 if any((c.get(k) or {}).get("type") in ("push", "whip")
                                      for k in ("transitionIn", "transitionOut")) else 0}
        drift = None
        if i > 0 and i - 1 < len(flows) and flows[i - 1].get("end"):
            ex, ey = flows[i - 1]["end"]
            own = flows[i].get("start", (0.0, 0.0)) if i < len(flows) else (0.0, 0.0)
            v = math.hypot(ex, ey)
            if v >= 0.3:
                k = min(vmax, v) / v
                # картинка B уже едет сама — добавляем столько, чтобы общее движение шло туда же
                drift = (round(ex * k - own[0] * 0.5, 3), round(ey * k - own[1] * 0.5, 3))
                n = math.hypot(*drift)
                if n > vmax:
                    drift = (round(drift[0] * vmax / n, 3), round(drift[1] * vmax / n, 3))
        if i > 0 and not c.get("detailPull"):
            # наезд не у плана 0: его масштаб на кадре 0 = кадр лупа; у «детали → целого» свой отъезд
            c["pushIn"] = [round(s0, 3), round(s0 * min(rng.uniform(lo + 0.04, hi), most or 9.0), 3)]
        moving = not (c.get("detailPull") or c.get("offsetY") or c.get("fill") or c.get("fillColor")
                      or s0 < 1.0 or (i == 0 and has_loop))
        T = max(1, c["durationInFrames"]) / fps
        if moving:
            mv = MOVES[i % len(MOVES)]
            own_f = (flows[i].get("end") or flows[i].get("start")) if i < len(flows) else None
            if drift and math.hypot(*drift) > 1e-6:      # продолжаем движение прошлого плана (§4.1)
                n = math.hypot(*drift)
                dx, dy, roll = drift[0] / n, drift[1] / n, 0.0
            elif own_f and math.hypot(*own_f) >= 0.3:    # картинка едет сама — камера с ней, а не навстречу
                n = math.hypot(*own_f)
                dx, dy, roll = own_f[0] / n, own_f[1] / n, mv.get("roll", 0.0) * ROLL_DEG
            else:
                (dx, dy), roll = mv["pan"], mv.get("roll", 0.0) * ROLL_DEG
            if c.get("level") or c.get("pack") and dy < 0:
                # надпись у самого чехла (planner/story) — вверх-вниз кадр не едет; над упаковкой стоят логотип и сайт —
                # вверх не едет (26.12, проба на 4 января: угол чехла закрыл «plaire.eu»)
                dx, dy = (1.0 if dx >= 0 else -1.0), 0.0
            s1 = max((c.get("pushIn") or [s0, s0])[1], round(s0 * min(rng.uniform(*PUSH_MOVE), most or 9.0), 3))
            c["pushIn"] = [round(s0, 3), round(s1, 3)]
            a = PAN_PCT
            while a > 0.4 and cover(a * dx, a * dy, roll) > s1 - 0.005:
                a -= 0.1
            if cover(0, 0, roll) > s1 - 0.005:
                roll = 0.0
            cam["pan"] = [0.0, 0.0, round(a * dx, 2), round(a * dy, 2)]
            if roll:
                cam["roll"] = [0.0, round(roll, 2)]
            vel[i] = (a * dx / T, a * dy / T)
        elif drift:
            # надпись у самого чехла (level) — вверх-вниз кадр не едет; сдвиг открыл бы край — остаётся ход вбок
            for way in ([] if c.get("level") or c.get("pack") and drift[1] < 0 else [drift]) + [(drift[0], 0.0)]:
                if math.hypot(*way) > 1e-6 and holds(c, way, fps):
                    cam["drift"], vel[i] = list(way), way
                    break
        if not cam["motionBlur"]:
            cam.pop("motionBlur")
        c["camera"] = cam
        if i > 0 and i - 1 < len(flows) and i < len(flows):
            a_end = flows[i - 1].get("end", (0.0, 0.0))
            ad = vel.get(i - 1, (0.0, 0.0))
            a_end = (a_end[0] + ad[0], a_end[1] + ad[1])
            b_start = flows[i].get("start", (0.0, 0.0))
            bv = vel.get(i, (0.0, 0.0))
            b_tot = (b_start[0] + bv[0], b_start[1] + bv[1])
            checks.append({"cut": i, "angle": angle(a_end, b_tot)})
    return checks


# ── проверки §7 (по timeline.json и плану) ──────────────────────────────────────────────────────────────

def qc(props: dict, fps: int, unit: float, text_motion: list[str], cut_angles: list[dict] | None = None) -> tuple[list[str], list[str]]:
    """→ (ошибки, предупреждения). Ошибки — пересборка; предупреждения — в отчёт."""
    errs, warns = [], []
    screens, clips = props.get("screens") or [], props.get("clips") or []
    tl = timeline(screens, fps)
    beat = unit * fps
    if any(a["curve"] == "linear" for a in tl):
        errs.append("motion: линейная кривая не у дрейфа камеры")
    for a in tl:
        lim = 0.08 if a["spring"] == "magnet" else 0.03
        if a["overshoot"] > lim:
            errs.append(f"motion: перелёт {a['preset']} {a['overshoot'] * 100:.1f} % > {lim * 100:.0f} %")
    if screens:
        m0 = screens[0].get("motion") or {}
        if (m0.get("enter") or {}).get("preset") != "settle" or screens[0].get("from") != 0:
            errs.append("motion: хук на кадре 0 — только settle")
    for k, sc in enumerate(screens):
        m = sc.get("motion")
        if not m:
            errs.append(f"motion: надпись {k + 1} без анимации")
            continue
        if k and m["enter"]["preset"] == "settle":
            errs.append(f"motion: settle не у хука (надпись {k + 1})")
        how = m["enter"]["preset"]
        if not m.get("accent") and sc["durationInFrames"] > 1.5 * fps and sc.get("role") != "loop" and how not in SELF_ACCENT:
            errs.append(f"motion: надпись {k + 1} без акцента дольше 1.5 с")
        if not m.get("exit") and not sc.get("holdEnd") and k < len(screens) - 1:
            errs.append(f"motion: надпись {k + 1} без выхода")
        if k and how != "click_in":                          # точка развязки — на щелчок, а не на долю
            land = sc["from"] + m["enter"]["land"]
            grid = beat / 2 if m["enter"].get("half") else beat   # ответ истории — можно и в полудолю
            if abs(land - round(land / grid) * grid) > 1.0 + 1e-6:
                errs.append(f"motion: посадка надписи {k + 1} не на долю ({land} кадр)")
        a = m.get("accent")
        if a and a["preset"] == "scale_punch":
            al = sc["from"] + a["land"]
            if abs(al - round(al / beat) * beat) > 1.0 + 1e-6:
                warns.append(f"motion: удар акцента надписи {k + 1} не на долю (не хватило места)")
    if len(set(text_motion)) < 4:
        errs.append(f"motion: пресетов текста {len(set(text_motion))} < 4")
    if any(((sc.get("motion") or {}).get("exit") or {}).get("preset") not in (None, "blur_out") for sc in screens):
        errs.append("motion: надпись должна гаснуть на своём месте (blur_out)")
    # одновременно ≤ 3 элементов: надписи (слова фразы — один), переходы, 3D-слои
    n_fr = props.get("durationInFrames", 0)
    for f in range(0, n_fr, 2):
        act = 0
        for sc in screens:
            m = sc.get("motion") or {}
            rel = f - sc["from"]
            if 0 <= rel < sc["durationInFrames"]:
                parts = [m.get("enter"), m.get("accent"), m.get("exit")]
                if any(p and p.get("start") is not None and p["start"] <= rel <= p.get("land", p.get("end", 0)) for p in parts):
                    act += 1
        for c in clips:
            t = c.get("transitionIn") or {}
            if t.get("type") not in (None, "cut") and c["from"] <= f < c["from"] + t.get("frames", 0):
                act += 1
        for l3 in props.get("threeD") or []:
            if l3["from"] <= f < l3["from"] + l3["durationInFrames"]:
                act += 1
        if act > 3:
            errs.append(f"motion: одновременно {act} анимаций на кадре {f}")
            break
    for c in clips:
        if any((c.get(k) or {}).get("type") in ("push", "whip") for k in ("transitionIn", "transitionOut")) \
                and not (c.get("camera") or {}).get("motionBlur"):
            errs.append("motion: push/whip без motion blur")
            break
    # склейка в 3D-сцену гибрида или из неё: под сценой (Stage на весь кадр) реальный план не виден, своё движение
    # у Blender-клипа — угол по потоку исходника там ничего не значит (19.12: «угол 160°» на входе в финал)
    covered = [(st["from"], st["from"] + st["durationInFrames"]) for st in props.get("stages") or []]
    whole = [c for c in clips if not c.get("part")]        # склейки, добавленные внутри дубля (planner/tune), — не планы

    def hidden(k: int) -> bool:
        if not 0 <= k < len(whole):
            return False
        c = whole[k]
        a0, a1 = c["from"], c["from"] + c["durationInFrames"]
        return bool(c.get("lib3d")) or any(x0 <= a0 + 1 and a1 - 1 <= x1 for x0, x1 in covered)

    for ca in cut_angles or []:
        if hidden(ca["cut"]) or hidden(ca["cut"] - 1):
            continue
        if ca["angle"] is not None and ca["angle"] >= 45:
            warns.append(f"движение на склейке {ca['cut']}: угол {ca['angle']}° ≥ 45° (кадры едут в разные стороны)")
    return errs, warns


def static_runs(video: Path, fps: int = 30, limit_s: float = 1.0) -> list[str]:
    """Нет статичных отрезков > 1.0 с (разница соседних кадров ≈ 0)."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    prev, run, worst, t, step = None, 0, 0.0, 0, max(1, fps // 10)
    i = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i % step == 0:
            g = cv2.cvtColor(cv2.resize(f, (108, 192)), cv2.COLOR_BGR2GRAY).astype(np.float32)
            if prev is not None:
                if float(np.abs(g - prev).mean()) < 0.12:
                    run += step
                    worst = max(worst, run / fps)
                else:
                    run = 0
            prev = g
        i += 1
    cap.release()
    return [f"статичный отрезок {worst:.1f} с > {limit_s} с"] if worst > limit_s else []


def held(diffs: list[float], clips: list[dict]) -> list[tuple[int, int]]:
    """Съёмка встала перед склейкой: куску не хватило кадров, и последний показали ещё раз (превью на 30 декабря).
    diffs — разница кадра с прошлым; → [(номер плана с 1, первый стоящий кадр)]. План, где и так ничего не движется, не
    считается; у 3D-сцен покой перед склейкой нарочно."""
    out = []
    for k, c in enumerate(clips):
        a, z = c["from"], c["from"] + c["durationInFrames"]
        if c.get("lib3d") or c.get("freeze") or z - a < 10 or z >= len(diffs):         # после последнего плана склейки нет
            continue
        lead = min(3, z - a - 7)
        usual = sorted(diffs[z - lead - 5:z - lead])[2]
        still = [i for i in range(z - lead, z + 1) if diffs[i] < 0.2 * usual]          # z — первый кадр нового плана в прежней крупности
        if usual > 0.8 and still:
            out.append((k + 1, still[0]))
    return out


def held_frames(video: Path, clips: list[dict], fps: int = 30) -> list[str]:
    """То же по готовому файлу — словами для отчёта."""
    import cv2
    import numpy as np

    cap, prev, diffs = cv2.VideoCapture(str(video)), None, []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, (270, 480), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(g - prev).mean()))
        prev = g
    cap.release()
    return [f"план {k}: картинка стоит перед склейкой на {i / fps:.2f} с" for k, i in held(diffs, clips)]


# ── график кривых для владельца (§8.8): время → значение, текст и камера ───────────────────────────────

def bezier(p: list[float], x: float) -> float:
    """CSS cubic-bezier(p) в точке x (как Easing.bezier)."""
    x1, y1, x2, y2 = p
    lo, hi = 0.0, 1.0
    for _ in range(40):
        t = (lo + hi) / 2
        bx = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
        lo, hi = (t, hi) if bx < x else (lo, t)
    t = (lo + hi) / 2
    return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3


def spring_x(name: str, t: float) -> float:
    p = TOKENS["spring"][name]
    w, z = 2 * math.pi / p["duration"], 1 - p["bounce"]
    if t <= 0:
        return 0.0
    if z >= 1:
        return 1 - (1 + w * t) * math.exp(-w * t)
    wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))


def curves_png(tl: dict, total_frames: int, fps: int, out: Path) -> Path:
    """Полосы: каждая анимация текста (вход / акцент / выход) и наезд камеры каждого плана, 0 → 1 по времени."""
    import cv2
    import numpy as np

    rows = [a for a in tl["text"] if a["part"] != "drift"] + [
        {"element": f"cam{c['clip']}", "part": "camera", "preset": "push", "start": c["from"],
         "land": c["from"] + c["frames"], "curve": "move", "spring": None} for c in tl["camera"]]
    W, H, pad = 1400, 46, 170
    img = np.full((H * len(rows) + 40, W, 3), 255, np.uint8)
    sx = (W - pad - 20) / max(1, total_frames)
    for k, a in enumerate(rows):
        y0 = 30 + k * H
        cv2.putText(img, f"{a['element']} {a['preset']}"[:22], (6, y0 + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 40), 1)
        cv2.line(img, (pad, y0 + H - 8), (W - 20, y0 + H - 8), (225, 225, 225), 1)
        pts = []
        dur = max(1, a["land"] - a["start"])
        for f in np.linspace(a["start"], a["start"] + (dur * 1.6 if a["spring"] else dur), 80):
            x = (f - a["start"]) / dur
            v = spring_x(a["spring"], (f - a["start"]) / fps) if a["spring"] else bezier(TOKENS["ease"][a["curve"]], min(1, x))
            if a["part"] == "exit":
                v = 1 - v
            pts.append((int(pad + f * sx), int(y0 + H - 8 - v * (H - 14))))
        cv2.polylines(img, [np.array(pts, np.int32)], False, (23, 54, 125) if a["part"] != "camera" else (90, 90, 90), 2)
    for s in range(0, int(total_frames / fps) + 1):                 # секунды
        x = int(pad + s * fps * sx)
        cv2.line(img, (x, 18), (x, img.shape[0] - 4), (200, 200, 200), 1)
        cv2.putText(img, f"{s}s", (x + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (120, 120, 120), 1)
    cv2.imwrite(str(out), img)
    return out
