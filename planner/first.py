"""Первая секунда: зритель не пролистывает ролик.

Бриф владельца 01.01.2027. Ролик 30.12: среднее время просмотра 3,99 с, досмотр 8,6 %, «Most viewers stopped watching at
0:01». До открытия чехол почти секунду лежал закрытым, снят был на белых перчатках, а ролик шёл 9–10 с. Что меняется, когда
режим включён:

* событие с первого кадра: створка уже движется (у taken — рука, у shown чехол раскрыт), «внутри видно» не позже
  inside_by_s. Это ворота, а не штраф: их держит подбор (planner/story._hook_at, planner/scheme.starts) и готовый план
  (planner/proof.measure → check);
* место: в хуке — съёмка из жизни; перчатки и студия — не чаще раза в plain_hook_days дней на всех вместе;
* строка: хук говорит о зрителе, описания товара (agents/bank.json: hook_kind = product) не берём, у критика за хук нужно
  не меньше hook_min_score;
* короче: ролик total_s, упаковка pack_s, спокойная музыка — не длиннее calm_max_s.

Секунды — по точным отметкам дубля (qc/seen: spans), не по карте кадров с шагом 0,25 с. Ни одна сцена дня ворот не проходит —
ролик собирается по старым правилам, причина — в отчёте (retreat): день без ролика хуже.

config.json → first_second: enabled — ролики дня (только по слову владельца), preview — пробы с хвостом :first
(planner/trial). Выключено — всё как без этого модуля.
"""
from __future__ import annotations

import datetime as dt

from qc import seen

DEFAULT = {"inside_by_s": 0.7, "closed_max_s": 0.1, "taken_out_by_s": 0.6, "plain_hook_days": 7, "hook_min_score": 2,
           "total_s": [7.2, 8.2], "calm_max_s": 9.0, "pack_s": [1.9, 2.2],
           "problem_share": 0.0, "problem_max_7_days": 3}          # кошелёк → чехол (planner/problem)
STATE: dict = {"on": False, "why": None, "set": dict(DEFAULT)}
SOON_S = 0.3                 # раньше этого «внутри» не показываем: удар звука и отъезд камеры не успевают разойтись
WHOLE_S = 0.65               # открывают не дольше — показываем всё движение, дольше — начинаем с его середины
MIDDLE_S = 0.5               # столько до «внутри видно», когда начинаем с середины
AROUND_S = 0.1               # и на столько можно мимо без штрафа
FINE_S = 0.05                # начала хука — не только в полудоли музыки: шаг сетки
FRAME_S = 1 / 30             # готовый план стоит на целых кадрах
LIFE, PLAIN = 1.5, -3.0      # место в хуке: съёмка из жизни; перчатки и студия
WEARY = -30.0                # перчатки и студия, если они в хуке уже были на этой неделе: только когда другого дубля нет
OFF_TOTAL, OFF_PACK = 1.5, 1.5                       # секунда мимо длины ролика и упаковки
CLEAN = 0.6                  # раньше этой доли ролика логотипа, цены и «Link in bio» нет
LAND_F = 6                   # слово хука докрашивается к «внутри видно» хотя бы за столько кадров
VIEWER, PRODUCT = "viewer", "product"
PLACES = {"club": "клуб", "club_pocket": "клуб, карман", "car": "машина", "car_console": "машина", "from_bag": "сумка", "handbag": "сумка",
          "terrace": "терраса", "fountain": "фонтан", "creek": "ручей", "mossy_rock": "камень у ручья", "desk": "стол с вещами",
          "desk_screen": "стол у экрана", "white_table": "белый столик", "gloves": "перчатки", "gloves_black": "перчатки",
          "gloves_plant": "перчатки", "unpacked": "перчатки"}
LOOK = {"open": "открывают", "taken": "достают", "shown": "раскрыт"}
SHOOT = (                    # бриф §8: что снять, чтобы начал хватало на месяц
    "кошелёк, 8 разных начал по 3 с: рука открывает его или достаёт из него презерватив. Менять место (стол, кровать, машина, улица), "
    "кошелёк или руку и действие (открыл; вытащил вместе с картой; высыпались монеты; вынул из заднего кармана) — можно одним файлом с паузами",
    "чёрный чехол в жизни (бар, такси, прихожая): открыли → внутри два видно 2–3 с → закрыли со щелчком, одним куском 8–10 с",
    "чёрный чехол из кармана или сумки, открыть сразу той же рукой, 5 с",
    "карман: из заднего кармана джинсов достают презерватив вместе с ключами и мелочью, 3 с",
    "глазами презерватива: телефон лежит камерой вверх, раскрытый чехол держат прямо над ним и распахивают, как дверь, за створкой "
    "лицо (своё или с согласия), 3 с",
)
HOW = "вертикально, 60 к/с, звук включён, верхняя треть кадра свободна, по 2–3 дубля"


