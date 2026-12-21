"""Рождественские тексты 15–28.12.2026 (docs/xmas-2026.md): режим locked_text.

Тексты на экране, CTA и подпись TikTok берутся из holiday/xmas_2026.json (раздел 5 задания, без перефразирования).
Этот модуль только раскладывает их по битам, выбирает кадры (что есть в индексе), подставляет [PROMO]/[CUTOFF],
пишет подпись Instagram, закреплённый комментарий и хэштеги. Звук — только clean (без музыки).

Переключатели владельца — `_autoedit_state/calendar.json` на Диске (код их только читает):
  promo.first20.active — промо FIRST20; xmas_cutoff — дата отсечки доставки до Рождества («2026-12-NN» или null).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "holiday" / "xmas_2026.json"
SEASON = "xmas_2026"

DEFAULT_CALENDAR = {
    "seasons": [
        {"id": "xmas_2026", "from": "2026-12-15", "to": "2026-12-28", "tz": "Europe/Tallinn",
         "mode": "locked_text", "plan": "holiday/xmas_2026.json",
         "phases": [{"id": "gift", "from": "2026-12-15", "to": "2026-12-20"},
                    {"id": "final_days", "from": "2026-12-21", "to": "2026-12-23"},
                    {"id": "christmas", "from": "2026-12-24", "to": "2026-12-25"},
                    {"id": "new_year", "from": "2026-12-26", "to": "2026-12-28"}]}],
    "xmas_cutoff": None,
    "promo": {"first20": {"active": True, "code": "FIRST20", "auto_applied": True,
                          "price_now": "€19", "price_regular": "€29", "limit": 20}},
}

# тип плана → тип сценария (agents/beats.TYPES) для проверок монтажа
TYPE_MAP = {"gift": "gift_behind", "unboxing": "gift_behind", "behind": "gift_behind", "gift_tag": "gift_behind",
            "premium": "premium_product", "price": "premium_product", "greater": "premium_product",
            "statement": "premium_product", "asmr": "premium_product",
            "problem_solution": "problem_solution", "objection": "problem_solution", "comment_bait": "problem_solution"}

HASHTAG_POOLS = {
    "gift": ["#giftforhim", "#christmasgift", "#giftideasforhim", "#secretsanta", "#stockingstuffer",
             "#mensaccessories", "#edc"],
    "christmas": ["#christmas", "#merrychristmas", "#giftforhim", "#smallbusiness", "#mensaccessories"],
    "new_year": ["#newyear", "#newyearseve", "#treatyourself", "#edc", "#mensaccessories", "#everydaycarry"],
}
HASHTAG_POOLS["final_days"] = HASHTAG_POOLS["gift"]

PINNED_EARLY = "Ships free across the EU 🇪🇺 Comes in a Plaire box."
PINNED_PROMO = " €19 for the first 20, no code needed."
PINNED_LATE = "Holds 2, eco-leather, hidden magnetic closure. Free EU shipping → plaire.eu"
IG_LAST = "Free shipping across the EU · plaire.eu"
# строка фактов Instagram (сценарист пишет из подписи TikTok — только факты раздела 3.1)
IG_FACTS = ["Eco-leather condom case · holds 2 · hidden magnetic closure.",
            "Ultra-slim eco-leather condom case. Looks like a mini wallet.",
            "Eco-leather condom case with room for two. Arrives in a Plaire box.",
            "Holds 2, ultra-slim, hidden magnetic closure. Eco-leather condom case."]

# два визуальных пакета дня: отличаются в 3 полях (text_anim, pace, cut_style) — раздел 4.2 п. 3
PACKS = [{"layout": "L1", "text_anim": "reveal", "pace": "slow", "cut_style": "zoom_blur"},
         {"layout": "L1", "text_anim": "words", "pace": "medium", "cut_style": "zoom_spin"}]
WORLDS = {"cognac": ["studio_paper", "gloves"], "black": ["studio_paper", "gloves"]}


# ---------------------------------------------------------------- план и переключатели
def load_plan() -> dict:
    return json.loads(PLAN_PATH.read_text(encoding="utf-8"))


def season_of(calendar: dict | None) -> dict | None:
    for s in (calendar or DEFAULT_CALENDAR).get("seasons", []):
        if s.get("id") == SEASON:
            return s
    return None


def clipped(calendar: dict | None, last_day: str | None) -> dict:
    """Владелец 21.12: «Можешь уже убрать праздничные ролики» — сезон кончается раньше (config.holiday
    .xmas_2026_last_day): копия календаря с укороченным сезоном. calendar.json на Диске не меняем — промо и отсечка
    в нём переключает только владелец."""
    cal = json.loads(json.dumps(calendar or DEFAULT_CALENDAR))
    if last_day:
        for s in cal.get("seasons", []):
            if s.get("id") == SEASON and str(s.get("to", "")) > str(last_day):
                s["to"] = str(last_day)
    return cal


def phase_for(day: dt.date, calendar: dict | None = None) -> str | None:
    """Фаза сезона на дату публикации (по Таллину) или None — праздничные тексты не используются."""
    s = season_of(calendar)
    if not s or not s.get("from") <= day.isoformat() <= s.get("to"):
        return None
    for ph in s.get("phases", []):
        if ph["from"] <= day.isoformat() <= ph["to"]:
            return ph["id"]
    return None


def promo_on(calendar: dict | None, shopify: dict | None = None) -> bool:
    """Промо FIRST20 (раздел 2.3): ручной флаг владельца главнее; ответ магазина может только выключить."""
    p = ((calendar or DEFAULT_CALENDAR).get("promo") or {}).get("first20") or {}
    if not p.get("active"):
        return False
    if shopify is not None and shopify.get("checked"):
        return bool(shopify.get("active"))
    return True


def cutoff_of(calendar: dict | None) -> dt.date | None:
    c = (calendar or DEFAULT_CALENDAR).get("xmas_cutoff")
    try:
        return dt.date.fromisoformat(c) if c else None
    except ValueError:
        return None


def shopify_first20(domain: str | None, token: str | None) -> dict:
    """Только чтение: codeDiscountNodeByCode(FIRST20). Нет токена или ошибка → {"checked": False}."""
    if not (domain and token):
        return {"checked": False, "why": "нет SHOPIFY_ADMIN_TOKEN / домена"}
    import urllib.request
    q = ('{ codeDiscountNodeByCode(code: "FIRST20") { codeDiscount { ... on DiscountCodeBasic { status '
         'asyncUsageCount usageLimit } } } }')
    req = urllib.request.Request(f"https://{domain}/admin/api/2025-10/graphql.json",
                                 data=json.dumps({"query": q}).encode(),
                                 headers={"Content-Type": "application/json", "X-Shopify-Access-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode())
        node = ((data.get("data") or {}).get("codeDiscountNodeByCode") or {}).get("codeDiscount")
        if not node:
            return {"checked": True, "active": False, "why": "скидки FIRST20 нет"}
        used, limit = node.get("asyncUsageCount") or 0, node.get("usageLimit") or 20
        active = node.get("status") == "ACTIVE" and used < min(limit, 20)
        return {"checked": True, "active": active,
                "why": f"status {node.get('status')}, использовано {used} из {min(limit, 20)}"}
    except Exception as e:                                    # noqa: BLE001 — магазин не ответил → флаг владельца
        return {"checked": False, "why": f"магазин не ответил: {type(e).__name__}"}


# ---------------------------------------------------------------- тексты дня
def _item(it: dict, promo: bool, cutoff: dt.date | None, day: dt.date) -> str | None:
    """Строка плана после замен: None — строку пропустить."""
    if it.get("tag") == "PROMO" and not promo:
        return it.get("promo_off")
    if it.get("tag") == "CUTOFF":
        if not cutoff or day > cutoff:
            return None
        if day == cutoff:                                     # в сам день отсечки (бриф 2.2, обновление 15.12)
            return "Order today for Christmas"
        return it["text"].replace("Dec NN", f"Dec {cutoff.day}")
    return it["text"]


def resolve(video: dict, day: dt.date, promo: bool, cutoff: dt.date | None) -> dict:
    """Готовые тексты ролика: хук, экраны, CTA, подпись TikTok (без хэштегов) и флаги промо / отсечки."""
    hook = _item(video["hook"], promo, cutoff, day)
    screens = [x for x in (_item(s, promo, cutoff, day) for s in video["on_screen"]) if x]
    cta = [x for x in (_item(c, promo, cutoff, day) for c in video["cta"]) if x]
    cap = video["caption_tiktok"]
    tt = _item(cap, promo, cutoff, day) if cap.get("tag") else cap["text"]
    if promo and cap.get("promo_suffix"):
        tt += cap["promo_suffix"]
    if cap.get("cutoff_suffix") and cutoff and day <= cutoff:
        tt += cap["cutoff_suffix"].replace("Dec NN", f"Dec {cutoff.day}")
    tags = [video["hook"]] + video["on_screen"] + video["cta"] + [cap]
    used_promo = promo and any(t.get("tag") == "PROMO" or t.get("promo_suffix") for t in tags)
    used_cutoff = any(t.get("tag") == "CUTOFF" for t in video["on_screen"] + video["cta"]) and \
        bool(cutoff and day <= cutoff)
    return {"hook": hook, "screens": screens, "cta": cta, "tiktok": tt,
            "promo": "FIRST20" if used_promo else None, "cutoff_used": used_cutoff}


def day_plan(day: dt.date, plan: dict | None = None) -> dict | None:
    for d in (plan or load_plan())["days"]:
        if d["date"] == day.isoformat():
            return d
    return None


# ---------------------------------------------------------------- проверка фактов (раздел 3.1)
FORBIDDEN = [r"\bst[id]s?\b", r"\bprotect", r"\bsafe sex", r"\bdisease", r"\bmedical", r"\bhealth",
             r"limited stock", r"selling out", r"sold out", r"\bhandmade\b", r"hand-made", r"made in\b",
             r"gift box", r"packing orders", r"order #", r"\breviews?\b", r"\brated\b", r"best-?sell",
             r"\bonly \d+ left", r"spots? left", r"\bhurry\b", r"last chance", r"\bdelivery\b",
             r"\barrives? by\b", r"\bget it by\b", r"in time for christmas", r"before christmas", r"by christmas"]
PROMO_ONLY = [r"€19\b", r"first 20", r"no code needed", r"under €20"]


def fact_errors(text: str, promo: bool, cutoff: dt.date | None) -> list[str]:
    """Только факты 3.1: цены, числа, запрещённые слова, «leather» только с «eco»."""
    low = text.lower()
    errs = []
    for rx in FORBIDDEN:
        if re.search(rx, low):
            errs.append(f"запрещено: «{re.search(rx, low).group(0)}»")
    if not promo:
        for rx in PROMO_ONLY:
            if re.search(rx, low):
                errs.append(f"промо выключено, а в тексте «{re.search(rx, low).group(0)}»")
    for m in re.finditer(r"order by dec (\d+)", low):
        if not cutoff or int(m.group(1)) != cutoff.day:
            errs.append(f"«{m.group(0)}» без даты отсечки владельца")
    low_wo_cut = re.sub(r"order by dec \d+ for christmas|#\w+", "", low)
    if "christmas" in low_wo_cut and re.search(r"\b(order by|ships? by|arrives? by|in time|before)\b", low_wo_cut):
        errs.append("«Christmas» рядом со сроками доставки")
    for m in re.finditer(r"(?<![a-z-])leather", low):
        if low[max(0, m.start() - 4):m.start()] not in ("eco-", "eco "):
            errs.append("«leather» без «eco-»")
            break
    prices = {"29"} | ({"19", "20"} if promo else {"30"})
    for m in re.finditer(r"€\s?(\d+)", low):
        if m.group(1) not in prices:
            errs.append(f"цена €{m.group(1)} не из фактов")
    ok_nums = {"2", "19", "20", "29", "30", "2027", "01", "02", "03"} | ({str(cutoff.day)} if cutoff else set())
    for m in re.finditer(r"(?<![#\w€])(\d+)(?![\w])", low):
        if m.group(1) not in ok_nums:
            errs.append(f"число {m.group(1)} не из фактов")
    if "%" in text:
        errs.append("проценты не используем")
    return errs


# ---------------------------------------------------------------- подписи
def hashtags(phase: str, seed: int, recent_sets: list[frozenset]) -> str:
    """Ровно 3 хэштега: #plaire #condomcase + 1 из пула фазы; набор не повторяет последние 10 роликов."""
    import itertools
    pool = HASHTAG_POOLS[phase]
    rot = lambda xs: xs[(seed * 7) % len(xs):] + xs[:(seed * 7) % len(xs)]      # noqa: E731
    combos = rot(list(itertools.combinations(pool, 1)))
    recent = set(recent_sets[-10:])
    for c in combos:
        if frozenset(("#plaire", "#condomcase") + c) not in recent:
            return " ".join(("#plaire", "#condomcase") + c)
    return " ".join(("#plaire", "#condomcase") + combos[0])


