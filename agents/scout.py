"""Разведчик (задание 17.12 §2.4): раз в 14 дней, Haiku + ≤ 5 веб-поисков → `_autoedit_state/agents/trends.json`.

1. Тренды: что сейчас работает в коротких видео про EDC, аксессуары, мужской минимализм и «sexual wellness» без
   откровенного контента — 5–10 «рецептов» (механика хука, структура, приём монтажа) со ссылкой на источник.
   Приёмы, которых монтажёр не умеет, — отдельным списком «доработок» в отчёт владельцу.
2. Reference: новые файлы в папке Reference на Диске — по 2 кадра (384 px), один вызов Haiku на файл; разбор
   кэшируется навсегда (`_autoedit_state/agents/reference_notes.json`), повторно не платим.
3. Ссылки из `Reference/links.txt` (бриф 20.12, часть B, agents/ref_links): ролик качается yt-dlp во временную
   папку, тот же разбор Haiku (~$0.004), ключ кэша — нормализованная ссылка; файл удаляется сразу после разбора.
Сценарист получает рецепты как подсказки, не как приказ. Чужие тексты и ролики не копируем — только приёмы:
чужие ролики — только для анализа, в наш монтаж из них не попадает ни кадр, ни звук, ни текст.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import subprocess
import tempfile
from pathlib import Path

from agents import llm

ROOT = Path(__file__).resolve().parent.parent
CAN_DO = ("крупная типографика на кадре, Apple-проявление слов, раскладки L1–L5", "склейки на долях музыки, наезд/смаз/свайп",
          "3D-чехол на цветном поле, тёмные 3D-вставки, финал с логотипом", "реальные планы: открыть/закрыть, внутри, в руке, "
          "улица, перчатки, студия на бумаге", "структуры: хук → факт → открытие → луп; проблема → решение; вопрос → ответ",
          "музыка без слов, SFX вжух/щелчок")

TREND_SYSTEM = """You are a trend scout for a small DTC brand that makes 6–10 s vertical product videos automatically \
(TikTok / Instagram Reels). Product: Plaire, a slim eco-leather condom case that looks like a mini wallet. Niche: \
everyday carry (EDC), men's accessories, minimalist design objects, sexual wellness without explicit content.

Search the web (at most 5 searches) for what works right now in short product videos in these niches: hook \
mechanics, video structures and editing techniques. Prefer recent articles, creator breakdowns and platform \
reports. Do not copy anyone's text or video; extract the reusable technique.

