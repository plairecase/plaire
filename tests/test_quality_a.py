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


def test_border_frac():
    g = np.full((384, 216), 120, np.uint8)
    g[:, :10] = 0                                              # чёрный край слева 10 px из 216
    g[:20, :] = 0                                              # сверху 20 из 384
    assert abs(clean.border_frac([g]) - max(10 / 216, 20 / 384)) < 1e-6
    assert clean.border_frac([np.full((384, 216), 30, np.uint8)]) == 0.0   # тёмный чехол — не край


def test_bbox_out_centre():
    # исходник 1080×1920 без кадрирования: bbox не меняется
    b = clean.bbox_out([0.25, 0.4, 0.5, 0.2], 1080, 1920, (1.0, 0.0, 0.0))
    assert np.allclose(b, [0.25, 0.4, 0.5, 0.2], atol=1e-6)
    # 4K горизонтальный 3840×2160: заполнение 9:16 по высоте, центр по чехлу
    b = clean.bbox_out([0.45, 0.4, 0.1, 0.2], 3840, 2160, (1.0, 0.0, 0.0))
    assert 0 < b[0] < 1 and abs(b[0] + b[2] / 2 - 0.5) < 1e-6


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
