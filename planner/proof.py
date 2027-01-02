"""Ворота качества, Блок 1 (разбор 21.12, владелец: «делай по порядку… по этапно и качественно»).

1. Бит доказательства: в первые 3 с чехол открывается и внутри видно презервативы не меньше 1 с. Хук — план,
   где по кадрам (qc/inside, карта `_autoedit_state/inside_map.json`) сначала чехол закрыт или открывается, потом
   внутри видно; отрезок ставится так, чтобы открытие попало в кадр, а «внутри видно» — до 2.0 с.
   Хук-доказательство может быть из любого мира того же цвета (владелец 16.12: «можешь мешать … уличные и
   студийные»); свой мир сценария — плюс в подборе.
2. Хук с измеренным движением: поток первых 1.5 с хука ≥ FLOW_MIN (жёсткий фильтр, а не бонус).
3. После сборки (`measure`) — проверка уже по готовому плану: 3D-слои и сцены гибрида, перекрывшие кадр,
   не считаются. 3D-середина (planner/story: closers) считается: там тот же чехол раскрыт до самого закрытия.

Не прошли ворота — `ScriptError` (запасной сценарий). Ни один сценарий дня не прошёл — ролик собирается без ворот
и помечается «не публиковать» (make_videos). Тексты сценария здесь не меняются.
"""
from __future__ import annotations

import math

from planner import first as first_mod
from planner import scheme
from qc import inside

FREE_ROLES = ("loop", "a_hard_stop_loop")
SHUTTING = 0.5      # 3D-середина: за столько до щелчка створка уже закрывает содержимое (render3d/day_scenes: 0,3–0,5 с)


def proof_shots(shots: list[dict], color: str) -> list[dict]:
    """Планы цвета ролика, где по кадрам видно открытие и потом внутри ≥ 1 с."""
    out = []
    for s in shots:
        if (s["shot"].get("vision") or {}).get("color") != color:
            continue                                     # хук — цвет ролика (3D, подписи, обложка)
        pr = inside.proof(s["shot"].get("inside"))
        if pr and pr["open"]:
            out.append(s)
    return out


def _units(b: dict) -> int:
    return b["beats"][1] - b["beats"][0] + 1


def reshape(script: dict, unit: float, shots: list[dict], min_units_of,
            keep_loop: bool = False) -> tuple[dict, str | None]:
    """Бит 1 → хук-доказательство: вид кадра open_proof (любой мир цвета сценария), длина ≥ MIN_HOOK_S за счёт
    самого длинного другого бита (сумма долей та же). → (сценарий, None) или (сценарий как был, причина)."""
    color = script.get("color")
    if not color:
        return script, "у сценария нет цвета"
    if not proof_shots(shots, color):
        return script, (f"нет плана, где {('коньячный' if color == 'cognac' else 'чёрный')} чехол открывается "
                        "и внутри видно презервативы (по кадрам) — снять")
    beats = [dict(b) for b in script["beats"]]
    # владелец 21.12 «Открытый чехол и повтор начала»: хук-доказательство движется (чехол открывается), луп —
    # разбег того же дубля перед кадром 0 — не сходится с концом (тест 21.12: SSIM 0.68) и режиссёр видит
    # «бит 4 повторяет бит 1: тот же план и тот же текст». Луп убираем, его доли — по одной последним битам
    # (с конца, хук не трогаем): длина ролика и такты те же.
    # keep_loop: доли лупа заберёт карточка конца (script_video.card_units) — здесь его не трогаем
    if not keep_loop and len(beats) > 2 and beats[-1]["role"] in FREE_ROLES:
        left = _units(beats.pop())
        body = beats[1:]
        i = 0
        while left > 0:
            b = body[-1 - (i % len(body))]
            b["beats"] = [b["beats"][0], b["beats"][1] + 1]
            left, i = left - 1, i + 1
        _renumber(beats)
    b0 = beats[0]
    sn = dict(b0.get("shot_need") or {})
    sn.update(need="open_proof", alt=[], any_world=True)
    sn.pop("align", None)
    sn.pop("case_optional", None)
    b0["shot_need"] = sn
    want = max(_units(b0), math.ceil(inside.MIN_HOOK_S / unit - 1e-9))
    while _units(b0) < want:
        donors = [b for b in beats[1:] if b["role"] not in FREE_ROLES and _units(b) > min_units_of(b)]
        if not donors:
            return script, f"хук-доказательство не влезает: нужно {inside.MIN_HOOK_S:.2f} с, а другие биты не короче"
        d = max(donors, key=lambda b: _units(b) - min_units_of(b))
        d["beats"] = [d["beats"][0], d["beats"][1] - 1]
        b0["beats"] = [b0["beats"][0], b0["beats"][1] + 1]
        _renumber(beats)
    return {**script, "beats": beats, "proof": "hook"}, None


