"""Критик (задание 17.12 §2.2): один вызов Sonnet в пакетном режиме — оценка кандидатов по 7 пунктам (0–3),
победитель, ≤ 1 доработка у сценариста. Порог — `config.agents.critic_min_score` (15 из 21): ниже — в этот день
обычный `daily_format`, ролик дня выходит всегда.
"""
from __future__ import annotations

import json
from pathlib import Path

from agents import llm

ROOT = Path(__file__).resolve().parent.parent
CRITERIA = ("hook", "clarity", "novelty", "rhythm", "text", "captions", "feasibility")


def schema() -> dict:
    item = {"type": "object", "properties": {"score": {"type": "integer"}, "why": {"type": "string"}},
            "required": ["score", "why"], "additionalProperties": False}
    row = {"type": "object", "properties": {"id": {"type": "string"}, **{k: item for k in CRITERIA}},
           "required": ["id", *CRITERIA], "additionalProperties": False}
    return {"type": "object", "properties": {"scores": {"type": "array", "items": row}, "winner": {"type": "string"},
                                             "asks": {"type": "array", "items": {"type": "string"}}},
            "required": ["scores", "winner", "asks"], "additionalProperties": False}


def brief_line(sc: dict) -> str:
    """Сценарий одной строкой на бит (для критика и режиссёра)."""
    vp = sc.get("visual_pack") or {}
    beats = " | ".join(f"{b['role']} [{(b.get('shot_need') or {}).get('need', 'loop')}, {b['beats'][1] - b['beats'][0] + 1} "
                       f"units] «{b.get('on_screen', '')}»" for b in sc["beats"])
    cap = sc.get("captions") or {}
    return (f"id {sc['id']} · format {sc.get('format')} · {sc.get('color')} · world {sc.get('world') or 'mix'} · "
            f"hook ({(sc.get('hook') or {}).get('mechanic')}): «{sc['hook']['text'][0]}» · beats: {beats} · "
            f"pack {vp.get('layout')}/{vp.get('text_anim')}/{vp.get('pace')}/{vp.get('cut_style')}/"
            f"{vp.get('transition_3d') or 'none'} · angle: {sc.get('angle', '')}\n  TikTok: "
            + json.dumps(cap.get("tiktok", ""), ensure_ascii=False) + "\n  Instagram: "
            + json.dumps(cap.get("instagram", ""), ensure_ascii=False) + "\n  Pinned: "
            + json.dumps(cap.get("pinned_comment", ""), ensure_ascii=False))


def params(cfg: dict, scripts: list[dict], recent_lines: list[str]) -> dict:
    ac = cfg.get("agents") or {}
    user = ("## Recent videos (newest last)\n" + ("\n".join(recent_lines) or "-") + "\n\n## Candidates\n"
            + "\n\n".join(brief_line(s) for s in scripts))
    return {"model": ac.get("critic_model", "claude-sonnet-5-5"),
            "max_tokens": int((ac.get("max_tokens") or {}).get("critic", 5000)),
            "system": llm.system_blocks((ROOT / "agents/prompts/critic.md").read_text(encoding="utf-8")),
            "messages": [{"role": "user", "content": user}],
            "output_config": {"effort": (ac.get("effort") or {}).get("critic", "low"),
                              "format": {"type": "json_schema", "schema": schema()}}}


def total(row: dict) -> int:
    return sum(max(0, min(3, int((row.get(k) or {}).get("score", 0)))) for k in CRITERIA)


def decide(cfg: dict, res: dict, ids: list[str]) -> dict:
    """Ответ критика → {"winner": id | None, "total", "weak": [пункты < 2], "asks", "scores": {id: row}}.
    Победитель — с наибольшей суммой (выбор модели — при равенстве); ниже порога — None (работает шаблон)."""
    th = int((cfg.get("agents") or {}).get("critic_min_score", 15))
    rows = {r["id"]: r for r in res.get("scores") or [] if r.get("id") in ids}
    if not rows:
        return {"winner": None, "best": None, "total": 0, "weak": [], "asks": [], "scores": {},
                "why": "критик не оценил кандидатов"}
    best = max(rows, key=lambda i: (total(rows[i]), i == res.get("winner")))
    t = total(rows[best])
    weak = [k for k in CRITERIA if int((rows[best].get(k) or {}).get("score", 0)) < 2]
    asks = [a for a in (res.get("asks") or []) if a.strip()][:3] if weak and best == res.get("winner") else []
    if weak and not asks:
        asks = [f"{k}: {(rows[best].get(k) or {}).get('why', '')}" for k in weak][:3]
    if t < th:
        # ниже порога: одна доработка лучшего (если есть пункты < 2), потом повторная оценка; иначе — шаблон
        return {"winner": None, "best": best, "total": t, "weak": weak, "asks": asks, "scores": rows,
                "why": f"лучший кандидат {best}: {t} из 21 < порога {th} — завтра шаблон daily_format"}
    return {"winner": best, "best": best, "total": t, "weak": weak, "asks": asks, "scores": rows, "why": ""}


def judge(client, spend: llm.Spend, cfg: dict, scripts: list[dict], recent_lines: list[str],
          batch: bool = True) -> tuple[dict, str]:
    p = params(cfg, scripts, recent_lines)
    est = p["max_tokens"] * 10 / 1e6 * (0.5 if batch else 1) + 0.02
    msg, via = llm.call(client, spend, "critic", p, est_usd=est, batch=batch)
    return decide(cfg, llm.parse_json(msg), [s["id"] for s in scripts]), via
