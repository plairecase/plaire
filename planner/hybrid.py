"""Гибрид в каждом ролике (владелец 16.12, приёмы из Reference: «крупная типографика, чехол на цветных фонах,
выноски с линиями, тёмное кино-3D и переходы»; «гибрид в каждом ролике»: хук типографикой, середина — реальные кадры
и 3D-вставки, финал — 3D).

Поверх готового плана script_video.build:
* хук — сцена: поле бренда, текст хука крупно, 3D-чехол без фона (cut_float) поверх нижней четверти букв;
* финал — сцена: чехол влетает и садится (cut_drop), логотип владельца, текст последнего бита;
* середина — реальные кадры; на одном бите по смыслу надписи — сцена с выносками (cut_open / cut_edge,
  подписи — только факты из brand.json) или тёмная 3D-вставка (dark_*) со вспышками на склейках;
* 3D-битов — около половины ролика (не больше ceil(n/2)) (реальные кадры дают живость и доверие).

Тексты битов не меняются и не добавляются (правило праздничного брифа §8): сцена показывает тот же текст бита.
Выбор детерминирован (по смыслу надписи и id сценария), без случайности.
"""
from __future__ import annotations

import math

from planner.script_video import lib3d_segment

# поле бренда (brand.json palette) под цвет чехла: (поле, центр поля, текст). Коньячный чехол — на светлом
# камне/песке, чёрный — на тёплом тане/коньяке: контраст чехла и поля, как банки Monster на белом
FIELDS = {
    "cognac": (("#E7E2DA", "#F5F4F0", "#121212"), ("#BAAC9B", "#D2C7BA", "#121212")),
    # на тане — тёмный текст (светлый на нём ~2.7:1, не читается), на коньячном — светлый (~8:1)
    "black": (("#C27F61", "#D69A7E", "#121212"), ("#7D3617", "#9B4A27", "#F5F4F0")),
}
WHIP = 6                          # кадров свайпа сцены на склейке
SLIM = ("slim", "thin", "flat", "pocket", "тонк")
OPEN = ("magnet", "open", "inside", "holds", "closure", "откр", "магнит")
# деталь 3D-чехла ← ключевое слово факта brand.json (подпись выноски — сам факт, дословно)
FEATURE_FACT = (("magnet", "magnet"), ("window", "holds"), ("edge", "slim"), ("face", "leather"))
DROP_LAND = 27                    # cut_drop: кадр клипа, на котором чехол садится
DROP_AT = 10                      # кадр клипа на первом кадре финала: чехол уже в кадре (свайп не открывает пустое поле)
HOOK_OPEN_AT = 36                 # cut_open: кадр клипа на первом кадре хука — створка уже идёт, внутри видно окошко
HOOK_RISE = 60                    # хук: чехол поднимается на место за 0.6 с (движение с кадра 0)


def _has(text: str, words) -> bool:
    t = (text or "").lower()
    return any(w in t for w in words)


def _fact(facts: list[str], feature: str) -> str | None:
    key = dict(FEATURE_FACT)[feature]
    return next((f for f in facts if key in f.lower()), None)


def _clip(lib: dict, shot: str, color: str) -> tuple[str, dict] | None:
    cid = f"{shot}_{color}"
    e = lib.get(cid)
    return (cid, e) if e and e.get("file") else None


def _callouts(e: dict, features: list[str], facts: list[str], text: str, start: int, pre: int, dur: int,
              fps: int) -> list[dict]:
    """Выноска появляется, когда деталь впервые видна в кадре сцены (точки из рендера), и не раньше 0.25 с.
    Факт, который уже есть в надписи бита, второй раз не подписываем."""
    pts = e.get("points") or {}
    out = []
    for feat in features:
        label = _fact(facts, feat)
        if not label or _has(text, [dict(FEATURE_FACT)[feat]]):
            continue
        first = None
        for k in range(dur):
            row = pts.get(str(start - pre + k + 1)) or {}
            p = row.get(feat)
            if p and p[2]:
                first = k
                break
        if first is None:
            continue
        x = (pts.get(str(start - pre + first + 1)) or {})[feat][0]
        out.append({"feature": feat, "label": label, "side": "left" if x < 0.5 else "right",
                    "at": max(first + 3, pre + round(0.25 * fps)) + 6 * len(out)})
    sides = [c["side"] for c in out]
    if len(out) == 2 and sides[0] == sides[1]:            # две подписи на одной стороне налезут друг на друга
        out[1]["side"] = "right" if sides[0] == "left" else "left"
    return out