def instagram(tt: str, tags: str, seed: int) -> str:
    """Подпись Instagram = та же короткая строка, что в TikTok: одна строка + plaire.eu + 3 хэштега."""
    from qc.text_check import short_caption
    body = tt.strip()
    return short_caption(body[:1].upper() + body[1:] + " " + tags)


def pinned(day: dt.date, promo: bool) -> str:
    if day.day <= 23:
        return PINNED_EARLY + (PINNED_PROMO if promo else "")
    return PINNED_LATE


# ---------------------------------------------------------------- биты и кадры
def _need_prefs(text: str) -> list[str]:
    t = text.lower()
    if any(k in t for k in ("holds 2", "room for two", "condoms go here", "fits two")):
        return ["open_inside", "open_action", "hero_closed"]
    if "magnetic" in t or "click" in t:
        return ["close_click", "open_action", "hero_closed"]
    if t in ("a condom case", "or this") or "case instead" in t:
        return ["open_action", "open_inside", "hero_closed"]
    return ["hero_closed"]


ROLE_OF = {"open_inside": "open_inside", "close_click": "close_click", "open_action": "slow_open"}


def _durations(texts: list[tuple[str, str]], unit: float, cap_s: float = 4.0) -> list[int]:
    """Доли каждого бита: время чтения (agents/beats.reading_s), хук ≥ 1.8 с, последний CTA ≥ 1.6 с;
    всего — целое число тактов (по 4 доли) и не короче 6 с. Добавочные доли — по кругу с начала, но бит не длиннее
    cap_s (самый длинный годный план мира — иначе кадра под бит нет)."""
    from agents.beats import reading_s
    secs = []
    for kind, txt in texts:
        base = {"hook": 1.8, "screen": 1.5, "cta": 1.4}[kind]
        secs.append(max(reading_s(txt) + 0.2, base))
    secs[-1] = max(secs[-1], 1.6 + 0.3)
    while sum(secs) < 6.4:                                    # короткий ролик — дольше держим каждую надпись
        secs = [s * 1.1 for s in secs]
    cap = max(2, int(cap_s / unit))
    units = [min(cap, max(2, math.ceil(s / unit))) for s in secs]
    k = 0
    while sum(units) % 4 or sum(units) * unit < 6.0:
        order = sorted(range(len(units)), key=lambda j: units[j])
        j = next((x for x in order if units[x] < cap), order[0])
        units[j] += 1
        k += 1
        if k > 40:
            break
    # длинный ролик (7 надписей при медленной доле): лишние доли снимаем, начиная с самого «запасного» бита,
    # но не ниже времени чтения; если до кратного такту не ужать — оставляем некратное (длина важнее сетки)
    need = [max(2, math.ceil((reading_s(t) + 1e-6) / unit)) for _, t in texts]
    while sum(units) * unit > 14.9:
        j = max(range(len(units)), key=lambda x: units[x] - need[x])
        if units[j] <= need[j]:
            break
        units[j] -= 1
    trimmed = list(units)
    while sum(trimmed) % 4:
        j = max(range(len(trimmed)), key=lambda x: trimmed[x] - need[x])
        if trimmed[j] <= need[j]:
            break
        trimmed[j] -= 1
    if sum(trimmed) % 4 == 0 and sum(trimmed) * unit >= 6.0:
        units = trimmed
    return units