# ------------------------------------------------------------------ включено ли
def use(cfg: dict, trial: bool = False) -> bool:
    """Включить для этого запуска: first_second.enabled, а в пробе с хвостом :first — и preview."""
    c = (cfg or {}).get("first_second") or {}
    STATE.update(on=bool(c.get("enabled") or (trial and c.get("preview"))), why=None,
                 set={**DEFAULT, **{k: v for k, v in c.items() if k in DEFAULT}})
    return STATE["on"]


def on() -> bool:
    return bool(STATE["on"])


def get(key: str):
    return STATE["set"][key]


def retreat(why: str) -> None:
    """Ворот первой секунды не прошёл никто — дальше этот ролик собирается по старым правилам."""
    STATE.update(on=False, why=why)


def again() -> None:
    """Следующий ролик запуска — снова по новым правилам."""
    if STATE["why"]:
        STATE.update(on=True, why=None)


def why() -> str | None:
    return STATE["why"]


# ------------------------------------------------------------------ событие с первого кадра
def best(go: float, see: float) -> float:
    """Сколько лучше всего показывать до «внутри видно»: всё движение створки, длинное — с середины."""
    return see - go if SOON_S <= see - go <= WHOLE_S else min(MIDDLE_S, max(SOON_S, see - go))


def moving(name: str, x: float, go: float, see: float, slack: float = 0.0) -> str | None:
    """Ролик начинается в секунду x дубля, створка пошла в go, внутри видно с see. → почему нельзя, или None."""
    shut, lead = go - x, see - x
    if shut > get("closed_max_s") + slack + 1e-6:
        return f"чехол закрыт ещё {shut:.2f} с"
    if lead > get("inside_by_s") + slack + 1e-6:
        return f"внутри видно только с {lead:.2f} с"
    if lead < SOON_S - slack - 1e-6:
        return f"внутри видно уже с {max(0.0, lead):.2f} с — открытия не видно"
    return None if clear(name, x, slack) else "по первому кадру не понять, что происходит"


def clear(name: str, x: float, slack: float = 0.0) -> bool:
    """Первый кадр понятен: что это за вещь и что её открывают (qc/seen: zero — просмотрено глазами)."""
    z, t = seen.zero(name), seen.as_source(name, x)
    return True if z is None else bool(z) and z[0] - slack - 1e-6 <= t <= z[1] + slack + 1e-6


def leads(half: float, go: float, see: float) -> list[tuple[float, float]]:
    """Сколько секунд от первого кадра до «внутри видно» пробовать: [(секунд, прибавка к оценке)]. half — полдоли музыки: в
    неё «внутри» встаёт охотнее, но начало важнее."""
    want, top = best(go, see), get("inside_by_s")
    on_beat = [k * half for k in range(1, int(top / half + 1e-6) + 1)] if half > 0 else []
    fine = [want, *(SOON_S + FINE_S * k for k in range(int((top - SOON_S) / FINE_S + 1e-6) + 1))]
    out = {}
    for lead, beat in [*((x, 0.15) for x in on_beat), *((x, 0.0) for x in fine)]:
        if SOON_S - 1e-6 <= lead <= top + 1e-6:
            out.setdefault(round(lead, 3), round(beat - 1.2 * max(0.0, abs(lead - want) - AROUND_S), 4))
    return sorted(out.items(), key=lambda x: (-x[1], abs(x[0] - want)))


# ------------------------------------------------------------------ место
def place(s: dict) -> str:
    """Где снято начало: id сцены из разметки (qc/seen: stage), у другой схемы — своё."""
    m = s["shot"].get("mark") or {}
    t = seen.takes().get(s["file"]["name"]) or {}
    return str((m.get("stage") or {}).get("id") or (t.get("stage") or {}).get("id") or t.get("who") or "")


def dull(where: str) -> bool:
    """Перчатки и студия: предметная съёмка, а не жизнь."""
    return str(where).startswith(("gloves", "studio", "unpacked"))