def _end_early(s: dict, k: int) -> None:
    """Надпись тёмной вставки гаснет за k кадров до склейки: на кадрах вспышки выхода (тёмное + белое = серое)
    буквы не читаются (QC text_readable, тест x16a 16.12). Выход — тот же пресет, раньше; без выхода — blur_out_up."""
    d = int(s.get("durationInFrames") or 0)
    if d <= k + 15:
        return
    nd = d - k
    s["durationInFrames"] = nd
    m = s.get("motion")
    if not m:
        return
    x = m.get("exit")
    if x:
        span = max(3, int(x["end"]) - int(x["start"]))
        x["end"], x["start"] = nd, max(0, nd - span)
    else:
        x = m["exit"] = {"preset": "blur_out_up", "start": nd - 5, "end": nd}
    enter = m.get("enter") or {}
    if enter.get("land") is not None and enter["land"] > x["start"]:
        x["start"] = min(nd - 1, int(enter["land"]))
    a = m.get("accent")
    if a and a.get("land") is not None and a["land"] > x["start"]:
        m["accent"] = None                                # удар после начала выхода не нужен
    for key in ("pulse", "echo"):
        q = m.get(key)
        if q and q.get("end") is not None:
            q["end"] = min(int(q["end"]), int(x["start"]))


def _whoosh(plan, t: float, fps: int) -> None:
    """Тихий «вжух» на свайпе сцены; другие звуки рядом убираем — один звук на событие (владелец 16.12)."""
    plan.sfx[:] = [x for x in plan.sfx if x.get("force") or abs(x["t"] - t) > 0.3]
    plan.sfx.append({"t": round(max(0.0, t), 2), "kind": "whoosh", "gain_db": -14, "force": True,
                     "prefer": ("soft", "swish", "air", "slide")})


