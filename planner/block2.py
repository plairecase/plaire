"""Блок 2 (критик 21.12, владелец «Сделай все блоки которые надо»): звук и текст как у монтажёра бренда.

* Мало текста: хук + ещё 1–2 надписи на ролик, каждая держится ≥ 1.5 с. Разбор 21.12: у нас 3.9 смены надписи на
  10 с и текст 56 % времени, у референсов 1.4 и 33 %. Остальные биты идут без текста — картинку смотрят.
* Одна система шрифта: одна раскладка (L1: TikTok Sans 92 px, белый с мягкой тенью, сверху мягкий градиент),
  один вход, один акцент, один уход. Тёмных плашек нет (режиссёр: «серые плашки выглядят дёшево»).
* Звук только на событиях: склейка, настоящий щелчок / магнит, 3D-переход, карточка конца; не больше sfx_max
  событий на ролик. Звуков входа надписей, акцентов и лишних ударов нет (16.12: «SFX перегружен»).

Включается config.json → block2.enabled (ролик дня) или block2.preview (только тестовые прогоны preview:…).
Тексты не переписываются: надпись бита либо остаётся слово в слово, либо бит идёт без надписи.
"""
from __future__ import annotations

import math
from itertools import product

from agents.beats import BEATS, LOOP_ALIASES, reading_s
from qc import claims as claims_mod, inside

TEXTS_MAX = 3
TEXT_MIN_S = 1.5
SFX_MAX = 5
# одна система шрифта (MotionText): хук стоит с кадра 0, остальные — один и тот же вход, акцент и уход. Слова проявляются
# на своих местах: вверх надпись не едет (владелец 23.12: «Я не хочу чтобы он поднимался»)
ENTER = "blur_in"
ACCENT = "color_sweep"
EXIT = "blur_out"
PUNCH_LEAD, PUNCH_MIN = 0.25, 0.25    # развязка шутки: за сколько до щелчка она проявляется; меньший сдвиг не заметен
EVENT_GAP = 0.9            # с между звуками разных событий (склейки не «строчат»)
CARD_GAP = 0.3             # до щелчка карточки конца: он тихий, «вжух» склейки перед ним не теряется


def settings(cfg: dict, preview: bool) -> dict | None:
    """Настройки блока 2 для запуска или None (выключен)."""
    b2 = (cfg or {}).get("block2") or {}
    if not (b2.get("enabled") or (preview and b2.get("preview"))):
        return None
    return {"texts_max": int(b2.get("texts_max") or TEXTS_MAX), "text_min_s": float(b2.get("text_min_s") or TEXT_MIN_S),
            "sfx_max": int(b2.get("sfx_max") or SFX_MAX)}


def wait_s(click: float, dur: float, text: str, unit: float) -> float:
    """На сколько после склейки ждёт развязка, чтобы прийти вместе со щелчком: click и dur — от начала плана."""
    late = min(click - PUNCH_LEAD, dur - max(TEXT_MIN_S, reading_s(text)))
    late = math.floor(late / (unit / 2) + 1e-6) * unit / 2 if unit > 0 else 0.0
    return late if late >= PUNCH_MIN else 0.0


def punch(props: dict, sfx: list[dict], unit: float) -> float:
    """Развязка шутки (agents/bank) — вместе со щелчком, а не сразу после склейки: пауза, пока чехол открыт, и фраза,
    когда его закрывают. К щелчку она уже проявилась (PUNCH_LEAD), стоит не меньше TEXT_MIN_S и успевает прочитаться;
    вход — на полудолю от склейки. → на сколько секунд позже (0 — не двигали)."""
    fps = props["fps"]
    sc = next((s for s in reversed(props.get("screens") or []) if s.get("role") == "close_click" and s.get("text")), None)
    cl = next((c for c in props.get("clips") or [] if sc and c["from"] <= sc["from"] < c["from"] + c["durationInFrames"]), None)
    if not cl or unit <= 0:
        return 0.0
    t0, t1 = cl["from"] / fps, (cl["from"] + cl["durationInFrames"]) / fps
    click = next((x["t"] for x in sfx if x.get("kind") == "magnet" and not x.get("t3d") and t0 <= x["t"] < t1), None)
    if click is None:
        return 0.0
    end = (sc["from"] + sc["durationInFrames"]) / fps
    late = wait_s(click - t0, end - t0, sc["text"], unit)
    if not late:
        return 0.0
    n = round((t0 + late) * fps) - sc["from"]
    sc["from"], sc["durationInFrames"] = sc["from"] + n, sc["durationInFrames"] - n
    return round(late, 2)


