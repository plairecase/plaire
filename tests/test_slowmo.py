"""Блок 4: слоумо одного бита с действием (render/slowmo, script_video.slow_pick)."""
import subprocess

import numpy as np
import pytest

from planner import script_video
from render import slowmo


def test_method_prefers_real_frames_then_rife(monkeypatch):
    monkeypatch.setattr(slowmo, "rife_ready", lambda: False)
    assert slowmo.method(59.94, 30) == "frames"
    assert slowmo.method(30.0, 30) is None
    monkeypatch.setattr(slowmo, "rife_ready", lambda: True)
    assert slowmo.method(30.0, 30) == "rife"
    assert slowmo.method(30.0, 30, speed=0.25) is None            # RIFE — только ×2
    a, part = slowmo.window(2.0, 1.6)
    assert (round(a, 3), round(part, 3)) == (2.4, 0.8)             # середина куска


class FakeRife:
    version = 4.25

    def inference(self, i0, i1, t, scale):
        assert i0.shape[2] % 256 == 0 and i0.shape[3] % 256 == 0    # паддинг под поток RIFE
        return (i0 + i1) * 0.5


def test_double_writes_mid_frames_between_real_ones(tmp_path, monkeypatch):
    torch = pytest.importorskip("torch")
    _ = torch
    monkeypatch.setattr(slowmo, "_model", lambda: FakeRife())
    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=200x360:r=30:d=0.2",
                    "-f", "lavfi", "-i", "color=c=white:s=200x360:r=30:d=0.2", "-filter_complex",
                    "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv444p",
                    str(src)], check=True)
    out = slowmo.double(src, tmp_path / "b.mp4", 30, 12)
    import cv2
    c = cv2.VideoCapture(str(out))
    fr = []
    while True:
        ok, f = c.read()
        if not ok:
            break
        fr.append(float(f.mean()))
    assert len(fr) == 24                                           # 12 кадров → 24 (вдвое дольше)
    assert any(90 < x < 170 for x in fr)                           # средний кадр на стыке чёрного и белого


def test_mid_frames_keep_size_and_colour_order(monkeypatch):
    pytest.importorskip("torch")
    monkeypatch.setattr(slowmo, "_model", lambda: FakeRife())
    a = np.zeros((300, 170, 3), np.uint8)
    a[..., 2] = 200                                                # красный (BGR)
    m = slowmo.mid_frames([a, a])[0]
    assert m.shape == a.shape and m[..., 2].mean() > 190 and m[..., 0].mean() < 5


def _ch(k, dur, role, text, action="rotate", **kw):
    shot = {"shot": {"id": f"s{k}", "start": 0.0, "end": 9.0, "vision": {"action": action}}, "file": {"name": f"f{k}"}}
    return {"beat": {"n": k + 1, "role": role, "on_screen": text, **kw}, "shot": shot, "dur": dur, "src_start": 1.0}


def test_slow_pick_takes_one_action_beat_and_never_the_hook():
    cast = {"chosen": [_ch(0, 2.0, "a_introducing_open", "Hook.", action="close"),
                       _ch(1, 1.8, "a_fact_single", None, action="open"),
                       _ch(2, 1.5, "close_click", "Clicks shut."),
                       _ch(3, 1.0, "close_click", None, action="close"),      # короче 1.2 с
                       _ch(4, 2.4, "a_fact_single", "Fits a pocket.", action="close", card_s=1.2)]}
    clips = [{"from": i * 60, "durationInFrames": 60} for i in range(5)]
    k, what = script_video.slow_pick(cast, clips, [], 0.5)
    assert k == 2 and "Clicks shut." in what                     # надпись про щелчок важнее открытия
    # под 3D-слоем — не слоумо
    k2, _ = script_video.slow_pick(cast, clips, [{"from": 120, "durationInFrames": 30}], 0.5)
    assert k2 == 1
    # нет действия — нет слоумо
    cast3 = {"chosen": [_ch(0, 2.0, "a_introducing_open", "Hook."), _ch(1, 2.0, "a_fact_single", "Slim.")]}
    assert script_video.slow_pick(cast3, clips, [], 0.5) == (None, "")
