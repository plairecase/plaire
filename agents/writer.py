"""Сценарист (задание 17.12 §2.1): один вызов Sonnet в пакетном режиме → 3 кандидата на завтра.

Владелец 22.12: «Надо придумать логическую цепочку видео для сценариста, чтобы видео имело смысл». Кандидат — одна сцена
(agents/scenes: что завтра можно показать по порядку) и одна мысль в три строки: вопрос, пока чехол открывают → ответ, пока
видно, что внутри → развязка на щелчок. Цвет, место, длины и биты даёт код (`expand`): сценарист отвечает только за мысль.
Кандидаты отличаются механикой хука и тем, как идёт мысль (формат). У каждого 6 вариантов хука, лучший и запасной, и короткие
варианты двух других строк: не поместилась одна — код берёт другую (`wordings`, agents/evening.settle).

Неизменная часть промпта (роль, факты brand.json, как устроен ролик, правила текста, форматы) — с кэшем; меняющаяся — сцены
завтрашнего дня, паттерны последних 30 роликов, уроки, тренды, решения владельца. Ответ — строгий JSON (structured
outputs); в сценарий формата `agents/scripts` его переводит код (`to_script`), он же проверяет кандидатов до критика
(`agents/checks.py`).
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from agents import formats as fm
from agents import critic, llm
from agents import scenes as filmed
from planner import first

ROOT = Path(__file__).resolve().parent.parent
MECHANICS = ("question", "pain", "fact", "pov", "comparison", "bold_claim", "objection")
PACES = ("slow", "medium", "fast")
CUTS = ("zoom_blur", "zoom_spin")
UNITS = (5, 4, 5, 2)         # хук, внутри, щелчок, луп — 16 долей; настоящие длины считает монтаж (planner/story)
MAX_S = 10.5                 # длиннее ролик не собираем: медленнее трек — берём другой
UNITS_TOTAL = (16, 20, 24)


def visible(cfg: dict) -> dict:
    """Форматы, которые предлагаем сценаристу: «writer»: false — нет кадров или это тот же ход мысли."""
    return {k: f for k, f in fm.catalogue(cfg).items() if f.get("writer", True)}


def schema(cfg: dict, brief: dict | None = None) -> dict:
    s = lambda: {"type": "string"}                                             # noqa: E731
    obj = lambda props: {"type": "object", "properties": props, "required": list(props),  # noqa: E731
                         "additionalProperties": False}
    cand = obj({                                                               # порядок важен: сначала сцена и мысль, потом строки
        **({"opener": {"type": "string", "enum": [x["id"] for x in brief["openers"]]}} if (brief or {}).get("openers") else {}),
        "scene": s(), "format": {"type": "string", "enum": list(visible(cfg))},
        "hook_mechanic": {"type": "string", "enum": list(MECHANICS)}, "angle": s(), "story": s(),
        "hook_options": {"type": "array", "items": s()},
        "hook": s(), "hook_backup": s(), "inside": s(), "click": s(), "inside_short": s(), "click_short": s(),
        "pace": {"type": "string", "enum": list(PACES)},
        "captions": obj({"tiktok": s(), "instagram": s(), "pinned_comment": s()}),
        "why": s(), **({"voice": obj({"use": {"type": "boolean"}, "why": s()})} if critic.voiced(cfg) else {}),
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
    for fid, f in visible(cfg).items():
        ws = "any scene" if "any" in (f.get("worlds") or ["any"]) else "only " + ", ".join(fm.WORLD_EN.get(w, w) for w in f["worlds"])
        lines.append(f"- {fid} ({ws}): {f.get('how', '')}")
    tmpl = llm.section((ROOT / "agents/prompts/writer.md").read_text(encoding="utf-8"), "voice", critic.voiced(cfg))
    tmpl = llm.section(tmpl, "first", first.on())
    return tmpl.format(n=n, facts=facts, forbidden=", ".join(brand["forbidden_phrases"]),
                       unverified=", ".join(brand["unverified_claims"]),
                       forbidden_tags=", ".join(brand["forbidden_hashtags"]), formats="\n".join(lines))


# владелец 01.01: «Ни один ролик не называет проблему…» → «Начинай с 1,2,3», «Включить новое»
PROBLEM = ("\n## Tomorrow's video starts with the viewer's problem\nThe owner wants every second video to give a reason to buy. In ALL candidates "
           "`hook_mechanic` is pain and the three lines are: `hook` — a habit that is bad for condoms (\"Condoms in / your wallet?\"); `inside` — what "
           "is wrong with it, in plain words (\"Wallets bend them.\"); `click` — the case as the answer (\"Give them a case.\"). Pick another "
           "habit than the example. True, everyday reasons only: a tight pocket, sharp keys, a hot car, a thick wallet, loose foil in a bag. "
           "Never say that the case protects condoms or makes them safer, and never say that the foil is creased.")


# бриф 01.01.2027, раздел 5: первая секунда — кошелёк, потом склейка на чехол (planner/problem). Только в такие дни
OPENER = ("\n## The first second is filmed already\nFor about one second the video shows the problem itself, without the case; then a hard cut to "
          "the case, its flap is already moving, and your scene goes on as usual. In ALL candidates choose `opener` from this list and write "
          "`hook` about what is seen in it: the line has to name that thing (wallet, pocket, keys, bag) and stays on screen over both "
          "shots. Never name something that is not in the shot.")


def opener_lines(brief: dict) -> list[str]:
    """Начала дня для сценариста: id и что в них видно."""
    return [OPENER, *(f"- {x['id']}: {x['see']}" for x in brief["openers"])] if brief.get("openers") else []


def scene_lines(brief: dict) -> list[str]:
    """Сцены завтрашнего дня: место, что видно под каждой из трёх строк, какие форматы можно."""
    out, al = [], brief.get("allowed") or []
    for x in brief.get("scenes") or []:
        fs = [f for f, c, w in al if (c, w) == (x["color"], x["world"])]
        if not fs:
            continue
        out += [f"\n### {x['id']} — {x['color']} case", f"Place: {x['place']}."]
        out += [f"{k}: {t}." for k, t in zip(("OPEN (`hook`)", "INSIDE (`inside`)", "CLICK (`click`)"), x["see"])]
        if x.get("room"):
            h, *ends = x["room"]
            out.append("What this footage has room for (a longer line is dropped by the code): "
                       + "; ".join(["`hook` and `hook_backup` one row, "
                                    f"{h} words and 18 characters with spaces at most" if h <= filmed.FLAT_WORDS else
                                    f"`hook` and `hook_backup` up to {h} words on two rows, 17 characters a row at most",
                                    *(f"`{k}` one row, {n} characters with spaces at most" if n < 20 else f"`{k}` two rows, 17 characters a row at most"
                                      for k, n in zip(("inside", "click"), ends))]) + ".")
        elif x.get("words"):
            out.append(f"Here the open flap soon covers the question: `hook` and `hook_backup` have at most {x['words']} words.")
        if x.get("suits"):
            out.append(f"It suggests: {x['suits']}.")
        out.append("Formats: " + ", ".join(dict.fromkeys(fs)) + ".")
    return out


def dynamic_prompt(brief: dict, n: int = 3) -> str:
    """Меняющаяся часть: данные дня (инвентарь, архив, уроки, тренды, ротация)."""
    L = [f"Tomorrow: {brief['date']} ({brief.get('weekday', '')}). Write {n} candidates."]
    if brief.get("problem"):
        L.append(PROBLEM)
    L += opener_lines(brief)
    L.append("\n## Scenes that can be shown tomorrow (`scene` is the id)")
    L += scene_lines(brief) or ["- (none)"]
    if brief.get("blocked"):
        L.append("\nFormats resting today (used a lot lately): " + ", ".join(brief["blocked"]) + ".")
    rec = brief.get("recent") or []
    if rec:
        L.append("\n## Recent videos (newest last): format | hook mechanic | hook pattern | caption pattern | published")
        for r in rec:
            L.append(f"- {r.get('date')} | {r.get('format') or '-'} | {r.get('mechanic') or '-'} | "
                     f"{r.get('hook_pattern') or '-'} | {r.get('caption_pattern') or '-'} | "
                     f"{'yes' if r.get('published') else 'no'}")
    if brief.get("hook_words"):
        L.append("\n## Words already worn out in recent hooks and caption first lines (count) — build the hook and the"
                 " caption around something else; the code rejects hooks similar to recent ones")
        L.append(", ".join(f"{w} ×{n}" for w, n in brief["hook_words"]))
    if brief.get("closers"):
        L.append("\n## Last lines of recent videos — `click` must not repeat any of them")
        L.append(" · ".join(f"“{t}”" for t in brief["closers"]))
    if brief.get("middles"):
        L.append("\n## Second lines of the last videos — `inside` must not repeat them")
        L.append(" · ".join(f"“{t}”" for t in brief["middles"]))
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
                          "format": {"type": "json_schema", "schema": schema(cfg, brief)}},
    }


def refine_params(cfg: dict, brand: dict, brief: dict, cand: dict, asks: list[str]) -> dict:
    """Одна доработка победителя по замечаниям критика (тот же кэшированный системный промпт)."""
    p = params(cfg, brand, brief)
    p["messages"] = [{"role": "user", "content": dynamic_prompt(brief, 1) + "\n\n## Revise this candidate\n"
                      + json.dumps(cand.get("as_written") or cand, ensure_ascii=False)
                      + "\n\nCritic asks for exactly these changes:\n" + "\n".join(f"- {a}" for a in asks)
                      + "\nKeep the scene and everything else; the three lines must still be one thought. Return one"
                        " candidate in `candidates`."}]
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
def wordings(raw: dict, limits: tuple | None = None) -> list[dict]:
    """Тот же сценарий другими его же строками: ещё шесть вопросов и короткие ответ с развязкой сценарист пишет под одну мысль.
    Первым — как написано; дальше сначала то, что помещается в сцену (limits — scenes.room), и чем меньше замен, тем раньше."""
    if "beats" in raw:                                                         # запас: строки одни
        return [raw]
    own = lambda *t: [x for x in dict.fromkeys(str(x or "").strip() for x in t) if x]                              # noqa: E731
    asks = own(raw.get("hook"), raw.get("hook_backup"), *(raw.get("hook_options") or []))
    ins, ends = (own(raw.get(k), raw.get(f"{k}_short")) for k in ("inside", "click"))
    every = [(filmed.over(limits, h, i, k), (a > 0) + (b > 0) + (c > 0), a, {**raw, "hook": h, "inside": i, "click": k})
             for a, h in enumerate(asks) for b, i in enumerate(ins) for c, k in enumerate(ends)]
    return [raw, *(x[3] for x in sorted(every[1:], key=lambda x: x[:3]))]


def expand(c: dict, cfg: dict, scenes: list[dict]) -> dict:
    """Сцена и три строки → полная форма кандидата: цвет, мир и дубль сцены, биты формата, визуальный пакет. Сцены нет в
    списке — цвет пустой, и кандидат выбывает на проверках (agents/checks)."""
    if "beats" in c:                                                           # уже полная форма (запас, старые записи)
        return c
    x = next((s for s in scenes if s["id"] == str(c.get("scene") or "").strip()), None) or {}
    skel = (fm.catalogue(cfg).get(c.get("format")) or {}).get("skeleton") or []
    lines = iter((c.get("hook") or "", c.get("inside") or "", c.get("click") or ""))
    beats = [{"role": r, "need": nds[0] if nds else "none", "units": u, "on_screen": next(lines, "") if nds else ""}
             for (r, nds), u in zip(skel, UNITS)]
    pick = sum(map(ord, c.get("hook") or "")) % 2
    return {**c, "scene": x.get("id"), "color": x.get("color"), "world": x.get("world"), "take": x.get("take"),
            "place": x.get("place"), "see": x.get("see"), "act3d": x.get("act3d") or False, "scheme": x.get("scheme"), "beats": beats, "as_written": c,
            "visual_pack": {"layout": "L1", "text_anim": "reveal", "pace": c.get("pace") or "medium", "cut_style": CUTS[pick],
                            "transition_3d": "none"}}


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
    from qc.text_check import short_caption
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
        "captions": {"structure": "agent", "pinned_comment": (c.get("captions") or {}).get("pinned_comment", ""),
                     # сценарист пишет первую фразу и тег; что это и где купить, ставит код (владелец 26.12)
                     **{k_: short_caption((c.get("captions") or {}).get(k_, "")) for k_ in ("tiktok", "instagram")}},
        "agent": {"writer_why": c.get("why", "")},
        "problem": c.get("hook_mechanic") == "pain",       # ролик начинается с проблемы зрителя (agents/bank.problem_turn)
    }
    # сцена, под которую написаны строки: утром монтаж берёт её дубль (planner/story), критик видит, что в кадре
    sc.update({k_: c[k_] for k_ in ("scene", "take", "place", "see", "scheme", "story_line", "opener") if c.get(k_)})
    if sc.get("scene"):
        sc["act3d"] = c.get("act3d") or False           # середину показывает эта 3D-сцена — строки 2 и 3 написаны под неё
    if c.get("story"):
        sc["story_line"] = c["story"]
    if isinstance(c.get("voice"), dict):                  # озвучить ли: сценарист предлагает, решает оценка критика (planner/voice)
        sc["voice"] = {"use": bool(c["voice"].get("use")), "writer": str(c["voice"].get("why") or "")}
    if beats and beats[0].get("on_screen"):
        beats[0]["on_screen"] = sc["hook"]["text"][0]
    return sc
