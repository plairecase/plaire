#!/usr/bin/env python3
"""Раскадровка готового ролика для разбора «как монтажёр»: кадры каждые 0.2 с с подписью времени,
отметки склеек (резкая смена кадра), звуковая волна с громкостью. Для владельца и для разбора.

    python -m qc.storyboard video.mp4 out.jpg
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def storyboard(video: Path, out: Path, step: float = 0.2, cols: int = 10, t0: float = 0.0,
               t1: float = 1e9) -> dict:
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames, prev, cuts, diffs = [], None, [], []
    for i in range(n):
        ok, fr = cap.read()
        if not ok:
            break
        small = cv2.resize(fr, (54, 96)).astype(float)
        if prev is not None:
            d = float(np.abs(small - prev).mean())
            diffs.append(d)
            if d > 28:
                cuts.append(round(i / fps, 2))
        prev = small
        if t0 <= i / fps < t1 and abs((i / fps) / step - round((i / fps) / step)) < 0.5 / fps / step:
            t = cv2.resize(fr, (162, 288))
            cv2.putText(t, f"{i / fps:.1f}s", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
            cv2.putText(t, f"{i / fps:.1f}s", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            if cuts and abs(cuts[-1] - i / fps) < step:
                cv2.rectangle(t, (0, 0), (161, 287), (0, 0, 255), 4)
            frames.append(t)
    cap.release()
    while len(frames) % cols:
        frames.append(np.full_like(frames[0], 255))
    grid = np.vstack([np.hstack(frames[i:i + cols]) for i in range(0, len(frames), cols)])
    # звук: огибающая громкости по 20 мс
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(float) / 32768
    W = grid.shape[1]
    wave = np.full((160, W, 3), 255, np.uint8)
    if a.size:
        win = 160
        env = np.sqrt(np.convolve(a * a, np.ones(win) / win, mode="same"))[::win]
        db = 20 * np.log10(np.maximum(env, 1e-4))
        xs = np.linspace(0, W - 1, len(db)).astype(int)
        for x, v in zip(xs, db):
            h = int(max(0, (v + 60) / 60) * 150)
            cv2.line(wave, (x, 155), (x, 155 - h), (90, 90, 90), 1)
        dur = len(a) / 8000
        for c in cuts:
            x = int(c / dur * (W - 1))
            cv2.line(wave, (x, 0), (x, 159), (0, 0, 255), 2)
        cv2.putText(wave, "sound (dB, -60..0); red = cuts", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack([grid, wave]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return {"duration": round(n / fps, 2), "fps": fps, "cuts": cuts}


if __name__ == "__main__":
    # python -m qc.storyboard video.mp4 out.jpg [шаг_с] [от_с] [до_с]
    a = [float(x) for x in sys.argv[3:6]]
    print(storyboard(Path(sys.argv[1]), Path(sys.argv[2]), step=a[0] if a else 0.2,
                     t0=a[1] if len(a) > 1 else 0.0, t1=a[2] if len(a) > 2 else 1e9))
