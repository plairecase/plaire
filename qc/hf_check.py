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
import signal
import subprocess
from pathlib import Path

from agents.beats import screen_lines

ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HF_CLI_TELEMETRY_DISABLED": "1", "DO_NOT_TRACK": "1"}
SAFE_X = (120, 960)
LINE_H = {"L1": 104, "L3": 84, "L4": 96, "L2": 190}      # как в MotionText/ScriptText
TOL_PX = 20


def available() -> bool:
    return shutil.which("hyperframes") is not None


def _measure(*args: str, timeout: int = 180) -> dict:
    # своя группа процессов: по таймауту гасим и браузер, который держит трубы, — иначе
    # subprocess.run(timeout=…) ждёт закрытия stdout вечно (16.12 ролик завис на 75 мин после рендера)
    pr = subprocess.Popen(["hyperframes", "measure", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, env=ENV, start_new_session=True)
    try:
        so, se = pr.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(pr.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            pr.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        return {"ok": False, "error": f"нет ответа за {timeout} с"}
    out = so[so.find("{"):] if "{" in so else ""
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": (se or so)[-300:]}


def _frame_size(video: Path) -> tuple[int, int]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
    return w, h


def overflow(x0: float, x1: float) -> bool:
    """Надпись вне безопасной зоны SAFE_X. «Чернила» до самого края кадра (x ≤ 12 или ≥ 1068) — не текст: надпись
    стоит с полем ≥ 60 px, а полоса замера идёт на всю ширину и на пёстром фоне (листья, руки) ловит фон
    (19.12: «x 0–886», «x 0–1072» на ровных надписях). Надписи стоят от левого поля раскладки или по центру: длинная
    строка вылезает вправо (или в обе стороны), а вылет только влево — фон слева (20.12: «x 32–886», лист растения)."""
    if x0 <= 12 or x1 >= 1068:
        return False
    return x1 > SAFE_X[1] + TOL_PX


def check(video: Path, props: dict) -> dict:
    """→ {"notes": [...], "cuts": {...}, "ink": [...]} или {"skipped": причина}."""
    if not available():
        return {"skipped": "hyperframes не установлен"}
    fps = props.get("fps", 30)
    notes: list[str] = []
    res: dict = {"notes": notes}
    # склейки: план — начала клипов (кроме первого); у переходов (whip, zoom…) окно = длина перехода
    # 3D-переходы: склейку под ними не видно (её закрывает 3D), а вспышка/кросс-фейд внутри — не «лишняя склейка»
    T3D = ("spin", "flip", "push", "drop", "tumble", "spiral", "toss")
    win3 = [(l["from"] / fps - 2 / fps, (l["from"] + l["durationInFrames"]) / fps + 2 / fps)
            for l in props.get("threeD", []) if l.get("type") in T3D]
    win3 += [((s["at"] - s["pre"]) / fps, (s["at"] - s["pre"] + s["dur"]) / fps) for s in props.get("sweeps") or [] if s.get("full")]
    planned = []
    for c in props.get("clips", [])[1:]:
        tr = c.get("transitionIn") or {}
        if any(a <= c["from"] / fps <= b for a, b in win3):
            continue
        planned.append((c["from"] / fps, max(2, tr.get("frames", 0)) / fps))
    m = _measure("cuts", str(video))
    if m.get("ok"):
        found = [float(c["t"] if isinstance(c, dict) else c) for c in m.get("cuts", [])]
        # Apple-3D (hero_reveal, light_line): свет «край → заполнение» включается за 0.3–1.3 с — это не склейка
        ramps = [(l["from"] / fps, (l["from"] + l["durationInFrames"]) / fps) for l in props.get("threeD", [])
                 if l.get("type") in ("hero_reveal", "light_line")]
        extra = [t for t in found if not any(abs(t - p) <= w + 2 / fps for p, w in planned)
                 and not any(a < t <= min(b, a + 1.4) for a, b in ramps)
                 and not any(a <= t <= b for a, b in win3)]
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
        # полоса ровно под надпись: строки по раскладке × высота строки (+ поля) — не захватывает чехол
        # и предметы площадки ниже (иначе «3 строки» и «вне безопасной зоны» на ровном тексте, 03.12)
        top = int(sc.get("top") or 300)
        lay = sc.get("layout") or "L1"
        n = screen_lines(sc["text"], lay, sc.get("size"))
        y0, y1 = max(0, top - 30), min(1920, top + n * LINE_H.get(lay, 104) * (sc.get("size") or 92) // 92 + 30)
        roi = f"0,{int(y0 * k)},{w},{int((y1 - y0) * k)}"
        r = _measure("ink", str(video), "--at", f"{t:.2f}", "--roi", roi)
        if not r.get("ok") or not r.get("ink"):
            continue
        b = r["ink"].get("bounds") or [0, 0, 0, 0]
        x0, x1 = b[0] / k, (b[0] + b[2]) / k
        ls_ = r["ink"].get("lines") or []
        hmax = max((x.get("height", 0) for x in ls_), default=0)
        # подчёркивание / маркер акцента — тонкая полоса (≈ 5 px при строке ≈ 46): не строка текста (06.12)
        lines = sum(1 for x in ls_ if x.get("height", 0) >= 0.4 * hmax)
        ink.append({"screen": i, "t": round(t, 2), "x": [round(x0), round(x1)], "lines": lines})
        if overflow(x0, x1):
            notes.append(f"HyperFrames: надпись {i + 1} «{sc['text']}» выходит из безопасной зоны (x {x0:.0f}–{x1:.0f})")
        if lines > 2 and sc.get("layout") != "L2":
            notes.append(f"HyperFrames: надпись {i + 1} «{sc['text']}» видна в {lines} строки (или фон пёстрый)")
    res["ink"] = ink
    return res
