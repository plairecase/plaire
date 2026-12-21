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
- click   («click», «snap») — в кадре чехол открывают или закрывают; 3D — только feature_open.
«Slim» / «Ultra-slim» — описание товара (слоган), а не сцена: тонкий чехол видно в любом плане, не проверяем.
Проверка по уже собранному плану (в т. ч. сценам гибрида); подбор кадров и гибрид используют те же правила.
"""
from __future__ import annotations

import re

_NOT_SCENE = r"(?!\s+(?:any|your|a|the|every)\s+(?:pocket|bag|wallet|jeans|purse))"
CLAIMS = {
    "inside": re.compile(r"(?i)\b(holds?\s*(2|two)|two\s+condoms|both\s+condoms|room\s+for|inside" + _NOT_SCENE + r")\b"),
    "box": re.compile(r"(?i)\b(box|boxed|packag\w*|wrapped|unbox\w*)\b"),
    "size": re.compile(r"(?i)\b(mini|small|tiny|compact|size|sized)\b"),
    "magnet": re.compile(r"(?i)\b(magnet\w*|closure|clasp)\b"),
    # «click the link» — призыв, а не щелчок магнита
    "click": re.compile(r"(?i)\b(snaps?|click(?:s|ed|ing)?\b(?!\s+(?:the\s+)?(?:link|here|to|below|bio|in)\b))"),
}
THREE_OK = {"inside": ("feature_open",), "box": (), "size": (), "magnet": ("feature_open",), "click": ("feature_open",)}
SEEN_FRAMES = 2          # щелчок/магнит: до и после смены ≥ 2 кадров карты (4 к/с → 0.5 с)
RU = {"inside": "что внутри", "box": "коробку", "size": "размер (не с чем сравнить)", "magnet": "магнит",
      "click": "щелчок (открытие / закрытие)"}


def claims(text: str) -> list[str]:
    return [k for k, rx in CLAIMS.items() if rx.search(text or "")]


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
    if claim in ("click", "magnet"):
        # по кадрам отрезка, если есть карта (тест 21.12: «Hidden magnet closes it.» встала на конец IMG_1955, где
        # чехол уже закрыт, — разметка всего плана говорила «закрывают»)
        st = None
        if shot.get("inside") and a is not None and b is not None:
            from qc import inside
            st = inside.states(shot["inside"], a, b)
        if st:
            is_open = [c in "oie" for c in st if c != "n"]
            # смена видна зрителю: до и после неё в отрезке ≥ SEEN_FRAMES кадров карты (тест 21.12, режиссёр:
            # «Hidden magnet closes it.» — чехол закрылся в первые кадры отрезка, дальше 2 с просто закрыт)
            moves = any(x != y and j + 1 >= SEEN_FRAMES and len(is_open) - j - 1 >= SEEN_FRAMES
                        for j, (x, y) in enumerate(zip(is_open, is_open[1:])))
            # магниты — две точки на открытом чехле (тест 21.12: «Hidden magnet.» на открытом IMG_1386 — правда)
            return moves or (claim == "magnet" and sum(is_open) >= 0.5 * max(1, len(is_open)))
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
    bad = []
    for sc in props.get("screens") or []:
        txt = (sc.get("text") or "").replace(" / ", " ")
        cl = claims(txt)
        if not cl or sc.get("role") == "loop":
            continue
        f0, f1 = sc["from"], sc["from"] + sc["durationInFrames"]
        mid = (f0 + f1) / 2
        k = next((i for i, c in enumerate(clips) if c["from"] <= mid < c["from"] + c["durationInFrames"]), None)
        if k is None or k >= len(plan.segments):
            continue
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
                ok, what = (shot_ok(c, sh, a, b) if sh else True), sg.name
            if not ok:
                bad.append(f"«{txt}» — надпись про {RU[c]}, а в кадре {what} этого не показывает")
    return bad
