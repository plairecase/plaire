"""Бит доказательства и движение хука — по кадрам, а не по разметке плана (Блок 1 «ворота качества», 21.12).

Разбор 21.12: товар не показан в деле. 19.12 внутрь чехла не заглянули ни разу; 21.12 презерватив виден 0,3 с
в первом кадре, потом чехол закрывается. Разметка индекса знает про план только «внутри видно» (shows_inside)
целиком, а не когда именно. Здесь — по кадрам дубля (4 к/с, кадрирование 9:16 как в нарезке):

- `full` — по каждому кадру 1/0: чехол открыт и внутри видно презерватив (упаковку любого цвета). Размечает
  Claude (модель разметки, config.agents.vision_model — Haiku) — один запрос на план, все его кадры
  миниатюрами 216×384. CLIP (версия 1 карты) на листах проверки 21.12 не годился: рука в сумке — 0.9,
  открытый чехол с жёлтыми презервативами в студии — 0.2–0.4, классы не разделить порогом;
- `flow` — оптический поток Farneback на 160 px, % ширины кадра в секунду (та же мера, что у референсов
  в analyze/style_metrics: motion_first_2s) — «измеренное движение» для хука.

Карта по планам — `_autoedit_state/inside_map.json` (id планов содержат id файлов Диска — только там, не в лог
и не в репозиторий). Считается один раз на план (версия VERSION), утром — только недостающие (≈ $0.0003 за план).
"""
from __future__ import annotations

import functools

