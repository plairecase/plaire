"""Монтаж под музыку: склейки — на удары трека, темп ролика — под его характер.

Бриф владельца 31.12: «Также я хочу чтобы музыка попадала под переходы или если более спокойная музыка, то более спокойный темп
видео». Карта ударов — audio/accents, характер куска — audio/pace; здесь — как из них складывается ролик (planner/story):

* склейка на упаковку с логотипом важнее всех, потом щелчок магнита, потом остальные склейки;
* из нескольких годных кусков трека берётся тот, где склейки ложатся на удары, и только потом — подбор по кадрам;
* спокойный кусок — ролик длиннее, планов меньше, склейки простые; энергичный — короче, и к планам добавляются склейки
  внутри того же дубля: место и действие те же, кадр чуть ближе.

Включается в config.json: music.accents и music.pace. Выключено — подбор и звук те же, что без этого модуля.
"""
from __future__ import annotations

from audio import accents, pace
from planner import first

WEIGHT = {"pack": 1.6, "click": 0.8, "cut": 0.6}     # чего стоит удар на склейке: логотип, щелчок, остальные
WEAK = 0.3                   # доля без удара (оценка ниже STRONG) почти не считается
ALL = 1.0                    # логотип и ещё хотя бы одна склейка — в удар: ради этого всё и считается
PAUSE = 0.4                  # музыка замолкает на доле прямо перед щелчком — он слышнее
BEST = 3                     # столько кусков трека проверяем по кадрам, остальные отсеиваем по долям
TRACKS = 3                   # и столько треков пробуем, если склейки не легли
GOAL = 2                     # из трёх склеек на ударе — не меньше двух, и логотип обязательно
MANY = 6                     # столько годных кусков трека просим у audio/music
OFF_TOTAL, OFF_FIRST = 1.5, 3.0                      # секунда мимо длины ролика или первой склейки (правила характера). Первая дороже:
#                                                      поздний первый рез выдаёт энергичную музыку за спокойную (проба 31.12: 2,8 с)
BAR = 0.8                    # спокойный: склейка на первой доле такта
PART_S, BEFORE_S, AFTER_S = 0.9, 0.3, 0.5            # добавленная склейка: кусок не короче, не ближе к щелчку до и после
PUNCH = 0.07                 # и крупность на ней меняется хотя бы настолько
ROOM = 0.5                   # план, который можно разрезать, энергичному ролику нужнее
CUT_IN, CUT_OUT = 7, 5       # наезд со смазом на упаковку, кадров
SOUNDS = ("whoosh", "shutter", "flicker", "hit")     # звуки склеек: у спокойного ролика их нет


# ------------------------------------------------------------------ что включено и какой кусок играет
def settings(cfg: dict, trial: bool = False) -> dict | None:
    """config.music → {"weight": вес ударов или 0, "pace": правила характера или None}; None — всё выключено."""
    m = (cfg or {}).get("music") or {}
    w = float(m.get("accent_weight") or 1.0) if pace.on(m.get("accents"), trial) else 0.0
    p = pace.settings(cfg, trial)
    return {"weight": w, "pace": p} if w or p else None


def of(piece, st: dict | None) -> dict | None:
    """Кусок трека → чем он ведёт подбор: {"marks", "weight", "kind", "rules", "room"}. None — карты нет или выключено."""
    if not st or piece is None or not getattr(piece, "marks", None):
        return None
    p = st.get("pace")
    kind = pace.kind(getattr(piece, "feel", None), p["edges"]) if p else None
    return {"marks": piece.marks, "weight": st.get("weight") or 0.0, "kind": kind, "rules": first.rules(kind, dict(p[kind]) if p else {}),
            "room": getattr(piece, "room_s", None)}


def pieces(track) -> list:
    """Куски этого трека: тот, что выбран по звуку, и остальные годные."""
    return [track, *(getattr(track, "others", None) or [])]


