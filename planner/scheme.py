"""Схемы ролика: с чего он начинается.

Владелец 01.01 («Начинай с 1,2,3») согласился на третий пункт разбора: «Почти все ролики идут одинаково: закрыт → открыт →
закрыт → логотип… Сделал бы 2–3 разные схемы». Дальше хука история та же — один чехол, внутри два, щелчок, логотип
(planner/story); меняется начало:

* open  — как всегда: руки открывают закрытый чехол;
* taken — чехол достают: рука идёт в карман или в сумку, чехол появляется, а открывают его уже во втором плане — тот же
          дубль дальше. Так виден ответ на вопрос «где их носить»;
* shown — первый кадр уже показывает раскрытый чехол и два презерватива, дальше руки закрывают его.

Какой дубль на что годится, размечено глазами: qc/seen.json → openings. План такого начала (shot["scheme"]) берёт только
сценарий своей схемы — остальным подборам его как будто нет.

config.json → schemes: enabled — для роликов дня (с 01.01.2027, владелец: «Включить новое»), preview — в пробах (planner/trial).
"""
from __future__ import annotations

from planner import first
from qc import inside, seen

OPEN, TAKEN, SHOWN = "open", "taken", "shown"
STATE = {"on": False, "rest_days": 0}
OUT_S = (0.25, 0.9)          # taken: от первого кадра до чехла в кадре — рука успевает войти в карман, но не тянет
OUT_BEST = 0.5
OLDEST = 3                   # отдыхают все сцены — из стольких самых давних выбирают цвет и текст
LIFT_S = (0.15, 0.9)         # taken: сколько во втором плане видно, как чехол открывают, до «внутри видно»
WINDOW = {TAKEN: 4.0}        # «внутри видно» ≥ 1 с — в первые столько секунд: сначала чехол ещё надо достать
SAME = 6.0                   # shown: закрывают руки, которые подходят к первому плану (openings: then)
NOTES = {
    TAKEN: ("The video is one action in time order on purpose: first a hand takes the case out of a pocket or a bag — in the very first "
            "frames the case is not out yet, that is the hook; then the same hands open it and two condoms are visible inside; then it is "
            "closed with a click{scene}; a packshot of the closed case carries the logo. Do not ask for the case in frame 1, and do not fail "
            "first_frame_explains_product, one_location, one_colour or shots_feel_continuous for it. "),
    SHOWN: ("The video starts with the answer on purpose: a close-up of the open case with two condoms on a plain studio table, then hands "
            "hold the same open case and close it with a click, then a packshot of the closed case carries the logo. The change from the "
            "table to the hands is intended: do not fail one_location, one_colour or shots_feel_continuous for it, and do not ask for the "
            "opening of the case. "),
}


def use(cfg: dict, trial: bool = False) -> bool:
    """Включить схемы для этого запуска: config.schemes.enabled, а в пробе — и preview."""
    c = (cfg or {}).get("schemes") or {}
    STATE["on"] = bool(c.get("enabled") or (trial and c.get("preview")))
    STATE["rest_days"] = int(c.get("rest_days") or 0)
    return STATE["on"]


def on() -> bool:
    return bool(STATE["on"])


def rest_days(usual: int) -> int:
    """Сколько дней не начинать ролик с той же съёмки (владелец 01.01: «не повторял начало две недели»)."""
    return max(usual, STATE["rest_days"]) if on() else usual


def awake(found: list[dict]) -> list[dict]:
    """Сцены дня (agents/scenes.ready), с которых ролик давно не начинался. Чёрных начал меньше, чем коньячных: если весь цвет
    отдыхает, цвет через день уступает — повтор начала заметнее. Отдыхают все (1.01 годных начал 11, а отдых — 14 дней) —
    OLDEST самых давних: иначе ради цвета через день брали сумку недельной давности, когда машина стояла две недели."""
    if not on():
        return found
    got = [x for x in found if not x["rest"] and x["joined"]]
    if first.on():                                            # в хуке — съёмка из жизни, перчатки — раз в неделю
        got = first.awake(found, got, OLDEST)
    return got or sorted((x for x in found if x["joined"]), key=lambda x: -(x.get("age") or 0))[:OLDEST] or found


def of(script: dict | None) -> str:
    return str((script or {}).get("scheme") or OPEN)


def plain(shots: list[dict]) -> list[dict]:
    """Планы для обычного подбора: начала других схем — не его."""
    return [s for s in shots or [] if not s["shot"].get("scheme")]


def heads(shots: list[dict], kind: str) -> list[dict]:
    """Планы, с которых начинается ролик этой схемы."""
    return [s for s in shots or [] if s["shot"].get("scheme") == kind and s["shot"].get("inside")]


def window(script: dict | None) -> float:
    return WINDOW.get(of(script), inside.WINDOW)


def note(script: dict | None, scene: str | None = None) -> str | None:
    """Режиссёру: что задумано в ролике этой схемы; None — обычная."""
    t = NOTES.get(of(script))
    return t.format(scene=f" in a rendered 3D scene of the same case: {scene}" if scene else "") if t else None


def speed(s: dict, x: float, a: float) -> float:
    """Во сколько раз план идёт быстрее снятого: на столе чехол крутится медленно — ролик с такого не начинают. Больше, чем
    кадров в дубле, не берём."""
    m = s["shot"].get("mark") or {}
    return round(max(1.0, min(float(m.get("speed") or 1.0), (m["hook"][1] - x) / a)), 3) if m else 1.0