def _usable(shots, colour, world, need, min_dur):
    from planner.daily_format import _usable as du
    if shots is None:
        return 1
    if world is None:                                         # смесь (MIX): любой мир, оба цвета
        from agents.beats import NEEDS
        from agents.caster import case_big
        return len({s["file"]["id"] for s in shots if s["shot"]["vision"].get("color") in ("black", "cognac")
                    and s["shot"]["vision"].get("focus_ok") is not False and s["shot"]["dur"] >= min_dur
                    and NEEDS[need](s) and case_big(s)})
    return du(shots, colour, world, need, min_dur)


# владелец 16.12: «можешь мешать видео с чехлами разного цвета, уличные и студийные видео тоже» — праздничный
# ролик берёт планы всех миров и обоих цветов (хук — цвет ролика); False — один мир и один цвет, как раньше
MIX = True


def _relax(beats: list[dict], shots, colour: str, world: str, unit: float) -> None:
    """Кадров мало: пробный подбор (caster) — не сходится, значит по одному биту ослабляем «какой нужен кадр»
    (сначала средние биты, потом CTA, хук последним) до «любой план этого мира»."""
    import random
    import types
    from agents import caster
    ctx = types.SimpleNamespace(rng=random.Random(0), recent_shots=set(), avoid_first=set(), avoid_segments={})
    probe = {"beats": beats, "world": world, "reuse_shots": True, "mix": world is None}
    order = list(range(1, len(beats) - 1))[::-1] + [len(beats) - 1, 0]
    for j in [None] + order:
        if j is not None:
            if beats[j]["shot_need"].get("need") == "any" or beats[j]["shot_need"].get("color"):
                continue
            beats[j]["shot_need"]["need"] = "any"
            if beats[j]["role"] in ("open_inside", "close_click", "slow_open"):
                beats[j]["role"] = "a_fact_single"
        if caster.cast(probe, shots, ctx, unit, [colour])["ok"]:
            return


