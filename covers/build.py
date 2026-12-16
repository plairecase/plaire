"""Обложка v3 для одного ролика: кадр → рецепт → обработка → графика и текст (Remotion) → QC → cover.jpg.

До 3 попыток (провал QC → следующий рецепт или следующий кандидат кадра). Рецепт, который не подходит кадру
(нет места, увеличение > 1.5×, контраст не вытянуть), попыткой не считается — просто берётся следующий.
Если обложка не прошла за 3 попытки, ролик всё равно уходит в Done, в отчёте — `cover: failed`.
"""
from __future__ import annotations

import json
import re
import os
import subprocess
from pathlib import Path

from covers import grade, layout, qc, recipe as rcp, segment, select_frame

ATTEMPTS = 3
MAX_RECIPES = 600          # все совместимые; провалившаяся геометрия дальше не перебирается


def pick_text(cover: dict, index: dict) -> dict:
    """«Критик»: cover_text не повторяет последние 30 обложек; иначе — первый свежий вариант сценариста
    (`cover_options`). Текст не придумывается: только из блока сценариста."""
    used = [it.get("text") for it in index.get("items", [])[-30:] if it.get("text")]
    opts = [cover.get("cover_text", "")] + list(cover.get("cover_options") or [])
    opts = [o for o in opts if o is not None]
    fresh = [o for o in opts if layout.plain(o) not in used] if any(opts) else opts
    if not fresh:                                        # всё было — самый давний
        fresh = sorted(opts, key=lambda o: max([i for i, u in enumerate(used) if u == layout.plain(o)] or [-1]))
    out = dict(cover)
    out["cover_text"] = fresh[0] if fresh else ""
    return out


def _bclass(B: str) -> str:
    """Тон фона: светлая студия (B2, B4), тёмная (B3, B5), реальный фон (B1)."""
    return {"B2": "light", "B4": "light", "B3": "dark", "B5": "dark"}.get(B, B)


def _api_err(e: Exception) -> str:
    """Короткая причина ошибки API (текст сообщения, а не весь ответ)."""
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        msg = (body.get("error") or {}).get("message")
        if msg:
            return f"{getattr(e, 'status_code', '')} {msg}"[:160]
    return str(e)[:160]


