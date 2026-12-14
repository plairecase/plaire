"""Переключатели владельца в _autoedit_state/calendar.json (docs/xmas-2026.md 2.2–2.3) — только по его просьбе.

  python -m scripts.set_calendar --cutoff 2026-12-20      # дата отсечки доставки к Рождеству («none» — убрать)
  python -m scripts.set_calendar --promo off              # промо FIRST20 выкл / on — вкл
Остальное в файле не трогает. Монтаж эти поля только читает.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from analyze import drive
from planner import xmas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", default="")
    ap.add_argument("--promo", default="", choices=["", "on", "off"])
    a = ap.parse_args(argv)
    state = json.loads(Path("config.json").read_text())["drive"]["state"]
    path = f"{state}/calendar.json"
    cal = drive.read_json(path, None) or json.loads(json.dumps(xmas.DEFAULT_CALENDAR))
    before = {"xmas_cutoff": cal.get("xmas_cutoff"), "promo": cal["promo"]["first20"]["active"]}
    if a.cutoff:
        cal["xmas_cutoff"] = None if a.cutoff.lower() in ("none", "null", "-") else dt.date.fromisoformat(a.cutoff).isoformat()
    if a.promo:
        cal["promo"]["first20"]["active"] = a.promo == "on"
    drive.write_json(path, cal)
    back = drive.read_json(path, None)
    print(f"calendar.json: было {before} → стало xmas_cutoff={back.get('xmas_cutoff')}, "
          f"FIRST20 {'вкл' if back['promo']['first20']['active'] else 'выкл'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
