"""Нарезка плана (planner/media): клип начинается со своего первого кадра — ни повторов, ни пропусков."""
import random
import shutil
import subprocess

import numpy as np
import pytest

from planner import media

BITS = 7


def test_first_frame_is_the_nearest_one():
    for k in range(1000):                                    # начала плана — сотые доли секунды
        start = k / 100
        f0 = media.first_frame(start, 30)
        assert abs(f0 / 30 - start) <= 0.5 / 30 + 1e-9, start
    for f0 in range(1, 300):                                 # 3D-середина просит кадр f0 чуть раньше него (script_video.act3d)
        assert media.first_frame(round((f0 - 0.3) / 30, 4), 30) == f0
    assert media.first_frame(0.0, 30) == 0


def test_the_source_is_rewound_a_little_and_the_clock_starts_at_zero():
    for start in (0.0, 0.03, 0.18, 3.77, 12.3456):
        at, lead, rate = media.seek(start, 30)
        assert 0 <= start - at <= media.LEAD_S + 0.001 and at == round(at, 3)
        shift = float(lead.split("(")[1].split(")")[0])
        assert abs(at + shift - start + media.TIE / 30) < 1e-4 and rate.endswith("start_time=0")
    assert media.seek(1.0, 30, 0.5) == (1.0, "", "fps=30")  # слоумо ставит первый кадр в ноль само


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
@pytest.mark.parametrize("rate", (30, 60, 25))
def test_a_clip_has_no_frame_twice_at_its_start(tmp_path, rate):
    """Проба 27.12: 3D-концовка с 0.19 с начиналась с одного кадра два раза подряд."""
    count = np.full((100, 24 * 8, 108), 20, np.uint8)        # номер кадра — светлыми полосами
    for f in range(100):
        for b in range(BITS):
            count[f, 24 * b + 2:24 * b + 22] = 230 if f >> b & 1 else 20
    src = tmp_path / "lib3d" / "n.mp4"
    src.parent.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "108x192", "-r", str(rate), "-i", "-",
                    "-vf", "scale=1080:1920:flags=neighbor", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", str(src)],
                   input=count.tobytes(), check=True)
    n, some = 6, random.Random(rate)
    for start in [0.0, 0.15, 0.18] + [round(some.uniform(0, 1.3), 2) for _ in range(3)]:
        clip = media.cut(src, start, round((n + 0.1) / 30, 4), tmp_path / "c.mp4", 30, 28, False, [0, 0, 1, 1])
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(clip)],
                             capture_output=True, text=True, check=True).stdout
        assert float(out.split()[0].strip(",")) == 0         # первое место в клипе занято: плееру нечего повторять
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", "scale=108:192:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                             capture_output=True, check=True).stdout
        got = [sum(int(x[24 * b + 12, 54] > 125) << b for b in range(BITS)) for x in np.frombuffer(raw, np.uint8).reshape(-1, 192, 108)][:n]
        if rate == 30:
            first = media.first_frame(start, 30)
            assert got == list(range(first, first + n)), start
        far = 0.55 / 30 if rate >= 30 else 1 / rate          # из 25 к/с каждый пятый кадр неизбежно держится дольше
        assert all(abs(g / rate - start - k / 30) <= far + 0.001 for k, g in enumerate(got)), (start, got)
