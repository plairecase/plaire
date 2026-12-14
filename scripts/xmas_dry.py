"""Сухая проверка праздничного плана (docs/xmas-2026.md, раздел 7) — без рендера.

  python -m scripts.xmas_dry [--index work/clips_index.json] [--out work/xmas_dry.md]

Три прогона 15–28.12: (а) отсечки нет, промо вкл; (б) отсечка 2026-12-22, промо вкл; (в) промо выкл с 18.12.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

from agents.beats import PACES
from planner import script_video, xmas

DAYS = [dt.date(2026, 12, 15) + dt.timedelta(days=k) for k in range(14)]
PROMO_WORDS = ("€19", "first 20", "no code needed", "under €20")


def calendar(cutoff=None, promo=True) -> dict:
    c = json.loads(json.dumps(xmas.DEFAULT_CALENDAR))
    c["xmas_cutoff"] = cutoff
    c["promo"]["first20"]["active"] = promo
    return c


def run(name: str, cal_for, shots=None) -> tuple[list[dict], list[str]]:
    rows, errs, ids = [], [], []
    for d in DAYS:
        cal = cal_for(d)
        scs = xmas.scripts_for(d, shots, [], cal)
        for sc in scs:
            ids.append(sc["plan_id"])
            unit = 60.0 / PACES[sc["visual_pack"]["pace"]]
            e = script_video.validate(sc, unit) + xmas.check_script(sc, d, cal)
            if not sc.get("clean_source_audio") or sc["audio"]["mode"] != "music":
                e.append("не clean")
            texts = [b["on_screen"] for b in sc["beats"]]
            allt = " ".join(texts + [sc["captions"]["tiktok"], sc["captions"]["instagram"],
                                     sc["captions"]["pinned_comment"]]).lower()
            rows.append({"date": d.isoformat(), "slot": sc["slot"], "id": sc["plan_id"], "hook": texts[0],
                         "type": sc["xmas_type"], "promote_ok": sc["promote_ok"], "promo": sc["promo"],
                         "texts": texts, "all": allt, "errors": e,
                         "dur": round(sc["beats"][-1]["beats"][1] * unit, 1), "layout": sc["visual_pack"]["layout"]})
            errs += [f"{name} {sc['plan_id']}: {x}" for x in e]
    if len(ids) != 28 or len(set(ids)) != 28:
        errs.append(f"{name}: сценариев {len(ids)}, разных plan_id {len(set(ids))} (нужно 28)")
    return rows, errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", type=Path, help="clips_index.json — подбор мира по реальным кадрам")
    ap.add_argument("--out", type=Path, default=Path("work/xmas_dry.md"))
    a = ap.parse_args(argv)
    shots = None
    if a.index:
        from scripts.make_videos import load_shots
        shots = load_shots(json.loads(a.index.read_text()), json.loads(Path("config.json").read_text()))

    A, ea = run("(а)", lambda d: calendar(None, True), shots)
    B, eb = run("(б)", lambda d: calendar("2026-12-20", True), shots)
    C, ec = run("(в)", lambda d: calendar(None, d < dt.date(2026, 12, 18)), shots)
    errs = ea + eb + ec
    # (а): ни одной строки отсечки
    errs += [f"(а) {r['id']}: строка отсечки" for r in A if "order by dec" in r["all"] or "order today" in r["all"]]
    # (б): отсечка 20.12 — «Order by Dec 20 for Christmas» ровно в x15a, x16b, x17b, x18b, x19a; в x20a — «Order today…»
    want_b = {"x15a": "Order by Dec 20 for Christmas", "x16b": "Order by Dec 20 for Christmas",
              "x17b": "Order by Dec 20 for Christmas", "x18b": "Order by Dec 20 for Christmas",
              "x19a": "Order by Dec 20 for Christmas", "x20a": "Order today for Christmas"}
    for r in B:
        got = [t for t in r["texts"] if t.startswith("Order ")]
        if got != ([want_b[r["id"]]] if r["id"] in want_b else []):
            errs.append(f"(б) {r['id']}: строка отсечки {got}")
    # (в): с 18.12 без промо; до 18.12 у промо-роликов promo FIRST20
    for r in C:
        if r["date"] >= "2026-12-18":
            bad = [w for w in PROMO_WORDS if w in r["all"]]
            if bad or r["promo"]:
                errs.append(f"(в) {r['id']}: промо после выключения ({', '.join(bad) or r['promo']})")
        elif any(w in r["all"] for w in PROMO_WORDS) and r["promo"] != "FIRST20":
            errs.append(f"(в) {r['id']}: промо-текст без promo: FIRST20")
    # organic_only → promote_ok false
    plan = xmas.load_plan()
    oo = {v["id"] for d in plan["days"] for v in d["videos"] if v["organic_only"]}
    errs += [f"{r['id']}: organic_only с promote_ok" for r in A if r["id"] in oo and r["promote_ok"]]
    # заметки владельцу: > 6 слов на экране
    notes = []
    for r in A:
        for t in r["texts"]:
            n = len([w for w in re.sub(r"[·/→—]", " ", t).split() if w])
            if n > 6:
                notes.append(f"{r['id']}: «{t}» — {n} слов на экране (в плане; > 6 по правилу 3.2)")

    L = ["# Праздничный план 15–28.12 — сухая проверка", "",
         "| Дата | Слот | ID | Хук | Тип | promote_ok | длина, с |", "|---|---|---|---|---|---|---|"]
    L += [f"| {r['date'][8:]}.12 | {r['slot']} | {r['id']} | {r['hook'].replace(' / ', ' ')} | {r['type']} | "
          f"{'да' if r['promote_ok'] else 'нет'} | {r['dur']} |" for r in A]
    L += ["", f"## Ошибки: {len(errs)}", *[f"- {e}" for e in errs], "", "## Заметки", *[f"- {x}" for x in notes]]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