def asked(track, st: dict) -> list[tuple[int, object]]:
    """Они же с номерами; проба просит музыку одного характера — только такие куски (нет ни одного — пусто)."""
    all_ = list(enumerate(pieces(track)))
    same = [x for x in all_ if pace.kind(getattr(x[1], "feel", None), (st.get("pace") or {}).get("edges") or pace.EDGES) == st.get("only")]
    return same if st.get("only") else all_


def use(track, piece) -> None:
    """Трек играет с куска piece — тот же объект, чтобы всё, что о нём уже знает монтаж, осталось при нём."""
    if piece is track:
        return
    for k, v in vars(piece).items():
        if k not in ("others", "why", "even") and not (k == "lyrics" and not v):
            setattr(track, k, v)


# ------------------------------------------------------------------ оценка по долям, без кадров
def worth(t: dict, at: float, what: str) -> float:
    """Чего стоит склейка (или щелчок) в эту секунду ролика."""
    score = accents.at(t["marks"], at, accents.NEAR_S)[0]
    return t["weight"] * WEIGHT[what] * (score if score >= accents.STRONG else WEAK * score)


def click(t: dict, at: float, ib: float) -> float:
    """Щелчок в секунду at: удар под ним и пауза в музыке перед ним."""
    return worth(t, at, "click") + t["weight"] * PAUSE * (accents.at(t["marks"], at - ib, accents.NEAR_S)[1] == "B")


def click_most(t: dict) -> float:
    return t["weight"] * (WEIGHT["click"] + PAUSE)


def _off(x: float, lo_hi) -> float:
    return max(0.0, lo_hi[0] - x, x - lo_hi[1]) if lo_hi else 0.0


def layout(t: dict, unit: float, parts: tuple[int, int, int, int], half: int, bar: int) -> float:
    """Прибавка к оценке длин (planner/story.layouts): удары на склейках и длины под характер куска."""
    a, b, c, d = parts
    first, second, pack, n = a, a + b, a + b + c, a + b + c + d
    r = t["rules"]
    got = [worth(t, x * unit, w) for x, w in ((first, "cut"), (second, "cut"), (pack, "pack"))]
    on = [g >= t["weight"] * WEIGHT[w] * accents.STRONG - 1e-9 for g, w in zip(got, ("cut", "cut", "pack"))] if t["weight"] else [False] * 3
    out = sum(got) + t["weight"] * ALL * (on[2] and sum(on) >= GOAL)
    out -= OFF_TOTAL * _off(n * unit, r.get("total_s")) + OFF_FIRST * _off(first * unit, r.get("first_s"))
    if r.get("cuts") == "bar":
        out += BAR * sum(x % bar == 0 for x in (first, second, pack)) / 3
    elif r.get("cuts") == "accent":                         # любая доля с ударом: прибавка за 1-ю и 3-ю доли не нужна
        out -= 0.6 * (first % half == 0) + 0.6 * (second % half == 0)
    if int(r.get("shots") or 4) > 4:                        # есть что разрезать: «внутри» и план после щелчка
        out += ROOM * (b * unit >= 2 * PART_S - 1e-6) + ROOM * (c * unit >= 0.75 + AFTER_S + PART_S - 1e-6)
    return out


# ------------------------------------------------------------------ готовый план: что легло на удары
def hidden(c: dict) -> bool:
    """Щелчок в 3D-сцене: второй бит того же куска, склейки перед ним нет."""
    return c.get("act") is True and c.get("role") == "close_click"


def hits(props: dict, marks: list | None, sfx: list[dict], fps: int, late: float = 0.0) -> dict:
    """Склейки ролика и щелчок против ударов: {"cuts": [(секунда, вид, оценка, в удар ли)], "more" — добавленные внутри
    дубля, "pack", "click"}. late — насколько музыка в готовом файле звучит позже плана, с."""
    look = lambda x: accents.at(marks, x - late, accents.FRAME_S)                          # noqa: E731
    out = {"cuts": [], "more": [], "pack": False, "click": None}
    clips = props.get("clips") or []
    for c in clips[0 if clips and clips[0]["from"] else 1:]:       # перед чехлом ещё встанет кошелёк (planner/problem)
        if hidden(c):                                      # 3D-сцена идёт дальше — склейки не видно
            continue
        x = c["from"] / fps
        score, kind = look(x)
        good = score >= accents.STRONG
        out["more" if c.get("part") else "cuts"].append((round(x, 2), kind, round(score, 2), good))
        out["pack"] = out["pack"] or bool(good and c.get("pack"))
    shut = next(((c["from"] / fps, (c["from"] + c["durationInFrames"]) / fps) for c in props.get("clips") or [] if c.get("role") == "close_click"), None)
    at = next((x["t"] for x in sfx or [] if x.get("kind") == "magnet" and not x.get("t3d") and shut and shut[0] <= x["t"] < shut[1]), None)
    if at is not None:
        score, kind = look(at)
        out["click"] = (round(at, 2), kind, round(score, 2), score >= accents.STRONG)
    return out


