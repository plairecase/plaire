"""Критик (задание 17.12 §2.2): один вызов Sonnet в пакетном режиме — оценка кандидатов по 7 пунктам (0–3),
победитель, ≤ 1 доработка у сценариста. Седьмой пункт — «история» (владелец 22.12: «чтобы видео имело смысл»): три строки —
одна мысль, развязка отвечает хуку; есть ли под каждую кадр, до критика проверяет код. Порог — `config.agents.critic_min_score` (15 из 21): ниже — в этот день
обычный `daily_format`, ролик дня выходит всегда.
"""
from __future__ import annotations

import json
from pathlib import Path

from agents import llm
from planner import first, problem

ROOT = Path(__file__).resolve().parent.parent
CRITERIA = ("hook", "clarity", "novelty", "rhythm", "text", "captions", "story")


def voiced(cfg: dict) -> bool:
    """Спрашивать ли про озвучку (planner/voice): поле voice_fit в том же вызове, в сумму не входит."""
    from planner import voice
    st = voice.settings(cfg)
    return st is not None and not voice.live(st)              # живым голосом начитан запас: спрашивать не о чем


def schema(voice: bool = False) -> dict:
    item = {"type": "object", "properties": {"score": {"type": "integer"}, "why": {"type": "string"}},
            "required": ["score", "why"], "additionalProperties": False}
    row = {"type": "object", "properties": {"id": {"type": "string"}, **{k: item for k in (*CRITERIA, *(["voice_fit"] if voice else []))}},
           "required": ["id", *CRITERIA, *(["voice_fit"] if voice else [])], "additionalProperties": False}
    return {"type": "object", "properties": {"scores": {"type": "array", "items": row}, "winner": {"type": "string"},
                                             "asks": {"type": "array", "items": {"type": "string"}}},
            "required": ["scores", "winner", "asks"], "additionalProperties": False}


WHEN = ("while the case is being opened", "while it is open, two condoms inside", "as it clicks shut")


def brief_line(sc: dict) -> str:
    """Сценарий для критика и режиссёра: одна история — место и три строки, под каждой — что в кадре; остальные сценарии —
    биты строкой."""
    from planner import story
    cap, told = sc.get("captions") or {}, story.units_ok(sc)
    head = (f"id {sc['id']} · format {sc.get('format')} · {sc.get('color')} case · "
            + (f"scene {sc['scene']}: {sc.get('place')}" if sc.get("scene") else "any scene" if told else f"world {sc.get('world') or 'mix'}")
            + f" · hook mechanic {(sc.get('hook') or {}).get('mechanic')} · angle: {sc.get('angle', '')}")
    if told:
        see = sc.get("see") or [""] * 3
        op = problem.of(sc) if first.on() else None
        body = ([f"  the first second, line 1 is on screen: real footage of the viewer's problem, no case yet on purpose: {op['see']}; then a hard cut to the case"]
                if op else []) + [
                f"  line {k + 1}, {w}" + (f" ({x})" if x else "") + f": «{b.get('on_screen') or ''}»"
                for k, (w, x, b) in enumerate(zip(WHEN, see, sc["beats"]))]
        if sc.get("story_line"):
            body.append(f"  the thought: {sc['story_line']}")
    else:
        vp = sc.get("visual_pack") or {}
        body = [f"  hook: «{sc['hook']['text'][0]}» · beats: " + " | ".join(
            f"{b['role']} [{(b.get('shot_need') or {}).get('need', 'loop')}, {b['beats'][1] - b['beats'][0] + 1} units] "
            f"«{b.get('on_screen', '')}»" for b in sc["beats"]) + f" · pack {vp.get('layout')}/{vp.get('text_anim')}/{vp.get('pace')}"]
    return "\n".join([head, *body, *(f"  {n}: " + json.dumps(cap.get(k, ""), ensure_ascii=False) for n, k in
                                     (("TikTok", "tiktok"), ("Instagram", "instagram"), ("Pinned", "pinned_comment")))])