def _trans3d(day: dt.date, video: dict) -> str:
    """3D-переход праздничного ролика: пять фирменных по кругу — по дню и слоту (у двух роликов дня разные)."""
    from planner.worlds import DAILY3D
    return DAILY3D[(day.toordinal() * 2 + (1 if str(video.get("id", "")).endswith("b") else 0)) % len(DAILY3D)]


def build_script(day: dt.date, video: dict, phase: str, colour: str, world: str, pack: dict, shots,
                 promo: bool, cutoff: dt.date | None, tags: str, seed: int, k: int, unit: float | None = None) -> dict:
    from agents.beats import PACES
    txt = resolve(video, day, promo, cutoff)
    if MIX:
        world = None
    pace = "slow" if "slow" in (video.get("shots") or "") else pack["pace"]
    unit = unit or 60.0 / PACES[pace]
    items = [("hook", txt["hook"])] + [("screen", s) for s in txt["screens"]] + [("cta", c) for c in txt["cta"]]
    cap_s = 4.0
    if shots is not None:                                     # самый длинный годный план этого цвета и мира
        from agents.caster import EDGE, case_big
        ds = [x["shot"]["dur"] - 2 * EDGE - 0.1 for x in shots
              if (x["shot"]["vision"].get("color") == colour or (world is None and x["shot"]["vision"].get("color") in ("black", "cognac")))
              and (world is None or x["shot"]["vision"].get("world") == world)
              and x["shot"]["vision"].get("focus_ok") is not False and case_big(x)]
        cap_s = min(4.0, max(ds)) if ds else 2.4
    units = _durations(items, unit, cap_s)
    # длинная строка плана не влезает в 2 строки L1 (92 px) — весь ролик в L3 (тот же шрифт, 70 px), текст не меняем
    from agents.beats import screen_lines
    lay = next((x for x in ("L1", "L3") if all(screen_lines(t, x) <= 2 for _, t in items)), "L3")
    pack = {**pack, "layout": lay}
    beats, start = [], 1
    for n, ((kind, text), u) in enumerate(zip(items, units), 1):
        dur = u * unit
        sn: dict = {}
        if kind == "screen" and text in ("Cognac", "Black"):
            sn["color"] = text.lower()
        col = sn.get("color", colour)
        # владелец 17.12: хук — реальный кадр без 3D. Открытие рукой первым не ставим: тест x16a 17.12 — все 5 планов
        # с открытием отброшены подбором кадров («чехла не видно»), на каждую попытку уходил новый трек, ролик вышел с
        # тем же закрытым чехлом. Пока нет крупного открытия (список съёмок №5) — обычный показ, открытие — запасной
        prefs = ["hero_closed", "open_action"] if kind in ("hook", "cta") \
            else _need_prefs(text)
        # владелец 19.12: «используй больше уличных кадров, а то пока очень много студийных». В смеси миров (MIX)
        # обычный бит после хука ждал «закрытый чехол без движения» — уличные дубли (чехол в руке, открывают) в
        # подбор не попадали вовсе, ролик собирался из 3 студийных дублей по два раза. Теперь — любой план, где
        # чехол крупно (case_big), чехол в каждом плане проверяет visible.refine; надпись с действием — как была
        if world is None and kind != "hook" and prefs[0] == "hero_closed":
            prefs = ["any"]
        need = next((x for x in prefs if _usable(shots, col, world, x, dur + 0.4)), "any")
        sn["need"] = need
        if kind == "hook":
            sn["alt"] = [x for x in prefs if x != need and _usable(shots, col, world, x, dur + 0.4)] or ["any"]
        if world is None and "color" not in sn and n > 1:
            sn["mix_colors"] = True                            # хук — цвет ролика, дальше — оба цвета
        role = "a_introducing_open" if kind == "hook" else "cta" if kind == "cta" else ROLE_OF.get(need, "a_fact_single")
        b = {"n": n, "beats": [start, start + u - 1], "role": role, "shot_need": sn, "on_screen": text}
        if n == 1:
            b["layout"] = pack["layout"]
        beats.append(b)
        start += u
    if shots is not None:
        _relax(beats, shots, colour, world, unit)
    # владелец 16.12: «добавь 3D-анимации» — кроме 3D-перехода, один средний бит идёт 3D-планом (линия света по
    # чехлу или hero reveal с отъездом от макро); текст бита тот же, под 3D — реальный план (нет модели — виден он)
    # бит, чья надпись требует открытого чехла или действия («Condom case, holds 2», «Room for two», «Hidden magnetic
    # closure», «A condom case»), 3D-битом не делаем: 3D-бит ждёт закрытый чехол, и надпись легла бы не на свой кадр
    # (ролик 20.12 x20a: «Condom case, holds 2» на закрытом чехле — визуальная проверка ❌ text_matches_shot)
    mids = [b for b in beats[1:] if b["role"] != "cta" and not (b.get("shot_need") or {}).get("color")
            and b["role"] not in ("open_inside", "close_click", "slow_open")
            and _need_prefs(b["on_screen"])[0] == "hero_closed"
            and not any(w in b["on_screen"] for w in ("€", "FIRST20", "code", "Order", "ship"))]
    if mids:
        b3 = max(mids, key=lambda b: b["beats"][1] - b["beats"][0])
        d3 = (b3["beats"][1] - b3["beats"][0] + 1) * unit
        role3 = "a_hero_show_3d" if d3 >= 2.5 else "a_detail_light_line" if d3 >= 1.5 else None
        if role3 and (shots is None or _usable(shots, colour, world, "hero_closed", d3 + 0.4)):
            b3["role"] = role3
            b3["shot_need"] = {**b3["shot_need"], "need": "hero_closed", "color": colour}
    colours_name = {"cognac": "Cognac", "black": "Black"}
    from qc.text_check import short_caption
    tt = short_caption(f"{txt['tiktok']} {tags}")
    hook_lines = txt["hook"].split(" / ")
    tag = {"studio_paper": "studio", "gloves": "gloves", None: "mix"}.get(world, world)
    return {
        "id": f"{day.isoformat()}_{video['id']}_{tag}_{colour}" + ("_spare" if k else ""),
        "type": TYPE_MAP.get(video["type"], "premium_product"), "purpose": "organic", "series": None,
        "brief_id": f"{SEASON}_{video['id']}", "world": world, "color": colour, "mix": world is None,
        "allow_3d_beats": True,
        "locked_text": True, "reuse_shots": True, "season": SEASON, "phase": phase, "plan_id": video["id"], "slot": video["slot"],
        "xmas_type": video["type"], "promote_ok": bool(video["promote_ok"]), "organic_only": video["organic_only"],
        "promo": "FIRST20" if (txt["promo"] or PINNED_PROMO in pinned(day, promo)) else None, "cutoff_used": txt["cutoff_used"], "shot_hint": video.get("shots") or "",
        "structure": " → ".join(b["role"] for b in beats),
        "angle": f"Праздничный план {video['id']} ({phase}), текст согласован владельцем — не менять.",
        "hook": {"text": hook_lines, "mechanic": "question" if txt["hook"].endswith("?") else "bold_claim"},
        "beats": beats,
        # владелец 14.12: «добавь музыку» — версия с музыкой (рекомендуемая) + clean (SFX и живой звук исходника)
        "audio": {"mode": "music"}, "clean_source_audio": True,
        "_xmas": {"day": day.isoformat(), "video": video, "phase": phase, "colour": colour, "world": world,
                  "pack": pack, "promo": promo, "cutoff": cutoff.isoformat() if cutoff else None, "tags": tags,
                  "seed": seed, "k": k},
        "visual_pack": {"layout": pack["layout"], "text_anim": pack["text_anim"], "pace": pace,
                        # владелец 16.12: «не было 3D-анимации, добавь» — фирменные 3D-переходы по кругу (как в
                        # закреплённом формате); не встал (нет пары закрытых планов) — склейка, причина в отчёт
                        "cut_style": pack["cut_style"], "transition_3d": _trans3d(day, video), "audio_mode": "music",
                        "motion_style": "apple"},
        "facts_used": [],
        "captions": {"structure": "locked", "tiktok": tt, "instagram": instagram(txt["tiktok"], tags, seed),
                     "pinned_comment": pinned(day, promo)},
        "cover": {"cover_text": txt["hook"], "cover_options": [],
                  "cover_eyebrow": f"Condom case · {colours_name[colour]}"},
    }


