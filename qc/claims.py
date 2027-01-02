"""Надпись ↔ кадр до рендера (Блок 1, разбор 21.12).

Разбор: «Arrives in a Plaire box» стояла на 3D-чехле без коробки, «Looks like a mini wallet» — на 3D-рендере, где не
с чем сравнить размер. Кадр подбирался по словам-маркерам, а смысл пары до рендера никто не проверял.

Надпись делает утверждение — под ней должен быть кадр, который его показывает:
- inside  («Holds 2», «two condoms», «Look inside», «room for») — внутри видно (карта кадров qc/inside; без карты —
  разметка зрения shows_inside), или 3D с открытым чехлом и выносками (feature_open);
- box     («box», «packaging», «wrapped», «unbox») — упаковка в реальном кадре; 3D — никогда;
- size    («mini», «small», «tiny», «compact», «size») — реальный кадр с масштабом: рука, предметы рядом
  (shows_size), карман/сумка, торец; 3D на пустом поле — нет;
- magnet  («magnet», «closure», «clasp») — чехол открыт (магниты видны) или его открывают / закрывают;
- click   («click», «snap») — в кадре чехол открывают или закрывают; 3D — только feature_open;
- shut    («shuts», «closes», «snaps shut») — в кадре его именно закрывают (22.12: под «Shuts with a click» годился
  кусок, где чехол открывают); 3D — нет: в библиотеке чехлы только раскрываются.
«Slim» / «Ultra-slim» — описание товара (слоган), а не сцена: тонкий чехол видно в любом плане, не проверяем.
Проверка по уже собранному плану (в т. ч. сценам гибрида); подбор кадров и гибрид используют те же правила.
"""
from __future__ import annotations

import re

_NOT_COUNT = r"(?:colou?rs?|shades?|sides?|hands?|pockets?|seconds?|minutes?|steps?|ways?|words?|sizes?|dates?|people|cases?)\b"
_NOT_SCENE = r"(?!\s+(?:any|your|a|the|every)\s+(?:pocket|bag|wallet|jeans|purse))"
CLAIMS = {
    # «Two on board.», «Found: two.», «Both of them.» — счёт того, что внутри (цифр на экране нет с 22.12), а не «two colours»
    "inside": re.compile(r"(?i)\b(holds?\s*2|(?:2|two|both)(?!\s+" + _NOT_COUNT + r")|room\s+for|in\s+here|inside"
                         + _NOT_SCENE + r")\b"),
    "box": re.compile(r"(?i)\b(box|boxed|packag\w*|wrapped|unbox\w*)\b"),
    "size": re.compile(r"(?i)\b(mini|small|tiny|compact|size|sized)\b"),
    "magnet": re.compile(r"(?i)\b(magnet\w*|closure|clasp)\b"),
    # «click the link» — призыв, а не щелчок магнита
    "click": re.compile(r"(?i)\b(snaps?|click(?:s|ed|ing)?\b(?!\s+(?:the\s+)?(?:link|here|to|below|bio|in)\b))"),
    "shut": re.compile(r"(?i)\b(shuts?|shutting|closes|closing|close\s+it|(?:snap|click)s?\s+closed)\b"),
}
# render3d/day_scenes: чехол раскрыт, внутри два, закрывается на глазах
DAY_3D = ("sc_st_spin", "sc_st_float", "sc_st_sun", "sc_st_lid")
THREE_OK = {"inside": ("feature_open", *DAY_3D), "box": (), "size": (), "magnet": ("feature_open", *DAY_3D),
            "click": ("feature_open", *DAY_3D), "shut": DAY_3D}
BY_FRAMES = ("click", "shut", "magnet", "inside")      # видно только в своём куске дубля — отрезок ставим по карте кадров
SEEN_FRAMES = 2          # щелчок/магнит: до и после смены ≥ 2 кадров карты (4 к/с → 0.5 с)
RU = {"inside": "что внутри", "box": "коробку", "size": "размер (не с чем сравнить)", "magnet": "магнит",
      "click": "щелчок (открытие / закрытие)", "shut": "закрытие чехла"}


# Вещь или место, которые строка называет, а зритель ждёт в кадре (владелец 01.01 «Делай 3,4 пункт»: 2 января стояло «Slim in the
# pocket», а кармана в ролике нет): слова строки → слова описания съёмки (qc/seen.about). Кошелёк, телефон, визитница — сравнение,
# их не ждут
THINGS = {
    "карман": (r"pockets?", r"pockets?"),
    "сумку": (r"(?:hand)?bags?|purses?|backpacks?|suitcases?|luggage", r"(?:hand)?bags?|purses?|backpacks?|suitcases?|luggage"),
    "машину": (r"cars?|driv(?:e|es|ing)|seat\s?belts?|mirrors?|steering|dashboard", r"cars?(?!\s+key)|steering"),
    "ключи": (r"keys?", r"keys?"),
    "часы": (r"watch(?=\s*,|\s+and\b)|(?:my|your|a|the)\s+watch", r"watch"),
    "джинсы": (r"denim|jeans", r"denim|jeans"),
    "перчатки": (r"gloves?", r"gloves?"),
    "солнце": (r"sunny|sunshine|sunlight", r"sunny|sunshine|sunlight"),
    "экран с магазином": (r"carts?|tap to order|seen online", r"web shop|screen"),
}
THINGS = {k: tuple(re.compile(rf"(?i)\b(?:{x})\b(?!-)") for x in v) for k, v in THINGS.items()}      # «pocket-proof» — свойство, а не карман