def plain(s: dict) -> bool:
    v = s["shot"].get("vision") or {}
    return dull(place(s)) or v.get("hands") == "gloves" or v.get("world") == "studio_paper"


def spot(where: str) -> str:
    return PLACES.get(where) or ("студия" if where.startswith("studio") else "перчатки" if where.startswith("gloves") else where or "место не названо")


def worn(days: list[dict], shots: list[dict], day: dt.date) -> bool:
    """Перчатки или студия в хуке уже были (или назначены) меньше чем за plain_hook_days дней до или после этого дня."""
    bare = {s["file"]["id"] for s in shots if plain(s)}
    was = {s["file"]["id"] for s in shots} - bare
    for d in days or []:
        try:
            gap = abs((day - dt.date.fromisoformat(str(d.get("date", ""))[:10])).days)
        except ValueError:
            continue
        if not 0 < gap < get("plain_hook_days"):
            continue
        at = (d.get("first") or {}).get("place")
        ids = {str(x).split("#")[0] for x in d.get("first_shots") or []}
        if dull(at) if at else ids & bare and not ids & was:
            return True
    return False


def worth(s: dict, tired: bool) -> float:
    """Прибавка дублю в хуке за место."""
    return LIFE if not plain(s) else WEARY if tired else PLAIN


def awake(found: list[dict], got: list[dict], oldest: int) -> list[dict]:
    """Сцены дня (planner/scheme.awake): got — те, что не отдыхают, съёмка из жизни первой, перчатки и студия — раз в неделю. Из
    жизни не отдохнула ни одна — перчатки, если на этой неделе их не было, и самые давние сцены из жизни."""
    if not on():
        return got
    life = [x for x in got if not dull(x["id"])]
    rare = [x for x in got if dull(x["id"]) and not any(y.get("tired") for y in got)]
    if life:
        return life + rare
    alive = sorted((x for x in found if x["joined"] and not dull(x["id"])), key=lambda x: -(x.get("age") or 0))[:oldest]
    for x in alive:
        x["early"] = True                                    # ещё отдыхает: взяли вместо перчаток — строка в отчёт
    return rare + alive or got


# ------------------------------------------------------------------ длина
def rules(kind: str | None, usual: dict) -> dict:
    """Длины под характер музыки (audio/pace) в этом режиме: ролик короче, остальное — как у характера."""
    if not on():
        return usual
    lo, hi = get("total_s")
    return {**usual, "total_s": [lo, max(hi, get("calm_max_s")) if kind == "calm" else hi]}


def off(x: float, lo_hi) -> float:
    """На сколько секунд длина x мимо отрезка."""
    lo, hi = lo_hi
    return max(0.0, lo - x, x - hi)


# ------------------------------------------------------------------ готовый план
def check(plan, fps: int) -> dict:
    """Первая секунда готового плана, по кадрам. → {"ok", "why", "kind", "at": когда видно внутри (у taken — когда чехол
    в кадре), "place", "plain"}. Чехол появляется после кошелька (planner/problem) — секунды считаем от склейки, "cut" — когда она."""
    from planner import scheme
    script, sg = getattr(plan, "script", None) or {}, plan.segments[0] if plan.segments else None
    kind = scheme.of(script)
    if sg is None or str(sg.name).startswith("lib3d/"):
        return {"ok": False, "why": "в первом кадре нет съёмки", "kind": kind, "at": None, "place": "", "plain": False}
    fast, x = max(1.0, getattr(sg, "slow", 1.0) or 1.0), sg.src_start
    t, m = seen.takes().get(sg.name) or {}, seen.opening(sg.name, kind) if kind != scheme.OPEN else {}
    where = str((m.get("stage") or t.get("stage") or {}).get("id") or t.get("who") or "")
    at, bad = None, None
    if kind == scheme.OPEN:
        two = seen.reveal(sg.name, near(sg.name, x))
        at = two and two[1] - x
        bad = moving(sg.name, x, *two, slack=FRAME_S) if two else "дубль не размечен по секундам"
    elif kind == scheme.TAKEN:
        at = float(m["out"]) - x
        if at > get("taken_out_by_s") + FRAME_S + 1e-6:
            bad = f"чехол в кадре только с {at:.2f} с"
    else:
        at = 0.0
        bad = None if seen.letter(sg.name, x) == "i" else "в первом кадре чехол не раскрыт"
    bad = bad or early(plan)
    return {"ok": not bad, "why": bad, "kind": kind, "at": None if at is None else round(at / fast, 2), "place": where, "plain": dull(where),
            **({"opener": op["id"], "cut": round(op["s"], 2)} if (op := getattr(plan, "opener", None)) else {})}


