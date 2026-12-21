"""fix-03: монтаж «одного мира».

Ролик строится как одно непрерывное действие внутри одного мира и одного цвета:
хук (открытый чехол, видно 2 шт.) → действие (закрывает, щелчок) → доказательство (торец / ладонь)
→ [второй цвет — один план, только promote или план «оба цвета»] → луп (organic) или карточка (promote).
Каждый текст привязан к содержанию своего плана и живёт ровно этот план.

Шаблоны:
  p_gloves_pov     — мир «перчатки», один цвет (эталон A из fix-03, в премиум-подаче)
  p_studio_to_life — студия (бумага) → одна смена мира на улицу, тот же цвет (эталон B)
  promote          — на основе p_gloves_pov: + один план второго цвета + карточка с ценой (эталон C)
"""
from __future__ import annotations

import math

from planner.templates import (_geom, framing, Ctx, Plan, Segment, bbox, brand, case_center, check_item, frames, seg, text_color,
                               usable_len)

COMPAT = {"open": {"open", "closing"}, "closed": {"closed", "opening"},
          "opening": {"open", "opening"}, "closing": {"closed", "closing"}}

# текст = план (fix-03, правило 2): какой тип плана разрешает какой «второй текст»
TEXT_FOR_ROLE = {"inside": "inside", "close": "close", "profile": "profile", "palm": "palm",
                 "studio_closed": "studio_closed", "street": "street", "second_color": "second_color",
                 "both": "both_colors", "macro": "macro"}


# 3D-планы (инструкция 3D, раздел 3): роль в монтаже и текст = план
SEG3D = {"s_two_colours": {"role": "both", "text": "p_sec_colours", "layer": "two_colours", "range": (1.2, 1.8)},
         "s_profile": {"role": "profile", "text": "p_sec_slim", "layer": "profile", "range": (1.2, 1.8)},
         # этап 4: вращение (текст «The condom case, redesigned.», если хук другой) и парящий чехол с выносками
         "s_hero_spin": {"role": "hero3d", "text": "p_hook_05", "layer": "hero_spin", "range": (1.5, 2.0)},
         "s_float_callouts": {"role": "callouts", "text": None, "layer": "float", "range": (2.0, 2.0),
                              "labels": ["Eco-leather", "Hidden magnetic closure"]}}
FADE3D = 3                      # кадров кросс-фейда реальный ↔ 3D
# 3D-переходы (раздел 2): тип слоя в Case3D и допустимая длительность, с
TRANS3D = {"t_spin_match": {"layer": "spin", "range": (0.6, 1.0), "poses": "AB"},
           "t_flip_profile": {"layer": "flip", "range": (0.8, 1.2), "poses": "AB"},
           # «влёт в фактуру» (t_push_through, смена мира через кожу) выключен — владелец 04.12: «очень плохие
           # 3D-переходы, вообще непонятно, что происходит» (ролики 9–10); код слоя push в Case3D оставлен.
           # «Падение сверху» — вход в студию
           "t_drop_in": {"layer": "drop", "range": (0.5, 0.8), "poses": "B"},
           # 06.12 владелец: «нравится первый 3D-переход (поворот), сделай вариации — 5 переходов для разных
           # видео». Та же камера (резкий фон на стыках, наезд, вспышка на пике, посадка в позу B):
           "t_tumble": {"layer": "tumble", "range": (0.6, 1.0), "poses": "AB"},    # кувырок вперёд через верх
           "t_spiral": {"layer": "spiral", "range": (0.6, 1.0), "poses": "AB"},    # оборот в плоскости кадра с отъездом
           "t_toss": {"layer": "toss", "range": (0.7, 1.1), "poses": "AB"}}       # подброс: дуга вверх + оборот по диагонали
# пять «фирменных» переходов закреплённого формата — чередуются по роликам (planner/daily_format)
DAILY3D = ("t_spin_match", "t_flip_profile", "t_tumble", "t_spiral", "t_toss")
TRANS_LAYERS = ("spin", "flip", "push", "drop", "tumble", "spiral", "toss")     # слои Case3D — 3D-переходы


def pseudo3d(scene: str, W: str, C: str) -> dict:
    """Псевдо-план 3D: занимает место в монтаже, но не режется из исходника."""
    return {"three": scene, "file": {"name": "3D", "id": "3d"},
            "shot": {"id": f"3d_{scene}", "start": 0.0, "dur": 0.0, "end": 0.0, "metrics": {},
                     "vision": {"world": W, "color": C, "hands": "none", "shows_inside": False, "action": "3d",
                                "both_colors_in_frame": scene == "s_two_colours", "hero_score": 0}}}


def nb3d(ib: float, scene: str = "s_two_colours") -> int:
    """Длительность 3D-плана целым числом долей, в допуске сцены (по умолчанию 1.2–1.8 с)."""
    lo, hi = SEG3D.get(scene, {}).get("range", (1.2, 1.8))
    best = max(2, int(round((lo + hi) / 2 / ib)))
    while best * ib > hi + 0.1 and best > 2:
        best -= 1
    while best * ib < lo - 0.1:
        best += 1
    return best


def v(s: dict) -> dict:
    return s["shot"]["vision"]


FLY_S, FLY_CUT = 2.2, 0.8     # пролёт 3D: длина, с; доля длины, на которой чехол закрывает кадр (склейка)


def fresh_start(ctx: Ctx, s: dict, lo: float, hi: float, length: float, prefer: float | None = None) -> float:
    """Начало отрезка в [lo, hi], меньше всего пересекающееся с отрезками этого дубля за последние дни
    (used.json); при равенстве — ближе к prefer (середина действия) и немного случайно."""
    recent = ctx.avoid_segments.get(s["file"]["id"], [])
    prefer = lo if prefer is None else prefer
    if not recent or hi <= lo:
        return prefer
    cands = [lo + (hi - lo) * k / 8 for k in range(9)] + [prefer]
    def cost(a):
        ov = sum(max(0.0, min(a + length, b1) - max(a, b0)) for b0, b1 in recent)
        return (round(ov, 2), abs(a - prefer) + ctx.rng.random() * 0.05)
    return min(cands, key=cost)


# ------------------------------------------------------------------ роли планов
def is_inside(s):
    return v(s).get("shows_inside") and v(s)["action"] in ("open", "insert", "rotate", "static", "reveal") \
        and v(s).get("start_state", "open") in ("open", "opening")


def is_close(s):
    return v(s)["action"] in ("close", "open") or v(s).get("start_state") in ("open", "closing") \
        and v(s).get("end_state") in ("closed", "closing")


def is_profile(s):
    return bool(v(s).get("shows_profile"))


def is_palm(s):
    return v(s).get("start_state") == "closed" and v(s).get("end_state") == "closed"


ROLE_TEST = {"inside": is_inside, "close": is_close, "profile": is_profile, "palm": is_palm,
             "studio_closed": is_palm, "street": lambda s: True, "macro": lambda s: v(s)["action"] == "detail_macro"}

TEMPLATES = {
    "p_gloves_pov": {"world": "gloves", "steps": ["inside", "close", "profile", "palm"], "change": None},
    "p_studio_to_life": {"world": "studio_paper", "steps": ["inside", "studio_closed", "street"],
                         "change": {"step": "street", "world": "street_hands"}},
    # «на месяцы» (владелец 02.12): та же схема, что у ролика 01 (хук на открытом чехле → закрытый → в руке/жизни),
    # в любом мире, где из новых съёмок набралось ≥ 3 годных плана одного цвета; иначе шаблон просто пропускается
    "p_street_pov": {"world": "street_hands", "steps": ["street", "close", "palm"], "change": None},
    "p_life_pov": {"world": "lifestyle_other", "steps": ["inside", "close", "palm"], "change": None},
    "p_studio_pov": {"world": "studio_paper", "steps": ["inside", "studio_closed", "palm"], "change": None},
}


NEW_WORLD_TEMPLATES = ("p_street_pov", "p_life_pov", "p_studio_pov")


def pick_text(ctx: Ctx, role: str, used: set, shot: dict | None = None, ban_words: tuple = ()) -> dict | None:
    if "text_matches_shot" in ctx.qc_fail and role not in ("close", "second_color", "street"):
        return None                    # прошлая попытка: текст не про кадр → оставляем только надёжные (щелчок, улица)
    key = TEXT_FOR_ROLE.get(role)
    if key == "inside" and not (shot and v(shot).get("two_visible")):
        return None
    pool = [t for t in ctx.texts if t.get("style") == "premium" and t.get("kind") == "second"
            and t.get("action") == key and t["id"] not in used and not check_item(t)
            and not any(w in " ".join(t["screens"]).lower() for w in ban_words)]   # без повтора текста 3D-плана
    pool = [t for t in pool if t["id"] not in ctx.avoid_texts] or pool   # не как в последние дни / в ролике дня
    return ctx.rng.choice(pool) if pool else None


