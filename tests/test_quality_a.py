"""Движки качества, этап A: решения по порогам и мастер-экспорт (без сети, ffmpeg — только локальный)."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from render import clean, export

CFG = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text())


def test_want_stab_premium_vs_native():
    q = clean.defaults({"stabilize_shake_min": 0.0025})
    assert not clean.want_stab(0.0023, "premium", q)          # штатив студии
    assert clean.want_stab(0.0030, "premium", q)
    assert not clean.want_stab(0.0030, "native", q)           # нативный — порог × 1.5
    assert clean.want_stab(0.0040, "native", q)
    assert not clean.want_stab(0.5, "premium", {**q, "stabilize": False})
    assert not clean.want_stab(None, "premium", q)


def test_want_denoise_only_dark_and_noisy():
    q = clean.defaults({"denoise_noise_min": 3.0, "denoise_exposure_max": 0.42})
    assert clean.want_denoise(4.0, 0.35, q)
    assert not clean.want_denoise(4.0, 0.6, q)                # светлый план — не трогаем
    assert not clean.want_denoise(2.0, 0.35, q)
    assert not clean.want_denoise(4.0, 0.35, {**q, "denoise": False})


def test_tripod_takes_are_never_stabilised():
    # проба 24.12: в перчатках vid.stab пошла за руками — кадр ездил на ±100 px и крутился на 6°
    q = clean.defaults({"stabilize_shake_min": 0.0025})
    for world in clean.TRIPOD:
        assert not clean.want_stab(0.035, "premium", q, world)
    assert clean.want_stab(0.035, "premium", q, "street")


def _moved(x=0.0, y=0.0, turn=0.0):
    """Сетка точек, сдвинутая и повёрнутая, — как её отдаёт пробный проход."""
    import cv2
    g = np.full((clean.H, clean.W), 235, np.uint8)
    for p in clean.DOTS:
        cv2.circle(g, p, clean.DOT, 30, -1, cv2.LINE_AA)
    m = cv2.getRotationMatrix2D((clean.W / 2, clean.H / 2), -turn, 1.0)
    m[:, 2] += (x, y)
    g = cv2.warpAffine(g, m, (clean.W, clean.H), borderValue=0)      # край кадра, который стабилизация открыла, — чёрный
    return cv2.resize(g, (clean.W // 2, clean.H // 2), interpolation=cv2.INTER_AREA)


@pytest.mark.parametrize("x, y, turn", [(0, 0, 0), (18, -25, 0.4), (-60, 41, -1.3), (30, 70, 3.0)])
def test_pose_reads_the_move_from_the_dots(x, y, turn):
    got = clean.pose(_moved(x, y, turn))
    assert np.allclose(got[:2], (x, y), atol=1.0) and abs(got[2] - turn) < 0.1


def test_zoom_hides_the_edges_of_every_frame():
    assert clean.cover(0, 0, 0) == 1
    for x, y, turn in ((20, 0, 0), (0, -30, 0), (12, 18, 0.8)):
        z, a = clean.cover(x, y, turn), np.radians(turn)
        r = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        ends = np.array([(sx * clean.W / 2, sy * clean.H / 2) for sx in (-1, 1) for sy in (-1, 1)])
        src = (ends / z - (x, y)) @ r                                   # какие точки кадра попали в углы экрана
        assert (np.abs(src) <= (clean.W / 2 + 0.5, clean.H / 2 + 0.5)).all()


def test_strongest_smoothing_that_keeps_the_frame():
    # чем слабее сглаживание, тем меньше кадр сдвигается
    asked = []
    def walk(trf, n, smooth, big):
        asked.append(smooth)
        return [(big * smooth, 0.0, 0.0)] * n
    pick = lambda big: clean.settle(None, 3, 0.03, lambda *a: walk(*a, big))           # noqa: E731
    assert pick(0.5)["smooth"] == 20 and asked == [20]                   # лёгкая дрожь — сглаживаем сильно
    assert pick(1.4)["smooth"] == 10
    assert pick(30.0)["why"] and "smooth" not in pick(30.0)              # пошла за руками — план как снят
    got = clean.settle(None, 2, 0.03, lambda *a: [(0.0, 0.0, 2.0), (0.0, 0.0, 0.0)])
    assert "2.0°" in got["why"]                                          # крутит кадр — тоже нет
    assert "why" in clean.settle(None, 2, 0.03, lambda *a: [None, (0.0, 0.0, 0.0)])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_shaky_take_gets_still_without_open_edges(tmp_path, monkeypatch):
    if "vidstabdetect" not in subprocess.run(["ffmpeg", "-v", "error", "-filters"], capture_output=True, text=True).stdout:
        pytest.skip("ffmpeg без vid.stab")
    monkeypatch.setattr(clean, "CACHE", tmp_path / "cache")
    src = tmp_path / "hand.mp4"
    shake = "crop=1080:1920:x='30+4*sin(n*2.1)':y='30+6*cos(n*1.7)'"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "mandelbrot=size=1140x1980:rate=30:end_scale=2.9:start_scale=3",
                    "-t", "0.6", "-vf", shake, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(src)], check=True)
    vf, info = clean.stabilize(src, 0.0, 0.6, "scale=1080:1920,fps=30")
    assert vf and info["stabilized"] and 0 < info["crop"] <= 0.03
    white = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:size=1080x1920:rate=30", "-t", "0.6", "-vf",
                            "format=yuv420p" + vf + ":crop=black,scale=270:480:flags=neighbor,format=gray", "-f", "rawvideo", "-"],
                           capture_output=True).stdout
    assert min(white) > 200                                              # ни в одном кадре край не открылся


def test_remotion_args_follow_flag():
    on = {**CFG, "quality": {**CFG.get("quality", {}), "enabled": True, "master_export": True}}
    off = {**CFG, "quality": {**CFG.get("quality", {}), "enabled": False}}
    assert "--color-space=bt709" in export.remotion_args(on)
    assert any(a.startswith("--crf=") for a in export.remotion_args(on))
    assert export.remotion_args(off) == ["--codec=h264", f"--video-bitrate={CFG['render']['video_bitrate']}"]


def test_to709_only_when_needed():
    assert export._to709({"matrix": "bt709", "range": "tv"}) == ""
    f = export._to709({"matrix": "bt470bg", "range": "pc"})
    assert "in_color_matrix=bt601" in f and "out_color_matrix=bt709" in f and "out_range=tv" in f


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_master_tags_and_score(tmp_path):
    src = tmp_path / "in.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30",
                    "-t", "1", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "10", "-colorspace", "bt709",
                    "-color_primaries", "bt709", "-color_trc", "bt709", str(src)], check=True)
    cfg = {**CFG, "quality": {**CFG.get("quality", {}), "enabled": True}}
    r = export.master(src, tmp_path / "out.mp4", cfg)
    assert r["color"] == "bt709/bt709/bt709/tv"
    assert r["score"] is not None and r["score"] > 90


def test_quality_line():
    from scripts.make_videos import quality_line
    q = {"master": True, "crf": 17, "metric": "vmaf", "score": 96.1, "bitrate_kbps": 9000, "size_mb": 12.0,
         "color": "bt709/bt709/bt709/tv", "clips": [{"stabilized": True, "crop": 0.05}, {"why": "кроп 12% > 8%"},
                                                    {"denoised": True, "de": 0.8, "noise": 4.1}]}
    s = quality_line(q)
    assert "vmaf 96.1" in s and "стабилизировано 1 из 3" in s and "шумоподавление 1" in s and "кроп 12%" in s