def early(plan) -> str | None:
    """Логотип, цена и «Link in bio» — в конце, не раньше CLEAN ролика: с первых секунд это реклама, и её пролистывают.
    Тиснение на самом чехле не считается."""
    props = getattr(plan, "props", None) or {}
    n, end = props.get("durationInFrames") or 0, props.get("endFrame") or {}
    if n and end and any(end.get(k) for k in ("card", "logo", "price", "cost", "cta")) and end["from"] < CLEAN * n - 1:
        return f"логотип и цена уже с {100 * end['from'] / n:.0f} % ролика"
    return None


def near(name: str, x: float) -> float:
    """Секунда дубля, с которой видно, что внутри, — ближайшая после x."""
    sp = (seen.takes().get(name) or {}).get("spans") or []
    return next((float(q[0]) for p, q in zip(sp, sp[1:]) if p[2] == "o" and q[2] == "i" and float(q[0]) >= x - 1e-6), x)


def mark(plan) -> None:
    """Запомнить в плане, по каким правилам он собран: к отчёту режим уже мог смениться (retreat, again)."""
    plan.first = {"on": on(), "why": why()}


def report(plan, fps: int) -> list[str]:
    """Строки отчёта о первой секунде ролика; режим выключен и не отступал — ни одной."""
    got = getattr(plan, "first", None) or {}
    if got.get("on"):
        return [line(check(plan, fps))]
    return [f"первая секунда: собран по старым правилам — {got['why']}"] if got.get("why") else []


def line(got: dict) -> str:
    """Строка отчёта: «первая секунда: кадр 0 — открывают, внутри видно с 0,5 с, место — машина ✅»."""
    ru = lambda v: f"{v:.1f}".replace(".", ",")               # noqa: E731
    at = got.get("at")
    say = "" if at is None or got["kind"] == "shown" else f", {'чехол в кадре' if got['kind'] == 'taken' else 'внутри видно'} с {ru(at)} с"
    if got.get("opener"):
        from planner import problem
        say = f", с {ru(got['cut'])} с чехол — его уже открывают, внутри видно с {ru(got['cut'] + (at or 0.0))} с"
        return f"первая секунда: кадр 0 — {problem.name(got['opener'])}{say}, место — {spot(got['place'])} " + ("✅" if got["ok"] else f"❌ ({got['why']})")
    return (f"первая секунда: кадр 0 — {LOOK.get(got['kind'], got['kind'])}{say}, место — {spot(got['place'])} "
            + ("✅" if got["ok"] else f"❌ ({got['why']})"))


def record(plan, fps: int) -> dict:
    """В память ролика (used.json, манифест, архив) — сравнить старое начало с новым по статистике (agents/stats)."""
    got, script = check(plan, fps), getattr(plan, "script", None) or {}
    n = (getattr(plan, "props", None) or {}).get("durationInFrames")
    at = opened(plan, fps) if got["kind"] == "taken" else round(got["at"] + got.get("cut", 0.0), 2) if got["at"] is not None else None
    return {"on": bool((getattr(plan, "first", None) or {}).get("on")), "inside_at_s": at, "place": got["place"], "scheme": got["kind"],
            **({"opener": got["opener"]} if got.get("opener") else {}),                   # кошелёк отдыхает и не стоит два дня подряд (planner/problem)
            "hook_kind": script.get("hook_kind"), "length_s": round(n / fps, 2) if n else None}


def opened(plan, fps: int) -> float | None:
    """Когда в готовом ролике впервые видно, что внутри, с: по отметкам дублей."""
    whole = [c for c in (plan.props or {}).get("clips") or [] if not c.get("part")]        # склейки внутри дубля и кошелёк — не планы
    for c, sg in zip(whole, plan.segments):
        if str(sg.name).startswith("lib3d/"):
            continue
        fast = getattr(sg, "slow", 1.0) or 1.0
        f = next((f for f in range(c["durationInFrames"]) if seen.letter(sg.name, sg.src_start + f / fps * fast) == "i"), None)
        if f is not None:
            return round((c["from"] + f) / fps, 2)
    return None


def shoot() -> list[str]:
    return [*SHOOT, f"Как снимать: {HOW}"]