HABIT = re.compile(r"(?i)^(stop|don.?t|never|no more)\b")        # совет зрителю о его привычке, как и вопрос, — не про кадр


def absent(text: str, where: str) -> list[str]:
    """Что строка называет, а в съёмке (where — её описание) этого нет. О привычке зрителя («Loose in your pocket?», «Stop bending
    them in your pocket.») — не про кадр; съёмка не описана — не судим."""
    t = (text or "").replace(" / ", " ").strip()
    if not where or t.endswith("?") or HABIT.match(t):
        return []
    return [k for k, (said, seen_) in THINGS.items() if said.search(t) and not seen_.search(where)]


def claims(text: str) -> list[str]:
    return [k for k, rx in CLAIMS.items() if rx.search(text or "")]


def by_frames(text: str) -> list[str]:
    """Утверждения надписи, которые проверяются по кадрам отрезка."""
    return [c for c in claims(text) if c in BY_FRAMES]


def of_beat(b: dict) -> list[str]:
    """Что обязан показать кусок дубля под битом: утверждения надписи и то, что бит требует сам (`shows`) — развязка
    шутки из запаса («Case closed.», «Muted.») держится на закрытии чехла, хотя слова «закрывается» в ней нет."""
    cl = by_frames(b.get("on_screen") or "")
    return cl + [c for c in b.get("shows") or () if c not in cl]


def moves(shot: dict, a: float | None, b: float | None) -> list[tuple[float, str]] | None:
    """Смены «открыт ↔ закрыт» в отрезке [a, b] исходника, которые видит зритель: до и после смены ≥ SEEN_FRAMES
    кадров карты (тест 21.12, режиссёр: «Hidden magnet closes it.» — чехол закрылся в первые кадры отрезка, дальше
    2 с просто закрыт). → [(момент исходника, "open" | "close")]; None — карты кадров нет."""
    if not shot.get("inside") or a is None or b is None:
        return None
    from qc import inside
    e = shot["inside"]
    st = inside.states(e, a, b)
    if not st:
        return None
    ts = [t for t in inside.times(e) if a - 1e-6 <= t <= b + 1e-6]
    seq = [(t, c in "oie") for t, c in zip(ts, st) if c != "n"]
    return [((x[0] + y[0]) / 2, "close" if x[1] else "open") for j, (x, y) in enumerate(zip(seq, seq[1:]))
            if x[1] != y[1] and j + 1 >= SEEN_FRAMES and len(seq) - j - 1 >= SEEN_FRAMES]


def window(cl: list[str], shot: dict, lo: float, hi: float, dt: float, prefer: float) -> float | None:
    """Начало отрезка исходника в [lo, hi], где все утверждения cl видны по кадрам, пока стоит надпись (dt секунд).
    Щелчок и закрытие — чтобы сам момент пришёлся на середину надписи; остальное — ближе к prefer. None — нет такого."""
    xs = [lo + k * 0.125 for k in range(int(max(0.0, hi - lo) / 0.125) + 1)] + [hi]
    good = [x for x in xs if all(shot_ok(c, shot, x, x + dt) for c in cl)]
    if not good:
        return None
    want = "close" if "shut" in cl else None

    def off(x):
        mv = [t for t, d in moves(shot, x, x + dt) or [] if want in (None, d)] if {"click", "shut"} & set(cl) else []
        return min(abs(t - x - dt / 2) for t in mv) if mv else abs(x - prefer)
    return min(good, key=lambda x: (round(off(x), 3), abs(x - prefer)))


