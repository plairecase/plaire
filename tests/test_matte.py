"""Маски предметов в съёмке (render3d/matte.py): по ним надпись встаёт за руками и чехлом. Модель (SAM 2.1) — только в сборке."""
import shutil

import numpy as np
import pytest

from render3d import hybrid_film as hf, matte


def test_points_read_places_and_exclusions():
    xy, on = matte.points("0.4,0.5;-0.1,0.2")
    assert np.allclose(xy, [[0.4, 0.5], [0.1, 0.2]]) and on.tolist() == [1, 0]


def test_masks_are_kept_until_anything_about_the_take_changes():
    a = matte.key("take.mov", 1.0, 30, (1080, 1920), (("case", 1.2, "0.5,0.5"),))
    assert a == matte.key("take.mov", 1.0, 30, (1080, 1920), (("case", 1.2, "0.5,0.5"),))
    assert len({a, matte.key("take.mov", 1.1, 30, (1080, 1920), (("case", 1.2, "0.5,0.5"),)),
                matte.key("take.mov", 1.0, 30, (1080, 1920), (("case", 1.2, "0.5,0.6"),))}) == 3


def test_edge_follows_the_picture_not_the_model():
    """Модель даёт край грубо; настоящий — там, где меняется сама съёмка."""
    rgb = np.full((480, 270, 3), 40, np.uint8)
    rgb[:, 140:] = 210
    logits = np.where(np.arange(270) >= 137, 8.0, -8.0)[None].repeat(480, 0).astype(np.float32)
    m = matte.edge(logits, rgb)
    assert m.dtype == np.uint8 and m[:, :130].max() < 20 and m[:, 150:].min() > 235


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
def test_mask_file_gives_back_the_same_mask(tmp_path):
    m = np.random.default_rng(2).integers(0, 255, (5, 64, 36), np.uint8)
    assert (matte.read(matte.write(tmp_path / "m.mkv", m)) == m).all()


def test_every_prompt_of_the_films_is_inside_its_take():
    """Точка вне кадра или вне куска дубля — и маска поедет по чужому месту."""
    for m in hf.FILMS.values():
        for c in hf.timing(m):
            for what, sec, text in c["shot"].masks:
                xy, on = matte.points(text)
                assert what in ("hands", "case", "bag", "dark") and on[0] == 1 and ((xy >= 0) & (xy <= 1)).all()
                assert -0.02 <= sec - c["src"] <= (c["take"] - 1) / 30 + 0.02, (m.name, c["shot"].src, what)


def test_short_floats_only_where_the_processor_has_them(monkeypatch):
    """23.12: на машине без bfloat16 кадр маски считался 100 с вместо 10 — там модель идёт в float32."""
    import sys
    from types import SimpleNamespace as NS
    from render3d import matte
    no, yes = (lambda: False), (lambda: True)
    for cpu, want in ((NS(_is_avx512_bf16_supported=no, _is_amx_tile_supported=no), False), (NS(), False),
                      (NS(_is_avx512_bf16_supported=yes), True), (NS(_is_avx512_bf16_supported=no, _is_amx_tile_supported=yes), True)):
        monkeypatch.setitem(sys.modules, "torch", NS(cpu=cpu))
        assert matte.short_floats() is want
