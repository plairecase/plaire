"""Обложки v3 для набора роликов одного запуска (монтаж дня и тест `scripts/make_covers.py`).

Ролики идут по очереди: рецепт следующего уже видит обложку предыдущего (правило «≥ 3 оси с роликами дня»).
Состояние — `_autoedit_state/covers_index.json` (последние обложки: рецепт, кадр, pHash, миниатюра) и
`_autoedit_state/agents_budget.json` (расход Claude за месяц). Читает и пишет их вызывающий код (Диск или локально).
"""
from __future__ import annotations

from pathlib import Path

from covers import build
from covers.budget import Budget

KEEP_ITEMS = 400          # история обложек (рецепты, кадры, тексты) — на год
KEEP_THUMBS = 40          # миниатюры для SSIM — только у последних (правило «последние 30»)


def claude_for(cfg: dict, log=print) -> dict | None:
    """Клиент Claude для обложек (выбор кадра, визуальная проверка) — дешёвая модель; без ключа → None."""
    import os
    ccfg = cfg.get("covers") or {}
    if not ccfg.get("use_claude", True) or not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        from analyze import vision as vis
        model = (cfg.get("agents") or {}).get("vision_model") or "claude-haiku-5-5"
        price = ccfg.get("price_per_m", {"in": 0.1, "out": 0.5})
        return {"client": vis.make_client(), "model": model, "usage": vis.Usage(model, price["in"], price["out"])}
    except Exception as e:                               # noqa: BLE001
        log(f"  обложки: Claude недоступен ({str(e)[:80]}) — без API")
        return None


def trim(index: dict) -> dict:
    items = (index.get("items") or [])[-KEEP_ITEMS:]
    for it in items[:-KEEP_THUMBS]:
        it.pop("thumb", None)
    return {**index, "items": items}


def build_all(jobs: list[dict], *, get_src, remotion: Path, work: Path, index: dict, budget_data: dict | None,
              cfg: dict, claude: dict | None = None, log=print) -> tuple[list[dict], dict, dict]:
    """jobs: [{"name", "segments", "color", "cover", "world", "series", "out_dir", "seed", "visible", "day"?}].
    → (результаты по порядку jobs, новый covers_index, новый agents_budget)."""
    index = {"items": list((index or {}).get("items") or [])}
    budget = Budget(budget_data, (cfg.get("budget") or {}).get("monthly_usd", 10.0))
    from covers import grade
    from render import upscale
    est = upscale.settings(cfg)
    grade.ESR = {**est, "on": est["on"] and upscale.available(),
                 "mix": float(((cfg.get("quality") or {}).get("esrgan_mix", 0.6))),
                 "budget_s": float(((cfg.get("quality") or {}).get("esrgan_budget_s", 150))), "spent": 0.0}
    day: list[str] = []
    out = []
    cur_day = None
    for j in jobs:
        if j.get("day") != cur_day:                      # тест по архиву: «ролики дня» — по дате ролика
            cur_day, day = j.get("day"), []
        try:
            res = build.make(j["segments"], name=j["name"], color=j["color"], cover=j.get("cover") or {},
                             get_src=get_src, out_dir=Path(j["out_dir"]), remotion=remotion, work=work, index=index,
                             day=day, seed=int(j.get("seed") or 0), world=j.get("world"), series=j.get("series"),
                             claude=claude, budget=budget, visible=j.get("visible"), log=log)
        except Exception as e:                           # noqa: BLE001 — обложка не должна ронять монтаж
            res = {"status": "failed", "reason": f"ошибка: {str(e)[:200]}"}
        if res.get("status") == "ok":
            day.append(res["recipe"])
            index["items"].append(res["index_entry"])
        else:
            log(f"  обложка {j['name']}: cover: failed — {res.get('reason', '')[:200]}")
        out.append(res)
    return out, trim(index), budget.data


def manifest_block(res: dict | None) -> dict:
    """Блок `cover` манифеста (covers v3 §4)."""
    if not res or res.get("status") != "ok":
        return {"status": "failed", "reason": (res or {}).get("reason", "не собиралась")[:300]}
    return {"recipe": res["recipe"], "frame": res["frame"], "phash": res["phash"]}
