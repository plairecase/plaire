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