def _text(b: dict) -> str:
    os_ = b.get("on_screen")
    return (os_.get("text") or "") if isinstance(os_, dict) else (os_ or "")


def _is_loop(b: dict) -> bool:
    return b.get("role") == "loop" or b.get("role") in LOOP_ALIASES


def few_texts(script: dict, unit: float, keep: int = TEXTS_MAX, min_s: float = TEXT_MIN_S) -> tuple[dict, list[str]]:
    """Хук + до keep−1 надписей, каждая на бите ≥ min_s (и не короче времени чтения). → (сценарий, снятые тексты).

    Какие остаются: сначала надписи-утверждения, которые кадр доказывает (щелчок, магнит, «внутри», размер —
    у них свой кусок дубля, Блок 1), потом надпись последнего бита (последняя мысль перед карточкой), потом
    более длинные биты. Тексты не меняются; снятая надпись — бит без текста."""
    beats = [dict(b) for b in script.get("beats") or []]
    body = [b for b in beats if not _is_loop(b)]
    if not body:
        return script, []
    units = lambda b: b["beats"][1] - b["beats"][0] + 1          # noqa: E731
    dur = lambda b: units(b) * unit - (b.get("card_s") or 0.0)   # noqa: E731 — у последнего бита до карточки
    hook = body[0] if _text(body[0]) else None
    rest = [b for b in body[1:] if _text(b)]
    fits = [b for b in rest if dur(b) + 1e-6 >= max(min_s, reading_s(_text(b)))]
    last = body[-1]
    fits.sort(key=lambda b: (not claims_mod.claims(_text(b)), b is not last, -dur(b), b["beats"][0]))
    chosen = {id(b) for b in fits[:max(0, keep - (1 if hook else 0))]}
    dropped = []
    for b in rest:
        if id(b) not in chosen:
            dropped.append(_text(b))
            b["on_screen"] = None
            b.pop("text_anim", None)
    if not dropped:
        return script, []
    # луп повторяет кадр хука — его надпись остаётся (это надпись хука, не новая)
    return {**script, "beats": beats}, dropped


def type_system(screens: list[dict]) -> None:
    """Одна раскладка для всех надписей ролика: L1, без плашек (L4 / box) и без «субтитров»."""
    for sc in screens:
        if sc.get("stage") or sc.get("three"):
            continue                                       # подписи 3D-сцен гибрида — свой стиль сцены
        sc["layout"] = "L1"
        sc["plate"] = False
        sc.pop("box", None)
        if sc.get("anim") not in (None, "none"):
            sc["anim"] = "reveal"


def _event(c: dict) -> str:
    """Чем вызван звук: 3D-переход, щелчок/магнит, карточка, логотип финала, склейка или украшение."""
    if c.get("t3d"):
        return "t3d"
    if c["kind"] in ("magnet", "click", "scene"):             # scene — удары из симуляции (audio/scene_sound.py)
        return "action"
    if c.get("card"):
        return "card"
    if c["kind"] == "rise":
        return "logo"
    if c.get("cut") is not None and c["kind"] in ("whoosh", "shutter", "flicker"):
        return "cut"
    return "decor"