def recent_tag_sets(history: list[dict] | None) -> list[frozenset]:
    out = []
    for d in history or []:
        for c in d.get("caption_texts", []) or []:
            tags = re.findall(r"#\w+", (c or {}).get("tiktok") or "")
            if tags:
                out.append(frozenset(t.lower() for t in tags))
    return out


def scripts_for(day: dt.date, shots=None, history=None, calendar: dict | None = None,
                shopify: dict | None = None, plan: dict | None = None, one_colour: bool = False) -> list[dict]:
    """Два сценария дня из плана (слоты 12:00 и 19:00), у каждого — запасной (студия, другой пакет).
    one_colour — 1 ролик в день (pick_one): оба сценария дня одного цвета, цвета чередуются по дням."""
    phase = phase_for(day, calendar)
    d = day_plan(day, plan)
    if not phase or not d:
        return []
    from planner.daily_format import last_world_use, pick_world
    promo, cutoff = promo_on(calendar, shopify), cutoff_of(calendar)
    n = day.toordinal()
    last = last_world_use(shots, history) if shots is not None else {}
    recent = recent_tag_sets(history)
    out = []
    for i, video in enumerate(d["videos"]):
        colour = ("cognac", "black")[(n + (0 if one_colour else i)) % 2]
        opts = [(w, "x") for w in WORLDS[colour]
                if shots is None or w == "studio_paper" or _usable(shots, colour, w, "hero_closed", 1.3)
                or _usable(shots, colour, w, "open_action", 1.3)]
        if "Cognac" in [s["text"] for s in video["on_screen"]]:
            opts = [("studio_paper", "x")]                     # оба цвета — только в студии есть оба
        world = pick_world(colour, opts, n + i, last)[0] if shots is not None else "studio_paper"
        tags = hashtags(phase, n * 2 + i, recent)
        recent.append(frozenset(tags.split()))
        pack = PACKS[i % 2]
        sc = build_script(day, video, phase, colour, world, pack, shots, promo, cutoff, tags, n * 2 + i, 0)
        spare = build_script(day, video, phase, colour, "studio_paper", PACKS[(i + 1) % 2], shots, promo, cutoff,
                             tags, n * 2 + i + 1, 1)
        if spare["id"] != sc["id"]:
            sc["fallback"] = spare
        out.append(sc)
    return out