def apply(plan, lib: dict, brand: dict, logo: str | None = None) -> list[str]:
    """Переделывает план в гибрид. Возвращает замечания для отчёта; план без нужных клипов не трогает."""
    p = plan.props
    fps = p["fps"]
    clips, screens = p["clips"], p["screens"]
    C = plan.color
    sid = (getattr(plan, "script", None) or {}).get("id", "")
    notes: list[str] = []
    hook_c, end_c = _clip(lib, "cut_float", C), _clip(lib, "cut_drop", C)
    if not hook_c or not end_c:
        return [f"гибрид: в 3D-библиотеке нет клипов без фона цвета {C} — ролик как раньше"]
    beats = [i for i, c in enumerate(clips) if c.get("role") != "loop"]
    n = len(beats)
    if n < 3:
        return ["гибрид: меньше 3 битов — ролик как раньше"]
    field, field2, ink = FIELDS.get(C, FIELDS["cognac"])[sum(map(ord, sid)) % 2]
    facts = list((brand.get("product") or {}).get("facts") or [])

    def screen_of(ci: int) -> dict | None:
        return next((s for s in screens if s["from"] == clips[ci]["from"] and s.get("role") != "loop"), None)

    def text_of(ci: int) -> str:
        s = screen_of(ci)
        return str(s.get("text") or "") if s else ""

    def end_of(ci: int) -> int:
        return clips[ci]["from"] + clips[ci]["durationInFrames"]

    def base(kind: str, ci: int, pre: int, post: int) -> dict:
        s = screen_of(ci)
        if s is not None:
            s["stage"] = True                              # текст бита рисует сцена
        st = {"kind": kind, "from": clips[ci]["from"] - pre, "field": field, "field2": field2, "ink": ink,
              "pre": pre, "post": post, "durationInFrames": clips[ci]["durationInFrames"] + pre + post}
        if s is not None and s.get("text"):
            st["text"] = s["text"]
        return st

    stages, flashes, used = [], [], {beats[0], beats[-1]}
    # --- хук: первая строка с кадра 0 (обложка), остальные врезаются; чехол поднимается на место поверх нижней
    # четверти букв и открывается — видно, что внутри (QC: «первый кадр не объясняет продукт», «нет движения в 2 с»).
    # Если в середине будет сцена с открытием (выноски к магниту) — в хуке чехол парит, открытие не повторяем
    k0 = beats[0]
    mid_open = any(_has(text_of(i), OPEN) for i in beats[1:-1]) and n >= 5
    open_c = None if mid_open else _clip(lib, "cut_open", C)
    cid, e = open_c or hook_c
    st = base("hook", k0, 0, WHIP)
    L = int(e.get("frames", 90))
    s0 = HOOK_OPEN_AT if open_c else 12
    # открытие: дальше последнего кадра клипа сцена держит его (Freeze) — открытый чехол стоит
    st.update(src=f"lib3d/{e['file']}", startFrom=s0 if open_c else max(0, min(s0, L - st["durationInFrames"])),
              clipFrames=L,
              points=e.get("points"), animateIn=False, hookIn=True, caseRise=HOOK_RISE,
              # открытый чехол камера cut_open снимает дальше (видна створка) — крупнее, чтобы чехол не терялся под текстом
              caseScale=1.12 if open_c else 0.86, caseY=140 if open_c else 170)
    stages.append(st)
    hook = st
    for key in ("matteWanted", "loopOfBehind"):          # «текст за чехлом» по маске SAM здесь не нужен
        clips[k0].pop(key, None)
    # --- финал: чехол влетает и садится, логотип, текст последнего бита перед чехлом
    kl = beats[-1]
    cid_e, e_e = end_c
    loop_i = next((i for i, c in enumerate(clips) if c.get("role") == "loop"), None)
    st = base("end", kl, WHIP, 0)
    Le = int(e_e.get("frames", 60))
    land = DROP_LAND - DROP_AT                            # кадр сцены, на котором чехол садится
    site = (brand.get("product") or {}).get("site")
    if site and site.lower().replace("https://", "").strip("/") in (st.get("text") or "").lower():
        site = None                                       # сайт уже в тексте бита — второй строкой не повторяем
    # текст и логотип — после посадки: чехол не пролетает сквозь буквы
    st.update(src=f"lib3d/{e_e['file']}", startFrom=WHIP + DROP_AT, clipFrames=Le, points=e_e.get("points"),
              animateIn=True, textFront=True, textAt=land + 6, caseScale=0.82, caseY=300, logo=logo,
              logoAt=land + 3, logoTop=300, textBottom=760, site=site,
              impactAt=land)                              # посадка: короткий удар камеры (как у рекламных 3D-финалов)
    stages.append(st)
    # посадка чехла — один магнитный щелчок (SFX не перегружаем: владелец 16.12)
    land_t = round((st["from"] + land) / fps, 2)
    plan.sfx[:] = [x for x in plan.sfx if not (st["from"] / fps - 0.05 <= x["t"] <= end_of(kl) / fps)]
    plan.sfx.append({"t": land_t, "kind": "magnet", "gain_db": -7, "force": True})
    # свайпы хук → реальный план и реальный план → финал: тихий «вжух» чуть раньше середины свайпа
    _whoosh(plan, end_of(k0) / fps - 0.06, fps)
    _whoosh(plan, st["from"] / fps - 0.06, fps)
    if loop_i is not None:
        # луп: последние кадры повторяют хук (сцену), иначе склейка в начало видна
        lc = clips[loop_i]
        # кончается ровно кадром 0 хука: видна только первая строка, чехол опускается на HOOK_RISE
        ls = {**hook, "kind": "loop", "from": lc["from"], "durationInFrames": lc["durationInFrames"], "pre": 0,
              "post": 0, "startFrom": max(0, hook["startFrom"] - lc["durationInFrames"]), "hookIn": False,
              "firstLineOnly": True, "caseRise": 0, "caseSink": hook.get("caseRise", 0)}
        stages.append(ls)
        for s in screens:
            if s.get("role") == "loop":
                s["stage"] = True
    # --- середина: 3D-битов — около половины ролика (не больше ceil(n/2))
    room = max(0, math.ceil(n / 2) - 2)
    mid = [i for i in beats[1:-1]]
    order = sorted(mid, key=lambda i: abs(i - (beats[0] + beats[-1]) / 2))   # от середины ролика к краям
    feat_i = next((i for i in order if _has(text_of(i), OPEN)), None)
    slim_i = next((i for i in order if _has(text_of(i), SLIM) and i != feat_i), None)
    # не больше одной сцены с выносками и одной тёмной вставки; между 3D-битами — реальный кадр
    picks: list[tuple[int, str]] = []

    def free(i: int) -> bool:
        return i not in used and all(abs(i - x) > 1 for x, _ in picks)
    if room and feat_i is not None and _clip(lib, "cut_open", C):
        picks.append((feat_i, "feature_open"))
    if len(picks) < room:
        dark = None
        if slim_i is not None and free(slim_i) and _clip(lib, "dark_macro_edge", C):
            dark = (slim_i, "dark_macro_edge")
        else:
            rest = [i for i in order if free(i)]
            what = "dark_reveal" if sum(map(ord, sid)) % 2 or not _clip(lib, "dark_macro_logo", C) else "dark_macro_logo"
            if rest and _clip(lib, what, C):
                dark = (rest[0], what)
        if dark:
            picks.append(dark)
    if len(picks) < room and not any(w.startswith("feature") for _, w in picks):
        rest = [i for i in order if free(i)]
        if rest:
            picks.append((rest[0], "feature_float"))
    for ci, what in picks:
        dur_f = clips[ci]["durationInFrames"]
        if what.startswith("feature"):
            shot_f, feats = ("cut_open", ["magnet", "window"]) if what == "feature_open" else ("cut_float", ["face", "edge"])
            cid_f, e_f = _clip(lib, shot_f, C)
            Lf = int(e_f.get("frames", 90))
            st = base("feature", ci, WHIP, WHIP)
            # клип начинается так, чтобы деталь показалась через ~0.35 с после склейки: бит короткий (1–2 с),
            # выноске нужно время на чтение
            vis = [int(k) for k, row in (e_f.get("points") or {}).items()
                   if any((row.get(f_) or [0, 0, False])[2] for f_ in feats)]
            want = (min(vis) - 1 - round(0.35 * fps)) if vis else 12
            start = max(WHIP, min(Lf - dur_f - WHIP, want))
            st.update(src=f"lib3d/{e_f['file']}", startFrom=start, clipFrames=Lf, points=e_f.get("points"),
                      animateIn=True, textFront=True, textBottom=560, caseY=140)
            st["callouts"] = _callouts(e_f, feats, facts, st.get("text", ""), start, WHIP,
                                       st["durationInFrames"], fps)
            stages.append(st)
            notes.append(f"гибрид: бит {ci + 1} — сцена с выносками ({', '.join(c['label'] for c in st['callouts']) or 'детали не видны — без выносок'})")
        else:
            got = _clip(lib, what, C)
            if not got or ci >= len(plan.segments):
                continue
            cid_d, e_d = got
            if e_d.get("frames", 0) / e_d.get("fps", 30) < plan.segments[ci].src_dur + 0.05:
                notes.append(f"гибрид: {cid_d} короче бита {ci + 1} — реальный кадр")
                continue
            plan.segments[ci] = lib3d_segment(cid_d, e_d, plan.segments[ci].src_dur, C)
            c = clips[ci]
            for key in ("offsetY", "zoom", "fill", "fillColor", "fillGradient", "roomFor", "detailPull"):
                c.pop(key, None)
            c["lib3d"] = cid_d
            c["pushIn"] = [1.0, 1.0]
            c["transitionIn"] = {"type": "cut", "frames": 0}
            if ci > 0:
                clips[ci - 1].pop("transitionOut", None)
            if ci + 1 < len(clips):
                clips[ci + 1]["transitionIn"] = {"type": "cut", "frames": 0}
                c.pop("transitionOut", None)
            flashes += [{"at": c["from"], "up": 2, "down": 6}, {"at": end_of(ci), "up": 2, "down": 5, "peak": 0.7}]
            s = screen_of(ci)
            if s is not None:
                s["color"], s["scrim"] = "white", False     # белый текст на тёмной сцене
                _end_early(s, 4)
            notes.append(f"гибрид: бит {ci + 1} — тёмная 3D-вставка «{cid_d}» со вспышками на склейках")
        used.add(ci)
    p["stages"] = sorted(stages, key=lambda s: s["from"])
    p["flashes"] = flashes
    share = (sum(clips[i]["durationInFrames"] for i in used)) / max(1, p["durationInFrames"])
    plan.hybrid = {"stages": [s["kind"] for s in p["stages"]], "dark": [c.get("lib3d") for c in clips if c.get("lib3d")],
                   "field": field, "share3d": round(share, 2),
                   "logo": "файл владельца" if logo else "векторный PLAIRE"}
    notes.insert(0, f"гибрид: хук и финал — сцены на поле {field} (чехол {C}), логотип — {plan.hybrid['logo']}; "
                    f"3D {share:.0%} ролика")
    return notes
