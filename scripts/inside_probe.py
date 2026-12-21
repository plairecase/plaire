"""Проверка детектора «внутри видно» и движения хука по всем планам (Блок 1, 21.12) → только Google Диск.

Считает карту qc/inside по каждому плану индекса (и кадрам владельца) и кладёт:
- `_autoedit_state/inside_map.json` — карта по id плана (с id файлов Диска — только в папке состояния);
- `_autoedit_state/peek/inside_probe_<k>.jpg` — листы: строка = план, кадры 2 к/с с подписью p и потока, чтобы
  глазами сверить порог TH с тем, что в кадре. Кадры исходников в репозиторий не попадают (он публичный).

В лог — только имена файлов, время и числа. Исходники только читаются.

    python scripts/inside_probe.py [--only IMG_1955.mov,IMG_7027.MOV] [--force]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analyze import drive                      # noqa: E402
from qc import inside                          # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TW, TH_ = 108, 192                             # миниатюра 9:16
ROWS = 7                                       # планов на листе


def label_row(frames: list, ps: list, fl: list, head: str):
    """Строка листа: подпись плана слева, затем кадры 2 к/с с «p / поток»."""
    import cv2
    import numpy as np
    step = max(1, inside.FPS // 2)
    picks = list(range(0, len(frames), step))[:16]
    w = 150 + len(picks) * (TW + 4)
    row = np.full((TH_ + 8, max(w, 400), 3), 255, np.uint8)
    for k, line in enumerate(_wrap(head, 18)[:9]):
        cv2.putText(row, line, (4, 16 + 18 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 1, cv2.LINE_AA)
    for j, i in enumerate(picks):
        th = cv2.resize(frames[i], (TW, TH_), interpolation=cv2.INTER_AREA)
        ok = ps[i] >= inside.TH
        cv2.rectangle(th, (0, 0), (TW - 1, TH_ - 1), (40, 170, 40) if ok else (60, 60, 200), 3)
        txt = f"{ps[i]:.2f} {fl[i]:.0f}"
        cv2.rectangle(th, (0, TH_ - 20), (TW, TH_), (0, 0, 0), -1)
        cv2.putText(th, txt, (4, TH_ - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        x = 150 + j * (TW + 4)
        row[4:4 + TH_, x:x + TW] = th
    return row


def _wrap(s: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


def save_sheets(rows: list, work: Path, dcfg: dict) -> list[str]:
    import cv2
    import numpy as np
    names = []
    for k in range(0, len(rows), ROWS):
        part = rows[k:k + ROWS]
        w = max(r.shape[1] for r in part)
        img = np.vstack([np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0)), constant_values=255) for r in part])
        name = f"inside_probe_{k // ROWS + 1}.jpg"
        p = work / name
        cv2.imwrite(str(p), img, [cv2.IMWRITE_JPEG_QUALITY, 82])
        drive.upload(p, f"{dcfg['state']}/peek/{name}")
        names.append(name)
    return names


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    from planner.visible import frames916
    from scripts.make_videos import load_shots
    cfg = json.loads((ROOT / "config.json").read_text())
    dcfg = cfg["drive"]
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    shots = load_shots(index, cfg)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    mp = drive.read_json(f"{dcfg['state']}/{inside.MAP}", {}) or {}
    mp = {k: x for k, x in (mp.get("shots") or {}).items()}
    work = ROOT / "work" / "inside_probe"
    work.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in shots:
        f, sh = s["file"], s["shot"]
        v = sh.get("vision") or {}
        if f.get("reverse_of") or str(f["name"]).startswith("lib3d/") or v.get("color") not in ("black", "cognac", "both"):
            continue
        if only and f["name"] not in only:
            continue
        src = drive.download(dcfg["sources"], f.get("path") or f["name"], ROOT / "work" / "src" / f["name"],
                             f.get("size"), f.get("id"))
        hdr = bool((f.get("probe") or {}).get("hdr"))
        e = mp.get(sh["id"])
        if a.force or not e or e.get("v") != inside.VERSION:
            e = inside.scan(src, sh, hdr)
            if e is None:
                print(f"{f['name']} {sh['start']:.1f}–{sh['end']:.1f}: кадры не прочитались / CLIP нет", flush=True)
                continue
            mp[sh["id"]] = e
        pr = inside.proof(e)
        ps = inside.p_of(e)
        head = (f"{f['name']} {sh['start']:.1f}-{sh['end']:.1f} {v.get('color')} {v.get('world')} {v.get('action')} "
                f"{v.get('start_state')}>{v.get('end_state')} vis_inside={bool(v.get('shows_inside'))} "
                f"maxp={max(ps):.2f} proof={'%.1f-%.1f%s' % (pr['on'], pr['off'], ' open' if pr['open'] else '') if pr else '-'} "
                f"flow={inside.mean_flow(e, sh['start'], sh['end'])}")
        print(head, flush=True)
        frames = frames916(src, float(sh["start"]), float(sh["end"]), hdr, v.get("case_bbox"), inside.FPS)
        if frames:
            rows.append(label_row(frames[:len(ps)], ps, e["flow"], head))
    drive.write_json(f"{dcfg['state']}/{inside.MAP}", {"v": inside.VERSION, "shots": mp})
    names = save_sheets(rows, work, dcfg) if rows else []
    print(f"карта: {len(mp)} планов; листы: {', '.join(names) or 'нет'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
