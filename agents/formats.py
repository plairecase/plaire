"""Свобода формата (задание 17.12 §2.5): каталог форматов, которые монтажёр уже умеет, ротация и выполнимость.

Каталог — `config.json → agents.formats`: у формата мир(ы), тип ролика, каркас битов (роль + допустимые виды
кадра) и сколько долей в ролике. Сценарист выбирает формат сам, но код:
- допускает формат, только если под все его виды кадра есть планы (`agents/caster`, без «нет кадров»);
  нет — строка «для формата X не хватает кадров Y — снять» в отчёт;
- следит за ротацией: формат не больше 2 дней подряд и не больше 3 раз за 7 дней, `studio3d` хотя бы раз в
  неделю, мир меняется хотя бы через день (если под другой мир есть кадры).
Новых вызовов Claude здесь нет.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import random
import re

WORLDS = ("studio_paper", "street_hands", "gloves", "lifestyle_other")
WORLD_RU = {"studio_paper": "студия", "street_hands": "улица, руки", "gloves": "перчатки",
            "lifestyle_other": "жизнь (карман, сумка, вечер)", "mix": "студия → улица"}
WORLD_EN = {"studio_paper": "a light studio table", "street_hands": "outdoors", "gloves": "white gloves on a grey background",
            "lifestyle_other": "a table or a bag", "mix": "a studio table, then outdoors"}
NEED_RU = {"hero_closed": "закрытый чехол крупно (без движения)", "open_inside": "открытый чехол, видно 2 внутри",
           "open_action": "открывают чехол рукой", "close_click": "закрывают на магнит", "hero_turn": "чехол поворачивают",
           "detail_macro": "макро фактуры/строчки", "profile": "ребро, видно, какой тонкий", "in_hand": "чехол в руке",
           "carry": "несут с собой", "street": "улица с руками", "packaging": "упаковка", "unwrap": "распаковка подарка",
           "wallet_before": "«до»: презерватив в кошельке, мятая упаковка", "pocket": "в кармане / сумке", "any": "любой план",
           "insert": "кладут презерватив внутрь", "open_shows_2": "открытый, видно оба",
           "open_proof": "чехол открывается, внутри видно презервативы (по кадрам)"}


def catalogue(cfg: dict) -> dict:
    return {k: v for k, v in ((cfg.get("agents") or {}).get("formats") or {}).items() if not k.startswith("_")}


def worlds_of(fmt: dict) -> list[str]:
    w = fmt.get("worlds") or ["any"]
    return list(WORLDS) if "any" in w else list(w)


# ------------------------------------------------------------ история
def day_formats(day: dict) -> list[str]:
    """Форматы роликов дня из used.json: поле formats (с 18.12); раньше — по шаблонам и сценариям."""
    if day.get("formats"):
        return list(day["formats"])
    out = []
    for t in day.get("templates") or []:
        out.append({"p_gloves_pov": "gloves_story", "p_street_pov": "street_pov", "p_life_pov": "life_pov",
                    "p_studio_pov": "studio_pov", "p_studio_to_life": "studio_to_life"}.get(t, "studio3d"))
    d = day.get("date") or ""
    if "2026-12-15" <= d <= "2026-12-28":
        return ["xmas"]
    return out or ["studio3d"]


def history(days: list[dict], today: dt.date, n: int = 7) -> list[tuple[str, list[str], list[str]]]:
    """[(дата, форматы, миры)] за n дней до today (старые → новые), по одному дню на дату (последний запуск)."""
    by: dict[str, dict] = {}
    for d in days or []:
        if d.get("date") and d["date"] < today.isoformat():
            prev = by.get(d["date"])
            by[d["date"]] = {"formats": (prev or {}).get("formats", []) + day_formats(d),
                             "worlds": (prev or {}).get("worlds", []) + list(d.get("worlds") or [])}
    keys = sorted(by)[-n:]
    return [(k, by[k]["formats"], by[k]["worlds"]) for k in keys]


def last_color(days: list[dict], shots: list[dict], today: dt.date) -> str | None:
    """Цвет последнего ролика до today (не старше 2 дней) — цвет его хука; None — не знаем. Сначала по id сценария
    (…_black:hook): номера планов меняются, когда дубль перерезают, и 22.12 «вчера» читалось как коньячный."""
    col = {s["shot"]["id"]: (s["shot"].get("vision") or {}).get("color") for s in shots}
    past = [d for d in days or [] if d.get("date") and d["date"] < today.isoformat()]
    for _, _, d in sorted(((d["date"], i, d) for i, d in enumerate(past)), key=lambda x: x[:2], reverse=True):
        if (today - dt.date.fromisoformat(d["date"])).days > 2:
            return None
        for h in d.get("hooks") or []:
            m = re.search(r"_(cognac|black)(?::|$)", str(h or ""))
            if m:
                return m[1]
        for i in d.get("shots") or []:
            c = col.get(str(i).split("#loop")[0])
            if c in ("cognac", "black"):
                return c
    return None


def rotation(cfg: dict, hist: list, today: dt.date) -> dict:
    """→ {"blocked": {формат: причина}, "need_studio3d": bool, "avoid_world": мир | None}."""
    rc = (cfg.get("agents") or {}).get("rotation") or {}
    max_row, max_week = int(rc.get("max_days_in_row", 2)), int(rc.get("max_per_7_days", 3))
    week = [h for h in hist if (today - dt.date.fromisoformat(h[0])).days <= 7]
    blocked = {}
    for f in catalogue(cfg):
        n7 = sum(h[1].count(f) for h in week)
        if n7 >= max_week:
            blocked[f] = f"{n7} раз(а) за 7 дней (максимум {max_week})"
            continue
        tail = [h for h in hist if (today - dt.date.fromisoformat(h[0])).days <= max_row]
        if len(tail) >= max_row and all(f in h[1] for h in tail[-max_row:]):
            blocked[f] = f"{max_row} дня подряд"
    need3d = not any("studio3d" in h[1] for h in week if (today - dt.date.fromisoformat(h[0])).days
                     <= int(rc.get("studio3d_every_days", 6)))
    if need3d:
        blocked.pop("studio3d", None)
    last2 = [h[2][-1] for h in hist[-2:] if h[2]]
    avoid_world = last2[-1] if len(last2) == 2 and last2[0] == last2[1] else None
    return {"blocked": blocked, "need_studio3d": need3d, "avoid_world": avoid_world}


# ------------------------------------------------------------ выполнимость
def probe_script(fmt_id: str, fmt: dict, colour: str, world: str, units: int = 4) -> dict:
    """Сценарий-зонд по каркасу формата (по 4 доли на бит) — проверить, есть ли планы."""
    beats, k = [], 1
    for i, (role, needs) in enumerate(fmt["skeleton"]):
        b = {"n": i + 1, "beats": [k, k + units - 1], "role": role}
        if needs:
            b["shot_need"] = {"need": needs[0], "alt": list(needs[1:])}
        if role in ("loop", "a_hard_stop_loop"):
            b["match_to"] = 1
        beats.append(b)
        k += units
    return {"id": f"probe_{fmt_id}", "color": colour, "world": None if world == "mix" else world,
            "mix": world == "mix", "beats": beats}


def feasible(shots: list[dict], fmt_id: str, fmt: dict, colour: str, world: str, unit: float = 0.5) -> tuple[bool, str]:
    """Есть ли планы под каждый бит каркаса (подбор кадров `caster`, как в монтаже)."""
    from agents import caster
    from planner.templates import Ctx
    sc = probe_script(fmt_id, fmt, colour, world)
    ctx = Ctx(shots=shots, texts=[], rng=random.Random(0), fps=30, dissolve=0)
    if any(s["shot"].get("inside") for s in shots):
        # Блок 1: утром хук — открытие с «внутри видно» (planner/proof); нет такого плана в цвете — цвет не годен
        from planner import proof
        ctx.gates = {"relaxed": False}
        sc, why = proof.reshape(sc, unit, shots, lambda b: 1)
        if why:
            return False, "бит доказательства: " + why
    try:
        r = caster.cast(sc, shots, ctx, unit, [colour])
    except Exception as e:                               # noqa: BLE001 — подбор не должен ронять вечерний запуск
        return False, f"подбор кадров: {e}"
    if r.get("ok"):
        return True, ""
    return False, r.get("why") or "нет кадров"


def evening_ok(cfg: dict, shots: list[dict], fmt_id: str, fmt: dict, colour: str, world: str) -> bool:
    """Пройдёт ли сценарий такого формата вечернюю проверку кадров (agents/checks) хоть с одной раскладкой долей:
    на самом медленном треке биты длиннее, и коротких дублей не хватает. Такое сценаристу не предлагаем — иначе
    платим за кандидата, который не может пройти (22.12: «studio3d black» выбывал пять вечеров подряд)."""
    from agents import checks
    from agents.writer import MAX_S
    sc = probe_script(fmt_id, fmt, colour, world)
    sc["beats"][0]["on_screen"] = "Where do condoms live?"             # надпись без утверждений — длина хука как у людей
    sc.update(hook={"text": [sc["beats"][0]["on_screen"]]}, captions={})
    unit = max(checks.UNIT, MAX_S / max(b["beats"][1] for b in sc["beats"]))
    card = bool((cfg.get("end_card") or {}).get("enabled"))
    with contextlib.redirect_stdout(io.StringIO()):                      # пробные подборы в журнал не пишем
        return checks.feasible(sc, shots, unit, card) is None or checks.refit(sc, shots, unit, card) is not None


def missing_needs(shots: list[dict], fmt: dict, colour: str, world: str) -> list[str]:
    """Каких видов кадра нет совсем (для строки «снять»)."""
    from agents.beats import NEEDS
    from agents.caster import case_big
    out = []
    for role, needs in fmt["skeleton"]:
        if not needs:
            continue
        ok = False
        for nd in needs:
            test = NEEDS.get(nd)
            for s in shots:
                vv = s["shot"]["vision"]
                if vv.get("color") != colour or (world not in ("mix",) and vv.get("world") != world):
                    continue
                if vv.get("focus_ok") is False or not case_big(s) or not test or not test(s):
                    continue
                ok = True
                break
            if ok:
                break
        if not ok:
            out.append(NEED_RU.get(needs[0], needs[0]))
    return out


def options(cfg: dict, shots: list[dict], days: list[dict], today: dt.date, near: dict | None = None) -> dict:
    """near — соседние дни, у которых сценарий уже написан, но ролика в used.json ещё нет:
    {"formats": {…}, "colors": [цвет дня до, цвет дня после]} — их не повторяем, если есть из чего выбрать.
    Что сценарист может выбрать завтра. → {"allowed": [(формат, цвет, мир)], "scenes": сцены (agents/scenes) или пусто —
    кадры не просмотрены, тогда по видам кадра, как раньше, "blocked": {...}, "shoot": [...],
    "need_studio3d": bool, "avoid_world": ...}"""
    hist = history(days, today)
    rot = rotation(cfg, hist, today)
    from agents import scenes
    from planner import scheme
    allowed, shoot, found = [], [], []
    if scenes.on(cfg, shots):
        # одна история (22.12): что можно завтра, решают сцены — дубли, где действие видно целиком и по порядку
        found = scheme.awake(scenes.ready(shots, days, today))
        allowed, shoot = scenes.places(found, catalogue(cfg), rot["blocked"]), scenes.wanted(found)
        found = found if allowed else []
    for fid, fmt in catalogue(cfg).items():
        if fid in rot["blocked"] or found or not fmt.get("writer", True):
            continue
        for colour in ("cognac", "black"):
            for world in worlds_of(fmt):
                ok, why = feasible(shots, fid, fmt, colour, world)
                if ok:
                    allowed.append((fid, colour, world))
                else:
                    miss = missing_needs(shots, fmt, colour, world)
                    if miss and world in (fmt.get("worlds") or []):
                        shoot.append(f"для формата {fid} ({colour}, {WORLD_RU.get(world, world)}) не хватает кадров: "
                                     + ", ".join(miss) + " — снять")
    cat = catalogue(cfg)
    if not found:
        allowed = [a for a in allowed if evening_ok(cfg, shots, a[0], cat[a[0]], a[1], a[2])] or allowed
    if not found and rot["avoid_world"] and any(w != rot["avoid_world"] for _, _, w in allowed):
        allowed_w = [a for a in allowed if a[2] != rot["avoid_world"]]
    else:
        allowed_w = allowed
    # цвет чехла — через день (22.12: ролики 21, 22 и 23.12 подряд вышли бы чёрными, а владелец просил непохожие);
    # потом форматы соседних дней. Каждое правило — пока остаётся из чего выбрать
    near = near or {}
    avoid_color = [c for c in dict.fromkeys([*(near.get("colors") or []), last_color(days, shots, today)]) if c]
    for c in avoid_color[:1]:
        allowed_w = [a for a in allowed_w if a[1] != c] or allowed_w
    allowed_w = [a for a in allowed_w if a[0] not in (near.get("formats") or ())] or allowed_w
    # сцена, чей хук был в последние дни, отдыхает (scenes.FRESH_DAYS), а та, где чехол закрывают в другом месте, — запасная
    left = scenes.fresh([x for x in found if any(a[1:] == (x["color"], x["world"]) for a in allowed_w)])
    if left:
        allowed_w = [a for a in allowed_w if any(a[1:] == (x["color"], x["world"]) for x in left)]
        left = [{**x, "room": scenes.room(x, shots)} for x in left]                    # какой длины строки держит снятое — сценаристу
        left = [x for x in left if x["room"]] or left                                  # не держит никаких — и не предлагаем
    return {"avoid_color": avoid_color[0] if avoid_color else None, "allowed": allowed_w, "blocked": rot["blocked"], "shoot": sorted(set(shoot)),
            "scenes": left, "need_studio3d": not found and rot["need_studio3d"] and any(a[0] == "studio3d" for a in allowed_w),
            "avoid_world": rot["avoid_world"], "history": hist}
