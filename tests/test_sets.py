"""Студийная декорация 3D-сцен (render3d/sets.py): цвета из поля бренда, текст под яркость плиты, чистка альфы."""
import numpy as np

from render3d import sets


def test_fields_shared_with_hybrid():
    from planner import hybrid
    assert hybrid.FIELDS is sets.FIELDS and set(sets.FIELDS) == {"cognac", "black"}


def test_pick_ink_by_contrast():
    assert sets.pick_ink((0.85, 0.84, 0.82)) == "#121212"          # светлый камень — тёмный текст
    assert sets.pick_ink((0.51, 0.22, 0.09)) == "#F5F4F0"          # тёмный коньяк — светлый текст
    for (field, _f2, ink) in sum(sets.FIELDS.values(), ()):
        assert sets.pick_ink(sets.hex_rgb(field)) == ink            # на ровном поле — тот же текст, что у монтажа


def test_tones_arch_darker_podium_not_white():
    for (field, _f2, _ink) in sum(sets.FIELDS.values(), ()):
        t = sets.tones(field)
        assert all(a < w for a, w in zip(t["arch"], t["wall"]))
        assert max(t["podium"]) <= 0.85


def test_clean_alpha_drops_faint_veil_keeps_shadow(tmp_path):
    import cv2

    from render3d import library_plan as lp
    im = np.zeros((40, 40, 4), np.uint8)
    im[..., 3] = 4                                                  # пелена ловушки тени
    im[10:20, 10:20, 3] = 90                                        # тень у чехла
    im[22:30, 22:30, 3] = 255                                       # чехол
    cv2.imwrite(str(tmp_path / "f0001.png"), im)
    assert lp.clean_alpha(tmp_path) == 1
    a = cv2.imread(str(tmp_path / "f0001.png"), cv2.IMREAD_UNCHANGED)[..., 3]
    assert a[0, 0] == 0 and a[15, 15] == 90 and a[25, 25] == 255


def test_on_plate_uses_centre_of_plate(tmp_path):
    import cv2

    from render3d import library_plan as lp
    pl = np.zeros((180, 100, 3), np.uint8)
    pl[:, :] = (0, 0, 255)
    pl[40:140, 22:78] = (0, 255, 0)                                 # центр плиты = кадр при OVERSCAN 1.8
    cv2.imwrite(str(tmp_path / "plate.jpg"), pl)
    fr = np.zeros((100, 56, 4), np.uint8)
    cv2.imwrite(str(tmp_path / "f0001.png"), fr)
    out = lp.on_plate(tmp_path / "f0001.png", tmp_path / "plate.jpg")
    assert out.shape[:2] == (100, 56) and out[50, 28, 1] > 200 and out[50, 28, 2] < 60


def test_soft_shadow_drops_speckles_keeps_shadow_and_edges():
    """22.12: на белой арке — рябь: крапины до 24/255 там, где тени нет. Тень под чехлом такой же плотности — остаётся."""
    from render3d import library_plan as lp
    rng = np.random.default_rng(1)
    a = np.zeros((960, 540), np.uint8)
    a[60:200, 300:500][rng.random((140, 200)) < 0.2] = 24             # крапины: в среднем ~5
    a[600:680, 150:400] = 17                                         # мягкая тень на подиуме
    a[300:560, 150:400] = 255
    a[298:300, 150:400] = 120                                        # сглаженный край чехла
    b = lp.soft_shadow(a)
    assert b[60:200, 300:500].max() <= 6 and b[60:200, 300:500].mean() < 0.5
    assert b[640, 270] == 17 and (b[300:560, 150:400] == 255).all() and (b[299, 160:390] == 120).all()


def test_repair_marks_only_clips_with_a_plate(monkeypatch, tmp_path):
    from analyze import drive
    from render3d import library_plan as lp
    done = []
    monkeypatch.setattr(lp, "WORK", tmp_path)
    monkeypatch.setattr(drive, "download", lambda folder, name, dest, *a, **k: dest)
    monkeypatch.setattr(drive, "upload", lambda local, path: done.append(path))
    monkeypatch.setattr(lp, "decode_alpha", lambda vid, d: 3)
    monkeypatch.setattr(lp, "clean_alpha", lambda d: 3)
    monkeypatch.setattr(lp, "encode", lambda d, out: out.write_bytes(b"x" * 7) == 7)
    man = {"twin": {"cut_float_cognac": {"file": "a_v3.webm", "alpha": True, "plates": [{}], "frames": 3},
                    "sc_x_black": {"file": "b.mp4", "frames": 3}},
           "clips": {"cut_drop_black": {"file": "c.webm", "alpha": True, "plates": [{}], "frames": 4},
                     "cut_open_black": {"file": "d.webm", "alpha": True, "plates": [{}], "frames": 3,
                                        "alpha_clean": lp.ALPHA_CLEAN}}}
    lines = lp.repair_alpha("st", man)
    assert done == ["st/3d_library/a_v3.webm"] and man["twin"]["cut_float_cognac"]["alpha_clean"] == lp.ALPHA_CLEAN
    assert man["twin"]["cut_float_cognac"]["bytes"] == 7 and "alpha_clean" not in man["clips"]["cut_drop_black"]
    assert len(lines) == 2 and lp.repair_alpha("st", {"twin": man["twin"]}) == []
