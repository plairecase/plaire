#!/usr/bin/env python3
"""Предпросмотр, который записался как ролик дня, — обратно в тест (18.12: пробные сборки x19a после полуночи
по Таллину легли в Done/2026-12-19 и в used.json, утренний ролик выбрал бы из-за них другие кадры, сцену и приём).

* папка Done/<дата>/<номер> → Done/_xmas_TEST/<следующий номер> (ничего не удаляется);
* запись ролика уходит из манифеста дня в манифест теста `_xmas_TEST_<ЧЧММ>_preview.json` (пути — новые,
  preview: true — архив и агенты не считают его опубликованным);
* из used.json — день запуска с теми же отрезками (segments = source_clips ролика), из журнала праздника —
  строка с этой папкой.

    python -m scripts.undo_preview 2026-12-19/1 2026-12-19/2
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze import drive  # noqa: E402

TEST = "_xmas_TEST"


def drop_days(days: list[dict], items: list[dict]) -> tuple[list[dict], int]:
    """Дни used.json без запусков этих роликов: день = запуск; совпадение по дате и набору отрезков."""
    keys = {(str(it.get("id") or "")[:10], tuple(it.get("source_clips") or [])) for it in items}
    keep, n = [], 0
    for d in days:
        if (d.get("date"), tuple(d.get("segments") or [])) in keys:
            n += 1
            continue
        keep.append(d)
    return keep, n


def drop_log(text: str, folders: set[str]) -> tuple[str, int]:
    """Журнал праздника (jsonl) без строк этих папок."""
    out, n = [], 0
    for ln in text.splitlines():
        try:
            row = json.loads(ln) if ln.strip() else None
        except ValueError:
            row = None
        if row and row.get("folder") in folders:
            n += 1
            continue
        out.append(ln)
    return ("\n".join(out) + "\n") if out else "", n


def moved_item(it: dict, src: str, dst: str) -> dict:
    """Запись манифеста с путями файлов в новой папке."""
    it = json.loads(json.dumps(it))
    for k, v in list((it.get("files") or {}).items()):
        if isinstance(v, str) and v.startswith(src + "/"):
            it["files"][k] = dst + v[len(src):]
    it["preview"] = True
    return it


def main(argv: list[str]) -> int:
    cfg = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())
    done, state = cfg["drive"]["done"], cfg["drive"]["state"]
    items = [a.strip().strip("/") for x in argv for a in x.replace(",", " ").split() if a.strip()]
    bad = [a for a in items if not re.fullmatch(r"\d{4}-\d{2}-\d{2}/\d{1,3}", a)]
    if bad or not items:
        raise SystemExit(f"нужны папки вида 2026-12-19/1, а не: {', '.join(bad) or '—'}")
    nums = [int(n) for n in drive.list_dirs(f"{done}/{TEST}") if n.isdigit()]
    nxt = (max(nums) + 1) if nums else 1
    # 1) что переносим: записи манифестов дня с этими папками (пока ничего не пишем)
    moved: list[dict] = []
    where: dict[str, str] = {}
    edits: list[tuple[str, dict, list[str]]] = []
    for day in sorted({a.split("/")[0] for a in items}):
        mine = [a for a in items if a.startswith(day + "/")]
        for f in drive.list_files(f"{state}/manifests"):
            name = f["Name"]
            if not (name.startswith(day) and name.endswith(".json")):
                continue
            m = drive.read_json(f"{state}/manifests/{name}", None)
            if not m:
                continue
            keep, gone = [], []
            for it in m.get("items", []):
                src = next((a for a in mine if str((it.get("files") or {}).get("music") or "").startswith(a + "/")),
                           None)
                if src is None:
                    keep.append(it)
                    continue
                dst = where.setdefault(src, f"{TEST}/{nxt + len(where)}")
                moved.append(moved_item(it, src, dst))
                gone.append(dst)
            if gone:
                m["items"] = keep
                m.setdefault("moved_to_test", []).extend(gone)
                edits.append((name, m, gone))
    for a in items:
        if a not in where:
            print(f"нет записи в манифестах: {a} — папку не трогаю", flush=True)
    if not moved:
        return 0
    # 2) папки роликов — в тест (ничего не удаляется)
    for src, dst in where.items():
        drive.move_video_folder(f"{done}/{src}", f"{done}/{dst}")
        print(f"перенесено: {done}/{src} → {done}/{dst}", flush=True)
    # 3) манифесты, used.json, журнал праздника
    for name, m, gone in edits:
        drive.write_json(f"{state}/manifests/{name}", m)
        print(f"манифест {name}: в тест {', '.join(gone)}", flush=True)
    now = dt.datetime.now(dt.timezone.utc)
    drive.write_json(f"{state}/manifests/{TEST}_{now:%H%M}_preview.json",
                     {"date": moved[0].get("id", "")[:10], "mode": "test", "preview": True, "items": moved})
    used = drive.read_json(f"{state}/used.json", {"days": []})
    used["days"], n = drop_days(used.get("days", []), moved)
    if n:
        drive.write_json(f"{state}/used.json", used)
    print(f"used.json: убрано дней {n}", flush=True)
    lp = f"{state}/holiday/xmas_2026_log.jsonl"
    text, k = drop_log(drive.read_text(lp, ""), set(where))
    if k:
        drive.write_text(lp, text)
    print(f"журнал праздника: убрано строк {k}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