def shot_ok(claim: str, shot: dict, a: float | None = None, b: float | None = None) -> bool:
    """Реальный план (shot индекса, может быть с картой inside) показывает утверждение надписи."""
    v = shot.get("vision") or {}
    if claim == "inside":
        e = shot.get("inside")
        if e:
            from qc import inside
            a = float(shot["start"]) if a is None else a
            b = float(shot["end"]) if b is None else b
            return inside.visible_s(e, a, b) >= 0.5 * max(0.25, b - a) - 1e-6
        return bool(v.get("shows_inside"))
    if claim == "box":
        return v.get("setting") == "packaging" or v.get("world") == "packaging" or v.get("action") == "reveal"
    if claim == "size":
        return bool(v.get("shows_size") or v.get("shows_profile")) or v.get("hands") in ("bare", "gloves") \
            or v.get("setting") in ("pocket_bag", "wallet_before")
    if claim in ("click", "shut", "magnet"):
        # по кадрам отрезка, если есть карта (тест 21.12: «Hidden magnet closes it.» встала на конец IMG_1955, где
        # чехол уже закрыт, — разметка всего плана говорила «закрывают»)
        mv = moves(shot, a, b)
        if mv is not None:
            if claim == "shut":
                return any(d == "close" for _, d in mv)
            if mv or claim == "click":
                return bool(mv)
            # магниты — две точки на открытом чехле (тест 21.12: «Hidden magnet.» на открытом IMG_1386 — правда)
            from qc import inside
            is_open = [c in "oie" for c in inside.states(shot["inside"], a, b) if c != "n"]
            return sum(is_open) >= 0.5 * max(1, len(is_open))
        if claim == "shut":
            return v.get("action") == "close" or (v.get("start_state") in ("open", "closing")
                                                  and v.get("end_state") == "closed")
        if claim == "click":
            return v.get("action") in ("open", "close") or v.get("start_state") != v.get("end_state")
        return shot_ok("click", shot) or "open" in (v.get("start_state"), v.get("end_state"))
    return True


def three_ok(claim: str, kind: str) -> bool:
    """3D-вставка вида kind (feature_open, dark_reveal, sc_…, end) показывает утверждение надписи."""
    return any(str(kind or "").startswith(k) for k in THREE_OK.get(claim, ()))


def _kind3d(shot_id: str) -> str:
    """id плана 3D-вставки «lib3d:<вид>_<цвет>» → вид (dark_macro_edge, dark_reveal, sc_…)."""
    cid = str(shot_id).split(":", 1)[-1]
    for c in ("_black", "_cognac", "_both"):
        if cid.endswith(c):
            return cid[: -len(c)]
    return cid


def fits_3d(text: str, kind: str) -> bool:
    """Надпись можно поставить на 3D-вставку вида kind (гибрид выбирает вставку середины и финал по этому)."""
    return all(three_ok(c, kind) for c in claims(text))


def check(plan, shots_by_id: dict, fps: int) -> list[str]:
    """Готовый план → список несоответствий «надпись ↔ кадр» (пусто — всё сходится)."""
    props = plan.props or {}
    clips = props.get("clips") or []
    stages = props.get("stages") or []
    from qc import seen
    where = " ".join(dict.fromkeys(filter(None, (seen.about(sg.name) for sg in plan.segments or []))))
    bad = [f"«{t}» — надпись называет {x}, а в ролике этого не видно" for sc in props.get("screens") or [] if sc.get("role") != "loop"
           for t in [(sc.get("text") or "").replace(" / ", " ")] for x in absent(t, where)]
    for sc in props.get("screens") or []:
        txt = (sc.get("text") or "").replace(" / ", " ")
        cl = claims(txt)
        named = absent(txt, " ")                              # вещи, которые строка называет: должны быть в кадре под ней
        if not (cl or named) or sc.get("role") == "loop":
            continue
        f0, f1 = sc["from"], sc["from"] + sc["durationInFrames"]
        mid = (f0 + f1) / 2
        k = next((i for i, c in enumerate(clips) if c["from"] <= mid < c["from"] + c["durationInFrames"]), None)
        if k is None or k >= len(plan.segments):
            continue
        own = seen.about(plan.segments[k].name)
        bad += [f"«{txt}» — надпись называет {x}, а в кадре под ней этого не видно" for x in absent(txt, own) if x not in absent(txt, where)]
        st = next((x for x in stages if x["from"] <= mid < x["from"] + x["durationInFrames"]), None)
        sg = plan.segments[k]
        for c in cl:
            if st is not None:
                kd = st.get("what") or st.get("kind") or "?"
                ok, what = three_ok(c, kd), f"3D ({kd})"
            elif str(sg.name).startswith("lib3d/"):
                kd = _kind3d(sg.shot_id)
                ok, what = three_ok(c, kd), f"3D ({kd})"
            else:
                sh = shots_by_id.get(sg.shot_id.split("#loop")[0]) or {}
                a = sg.src_start + (f0 - clips[k]["from"]) / fps
                b = sg.src_start + (min(f1, clips[k]["from"] + clips[k]["durationInFrames"]) - clips[k]["from"]) / fps
                if c in ("click", "shut", "magnet"):         # развязка приходит вместе со щелчком — движение с начала плана
                    a = sg.src_start
                ok, what = (shot_ok(c, sh, a, b) if sh else True), sg.name
            if not ok:
                bad.append(f"«{txt}» — надпись про {RU[c]}, а в кадре {what} этого не показывает")
    return bad