def _renumber(beats: list[dict]) -> None:
    k = 1
    for b in beats:
        u = _units(b)
        b["beats"] = [k, k + u - 1]
        k += u


def _covered(props: dict, fps: int) -> list[tuple[float, float]]:
    out = []
    for key in ("threeD", "stages"):
        for x in props.get(key) or []:
            if "from" in x and "durationInFrames" in x:
                out.append((x["from"] / fps, (x["from"] + x["durationInFrames"]) / fps))
    for x in props.get("sweeps") or []:                   # 3D-переход: кадры, в которые чехлы закрывают середину
        if x.get("hide"):
            a = x["at"] - x["pre"]
            out.append(((a + x["hide"][0]) / fps, (a + x["hide"][1]) / fps))
    return out


def _middle(clips: list[dict], fps: int) -> list[tuple[float, float]]:
    """3D-середина истории: сцена начинается раскрытым чехлом с презервативами и держит его раскрытым, пока створка не
    пошла вниз, → отрезки ролика, где видно внутри. Превью на 31 декабря: хук 2 с, дальше раскрытый чехол в 3D, а
    ворота видели только съёмку («внутри 0,75 с») и запретили публиковать хороший ролик."""
    acts = [c for c in clips if c.get("act")]
    end = min((c["from"] / fps + c["shut"] for c in acts if c.get("shut") is not None), default=0.0) - SHUTTING
    return [(c["from"] / fps, min((c["from"] + c["durationInFrames"]) / fps, end)) for c in acts if c["from"] / fps < end]


def measure(plan, shots_by_id: dict, fps: int) -> dict:
    """Готовый план → {"inside_s": секунд «внутри видно» в первые 3 с, "first_s": первый такой момент,
    "hook_flow": движение хука, "ok", "why"} (кадры карты qc/inside; 3D поверх кадра — не видно)."""
    clips = (plan.props or {}).get("clips") or []
    cov, window = _covered(plan.props or {}, fps), scheme.window(getattr(plan, "script", None))        # чехол ещё достают — секундой дольше
    step = 1.0 / inside.FPS
    seen, first = 0.0, None
    for k, sg in enumerate(plan.segments):
        if k >= len(clips) or getattr(sg, "reverse", False):
            continue
        c = clips[k]
        t0 = c["from"] / fps
        if t0 >= window:
            break
        sh = shots_by_id.get(sg.shot_id) or {}
        e = sh.get("inside")
        if not e:
            continue
        t1 = min((c["from"] + c["durationInFrames"]) / fps, window)
        for ts, p in zip(inside.times(e), inside.p_of(e)):
            tv = t0 + (ts - sg.src_start)                 # момент ролика
            if p < inside.TH or not (t0 - 1e-6 <= tv < t1 - 1e-6):
                continue
            if any(a <= tv < b for a, b in cov):
                continue
            seen += step
            first = tv if first is None else min(first, tv)
    for a, b in _middle(clips, fps):
        shown = [f / fps for f in range(round(a * fps), round(min(b, window) * fps))
                 if not any(x <= f / fps < y for x, y in cov)]
        if shown:
            seen += len(shown) / fps
            first = shown[0] if first is None else min(first, shown[0])
    s0 = plan.segments[0] if plan.segments else None
    sh0 = shots_by_id.get(s0.shot_id) if s0 else None
    fast = max(1.0, getattr(s0, "slow", 1.0) or 1.0) if s0 else 1.0
    flow = inside.hook_flow(sh0, s0.src_start, s0.src_dur * fast) if sh0 and sh0.get("inside") else None
    flow = flow and round(flow * fast, 2)                      # план идёт быстрее снятого — и чехол в нём движется быстрее
    why = []
    if seen < inside.MIN_RUN - 1e-6:
        why.append(f"внутри чехла видно {seen:.2f} с в первые {window:.0f} с (нужно ≥ {inside.MIN_RUN:.0f} с)")
    if flow is not None and flow < inside.FLOW_MIN:
        why.append(f"хук без движения: поток {flow:.1f} % кадра/с < {inside.FLOW_MIN:.1f}")
    if first_mod.on() and (bad := first_mod.check(plan, fps)["why"]):
        why.append(f"первая секунда: {bad}")
    return {"inside_s": round(seen, 2), "first_s": None if first is None else round(first, 2),
            "hook_flow": flow, "ok": not why, "why": "; ".join(why) or None}
