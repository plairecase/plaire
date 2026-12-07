#!/usr/bin/env python3
"""Обложки v3 — проверка на архиве (docs/covers-v3.md §9).

    python -m scripts.make_covers --mode test            # 10 последних роликов из Done → Done/_covers_test/
    python -m scripts.make_covers --mode test --n 4 --no-claude

Для каждого ролика берёт его отрезки из манифеста (`source_clips`), собирает обложку тем же кодом, что и монтаж дня
(covers.run), и кладёт в Done/_covers_test/<id>/cover.jpg + cover_grid.jpg и общий лист сравнения
Done/_covers_test/contact_sheet.jpg (обложка, исходный кадр, рецепт). Опубликованные обложки и состояние
(covers_index.json) не трогает; пишет только в Done/_covers_test. Расход Claude идёт в общий журнал агентов.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analyze import drive                      # noqa: E402
from covers import run as covers_run           # noqa: E402
from planner import daily_format               # noqa: E402
from planner.templates import Segment          # noqa: E402

WORK = ROOT / "work" / "covers_test"
REMOTION = ROOT / "remotion"
TEST_DIR = "_covers_test"


def last_items(state: str, n: int) -> list[dict]:
    """Последние n роликов по манифестам (новые первыми), только те, что лежат в Done."""
    names = sorted((f["Name"] for f in drive.list_files(f"{state}/manifests") if f["Name"].endswith(".json")),
                   reverse=True)
    out = []
    for nm in names:
        man = drive.read_json(f"{state}/manifests/{nm}", {}) or {}
        for it in reversed(man.get("items") or []):
            if it.get("source_clips") and (it.get("files") or {}).get("music"):
                out.append({**it, "_date": man.get("date") or nm[:10]})
        if len(out) >= n:
            break
    return out[:n]


def segments_for(item: dict, by_id: dict) -> list[Segment]:
    segs = []
    for sc in item["source_clips"]:
        fid, _, rng = sc.partition("#")
        a, _, b = rng.partition("-")
        f = by_id.get(fid)
        if not f:
            continue
        a, b = float(a), float(b)
        shot = next((s for s in f.get("shots", []) if s["start"] - 0.05 <= a and b <= s["end"] + 0.05), None) \
            or min(f.get("shots", []) or [{}], key=lambda s: abs(s.get("start", 0) - a))
        v = shot.get("vision") or {}
        segs.append(Segment(file_id=fid, name=f["name"], shot_id=shot.get("id", f"{fid}@{a:.2f}"),
                            src_start=round(a, 3), src_dur=round(b - a, 3), hdr=bool((f.get("probe") or {}).get("hdr")),
                            bbox=v.get("case_bbox") or [0.25, 0.25, 0.5, 0.5]))
    return segs


def publish_compatible(jpg: Path) -> str | None:
    """Как scripts/publish.py.cover_public_url читает обложку (только чтение, без публикации)."""
    from PIL import Image
    try:
        im = Image.open(jpg).convert("RGB")
    except Exception as e:                               # noqa: BLE001
        return f"не открылась: {e}"
    return None if im.size == (1080, 1920) else f"размер {im.size}, publish.py растянет до 1080×1920"


def contact_sheet(rows: list[dict], out: Path) -> None:
    """Пары «обложка | исходный кадр» с подписью (рецепт, кадр), по 5 пар в ряд."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    tw, th, lab = 300, 533, 64
    font = ImageFont.truetype(str(REMOTION / "public" / "fonts" / "TikTokSans-500-normal.ttf"), 17) \
        if (REMOTION / "public" / "fonts" / "TikTokSans-500-normal.ttf").exists() else ImageFont.load_default()
    tiles = []
    for r in rows:
        tile = np.full((th + lab, tw * 2 + 8, 3), 255, np.uint8)
        for k, key in enumerate(("cover", "src")):
            p = r.get(key)
            img = cv2.imread(str(p)) if p and Path(p).exists() else None
            if img is None:
                img = np.full((th, tw, 3), 225, np.uint8)
            tile[:th, k * (tw + 8):k * (tw + 8) + tw] = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        pil = Image.fromarray(cv2.cvtColor(tile, cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(pil)
        d.text((6, th + 6), r["title"], fill=(20, 20, 20), font=font)
        d.text((6, th + 32), r["line"][:70], fill=(190, 30, 30) if r.get("failed") else (90, 90, 90), font=font)
        tiles.append(cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR))
    per = 5
    while len(tiles) % per:
        tiles.append(np.full_like(tiles[0], 255))
    pad = lambda t: cv2.copyMakeBorder(t, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=(255, 255, 255))   # noqa: E731
    sheet = np.vstack([np.hstack([pad(t) for t in tiles[i:i + per]]) for i in range(0, len(tiles), per)])
    cv2.imwrite(str(out), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="test", choices=["test"])
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--no-claude", action="store_true", help="без Claude (кадр по баллам, без визуальной проверки)")
    args = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text())
    dcfg = cfg["drive"]
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    items = last_items(dcfg["state"], args.n)
    print(f"Роликов для проверки: {len(items)}", flush=True)
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    by_id = {f.get("id"): f for f in index.get("files", {}).values()}
    by_name = {f["name"]: f for f in index.get("files", {}).values()}
    local: dict[str, Path] = {}

    def get_src(name: str) -> Path:
        if name not in local:
            f = by_name[name]
            print(f"  исходник {name}", flush=True)
            local[name] = drive.download(dcfg["sources"], f.get("path") or name, ROOT / "work" / "src" / name,
                                         f.get("size"), f.get("id"))
        return local[name]

    visible = {s["id"]: (s.get("vision") or {}).get("case_visible_ratio")
               for f in index.get("files", {}).values() for s in f.get("shots", [])}
    jobs = []
    for k, it in enumerate(reversed(items)):            # от старых к новым: правила «подряд» как в жизни
        where = (it.get("files") or {}).get("music", "").rsplit("/", 1)[0]          # «2026-12-06/3» — уникально
        sid = where.replace("/", "_n") if where else f"{it.get('id') or 'item'}_{k}"
        jobs.append({"name": sid, "segments": segments_for(it, by_id), "color": it.get("color") or "cognac",
                     "world": it.get("world"), "day": it["_date"], "seed": 1000 + k,
                     "cover": it.get("cover_block") or daily_format.cover_block(it.get("color") or "cognac", 1000 + k),
                     "series": it["series"] if isinstance(it.get("series"), dict) and it["series"].get("n") else None,
                     "out_dir": WORK / sid, "visible": visible, "_item": it})
    cov_index = drive.read_json(f"{dcfg['state']}/covers_index.json", {"items": []})
    budget_data = drive.read_json(f"{dcfg['state']}/agents_budget.json", {})
    claude = None if args.no_claude else covers_run.claude_for(cfg)
    res, _, budget_new = covers_run.build_all(jobs, get_src=get_src, remotion=REMOTION, work=WORK, index=cov_index,
                                              budget_data=budget_data, cfg=cfg, claude=claude,
                                              log=lambda m: print(m, flush=True))
    rows, L = [], [f"# Обложки v3 — проверка на {len(jobs)} роликах", ""]
    recipes = []
    for j, r in zip(jobs, res):
        it = j["_item"]
        where = (it.get("files") or {}).get("music", "").rsplit("/", 1)[0]
        title = f"{where or j['name']} · {j['color']}"
        if r.get("status") == "ok":
            recipes.append(r["recipe"])
            pub = publish_compatible(Path(r["files"]["cover"]))
            rows.append({"title": title, "line": f"{r['recipe']}  {r['frame']}", "cover": r["files"]["cover"],
                         "src": r["files"]["src"]})
            L.append(f"- {title}: ✅ {r['recipe']}, кадр {r['frame']}, ΔE {r['delta_e']}, текст «{r['cover_text']}», "
                     f"попыток {r['attempts']}, маска {r['mask']['model']} IoU {r['mask']['iou']}; "
                     f"publish.py: {pub or 'читает как есть'}; " + "; ".join(r.get("notes", [])[:2]))
        else:
            rows.append({"title": title, "line": "cover: failed — " + r.get("reason", ""), "failed": True})
            L.append(f"- {title}: ❌ cover: failed — {r.get('reason', '')}")
    from covers import recipe as rcp
    pairs = [(a, b, rcp.diff(a, b)) for i, a in enumerate(recipes) for b in recipes[i + 1:]]
    L += ["", f"Обложек: {len(recipes)} из {len(jobs)}; одинаковых рецептов: {len(recipes) - len(set(recipes))}; "
          f"минимум различий между любыми двумя: {min((d for *_, d in pairs), default='—')} осей"]
    if claude:
        u = claude["usage"]
        L.append(f"Claude ({claude['model']}): {u.calls} запросов ≈ ${u.cost_usd:.3f}")
    sheet = WORK / "contact_sheet.jpg"
    contact_sheet(rows, sheet)
    shutil.copy2(sheet, ROOT / "work" / "cover_contact_sheet.jpg")
    # только Done/_covers_test (опубликованные обложки и covers_index.json не трогаем)
    up = WORK / "_upload"
    up.mkdir()
    shutil.copy2(sheet, up / "contact_sheet.jpg")
    for j, r in zip(jobs, res):
        if r.get("status") == "ok":
            (up / j["name"]).mkdir()
            for f in ("cover.jpg", "cover_grid.jpg"):
                shutil.copy2(Path(j["out_dir"]) / f, up / j["name"] / f)
    md = "\n".join(L)
    (up / "report.md").write_text(md + "\n", encoding="utf-8")
    (ROOT / "work" / "covers_report.md").write_text(md + "\n", encoding="utf-8")
    drive.upload_dir(up, f"{dcfg['done']}/{TEST_DIR}")
    if claude:
        drive.write_json(f"{dcfg['state']}/agents_budget.json", budget_new)
    print(md, flush=True)
    import os
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