def met(h: dict) -> bool:
    return h["pack"] and sum(c[3] for c in h["cuts"]) >= min(GOAL, len(h["cuts"]))


def rank(h: dict) -> tuple:
    return h["pack"], sum(c[3] for c in h["cuts"]), bool(h["click"] and h["click"][3]), round(sum(c[2] for c in h["cuts"]), 2)


def line(h: dict) -> str:
    """Строка отчёта: музыка и переходы."""
    say = lambda c: f"{c[0]:.1f}".replace(".", ",") + " с " + (accents.NAME[c[1]] if c[3] else "мимо удара")      # noqa: E731
    good = [c for c in h["cuts"] if c[3]]
    return (f"музыка и переходы: {len(good)} из {len(h['cuts'])} на акцентах (" + " · ".join(map(say, h["cuts"])) + ")"
            + ("" if not h["click"] else ", щелчок — в удар" if h["click"][3] else ", щелчок — не в удар")
            + (", склейки внутри дубля: " + " · ".join(map(say, h["more"])) if h.get("more") else ""))


def brief(h: dict | None, kind: str | None) -> dict:
    """То же для памяти роликов (used.json, манифест): потом сравнить с удержанием зрителей (agents/stats)."""
    return {**({"pace": kind} if kind else {}),
            **({"accents": {"on": sum(c[3] for c in h["cuts"]), "of": len(h["cuts"]), "pack": h["pack"], "click": bool(h["click"] and h["click"][3])}} if h else {})}


def pace_line(feel: dict | None, t: dict | None, props: dict, fps: int) -> str:
    """Строка отчёта: характер куска и что из него вышло."""
    clips = props.get("clips") or []
    n = sum(not hidden(c) for c in clips)
    word = "план" if n % 10 == 1 and n % 100 != 11 else "плана" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "планов"
    f = feel or {}
    num = lambda x: f"{x:.1f}".replace(".", ",")                                       # noqa: E731
    return (f"характер: {(t or {}).get('kind') or '?'} ({f.get('bpm', 0):.0f} BPM, {num(f.get('hits', 0))} атаки/с) → {n} {word}"
            + (f", первая склейка {num(clips[1]['from'] / fps)} с" if len(clips) > 1 else "")
            + f", ролик {num(props.get('durationInFrames', 0) / fps)} с")


# ------------------------------------------------------------------ вид склеек под характер
def dress(clips: list[dict], sfx: list[dict], rules: dict, sid: str = "") -> None:
    """Склейки плана — по характеру: у спокойного простые, у энергичного на упаковку — наезд со смазом."""
    if rules.get("blur") is False:
        for k, c in enumerate(clips):
            c.pop("transitionOut", None)
            if k and c.get("transitionIn"):
                c["transitionIn"] = {"type": "cut", "frames": 0}
        sfx[:] = [x for x in sfx if not x.get("zcut") and not (x["kind"] == "hit" and x.get("force"))]
    elif rules.get("blur"):
        k = next((k for k, c in enumerate(clips) if k and c.get("pack")), None)
        if k and (clips[k].get("transitionIn") or {}).get("type") in (None, "cut") and not clips[k - 1].get("cutaway"):
            how = {"type": "whip_blur", "dir": 1} if sum(map(ord, sid)) % 2 else {"type": "zoom_blur"}
            clips[k]["transitionIn"], clips[k - 1]["transitionOut"] = {**how, "frames": CUT_IN}, {**how, "frames": CUT_OUT}