def pick_one(scripts: list[dict], day: dt.date, calendar: dict | None = None) -> list[dict]:
    """Один ролик в день (владелец 15.12): до отсечки включительно — тот, где строка «Order by…/Order today»,
    иначе слот A (12:00)."""
    if len(scripts) <= 1:
        return scripts
    cutoff = cutoff_of(calendar)
    if cutoff and day <= cutoff:
        with_cut = [s for s in scripts if s.get("cutoff_used")]
        if with_cut:
            return with_cut[:1]
    return [min(scripts, key=lambda s: str(s.get("slot") or ""))]


def with_day_alternates(chosen: dict, day_scripts: list[dict]) -> dict:
    """Последняя страховка дня (сквозная проверка 19.12: x23a и его запасной не собрались — дня без ролика быть не
    должно): за выбранным сценарием и его запасным — другие ролики того же дня (праздничный план: x23b…; после
    праздников — сценарий другого цвета daily_format), каждый со своим запасным. Метка day_alt — у «чужого»
    сценария дня: на него переходим, только если свой совсем не собрался."""
    head = dict(chosen)
    tail = head
    while tail.get("fallback"):
        tail["fallback"] = dict(tail["fallback"])
        tail = tail["fallback"]
    for o in day_scripts:
        if o is chosen or o.get("id") == chosen.get("id"):
            continue
        tail["fallback"] = {**o, "day_alt": True}
        tail = tail["fallback"]
        while tail.get("fallback"):
            tail["fallback"] = {**tail["fallback"], "day_alt": True}
            tail = tail["fallback"]
    return head


