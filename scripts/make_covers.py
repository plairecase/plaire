#!/usr/bin/env python3
"""Быстрый рендер обложек (без роликов): модели с Диска → statement / loop / objection в обоих цветах.

    python -m scripts.make_covers            # → work/covers/*.png

Только читает Диск (Plaire／3D). Claude не нужен.
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analyze import drive                      # noqa: E402
from planner import cover as covmod            # noqa: E402

REMOTION = ROOT / "remotion"
OUT = ROOT / "work" / "covers"


def main() -> int:
    cfg = json.loads((ROOT / "config.json").read_text())
    brand = json.loads((ROOT / "brand.json").read_text())
    (REMOTION / "public" / "models").mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in drive.list_files(cfg["drive"]["models3d"]):
        n = f["Name"].lower()
        col = "cognac" if "cognac" in n else ("black" if "black" in n else None)
        if n.endswith(".glb") and col:
            drive.download(cfg["drive"]["models3d"], f["Name"], REMOTION / "public" / "models" / f"{col}.glb",
                           f.get("Size"), f.get("ID"))
    tunes = cfg.get("3d", {}).get("material", {})
    rng = random.Random(7)
    jobs = [("statement", "black", "No more crushed wrappers."), ("statement", "cognac", "Your wallet crushes condoms."),
            ("loop", "black", ""), ("loop", "cognac", ""), ("objection", "black", ""), ("objection", "cognac", "")]
    for tpl, col, hook in jobs:
        txt = covmod.content(tpl, hook, rng, set())
        props = covmod.props(tpl, txt, brand, model=f"models/{col}.glb", tune=tunes.get(col), color=col)
        pf = covmod.dump(OUT / f"{tpl}_{col}.json", props)
        png = OUT / f"cover_{tpl}_{col}.png"
        cmd = ["npx", "remotion", "still", "src/index.ts", "cover", str(png), f"--props={pf}", "--log=error"]
        if os.environ.get("REMOTION_BROWSER"):
            cmd.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")
        res = subprocess.run(cmd, cwd=REMOTION, capture_output=True, text=True, timeout=300)
        print(f"{png.name}: {'ok' if res.returncode == 0 else (res.stderr or res.stdout)[-400:]}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