def hush(sfx: list[dict], rules: dict) -> list[dict]:
    """Спокойный ролик: у склеек своего звука нет. Щелчок, звук 3D-сцены и карточки конца остаются."""
    if rules.get("whoosh") is not False:
        return sfx
    return [x for x in sfx if x["kind"] not in SOUNDS or x.get("t3d") or x.get("shut") or x.get("card") or "cut" not in x]


# ------------------------------------------------------------------ добавленные склейки энергичного ролика
def extra(chosen: list[dict], clips: list[dict], t: dict, fps: int, ib: float, shut: float | None) -> list[dict]:
    """shut — щелчок, секунда третьего плана. Где разрезать планы энергичного ролика: [{"clip", "at" — кадр плана, "k" — крупность, "off" — сдвиг вниз px}]. Тот же
    дубль, кадр чуть ближе: порядок действия не меняется, надпись стоит как стояла, и чехол на неё не ложится."""
    from planner import story
    room, out = int((t.get("rules") or {}).get("shots") or 4) - len(clips), []
    if room <= 0:
        return out
    ways = []
    for k in (1, 2):
        if k + 1 >= len(clips) or clips[k].get("lib3d") or not chosen[k].get("frame"):
            continue
        ch, c = chosen[k], clips[k]
        t0, n, hot = c["from"] / fps, c["durationInFrames"], shut if k == 2 else None
        for j in range(1, int(n / fps / ib * 2) + 1):
            x = round((t0 + j * ib / 2) * fps) / fps - t0                        # на целом кадре
            if x < PART_S - 1e-6 or n / fps - x < PART_S - 1e-6 or (hot is not None and hot - BEFORE_S < x < hot + AFTER_S):
                continue
            score = accents.at(t["marks"], t0 + x, accents.NEAR_S)[0]
            if j % 2 and score < accents.STRONG:                                # между долями — только на настоящий удар
                continue
            s0, s1 = c.get("pushIn") or [1.0, 1.0]
            f = _closer(story, chosen[k - 1], ch, chosen[k + 1] if k + 1 < len(chosen) else None, x, 1 + (s1 / s0 - 1) * x * fps / n)
            if f:
                ways.append((round(score, 3), -abs(x - n / fps / 2),
                             {"clip": k, "at": round(x * fps), "k": f[1][0], "off": f[1][1], "first": f[0]}))
    for *_, w in sorted(ways, key=lambda w: (-(w[0] >= accents.STRONG), -w[0], -w[1])):
        if len(out) < room and all(w["clip"] != o["clip"] for o in out):
            out.append(w)
            c, ch, (k0, off0) = clips[w["clip"]], chosen[w["clip"]], w.pop("first")
            if k0 != ch["frame"][0]:                                            # первая половина — дальше, чтобы вторая была ближе
                s0, s1 = c["pushIn"]
                c["pushIn"], ch["frame"] = [k0, round(k0 * s1 / s0, 3)], (k0, off0, ch["frame"][2])
                c.pop("offsetY", None)
                c.pop("roomFor", None)
                c.update({"offsetY": off0, "roomFor": "text"} if off0 else {})
    return sorted(out, key=lambda w: w["clip"])