def check_script(sc: dict, day: dt.date, calendar: dict | None = None) -> list[str]:
    """Сухая проверка одного сценария: тексты = план после замен, факты 3.1, «condom case», promote_ok, звук."""
    promo, cutoff = promo_on(calendar), cutoff_of(calendar)
    d = day_plan(day)
    v = next(x for x in d["videos"] if x["id"] == sc["plan_id"])
    txt = resolve(v, day, promo, cutoff)
    errs = []
    on = [b["on_screen"] for b in sc["beats"]]
    want = [txt["hook"]] + txt["screens"] + txt["cta"]
    if on != want:
        errs.append(f"тексты ≠ план: {on} / {want}")
    # подпись — короткая (владелец 17.12, «Слегка обновим описание»): текст плана + 3 хэштега через short_caption
    # (≤ 150 знаков, лишние придаточные целиком отбрасываются, «link in bio» → plaire.eu) — сверяем с тем же
    from qc.text_check import short_caption
    cap = sc["captions"]["tiktok"]
    tags = " ".join(re.findall(r"#\S+", cap))
    if cap != short_caption(f"{txt['tiktok']} {tags}"):
        errs.append("подпись TikTok ≠ план")
    for t in on + [sc["captions"]["tiktok"], sc["captions"]["instagram"], sc["captions"]["pinned_comment"]]:
        errs += [f"«{t[:40]}»: {e}" for e in fact_errors(t, promo, cutoff)]
    # описание максимально короткое (владелец 21.12): «condom case» может нести хэштег #condomcase
    if not any("condom case" in x.lower() for x in on) and "condom case" not in cap.lower() \
            and "#condomcase" not in cap.lower():
        errs.append("«condom case» нет ни на экране, ни в подписи TikTok")
    if v["organic_only"] and sc["promote_ok"]:
        errs.append("organic_only с promote_ok")
    if not sc.get("clean_source_audio"):
        errs.append("нет clean-версии")
    return errs