def params(cfg: dict, scripts: list[dict], recent_lines: list[str]) -> dict:
    ac = cfg.get("agents") or {}
    user = ("## Recent videos (newest last)\n" + ("\n".join(recent_lines) or "-") + "\n\n## Candidates\n"
            + "\n\n".join(brief_line(s) for s in scripts))
    return {"model": ac.get("critic_model", "claude-sonnet-5-5"),
            "max_tokens": int((ac.get("max_tokens") or {}).get("critic", 5000)),
            "system": llm.system_blocks(llm.section((ROOT / "agents/prompts/critic.md").read_text(encoding="utf-8"), "voice", voiced(cfg))),
            "messages": [{"role": "user", "content": user}],
            "output_config": {"effort": (ac.get("effort") or {}).get("critic", "low"),
                              "format": {"type": "json_schema", "schema": schema(voiced(cfg))}}}


def total(row: dict) -> int:
    return sum(max(0, min(3, int((row.get(k) or {}).get("score", 0)))) for k in CRITERIA)


def bonus(cfg: dict, i: str) -> int:
    """Фора сценарию из запаса (agents.bank.bonus). 24.12: «Park date: where is the condom?» получил у критика 19 из 21, а
    владелец — «это очень плохой текст». Запас написан и вычитан руками под его вкус — при близкой оценке берём его."""
    return int(((cfg.get("agents") or {}).get("bank") or {}).get("bonus") or 0) if "_bank_" in i else 0


def refused(row: dict) -> bool:
    """Ноль за текст или за историю — отказ, сколько бы ни набрали остальные пункты (5 × 3 = 15 — уже порог)."""
    return any(int((row.get(k) or {}).get("score", 0)) <= 0 for k in ("text", "story"))


def dull(row: dict | None) -> bool:
    """Первая секунда (planner/first): хук слабее hook_min_score — сценарий не побеждает, сколько бы ни набрал остальным. Критик
    его не видел — не отказ."""
    return bool(first.on() and row) and int((row.get("hook") or {}).get("score", 0)) < first.get("hook_min_score")


def decide(cfg: dict, res: dict, ids: list[str]) -> dict:
    """Ответ критика → {"winner": id | None, "total", "weak": [пункты < 2], "asks", "scores": {id: row}}.
    Победитель — с наибольшей суммой с форой запаса (выбор модели — при равенстве) из тех, чья сумма без форы не ниже
    порога и кому не отказано; таких нет — None."""
    th = int((cfg.get("agents") or {}).get("critic_min_score", 15))
    rows = {r["id"]: r for r in res.get("scores") or [] if r.get("id") in ids}
    if not rows:
        return {"winner": None, "best": None, "total": 0, "weak": [], "asks": [], "scores": {},
                "why": "критик не оценил кандидатов"}
    fits = {i: total(r) >= th and not refused(r) and not dull(r) for i, r in rows.items()}
    best = max(rows, key=lambda i: (fits[i], total(rows[i]) + bonus(cfg, i), i == res.get("winner")))
    t = total(rows[best])
    weak = [k for k in CRITERIA if int((rows[best].get(k) or {}).get("score", 0)) < 2]
    asks = [a for a in (res.get("asks") or []) if a.strip()][:3] if weak and best == res.get("winner") else []
    if weak and not asks:
        asks = [f"{k}: {(rows[best].get(k) or {}).get('why', '')}" for k in weak][:3]
    if not fits[best]:
        # ниже порога: одна доработка лучшего (если есть пункты < 2), потом повторная оценка; иначе — шаблон
        return {"winner": None, "best": best, "total": t, "weak": weak, "asks": asks, "scores": rows,
                "why": f"лучший кандидат {best}: {t} из 21 " + (f"< порога {th}" if t < th else "— слабый хук" if dull(rows[best]) and not refused(rows[best])
                                                                                   else "— ноль за текст или историю")
                       + " — завтра шаблон daily_format"}
    return {"winner": best, "best": best, "total": t, "weak": weak, "asks": asks, "scores": rows, "why": ""}


def judge(client, spend: llm.Spend, cfg: dict, scripts: list[dict], recent_lines: list[str],
          batch: bool = True) -> tuple[dict, str]:
    p = params(cfg, scripts, recent_lines)
    est = p["max_tokens"] * 10 / 1e6 * (0.5 if batch else 1) + 0.02
    msg, via = llm.call(client, spend, "critic", p, est_usd=est, batch=batch)
    return decide(cfg, llm.parse_json(msg), [s["id"] for s in scripts]), via
