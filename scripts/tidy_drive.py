"""Порядок на Диске (владелец 25.12: «отсортируй мне диск, поставь на каждое видео, которое я должен выложить дату, когда
выкладываю. Удали ненужные видео»).

    python -m scripts.tidy_drive list      # что где лежит → _autoedit_state/tidy/list.json; ничего не меняет

В списке — ID файлов, поэтому он только на Диске: журнал запуска открыт всем, в нём одни количества.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyze import drive  # noqa: E402

OUT = "tidy/list.json"
LOOK = ("Done", "_publish", "_autoedit_state")          # что смотрим целиком; у остальных папок — только сколько в них всего


def tree(folder: str) -> list[dict]:
    """Папка вместе с подпапками: путь, папка ли, размер, время, ID."""
    raw = json.loads(drive._run("lsjson", f"{drive.REMOTE}{folder}", "-R", "--fast-list", missing_ok=True) or "[]")
    return [{"path": f"{folder}/{x['Path']}", "dir": bool(x.get("IsDir")), "size": max(0, int(x.get("Size") or 0)),
             "time": str(x.get("ModTime") or "")[:19], "id": x.get("ID")} for x in raw]


def listing() -> dict:
    top = json.loads(drive._run("lsjson", drive.REMOTE) or "[]")
    out = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "top": [], "files": []}
    for x in top:
        row = {"name": x["Name"], "dir": bool(x.get("IsDir")), "size": max(0, int(x.get("Size") or 0)), "id": x.get("ID")}
        if row["dir"]:
            if row["name"] in LOOK:
                got = tree(row["name"])
                out["files"] += got
                row.update(size=sum(g["size"] for g in got), count=sum(not g["dir"] for g in got))
            else:
                n = json.loads(drive._run("size", f"{drive.REMOTE}{x['Name']}", "--json", "--fast-list") or "{}")
                row.update(size=int(n.get("bytes") or 0), count=int(n.get("count") or 0))
        out["top"].append(row)
    try:
        out["about"] = json.loads(drive._run("about", drive.REMOTE, "--json") or "{}")
    except (drive.DriveError, ValueError):
        out["about"] = {}
    return out


def main(argv: list[str]) -> int:
    if argv[:1] != ["list"]:
        raise SystemExit("что сделать: list")
    got = listing()
    drive.write_json(f"_autoedit_state/{OUT}", got)
    for r in got["top"]:
        print(f"{r['name']}: {r.get('count', 1)} файлов, {r['size'] / 1e9:.2f} ГБ", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
