"""Запас готовых сценариев (22.12): `agents/bank.json` — тексты в три кадра, написанные и проверенные заранее, без API.

Каждый — «открыли → внутри два → закрыли на магнит»: последняя строка приходится на щелчок (формат `punchline`). С 26.12
тексты пишутся как у маркетолога (владелец: «убери фразы по типу "baby steps"… используй иногда больше condom case»): одно
сообщение, вещь названа, на щелчок — польза или факт, а не поговорка.
Вечером до `per_day` из них идут к критику вместе с кандидатами сценариста — тот же вызов, побеждает лучший. Сценарист
или критик не дали победителя — ролик дня по сценарию из запаса, а не по одинаковому шаблону daily_format.

Каждый сценарий показывается один раз: память `_autoedit_state/agents/bank.json` {"used": {id: дата}, "offered":
{id: сколько раз предлагали}} и ролики из used.json (id сценария — `<дата>_bank_<id>_<цвет>`). Выбор не случайный: порядок
файла, предложенные и не выбранные — в конец очереди; тексты с проблемы зрителя (problem) — через день (problem_turn); сцена (agents/scenes), а с ней цвет и мир, — из разрешённых на день
(ротация, цвет через день); проверки кода — те же, что у сценариста (agents/checks).
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from agents import checks as chk
from agents import formats as fm
from planner import first, problem

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "agents/bank.json"
MEMORY = "agents/bank.json"          # в _autoedit_state на Диске
FORMAT = "punchline"
KEEP = 30                            # сколько последних дней помним, начинался ли ролик с проблемы
ID = re.compile(r"_bank_([a-z0-9]+)_")   # id сценария из запаса — <дата>_bank_<id>_<цвет>
UNITS = (5, 4, 5, 2)                 # хук, внутри, развязка (с карточкой конца), луп — 16 долей
# проверкам готового ролика: три строки — одно сообщение, хук намеренно не договаривает
NOTE = ("The on-screen text is one message in three lines on purpose: the hook speaks to the viewer while the case opens, the "
        "second line names the condom case, the last line lands on the magnet click. Judge legibility and whether each line "
        "fits its shot, do not require the hook alone to name the product and never request shorten_text.")
VISUAL = {"layout": "L1", "text_anim": "reveal", "pace": "medium", "transition_3d": "none"}


def settings(cfg: dict) -> dict | None:
    b = (cfg.get("agents") or {}).get("bank") or {}
    return b if b.get("enabled") and FORMAT in fm.catalogue(cfg) else None


def items() -> list[dict]:
    return json.loads(FILE.read_text(encoding="utf-8"))["scripts"]


def captions(e: dict) -> dict:
    text = f"{e['caption']} plaire.eu #plaire #condomcase {e['tag']}"
    return {"tiktok": text, "instagram": text, "pinned_comment": e["pinned"]}


def now(hooks: list, screens: list[str]) -> dict:
    """Описание и закреплённый комментарий готового ролика — какими они стоят в запасе сейчас: поправили строку, и
    пересобирать ролик не надо. hooks — id сценариев из его записи. Пусто — он не из запаса, или на экране уже не эта шутка."""
    ids = {m[1] for h in hooks or [] if (m := ID.search(str(h or "")))}
    return next((captions(e) for e in items() if e["id"] in ids and screens and screens[0] == e["hook"]), {})


def raw(e: dict, cfg: dict, color: str, world: str, scene: dict | None = None, opener: dict | None = None) -> dict:
    """Запись запаса → кандидат в той же форме, что отдаёт сценарист (дальше writer.to_script и checks.check).
    scene — сцена дня (agents/scenes), в которой шутка прозвучит: утром монтаж берёт её дубль. opener — кошелёк перед ней
    (planner/problem)."""
    skel = fm.catalogue(cfg)[FORMAT]["skeleton"]
    return {"format": FORMAT, "color": color, "world": world, "hook_mechanic": e["mechanic"], "hook_options": [],
            "hook": e["hook"], "hook_backup": "", "angle": e["angle"],
            "beats": [{"role": r, "need": nds[0] if nds else "none", "units": u, "on_screen": t}
                      for (r, nds), u, t in zip(skel, UNITS, (e["hook"], e["inside"], e["end"], ""))],
            "visual_pack": {**VISUAL, "cut_style": ("zoom_blur", "zoom_spin")[sum(map(ord, e["id"])) % 2]}, "captions": captions(e),
            "why": f"запас «{e['id']}»", "story": e["angle"],
            **({"scene": scene["id"], "take": scene["take"], "place": scene["place"], "see": scene["see"],
                "act3d": scene.get("act3d") or False, "scheme": scene.get("scheme")} if scene else {}),
            **({"opener": opener["id"]} if opener else {})}


def script(e: dict, c: dict, cfg: dict, day: dt.date) -> dict:
    """Сценарий монтажа из записи запаса. В последнем бите закрытие чехла обязано быть в кадре (qc/claims.of_beat)."""
    from agents import writer
    sc = writer.to_script(c, cfg, day, 0)
    return {**sc, "id": f"{day.isoformat()}_bank_{e['id']}_{c['color']}", "bank": e["id"], "problem": bool(e.get("problem")), "hook_kind": e.get("hook_kind"),
            **({"voice": {"ban": True}} if e.get("voice") is False else {}),       # герой — сам щелчок: голос закрыт (planner/voice)
            "beats": [{**b, "shows": ["shut"]} if b["role"] == "close_click" else
                      # слово, на котором стоит вся строка («…it a wallet.»); без него код берёт самое длинное
                      {**b, "accent": e["accent"]} if k == 0 and e.get("accent") else b for k, b in enumerate(sc["beats"])]}


def shown(days: list[dict], day: dt.date) -> dict:
    """{id: дата} сценариев запаса, по которым ролик уже вышел (used.json), кроме самого этого дня."""
    out = {}
    for d in days or []:
        for h in d.get("hooks") or []:
            m = ID.search(str(h or ""))
            if m and d.get("date") != day.isoformat():
                out[m[1]] = d.get("date")
    return out


def in_season(e: dict, day: dt.date) -> bool:
    """Шутка про Новый год — только в свои дни (only: «месяц-день» от и до)."""
    a, b = e.get("only") or ("01-01", "12-31")
    return a <= f"{day:%m-%d}" <= b


def problem_turn(cfg: dict | None, mem: dict, days: list[dict] | None, day: dt.date) -> bool | None:
    """Ролику этого дня начинаться с проблемы зрителя? Владелец 01.01 («Начинай с 1,2,3», «Включить новое»): так — примерно каждый
    второй (agents.bank.problem_every). Смотрим ролики перед этим днём, вышедшие и назначенные: есть среди последних
    problem_every - 1 такой — сегодня другой. И назначенные сразу после: освободился день посреди готовых — с соседом не совпадёт. None — правило выключено."""
    n = int(((settings(cfg) if cfg else None) or {}).get("problem_every") or 0)
    if n < 2:
        return None
    ids, was = {e["id"] for e in items() if e.get("problem")}, {k: bool(v) for k, v in (mem.get("problem") or {}).items()}
    for d in days or []:                                                       # какой ролик вышел на самом деле — важнее сценария
        got = [m[1] in ids for h in d.get("hooks") or [] if (m := ID.search(str(h or "")))]
        at = str(d.get("after") or d.get("date") or "")[:10]
        if at and (got or at not in was):
            was[at] = any(got)
    near = {*sorted(k for k in was if k < day.isoformat())[-(n - 1):], *((day + dt.timedelta(days=i)).isoformat() for i in range(1, n))}
    return not any(was.get(k) for k in near)


def hooked(s: dict) -> bool:
    """Строка хука годится первой секунде: она о зрителе, а не описание товара (planner/first). Режим выключен — любая."""
    return not first.on() or s.get("hook_kind") != first.PRODUCT


def queue(mem: dict, day: dt.date, days: list[dict] | None = None, cfg: dict | None = None) -> list[dict]:
    """Ещё не показанные и уместные в этот день: сначала те, что реже предлагали; дальше — порядок файла. Начитанные живым голосом —
    первыми, когда голосу в этот день есть место, и последними, когда нет (planner/voice.turn). Прежде всего — чей сегодня день:
    текстов с проблемы зрителя или остальных (problem_turn)."""
    from planner import voice
    used, seen, turn = {**(mem.get("used") or {}), **shown(days or [], day)}, mem.get("offered") or {}, voice.turn(cfg or {}, days or [], day)
    pain = problem_turn(cfg, mem, days, day)
    return [e for *_, e in sorted(((pain is not None and bool(e.get("problem")) != pain, turn(e), seen.get(e["id"], 0), i, e) for i, e in enumerate(items())
                                     if not e.get("trial") and hooked(e) and used.get(e["id"]) in (None, day.isoformat()) and in_season(e, day)), key=lambda x: x[:4])]


def spots(e: dict, places: list[tuple], found: list[dict] | None, day: dt.date) -> list[tuple]:
    """Где показать шутку: [(цвет, мир, сцена | None)] — по очереди от дня, без случайности. Есть сцены (agents/scenes) —
    только в них, и шутка про сумку — только там, где сумка (scenes в bank.json)."""
    ok = {(a[1], a[2]) for a in places}
    if found:
        out = [(x["color"], x["world"], x) for x in found if (x["color"], x["world"]) in ok and x["id"] in (e.get("scenes") or [x["id"]])]
    else:
        out = [(a[1], a[2], None) for a in places]
    out = [x for x in out if not e.get("colors") or x[0] in e["colors"]]
    k = day.toordinal() % len(out) if out else 0
    return out[k:] + out[:k]


def opened(e: dict, places: list[tuple], found: list[dict] | None, state: dict, day: dt.date) -> list[tuple]:
    """Места шутки в день, когда ролик начинается с кошелька (planner/problem): [(цвет, мир, сцена, начало)]. Проблему показывает
    начало, поэтому чехол открывают в любой сцене из жизни, а не только там, где эта проблема видна."""
    openers = (state.get("openers") or []) if e.get("problem") else []
    if not openers or not found:
        return []
    days, mem = (state.get("used") or {}).get("days"), state.get("bank")
    here = spots({**e, "scenes": None}, places, problem.scenes(found), day)
    here = [x for x in here if not e.get("hand") or x[2]["id"] in e["scenes"]]                   # сцену назвали руками
    ways = [(*x, problem.match(openers, e, x[2]["id"], days, mem)) for x in here]
    return sorted((x for x in ways if x[3]), key=lambda x: problem.paired(x[3], x[2]["id"], days, mem))


def build(cfg: dict, state: dict, day: dt.date, e: dict, places: list[tuple], found: list[dict] | None = None,
          why: list[str] | None = None) -> tuple[dict, dict] | None:
    """Одна запись запаса в первом месте (цвет, мир, сцена), где она проходит все проверки кода. → (кандидат, сценарий). В день
    кошелька (state["openers"]) — сначала с ним."""
    # тестовые прогоны зритель не видел: шутка, которую только проверяли, не «похожа на прошлый ролик»
    old = [r for r in state["archive"] if r.get("origin") != "test"]
    for color, world, scene, op in (*opened(e, places, found, state, day), *((*x, None) for x in spots(e, places, found, day))):
        for line in filter(None, (e["inside"], e.get("inside_short"))):              # над чехлом бывает место только на одну строку
            c = raw({**e, "inside": line}, cfg, color, world, scene, op)
            errs, sc = chk.check(c, script(e, c, cfg, day), cfg, state["shots"], places, old)
            if not errs:
                return c, sc
            if why is not None:
                why.append(errs[0])
    return None


def where(allowed: list[tuple]) -> list[tuple[str, str, str]]:
    """Где завтра звучат шутки запаса: в тех же цветах и мирах, что и всё остальное, но без отдыха самого формата — каждая и так
    выходит один раз. 1.01: десять роликов подряд были из запаса, формат «отдыхал», и вместо вычитанной шутки ролик на 11 января
    получил «Creased wrappers / in your bag?» → «Magnet closure.»."""
    return list(dict.fromkeys((FORMAT, c, w) for _, c, w in allowed))


def offer(cfg: dict, state: dict, day: dt.date, allowed: list[tuple], n: int, found: list[dict] | None = None) -> list[tuple[dict, dict]]:
    """До n сценариев запаса, прошедших все проверки кода на этот день. found — сцены дня. → [(кандидат, сценарий)]."""
    places, out = [tuple(a) for a in allowed if a[0] == FORMAT], []
    if not places or n <= 0:
        return []
    line = queue(state.get("bank") or {}, day, (state.get("used") or {}).get("days"), cfg)
    if openers := state.get("openers"):                                        # день кошелька: сначала тексты о том, что в нём видно
        line.sort(key=lambda e: not (e.get("problem") and any(problem.suits(x, e) for x in openers)))
    for e in line:
        got = build(cfg, state, day, e, places, found)
        if got:
            out.append(got)
        if len(out) >= n:
            break
    return out


def choose(cfg: dict, state: dict, day: dt.date, name: str, scene: str | None = None) -> dict:
    """Сценарий, выбранный руками на этот день (agents/evening --pick), в названной сцене или в лучшей из неотдохнувших.
    Похожесть на прошлые ролики не проверяем — выбирал человек; остальные проверки кода те же. ValueError — почему нельзя."""
    from agents import scenes
    name, _, first_s = name.partition("+")                                     # «walletbends+wallet_bar»: первая секунда — это начало (planner/problem)
    e, op = next((x for x in items() if x["id"] == name), None), problem.get(first_s)
    if not e:
        raise ValueError(f"в запасе нет «{name}»")
    if first_s and not (op and first.on() and e.get("problem") and problem.suits(op, e)):
        raise ValueError(f"начала «{first_s}» нет" if not op else "правила первой секунды выключены" if not first.on() else
                         f"«{name}» — не о том, что видно в начале «{first_s}»")
    state = {**state, "openers": [op] if op else None}
    if scene:
        found = [x for x in scenes.ready(state["shots"], (state.get("used") or {}).get("days") or [], day) if x["id"] == scene]
        if not found:
            raise ValueError(f"сцена {scene} не собирается")
        e, places = {**e, "scenes": [scene], "hand": True}, [(FORMAT, x["color"], x["world"]) for x in found]
    else:
        places, found = anywhere(cfg, state, fm.last_color((state.get("used") or {}).get("days") or [], state["shots"], day), day)
    seen = [{**r, "hook": "", "caption_tt": ""} for r in state["archive"]]                     # развязка — всё равно не вчерашняя
    got = build(cfg, {**state, "archive": seen}, day, e, places, found, why := [])
    if not got or (op and not got[1].get("opener")):
        raise ValueError(f"«{name}» не встаёт" + (f" в сцену {scene}" if scene else " на кадры") + (" после кошелька" if op else "") + (f": {why[0]}" if why else ""))
    return got[1]


def anywhere(cfg: dict, state: dict, avoid: str | None, day: dt.date) -> tuple[list[tuple], list[dict]]:
    """Где формат запаса вообще собирается — для запасного выхода: без ротации форматов, но цвет — не вчерашний.
    → (места (формат, цвет, мир), сцены дня — пусто, если дубли глазами не просмотрены)."""
    from agents import scenes
    fmt, found = fm.catalogue(cfg)[FORMAT], []
    if scenes.on(cfg, state["shots"]):
        found = scenes.awake(state["shots"], (state.get("used") or {}).get("days") or [], day)
        found = [x for c in scenes.RU for x in scenes.fresh([y for y in found if y["color"] == c])]
    ok = scenes.places(found, {FORMAT: fmt}) or [(FORMAT, c, w) for c in ("cognac", "black") for w in fm.worlds_of(fmt)
                                                 if fm.feasible(state["shots"], FORMAT, fmt, c, w)[0]]
    return [a for a in ok if a[1] != avoid] or ok, found


def fallback(cfg: dict, state: dict, day: dt.date, out: dict, log: list[str]) -> dict:
    """Победителя нет — сценарий из запаса: лучший по оценке критика, если он их видел, иначе первый в очереди. В день кошелька
    хорошего с ним не нашлось — ролик обычный (бриф 01.01.2027, раздел 5)."""
    state = {**state, "openers": None}
    b = settings(cfg)
    if not b or not b.get("fallback") or out.get("winner"):
        return out
    rows = (out.get("critic") or {}).get("scores") or {}
    from agents import critic
    got = [c["script"] for c in out.get("candidates") or [] if c.get("passed") and (c.get("script") or {}).get("bank")]
    got.sort(key=lambda s: -critic.total(rows.get(s["id"]) or {}))
    got = [s for s in got if hooked(s) and not s.get("opener") and not critic.dull(rows.get(s["id"]))]
    if not got:
        opts = fm.options(cfg, state["shots"], state["used"].get("days", []), day, state.get("near"))
        places, found = anywhere(cfg, state, opts.get("avoid_color"), day)
        got = [s for _, s in offer(cfg, state, day, places, 1, found)]
    if not got:
        log.append("Запас сценариев: ни один не подошёл — утром шаблон daily_format")
        return out
    from planner import voice
    sc = voice.judged(got[0], rows.get(got[0]["id"]))          # критик его не видел — ролик без голоса
    log.append(f"Запас сценариев: победителя нет ({out.get('why') or '—'}) — берём «{sc['bank']}»: "
               + " → ".join(f"«{x['on_screen']}»" for x in sc["beats"] if x.get("on_screen")))
    return {**out, "winner": sc["id"], "script": sc, "from_bank": sc["bank"]}


def alternate(cfg: dict, state: dict, day: dt.date, sc: dict) -> dict:
    """Утром: вчера вышел ролик с чехлом того же цвета — тот же сценарий с чехлом другого цвета, без API (и шутка из
    запаса, и сценарий сценариста). Вечером вчерашнего ролика могло ещё не быть (запуск вручную, опоздание GitHub).
    Кадров другого цвета нет — сценарий как был."""
    prev = fm.last_color((state.get("used") or {}).get("days") or [], state["shots"], day)
    if prev is None or prev != sc.get("color"):
        return sc
    e = next((x for x in items() if x["id"] == sc.get("bank")), None)
    if not e:
        return chk.recolour(sc, cfg, state["shots"], "cognac" if prev == "black" else "black") or sc
    places, found = anywhere(cfg, state, prev, day)
    op = problem.of(sc)                                                        # кошелёк остаётся: он к любому чехлу
    got = build(cfg, {**state, "openers": [op] if op else None}, day, e, [a for a in places if a[1] != prev], found)
    return {**got[1], **{k: sc[k] for k in ("critic_scores", "novelty_score", "voice") if k in sc}} if got else sc


def spare(cfg: dict, state: dict, day: dt.date, sc: dict) -> dict | None:
    """Утром: сценарий дня может не встать на кадры или треки — другой из запаса того же цвета (до шаблона)."""
    b = settings(cfg)
    if not b or not b.get("fallback"):
        return None
    places, found = anywhere(cfg, state, None, day)
    two = offer(cfg, state, day, [a for a in places if a[1] == sc.get("color")], 1 + bool(sc.get("bank")), found)
    return next((s for _, s in two if s["bank"] != sc.get("bank")), None)


def remember(mem: dict, offered: list[str] | None, script: dict | None, day: dt.date) -> dict:
    """Память после запуска: кого предлагали критику, по какому сценарию выйдет ролик этого дня, начинается ли он с проблемы и с
    какого кошелька (planner/problem; пусто — с чехла)."""
    mem = {"used": dict(mem.get("used") or {}), "offered": dict(mem.get("offered") or {}), "problem": dict(mem.get("problem") or {}),
           **({"openers": dict(mem["openers"])} if mem.get("openers") else {})}
    if script:                                                         # и у сценариста бывает ролик с проблемы: по id его не узнать
        mem["problem"] = dict(sorted({**mem["problem"], day.isoformat(): bool(script.get("problem"))}.items())[-KEEP:])
        if script.get("opener") or mem.get("openers"):
            mem["openers"] = dict(sorted({**mem.get("openers", {}), day.isoformat(): script.get("opener") or ""}.items())[-KEEP:])
    for i in offered or []:
        mem["offered"][i] = mem["offered"].get(i, 0) + 1
    won = (script or {}).get("bank")
    for i in [i for i, d in mem["used"].items() if d == day.isoformat() and i != won]:
        del mem["used"][i]                                             # сценарий этого дня переписали — снова свободен
    if won:
        mem["used"][won] = day.isoformat()
    return mem