def _render(props: dict, png: Path, remotion: Path, work: Path, name: str) -> None:
    pf = work / f"cover_{name}_props.json"
    pf.write_text(json.dumps(props, ensure_ascii=False))
    cmd = ["npx", "remotion", "still", "src/index.ts", "cover-still", str(png), f"--props={pf}", "--log=error"]
    if os.environ.get("REMOTION_BROWSER"):
        cmd.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")
    res = subprocess.run(cmd, cwd=remotion, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not png.exists():
        raise RuntimeError(f"Remotion still: {(res.stderr or res.stdout)[-300:]}")


def _save_jpg(bgr, path: Path) -> int:
    """JPEG q92 sRGB; если файл > 1.5 МБ — q90 / q88 (качество в отчёте)."""
    import cv2
    from PIL import Image
    im = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    for q in (92, 90, 88, 85):
        im.save(path, "JPEG", quality=q, optimize=True)
        if path.stat().st_size <= qc.MAX_BYTES:
            return q
    return q


def _overlaps(case_box, rects, m=24) -> bool:
    bx, by, bw, bh = case_box
    return any(not (x + w + m <= bx or bx + bw + m <= x or y + h + m <= by or by + bh + m <= y) for x, y, w, h in rects)


def make(segments: list, *, name: str, color: str, cover: dict, get_src, out_dir: Path, remotion: Path, work: Path,
         index: dict, day: list[str], seed: int, world: str | None = None, series: dict | None = None,
         claude: dict | None = None, budget=None, visible: dict | None = None, log=print) -> dict:
    """→ {"status": "ok"|"failed", "recipe", "frame", "phash", ...}. claude: {"client", "model", "usage"} или None."""
    import cv2
    import numpy as np
    out_dir.mkdir(parents=True, exist_ok=True)
    (remotion / "public" / "covers").mkdir(parents=True, exist_ok=True)
    cover = pick_text(cover or {}, index)
    text = cover.get("cover_text", "")
    facts = rcp.facts_of(cover)
    history = [it["recipe"] for it in index.get("items", []) if it.get("recipe")]
    notes: list[str] = []
    cands = select_frame.candidates(segments, get_src, color, index, log=log, visible=visible)
    if not cands:
        why = select_frame.rejected_text(select_frame.LAST_REJECTED)
        return {"status": "failed", "reason": "нет годного кадра" + (f" (отсеяно — {why})" if why else ""),
                "notes": notes}
    top = cands[:select_frame.TOP_N]
    order = list(range(len(top)))
    if claude and claude.get("off"):
        notes.append(f"Claude выключен до конца запуска ({claude['off']})")
        claude = None
    cost0 = claude["usage"].cost_usd if claude else 0.0
    if claude and len(top) > 1 and (budget is None or budget.allow(0.01)):
        try:
            k, why = select_frame.ask_best(top, claude["client"], claude["model"], claude["usage"])
            order = [k] + [i for i in order if i != k]
            notes.append(f"кадр выбрал Claude: {why}")
        except Exception as e:                           # noqa: BLE001 — без API: лучший по баллам
            notes.append(f"выбор кадра без Claude ({_api_err(e)})")
            claude["off"] = _api_err(e)                  # нет кредита/ключа — больше не спрашиваем в этом запуске
    elif claude:
        notes.append("лимит бюджета агентов — кадр по сумме баллов, без Claude")
    else:
        notes.append("кадр по сумме баллов (Claude выключен)")
    frames = [top[i] for i in order] + cands[len(top):len(top) + 4]
    attempts, skipped, fails = 0, {}, []
    too_alike: set[str] = set()
    for fi, cand in enumerate(frames):
        if attempts >= ATTEMPTS:
            break
        try:
            full = select_frame.full_frame(get_src(cand["file"]), cand["t"], cand["hdr"], cand["bbox_src"])
        except Exception as e:                           # noqa: BLE001
            notes.append(f"кадр {cand['file']}@{cand['t']}: {e}")
            continue
        workimg = cv2.resize(full, (grade.W, grade.H), interpolation=cv2.INTER_AREA)
        mk = segment.masks(workimg, color)
        if mk is None:
            notes.append(f"кадр {cand['file']}@{cand['t']}: маска чехла не найдена")
            skipped["маска не найдена"] = skipped.get("маска не найдена", 0) + 1
            continue
        ok_m, why_m = segment.mask_check(mk, workimg, color)   # движки качества, этап C §4.1
        mk["check"] = "ok" if ok_m else why_m
        if not ok_m:
            mk["clean"] = False                          # маска с дырами / не по размеру — без вырезки на студийный фон
            notes.append(f"кадр {cand['file']}@{cand['t']}: {why_m} — без вырезки (B2–B4)")
        bgl = workimg[mk["fg"] < 0.1]
        dark = float(bgl.mean()) / 255 < 0.25 if len(bgl) else False
        street = (world or "").startswith(("street", "life", "pocket"))     # тёмная студия — не улица
        bx = grade._bbox(mk["case"])
        side = "right" if bx[0] + bx[2] / 2 >= grade.W * 0.45 else "left"
        ctx = {"clean_mask": mk["clean"], "street": street, "dark_bg": dark, "words": len(layout.plain(text).split()),
               "chars": len(layout.plain(text)), "facts": facts, "series_n": (series or {}).get("n"),
               "color": color}
        bad_geo: set = set()
        recipes = rcp.generate(ctx, history, day, seed + fi, series=series, limit=MAX_RECIPES)
        if not recipes:
            skipped["нет совместимых рецептов"] = skipped.get("нет совместимых рецептов", 0) + 1
        for r in recipes:
            if attempts >= ATTEMPTS:
                break
            if _bclass(r["B"]) in too_alike or r["C"] in too_alike:   # похожа на недавнюю — меняем фон и кадр
                continue
            rs = rcp.fmt(r)
            gkey = (r["C"], r["B"] in ("B2", "B3", "B4"), r["B"] == "B4", r["T"])
            if gkey in bad_geo:                          # та же геометрия уже не встала — не перебираем мелочи
                continue
            try:
                tl = layout.text_layout(r["T"], cover, case_side="right" if r["C"] == "C4" else side)
                try:
                    geo = grade.plan_geometry(r, mk["case"], mk["touch"], tl["bottom"],
                                              side="right" if r["T"] == "T4" else side,
                                              min_area=qc.AREA_MIN if r["C"] in ("C1", "C2") else 0.0)
                except grade.Infeasible:
                    bad_geo.add(gkey)
                    raise
                comp = grade.compose(full, mk, r, seed, geo)
                cbox = comp["case_box"]
                area = float((comp["case"] > 0.5).mean())
                if r["C"] in ("C1", "C2") and area < qc.AREA_MIN:
                    raise grade.Infeasible(f"{r['C']}: чехол {area:.0%} < 18 % площади")
                rects = [it["rect"] for it in tl["items"]] + ([tl["card"]] if tl["card"] else [])
                if _overlaps(cbox, rects) or _overlaps(comp["obj_box"], rects, 12):
                    bad_geo.add(gkey)
                    raise grade.Infeasible("текст на чехле или руке")
                gr = layout.graphics(r["G"], cbox, comp["case"], facts, ctx["series_n"], rects + [list(cbox)])
                labels = []
                for g in gr:
                    if g["type"] in ("callout", "measure"):
                        labels.append({"kind": "label", "rect": g["rect"], "lines": [[{"t": g["label"], "accent": False}]]})
                    if g["type"] == "grid":
                        labels.append({"kind": "label", "rect": g["rect"], "lines": [[{"t": x, "accent": False}] for x in g["rows"]]})
                img, ratios = layout.ensure_contrast(comp["img"], comp["fg"], tl["items"] + labels, log=log)
            except (grade.Infeasible, layout.NoRoom) as e:
                key = re.sub(r"\d+(?:[.,]\d+)?\s*%?", "#", str(e))[:70]
                skipped[key] = skipped.get(key, 0) + 1
                continue
            attempts += 1
            errs: list[str] = []
            # --- QC обработки (до текста)
            excl = comp["sweep"].copy()
            for g in gr:
                if g.get("dot_rect"):
                    x, y, w, h = g["dot_rect"]
                    excl[max(0, y):y + h, max(0, x):x + w] = True
            de = grade.case_delta_e(comp["ref"], img, comp["case"], excl)
            if de > qc.DE_MAX:
                errs.append(f"ΔE на чехле {de:.2f} > {qc.DE_MAX}")
            clip = grade.clipping(img, comp["case"])
            clip_src = grade.clipping(comp["ref"], comp["case"])
            if clip >= 0.02 and clip > clip_src + 0.005:   # блики/провалы самого исходника — не наша обработка
                errs.append(f"клиппинг на чехле {clip:.1%} (в исходнике {clip_src:.1%})")
            elif clip >= 0.02:
                notes.append(f"блики/провалы на чехле уже в исходнике ({clip_src:.1%}), обработка их не добавила")
            if r["B"] in ("B2", "B3", "B4") and mk["iou"] < 0.9:
                errs.append(f"маска нечистая (IoU {mk['iou']:.2f} < 0.9) — {r['B']} запрещён")
            errs += rcp.unique_errors(r, history, day)
            errs += qc.text_errors(tl["items"], text)
            if len(gr) + (1 if tl["card"] else 0) > 2:
                errs.append("больше 2 графических элементов")
            if errs:                                     # не рендерим заведомо негодное (рендер ≈ 25 с)
                fails.append(f"{rs} [{cand['file']}@{cand['t']:.2f}]: " + "; ".join(errs))
                log(f"  обложка {name}: попытка {attempts} ({rs}) — {'; '.join(errs)}")
                continue
            # --- рендер
            base = remotion / "public" / "covers" / f"{name}_bg.png"
            cv2.imwrite(str(base), img)
            fg_rel = None
            if any(g["type"] == "index" for g in gr):
                rgba = np.dstack([img, (np.clip(comp["fg"], 0, 1) * 255).astype(np.uint8)])
                cv2.imwrite(str(remotion / "public" / "covers" / f"{name}_fg.png"), rgba)
                fg_rel = f"covers/{name}_fg.png"
            light = layout.colors_for(img, [0, 0, grade.W, grade.H])["light"]
            for g in gr:
                g.pop("rect", None), g.pop("dot_rect", None), g.pop("line_rect", None)
            items = [{k: v for k, v in it.items() if k not in ("rect", "on_card", "scrim", "width")} for it in tl["items"]]
            lab_color = labels[0].get("color", layout.INK) if labels else layout.INK
            props = {"image": f"covers/{name}_bg.png", "fg": fg_rel, "items": items, "card": tl["card"],
                     "graphics": gr, "line": layout.MUTED if light else "#E7E2DA", "labelColor": lab_color}
            png = work / f"cover_{name}.png"
            try:
                _render(props, png, remotion, work, name)
            except Exception as e:                       # noqa: BLE001
                fails.append(f"{rs}: {e}")
                continue
            rendered = cv2.imread(str(png))
            if qc.red_pixels(rendered, img) > 0.0002:
                errs.append("на обложке красный")
            uerr, ph = qc.uniqueness(rendered, index)
            errs += uerr
            if uerr:
                too_alike |= {_bclass(r["B"]), r["C"]}
            jpg, grid = out_dir / "cover.jpg", out_dir / "cover_grid.jpg"
            q = _save_jpg(rendered, jpg)
            _save_jpg(rendered[qc.GRID[0]:qc.GRID[1]], grid)
            errs += qc.file_errors(jpg)
            vis = None
            if not errs and claude and not claude.get("off") and (budget is None or budget.allow(0.01)):
                try:
                    vis = qc.vision(jpg, full, color, claude["client"], claude["model"], claude["usage"])
                    if vis["failed"]:
                        errs.append("визуально: " + ", ".join(vis["failed"]) + (f" ({vis.get('notes', '')[:80]})"))
                except Exception as e:                   # noqa: BLE001
                    notes.append(f"визуальная проверка обложки не выполнена ({_api_err(e)})")
                    claude["off"] = _api_err(e)
            if errs:
                fails.append(f"{rs} [{cand['file']}@{cand['t']:.2f}]: " + "; ".join(errs))
                log(f"  обложка {name}: попытка {attempts} ({rs}) — {'; '.join(errs)}")
                continue
            if budget is not None and claude:
                budget.add(claude["usage"].cost_usd - cost0)
            src_small = cv2.resize(full, (540, 960), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(work / f"coversrc_{name}.jpg"), src_small, [cv2.IMWRITE_JPEG_QUALITY, 85])
            entry = {"id": name, "recipe": rs, "frame": f"{cand['file']}@{cand['t']:.2f}",
                     "frame_src": {"file": cand["file"], "t": cand["t"]}, "frame_phash": cand["phash"],
                     "phash": ph, "thumb": qc.thumb_b64(rendered), "text": layout.plain(text)}
            log(f"  обложка {name}: {rs}, кадр {entry['frame']}, ΔE {de:.2f}, попытка {attempts}"
                + (f"; апскейл {comp['upscale']}× — {comp.get('esr_note') or comp.get('upscaler')}"
                   if comp.get("upscaler") else ""))
            return {"status": "ok", "recipe": rs, "frame": entry["frame"], "phash": ph, "attempts": attempts,
                    "delta_e": round(de, 2), "contrast": ratios, "mask": {"model": mk["model"], "iou": mk["iou"]},
                    "upscale": comp["upscale"], "upscaler": comp.get("upscaler") or "",
                    "upscaler_note": comp.get("esr_note") or "", "mask_check": mk.get("check") or "",
                    "zoom": round(geo["zoom"], 3), "jpeg_q": q, "cover_text": text,
                    "vision": vis, "notes": notes, "skipped": skipped, "index_entry": entry,
                    "files": {"cover": str(jpg), "grid": str(grid), "src": str(work / f"coversrc_{name}.jpg")}}
    if budget is not None and claude:
        budget.add(claude["usage"].cost_usd - cost0)
    for f in ("cover.jpg", "cover_grid.jpg"):
        (out_dir / f).unlink(missing_ok=True)            # не прошла — в Done не кладём
    why_skip = ", ".join(f"{k}: {v}" for k, v in sorted(skipped.items(), key=lambda x: -x[1])[:4])
    return {"status": "failed", "reason": "; ".join(fails[-3:]) or (
                f"ни один рецепт не подошёл кадрам ({len(frames)} кадров; " + (why_skip or "рецептов нет") + ")"),
            "attempts": attempts, "skipped": skipped, "notes": notes}
