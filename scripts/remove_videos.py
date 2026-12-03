#!/usr/bin/env python3
"""Убрать ролики из Done по просьбе владельца: папки Done/<дата>/<номер> — в корзину Диска,
записи о них — из манифестов дня (_autoedit_state/manifests), чтобы архив их не учитывал.

    python -m scripts.remove_videos 2026-12-03/3 2026-12-03/5
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze import drive  # noqa: E402


def main(argv: list[str]) -> int:
    cfg = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())
    done, state = cfg["drive"]["done"], cfg["drive"]["state"]
    items = [a.strip().strip("/") for x in argv for a in x.replace(",", " ").split() if a.strip()]
    bad = [a for a in items if not re.fullmatch(r"\d{4}-\d{2}-\d{2}/\d{1,3}", a)]
    if bad or not items:
        raise SystemExit(f"нужны папки вида 2026-12-03/3, а не: {', '.join(bad) or '—'}")
    for a in items:
        drive.remove_video_folder(f"{done}/{a}")
        print(f"удалено (в корзину Диска): {done}/{a}", flush=True)
    for day in sorted({a.split("/")[0] for a in items}):
        gone = {a for a in items if a.startswith(day + "/")}
        for f in drive.list_files(f"{state}/manifests"):
            name = f["Name"]
            if not (name.startswith(day) and name.endswith(".json")):
                continue
            m = drive.read_json(f"{state}/manifests/{name}", None)
            if not m:
                continue
            keep = [it for it in m.get("items", [])
                    if not any(str((it.get("files") or {}).get("music") or "").startswith(g + "/") for g in gone)]
            n_gone = len(m.get("items", [])) - len(keep)
            if n_gone:
                m["items"] = keep
                m.setdefault("removed", []).extend(sorted(gone))
                drive.write_json(f"{state}/manifests/{name}", m)
                print(f"манифест {name}: убрано записей {n_gone}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