def _closer(story, before: dict, ch: dict, after: dict | None, x: float,
            grown: float = 1.0) -> tuple[tuple[float, int], tuple[float, int]] | None:
    """Крупность половин плана, разрезанного в x: [(крупность, сдвиг)] первой и второй. Соседние куски одного дубля отличаются
    на STEP, вторая — лучше ближе. Надпись свободна в обеих, на вещи в кадре не ложится. grown — во сколько раз кадр уже вырос
    наездом к этой секунде: на самой склейке крупность меняется хотя бы на PUNCH, иначе это не склейка, а дрожь (проба 31.12: было
    2–4 %)."""
    b, s, wait = {**ch["beat"], "n": 0}, ch["shot"], ch.get("wait") or 0.0
    text, top = b.get("on_screen") or "", ch["frame"][2] if ch["frame"][2] is not None else story.TOPS[0]

    def ways(start, d, wait):
        return [f[:2] for f in story.places(b, s, start, d, wait, top) if story.off_things(s["file"]["name"], text, top, *f[:2])]

    def apart(f, other, joined, gap=0.0) -> bool:
        """Рядом стоит кусок другого дубля или действие пропускает кусок — крупность может быть любой."""
        return not joined or gap > story.JUMP_S or not other.get("frame") or abs(f[0] - other["frame"][0]) >= story.STEP - 1e-6
    skip = after["src_start"] - ch["src_start"] - ch["dur"] if after else 0.0
    one = [f for f in ways(ch["src_start"], ch["dur"], wait) if f[0] == ch["frame"][0] or apart(f, before, ch.get("join") == "take")]
    two = [f for f in ways(ch["src_start"] + x, ch["dur"] - x, max(0.0, wait - x))
           if not after or apart(f, after, after.get("join") == "take", skip)]
    pairs = [(f, g) for f in one for g in two if abs(g[0] / (f[0] * grown) - 1) >= PUNCH - 1e-6]
    return min(pairs, key=lambda p: (p[1][0] < p[0][0], p[0][0] != ch["frame"][0], -abs(p[1][0] - p[0][0])), default=None)


def split(props: dict, cuts: list[dict] | None) -> int:
    """Разрезать планы перед самым рендером: файл плана один, вторая половина играет его с нужного кадра (startFrom).
    → сколько склеек добавлено. До этого места планы и куски съёмки идут парами, и всё остальное считается по ним."""
    from planner.motion import cover
    clips, n = props.get("clips") or [], 0
    for w in sorted(cuts or [], key=lambda w: -w["clip"]):
        k, at = w["clip"], w["at"]
        c = clips[k]
        long, share = c["durationInFrames"], at / c["durationInFrames"]
        if c.get("startFrom") or c.get("slide") or at < 1 or at >= long:
            continue
        s0, s1 = c.get("pushIn") or [1.0, 1.0]
        a, b = {**c, "durationInFrames": at}, {**c, "from": c["from"] + at, "durationInFrames": long - at, "startFrom": at}
        a.pop("transitionOut", None)
        a["pushIn"] = [s0, round(s0 + (s1 - s0) * share, 3)]
        b.update(pushIn=[w["k"], round(w["k"] * (1 + (s1 / s0 - 1) * (1 - share)), 3)], same=True, part=True,
                 transitionIn={"type": "cut", "frames": 0})                       # сразу, на ударе: подъезд за 6 кадров смазывал удар
        b.pop("opens", None)
        b.pop("offsetY", None)
        if w["off"]:
            b["offsetY"] = w["off"]
        if c.get("matteFrom") is not None:
            b["matteFrom"] = max(0, c["matteFrom"] - at)
        cam = c.get("camera")
        if cam:
            pan, roll = cam.get("pan"), cam.get("roll")
            ca, cb = dict(cam), dict(cam)
            if pan:
                mid = [round(pan[0] + (pan[2] - pan[0]) * share, 2), round(pan[1] + (pan[3] - pan[1]) * share, 2)]
                ca["pan"], cb["pan"] = [pan[0], pan[1], *mid], [*mid, pan[2], pan[3]]
            if roll:
                turn = round(roll[0] + (roll[1] - roll[0]) * share, 2)
                ca["roll"], cb["roll"] = [roll[0], turn], [turn, roll[1]]
            ends = [((cb.get("pan") or [0] * 4)[2 * i:2 * i + 2], (cb.get("roll") or [0, 0])[i], b["pushIn"][i]) for i in (0, 1)]
            if any(cover(*p, r) > s - 0.002 for p, r, s in ends):                # край кадра открылся бы — вторая половина стоит
                cb.pop("pan", None)
                cb.pop("roll", None)
            cb.pop("drift", None)
            a["camera"], b["camera"] = ca, cb
        clips[k:k + 1] = [a, b]
        n += 1
    return n