def _still(s: dict, x: float, a: float, relaxed: bool) -> bool:
    """Хук без движения (те же ворота, что у обычного)."""
    from planner.story import NUDGE_S
    v = speed(s, x, a)
    flows = [(inside.hook_flow(s["shot"], x + n, a * v) or 0.0) * v for n in (0.0, NUDGE_S)]
    return not (relaxed or all(f >= inside.FLOW_MIN for f in flows))


def _grid(lo: float, hi: float, step: float = 0.1) -> list[float]:
    return [round(lo + step * k, 3) for k in range(int(max(-1.0, hi - lo) / step + 1e-6) + 1)] if hi >= lo - 1e-6 else []


def starts(kind: str, b1: dict, s: dict, a: float, relaxed: bool) -> list[tuple[float, float]]:
    """Начала хука длиной a в плане s. → [(оценка, начало)], лучшие первыми."""
    from planner import story
    m, out = s["shot"]["mark"], []
    lo, hi = m["hook"]
    least, most, best = (*OUT_S, OUT_BEST) if not first.on() else (0.0, first.get("taken_out_by_s"), 0.0)   # первая секунда: чем раньше чехол в руке
    for x in sorted({*_grid(lo, hi - a), *([round(hi - a, 3)] if first.on() and hi - a >= lo else [])}):
        if not story._true(b1, s, x, a) or _still(s, x, a, relaxed):
            continue
        st = story._states(s, x, a)
        if kind == TAKEN:
            wait = m["out"] - x
            if least - 1e-6 <= wait <= most + 1e-6 and not set(st) & set("ie"):
                out.append((-1.5 * abs(wait - best), x))
        elif st and set(st) == {"i"}:
            v = speed(s, x, a)                                                              # чехол живее — начало сильнее
            out.append((0.08 * v * (inside.hook_flow(s["shot"], x, a * v) or 0.0), x))
    return sorted(out, reverse=True)[:6]


def middles(kind: str, b2: dict, h: dict, xa: float, da: float, e: dict, xc: float, db: float) -> list[tuple[float, dict, float]]:
    """Второй план длиной db: taken — тот же дубль дальше, чехол открывают и видно, что внутри; shown — руки, которые сейчас
    закроют чехол, — прямо перед закрытием. xa, da — начало и длина хука, xc — где начинается закрытие. → [(оценка, план, начало)]."""
    from planner import story
    if kind == SHOWN:
        x, share = round(xc - db, 3), None
        if story._in(e, x, db) and story._true(b2, e, x, db):
            share = story._open_at(e, x, db, True)
        return [] if share is None else [(0.6 * share, e, x)]
    (go, see, off), end = h["shot"]["mark"]["open"], xa + da
    out, same = [], seen.base(e["file"]["id"]) == seen.base(h["file"]["id"]) and not e.get("lib3d")
    for x in _grid(max(end, see - LIFT_S[1]), see - LIFT_S[0], 0.05):
        if da + max(0.0, see - x) + inside.MIN_RUN > WINDOW[TAKEN]:           # «внутри» не успеют показать вовремя
            continue
        if x + db > min(off, xc + story.LAP_S / 2 if same else off) + 1e-6 or not story._in(h, x, db) or not story._true(b2, h, x, db):
            continue
        out.append((-0.8 * abs(go - 0.1 - x), h, x))                                       # створка пошла почти сразу после склейки
    return sorted(out, key=lambda o: -o[0])[:4]


def closing(s: dict, b3: dict, dc: float, ib: float) -> tuple[float, float, float] | None:
    """Одно закрытие из 3D-сцены: «внутри» уже показали руки. → (оценка, начало, щелчок)."""
    from planner import story
    from qc import claims
    _, e = s["lib3d"]
    t, fin, out = float(e["shut"]), s["shot"]["end"], []
    if not all(claims.three_ok(c, str(e.get("shot"))) for c in claims.claims(story._text(b3))):
        return None
    for k in range(1, int(2 * story.BEFORE_S[1] / ib) + 1):
        lead = k * ib / 2
        x = t - lead
        if lead >= 0.6 and dc - lead >= story.AFTER_S - 1e-6 and x >= 0 and x + dc <= fin + 1e-6:
            out.append((-0.7 * abs(lead - 1.0) - 0.6 * max(0.0, 1.3 - (dc - lead)) - 0.5 * (k % 2), round(x, 3), t))
    return max(out, default=None)


def joined(kind: str, h: dict, e: dict) -> str:
    """Чем закрытие e продолжает начало h. У shown первый план — чехол на столе, без рук и без места: годятся любые руки."""
    from planner import story
    return "studio" if kind == SHOWN and not e.get("lib3d") else story.link(h, e)


def fond(kind: str, h: dict, e: dict) -> float:
    """Руки, которые стоит взять после этого начала (разметка: then)."""
    return SAME * (kind == SHOWN and seen.who(e["file"]["name"]) in (h["shot"]["mark"].get("then") or ()))


__all__ = ["OPEN", "TAKEN", "SHOWN", "use", "on", "rest_days", "awake", "of", "plain", "heads", "window", "note", "starts", "middles", "closing", "joined", "fond"]
