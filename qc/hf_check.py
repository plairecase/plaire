"""Независимая проверка готового ролика HyperFrames (`hyperframes measure`, HeyGen, открытый код).

Смотрит на сам файл .mp4, а не на план монтажа:
- `measure cuts` — где в ролике на самом деле склейки: совпадают ли с планом (±2 кадра), нет ли лишних
  (рывок или вспышка внутри плана);
- `measure ink` — где на кадре на самом деле текст: в безопасной зоне ли (x 120…960 ± 20 px) и не больше 2 строк.
Только чтение файла; без сети и без телеметрии (HYPERFRAMES_NO_TELEMETRY, DO_NOT_TRACK).
Нет `hyperframes` — проверка пропускается (ролик делается как раньше).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HF_CLI_TELEMETRY_DISABLED": "1", "DO_NOT_TRACK": "1"}
SAFE_X = (120, 960)
TOL_PX = 20


def available() -> bool:
    return shutil.which("hyperframes") is not None


def _measure(*args: str, timeout: int = 180) -> dict:
    r = subprocess.run(["hyperframes", "measure", *args], capture_output=True, text=True, timeout=timeout, env=ENV)
    out = r.stdout[r.stdout.find("{"):] if "{" in r.stdout else ""
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": (r.stderr or r.stdout)[-300:]}


def _frame_size(video: Path) -> tuple[int, int]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
    return w, h


def check(video: Path, props: dict) -> dict:
    """→ {"notes": [...], "cuts": {...}, "ink": [...]} или {"skipped": причина}."""
    if not available():
        return {"skipped": "hyperframes не установлен"}
    fps = props.get("fps", 30)
    notes: list[str] = []
    res: dict = {"notes": notes}
    # склейки: план — начала клипов (кроме первого); у переходов (whip, zoom…) окно = длина перехода
    planned = []
    for c in props.get("clips", [])[1:]:
        tr = c.get("transitionIn") or {}
        planned.append((c["from"] / fps, max(2, tr.get("frames", 0)) / fps))
    m = _measure("cuts", str(video))
    if m.get("ok"):
        found = [float(c["t"] if isinstance(c, dict) else c) for c in m.get("cuts", [])]
        extra = [t for t in found if not any(abs(t - p) <= w + 2 / fps for p, w in planned)]
        hit = sum(1 for p, w in planned if any(abs(t - p) <= w + 2 / fps for t in found))
        res["cuts"] = {"planned": len(planned), "matched": hit, "extra": [round(t, 2) for t in extra]}
        notes.append(f"HyperFrames: склейки по плану найдены {hit}/{len(planned)}"
                     + (f", лишние склейки/вспышки на {', '.join(f'{t:.2f} с' for t in extra)}" if extra else ""))
    else:
        notes.append(f"HyperFrames cuts: {m.get('error', 'нет ответа')}")
    # текст: середина показа надписи (после посадки, до выхода)
    try:
        w, h = _frame_size(video)
    except Exception:                                    # noqa: BLE001
        return res
    k = w / 1080
    ink = []
    for i, sc in enumerate(props.get("screens", [])):
        if not sc.get("text"):
            continue
        mo = sc.get("motion") or {}
        land = (mo.get("enter") or {}).get("land", 0)
        end = (mo.get("exit") or {}).get("start", sc["durationInFrames"])
        t = (sc["from"] + (land + end) / 2) / fps
        top = int(sc.get("top") or 300)
        y0, y1 = max(0, top - 60), min(1920, top + 420)
        roi = f"0,{int(y0 * k)},{w},{int((y1 - y0) * k)}"
        r = _measure("ink", str(video), "--at", f"{t:.2f}", "--roi", roi)
        if not r.get("ok") or not r.get("ink"):
            continue
        b = r["ink"].get("bounds") or [0, 0, 0, 0]
        x0, x1 = b[0] / k, (b[0] + b[2]) / k
        lines = len(r["ink"].get("lines") or [])
        ink.append({"screen": i, "t": round(t, 2), "x": [round(x0), round(x1)], "lines": lines})
        if x0 < SAFE_X[0] - TOL_PX or x1 > SAFE_X[1] + TOL_PX:
            notes.append(f"HyperFrames: надпись {i + 1} «{sc['text']}» выходит из безопасной зоны (x {x0:.0f}–{x1:.0f})")
        if lines > 2 and sc.get("layout") != "L2":
            notes.append(f"HyperFrames: надпись {i + 1} «{sc['text']}» видна в {lines} строки (или фон пёстрый)")
    res["ink"] = ink
    return res
