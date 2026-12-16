"""Сравнение «до / после» для отчёта владельцу (движки качества, этап A, §9): один и тот же монтаж старым
путём (как до 15.12) и новым — три кадра крупно (кроп 100 %) рядом, плюс битрейт, размер и цвет.
Только тестовые запуски (`--quality-compare`); в Done ничего не кладёт."""
from __future__ import annotations

import subprocess
from pathlib import Path

from render.export import FF, probe


def _frame(path: Path, t: float):
    import numpy as np
    info = probe(path)
    m = {"bt470bg": "bt601", "smpte170m": "bt601", "bt709": "bt709"}.get(info["matrix"], "bt709")
    r = "full" if info["range"] == "pc" else "limited"
    res = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", "-vf",
                          f"scale=in_color_matrix={m}:in_range={r}:out_range=full,format=bgr24",
                          "-f", "rawvideo", "-"], capture_output=True, timeout=120)
    return np.frombuffer(res.stdout, np.uint8).reshape(1920, 1080, 3) if len(res.stdout) == 1080 * 1920 * 3 else None


def sheet(before: Path, after: Path, out: Path, title: str = "", notes: tuple[str, str] = ("", ""),
          focus: list[tuple[float, int, int]] | None = None, after_label: str = "AFTER (stage A)") -> Path | None:
    """3 строки (25 / 50 / 75 % длины) × [до | после], кроп 540×540 из центра в 100 % масштабе.
    focus — доп. строки сверху: (время, cx, cy) — кроп вокруг точки (этап C: надпись за чехлом)."""
    import cv2
    import numpy as np
    d = min(probe(before)["duration"], probe(after)["duration"])
    rows = []
    pts = [(t, cx, cy) for t, cx, cy in (focus or []) if 0 <= t < d] + [(d * k, 540, 960) for k in (0.25, 0.5, 0.75)]
    for t, cx, cy in pts:
        a, b = _frame(before, t), _frame(after, t)
        if a is None or b is None:
            continue
        y0, x0 = min(max(0, int(cy) - 270), 1920 - 540), min(max(0, int(cx) - 270), 1080 - 540)
        ca, cb = a[y0:y0 + 540, x0:x0 + 540], b[y0:y0 + 540, x0:x0 + 540]
        rows.append(np.hstack([ca, np.full((540, 12, 3), 255, np.uint8), cb]))
    if not rows:
        return None
    body = np.vstack([np.vstack([r, np.full((12, r.shape[1], 3), 255, np.uint8)]) for r in rows])
    head = np.full((150, body.shape[1], 3), 255, np.uint8)
    cv2.putText(head, "BEFORE (old pipeline)", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)
    cv2.putText(head, after_label, (562, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)
    for j, n in enumerate(notes):
        for li, line in enumerate(str(n).split("\n")[:3]):
            cv2.putText(head, line[:48], (10 + 552 * j, 75 + 26 * li), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (60, 60, 60), 1)
    if title:
        cv2.putText(head, title[:90], (10, 145), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1)
    img = np.vstack([head, body])
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return out