# fix-01 §3 + визуальная проверка: хуки, которые проверка считает выгодой/проблемой (не настроением)
STRONG_HOOKS = {"p_hook_19", "p_hook_20", "p_hook_02", "p_hook_04", "p_hook_07",
                "p_hook_03", "p_hook_10", "p_hook_13", "p_hook_16", "p_hook_01", "p_hook_18",
                # ежедневный запуск (владелец 01.12: «текст должен быть уникальным») — ещё 8 хуков-выгод из фактов
                "p_hook_21", "p_hook_22", "p_hook_24", "p_hook_25", "p_hook_26", "p_hook_28", "p_hook_29", "p_hook_30"}
BENEFIT_HOOKS = ("p_hook_19", "p_hook_02", "p_hook_04", "p_hook_21", "p_hook_22", "p_hook_24", "p_hook_25",
                 "p_hook_26", "p_hook_28", "p_hook_29", "p_hook_30")


def pick_hook(ctx: Ctx, first: dict, purpose: str, template: str, ban_words: tuple = ()) -> dict:
    two_visible = bool(v(first).get("two_visible"))
    # «Holds 2 / Two condoms» — только когда в кадре видно оба (fix-03); это правило не обходится никогда
    allowed = lambda t: two_visible or t.get("shot") != "inside"
    avoid = ctx.avoid_hooks
    if not [t for t in ctx.texts if (t["id"] in STRONG_HOOKS or t.get("benefit")) and t["id"] not in avoid and allowed(t)]:
        avoid = set(ctx.day_hooks)                      # все сильные хуки уже были — круг заново, но не хуки этого дня
    pool = [t for t in ctx.texts if t.get("style") == "premium" and t.get("kind") == "hook"
            and (t["id"] in STRONG_HOOKS or t.get("benefit")) and allowed(t)
            and t["id"] not in avoid and not check_item(t)
            and (purpose == "promote" or t.get("purpose") != "promote")       # бренд-хук — не в organic
            and (t.get("shot") != "both" or v(first).get("both_colors_in_frame"))]  # «два цвета» — только если оба в кадре
    # «Holds 2 / Two condoms» — только если в кадре видно обе штуки (fix-03, правило 2).
    # В текущих исходниках внутри виден один, поэтому хуки «про два» не берём, пока нет такого кадра.

    if two_visible:
        pref = [t for t in pool if t.get("shot") == "inside" and len(t["screens"]) == 1]
    else:
        # проверка: «redesigned», «deserve better», «done right» — слоганы; нужна выгода или проблема
        pref = [t for t in pool if t.get("shot") != "inside" and len(t["screens"]) == 1
                and (t["id"] in BENEFIT_HOOKS or t.get("benefit"))]
    if {"text_readable", "text_not_cut"} & ctx.qc_fail:              # прошлая попытка: текст нечитаем → короче
        pref = [t for t in pref if len(t["screens"][0]) <= 24] or pref
    # разбор: хук в 3 строки заставляет сдвигать и увеличивать кадр — чехол упирается в края; берём ≤ 2 строк
    pref = [t for t in pref if len(t["screens"][0]) <= 34] or pref
    pool = [t for t in pool if len(t["screens"][0]) <= 34] or pool
    if ban_words:                                    # хук не повторяет текст 3D-плана (Ultra-slim, Two colours)
        nob = lambda t: not any(w in " ".join(t["screens"]).lower() for w in ban_words)
        pref = [t for t in pref if nob(t)] or pref
        pool = [t for t in pool if nob(t)] or pool
    # ролики одного дня — всегда с разными хуками: хук прошлых дней лучше, чем повтор хука сегодняшнего ролика
    fresh = lambda xs: [t for t in xs if t["id"] not in ctx.day_hooks]
    for c in (pref, [t for t in pool if t.get("shot") != "inside"], pool):
        if fresh(c):
            return ctx.rng.choice(fresh(c))
    again = [t for t in ctx.texts if t.get("style") == "premium" and t.get("kind") == "hook"
             and (t["id"] in STRONG_HOOKS or t.get("benefit")) and allowed(t) and not check_item(t)
             and (purpose == "promote" or t.get("purpose") != "promote")
             and t.get("shot") != "both" and len(t["screens"]) == 1 and len(t["screens"][0]) <= 34]
    best = [t for t in again if (t["id"] in BENEFIT_HOOKS or t.get("benefit")) and t["id"] not in ctx.day_hooks]
    if best or fresh(again):
        return ctx.rng.choice(best or fresh(again))
    return ctx.rng.choice(pref or [t for t in pool if t.get("shot") != "inside"] or pool
                          or [t for t in ctx.texts if t["id"] in ("p_hook_19", "p_hook_02")])


# ------------------------------------------------------------------ сборка
def build(ctx: Ctx, template: str, purpose: str = "organic", bpm_fallback: float = 120.0) -> Plan | None:
    spec = TEMPLATES[template]
    fps = ctx.fps
    W = spec["world"]
    in_world = [s for s in ctx.shots if v(s).get("world") == W and v(s)["color"] in ("cognac", "black")]
    if template in NEW_WORLD_TEMPLATES and ctx.new_from:
        # новые миры — только из новых съёмок владельца (старые кадры этих миров в такой схеме не утверждались)
        in_world = [s for s in in_world if (s["file"].get("indexed_at") or "") >= ctx.new_from]
    if not in_world:
        return None

    # 1. мир и цвет: цвет, в котором есть хук «внутри видно 2 шт.» (и для смены мира — уличный план того же цвета)
    colors = []
    for c in ("black", "cognac"):
        cw = [s for s in in_world if v(s)["color"] == c]
        if spec["steps"][0] == "inside" and not any(is_inside(s) for s in cw):
            continue
        if len(cw) < 3 and not spec["change"]:
            continue                                     # «одного мира» — нужно ≥ 3 плана этого цвета
        if spec["change"]:
            other = [s for s in ctx.shots if v(s).get("world") == spec["change"]["world"] and v(s)["color"] == c]
            if not other:
                continue
        colors.append(c)
    if not colors:
        return None
    ctx.rng.shuffle(colors)
    if ctx.avoid_color in colors:                       # другой цвет, чем у прошлого ролика дня — если получится
        colors.remove(ctx.avoid_color)
        colors.append(ctx.avoid_color)
    for C in colors:
        plan = _build_color(ctx, template, purpose, bpm_fallback, spec, in_world, C)
        if plan:
            return plan
    return None


