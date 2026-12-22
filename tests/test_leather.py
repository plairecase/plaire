"""Тон 3D-чехла — как у настоящего в соседнем кадре (render3d/leather): меняется только кожа нашего рендера."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from render3d import leather as le

ROOT = Path(__file__).resolve().parents[1]
LAB = {"кожа": (45, 20.3, 25.6), "полоска": (62.8, 13.3, 42.1), "фольга": (56, 4.7, 44), "стена": (89, 2.3, 12.7), "тень стены": (62, 2.0, 7.0),
       "магнит": (70, 0.0, 1.0), "чёрная кожа": (17, 0.3, 0.8)}


def rgb(lab):
    return np.clip(cv2.cvtColor(np.float32([[lab]]), cv2.COLOR_LAB2RGB)[0, 0] * 255 + 0.5, 0, 255).astype(np.uint8)


def frame(names=tuple(LAB)):
    """Кадр из полос: по полосе на материал; кожа — первая, самая широкая."""
    rows = [np.tile(rgb(LAB[n]), (120 if n == "кожа" else 40, 60, 1)) for n in names]
    return np.vstack(rows)


def lab_of(img, name, names=tuple(LAB)):
    y = 0
    for n in names:
        h = 120 if n == "кожа" else 40
        if n == name:
            return np.median(le._lab(img[y + 8:y + h - 8]).reshape(-1, 3), axis=0)
        y += h


def test_leather_moves_to_the_real_tone_and_nothing_else():
    a, want = frame(), le.table()["IMG_1440.MOV"]["cognac"]
    have = le.own([a])
    assert np.abs(np.subtract(have, LAB["кожа"])).max() < 1.0
    b = le.paint(a, le.by(have, want))
    assert np.linalg.norm(lab_of(b, "кожа") - want) < 2.5
    for n in ("стена", "тень стены", "магнит", "фольга", "чёрная кожа"):
        assert np.abs(lab_of(b, n) - lab_of(a, n)).max() < 0.8, n
    assert lab_of(b, "полоска")[0] < lab_of(a, "полоска")[0] - 5                     # полоска — та же кожа: темнеет вместе


def test_shift_is_limited_and_skipped_when_close():
    have = (45.0, 20.0, 26.0)
    assert le.by(have, (46.0, 21.0, 27.0)) is None and le.by(None, have) is None and le.by(have, None) is None
    for want in ((90, 60, 80), (5, -20, -30)):
        s = le.by(have, want)
        assert all(lo <= x <= hi for x, (lo, hi) in zip(s, le.LIMIT))
    img = frame()
    assert le.paint(img, None) is img                                              # менять нечего — тот же кадр


def test_alpha_stays():
    a = np.dstack([frame(), np.random.default_rng(1).integers(0, 256, frame().shape[:2], dtype=np.uint8)])
    b = le.paint(a, le.by((45, 20, 26), (37, 23, 38)))
    assert b.shape == a.shape and (b[..., 3] == a[..., 3]).all()


def test_table_is_measured_and_known():
    for name, t in le.table().items():
        L, a, b = t["cognac"]
        assert 25 < L < 70 and 12 < a < 36 and 10 < b < 64, name
        assert "drive" not in name.lower() and "/" not in name                       # только имена файлов, не id Диска
    assert le.near(["IMG_1393.mov"]) is None and le.near(["нет такого"]) is None and le.near([]) is None
    a, b = le.near(["IMG_1440.MOV"]), le.near(["IMG_2012.MOV"])
    assert le.near(["IMG_1440.MOV", "IMG_2012.MOV", "IMG_1393.mov"]) == pytest.approx(np.mean([a, b], axis=0))


def _plan():
    clips = [{"from": 0, "src": "clips/c0.mp4"}, {"from": 60, "src": "clips/c1.mp4", "lib3d": "sc_mo_air_cognac"},
             {"from": 120, "src": "clips/c2.mp4"}, {"from": 180, "src": "clips/c3.mp4", "lib3d": "dark_macro_open_cognac"}]
    segs = [NS(name="IMG_2012.MOV"), NS(name="lib3d/sc_mo_air_cognac_v3.mp4"), NS(name="IMG_1440 задом"), NS(name="lib3d/dark.mp4")]
    return {"clips": clips, "sweeps": [{"at": 120, "src": "lib3d/tr_hover_cognac_v3.webm"}]}, segs


def test_daily_montage_touches_only_our_clips(monkeypatch, tmp_path):
    got = []
    monkeypatch.setattr(le, "adapt", lambda src, out, names, color: got.append((src.name, out.name, tuple(names))) or (0.8, 2.0, 9.0, 45.0))
    props, segs = _plan()
    memo, of = {}, lambda n: "IMG_1440.MOV" if "задом" in n else n
    done = le.montage(props, segs, tmp_path, "cognac", of, memo, log=lambda m: None)
    assert [g[0] for g in got] == ["c1.mp4", "tr_hover_cognac_v3.webm"] and len(done) == 2
    assert got[0][2] == ("IMG_2012.MOV", "IMG_1440.MOV") and got[1][2] == ("IMG_1440.MOV",)
    assert [c["src"] for c in props["clips"]][0::2] == ["clips/c0.mp4", "clips/c2.mp4"]   # съёмка владельца — как была
    assert props["clips"][1]["src"] == "clips/" + got[0][1] and props["sweeps"][0]["src"] == "lib3d/" + got[1][1]
    got.clear()                                                                    # вторая сборка: из исходного клипа, не из крашеного
    le.montage(props, segs, tmp_path, "cognac", of, memo, log=lambda m: None)
    assert [g[0] for g in got] == ["c1.mp4", "tr_hover_cognac_v3.webm"]


def test_daily_montage_survives_a_failure_and_skips_black(monkeypatch, tmp_path):
    def boom(*a):
        raise RuntimeError("нет ffmpeg")
    monkeypatch.setattr(le, "adapt", boom)
    props, segs = _plan()
    before = json.dumps(props)
    assert le.montage(props, segs, tmp_path, "cognac", log=lambda m: None) == [] and json.dumps(props) == before
    monkeypatch.setattr(le, "adapt", lambda *a: pytest.fail("чёрный чехол не трогаем"))
    assert le.montage(props, segs, tmp_path, "black", log=lambda m: None) == []


def test_switch_and_wiring():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["hybrid"]
    assert cfg["match_leather"] is True
    s = (ROOT / "scripts/make_videos.py").read_text(encoding="utf-8")
    assert s.index("shutil.copyfile(get_src(st_[key_])") < s.index("leather_mod.montage(") < s.index('d / "_silent.mp4", cfg)')


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="нет ffmpeg")
@pytest.mark.parametrize("ext", ["mp4", "webm"])
def test_clip_is_repainted(tmp_path, ext):
    names = ("кожа", "стена")
    img = np.tile(frame(names), (2, 3, 1))[:240, :160]
    fr = [np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]) if ext == "webm" else img] * 5
    le.write(fr, "30/1", tmp_path / f"a.{ext}")
    shift = le.adapt(tmp_path / f"a.{ext}", tmp_path / f"b.{ext}", ["IMG_1440.MOV", "IMG_1393.mov"])
    out, rate = le.read(tmp_path / f"b.{ext}")
    assert shift and len(out) == 5 and rate == "30/1" and out[0].shape == fr[0].shape
    assert np.linalg.norm(lab_of(out[2], "кожа", names) - le.table()["IMG_1440.MOV"]["cognac"]) < 4
    assert np.linalg.norm(lab_of(out[2], "стена", names) - LAB["стена"]) < 2.5
    assert le.adapt(tmp_path / f"a.{ext}", tmp_path / f"c.{ext}", ["IMG_1393.mov"]) is None and not (tmp_path / f"c.{ext}").exists()