def events_only(cues: list[dict], cap: int = SFX_MAX) -> list[dict]:
    """Звук только на событиях, не больше cap событий на ролик.

    Украшения (вход надписи, акцент, тап выноски, удар наезда, блик) не звучат. Слои одного события (разгон +
    основной «вжух» 3D-перехода, щелчок + удар магнита) считаются одним событием. Звук самой 3D-сцены — тихая подложка
    на всю сцену, не событие: в счёт не идёт. Сначала действия, 3D-переход, карточка и логотип; оставшиеся места —
    склейкам: сперва смене места, потом мягким (старт хука, склейка внутри дубля), начиная с самых разнесённых (не теснее
    EVENT_GAP), чтобы звук не «строчил». Все оставшиеся звуки обязательные (audio.mix.pick их не режет)."""
    groups: list[list[dict]] = []
    for c in sorted(cues, key=lambda c: c["t"]):
        ev = _event(c)
        if ev == "decor":
            continue
        key = ("t3d",) if ev == "t3d" else (("cut", c["cut"]) if ev == "cut" else (ev, round(c["t"], 1)))
        g = next((g for g in groups if g[0][0] == key and (ev != "t3d" or abs(g[-1][1]["t"] - c["t"]) < 1.5)), None)
        if g:
            g.append((key, c))
        else:
            groups.append([(key, c)])
    t_of = lambda g: min(c["t"] for _, c in g)                     # noqa: E731
    bed = lambda g: all(c["kind"] == "scene" for _, c in g)        # noqa: E731
    soft = lambda g: all(c.get("soft") for _, c in g)              # noqa: E731
    first = [g for g in groups if g[0][0][0] != "cut" and not bed(g)]
    cuts = [g for g in groups if g[0][0][0] == "cut"]
    # щелчок на каждом закрытии чехла не режется лимитом (владелец 22.12), остальное — в оставшиеся места
    shut = [g for g in first if any(c.get("shut") for _, c in g)]
    rest = sorted((g for g in first if not any(c.get("shut") for _, c in g)), key=t_of)
    kept = shut + rest[:max(0, cap - len(shut))]

    def room(g):
        return min((abs(t_of(g) - t_of(k)) * (EVENT_GAP / CARD_GAP if any(c.get("card") for _, c in k) else 1.0) for k in kept),
                   default=99.0)
    # склейки: жадно — каждый раз та, что дальше всех от уже звучащих (при равенстве — раньше)
    while len(kept) < cap:
        free = [g for g in cuts if room(g) + 1e-6 >= EVENT_GAP]
        if not free:
            break
        best = max(free, key=lambda g: (not soft(g), room(g), -t_of(g)))
        cuts.remove(best)
        kept.append(best)
    kept += [g for g in groups if bed(g)]
    out = []
    for g in sorted(kept, key=t_of):
        for _, c in g:
            out.append({**c, "force": True})
    return out


TEXT_NOTE = ("On-screen text is deliberately sparse (brand style): the hook plus at most two short lines, each held "
             "at least 1.5 s; shots without text are intentional — do not fail or ask for more text because of them.")


def need_s(b: dict) -> float:
    """Сколько секунд нужно биту: минимум роли, а с надписью — время чтения и не меньше TEXT_MIN_S (22.12: сдвиг
    склейки на сильную долю оставлял «Room for two.» 1.3 с на быстром треке)."""
    txt = _text(b)
    return max(BEATS.get(b.get("role"), {}).get("min_s", 0.5), reading_s(txt) if txt else 0.0, TEXT_MIN_S if txt else 0.0)


SHORT_S = 7.0              # ролик короче — на такт длиннее (быстрая доля: 16 долей на 77 BPM — 6.2 с, кадры мелькают)


def fit_bars(script: dict, unit: float) -> dict:
    """Длина сценария под темп трека — целыми тактами (владелец 22.12: «Используй более разнообразную музыку»).

    Сценарий — 16 долей. На 81–83 BPM (доля 0.74 с) это 11.8 с при пределе max_s 10.5, и такие треки не звучали никогда:
    ролик на такт короче, доли отдают биты с самым большим запасом, надписи успевают прочитаться. На быстрой доле
    короче SHORT_S — на такт длиннее, доли поровну. Не выходит — сценарий как был."""
    lim, beats = script.get("max_s"), [dict(b) for b in script.get("beats") or []]
    us = [b["beats"][1] - b["beats"][0] + 1 for b in beats]
    if not lim or not beats:
        return script
    if sum(us) * unit > lim + 1e-6:
        want = int(lim / unit + 1e-6) // 4 * 4
        lo = [1 if _is_loop(b) else max(1, math.ceil(need_s(b) / unit - 1e-9)) for b in beats]
        lo[0] = max(lo[0], math.ceil(inside.MIN_HOOK_S / unit - 1e-9))
        while sum(us) > max(want, 8):
            k = max(range(len(us)), key=lambda i: (us[i] - lo[i], us[i], -i))
            if us[k] <= lo[k]:
                return script
            us[k] -= 1
    elif sum(us) * unit < SHORT_S and (sum(us) + 4) * unit <= lim:
        was, body = list(us), [i for i, b in enumerate(beats) if not _is_loop(b)]
        for _ in range(4):
            us[min(body, key=lambda i: (us[i] / was[i], -i))] += 1
    else:
        return script
    at = 1
    for b, u in zip(beats, us):
        b["beats"], at = [at, at + u - 1], at + u
    return {**script, "beats": beats}