def _build_color(ctx, template, purpose, bpm_fallback, spec, in_world, C):
    fps = ctx.fps
    W = spec["world"]
    pool = [s for s in in_world if v(s)["color"] == C]
    change_pool = [s for s in ctx.shots if spec["change"] and v(s).get("world") == spec["change"]["world"]
                   and v(s)["color"] == C]

    # 2. сетка темпа: длина — целое число тактов, первая склейка ≤ 1.5 с, планы ≤ 2 с (кроме лупа/карточки)
    if ctx.beats and len(ctx.beats) > 4:
        diffs = sorted(b - a for a, b in zip(ctx.beats, ctx.beats[1:]))
        ib = diffs[len(diffs) // 2]
    else:
        ib = 60.0 / bpm_fallback
    bar = 4 * ib
    wanted = [] if ctx.trans3d_only else list(ctx.force3d)   # 3D только в переходах: никаких 3D-планов
    # нет надёжного кадра с торцом (разметка «торец» на наших исходниках не подтверждается визуальной
    # проверкой) → торец показывает 3D s_profile (инструкция 3D, раздел 6.3); в organic — один 3D-план
    if "profile" in spec["steps"] and not any(x in SEG3D or x in TRANS3D for x in wanted) and ctx.auto_profile3d \
            and not ctx.trans3d_only:
        wanted.append("s_profile")
    scenes3d = [sc for sc in wanted if sc in SEG3D and W != "street_hands"
                and (ctx.models.get(C) if sc != "s_two_colours" else (ctx.models.get("black") and ctx.models.get("cognac")))]
    seg3d_s = sum(nb3d(ib, x) for x in scenes3d) * ib
    fits = [n for n in (4, 3, 5) if 7.0 <= n * bar <= 10.0] if purpose == "organic" else \
        [n for n in (5, 4, 6) if 9.0 <= n * bar <= 12.5]               # promote 9–15 с (с карточкой)
    bars = next((n for n in fits if seg3d_s <= ctx.max3d_share * n * bar + 1e-6), max(fits) if fits else 4)
    while scenes3d and sum(nb3d(ib, x) for x in scenes3d) * ib > ctx.max3d_share * bars * bar + 1e-6:
        scenes3d.pop()                                   # 3D не больше 30 % длины: лишний 3D-план не ставим
    # медленный трек (доля > 0.55 с): режем по восьмым — иначе планы по 1.3+ с и ролик «стоит» (разбор монтажа)
    ib_beat = ib
    sub = 2 if ib > 0.55 else 1
    ib = ib / sub
    B = bars * 4 * sub
    steps = list(spec["steps"])
    if ctx.calm and "profile" in steps:
        # кадр «торец» в исходниках не подтверждается (на нём не видно толщины) — «Ultra-slim» на нём выглядит
        # ошибкой; в спокойном монтаже этот шаг пропускаем, пока нет настоящего кадра с торцом
        steps.remove("profile")
    if ctx.calm and not spec["change"] and len(steps) >= 3 and ctx.rng.random() < 0.5:
        steps[-1], steps[-2] = steps[-2], steps[-1]      # вариативный сценарий: порядок середины меняется по дням
    first_b = 3 if 3 * ib <= 1.5 + 1e-6 else 2
    if sub == 2:
        first_b = max(2, int(1.4 / ib + 1e-6))
    max_b = max(2, int(2.0 / ib + 1e-6))
    n_mid = len(steps) - 1
    tail_min = 2 if purpose == "organic" else 0
    mid_total = min(B - first_b - tail_min, n_mid * max_b)
    mids = [mid_total // n_mid + (1 if i < mid_total % n_mid else 0) for i in range(n_mid)] if n_mid else []
    if ctx.calm and n_mid >= 2 and ctx.rng.random() < 0.6:
        a_, b_ = ctx.rng.sample(range(n_mid), 2)          # вариативный ритм: одна доля переходит между планами
        if mids[a_] > 2:
            mids[a_] -= 1
            mids[b_] += 1
    if any(m < 2 for m in mids):
        return None
    slots = [first_b] + mids
    loop_b = B - sum(slots) if purpose == "organic" else 0

    # 3. планы по ролям, с непрерывностью действия (end_state → start_state)
    used: list = []

    def score(s, role, prev):
        sc = v(s)["hero_score"] / 3 + ctx.rng.random()
        if ROLE_TEST.get(role, lambda x: True)(s):
            sc += 6
        if prev is not None:
            a, b = v(prev).get("end_state"), v(s).get("start_state")
            if a and b:
                sc += 2 if b in COMPAT.get(a, set()) else -3
        if any(u["file"]["id"] == s["file"]["id"] and u["shot"]["id"] != s["shot"]["id"] for u in used):
            sc += 0.5                                   # тот же дубль — хорошо для непрерывности
        if s["shot"]["id"] in ctx.avoid_first and not used:
            sc -= 20
        if s["shot"]["id"] in ctx.recent_shots or s["file"]["id"] in ctx.recent_shots:
            sc -= 7                                     # 02.12: кадры вчерашних роликов — только если других нет
        # разбор монтажа: в середине ролика нужен кадр с действием и руками, а не каталожный «лежит»
        if v(s)["action"] == "static" and role not in ("inside",):
            sc -= 2
        if role == "inside":                             # fix-01 §5: хук — действие (открывает, кладёт), не «лежит»
            sc += {"open": 2.5, "insert": 2.5, "reveal": 2, "rotate": 1}.get(v(s)["action"], 0)
        if v(s).get("hands") in ("bare", "gloves"):
            sc += 1.5
        return sc

    chosen = []
    for i, (role, nb) in enumerate(zip(steps, slots)):
        d = nb * ib
        src_pool = change_pool if (spec["change"] and role == spec["change"]["step"]) else pool
        cands = [s for s in src_pool if s not in used and usable_len(s) >= d]
        if role == "inside":
            cands = [s for s in cands if is_inside(s)]
        if not cands:
            if role in ("inside",) or (spec["change"] and role == spec["change"]["step"]):
                return None
            continue                                    # необязательная роль: пропускаем, доли уйдут в луп
        best = max(cands, key=lambda s: score(s, role, chosen[-1][0] if chosen else None))
        used.append(best)
        chosen.append((best, role, nb))
    if len(chosen) < 3:
        return None

    # 3D-планы (раздел 3): внутри ролика — после хука и до лупа/карточки, не подряд; хук всегда реальный
    for sc in sorted(scenes3d, key=lambda x: x != "s_profile"):   # торец — на место реального торца, потом остальные
        e = (pseudo3d(sc, W, C), SEG3D[sc]["role"], nb3d(ib, sc))
        k = next((j for j, (s_, r_, _) in enumerate(chosen) if j > 0 and r_ == SEG3D[sc]["role"]
                  and not s_.get("three")), None)
        if k is not None:                                # 3D заменяет реальный план той же роли (торец)
            used.remove(chosen[k][0])
            chosen[k] = e
            continue
        # только в основном мире: до смены мира (студия → улица), не после неё
        stop = next((j for j, (_, r_, _) in enumerate(chosen) if spec["change"] and r_ == spec["change"]["step"]),
                    len(chosen))
        pos = min(2, stop)
        while pos < stop and (chosen[pos - 1][0].get("three") or chosen[pos][0].get("three")):
            pos += 1
        if pos < 1 or chosen[pos - 1][0].get("three") or (pos < len(chosen) and chosen[pos][0].get("three")):
            continue
        chosen.insert(pos, e)
    # длина — целые такты: укорачиваем реальные планы середины, при нехватке убираем последний
    limit = B - tail_min
    while sum(nb for _, _, nb in chosen) > limit:
        reals = [j for j, (s_, _, _) in enumerate(chosen) if j > 0 and not s_.get("three")]
        big = [j for j in reals if chosen[j][2] > 2]
        if big:
            j = max(big, key=lambda j: chosen[j][2])
            chosen[j] = (chosen[j][0], chosen[j][1], chosen[j][2] - 1)
        elif len(reals) > 1:
            used.remove(chosen[reals[-1]][0])
            chosen.pop(reals[-1])
        else:
            break
    for j in range(len(chosen) - 1, 0, -1):              # два 3D-плана подряд — второй убираем
        if chosen[j][0].get("three") and chosen[j - 1][0].get("three"):
            chosen.pop(j)
    if sum(nb for _, _, nb in chosen) > limit:
        return None
    if purpose == "organic":
        loop_b = B - sum(nb for _, _, nb in chosen)

    # 4. promote: один план второго цвета (того же мира) + карточка
    second = None
    if purpose == "promote" and not spec["change"]:      # со сменой мира второй цвет дал бы третий мир
        other_c = "cognac" if C == "black" else "black"
        both = [s for s in ctx.shots if v(s).get("world") == W and v(s).get("both_colors_in_frame")]
        oc = both or [s for s in in_world if v(s)["color"] == other_c and (is_inside(s) or v(s)["action"] == "open")]
        oc = [s for s in oc if usable_len(s) >= 2 * ib]
        if oc:
            second = max(oc, key=lambda s: v(s)["hero_score"])
            chosen.append((second, "both" if second in both else "second_color", min(max_b, 3)))

    # 5. клипы и тексты
    segments, clips, screens, sfx = [], [], [], [{"t": 0.0, "kind": "click", "gain_db": -4}]
    used_texts = set()
    ban_words = tuple(w for sc_, ws in (("s_profile", ("slim",)), ("s_two_colours", ("colour",)),
                                        ("s_float_callouts", ("leather", "magnetic")), ("s_hero_spin", ("redesigned",)))
                      if any(x[0].get("three") == sc_ for x in chosen) for w in ws)
    hook = pick_hook(ctx, chosen[0][0], purpose, template, ban_words)
    # тексты планов не повторяют хук (разбор 01.12: хук «Eco-leather. Magnetic. Ultra-slim.» → «Eco-leather. Ultra-slim.»)
    hook_low = " ".join(hook["screens"]).lower()
    ban_words = ban_words + tuple(w for w in ("leather", "slim", "magnet", "wallet", "holds", "pocket", "carry")
                                  if w in hook_low)
    # тексты заранее (текст = план): нужно знать, какие планы останутся без текста
    pre_txt = []
    for i, (s, role, nb) in enumerate(chosen):
        if i == 0:
            eb = hook.get("eyebrow")
            if "first_frame_explains_product" in ctx.qc_fail and not eb:
                eb = "The condom case"                   # прошлая попытка: по первому кадру не понятно, что это
            pre_txt.append({"text": hook["screens"][0], "eyebrow": eb, "id": hook["id"]})
            continue
        if s.get("three"):
            pre_txt.append(None)                          # 3D-план: свой текст ниже
            continue
        if role == "second_color":
            want_id = "p_sec_cognac" if v(s)["color"] == "cognac" else "p_sec_black"     # текст = цвет в кадре
            tt = next((x for x in ctx.texts if x["id"] == want_id), None)
        else:
            tt = pick_text(ctx, role, used_texts, s, ban_words)
        if tt:
            used_texts.add(tt["id"])
        pre_txt.append({"text": tt["screens"][0], "id": tt["id"], "action": tt.get("action")} if tt else None)
    # fix-01 §4: два плана подряд без текста дают > 1.5 с без текста — второй убираем (доли уйдут в луп)
    j = 2
    while j < len(chosen):
        s_, r_, _ = chosen[j]
        if not s_.get("three") and pre_txt[j] is None and pre_txt[j - 1] is None and r_ not in ("street",) \
                and len([x for x in chosen if not x[0].get("three")]) > 3:
            used.remove(s_) if s_ in used else None
            chosen.pop(j)
            pre_txt.pop(j)
            continue
        j += 1
    # fix-01 §4/§5: план без текста — не дольше 1.5 с; статичный первый план — не дольше 1.2 с
    cap_nb = max(2, int(1.1 / ib + 1e-6))                 # план без текста ~1 с: пустой план дольше — «мёртвый»
    for i, (s, role, nb) in enumerate(chosen):
        if i > 0 and not s.get("three") and pre_txt[i] is None and nb > cap_nb:
            chosen[i] = (s, role, cap_nb)
    if v(chosen[0][0]).get("action") == "static" and chosen[0][2] * ib > 1.2 + 1e-6:
        chosen[0] = (chosen[0][0], chosen[0][1], max(2, int(1.2 / ib + 1e-6)))
        static_first = True
    else:
        static_first = False
    if purpose == "organic":
        loop_b = B - sum(nb for _, _, nb in chosen)        # освободившиеся доли — в луп
        # луп не длиннее ~1 с: лишние доли — планам с текстом (до 2 с), иначе ролик «стоит» на повторе хука
        for j, (s_, r_, nb_) in enumerate(chosen):
            if loop_b * ib <= (0.6 if ctx.calm else 1.0) + 1e-6:
                break
            if j > 0 and not s_.get("three") and pre_txt[j] is not None:
                cap_b = int(2.5 / ib + 1e-6) if ctx.calm else max_b      # спокойный монтаж: план до 2.5 с
                add = min(cap_b - nb_, int((loop_b * ib - (0.6 if ctx.calm else 1.0)) / ib + 0.999))
                if add > 0 and usable_len(s_) >= (nb_ + add) * ib:
                    chosen[j] = (s_, r_, nb_ + add)
                    loop_b -= add
    if purpose != "organic":                                 # promote: короткое тело — сначала удлиняем планы с текстом
        deficit = int(math.ceil(7.4 / ib)) - sum(nb for _, _, nb in chosen)
        for j, (s_, r_, nb_) in enumerate(chosen):
            if deficit <= 0:
                break
            if j > 0 and not s_.get("three") and pre_txt[j] is not None:
                add = min(max_b - nb_, deficit)
                if add > 0 and usable_len(s_) >= (nb_ + add) * ib:
                    chosen[j] = (s_, r_, nb_ + add)
                    deficit -= add
    # всё ещё длинный луп (organic) или короткое тело promote (< 9 с с карточкой) → добираем материал:
    # свободный план того же мира/цвета (без текста, ~1 с, не подряд с другим «без текста») или продолжение
    # уже взятого дубля (другой отрезок того же действия, с тем же текстом — склейка наездом)
    def short_by():
        if purpose == "organic":
            return loop_b - max(2, int((0.6 if ctx.calm else 1.0) / ib + 1e-6))
        return int(math.ceil(7.4 / ib)) - sum(nb for _, _, nb in chosen)

    guard = 0
    while short_by() >= 2 and guard < 5:
        guard += 1
        stop_k = next((k for k, (_, r_, _) in enumerate(chosen) if spec["change"] and r_ == spec["change"]["step"]),
                      len(chosen))                          # только в основном мире, до смены мира
        spots = [k for k in range(1, stop_k + 1)
                 if pre_txt[k - 1] is not None and (k == len(chosen) or pre_txt[k] is not None or chosen[k][0].get("three"))]
        nb_x = min(cap_nb, short_by())
        # запасной план без текста: не «открытый пустой чехол» (разбор 02.12: после перехода мелькал пустой чехол);
        # глобально такие планы не отсекаем — разметка «открыт, внутри не видно» бывает и у нормальных кадров
        empty_open = lambda x: (not v(x).get("shows_inside")
                                and v(x).get("start_state") in ("open", "opening") and v(x).get("end_state") in ("open", "opening"))
        spare = [x for x in pool if x not in used and x is not chosen[0][0] and usable_len(x) >= nb_x * ib
                 and not empty_open(x)]
        def fits_at(x, k):                                # непрерывность: открыт/закрыт совпадает с соседями
            a_, b_ = chosen[k - 1][0], (chosen[k][0] if k < len(chosen) else None)
            ok_prev = a_.get("three") or v(x).get("start_state") in COMPAT.get(v(a_).get("end_state"), {v(x).get("start_state")})
            ok_next = b_ is None or b_.get("three") or v(b_).get("start_state") in COMPAT.get(v(x).get("end_state"),
                                                                                         {v(b_).get("start_state")})
            return ok_prev and ok_next

        options = [(x, k) for x in spare for k in spots if fits_at(x, k)] if nb_x >= 2 else []
        if options:
            x, pos = max(options, key=lambda xk: (v(xk[0]).get("hands") in ("bare", "gloves"),
                                                  v(xk[0])["action"] != "static", v(xk[0])["hero_score"], xk[1]))
            used.append(x)
            chosen.insert(pos, (x, "palm" if is_palm(x) else "close", nb_x))
            pre_txt.insert(pos, None)
        else:
            # продолжение дубля: самый длинный реальный план (в т. ч. хук), который делится на два отрезка
            nb_x = min(max_b, short_by())
            if ctx.calm:
                nb_x = min(nb_x, max(2, int(0.8 / ib + 1e-6)))     # понемногу, чтобы планы не росли скачком
            cands = [(j_, e) for j_, e in enumerate(chosen) if not e[0].get("three") and e[1] not in ("second_color", "both")
                     and (j_ < stop_k or purpose != "organic")
                     and pre_txt[j_] is not None                          # продолжаем только план с текстом
                     and e[0]["shot"]["dur"] - 0.6 >= e[2] * ib + nb_x * ib + 0.2]
            if not cands or nb_x < 2:
                break
            # продолжаем живое действие (руки, движение), а не каталожный «лежит» (коробка)
            j_, (x, r_, nb_) = max(cands, key=lambda je: (pre_txt[je[0]] is not None,
                                                          v(je[1][0]).get("hands") in ("bare", "gloves")
                                                          or v(je[1][0])["action"] != "static",
                                                          je[1][0]["shot"]["dur"]))
            if ctx.calm:
                # спокойный монтаж: не режем дубль — просто дольше держим тот же план (без склейки-«сбоя»);
                # хук не удлиняем (первая склейка ≤ 1.5 с), план — не дольше 2.5 с
                if j_ == 0 or (nb_ + nb_x) * ib > 2.5 + 1e-6:
                    alt = [(k_, e) for k_, e in cands if k_ > 0 and (e[2] + nb_x) * ib <= 2.5 + 1e-6]
                    if not alt:
                        break
                    j_, (x, r_, nb_) = alt[0]
                if usable_len(x) >= (nb_ + nb_x) * ib:
                    chosen[j_] = (x, r_, nb_ + nb_x)
                    if purpose == "organic":
                        loop_b -= nb_x
                    continue
                break
            st, du = x["shot"]["start"], x["shot"]["dur"]
            cut_at = st + 0.15 + nb_ * ib + 0.1
            a = {**x, "shot": {**x["shot"], "id": x["shot"]["id"] + "#a", "start": st, "dur": cut_at - st, "end": cut_at}}
            b = {**x, "shot": {**x["shot"], "id": x["shot"]["id"] + "#b", "start": cut_at,
                               "dur": st + du - cut_at, "end": st + du}, "cont": True}
            chosen[j_] = (a, r_, nb_)
            chosen.insert(j_ + 1, (b, r_, nb_x))
            pre_txt.insert(j_ + 1, pre_txt[j_])               # тот же текст — это то же действие
        if purpose == "organic":
            loop_b -= nb_x
    t = 0.0
    seg3d_layers, clip_roles, after3d = [], [], []
    pal = brand()["palette"]
    preroll = False                                        # луп = живой разбег дубля (спокойный монтаж)
    for i, (s, role, nb) in enumerate(chosen):
        d = nb * ib
        if s.get("three"):
            sc3 = s["three"]
            # предыдущий реальный план уходит под 3D на 3 кадра (кросс-фейд реальный → 3D)
            clips[-1]["durationInFrames"] += FADE3D
            segments[-1].src_dur = round(segments[-1].src_dur + FADE3D / fps, 3)
            other = "black" if C == "cognac" else "cognac"
            # размер 3D-чехла = размер чехла в соседнем реальном кадре (по замеру кадров)
            top_, bot_ = bbox(chosen[i - 1][0])
            real_s = max(0.2, bot_ - top_) * 1920 * 0.95 / 895
            size = {"s_profile": round(min(1.15, max(0.95, real_s)), 2),   # крупнее: меньше пустого фона
                    "s_hero_spin": round(min(0.95, max(0.65, real_s)), 2),
                    "s_float_callouts": 0.55}.get(sc3, round(min(0.58, max(0.5, real_s * 0.7)), 2))
            layer = {"type": SEG3D[sc3]["layer"], "scene": sc3, "from": frames(t, fps), "size": size,
                     "durationInFrames": frames(t + d, fps) - frames(t, fps), "fade": FADE3D,
                     "afterClip": len(clips) - 1, "ink": pal.get("ink", "#1d1d1b"),
                     "bg": pal.get("paper", "#F5F4F0") if W == "studio_paper" else None}
            if sc3 == "s_two_colours":
                layer.update(model=ctx.models["cognac"], model2=ctx.models["black"],
                             tune=ctx.tunes.get("cognac"), tune2=ctx.tunes.get("black"))
            else:
                layer.update(model=ctx.models[C], tune=ctx.tunes.get(C))
            if SEG3D[sc3].get("labels"):
                layer["labels"] = SEG3D[sc3]["labels"]        # текст плана — подписи выносок на самой 3D-сцене
            seg3d_layers.append(layer)
            tt = next((x for x in ctx.texts if x["id"] == SEG3D[sc3]["text"]), None) if SEG3D[sc3]["text"] else None
            if tt and tt["screens"][0] == pre_txt[0]["text"]:
                tt = None                                     # «The condom case, redesigned.» уже хук — без повтора
            if tt:
                used_texts.add(tt["id"])
                screens.append({"from": frames(t, fps), "durationInFrames": frames(t + d, fps) - frames(t, fps),
                                "text": tt["screens"][0], "eyebrow": None, "animateIn": True, "role": role,
                                "shot": s["shot"]["id"], "action": tt.get("action") or "hero", "three": sc3})
            sfx.append({"t": round(t, 2), "kind": "whoosh", "gain_db": -8})
            t += d
            continue
        tr = None
        prev3d = i > 0 and bool(chosen[i - 1][0].get("three"))
        if i > 0:
            # смена мира — на сильной доле, энергично; внутри мира — короткий толчок (match on action)
            changed = v(s).get("world") != v(chosen[i - 1][0]).get("world")
            tr = {"type": "zoom", "frames": 6} if changed else {"type": "punch", "frames": 4}
            if ctx.calm:
                tr = {"type": "cut", "frames": 0}          # спокойный монтаж: чистая склейка в долю
            if prev3d:
                tr = {"type": "cut", "frames": 0}          # 3D растворяется поверх (кросс-фейд 3 кадра)
        ov = (tr["frames"] / fps) if tr and tr["type"] == "zoom" else (FADE3D / fps if prev3d else 0.0)
        clip_roles.append(role)
        after3d.append(prev3d)
        if i == 0:
            src = s["shot"]["start"] + 0.15
            if ctx.calm:
                # уникальность по дням: начало хука — не с того же места дубля, что в последние дни
                pre_ = (loop_b * ib) if purpose == "organic" else 0.0
                room = s["shot"]["dur"] - 0.3 - d - 0.1 - pre_
                if room > 0.15:
                    src = fresh_start(ctx, s, src, src + room, pre_ + d)
            # спокойный монтаж: луп = живой «разбег» того же дубля прямо перед кадром 0 (без стоп-кадра и
            # обратного хода) — если в дубле хватает материала; разбег и план режутся одним куском (make_videos)
            # если материала меньше, чем длина лупа (но ≥ 0.5 с): начало лупа стоит на первом кадре разбега
            # (выглядит как спокойное начало плана), дальше живое движение в кадр 0
            pre = (loop_b * ib) if purpose == "organic" else 0.0
            pre_avail = min(pre, s["shot"]["end"] - 0.15 - d - 0.1 - src)
            if ctx.calm and pre > 0 and pre_avail >= min(pre, 0.5):
                src += pre_avail
                preroll = True
            else:
                preroll = False
        else:
            mid = s["shot"]["start"] + s["shot"]["dur"] / 2
            src = max(s["shot"]["start"] + 0.15, min(mid - (d + ov) / 2, s["shot"]["end"] - 0.15 - d - ov))
            if ctx.calm:
                # уникальность роликов (владелец 01.12): каждый раз другой отрезок дубля — около середины,
                # где действие, со случайным сдвигом в пределах запаса
                lo_, hi_ = s["shot"]["start"] + 0.15, s["shot"]["end"] - 0.15 - d - ov
                if hi_ > lo_:
                    src = min(hi_, max(lo_, src + ctx.rng.uniform(-0.35, 0.35) * (hi_ - lo_)))
                    src = fresh_start(ctx, s, lo_, hi_, d + ov, prefer=src)
        segments.append(seg(s, src, d + ov))
        clip = {"src": "", "from": frames(t - ov, fps), "durationInFrames": frames(t + d, fps) - frames(t - ov, fps),
                "pushIn": [1.0, 1.05]}
        if s.get("cont"):
            clip["cont"] = True                               # продолжение того же дубля (склейка внутри действия)
        if ctx.calm:
            clip["pushIn"] = [1.0, 1.04]                   # медленный наезд 1.00 → 1.04 (решение владельца 26.11)
        elif i == 0:
            clip["transitionIn"] = {"type": "impact", "frames": 3}
            if static_first:
                clip["pushIn"] = [1.0, 1.10]               # fix-01 §5: статичный первый план — быстрее наезд
        if tr:
            clip["transitionIn"] = tr
            if tr["type"] == "zoom":
                clips[-1]["transitionOut"] = tr
                sfx.append({"t": round(max(0.0, t - ov - 0.05), 2), "kind": "whoosh", "gain_db": -4})
        if ctx.calm and i > 0:
            # звук почти на каждой склейке (владелец 01.12): тихий мягкий «вжух» чуть до склейки
            sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -11,
                        "prefer": ("soft", "swish", "air", "slide")})
        if role == "close" and v(s)["action"] in ("close", "open"):
            sfx.append({"t": round(t + ib, 2), "kind": "magnet", "gain_db": -6})
        clips.append(clip)
        # текст = этот план (хук — на первом); исчезает вместе с планом
        txt = pre_txt[i]
        if txt and i > 0 and txt is pre_txt[i - 1] and screens and screens[-1]["text"] == txt["text"]:
            screens[-1]["durationInFrames"] = frames(t + d, fps) - screens[-1]["from"]   # продолжение дубля
        elif txt:
            screens.append({"from": frames(t, fps), "durationInFrames": frames(t + d, fps) - frames(t, fps),
                            "text": txt["text"], "eyebrow": txt.get("eyebrow"), "animateIn": i > 0,
                            "role": role, "shot": s["shot"]["id"], "action": txt.get("action")})
        t += d

    first = chosen[0][0]
    end = None
    if purpose == "organic":
        ld = loop_b * ib
        lov = FADE3D / fps if chosen[-1][0].get("three") else 0.0    # луп заходит под растворяющийся 3D
        if preroll:
            # «разбег»: отрезок дубля прямо перед кадром 0, вперёд; последний кадр ролика → кадр 0 без шва
            pa = min(ld + lov, pre_avail)
            lp = seg(first, segments[0].src_start - pa, pa)
            lp.shot_id = first["shot"]["id"] + "#loop"
            segments.append(lp)
        else:
            segments[0].src_dur = round(max(segments[0].src_dur, ld + lov + 0.05), 3)
            segments.append(Segment(file_id=first["file"]["id"], name=first["file"]["name"],
                                    shot_id=first["shot"]["id"] + "#loop", src_start=segments[0].src_start,
                                    src_dur=round(ld + lov, 3), hdr=first["file"]["probe"]["hdr"],
                                    bbox=v(first)["case_bbox"], stabilize=segments[0].stabilize, reverse=True,
                                    zoom=segments[0].zoom))
        clips.append({"src": "", "from": frames(t - lov, fps), "durationInFrames": frames(t + ld, fps) - frames(t - lov, fps),
                      "pushIn": [1.08, 1.0],
                      "transitionIn": {"type": "cut", "frames": 0} if lov else {"type": "punch", "frames": 4}})
        if ctx.calm:
            # спокойный монтаж: без обратного хода (руки «назад» выглядят странно) — стоп-кадр кадра 0 с мягким
            # отъездом камеры к масштабу кадра 0; последний кадр ролика = первый (бесшовный луп)
            clips[-1].update({"freeze": True, "pushIn": [1.04, 1.0], "transitionIn": {"type": "cut", "frames": 0}})
            if preroll:                                     # живой разбег: тот же масштаб, что у кадра 0, без стоп-кадра
                clips[-1].update({"freeze": False, "pushIn": [1.0, 1.0], "preroll": True,
                                  "holdStart": max(0, clips[-1]["durationInFrames"] - round(pa * fps))})
        if ctx.calm:                                         # склейка в луп — тоже со звуком
            sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -11,
                        "prefer": ("soft", "swish", "air", "slide")})
        clip_roles.append("loop")
        after3d.append(bool(chosen[-1][0].get("three")))
        # луп = первый план задом наперёд → на нём тот же хук; последний кадр с текстом = кадр 0 (бесшовно)
        screens.append({"from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                        "text": pre_txt[0]["text"], "eyebrow": pre_txt[0].get("eyebrow"), "animateIn": False,
                        "role": "loop", "shot": first["shot"]["id"], "action": None, "holdEnd": True})
        if ctx.calm and ld >= 0.8:
            screens[-1]["animateIn"] = True                # луп: хук снова выезжает и к концу стоит целиком (= кадр 0)
        chosen.append((first, "loop", loop_b))
        t += ld
    else:
        cd = round(min(bar, 0.2 / 0.8 * t), 3)                        # карточка ≤ 20 % длины
        last = max([s for s in pool if s not in used] or pool,
                   key=lambda s: (is_palm(s), v(s)["hero_score"]))
        ls = last["shot"]
        segments.append(seg(last, max(ls["start"] + 0.15, ls["start"] + ls["dur"] / 2 - cd / 2), cd))
        p = brand()["product"]
        top, bot = bbox(last)
        tag_top = 500                                                  # цена под вордмарком, всегда
        need_top = (tag_top + 140 + 40) / 1920                         # низ строки доставки + 40 px
        shift_px, scale = 0.0, 1.0
        if top < need_top:
            # сдвигаем кадр вниз (с увеличением, чтобы не открыть край), пока чехол не уйдёт ниже текста
            for _ in range(20):
                scale = 1 + 2 * shift_px / 1920 + 0.02
                new_top = 0.5 + (top - 0.5) * scale + shift_px / 1920
                if new_top >= need_top:
                    break
                shift_px += 30
        clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + cd, fps) - frames(t, fps),
                      "pushIn": [scale, scale], "offsetY": round(shift_px), "transitionIn": {"type": "punch", "frames": 4}})
        clip_roles.append("card")
        after3d.append(bool(chosen[-1][0].get("three")))
        end = {"from": frames(t, fps), "durationInFrames": frames(t + cd, fps) - frames(t, fps),
               "color": text_color(last), "eyebrow": "The condom case", "price": p["price"],
               "site": p["site"].upper(), "shipping": p["shipping"], "tagTop": tag_top}
        chosen.append((last, "card", 0))
        t += cd
    total = round(t, 3)

    # 3D-модель чехла (раздел 8 + правка владельца 28.11.2026): цвет модели = цвет ролика
    three = list(seg3d_layers)
    model = ctx.models.get(C)
    fly_used = False
    trans_used = None
    want_t = [x for x in ctx.force3d if x in TRANS3D][:1]          # в ролике не больше одного типа 3D-перехода
    if model and want_t:
        tl = _transition(want_t[0], ctx, chosen, clips, clip_roles, after3d, seg3d_layers, screens, ib, fps, model, C)
        if tl:
            three.append(tl)
            trans_used = want_t[0]
            sfx.append({"t": round(tl["from"] / fps, 2), "kind": "whoosh", "gain_db": -6})
    if model and not trans_used and (not ctx.calm or ctx.trans3d_only):
        seg_s = sum(l["durationInFrames"] for l in seg3d_layers) / fps
        cands = [k for k in range(1, len(clips)) if clip_roles[k] not in ("loop", "card") and not after3d[k]
                 and not any(l["afterClip"] == k for l in seg3d_layers)]
        street = next((k for k in cands if clip_roles[k] == "street"), None)
        # склейка для пролёта: у плана A должно хватить места на медленный влёт (FLY_S × FLY_CUT + 0.5 с);
        # улица — если там хватает, иначе склейка с самым длинным планом A
        need = round((FLY_S * FLY_CUT + 0.5) * fps)
        room_of = lambda k: clips[k]["from"] - clips[k - 1]["from"]
        later = [k for k in cands if k >= 2] or cands        # хук (план 1) пролётом не закрываем
        if street is not None and room_of(street) >= need:
            idx = street
        else:
            idx = max(later, key=lambda k: (room_of(k) >= need, room_of(k), k == 2)) if later else None
        if idx == 1:
            idx = None                                        # остался только хук — ролик без пролёта
        # 3D не больше max_share длины (раздел 1); пролёт ≈ 0.4 с
        calm = bool({"looks_like_ad", "shots_feel_continuous"} & ctx.qc_fail)   # прошлая попытка: «реклама»/рваный
        if idx is not None and not calm and (seg_s + FLY_S) <= ctx.max3d_share * total + 1e-6:
            # пролёт на сильной склейке в середине (для студия→улица — ровно на смене мира)
            cut = clips[idx]["from"] + (clips[idx].get("transitionIn", {}).get("frames", 0)
                                        if clips[idx].get("transitionIn", {}).get("type") == "zoom" else 0)
            if clips[idx].get("transitionIn", {}).get("type") == "zoom":
                clips[idx]["transitionIn"] = {"type": "punch", "frames": 4}       # 3D заменяет зум-переход
                clips[idx - 1].pop("transitionOut", None)
            # пролёт медленный (владелец 01.12, дважды: «замедлить»): 2.2 с, чехол ≈ 1.1 с плывёт в кадре,
            # кадр закрыт на 80 % длины — ровно на склейке; «вжух» — на наезде к камере.
            # Влёт начинается не раньше чем через 0.5 с после начала плана A
            fly = round(FLY_S * fps)
            pre = round(FLY_CUT * fly)
            room = cut - clips[idx - 1]["from"] - round(0.5 * fps)
            if pre > room:
                pre = max(round(1.0 * fps), room)
                fly = round(pre / FLY_CUT)
            three.append({"type": "fly", "model": model, "tune": ctx.tunes.get(C), "from": max(0, cut - pre),
                          "durationInFrames": fly})
            # звук перехода (владелец 01.12): мягкий «вжух» на влёте, сильный — на наезде к камере, щелчок на склейке;
            # остальные эффекты вокруг перехода убираем, чтобы не было каши
            f0, f1 = (cut - pre) / fps, (cut - pre + fly) / fps
            sfx[:] = [x for x in sfx if not (f0 - 0.3 <= x["t"] <= f1 + 0.2)]
            sfx += [{"t": round(max(0.0, f0 + 0.05), 2), "kind": "whoosh", "gain_db": -9, "force": True,
                     "prefer": ("soft", "air")},
                    {"t": round(max(0.0, (cut - 6) / fps), 2), "kind": "whoosh", "gain_db": -2, "force": True,
                     "prefer": ("swoosh", "swhoosh", "swish")},
                    {"t": round(cut / fps + 0.03, 2), "kind": "click", "gain_db": -9, "force": True,
                     "prefer": ("tap", "click")}]
            fly_used = True
        if end and not ctx.trans3d_only:
            # финал promote: 3D-чехол медленно поворачивается на бумаге под вордмарком и ценой
            three.append({"type": "hero", "model": model, "tune": ctx.tunes.get(C), "from": end["from"],
                          "durationInFrames": end["durationInFrames"]})
            end["color"] = "ink"
            end["tagTop"] = 500

    clip_shots = [s_["shot"]["id"] for s_, _, _ in chosen if not s_.get("three")]   # клип k ↔ план
    for k, c in enumerate(clips):
        c["role"] = clip_roles[k] if k < len(clip_roles) else None
        sh_ = next((x for x, _, _ in chosen if not x.get("three") and x["shot"]["id"] == clip_shots[k]), None) \
            if k < len(clip_shots) else None
        if sh_ is not None:
            tp_, bt_ = bbox(sh_)
            c["big"] = (bt_ - tp_) * c.get("pushIn", [1, 1])[0] > 0.5   # крупный план: наезд зальёт кадр чехлом
    # цвет текста по зоне текста плана (fix-03): ink — только светло и спокойно, иначе белый (+ плашка на пёстром)
    for sc in screens:
        if sc.get("three"):
            sc["color"], sc["plate"] = "ink", False        # уточняется по фону мира в make_videos
            continue
        sh = next(s for s, _, _ in chosen if s["shot"]["id"] == sc["shot"])
        m = sh["shot"]["metrics"]
        lum = m.get("text_luma") or m.get("luma_top") or 0.5
        # светлый фон (серая бумага, перчатки, небо) — тёмный текст; тёмный — белый с тенью
        sc["color"] = "ink" if lum > 0.55 else "white"
        sc["plate"] = False                       # плашки выглядят шаблонно (визуальная проверка) — без них
        # текст не ложится на чехол и руки: под него, а если и там нет места — кадр сдвигается вниз
        top, bot = bbox(sh)
        lines = max(1, math.ceil(len(sc["text"]) / 17))
        block = lines * 100 + (56 if sc.get("eyebrow") else 0)          # высота блока текста, px
        need_top = (300 + block + 30) / 1920 + 0.04          # запас: чехол в плане двигается
        if top >= need_top:
            continue
        y_below = int(bot * 1920 + 40)
        if y_below + block <= 1248:
            sc["top"] = y_below
            continue
        # сдвиг кадра вниз с увеличением (как у карточки), пока предмет не уйдёт под текст; ≤ 1.35×
        shift_px, scale = 0.0, 1.0
        for _ in range(16):
            scale = 1 + 2 * shift_px / 1920 + 0.02
            if 0.5 + (top - 0.5) * scale + shift_px / 1920 >= need_top or scale > 1.35:
                break
            shift_px += 30
        fill = False
        if 0.5 + (top - 0.5) * scale + shift_px / 1920 < need_top and W in ("studio_paper", "gloves"):
            # предмет слишком высокий: на ровном фоне (бумага, серый) кадр только опускается (без уменьшения —
            # уменьшенный кадр давал «странные края» по бокам, замечание владельца 30.11); сверху — поле цвета
            # верхнего края кадра с плавным переходом. Чехол не уходит за нижний край (≤ 0.97 высоты)
            sh = min((need_top - top) * 1920, (0.97 - bot) * 1920)
            if sh > 40:
                scale, shift_px, fill = 1.0, sh, True
        for k, c in enumerate(clips):
            if clip_shots[k] == sc["shot"] and c["from"] < sc["from"] + sc["durationInFrames"] \
                    and sc["from"] < c["from"] + c["durationInFrames"]:
                c["offsetY"] = round(shift_px)
                c["pushIn"] = [round(scale * c["pushIn"][0], 3), round(scale * c["pushIn"][1], 3)]
                c["roomFor"] = "text"
                if fill:
                    c["fill"] = True                           # цвет поля подберёт make_videos по кадру
        sc["top"] = 300

    # fix-01 §4: на открытом чехле в премиуме — выноска к слоту (линия 300 px)
    if screens and v(first).get("shows_inside") and not ctx.calm:
        xc, yc = case_center(first)
        c0 = clips[0]
        s0, off = c0.get("pushIn", [1, 1])[0], c0.get("offsetY", 0)
        screens[0]["callout"] = {"x": round(540 + (xc * 1080 - 540) * s0), "y": round(960 + (yc * 1920 - 960) * s0 + off)}
    plan = Plan(template, "premium", {
        "template": template, "style": "premium", "fps": fps, "durationInFrames": frames(total, fps),
        "clips": clips, "screens": screens, "textColor": "white", "endFrame": end, "threeD": three,
        "textAnim": "reveal" if ctx.calm else "words"}, segments, sfx,
        hook["id"], total, C, first["shot"]["id"])
    plan.purpose, plan.bpm = purpose, round(60 / ib_beat, 1)
    plan.text_ids = [x["id"] for x in pre_txt[1:] if x and x.get("id")]      # надписи кадров (для used.json)
    fly_ = next((l["from"] for l in three if l["type"] == "fly"), -1)
    plan.signature = "|".join([template, ",".join(x["shot"]["id"].split("#")[-1] + "@" + x["file"]["id"][-6:]
                                                  for x, _, _ in chosen if not x.get("three")),
                               ",".join(f"{sg.src_start:.1f}" for sg in segments), str(fly_ // 15)])
    plan.uses3d = bool(three)
    plan.three = {"transition": trans_used or ("fly" if fly_used else None),
                  "segment": [l["scene"] for l in seg3d_layers] or None, "model": C,
                  "share": round(sum(l["durationInFrames"] for l in three if l["type"] != "hero") / fps / total, 2),
                  "transitions": sum(1 for l in three if l["type"] in ("fly",) + TRANS_LAYERS),
                  # этап 5: финал promote — s_endcard_3d (3D-чехол поворачивается под вордмарком и ценой)
                  "endcard": "s_endcard_3d" if any(l["type"] == "hero" for l in three) else None}
    plan.world = W
    plan.shots = [{"shot": s["shot"]["id"], "file": s["file"]["name"], "role": r, "world": v(s).get("world"),
                   "hands": v(s).get("hands"), "color": v(s)["color"], "inside": bool(v(s).get("shows_inside")),
                   "both": bool(v(s).get("both_colors_in_frame")), "dur": round(nb * ib, 3) if nb else None,
                   "three": s.get("three")}
                  for s, r, nb in chosen]
    plan.missing = [] if any(x["hands"] in ("bare", "gloves") for x in plan.shots) else ["hands"]
    plan.checks = plan_qc(plan, ib)
    return plan


def _fit3d(s: dict):
    """Чехол в кадре ролика после кадрирования: (ширина, центр x, высота) в долях кадра, или None."""
    g = _geom(s)
    if g is None:
        return None
    wf, xc, top, bot = g
    z, x0, _ = framing(s)
    return wf * z, (xc - x0) * z if z != 1.0 else xc, bbox(s)[1] - bbox(s)[0]


def _transition(kind, ctx, chosen, clips, clip_roles, after3d, seg3d_layers, screens, ib, fps, model, C):
    """3D-переход между двумя реальными планами одного цвета (раздел 2).

    Переход стоит симметрично вокруг склейки: старт и приземление — на долях сетки (2 доли, если
    длительность в допуске, иначе 1 доля, начиная с половины доли). Чехол должен быть закрыт в конце A
    и в начале B (поза открытого чехла не совпадёт с моделью без клапана). Поза A и B считаются
    по кадрам в make_videos; если она не определится уверенно — переход убирается.
    """
    lo, hi = TRANS3D[kind]["range"]
    D = 2 * ib if lo <= 2 * ib <= hi else ib
    if not lo - 0.05 <= D <= hi + 0.05:
        return None
    poses = TRANS3D[kind]["poses"]
    real = [s for s, r, _ in chosen if not s.get("three") and r not in ("loop", "card")]
    # кандидаты: склейка клипа k-1 → k, оба реальные, не после 3D-плана и не перед ним
    cands = []
    Df = int(round(D * fps))
    why: dict = {}                                       # почему склейки не подошли — в замечание отчёта
    skip = lambda r: why.__setitem__(r, why.get(r, 0) + 1)   # noqa: E731
    ctx.trans3d_why = why
    # гибрид: последний план закрывает сцена финала (чехол влетает, логотип) — переход на него не ставим
    last = max((i for i, r in enumerate(clip_roles) if r not in ("loop", "card")), default=-1)
    for k in range(1, len(clips)):
        if clip_roles[k] in ("loop", "card") or after3d[k] or any(l["afterClip"] in (k - 1, k) for l in seg3d_layers):
            skip("луп/карточка/3D-план")
            continue
        if getattr(ctx, "hybrid_on", False) and k == last:
            skip("финал — сцена гибрида")
            continue
        if k == 1 and getattr(ctx, "proof_hook", False):
            skip("хук-доказательство")                     # Блок 1: полёт закрыл бы момент «внутри видно»
            continue
        a_shot, b_shot = real[k - 1], real[k]
        # 16.12 ролик 4: 3D-кувырок между двумя кусками одного дубля — тот же чехол на том же фоне «превращается» в
        # себя же, а на входе модель просвечивает поверх настоящего чехла. 3D-переход — только между разными дублями
        if (a_shot.get("file") or {}).get("id") and (a_shot.get("file") or {}).get("id") == (b_shot.get("file") or {}).get("id"):
            skip("тот же дубль")
            continue
        a_closed = v(a_shot).get("end_state") in ("closed", "closing")
        b_closed = v(b_shot).get("start_state") in ("closed", "closing")
        if ("A" in poses and not a_closed) or ("B" in poses and not b_closed):
            skip("чехол открыт" + (" в A" if "A" in poses and not a_closed else " в B"))
            continue                                       # поза открытого чехла не совпадёт с моделью без клапана
        # владелец 16.12 «не было 3D»: 17.12 переход не сел — в A чехол у края кадра, в B чехол на весь кадр.
        # Посадка 3D надёжна, когда чехол в B целиком в кадре и не у края, а в A не у края.
        ga, gb = _fit3d(a_shot), _fit3d(b_shot)
        if gb and (gb[0] > 0.85 or gb[2] > 0.62 or not 0.18 <= gb[1] <= 0.82):
            skip("в B чехол на весь кадр или у края")
            continue
        if ga and not 0.15 <= ga[1] <= 0.85:
            skip("в A чехол у края")
            continue
        # смесь цветов (16.12): модель — цвета плана B; в переходах «A → B» чехол один и тот же — цвет A = цвет B
        cb = v(b_shot).get("color") or C
        if "A" in poses and (v(a_shot).get("color") or C) != cb:
            skip("в A и B разный цвет")
            continue
        if cb != C and not (getattr(ctx, "models", None) or {}).get(cb):
            skip("нет 3D-модели цвета B")
            continue
        changed = v(a_shot).get("world") != v(b_shot).get("world")
        if kind == "t_push_through" and not changed:
            skip("тот же мир")
            continue                                       # «влёт в фактуру» — только на смене мира
        # поворот / переворот через ребро — и между мирами (студия ↔ улица): владелец 04.12 — «уличные кадры с 3D-
        # переходом на чехол»; чехол закрыт с обеих сторон, попадание в позу B проверяет 3d_landing
        cut = clips[k]["from"]
        if kind == "t_push_through":
            start = cut - int(round(0.6 * Df))             # кожа закрывает кадр ровно на склейке
        elif kind == "t_drop_in":
            start = cut - FADE3D                           # A уходит, чехол падает в позу B
        else:
            start = cut - Df // 2                          # симметрично вокруг склейки
        land = start + Df
        if start - clips[k - 1]["from"] < int(0.35 * fps) or \
                clips[k]["from"] + clips[k]["durationInFrames"] - land < int(0.35 * fps):
            skip("план короче перехода")
            continue
        score = 1.0 + (2.0 if gb and 0.2 <= gb[2] <= 0.5 else 0.0)   # чехол B среднего размера — посадка точнее
        if changed:
            score += 1.5                                   # 3D-переход оправдан сменой места (студия ↔ улица ↔ перчатки)
        if kind == "t_flip_profile" and (clip_roles[k] == "profile" or clip_roles[k - 1] == "profile"):
            score += 5                                     # переворот на ребро — рядом с планом торца / Ultra-slim
        if kind == "t_spin_match" and clip_roles[k] != clip_roles[k - 1]:
            score += 2                                     # смена ракурса
        if kind == "t_drop_in" and v(b_shot).get("world") == "studio_paper":
            score += 5                                     # вход в студийный план
        cands.append((score + ctx.rng.random(), k, cut, start, land, cb))
    if not cands:
        return None
    _, k, cut, start, land, cb = max(cands)
    if cb != C:
        model, C = ctx.models[cb], cb
    # склейку закрывает 3D; после «влёта в фактуру» план B выходит из наезда
    orig_tin = dict(clips[k].get("transitionIn") or {"type": "punch", "frames": 4})
    orig_tout = clips[k - 1].get("transitionOut")
    clips[k]["transitionIn"] = {"type": "zoom", "frames": 6} if kind == "t_push_through" else {"type": "cut", "frames": 0}
    clips[k - 1].pop("transitionOut", None)
    # текст: текст A уходит со стартом перехода, текст B появляется, когда чехол приземлился
    restore = [(i, sc["from"], sc["durationInFrames"]) for i, sc in enumerate(screens)]
    for sc in screens:
        end = sc["from"] + sc["durationInFrames"]
        if sc["from"] < start + FADE3D < end <= cut + 1:
            sc["durationInFrames"] = start + FADE3D - sc["from"]
        elif cut - 1 <= sc["from"] < land - FADE3D:
            sc["durationInFrames"] = end - (land - FADE3D)
            sc["from"] = land - FADE3D
    pal = brand()["palette"]
    return {"type": TRANS3D[kind]["layer"], "scene": kind, "model": model, "tune": ctx.tunes.get(C),
            "from": start, "durationInFrames": land - start, "fade": FADE3D, "clipA": k - 1, "clipB": k, "poses": poses,
            "color": C, "ink": pal.get("ink", "#1d1d1b"), "restoreScreens": restore,
            "restoreClip": orig_tin, "restoreClipOut": orig_tout}


# ------------------------------------------------------------------ проверки fix-03 по плану монтажа
ALLOWED = {"inside": {"inside"}, "close": {"close"}, "profile": {"profile"}, "palm": {"palm", "studio_closed"},
           "studio_closed": {"studio_closed", "palm", "profile"}, "street": {"street"},
           "second_color": {"second_color"}, "both": {"both_colors"}, "macro": {"macro"}, "hero3d": {"hero"}}


def plan_qc(plan: Plan, ib: float) -> dict:
    fps = plan.props["fps"]
    with_loop = [x for x in plan.shots if x["role"] != "card"]
    shots = [x for x in with_loop if x["role"] != "loop"]
    total = sum(x["dur"] or 0 for x in with_loop) or 1
    worlds = [x["world"] for x in shots]
    main = max(set(worlds), key=worlds.count)
    share = sum(x["dur"] or 0 for x in with_loop if x["world"] == main) / total
    changes = lambda key: sum(1 for a, b in zip(shots, shots[1:]) if a[key] != b[key])
    hands_seq = [x["hands"] for x in shots if x["hands"] in ("bare", "gloves")]
    color_changes = [(a, b) for a, b in zip(shots, shots[1:]) if a["color"] != b["color"]]
    # текст = план: «второй» текст стоит только на своём типе плана, и живёт не дольше плана + 1 доля
    text_ok = True
    clips = plan.props["clips"]
    for sc in plan.props["screens"][1:]:
        if sc.get("role") == "loop":
            continue                                       # луп = первый план, на нём хук
        if sc.get("action") not in ALLOWED.get(sc.get("role"), set()):
            text_ok = False
        end = sc["from"] + sc["durationInFrames"]
        cuts_inside = [c["from"] for c in clips if sc["from"] < c["from"] < end - round(ib * fps) and not c.get("cont")]
        if cuts_inside:
            text_ok = False
    cuts = [c["from"] + (c.get("transitionIn", {}).get("frames", 0) if c.get("transitionIn", {}).get("type") == "zoom" else 0)
            for c in clips[1:]]
    t, inside_early = 0.0, False
    for x in shots:
        if t < 3.0 and x["inside"]:
            inside_early = True
        t += x["dur"] or 0
    return {
        "world": main, "world_share": round(share, 2), "world_changes": changes("world"),
        # «студия → жизнь» задуман с одной сменой мира (студия, потом улица): доля главного мира ≥ 60 %
        "world_consistency": share >= (0.6 if "to_life" in plan.template else 0.75) and changes("world") <= 1,
        "hands_consistency": sum(1 for a, b in zip(hands_seq, hands_seq[1:]) if a != b) <= 1,
        "color_consistency": len(color_changes) <= 1 and all(b["both"] or b["role"] == "second_color" or a["both"]
                                                             for a, b in color_changes),
        "text_shot_match": text_ok,
        "inside_early": inside_early,
        "first_cut_s": round(cuts[0] / fps, 2) if cuts else None,
        "max_shot_s": round(max((x["dur"] or 0) for x in shots), 2),
        "price_on_screen": plan.props.get("endFrame") is not None,
        "3d_share": getattr(plan, "three", {}).get("share", 0),
        "3d_share_ok": getattr(plan, "three", {}).get("share", 0) <= 0.3 + 1e-6,
        "3d_not_first": not (shots and shots[0].get("three")),
        "3d_transitions_ok": getattr(plan, "three", {}).get("transitions", 0) <= (1 if plan.purpose == "organic" else 2),
    }
