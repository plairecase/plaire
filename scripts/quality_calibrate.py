"""Калибровка порогов движков качества (этап A) на реальных планах индекса — только чтение, ничего не пишет.

  python -m scripts.quality_calibrate [--limit 40]

Для каждого плана: тряска (индекс), яркость (индекс), шум по тёмным местам (как при нарезке) и, если тряска выше
порога, — сколько кадра съест стабилизация. Таблица — в лог запуска (имена файлов, без ID Диска).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from analyze import drive
from planner import media
from planner.templates import framing
from render import clean

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text())
    dcfg = cfg["drive"]
    q = clean.defaults(cfg.get("quality"))
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    rows = []
    t0 = time.time()
    for f in (index.get("files") or {}).values():
        if f.get("deleted"):
            continue
        for s in f.get("shots") or []:
            m, v = s.get("metrics") or {}, s.get("vision") or {}
            if not v or m.get("shake") is None:
                continue
            rows.append((f, s))
    rows.sort(key=lambda fs: -(fs[1]["metrics"].get("shake") or 0))
    print(f"планов: {len(rows)}; порог тряски {q['stabilize_shake_min']}, шума {q['denoise_noise_min']}, "
          f"яркость ниже {q['denoise_exposure_max']}", flush=True)
    print("| файл | сцена | мир | тряска | яркость | шум | стаб. кроп | решение |", flush=True)
    print("|---|---|---|---|---|---|---|---|", flush=True)
    src_dir = WORK / "src"
    for f, s in rows[:args.limit]:
        m, v = s["metrics"], s["vision"]
        try:
            src = drive.download(dcfg["sources"], f.get("path") or f["name"], src_dir / f["name"], f.get("size"), f.get("id"))
        except Exception as e:                           # noqa: BLE001
            print(f"| {f['name']} | — | — | — | — | — | — | не скачался: {str(e)[:60]} |", flush=True)
            continue
        dur = min(3.0, float(s["dur"]) - 0.3)
        start = float(s["start"]) + 0.15
        shot = {"file": f, "shot": s}
        hdr = bool((f.get("probe") or {}).get("hdr"))
        tm = media.TONEMAP[cfg["render"]["hdr_tonemap"]] + "," if hdr else ""
        base = f"{tm}{media.crop_zoom_filter(v.get('case_bbox'), framing(shot))},fps={cfg['render']['fps']}"
        try:
            noise = clean.noise_level(src, start, dur, base)
        except Exception as e:                           # noqa: BLE001
            noise = f"ошибка {str(e)[:40]}"
        crop, why = "—", ""
        if (m.get("shake") or 0) > float(q["stabilize_shake_min"]):
            try:
                fl, info = clean.stabilize(src, start, dur, base, WORK, bbox=v.get("case_bbox"), zoom=framing(shot),
                                           max_crop=float(q["stabilize_max_crop"]))
                crop = f"{info.get('crop', 0):.1%}" if "crop" in info else "—"
                why = "стабилизировать" if fl else f"оригинал ({info.get('why', '')})"
            except Exception as e:                       # noqa: BLE001
                why = f"ошибка {str(e)[:60]}"
        dn = clean.want_denoise(noise if isinstance(noise, float) else None, m.get("exposure"), q)
        dec = "; ".join(x for x in (why, "шумоподавление" if dn else "") if x) or "как есть"
        print(f"| {f['name']} | {v.get('setting')} | {v.get('world')} | {m.get('shake')} | {m.get('exposure')} | "
              f"{noise} | {crop} | {dec} |", flush=True)
    print(f"время: {time.time() - t0:.0f} с", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