HOOK_LATE_S = 3.2          # длиннее хук ради сильной доли не делаем: первая склейка уходит за третью секунду
STRONG_TRIES = 12          # столько раскладок пробует монтаж (каждая — подбор кадров, миллисекунды)


def strong_layouts(script: dict, unit: float, ib: float, card_min: float = 1.0) -> list[tuple[dict, int]]:
    """Раскладки долей, в которых больше склеек стоит на сильных долях (1-я и 3-я доля такта), — от лучшей к худшей.
    Ролик начинается на первой доле такта (Beat This!), поэтому сильная доля — каждые 2 доли трека от 0.

    22.12: двигалась только граница последних двух битов и только на одну сторону — на сильные доли попадала каждая
    четвёртая склейка (симуляция 72 сценариев на 10 темпах), в шутках запаса — «0 из 2». Теперь двигаются все склейки,
    и первая тоже: открытие чехла в куске такой длины проверяет подбор кадров. Каждый бит не короче своего минимума,
    надпись успевает прочитаться, карточке конца остаётся не меньше card_min; длина ролика та же.
    → [(сценарий, сколько склеек передвинуто)]; уже всё на сильных долях или нечем двигать — пусто."""
    step = max(1, round(2 * ib / unit))
    body = [b for b in script.get("beats") or [] if not _is_loop(b)]
    if step <= 1 or len(body) < 2:
        return []                                          # каждая доля сетки уже на сильной доле
    ends = [b["beats"][1] for b in body]
    strong = lambda es: sum(e % step == 0 for e in es[:-1])      # noqa: E731
    lo = [need_s(b) for b in body]                         # с
    if script.get("proof"):                                # хук-доказательство: открытие и ≥ 1 с внутри
        lo[0] = max(lo[0], inside.MIN_HOOK_S)
    late = max(ends[0], math.floor(HOOK_LATE_S / unit + 1e-9))
    card, ways = float(body[-1].get("card_s") or 0.0), []
    for cut in product(*[sorted({e, *(x for x in range(max(step, e - step), e + step + 1) if x % step == 0)})
                         for e in ends[:-1]]):
        new = [*cut, ends[-1]]
        us = [y - x for x, y in zip([0, *new], new)]
        if strong(new) <= strong(ends) or new[0] > late or any(u * unit < m - 1e-6 for u, m in zip(us, lo)):
            continue
        cs = min(card, us[-1] * unit - lo[-1]) if card else 0.0
        if card and cs < card_min - 1e-6:
            continue                                       # надпись последнего бита + карточка не помещаются
        longest = max([u * unit for u in us[:-1]] + [us[-1] * unit - cs])
        ways.append((-strong(new), sum(abs(x - y) for x, y in zip(new, ends)), longest, new, round(cs, 3)))
    out = []
    for _, _, _, new, cs in sorted(ways)[:STRONG_TRIES]:
        moved, k, beats = sum(x != y for x, y in zip(new, ends)), 0, []
        for b in script["beats"]:
            if _is_loop(b):
                beats.append(dict(b))
                continue
            b2 = {**b, "beats": [(new[k - 1] if k else 0) + 1, new[k]]}
            if b2.get("card_s"):
                b2["card_s"] = cs
            beats.append(b2)
            k += 1
        out.append(({**script, "beats": beats}, moved))
    return out


def strong_share(cut_s: list[float], beats: list[float], downbeats: list[float], tol: float = 0.06) -> tuple[int, int]:
    """Сколько склеек на сильных долях (первая и третья доля такта по сетке трека) → (на сильных, всего)."""
    strong = list(downbeats)
    for d in downbeats:
        i = min(range(len(beats)), key=lambda j: abs(beats[j] - d)) if beats else None
        if i is not None and i + 2 < len(beats):
            strong.append(beats[i + 2])
    on = sum(1 for t in cut_s if strong and min(abs(t - x) for x in strong) <= tol)
    return on, len(cut_s)

