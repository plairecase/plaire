"""Дубли, просмотренные глазами (22.12): точная карта кадров вместо ошибок автоматической разметки.

Карту «чехол закрыт / открывается / внутри видно» (qc/inside) и разметку планов считает дешёвая модель (Haiku).
Проверка по раскадровкам 22.12 нашла грубые ошибки: в 6796620381629818176.MP4 раскрытый чехол записан закрытым —
сценарий на 22.12 ставил под него «Shuts with a click»; в IMG_1948 чистое открытие коньячного чехла с презервативом
внутри записано как «вертят закрытый» — и ролики с коньяком открывались одними и теми же тремя дублями.

`qc/seen.json` — по имени исходника (id Диска в репозиторий не пишем):
- `spans` — [[с, по, буква], …] во времени исходника; буквы — qc/inside.CODE: n нет чехла, c закрыт,
  o открывают / закрывают, i открыт и внутри видно презерватив, e открыт, внутри не видно;
- `shut` — секунды, когда створка легла на магнит (до кадра): туда ставится щелчок (audio/live_click);
- `path` — [секунда, верх, низ чехла в сотых долях высоты кадра] каждые 0,5 с: куда можно ставить надпись и логотип;
- `pocket` — [секунда, x, y в сотых долях кадра] кармана с презервативами (у закрытого чехла — его середины): оттуда
  вылетают и туда уходят буквы надписей (planner/flight);
- `cuts` — планы по действиям (вместо кусков равной длины из индекса): start, end, vision — разметка поверх, frame,
  anchor, no_hook, note — как у кадров владельца (planner/picks.py);
- `who` — чьи руки и где: дубли с одной меткой в ролике можно ставить рядом (planner/story); `scene` — что в дубле
  происходит, по-английски: сценарист пишет надписи под настоящее действие (agents/writer).

Главнее автоматики, но не владельца: его кадры (config.owner_picks) и запреты (exclude_sources / exclude_ranges) — как были.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).with_name("seen.json")


@lru_cache(maxsize=1)
def takes() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {k: x for k, x in d.items() if not k.startswith("_")}


def who(name: str) -> str | None:
    """Чьи руки и какое место в дубле; None — глазами не размечен."""
    return (takes().get(name) or {}).get("who")


def letter(name: str, t: float) -> str | None:
    """Состояние чехла в момент t исходника; None — дубль или этот момент глазами не размечен."""
    for a, b, c in (takes().get(name) or {}).get("spans") or []:
        if a - 1e-6 <= t < b + 1e-6:
            return c
    return None


def states(name: str, ts: list[float]) -> str | None:
    """Буквы для моментов ts; None — хотя бы один не размечен (тогда — автоматическая карта)."""
    out = [letter(name, t) for t in ts]
    return None if not out or None in out else "".join(out)


def shuts(name: str) -> list[float] | None:
    """Секунды исходника, когда чехол закрылся на магнит; None — дубль глазами не размечен. Нет точных отметок
    (`shut`) — граница «открывают / закрывают → закрыт» после открытого чехла."""
    t = takes().get(name)
    if not t:
        return None
    if t.get("shut") is not None:
        return [float(x) for x in t["shut"]]
    out, was = [], None
    for a, _, c in t.get("spans") or []:
        if c == "c" and was == "open":
            out.append(float(a))
        was = {"c": "shut", "i": "open", "e": "open"}.get(c, was)
    return out


def opens(name: str) -> list[float] | None:
    """Секунды исходника, когда створка отрывается от магнита: задом наперёд (луп) это и есть закрытие."""
    t = takes().get(name)
    if not t:
        return None
    sp = t.get("spans") or []
    return [float(q[0]) for p, q in zip(sp, sp[1:]) if p[2] == "c" and q[2] in "oie"]


def span(name: str, a: float, b: float) -> tuple[float, float] | None:
    """Верх и низ чехла (доли высоты кадра 9:16) за весь кусок [a, b] исходника — по пути, снятому глазами; None —
    дубль так не размечен или чехла в куске нет. Замер по цвету ошибается, когда чёрный чехол снят на чёрной сумке
    (IMG_2007), а рамка плана — одна на весь план, хотя чехол за это время уходит на полкадра."""
    path = (takes().get(name) or {}).get("path") or []
    pts = [x for x in path if a <= x[0] <= b]
    for t in (a, b):                                     # на краях куска — между соседними отметками
        for p, q in zip(path, path[1:]):
            if p[0] <= t <= q[0] and q[0] - p[0] <= 0.75:
                k = (t - p[0]) / (q[0] - p[0])
                pts.append([t, p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k])
    return (round(min(x[1] for x in pts) / 100, 3), round(max(x[2] for x in pts) / 100, 3)) if pts else None


def pocket(name: str, t: float, near: float = 0.8) -> tuple[float, float] | None:
    """Где в кадре карман раскрытого чехла (или середина закрытого), доли кадра 9:16, в момент t исходника: между
    соседними отметками — по прямой, за крайними — не дальше near с. None — не отмечено."""
    q = (takes().get(name) or {}).get("pocket") or []
    if not q or not q[0][0] - near <= t <= q[-1][0] + near:
        return None
    t = min(max(t, q[0][0]), q[-1][0])
    for a, b in zip(q, q[1:]):
        if a[0] <= t <= b[0]:
            if b[0] - a[0] > 2 * near + 1.0 and near < min(t - a[0], b[0] - t):
                return None                              # между далёкими отметками чехол мог уйти куда угодно
            k = (t - a[0]) / (b[0] - a[0])
            return round((a[1] + (b[1] - a[1]) * k) / 100, 4), round((a[2] + (b[2] - a[2]) * k) / 100, 4)
    return round(q[0][1] / 100, 4), round(q[0][2] / 100, 4)


def _ts(shot: dict, n: int | None = None) -> list[float]:
    """Моменты кадров карты плана (4 к/с, середины шагов), не дальше конца плана."""
    from qc import inside
    a, b, step = float(shot["start"]), float(shot["end"]), 1.0 / inside.FPS
    n = n or max(1, round((b - a) * inside.FPS))
    return [round(min(a + (i + 0.5) * step, b - 1e-3), 3) for i in range(n)]


def labeler(name: str, shot: dict):
    """Замена модели разметки в inside.scan: кадры → буквы из seen.json; None — дубль не размечен."""
    if states(name, _ts(shot)) is None:
        return None

    return lambda frames: states(name, _ts(shot, len(frames)))


def entry(name: str, shot: dict, e: dict | None) -> dict | None:
    """Запись карты плана с буквами, проверенными глазами; дубль не размечен — запись как была."""
    from qc import inside
    st = states(name, _ts(shot, len(e["st"]) if e and e.get("st") else None))
    if st is None:
        return e
    base = dict(e or {"v": inside.VERSION, "fps": inside.FPS, "a": round(float(shot["start"]), 3), "flow": []})
    base.update(st=st, full=[1.0 if c == "i" else 0.0 for c in st], crop=[None] * len(st), by="eye")
    return base


def labels(st: str, fps: int, was: dict) -> dict:
    """Разметка плана по буквам его кадров: что было в начале и в конце, действие, видно ли, что внутри."""
    on = [c for c in st if c != "n"]
    if not on:
        return {"case_visible_ratio": 0.0, "shows_inside": False}
    firm = [c in "ie" for c in on if c != "o"]               # открыт / закрыт, без переходных кадров

    def state(c: str, near: bool | None, first: bool) -> str:
        """c — крайняя буква; near — открыт ли чехол в ближайшем непереходном кадре."""
        if c != "o":
            return "closed" if c == "c" else "open"
        return "opening" if bool(near) == first else "closing"       # начало: дальше открыт → открывают; конец — наоборот
    change = next((("open" if b else "close") for a, b in zip(firm, firm[1:]) if a != b), None)
    act = was.get("action")
    if change or "o" in (on[0], on[-1]):
        change = change or ("open" if not firm or firm[0] == (on[0] == "o") else "close")
        act = change
    elif act in ("open", "close"):
        act = "rotate"
    return {"start_state": state(on[0], firm[0] if firm else None, True),
            "end_state": state(on[-1], firm[-1] if firm else None, False), "action": act,
            "shows_inside": sum(c == "i" for c in st) >= max(fps * 0.75, 0.3 * len(on)),
            "case_visible_ratio": round(len(on) / len(st), 2)}


def relabel(shots: list[dict]) -> int:
    """Разметка планов просмотренных дублей — по проверенным буквам (кадры владельца не трогаем). → сколько исправлено."""
    n = 0
    for s in shots:
        sh = s["shot"]
        if sh.get("owner_pick") or sh.get("eye"):
            continue
        st = states(s["file"]["name"], _ts(sh))
        if st is None:
            continue
        from qc import inside
        old = sh.get("vision") or {}
        new = {**old, **labels(st, inside.FPS, old)}
        if new != old:
            s["shot"] = {**sh, "vision": new}
            n += 1
    return n


def cuts(f: dict, ok=lambda base: True, banned=()) -> list[dict] | None:
    """Планы по действиям для дубля f (запись индекса) в формате load_shots; None — для дубля их нет.
    ok(base) — годность по резкости и пересвету у ближайшего плана индекса; banned — запрещённые куски [(с, по)]."""
    from planner.picks import base_shot
    from qc import inside
    rows = (takes().get(f["name"]) or {}).get("cuts")
    if not rows:
        return None
    D = float((f.get("probe") or {}).get("duration") or 0)
    out = []
    for p in rows:
        a, b = max(0.0, float(p["start"])), min(D, float(p["end"])) if D else float(p["end"])
        if b - a < 1.0 or any(a < y and x < b for x, y in banned):
            continue
        base = base_shot(f, a, b)
        if not base or not ok(base):
            continue
        shot = {"id": f"{f['id']}#{a:.2f}-{b:.2f}", "start": round(a, 3), "end": round(b, 3), "dur": round(b - a, 3),
                "metrics": dict(base.get("metrics") or {}), "eye": True, "anchor": p.get("anchor"),
                "frame": p.get("frame"), "no_hook": bool(p.get("no_hook"))}
        was = {**(base.get("vision") or {}), "focus_ok": True, "vision_error": None}
        st = states(f["name"], _ts(shot))
        shot["vision"] = {**was, **(labels(st, inside.FPS, was) if st else {}), **(p.get("vision") or {})}
        out.append({"shot": shot, "file": f})
    return out