Return JSON with 5–10 recipes. For each: mechanic (hook mechanic), structure (beats in order), technique (editing or \
text technique), source (URL you actually read), can_do (true only if our editor can already do it — it can: %s), \
note (one line, in Russian, why it works). Put techniques our editor cannot do yet into editor_todo (one line each, in \
Russian).""" % "; ".join(CAN_DO)

REF_SYSTEM = """You analyse a reference ad the owner of a small brand saved for inspiration (2 frames from one \
video). Describe only reusable techniques, never copy text or brand elements. Return JSON: hook (how the first frame \
grabs attention), structure (what happens, in order), technique (editing, camera, typography, lighting), can_do \
(true if an editor that can do the following could reproduce it: %s), note (one line in Russian).""" % "; ".join(CAN_DO)


def trend_schema() -> dict:
    s = {"type": "string"}
    rec = {"type": "object", "properties": {"mechanic": s, "structure": s, "technique": s, "source": s,
                                            "can_do": {"type": "boolean"}, "note": s},
           "required": ["mechanic", "structure", "technique", "source", "can_do", "note"], "additionalProperties": False}
    return {"type": "object", "properties": {"recipes": {"type": "array", "items": rec},
                                             "editor_todo": {"type": "array", "items": s}},
            "required": ["recipes", "editor_todo"], "additionalProperties": False}


def ref_schema() -> dict:
    s = {"type": "string"}
    return {"type": "object", "properties": {"hook": s, "structure": s, "technique": s, "can_do": {"type": "boolean"},
                                             "note": s},
            "required": ["hook", "structure", "technique", "can_do", "note"], "additionalProperties": False}


def due(cfg: dict, trends: dict, today: dt.date) -> bool:
    every = int((cfg.get("agents") or {}).get("scout_every_days", 14))
    last = (trends or {}).get("date")
    return not last or (today - dt.date.fromisoformat(last)).days >= every


def trends_call(client, spend: llm.Spend, cfg: dict, today: dt.date) -> dict:
    ac = cfg.get("agents") or {}
    msgs = [{"role": "user", "content": f"Today is {today.isoformat()}. Find 5–10 recipes."}]
    params = {"model": ac.get("scout_model", "claude-haiku-5-5"),
              "max_tokens": int((ac.get("max_tokens") or {}).get("scout", 6000)),
              "system": llm.system_blocks(TREND_SYSTEM, ttl="5m"),
              "tools": [{"type": "web_search_20260318", "name": "web_search",
                         "max_uses": int(ac.get("scout_max_searches", 5))}],
              "output_config": {"effort": (ac.get("effort") or {}).get("scout", "low"),
                                "format": {"type": "json_schema", "schema": trend_schema()}},
              "messages": msgs}
    est = 0.06 + params["max_tokens"] * 0.5 / 1e6
    msg = None
    for _ in range(3):                                   # pause_turn — сервер не закончил поиски: продолжаем
        msg, _via = llm.call(client, spend, "scout", {**params, "messages": msgs}, est_usd=est, batch=False)
        if msg.stop_reason != "pause_turn":
            break
        msgs = msgs + [{"role": "assistant", "content": msg.content}]
    return llm.parse_json(msg)


def frames_of(video: Path, n: int, px: int, out_dir: Path) -> list[Path]:
    """n кадров (на 30 % и 70 % длины) по длинной стороне px."""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(video)], capture_output=True, text=True).stdout.strip() or 0)
    out = []
    for i, frac in enumerate((0.3, 0.7)[:n]):
        p = out_dir / f"{video.stem}_{i}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * frac:.2f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale='if(gt(iw,ih),{px},-2)':'if(gt(iw,ih),-2,{px})'", str(p)], check=True)
        out.append(p)
    return out


def reference_call(client, spend: llm.Spend, cfg: dict, frames: list[Path]) -> dict:
    ac = cfg.get("agents") or {}
    content = []
    for f in frames:
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                     "data": base64.standard_b64encode(f.read_bytes()).decode("ascii")}})
    content.append({"type": "text", "text": "Analyse this reference."})
    params = {"model": ac.get("scout_model", "claude-haiku-5-5"), "max_tokens": 1500,
              "system": REF_SYSTEM, "messages": [{"role": "user", "content": content}],
              "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": ref_schema()}}}
    msg, _ = llm.call(client, spend, "scout", params, est_usd=0.004, batch=False)
    return llm.parse_json(msg)


def run(client, spend: llm.Spend, cfg: dict, drive, today: dt.date, work: Path, max_refs: int = 12) -> dict:
    """Тренды + новые файлы Reference. → новое содержимое trends.json (старые разборы Reference сохраняются)."""
    st = cfg["drive"]["state"]
    old = drive.read_json(f"{st}/agents/trends.json", {}) or {}
    out = {"date": today.isoformat(), "recipes": [], "editor_todo": [], "errors": []}
    try:
        t = trends_call(client, spend, cfg, today)
        out["recipes"] = (t.get("recipes") or [])[:10]
        out["editor_todo"] = t.get("editor_todo") or []
    except (llm.AgentOff, llm.AgentFailed) as e:
        out["errors"].append(f"тренды: {e}")
        out["recipes"], out["editor_todo"] = old.get("recipes", []), old.get("editor_todo", [])
    notes = drive.read_json(f"{st}/agents/reference_notes.json", {}) or {}
    ref_dir = work / "reference"
    ref_dir.mkdir(parents=True, exist_ok=True)
    ac = cfg.get("agents") or {}
    done = 0
    try:
        files = [f for f in drive.list_files(cfg["drive"]["reference"], missing_ok=True)
                 if f["Name"].lower().endswith((".mp4", ".mov", ".m4v", ".webm"))]
    except Exception as e:                               # noqa: BLE001
        files = []
        out["errors"].append(f"Reference: {e}")
    for f in files:
        key = f"{f['Name']}#{f.get('Size')}"
        if key in notes or done >= max_refs:
            continue
        try:
            v = drive.download(cfg["drive"]["reference"], f["Name"], ref_dir / f["Name"], f.get("Size"), f.get("ID"))
            fr = frames_of(v, int(ac.get("scout_reference_frames", 2)), int(ac.get("scout_reference_px", 384)), ref_dir)
            notes[key] = {"name": f["Name"], "date": today.isoformat(), **reference_call(client, spend, cfg, fr)}
            v.unlink(missing_ok=True)
            done += 1
        except (llm.AgentOff, llm.AgentFailed) as e:
            out["errors"].append(f"Reference {f['Name']}: {e}")
            break
        except Exception as e:                           # noqa: BLE001 — один файл не должен ронять разведку
            out["errors"].append(f"Reference {f['Name']}: {type(e).__name__}")
    links_res = links_run(client, spend, cfg, drive, today, notes, ac)
    out["links"] = links_res["summary"]
    out["reference_new"] = done
    out["reference_total"] = len(notes)
    drive.write_json(f"{st}/agents/reference_notes.json", notes)
    drive.write_json(f"{st}/agents/trends.json", out)
    return {**out, "reference_notes": notes, "links_state": {"links": links_res["links"], "state": links_res["state"]}}


def links_run(client, spend: llm.Spend, cfg: dict, drive, today: dt.date, notes: dict, ac: dict) -> dict:
    """Ссылки links.txt без разбора → yt-dlp во временную папку → 2 кадра → Haiku (как файл Reference).
    Не скачалось — строка в отчёт, ссылка failed: повтор через 7 дней, не больше 3 попыток (agents/ref_links)."""
    from agents import ref_links

    links, state, err = ref_links.load(drive, cfg)
    rc = cfg.get("reference_links") or {}
    summary = {"total": len(links), "new": 0, "lines": [err] if err else []}
    if not links or not rc.get("enabled", True):
        return {"links": links, "state": state, "summary": summary}
    for ln in links:
        key = ln["url"]
        if key in notes or summary["new"] >= int(rc.get("max_per_run", 10)):
            continue
        if not ref_links.may_try(state.get(key), today):
            continue
        with tempfile.TemporaryDirectory(prefix="plaire_link_") as td:
            try:
                v = ref_links.fetch(key, Path(td) / "dl", cfg)
            except ref_links.FetchFailed as e:
                summary["lines"].append(ref_links.fail_line(ln, ref_links.mark(state, ln, today, False, str(e))))
                continue
            ref_links.mark(state, ln, today, True)
            try:
                fr = frames_of(v, int(ac.get("scout_reference_frames", 2)), int(ac.get("scout_reference_px", 384)),
                               Path(td))
                notes[key] = {"name": f"ссылка ({ref_links.site(key)})", "url": key, "date": today.isoformat(),
                              **reference_call(client, spend, cfg, fr)}
                summary["new"] += 1
            except (llm.AgentOff, llm.AgentFailed) as e:
                summary["lines"].append(f"Разбор ссылок остановлен: {e}")
                break
            except Exception as e:                       # noqa: BLE001 — одна ссылка не роняет разведку
                summary["lines"].append(f"Ссылка из строки {ln.get('line')}: разбор не вышел ({type(e).__name__})")
    ref_links.save(drive, cfg, state)
    return {"links": links, "state": state, "summary": summary}


def hints(trends: dict, notes: dict | None = None, limit: int = 10) -> list[str]:
    """Подсказки сценаристу: только то, что монтажёр уже умеет."""
    out = [f"{r['mechanic']} · {r['structure']} · {r['technique']} ({r.get('source', '')})"
           for r in (trends or {}).get("recipes") or [] if r.get("can_do")]
    for n in list((notes or {}).values())[-6:]:
        if n.get("can_do"):
            out.append(f"reference: hook {n.get('hook')} · {n.get('structure')} · {n.get('technique')}")
    return out[:limit]
