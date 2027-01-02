"""Кошелёк → чехол: ролик начинается не с чехла, а с проблемы зрителя — настоящей съёмкой, около секунды.

Бриф владельца 01.01.2027, раздел 5: «кошелёк с презервативом будет как случайные видео, которые агенты будут собирать, но должны
оставаться видео и без кошелька с деньгами». Рука открывает набитый кошелёк, между картами и монетами презерватив; через
секунду — резкая склейка на чехол, створка уже движется, и дальше обычная история (planner/story). Чехла в первом плане нет
нарочно.

Это библиотека начал, а не один ролик: любое начало × любая сцена с чехлом × текст. Начало — запись в qc/seen.json → openings,
их может быть несколько на один файл:

    {"scheme": "problem", "id": "wallet_bar", "start": 12.0, "end": 14.5, "what": ["wallet"], "top": 0.36,
     "see": "a hand opens a stuffed wallet, a condom sticks out between the cards"}

start — кадр, с которого рука уже движется; top — где сверху начинаются вещи, доля высоты кадра (выше стоит надпись); what —
что в кадре: wallet, pocket, keys, bag и приметы, которые называет текст (agents/bank.json: frame): thick — кошелёк толстый,
mark — на нём круглый след, coins — мелочь и чеки, back — задний карман. frame ["loose"] — строка про презервативы без чехла
вообще: она подходит к любому началу. Дубли, где кроме таких начал ничего нет, в обычный монтаж не идут: чехла в них нет.

Монтаж о таком начале почти не знает: история собирается как всегда, только её первый план стоит не с нулевой секунды, а
после склейки, а кадры кошелька встают перед ним уже перед самым рендером (put). Поэтому ворота первой секунды
(planner/first) считают от склейки.

Когда: config.json → first_second.problem_share — доля от всех роликов (стартовое число, владелец может её поменять),
problem_max_7_days — не больше за любые семь дней. Кошелёк бывает только в день, когда и текст «с проблемы»
(agents/bank.problem_turn), два дня подряд — никогда; соседей смотрим и среди назначенных вперёд. Случай — от даты: тот же день
при той же памяти даёт тот же выбор. Размеченных начал нет — правила как будто нет.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re

from planner import first, scheme
from qc import seen

SCHEME = "problem"
WINDOW = 14                  # по стольким последним дням видно, не отстала ли доля от заданной
CATCH = 0.25                 # насколько сильно отставшая доля поднимает шанс дня (и обогнавшая — опускает)
BEST_S, LEN_S = 1.0, (0.8, 1.2)                      # сколько стоит кошелёк: склейка — в долю рядом с секундой
OFF_BEAT = 0.1               # склейка в полудолю хуже на столько секунд мимо
INSIDE_S = 1.8               # «внутри видно» — не позже этой секунды ролика
CASE_S = 1.0                 # чехол в хуке виден не меньше: его открывают, и видно два
TOP = 1 / 3                  # «верхняя треть кадра свободна» — так просили снимать
WORDS = {"wallet": re.compile(r"\bwallets?\b", re.I), "pocket": re.compile(r"\bpockets?\b", re.I),
         "keys": re.compile(r"\bkeys?\b", re.I), "bag": re.compile(r"\b(hand)?bags?\b", re.I)}
RU = {"wallet": "кошелёк", "pocket": "карман", "keys": "ключи", "bag": "сумка"}
NOTE = ("The video starts with the viewer's problem on purpose: for about one second real footage shows {see}. The condom case is not in "
        "that shot, that is the idea; then a hard cut to the case, its flap is already moving. The change of place and the first shot "
        "without the case are intended: do not fail first_frame_explains_product, one_location, case_visible, one_colour or "
        "shots_feel_continuous for it, and do not ask for the case in the first second. ")


# ------------------------------------------------------------------ библиотека начал
def stock() -> list[dict]:
    """Все размеченные начала с проблемой: [{"id", "file", "start", "end", "what", "see", "top", "n": номер среди таких же}]."""
    out, count = [], {}
    for name, t in sorted(seen.takes().items()):
        if name != seen.base(name):                          # задом наперёд и с замедлением — те же записи ещё раз
            continue
        for m in t.get("openings") or []:
            if m.get("scheme") != SCHEME:
                continue
            what = [str(x) for x in m.get("what") or ["wallet"]]
            out.append({**m, "id": str(m["id"]), "file": name, "what": what, "see": str(m.get("see") or "a wallet with a condom in it"), "kind": what[0]})
    for x in sorted(out, key=lambda x: x["id"]):
        count[x["kind"]] = x["n"] = count.get(x["kind"], 0) + 1
    return sorted(out, key=lambda x: x["id"])


def note(script: dict | None) -> str:
    """Режиссёру: кошелёк вместо чехла в первую секунду задуман."""
    m = of(script) if first.on() else None
    return NOTE.format(see=m["see"]) if m else ""


def get(i: str | None) -> dict | None:
    return next((x for x in stock() if x["id"] == i), None) if i else None


def of(script: dict | None) -> dict | None:
    """Начало этого сценария: кошелёк. None — ролик начинается с чехла."""
    return get((script or {}).get("opener"))


def bare(script: dict) -> dict:
    """Тот же сценарий без кошелька: обычный ролик."""
    return {k: v for k, v in script.items() if k != "opener"}


def only(name: str) -> bool:
    """В дубле нет чехла — он снят только ради начала с проблемой, в обычный подбор не идёт."""
    t = seen.takes().get(name) or {}
    marks = t.get("openings") or []
    return bool(marks) and not t.get("spans") and all(m.get("scheme") == SCHEME for m in marks)


def live() -> bool:
    """Может ли ролик вообще начаться с кошелька: правила первой секунды включены, доля не ноль, есть что показать."""
    return first.on() and float(first.get("problem_share") or 0) > 0 and bool(stock())


# ------------------------------------------------------------------ память
def _at(d: dict) -> str:
    return str(d.get("after") or d.get("date") or "")[:10]


def history(days: list[dict] | None, mem: dict | None = None) -> dict[str, tuple[str | None, str]]:
    """{день: (начало с проблемой | None, место чехла)} — по вышедшим и назначенным роликам (used.json, planner/release.ahead), а где
    ролика ещё нет — по сценарию, который на этот день уже выбран (память запаса)."""
    out = {d: (str(i) or None, "") for d, i in ((mem or {}).get("openers") or {}).items()}
    for d in days or []:
        if at := _at(d):
            f = d.get("first") or {}
            out[at] = (f.get("opener") or None, str(f.get("place") or ""))
    return out


def _near(a: str, b: dt.date) -> int:
    try:
        return (dt.date.fromisoformat(a) - b).days
    except ValueError:
        return 10 ** 6


def rested(days: list[dict] | None, day: dt.date, mem: dict | None = None) -> list[dict]:
    """Начала, которые отдохнули: за schemes.rest_days дней до и после этого дня их не было. Давно не бывшие — первыми."""
    far, last = max(1, scheme.rest_days(1)), {}
    for d, (i, _) in history(days, mem).items():
        if i and (gap := abs(_near(d, day))):
            last[i] = min(gap, last.get(i, 10 ** 6))
    return sorted((x for x in stock() if last.get(x["id"], 10 ** 6) > far), key=lambda x: (-last.get(x["id"], 10 ** 6), _dice(day, x["id"])))


# ------------------------------------------------------------------ какой сегодня день
def _dice(day: dt.date, what: str = "") -> float:
    """Случайное число этого дня, 0…1: всегда одно и то же."""
    return int.from_bytes(hashlib.sha256(f"plaire {day.isoformat()} {what}".encode()).digest()[:6], "big") / 2 ** 48


def crowded(days: list[dict] | None, day: dt.date, mem: dict | None = None) -> str:
    """Почему кошелёк в этот день нельзя: сосед начинается с него или за семь дней их уже хватает. Пусто — можно."""
    mine = {n for d, (i, _) in history(days, mem).items() if i and 0 < abs(n := _near(d, day)) < 7}
    if mine & {-1, 1}:
        return "соседний ролик тоже начинается с кошелька"
    most = int(first.get("problem_max_7_days") or 0)
    return f"за семь дней их уже {most}" if any(sum(k <= n < k + 7 for n in mine) >= most for k in range(-6, 1)) else ""


def turn(days: list[dict] | None, day: dt.date, pain: bool | None, mem: dict | None = None) -> bool:
    """Ролик этого дня начинается с кошелька? pain — чей сегодня день по тексту (agents/bank.problem_turn): True — «с проблемы»,
    None — такого правила нет."""
    share = float(first.get("problem_share") or 0)
    if not first.on() or share <= 0 or pain is False or crowded(days, day, mem):
        return False
    before = [bool(i) for d, (i, _) in history(days, mem).items() if 0 < -_near(d, day) <= WINDOW]
    usual = 2 * share if pain else share / max(0.01, 1 - share)         # сколько раз выпадает из дней, когда кошелёк вообще можно
    return _dice(day) < usual + CATCH * (share * len(before) - sum(before))


def offer(days: list[dict] | None, day: dt.date, pain: bool | None, mem: dict | None = None) -> list[dict]:
    """Начала для агентов на этот день: отдохнувшие, если день выпал на кошелёк; [] — ролик обычный."""
    return rested(days, day, mem) if live() and turn(days, day, pain, mem) else []


def late(script: dict, days: list[dict] | None, day: dt.date) -> str:
    """Сценарий выбрали вечером, а к сборке память роликов другая (ролик выложили раньше, на соседний день встал другой): почему
    кошельку в этот день уже нельзя. Пусто — можно."""
    if not script.get("opener"):
        return ""
    if not of(script):
        return f"начала «{script['opener']}» больше нет"
    if script["opener"] not in {x["id"] for x in rested(days, day)}:
        return "это начало ещё отдыхает"
    return crowded(days, day)


# ------------------------------------------------------------------ текст ↔ кадр
def about(e: dict) -> set[str]:
    """Что должно быть в первом плане под этот текст: frame в записи запаса, иначе — что называет строка хука."""
    if e.get("frame") is not None:
        return set(e["frame"])
    hook = str(e.get("hook") or "").replace("/", " ")
    return {k for k, rx in WORDS.items() if rx.search(hook)}


def suits(op: dict, e: dict) -> bool:
    """Строка говорит о том, что в этом начале и правда видно. Ни о чём из этого не говорит — кошелёк к ней не ставим."""
    need = about(e)
    return bool(need) and (need == {"loose"} or need <= set(op["what"]))


def where(script: dict | None) -> str:
    """Что видно в первую секунду — словами: для проверок «надпись называет то, что в ролике есть»."""
    m = of(script) if first.on() else None
    return " ".join([m["see"], *m["what"]]) if m else ""


def settled(c: dict, openers: list[dict] | None) -> dict:
    """Кандидат сценариста: начало, под которое он писал. Строка не о нём — другое начало дня, где это видно; нет такого — ролик
    обычный."""
    op = next((x for x in openers or [] if x["id"] == c.get("opener")), None)
    op = op if op and suits(op, c) else match(openers, c, c.get("scene"))
    return {**bare(c), **({"opener": op["id"]} if op else {})}


def scenes(found: list[dict] | None) -> list[dict]:
    """Сцены дня, в которые входят из кошелька: чехол открывают, и съёмка — из жизни. Над перчатками и студией надпись тёмная, над
    кошельком белая: одна строка на двух планах так не встанет."""
    return [x for x in found or [] if (x.get("scheme") or scheme.OPEN) == scheme.OPEN and not first.dull(x["id"])]


def paired(op: dict, scene: str | None, days: list[dict] | None = None, mem: dict | None = None) -> bool:
    """Это начало с этой сценой уже было."""
    return (op["id"], scene) in set(history(days, mem).values())


def match(openers: list[dict] | None, e: dict, scene: str | None = None, days: list[dict] | None = None, mem: dict | None = None) -> dict | None:
    """Начало под этот текст и сцену: пару «начало + сцена» не повторяем, пока есть новые."""
    return min((x for x in openers or [] if suits(x, e)), key=lambda x: paired(x, scene, days, mem), default=None)


# ------------------------------------------------------------------ монтаж
def length(ib: float) -> float:
    """Сколько стоит кошелёк при такой доле музыки (с): склейка — в удар рядом с секундой."""
    ways = [k * ib / 2 for k in range(1, 9) if LEN_S[0] - 0.02 <= k * ib / 2 <= LEN_S[1] + 0.02]
    return round(min(ways, key=lambda s: abs(s - BEST_S) + OFF_BEAT * (round(2 * s / ib) % 2), default=BEST_S), 4)


def lead(script: dict, shots: list[dict], ib: float, bad=()) -> dict | None:
    """Первый план этого сценария: {"id", "s": длина, "shot": план, "at": секунда дубля, "mark"}. None — сценарий обычный.
    Такого начала нет в базе или оно короче — ValueError: монтаж соберёт обычный ролик."""
    if not script.get("opener") or not first.on():
        return None
    if scheme.of(script) != scheme.OPEN:
        raise ValueError("после кошелька чехол открывают — у этого сценария другое начало")
    m = of(script)
    s = next((x for x in shots if m and x["shot"].get("scheme") == SCHEME and (x["shot"].get("mark") or {}).get("id") == m["id"]
              and x["shot"]["id"] not in bad), None)
    if not s:
        raise ValueError(f"начала «{script['opener']}» нет в съёмке")
    sec = length(ib)
    if float(m["end"]) - float(m["start"]) < sec - 1e-6:
        raise ValueError(f"начало «{m['id']}» короче {sec:.2f} с")
    return {"id": m["id"], "s": sec, "shot": s, "at": float(m["start"]), "mark": m}


def places(m: dict, text: str, top: int, px: int | None = None) -> list[tuple[float, int]]:
    """Как показать кошелёк, чтобы надпись на высоте top на него не легла: [(крупность, сдвиг вниз px)] — обычный кадр первым."""
    from planner import script_video as sv
    from planner import story
    low = top + (sv._block({"text": text, "layout": "L1", "size": px}) + sv.TEXT_GAP if text else 0)
    ways = [(k, round((k - 1) * 960 * 0.96)) for k in (1.0, *reversed(story.CLOSER))]
    return [(k, off) for k, off in ways if not text or low <= 960 + (float(m.get("top") or TOP) * 1920 - 960) * k + off]


def clip(plan) -> dict:
    """Кошелёк как план ролика: с нулевого кадра и до чехла."""
    from planner import script_video as sv
    h, (k, off) = next(c for c in plan.props["clips"] if not c.get("part")), plan.opener["frame"]
    return {"src": plan.opener.get("src") or "", "from": 0, "durationInFrames": h["from"], "pushIn": [k, k], "level": True, "role": h["role"], "n": h["n"],
            "part": True, "opener": True, "transitionIn": sv.reveal(None, plan.props["fps"]), **({"offsetY": off, "roomFor": "text"} if off else {})}


def put(plan) -> float:
    """Поставить кошелёк перед чехлом — в самом конце, перед рендером: до этого планы и куски съёмки идут парами, и всё остальное
    считается по ним. → сколько секунд он стоит; 0 — ролик начинается с чехла."""
    op = getattr(plan, "opener", None)
    if not op or any(c.get("opener") for c in plan.props["clips"]):
        return 0.0
    c = clip(plan)
    if not c["src"]:
        raise RuntimeError(f"начало «{op['id']}» не нарезано")
    plan.props["clips"].insert(0, c)
    return c["durationInFrames"] / plan.props["fps"]


# ------------------------------------------------------------------ отчёт
def name(i: str | None) -> str:
    """«кошелёк №3»."""
    m = get(i)
    return f"{RU.get(m['kind'], m['kind'])} №{m['n']}" if m else "кошелёк"


def tell(script: dict | None, days: list[dict] | None, day: dt.date, mem: dict | None = None) -> str:
    """«начало: кошелёк №3 (в запасе 8, отдохнули 5; за 7 дней — 2)» или «начало: обычное, открывают»."""
    op = of(script)                                          # без своего дня в памяти: к отчёту ролик в ней уже есть
    if not op:
        return f"начало: обычное, {first.LOOK.get(scheme.of(script), 'открывают')}"
    near = sum(bool(i) for d, (i, _) in history(days, mem).items() if 0 < -_near(d, day) < 7)
    same = [x for x in stock() if x["kind"] == op["kind"]]
    rest = {x["id"] for x in rested(days, day, mem)} - {op["id"]}
    return (f"начало: {name(op['id'])} (в запасе {len(same)}, отдохнули {sum(x['id'] in rest for x in same)}; "
            f"за 7 дней — {near + 1})")
