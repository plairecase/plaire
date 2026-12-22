"""Сценарист (задание 17.12 §2.1): один вызов Sonnet в пакетном режиме → 3 кандидата на завтра.

Кандидаты отличаются механикой хука, форматом (каркас битов) и визуальным пакетом. У каждого 6 вариантов хука,
лучший и запасной. Неизменная часть промпта (роль, факты brand.json, правила текста, каталог форматов, битов и
видов кадра) — с кэшем; меняющаяся — инвентарь кадров, паттерны последних 30 роликов, уроки, тренды, решения
владельца. Ответ — строгий JSON (structured outputs); в сценарий формата `agents/scripts` его переводит код
(`to_script`), он же проверяет кандидатов до критика (`agents/checks.py`).
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from agents import formats as fm
from agents import llm
from agents.beats import BEATS, NEEDS

ROOT = Path(__file__).resolve().parent.parent
MECHANICS = ("question", "pain", "fact", "pov", "comparison", "bold_claim", "objection")
LAYOUTS = ("L1", "L2", "L3", "L4", "L5")
ANIMS = ("reveal", "words", "slide_up", "type_on", "none")
PACES = ("slow", "medium", "fast")
CUTS = ("zoom_blur", "zoom_spin")
TRANS = ("none", "t_spin_match", "t_flip_profile", "t_tumble", "t_spiral", "t_toss")
MAX_S = 10.5                 # длиннее ролик не собираем: медленнее трек — берём другой
UNITS_TOTAL = (16, 20, 24)


def schema(cfg: dict) -> dict:
    fids = list(fm.catalogue(cfg))
    roles = sorted({r for f in fm.catalogue(cfg).values() for r, _ in f["skeleton"]})
    needs = sorted(set(NEEDS) - {"any"}) + ["none"]
    s = lambda: {"type": "string"}                                             # noqa: E731
    obj = lambda props: {"type": "object", "properties": props, "required": list(props),  # noqa: E731
                         "additionalProperties": False}
    beat = obj({"role": {"type": "string", "enum": roles}, "need": {"type": "string", "enum": needs},
                "units": {"type": "integer"}, "on_screen": s()})
    cand = obj({
        "format": {"type": "string", "enum": fids},
        "color": {"type": "string", "enum": ["cognac", "black"]},
        "world": {"type": "string", "enum": list(fm.WORLDS) + ["mix"]},
        "hook_mechanic": {"type": "string", "enum": list(MECHANICS)},
        "hook_options": {"type": "array", "items": s()},
        "hook": s(), "hook_backup": s(), "angle": s(),
        "beats": {"type": "array", "items": beat},
        "visual_pack": obj({"layout": {"type": "string", "enum": list(LAYOUTS)},
                            "text_anim": {"type": "string", "enum": list(ANIMS)},
                            "pace": {"type": "string", "enum": list(PACES)},
                            "cut_style": {"type": "string", "enum": list(CUTS)},
                            "transition_3d": {"type": "string", "enum": list(TRANS)}}),
        "captions": obj({"tiktok": s(), "instagram": s(), "pinned_comment": s()}),
        "why": s(),
    })
    return obj({"candidates": {"type": "array", "items": cand},
                "ideas_for_editor": {"type": "array", "items": s()}})


def static_prompt(cfg: dict, brand: dict, n: int = 3) -> str:
    """Неизменная часть (кэш): не зависит от даты и данных дня."""
    p = brand["product"]
    facts = "\n".join([f"- product: {p['what']}", "- facts: " + "; ".join(p["facts"]),
                       "- colours: " + " and ".join(p["colors"]), f"- price: {p['price']}",
                       f"- shipping: {p['shipping']} (short: {p['shipping_short']})", f"- returns: {p['returns']}",
                       f"- site: {p['site']}; TikTok {p['tiktok']}; Instagram {p['instagram']}",
                       f"- keyword people search for: {p['keyword']}"])
    lines = []
    for fid, f in fm.catalogue(cfg).items():
        sk = " → ".join(f"{r}[{'/'.join(nd) or 'loop'}]" for r, nd in f["skeleton"])
        ws = ", ".join(f.get("worlds") or ["any"])
        lines.append(f"- {fid} ({f.get('type')}; worlds: {ws}" + (f"; series #{f['series']}" if f.get("series") else "")
                     + f"): {sk}")
    needs = "\n".join(f"- {k}: {fm.NEED_RU.get(k, k)}" for k in sorted(NEEDS) if k != "any")
    roles_used = sorted({r for f in fm.catalogue(cfg).values() for r, _ in f["skeleton"]})
    roles = "\n".join(f"- {r}: {BEATS[r]['min_s']} s" for r in roles_used if r in BEATS)
    tmpl = (ROOT / "agents/prompts/writer.md").read_text(encoding="utf-8")
    return tmpl.format(n=n, facts=facts, forbidden=", ".join(brand["forbidden_phrases"]),
                       unverified=", ".join(brand["unverified_claims"]),
                       forbidden_tags=", ".join(brand["forbidden_hashtags"]), formats="\n".join(lines),
                       needs=needs, roles=roles)


def dynamic_prompt(brief: dict, n: int = 3) -> str:
    """Меняющаяся часть: данные дня (инвентарь, архив, уроки, тренды, ротация)."""
    L = [f"Tomorrow: {brief['date']} ({brief.get('weekday', '')}). Write {n} candidates."]
    al = brief.get("allowed") or []
    L.append("\n## Allowed today (format, colour, world) — shots exist for every beat")
    L += [f"- {f}, {c}, {w}" for f, c, w in al] or ["- (none)"]
    if brief.get("need_studio3d"):
        L.append("studio3d was not used this week: one candidate must be studio3d.")
    if brief.get("sparse_text"):
        L.append("\nSparse text (house style now): on-screen text on at most 3 beats — the hook and 1–2 more lines, each on"
                 " a beat of at least 1.5 s (3 units); every other beat has on_screen null. The editor shows only those"
                 " 3 and uses one type style for all of them (layout and text_anim are fixed by the editor).")
    if brief.get("blocked"):
        L.append("Blocked by rotation: " + "; ".join(f"{k} ({v})" for k, v in brief["blocked"].items()))
    if brief.get("avoid_world"):
        L.append(f"The last 2 days were in world {brief['avoid_world']}: use other worlds.")
    inv = brief.get("inventory") or {}
    if inv:
        L.append("\n## Shot inventory (fresh takes not used in the last 3 days / all takes, longest usable shot)")
        L.append("A beat cannot be longer than its longest shot. One unit can be up to 0.66 s on a slow track, so"
                 " keep units x 0.66 s within the longest shot for that need.")
        for colour, ws in inv.items():
            for w, nd in ws.items():
                L.append(f"- {colour}, {w}: " + ", ".join(
                    f"{k} {x[0]}/{x[1]}" + (f" ≤{x[2]:.1f} s" if len(x) > 2 else "") for k, x in sorted(nd.items())))
    rec = brief.get("recent") or []
    if rec:
        L.append("\n## Recent videos (newest last): format | hook mechanic | hook pattern | beats | caption pattern"
                 " | published")
        for r in rec:
            L.append(f"- {r.get('date')} | {r.get('format') or '-'} | {r.get('mechanic') or '-'} | "
                     f"{r.get('hook_pattern') or '-'} | {' → '.join(r.get('structure') or [])} | "
                     f"{r.get('caption_pattern') or '-'} | {'yes' if r.get('published') else 'no'}")
    if brief.get("hook_words"):
        L.append("\n## Words already worn out in recent hooks and caption first lines (count) — build the hook and the"
                 " caption around something else; the code rejects hooks similar to recent ones")
        L.append(", ".join(f"{w} ×{n}" for w, n in brief["hook_words"]))
    if brief.get("lessons"):
        L.append("\n## Editor lessons (share of recent videos that failed this check)")
        L += [f"- {k}: {v:.0%}" for k, v in brief["lessons"].items()]
    if brief.get("trends"):
        L.append("\n## Scout notes (hints, not orders)")
        L += [f"- {t}" for t in brief["trends"]]
    if brief.get("results"):
        L.append("\n## How published videos did (the owner's TikTok / Instagram export; patterns only, real numbers)")
        L += brief["results"]
        L.append("Lean towards what held viewers (watch time, shares, saves), never copy a past hook.")
    if brief.get("owner"):
        L.append("\n## Owner decisions in the publishing tab")
        L += [f"- {k}: {v}" for k, v in brief["owner"].items()]
    return "\n".join(L)


def params(cfg: dict, brand: dict, brief: dict) -> dict:
    ac = cfg.get("agents") or {}
    n = int(ac.get("candidates", 3))
    return {
        "model": ac.get("writer_model", "claude-sonnet-5-5"),
        "max_tokens": int((ac.get("max_tokens") or {}).get("writer", 9000)),
        "system": llm.system_blocks(static_prompt(cfg, brand, n)),
        "messages": [{"role": "user", "content": dynamic_prompt(brief, n)}],
        "output_config": {"effort": (ac.get("effort") or {}).get("writer", "medium"),
                          "format": {"type": "json_schema", "schema": schema(cfg)}},
    }


def refine_params(cfg: dict, brand: dict, brief: dict, cand: dict, asks: list[str]) -> dict:
    """Одна доработка победителя по замечаниям критика (тот же кэшированный системный промпт)."""
    p = params(cfg, brand, brief)
    p["messages"] = [{"role": "user", "content": dynamic_prompt(brief, 1) + "\n\n## Revise this candidate\n"
                      + json.dumps(cand, ensure_ascii=False) + "\n\nCritic asks for exactly these changes:\n"
                      + "\n".join(f"- {a}" for a in asks)
                      + "\nKeep everything else. Return one candidate in `candidates`."}]
    return p


def write(client, spend: llm.Spend, cfg: dict, brand: dict, brief: dict, batch: bool = True) -> tuple[dict, str]:
    """→ (ответ {"candidates", "ideas_for_editor"}, via)."""
    p = params(cfg, brand, brief)
    est = p["max_tokens"] * 10 / 1e6 * (0.5 if batch else 1) + 0.03
    msg, via = llm.call(client, spend, "writer", p, est_usd=est, batch=batch)
    return llm.parse_json(msg), via


def refine(client, spend: llm.Spend, cfg: dict, brand: dict, brief: dict, cand: dict, asks: list[str],
           batch: bool = True) -> dict | None:
    p = refine_params(cfg, brand, brief, cand, asks)
    est = p["max_tokens"] * 10 / 1e6 * (0.5 if batch else 1) + 0.03
    msg, _ = llm.call(client, spend, "writer", p, est_usd=est, batch=batch)
    got = llm.parse_json(msg).get("candidates") or []
    return got[0] if got else None


# ------------------------------------------------------------ кандидат → сценарий agents/scripts
def to_script(c: dict, cfg: dict, day: dt.date, idx: int) -> dict:
    fmt = fm.catalogue(cfg).get(c["format"]) or {}
    beats, k = [], 1
    vp = c.get("visual_pack") or {}
    for i, b in enumerate(c.get("beats") or []):
        u = max(1, int(b.get("units") or 1))
        d = {"n": i + 1, "beats": [k, k + u - 1], "role": b["role"]}
        k += u
        if b["role"] in ("loop", "a_hard_stop_loop"):
            d["match_to"] = 1
        else:
            nd = b.get("need")
            skel = fmt.get("skeleton") or []
            sk = list(skel[i][1]) if i < len(skel) and skel[i][0] == b["role"] else []
            alts = [x for x in sk if x != nd]
            d["shot_need"] = {"need": nd if nd and nd != "none" else (sk[0] if sk else "any"), "alt": alts}
            d["on_screen"] = (b.get("on_screen") or "").strip()
        beats.append(d)
    from agents.beats import fit_layout
    lay = fit_layout([b.get("on_screen") or "" for b in beats], vp.get("layout", "L1"),
                     bool((cfg.get("block2") or {}).get("enabled")))
    if beats:
        beats[0]["layout"] = lay
    world = c.get("world")
    tr = vp.get("transition_3d")
    sc = {
        "id": f"{day.isoformat()}_ai{idx + 1}_{c['format']}_{c['color']}",
        "type": fmt.get("type", "premium_product"), "purpose": "organic", "series": fmt.get("series"),
        "brief_id": "agents_writer", "format": c["format"], "world": None if world == "mix" else world,
        "mix": world == "mix", "color": c["color"], "max_s": MAX_S,
        "structure": " → ".join(b["role"] for b in beats), "angle": c.get("angle", ""),
        "hook": {"text": [c["hook"].strip()], "mechanic": c.get("hook_mechanic")},
        "hook_options": c.get("hook_options") or [], "hook_backup": c.get("hook_backup"),
        "beats": beats, "audio": {"mode": "music"},
        "visual_pack": {"layout": lay, "text_anim": vp.get("text_anim", "reveal"),
                        "pace": vp.get("pace", "medium"), "transition_3d": None if tr in (None, "none") else tr,
                        "audio_mode": "music", "motion_style": "apple", "cut_style": vp.get("cut_style", "zoom_blur")},
        "facts_used": [f for f in ("Eco-leather", "Holds 2", "Ultra-slim", "Hidden magnetic closure")],
        "captions": {"structure": "agent", **{k_: (c.get("captions") or {}).get(k_, "") for k_ in
                                              ("tiktok", "instagram", "pinned_comment")}},
        "agent": {"writer_why": c.get("why", "")},
    }
    if beats and beats[0].get("on_screen"):
        beats[0]["on_screen"] = sc["hook"]["text"][0]
    return sc
