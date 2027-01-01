"""Дубли, просмотренные глазами (22.12): точная карта кадров вместо ошибок автоматической разметки.

Карту «чехол закрыт / открывается / внутри видно» (qc/inside) и разметку планов считает дешёвая модель (Haiku).
Проверка по раскадровкам 22.12 нашла грубые ошибки: в 6796620381629818176.MP4 раскрытый чехол записан закрытым —
сценарий на 22.12 ставил под него «Shuts with a click»; в IMG_1948 чистое открытие коньячного чехла с презервативом
внутри записано как «вертят закрытый» — и ролики с коньяком открывались одними и теми же тремя дублями.

`qc/seen.json` — по имени исходника (id Диска в репозиторий не пишем):
- `spans` — [[с, по, буква], …] во времени исходника; буквы — qc/inside.CODE: n нет чехла, c закрыт,
  o открывают / закрывают, i открыт и внутри видно презерватив, e открыт, внутри не видно;
- `shut` — секунды, когда створка легла на магнит (до кадра): туда ставится щелчок (audio/live_click);
- `hand` — [[с, по], …]: пальцы лежат на резинке поверх презервативов; один и тот же жест дважды подряд не показываем
  (planner/story): нужно дублям, которые идут и вперёд, и задом наперёд;
- `path` — [секунда, верх, низ чехла в сотых долях высоты кадра] каждые 0,5 с: куда можно ставить надпись и логотип;
- `cuts` — планы по действиям (вместо кусков равной длины из индекса): start, end, vision — разметка поверх, frame,
  anchor, no_hook, note — как у кадров владельца (planner/picks.py);
- `who` — чьи руки и где: дубли с одной меткой в ролике можно ставить рядом (planner/story); `scene` — что в дубле
  происходит, по-английски: сценарист пишет надписи под настоящее действие (agents/writer).
- `hidden` — [[с, по], …]: чехол открыт, но пальцы закрыли презервативы почти целиком; строка про содержимое ждёт, пока их
  видно (planner/lines, владелец 01.01 «Делай 3,4 пункт»: слова точно под кадр);
- `back` — кусок [from, to] дубля, который можно пустить задом наперёд («сделай reverse и будет самое то», владелец 21.12):
  закрытие становится открытием, открытие — закрытием. Для монтажа это ещё один дубль, `<имя>~rev.mp4`, со своим
  временем (от конца куска); shut — секунды исходника, когда створка отходит от магнита (задом наперёд — ложится на него).
  24.12: чёрный чехол открывают только в двух дублях, и каждый возвращался через четыре дня.
- `slow` — секунды [from, to], которые дубль, снятый на 60 к/с, идёт медленнее (speed): кадры настоящие, промежуточных никто
  не рисует. Такой дубль — `<имя>~slow.mp4`, у него своё время, и в монтаж он идёт вместо обычного; у куска задом наперёд
  (back: slow) имя прежнее. Все отметки — в секундах исходника. 25.12: у фонтана чехол открывали и закрывали так быстро,
  что открытие попадало на 1,5 с ролика. Кусков может быть несколько — списком (27.12: дубль на 6 с, после щелчка чехол
  виден полсекунды).
- `fps` — с какой частотой снято: от 50 к/с раскрытие и закрытие могут идти плавным замедлением (ease, владелец 01.01 «Делай 3,4
  пункт»); включает config.slowmo.smooth, в пробах — «:smooth» (planner/trial).
- `zero` — [с, по]: с какой по какую секунду исходника ролик можно начинать с этого дубля в режиме первой секунды (planner/first): на
  таком первом кадре понятно, что это за вещь и что её открывают; у куска задом наперёд — внутри back.
- `things` — доля высоты, где сверху начинаются вещи: край монитора, флаконы; надпись заканчивается выше (planner/story).

- `openings` — начала других схем ролика (planner/scheme): scheme, start, end — план; hook [с, по] — где может стоять хук;
  out — чехол показался из кармана, hit — вышел целиком, open [створка пошла, видно внутри, закрывают] (taken); then — чьи
  руки закрывают его дальше, speed — во сколько раз быстрее снятого, не больше (shown); stage — что видно под строками. В обычный подбор эти планы не идут;
- `dur` — длина файла, с: по ней видно, что это тот самый дубль, а не чужой с таким же именем.

Главнее автоматики, но не владельца: его кадры (config.owner_picks) и запреты (exclude_sources / exclude_ranges) — как были.
Дубли, которых здесь нет, описывает модель (qc/look, 25.12): learn(индекс) кладёт её описания рядом, в том же виде.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).with_name("seen.json")
REV = "~rev"                 # хвост имени и id дубля задом наперёд, как у кадров владельца (planner/picks.REV)
PAD = 0.1                    # запас файла задом наперёд по краям куска, с
SLOW = "~slow"               # хвост имени дубля с замедлением; id — тот же: это тот же дубль, а не ещё один
AWAY_S = 2.4                 # чехол после щелчка убирают из кадра не позже — это одно действие с закрытием


def base(name: str) -> str:
    """Имя (или id) исходника, из которого сделан дубль задом наперёд или с замедлением; у обычного дубля — оно же."""
    return str(name).split(REV)[0].split(SLOW)[0]


Ramps = tuple[tuple[float, float, float], ...]


def ramps(s: dict | list) -> Ramps:
    """Запись slow — один кусок или несколько — по порядку времени: (с, по, скорость)."""
    return tuple(sorted((float(x["from"]), float(x["to"]), float(x["speed"])) for x in (s if isinstance(s, list) else [s])))


EASE: bool | None = None     # плавное замедление: None — как в config.slowmo.smooth; smooth(True) — в этом запуске
EASE_FPS, EASE_V = 50.0, 0.5                 # снято от стольких к/с — вдвое медленнее без дорисовки: ролик 30 к/с берёт каждый кадр
IN_S, OUT_S, GRID_S = 0.2, 0.3, 1 / 30       # с исходника: замедляется, возвращается; шаг, на котором меняется скорость
REVEAL_S = (-0.05, 0.3)      # раскрытие: медленно с этого до этого от секунды, когда стало видно
FALL_S, TOUCH_S = 0.4, 0.05  # закрытие: створка падает медленно, а магнит схватывает обычным ходом — щелчок остаётся резким
LID_S, PRESS_S = 3.0, 0.3    # створка этого щелчка легла не раньше, чем за столько до него; дольше её прижимать — уже пауза


def smooth(on: bool | None) -> None:
    """Включить или выключить плавное замедление в этом запуске (до загрузки дублей); None — как в настройках."""
    global EASE
    EASE = on
    takes.cache_clear()


def easing() -> bool:
    if EASE is not None:
        return EASE
    cfg = json.loads((FILE.parents[1] / "config.json").read_text(encoding="utf-8"))
    return bool((cfg.get("slowmo") or {}).get("smooth"))


def ease(t: dict) -> list[dict]:
    """Плавное замедление дубля t (время — его, до замедления): на раскрытии, на падении створки и там, где кусок и так идёт
    медленнее (slow). Скорость меняется ступеньками по два кадра съёмки — на глаз непрерывно. → куски slow."""
    holds = [(a, b, IN_S, OUT_S, v) for a, b, v in (ramps(t["slow"]) if t.get("slow") else ())]
    sp, end = t["spans"], float(t["spans"][-1][1])
    holds += [(float(b[0]) + REVEAL_S[0], float(b[0]) + REVEAL_S[1], IN_S, OUT_S, EASE_V) for a, b in zip(sp, sp[1:]) if a[2] == "o" and b[2] == "i"]
    lid = [(float(a), float(b)) for a, b in t.get("lid") or []]
    for x in t.get("shut") or []:
        fall = next((float(a) for a, b, c in sp if c == "o" and a < x <= b + 0.3), None)
        own = [(a, b) for a, b in lid if x - LID_S <= a < x]
        if own:                                               # створка ложится раньше, до щелчка её только прижимают:
            a, b = own[-1]                                    # прижимают долго — и замедленное падение, и щелчок в план
            holds += [(a, b, IN_S / 2, IN_S / 2, EASE_V)] if x - b <= PRESS_S else []           # не войдут: идёт как снято
            continue
        if fall is not None and x - TOUCH_S - max(fall, x - FALL_S) >= 0.1:
            holds.append((max(fall, x - FALL_S), x - TOUCH_S, IN_S, TOUCH_S, EASE_V))

    def speed(x: float) -> float:
        out = 1.0
        for a, b, i, o, v in holds:
            k = min(1.0, max(0.0, (x - a + i) / i if x < a else (b + o - x) / o if x > b else 1.0))
            out = min(out, 1 - (1 - v) * k * k * (3 - 2 * k))
        return out
    got: list[list[float]] = []
    for n in range(int(end / GRID_S)):
        a, b = n * GRID_S, (n + 1) * GRID_S
        v = round(speed((a + b) / 2), 2)
        if got and got[-1][2] == v:
            got[-1][1] = b
        else:
            got.append([a, b, v])
    return [{"from": round(a, 4), "to": round(b, 4), "speed": v} for a, b, v in got if v < 0.99]


def _eased(t: dict, fps: float) -> dict:
    """Описание дубля с плавным замедлением, если оно включено и снято достаточно часто."""
    s = ease(t) if easing() and fps >= EASE_FPS and t.get("spans") else []
    return {**t, "slow": s} if s else t


def slowed(name: str) -> Ramps | None:
    """Замедленные куски — (с, по, скорость) в секундах дубля до замедления; None — дубль идёт как снят."""
    s = (takes().get(name) or {}).get("slow") if base(name) != str(name) else None
    return ramps(s) if s else None


def _later(x: float, s: Ramps | None) -> float:
    """Секунда дубля до замедлений s → после них."""
    return x + sum((min(x, b) - a) * (1 / v - 1) for a, b, v in s or () if x > a)


def _sooner(t: float, s: Ramps | None) -> float:
    """Обратно: секунда замедленного дубля → того же дубля до замедления."""
    for a, b, v in s or ():
        if t <= a:
            break
        t = a + (t - a) * v if (t - a) * v <= b - a else t - (b - a) * (1 / v - 1)
    return t


def pace(name: str, t: float) -> float:
    """С какой скоростью от снятой идёт дубль в секунду t (его собственную): 1 — как снят."""
    s = slowed(name)
    return next((v for a, b, v in s or () if _later(a, s) < t < _later(b, s)), 1.0)


def as_take(name: str, x: float) -> float:
    """Секунда исходника → секунда дубля name (у обычного — та же)."""
    of = (takes().get(name) or {}).get("of")
    return round(_later(of[1] - x if of else x, slowed(name)), 4)


def as_source(name: str, t: float) -> float:
    """Секунда дубля name → секунда исходника, из которого он сделан (у обычного — та же)."""
    of, x = (takes().get(name) or {}).get("of"), _sooner(t, slowed(name))
    return round(of[1] - x if of else x, 4)


def _backwards(t: dict) -> dict:
    """Описание куска `back` дубля t задом наперёд: время — от его конца, соседние состояния меняются местами."""
    b = t["back"]
    lo, hi = max(0.0, float(b["from"]) - PAD), float(b["to"]) + PAD
    at = lambda x: round(hi - x, 3)                                                                       # noqa: E731
    out = {"of": [lo, hi], "who": t.get("who"), "scene": b["scene"], "stage": b.get("stage") or {},
           "spans": [[at(min(z, hi)), at(max(a, lo)), c] for a, z, c in reversed(t["spans"]) if a < hi and lo < z],
           "shut": [at(x) for x in reversed(b.get("shut") or [])],
           **{k: [[at(min(z, hi)), at(max(a, lo))] for a, z in reversed(t.get(k) or []) if a < hi and lo < z] for k in ("hand", "hidden")},
           "path": [[at(x), y0, y1] for x, y0, y1 in reversed(t.get("path") or []) if lo <= x <= hi],
           "cuts": [{"start": at(b["to"]), "end": at(b["from"]), "note": b.get("note"), "vision": b.get("vision") or {}}]}
    s = b.get("slow")
    out = _eased({**out, **({"slow": {**s, "from": at(s["to"]), "to": at(s["from"])}} if s else {})}, float(t.get("fps") or 0))
    return _slower(out) if out.get("slow") else out


def _slower(t: dict) -> dict:
    """Описание дубля с замедлением: те же отметки, секунды — его собственные."""
    s = ramps(t["slow"])
    at = lambda x: round(_later(float(x), s), 3)                                                           # noqa: E731
    path = []
    for p, q in zip(t.get("path") or [], [*(t.get("path") or [])[1:], None]):
        path.append([at(p[0]), p[1], p[2]])
        if q and at(q[0]) - at(p[0]) > 0.75:                  # span читает путь между отметками не дальше 0,75 с
            path.append([at((p[0] + q[0]) / 2), (p[1] + q[1]) / 2, (p[2] + q[2]) / 2])
    return {**{k: x for k, x in t.items() if k != "back"},
            "spans": [[at(a), at(b), c] for a, b, c in t["spans"]], "path": path,
            **({"shut": [at(x) for x in t["shut"]]} if t.get("shut") is not None else {}),
            **{k: [[at(a), at(b)] for a, b in t[k]] for k in ("hand", "hidden", "lid") if t.get(k)},
            "cuts": [{**c, "start": at(c["start"]), "end": at(c["end"])} for c in t.get("cuts") or []]}


@lru_cache(maxsize=1)
def _eye() -> dict:
    """Просмотренное глазами — файл репозитория."""
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {k: x for k, x in d.items() if not k.startswith("_")}


AUTO: dict[str, dict] = {}   # новые дубли, которые посмотрела модель (qc/look): описания лежат в индексе на Диске


def _same(t: dict | None, f: dict) -> bool:
    """Описание t снято с этого самого файла (запись индекса f)? У другого телефона свой IMG_2007.MOV — длина другая."""
    D = float((f.get("probe") or {}).get("duration") or 0)
    return bool(t) and (not t.get("dur") or not D or abs(float(t["dur"]) - D) <= 0.2)


def mine(f: dict) -> bool:
    """Просмотрен ли этот файл глазами."""
    return _same(_eye().get(f.get("name")), f)


def alien(f: dict) -> bool:
    """Под именем этого файла описан другой: планы и надписи встали бы не туда — в монтаж не берём, пока не переименуют."""
    t = takes().get(f.get("name"))
    return bool(t) and not _same(t, f)


def learn(index: dict | None) -> int:
    """Описания новых дублей из индекса — к просмотренным глазами; глаза главнее. → сколько дублей описала модель."""
    files = [f for f in ((index or {}).get("files") or {}).values() if not f.get("deleted")]
    eyes, got = {f["name"] for f in files if mine(f)}, {}
    for f in files:
        take = (f.get("look") or {}).get("take")
        if f["name"] not in eyes and (take or f["name"] in _eye()):
            got[f["name"]] = take or {}                      # прежний дубль с этим именем удалён — его описание не годится
    if got != AUTO:
        AUTO.clear()
        AUTO.update(got)
        getattr(takes, "cache_clear", lambda: None)()
    return sum(bool(x) for x in got.values())


def auto(name: str) -> bool:
    """Дубль описала модель: никто его ещё не смотрел."""
    return bool(AUTO.get(base(name)))


@lru_cache(maxsize=1)
def takes() -> dict:
    out = {**_eye(), **AUTO}
    return {**out, **{f"{k}{REV}.mp4": _backwards(x) for k, x in out.items() if x.get("back")},
            **{f"{k}{SLOW}.mp4": _slower(x) for k, x in ((k, _eased(x, float(x.get("fps") or 0))) for k, x in out.items()) if x.get("slow")}}


def who(name: str) -> str | None:
    """Чьи руки и какое место в дубле; None — глазами не размечен."""
    return (takes().get(name) or {}).get("who")


def hands(name: str) -> list[tuple[float, float]]:
    """Секунды дубля, когда пальцы лежат поверх презервативов."""
    return [(float(a), float(b)) for a, b in (takes().get(name) or {}).get("hand") or []]


def sees(name: str, t: float) -> bool | None:
    """Видны ли в секунду t дубля презервативы: чехол открыт и пальцы их не закрыли. None — дубль глазами не размечен."""
    c = letter(name, t)
    return None if c is None else c == "i" and not any(float(a) <= t < float(b) for a, b in (takes().get(name) or {}).get("hidden") or [])


def falls(name: str, t: float) -> tuple[float, float] | None:
    """Когда ложится створка, если до щелчка t её потом ещё прижимают (qc/seen: lid). Только при плавном замедлении."""
    lid = (takes().get(name) or {}).get("lid") or [] if easing() else []
    return next(((float(a), float(b)) for a, b in lid if t - LID_S <= a < t), None)


def about(name: str) -> str:
    """Что в дубле снято, по-английски: место, действие под каждой строкой, сцена (suits — о чём она, а не что в кадре). По этим
    словам видно, есть ли в кадре вещь, которую называет надпись (qc/claims.absent); пусто — не описан."""
    t = takes().get(name) or {}
    told = [t.get("scene"), *((t.get("stage") or {}).get(k) for k in ("place", "spot", "open", "inside", "shut")),
            *((m.get("stage") or {}).get(k) for m in t.get("openings") or [] for k in ("place", "open", "inside"))]
    return " ".join(x for x in told if x)


def things(name: str) -> float | None:
    """Верх вещей, которые лежат в кадре под надписью, доля высоты кадра. None — таких нет."""
    return (takes().get(name) or {}).get("things")


def as_shot(name: str, a: float, b: float) -> tuple[str, float, float]:
    """Кусок [a, b] дубля → имя исходника и секунды в нём: у дубля задом наперёд время идёт от конца, у замедленного — своё."""
    return (base(name), *(round(x, 3) for x in sorted((as_source(name, a), as_source(name, b)))))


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


def away(name: str, t: float) -> float | None:
    """Чехол закрыли в t и сразу убирают — в сумку, в карман: секунда, когда его уже не видно (конец действия, до него и надо
    показывать). Или ещё поворачивают логотипом к камере — секунда, когда его уже успели прочесть (done). None — остаётся в
    руках как есть или убирают нескоро."""
    take = takes().get(name) or {}
    sp, done = take.get("spans") or [], take.get("done")
    if done and t < done:
        return float(done)
    return next((float(b) for (a, b, c), z in zip(sp, sp[1:]) if c == "c" and a - 0.1 <= t < b and z[2] == "n" and b - t <= AWAY_S), None)


def opens(name: str) -> list[float] | None:
    """Секунды исходника, когда створка отрывается от магнита: задом наперёд (луп) это и есть закрытие."""
    t = takes().get(name)
    if not t:
        return None
    sp = t.get("spans") or []
    return [float(q[0]) for p, q in zip(sp, sp[1:]) if p[2] == "c" and q[2] in "oie"]


def reveal(name: str, near: float) -> tuple[float, float] | None:
    """Как чехол открывают около near: (секунда, когда створка пошла; секунда, с которой видно, что внутри). Точно, по
    разметке глазами: карта плана ходит шагом 0.25 с, а удар хука стоит на самом открытии. None — дубль не размечен."""
    sp = (takes().get(name) or {}).get("spans") or []
    return next(((float(p[0]), float(q[0])) for p, q in zip(sp, sp[1:])
                 if p[2] == "o" and q[2] == "i" and abs(float(q[0]) - near) <= 0.3), None)


def zero(name: str) -> list[float] | None:
    """С какой по какую секунду исходника ролик можно начинать с этого дубля: на таком первом кадре понятно, что это за вещь и
    что её открывают (planner/first, бриф 01.01.2027). Пусто — ни с какой; None — глазами не смотрели."""
    t = takes().get(base(name)) or {}
    return ((t.get("back") or {}) if (takes().get(name) or {}).get("of") else t).get("zero")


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


def plain(s: dict) -> dict:
    """Кусок замедленной копии — тот же кусок снятого дубля: карта движения (qc/inside) всегда в секундах исходника, копии её
    переводит inside._made. Обычный план — он сам."""
    f, sh = s["file"], s["shot"]
    if not f.get("slow_of") or f.get("reverse_of"):
        return s
    a, b = (round(as_source(f["name"], float(sh[k])), 3) for k in ("start", "end"))
    return {"file": f.get("whole") or {**f, "name": f["slow_of"], "slow_of": None},
            "shot": {**sh, "id": f"{f['id']}#{a:.2f}-{b:.2f}", "start": a, "end": b, "dur": round(b - a, 3)}}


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
    """Планы по действиям для дубля f (запись индекса) в формате load_shots — и для его куска задом наперёд, если он описан
    (дубль с замедлением — вместо обычного); None — для дубля их нет. ok(base) — годность по резкости и пересвету у ближайшего плана индекса; banned — запрещённые
    куски [(с, по)]."""
    from planner import picks
    if not (takes().get(f["name"]) or {}).get("cuts"):
        return None
    pr, name = f.get("probe") or {}, f"{f['name']}{REV}.mp4"
    D, lazy = float(pr.get("duration") or 0), f"{f['name']}{SLOW}.mp4"
    s = slowed(lazy)
    if s and (not D or s[-1][1] < D):
        vf = {**f, "name": lazy, "size": None, "path": None, "slow_of": f["name"], "whole": f, "shots": None,
              "probe": {**pr, "duration": as_take(lazy, D) if D else pr.get("duration"), "rotation": 0}}
        out = _cuts(vf, as_take(lazy, D) if D else 0.0, f, lambda x: as_source(lazy, x), ok, banned)
        picks.VIRTUAL[lazy] = {"of": f["name"], "lo": 0.0, "hi": round(D, 3) or None, "hdr": bool(pr.get("hdr")), "slow": s}
    else:
        out = _cuts(f, D, f, lambda x: x, ok, banned)
    back = takes().get(name)
    if back and (not D or back["of"][1] <= D + 1e-6):
        lo, hi = back["of"]
        W = as_take(name, lo)
        vf = {"id": f"{f['id']}{REV}", "name": name, "size": None, "path": None, "reverse_of": f["name"],
              "probe": {**pr, "duration": round(W, 3), "rotation": 0}}                       # ffmpeg уже повернул
        got = _cuts(vf, W, f, lambda x: as_source(name, x), ok, banned)
        if got:
            picks.VIRTUAL[name] = {"of": f["name"], "lo": round(lo, 3), "hi": round(hi, 3), "hdr": bool(pr.get("hdr")),
                                   **({"slow": slowed(name)} if slowed(name) else {})}
            out += got
    return out


def openings(f: dict, banned=()) -> list[dict]:
    """Планы файла f, с которых ролик начинается по другой схеме (planner/scheme): выбраны глазами, поэтому мимо фильтра
    качества — как кадры владельца."""
    from planner.picks import base_shot
    from qc import inside
    out = []
    for m in (takes().get(f["name"]) or {}).get("openings") or []:
        a, b = float(m["start"]), float(m["end"])
        if any(a < y and x < b for x, y in banned):
            continue
        near = base_shot(f, a, b)
        shot = {"id": f"{f['id']}#{a:.2f}-{b:.2f}", "start": a, "end": b, "dur": round(b - a, 3), "scheme": m["scheme"], "mark": m,
                "metrics": dict(near.get("metrics") or {}), "eye": True, "anchor": None, "frame": "full", "no_hook": True}
        was = {**(near.get("vision") or {}), "focus_ok": True, "vision_error": None}
        st = states(f["name"], _ts(shot))
        shot["vision"] = {**was, **(labels(st, inside.FPS, was) if st else {}), **(m.get("vision") or {})}
        out.append({"shot": shot, "file": f})
    return out


def opening(name: str, kind: str) -> dict:
    """Разметка начала схемы kind у дубля name; пусто — такого начала у него нет."""
    return next((m for m in (takes().get(name) or {}).get("openings") or [] if m["scheme"] == kind), {})


def _cuts(f: dict, D: float, whole: dict, src, ok, banned) -> list[dict]:
    """Планы дубля f длиной D. src(t) — секунда исходника whole для момента t дубля (задом наперёд — от конца куска, с
    замедлением — as_source)."""
    from planner.picks import base_shot
    from qc import inside
    out = []
    for p in takes()[f["name"]]["cuts"]:
        a, b = max(0.0, float(p["start"])), min(D, float(p["end"])) if D else float(p["end"])
        lo, hi = sorted((src(a), src(b)))
        if b - a < 1.0 or any(lo < y and x < hi for x, y in banned):
            continue
        near = base_shot(whole, lo, hi)
        if not near or not ok(near):
            continue
        shot = {"id": f"{f['id']}#{a:.2f}-{b:.2f}", "start": round(a, 3), "end": round(b, 3), "dur": round(b - a, 3),
                "metrics": dict(near.get("metrics") or {}), "eye": True, "anchor": p.get("anchor"),
                "frame": p.get("frame"), "no_hook": bool(p.get("no_hook"))}
        was = {**(near.get("vision") or {}), "focus_ok": True, "vision_error": None}
        st = states(f["name"], _ts(shot))
        shot["vision"] = {**was, **(labels(st, inside.FPS, was) if st else {}), **(p.get("vision") or {})}
        out.append({"shot": shot, "file": f})
    return out