VERSION = 3          # 3: + st — состояние кадра (буква), для проверки «чехол в кадре» (planner/visible)
FPS = 4
MAP = "inside_map.json"
TW, TH9 = 216, 384  # миниатюра кадра для разметки (9:16)
STATES = ("no_case", "closed", "opening", "inside_visible", "open_not_visible")
CODE = {"no_case": "n", "closed": "c", "opening": "o", "inside_visible": "i", "open_not_visible": "e"}
SYSTEM = """You label video frames of a small slim leather condom case (Plaire), black or cognac. The case opens like
a tiny wallet; inside there are condom packets (foil wrappers of any colour: yellow, gold, blue, brown, silver),
often seen through round windows.
For every frame give one state:
- inside_visible: the case is open and at least one condom packet inside it (or being put into it) is clearly
  visible in this frame;
- open_not_visible: the case is open but no condom packet can be seen (empty, angle, blur, hand covers it);
- opening: the flap is lifting / partly open, packets not yet visible;
- closed: the case is closed (lying, held, rotated, edge view);
- no_case: no case in the frame (only a bag, pocket, hand, scene).
Be strict: a hand inside a bag, a closed case, or a round window on a closed case is NOT inside_visible.
Return exactly one entry per frame, in order."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["frames"],
          "properties": {"frames": {"type": "array", "items": {
              "type": "object", "additionalProperties": False, "required": ["k", "state"],
              "properties": {"k": {"type": "integer"}, "state": {"type": "string", "enum": list(STATES)}}}}}}
TH = 0.5            # кадр «внутри видно»: full ≥ TH (метки Claude — 1/0)
MIN_RUN = 1.0       # бит доказательства: внутри видно ≥ 1 с подряд
OPEN_LEAD = 0.25    # до первого кадра «внутри видно» в плане — хотя бы 0.25 с закрытого / открывающегося чехла


class Labeler:
    """Разметка кадров Claude с учётом цены и потолком на запуск (cap_usd)."""

    def __init__(self, client, model: str, price_in: float, price_out: float, cap_usd: float = 0.1,
                 effort: str = "low"):
        from analyze.vision import Usage
        self.client, self.cap, self.effort = client, float(cap_usd), effort
        self.usage = Usage(model, price_in, price_out)

    @classmethod
    def make(cls, cfg: dict, cap_usd: float = 0.1):
        """Клиент Claude из ANTHROPIC_API_KEY (ключ не печатаем); модель разметки — config.agents.vision_model."""
        from analyze import vision
        model = (cfg.get("agents") or {}).get("vision_model") or cfg["claude"]["model"]
        pr = ((cfg.get("pricing") or {}).get("usd_per_mtok") or {}).get(model) or {}
        return cls(vision.make_client(), model, pr.get("input", cfg["claude"]["price_in_per_m"]),
                   pr.get("output", cfg["claude"]["price_out_per_m"]), cap_usd, cfg["claude"].get("effort", "low"))

    @property
    def spent(self) -> float:
        return self.usage.cost_usd

    def __call__(self, frames: list) -> str | None:
        """Кадры BGR → строка состояний по кадру (CODE: n нет чехла, c закрыт, o открывается, i внутри видно,
        e открыт, внутри не видно); None — потолок цены или ответ не по схеме."""
        import base64
        import json

        import cv2
        if self.spent >= self.cap:
            return None
        content = []
        for k, f in enumerate(frames):
            th = cv2.resize(f, (TW, TH9), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", th, [cv2.IMWRITE_JPEG_QUALITY, 80])
            if not ok:
                return None
            content.append({"type": "text", "text": f"Frame {k}"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                         "data": base64.standard_b64encode(buf.tobytes()).decode()}})
        content.append({"type": "text", "text": f"Label all {len(frames)} frames (k = 0 … {len(frames) - 1})."})
        for _ in range(2):                                   # ответ + 1 повтор
            resp = self.client.beta.messages.create(
                model=self.usage.model, max_tokens=4000, system=SYSTEM,
                messages=[{"role": "user", "content": content}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            self.usage.add(resp)
            if resp.stop_reason == "refusal":
                continue
            try:
                rows = json.loads("".join(b.text for b in resp.content if b.type == "text"))["frames"]
            except (ValueError, KeyError, TypeError):
                continue
            by = {int(r["k"]): r["state"] for r in rows if isinstance(r, dict) and "k" in r}
            if len(by) < len(frames) * 0.9:
                continue
            return "".join(CODE.get(by.get(k), "c") for k in range(len(frames)))
        with self.usage._lock:
            self.usage.errors += 1
        return None


def flow(frames: list, fps: int = FPS) -> list[float]:
    """Поток между соседними кадрами, % ширины кадра в секунду; первый кадр — как второй."""
    import cv2
    import numpy as np
    out, prev = [], None
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        small = cv2.resize(g, (160, max(2, int(round(h * 160 / w)))), interpolation=cv2.INTER_AREA)
        if prev is not None:
            fl = cv2.calcOpticalFlowFarneback(prev, small, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            out.append(float(np.sqrt((fl ** 2).sum(axis=2)).mean()) * 100.0 * fps / 160)
        prev = small
    if out:
        out.insert(0, out[0])
    elif frames:
        out = [0.0]
    return [round(x, 2) for x in out]


def scan(src, shot: dict, hdr: bool, labeler) -> dict | None:
    """Карта плана: кадры [start, end] по 4 к/с, метки labeler (Claude) и поток.
    → {"v", "fps", "a", "st", "full", "crop", "flow"} или None (кадров нет, потолок цены, ответ не по схеме)."""
    from planner.visible import frames916
    v = shot.get("vision") or {}
    a, b = float(shot["start"]), float(shot["end"])
    frames = frames916(src, a, b, hdr, v.get("case_bbox"), FPS)
    if not frames:
        return None
    st = labeler(frames)
    if st is None or len(st) != len(frames):
        return None
    full = [1.0 if c == "i" else 0.0 for c in st]
    return {"v": VERSION, "fps": FPS, "a": round(a, 3), "st": st, "full": full, "crop": [None] * len(full),
            "flow": flow(frames)}


def p_of(entry: dict) -> list[float]:
    return [max(f, c if c is not None else 0.0) for f, c in zip(entry["full"], entry["crop"])]


def times(entry: dict) -> tuple[float, ...]:
    return _times(entry["a"], entry["fps"], len(entry["full"]))


@functools.lru_cache(maxsize=2048)
def _times(a: float, fps: float, n: int) -> tuple[float, ...]:
    """Подбор цепочки спрашивает метки одного и того же дубля сотни тысяч раз (26.12: треть всего времени подбора)."""
    return tuple(round(a + (i + 0.5) / fps, 3) for i in range(n))


def runs(entry: dict, th: float = TH) -> list[tuple[float, float]]:
    """Отрезки дубля (секунды исходника), где внутри видно подряд: [(начало, конец)]."""
    step = 1.0 / entry["fps"]
    out, on = [], None
    for t, p in zip(times(entry), p_of(entry)):
        if p >= th and on is None:
            on = t - step / 2
        elif p < th and on is not None:
            out.append((round(on, 3), round(t - step / 2, 3)))
            on = None
    if on is not None:
        out.append((round(on, 3), round(times(entry)[-1] + step / 2, 3)))
    return out


def proof(entry: dict | None, th: float = TH) -> dict | None:
    """Окно доказательства в плане: первый отрезок «внутри видно» ≥ MIN_RUN с. open — перед ним в плане есть
    ≥ OPEN_LEAD с, где внутри ещё не видно (зритель видит, как чехол открывается). → {"on", "off", "open"} или None."""
    if not entry or entry.get("v") != VERSION:
        return None
    for on, off in runs(entry, th):
        if off - on >= MIN_RUN - 1e-6:
            return {"on": on, "off": off, "open": on - entry["a"] >= OPEN_LEAD - 1e-6}
    return None


def mean_flow(entry: dict | None, a: float, b: float) -> float | None:
    """Средний поток в отрезке [a, b] исходника; None — карты нет."""
    if not entry or entry.get("v") != VERSION:
        return None
    xs = [f for t, f in zip(times(entry), entry["flow"]) if a - 1e-6 <= t <= b + 1e-6]
    return round(sum(xs) / len(xs), 2) if xs else None


# ------------------------------------------------------------------ ворота: хук с доказательством и движением
LEAD = 0.8          # до первого кадра «внутри видно» показываем открытие (не больше 0.8 с)
FIRST_BY = 2.0      # внутри видно не позже 2.0 с от начала ролика → ≥ 1 с внутри первых 3 с
WINDOW = 3.0        # окно бита доказательства, с от начала ролика
MIN_HOOK_S = 2.0    # хук-доказательство: открытие (≥ 0.75 с) + внутри видно 1.25 с
SHOW_S = 1.25       # сколько «внутри видно» ставим в хук (запас к MIN_RUN: кадры карты — через 0.25 с)
# хук «с движением»: средний поток первых 1.5 с хука, % ширины кадра в секунду. Листы проверки 21.12 (30 планов):
# студийное вращение на штативе 1.8–2.6 (статичный хук из разбора), перчатки на штативе 3.9–4.4, с рук и на улице
# 6–17, все открытия чехла ≥ 6
FLOW_MIN = 4.0
HOOK_FLOW_S = 1.5


def _made(s: dict, mp: dict | None) -> dict | None:
    """Карта дубля задом наперёд или с замедлением (qc/seen: back, slow): движение — из карты исходника, в замедленном куске во
    столько же раз тише; время — дубля; буквы — глазами."""
    from qc import seen
    f = s.get("file") or {}
    name = str(f.get("name") or "")
    if not f.get("slow_of") and not (f.get("reverse_of") and name in seen.takes()):
        return None
    pts = sorted((t, x * seen.pace(name, t)) for k, e in (mp or {}).items()
                 if k.split("#")[0] == seen.base(f["id"]) and e.get("v") == VERSION
                 for t, x in zip((seen.as_take(name, t) for t in times(e)), e.get("flow") or []))
    if not pts:
        return None
    import numpy as np
    ts = seen._ts(s["shot"])
    return {"v": VERSION, "fps": FPS, "a": round(float(s["shot"]["start"]), 3), "st": "n" * len(ts), "full": [0.0] * len(ts),
            "crop": [None] * len(ts), "flow": [round(float(x), 2) for x in np.interp(ts, *zip(*pts))], "pace": [seen.pace(name, t) for t in ts]}


def merge(shots: list[dict], mp: dict | None) -> int:
    """Карту — к планам в памяти: s["shot"]["inside"] (только своей версии). → сколько планов с картой."""
    from qc import seen
    n = 0
    for s in shots:
        e = _made(s, mp) or (mp or {}).get(s["shot"]["id"])
        # дубль просмотрен глазами (qc/seen.json) — буквы оттуда: модель разметки путала открытый чехол с закрытым
        e = seen.entry((s.get("file") or {}).get("name") or "", s["shot"], e if e and e.get("v") == VERSION else None)
        if e and e.get("v") == VERSION:
            s["shot"]["inside"] = e
            n += 1
        else:
            s["shot"].pop("inside", None)
    return n


def proof_src(shot: dict, d: float, edge: float = 0.15) -> float | None:
    """Начало отрезка длины d в дубле, при котором ролик открывается на закрытом/открывающемся чехле, внутри видно
    не позже FIRST_BY с и не меньше MIN_RUN с в первые WINDOW с. Нет такого — None."""
    pr = proof(shot.get("inside"))
    if not pr or not pr["open"]:
        return None
    lo, hi = float(shot["start"]) + edge, float(shot["end"]) - edge - d
    if hi < lo - 1e-6:
        return None
    lead = max(OPEN_LEAD, min(LEAD, d - SHOW_S))
    src = min(max(lo, pr["on"] - lead), hi)
    if pr["on"] - src < OPEN_LEAD - 1e-6 or pr["on"] - src > FIRST_BY + 1e-6:
        return None
    if min(src + d, pr["off"], src + WINDOW) - pr["on"] < MIN_RUN - 1e-6:
        return None
    return round(src, 3)


def hook_flow(shot: dict, src: float, d: float) -> float | None:
    """Измеренное движение хука: средний поток первых HOOK_FLOW_S с отрезка; None — карты нет. Замедлено нарочно — движение
    считаем снятое: иначе раскрытие, которое показали медленнее, «стояло» бы, и хук начинался бы на секунду раньше (1.01, машина)."""
    e = shot.get("inside")
    if e and e.get("pace") and len(e["pace"]) == len(e["flow"]):
        e = {**e, "flow": [f / max(v, 0.1) for f, v in zip(e["flow"], e["pace"])]}
    return mean_flow(e, src, src + min(d, HOOK_FLOW_S))


def visible_s(entry: dict | None, a: float, b: float, th: float = TH) -> float:
    """Сколько секунд отрезка [a, b] исходника внутри видно (по кадрам карты)."""
    if not entry or entry.get("v") != VERSION:
        return 0.0
    step = 1.0 / entry["fps"]
    return round(sum(step for t, p in zip(times(entry), p_of(entry)) if p >= th and a - 1e-6 <= t <= b + 1e-6), 3)


def ensure(shots: list[dict], get_src, mp: dict, labeler, log=print, budget_s: float = 300.0) -> int:
    """Досчитать карту для планов без неё (новые дубли): кадры + метки Claude + поток. Виртуальные дубли (задом
    наперёд, 3D-библиотека) — без карты. Время ограничено budget_s, цена — потолком labeler: остальное —
    в следующий запуск. → сколько досчитано."""
    import time

    from qc import seen
    t0, n = time.time(), 0
    for s in shots:
        got = _made(s, mp)
        s = seen.plain(s)                                  # замедленная копия — по снятому дублю: карта в его секундах
        f, sh = s["file"], s["shot"]
        if sh["id"] in mp and (mp[sh["id"]] or {}).get("v") == VERSION:
            continue
        if f.get("reverse_of") or got or str(f.get("name", "")).startswith("lib3d/") \
                or (sh.get("vision") or {}).get("color") not in ("black", "cognac", "both"):
            continue
        own = seen.labeler(f["name"], sh)                  # просмотрен глазами — модель не спрашиваем, считаем только поток
        if time.time() - t0 > budget_s or (own is None and labeler.spent >= labeler.cap):
            log(f"  карта «внутри видно»: {'время вышло' if time.time() - t0 > budget_s else 'потолок цены'}, "
                f"досчитаю в следующий запуск (досчитано {n})")
            break
        try:
            e = scan(get_src(f["name"]), sh, bool((f.get("probe") or {}).get("hdr")), own or labeler)
        except Exception as ex:                            # noqa: BLE001 — один дубль не роняет монтаж
            log(f"  карта «внутри видно» {f['name']}: {str(ex)[:100]}")
            continue
        if e is not None:
            mp[sh["id"]] = e
            n += 1
    return n


def case_seen(entry: dict | None, t: float) -> bool | None:
    """Чехол в кадре в момент t исходника по меткам Claude (любое состояние, кроме «нет чехла»); None — карты нет
    или ближайший кадр карты дальше 0.13 с. Цветовой детектор (planner/visible) путает чёрный чехол с часами и
    тёмным фоном (тест 21.12: IMG_1955 «чехол виден 0 %» — на кадрах чехол в руке)."""
    if not entry or entry.get("v") != VERSION or not entry.get("st"):
        return None
    k = int((t - entry["a"]) * entry["fps"])
    if not 0 <= k < len(entry["st"]) or abs(times(entry)[k] - t) > 0.13 + 1e-6:
        return None
    return entry["st"][k] != "n"


def seen_share(entry: dict | None) -> float | None:
    """Доля кадров плана с чехлом по меткам Claude; None — карты нет."""
    if not entry or entry.get("v") != VERSION or not entry.get("st"):
        return None
    return sum(1 for c in entry["st"] if c != "n") / max(1, len(entry["st"]))


def states(entry: dict | None, a: float, b: float) -> str | None:
    """Состояния кадров карты в отрезке [a, b] исходника (буквы CODE); None — карты нет."""
    if not entry or entry.get("v") != VERSION or not entry.get("st"):
        return None
    return "".join(c for t, c in zip(times(entry), entry["st"]) if a - 1e-6 <= t <= b + 1e-6)