def expire_marks(manifest: dict, posted: set, today: dt.date, cutoff: dt.date | None, promo: bool) -> list[str]:
    """Разделы 2.2/2.3: смонтированный, но не опубликованный ролик, у которого срок текста прошёл, —
    `cutoff_expired: true` (строка «Order by…», а сегодня уже после отсечки или отсечку сняли) и
    `promo_expired: true` (промо в тексте, а FIRST20 выключен). Меняет manifest на месте; вернёт plan_id помеченных.
    posted — пути папок «<дата>/<номер>», которые уже вышли хоть на одной площадке."""
    marked = []
    for it in manifest.get("items") or []:
        if not it.get("season"):
            continue
        folder = "/".join(str((it.get("files") or {}).get("caption_tiktok", "")).split("/")[-3:-1])
        if folder in posted:
            continue
        hit = False
        if it.get("cutoff_used") and not it.get("cutoff_expired") and (cutoff is None or today > cutoff):
            it["cutoff_expired"] = True
            hit = True
        if it.get("promo") == "FIRST20" and not promo and not it.get("promo_expired"):
            it["promo_expired"] = True
            hit = True
        if hit:
            marked.append(f"{it.get('plan_id')} ({folder})")
    return marked


def relayout(sc: dict, unit: float, shots) -> dict:
    """Сетка трека известна только при монтаже: доли битов пересчитываются под длину доли трека (тексты те же)."""
    a = sc.get("_xmas")
    if not a:
        return sc
    cut = dt.date.fromisoformat(a["cutoff"]) if a["cutoff"] else None
    new = build_script(dt.date.fromisoformat(a["day"]), a["video"], a["phase"], a["colour"], a["world"], a["pack"],
                       shots, a["promo"], cut, a["tags"], a["seed"], a["k"], unit=unit)
    for key in ("id", "fallback"):
        if key in sc:
            new[key] = sc[key]
    # 3D-переход мог быть заменён монтажёром (первый не сел в план B — другой или склейка): замену не теряем
    if "transition_3d" in (sc.get("visual_pack") or {}):
        new["visual_pack"] = {**(new.get("visual_pack") or {}), "transition_3d": sc["visual_pack"]["transition_3d"]}
    return new
