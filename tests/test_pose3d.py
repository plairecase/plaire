"""Поза чехла по кадру (3D-переходы): центр, размер, угол, уверенность."""
import unittest

try:
    import cv2
    import numpy as np
except ImportError:                       # лёгкая проверка «Проверки» ставит не все пакеты
    raise unittest.SkipTest("нет opencv")

from analyze import pose3d


def video(tmp_path, angle_ccw, color=(20, 20, 20), cut=False):
    fr = np.full((1920, 1080, 3), (205, 208, 210), np.uint8)
    cx, cy = (60 if cut else 540), (960 if cut else 900)
    size = (380, 2100) if cut else (380, 400)               # обрезан сверху, снизу и слева
    box = cv2.boxPoints(((cx, cy), size, -angle_ccw)).astype(np.int32)
    cv2.fillPoly(fr, [box], color)
    p = tmp_path / f"v{angle_ccw}{cut}.mp4"
    vw = cv2.VideoWriter(str(p), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1080, 1920))
    vw.write(fr)
    vw.release()
    return p


def test_pose_black(tmp_path):
    p = pose3d.case_pose(video(tmp_path, 12), 0, "black")
    assert p["ok"]
    assert abs(p["cx"] - 540) < 6 and abs(p["cy"] - 900) < 6
    assert abs(p["h"] - 400) < 15 and abs(p["roll"] - 12) < 2       # против часовой > 0


def test_pose_cognac_and_scale(tmp_path):
    p = pose3d.case_pose(video(tmp_path, -8, color=(23, 54, 125)), 0, "cognac", scale=1.1)
    assert p["ok"] and abs(p["roll"] + 8) < 2 and abs(p["h"] - 440) < 20


def test_cut_case_not_confident(tmp_path):
    p = pose3d.case_pose(video(tmp_path, 0, cut=True), 0, "black")
    assert not p["ok"] and "обрезан" in p["why"]          # обрезан с двух сторон
