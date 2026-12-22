"""Ролик 3D motion из сцен sc_mo_* (render3d/motion_film.py): удары на тактах, слова на декорации, звук, сборка."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from render3d import motion_film as mf, motion_scenes as mo

ROOT = Path(__file__).resolve().parents[1]
BRAND = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _logo(monkeypatch):
    """Логотипа в репозитории нет — вместо него плашка той же формы."""
    if not mf.fc.LOGO.exists():
        monkeypatch.setattr(mf.fc, "logo_mask", lambda w: np.ones((round(w * 0.23), w), np.float32))


def _screens():
    return list(zip(mf.FILM, mf.timing()))


def test_every_hit_lands_on_the_first_beat_and_clips_are_long_enough():
    cuts = mf.timing()
    assert len({tk.shot for tk in mf.FILM}) == len(mf.FILM) == 8                   # один и тот же момент дважды не идёт
    for k, (tk, c) in enumerate(_screens()):
        assert c["t"] * 30 == pytest.approx(round(c["t"] * 30), abs=1e-6)          # склейка — на кадре
        hit = c["t"] + mo.SCENES[tk.shot]["accent"] - c["src"]
        assert hit == pytest.approx(mf.DOWN[k] - mf.DOWN[0] + mf.BEAT, abs=0.5 / 30 + 1e-6)
        assert 0 <= c["src"] and c["src"] + c["dur"] <= mo.SHOTS[tk.shot][1] / 30 + 1e-6
        if k:
            assert c["t"] == pytest.approx(cuts[k - 1]["t"] + cuts[k - 1]["dur"], abs=1e-6)
    assert 13 <= cuts[-1]["t"] + cuts[-1]["dur"] <= 16
    assert [tk.color for tk in mf.FILM] == ["black", "cognac"] * 4


def test_case_opens_when_the_beat_comes_in():
    """Владелец 22.12: «Также используй в 3д видео открытие чехла»: до вступления бита чехол падает на стол, на первой
    доле раскрыт до конца, и сразу встаёт «Holds two.»."""
    tk, c = next((tk, c) for tk, c in _screens() if tk.shot == "sc_mo_open")
    assert mf.DOWN[mf.FILM.index(tk)] == 29.982 and tk.lines == (("Holds two.", tk.lead),)
    fall, full = (h[0] for h in (mo.hits(tk.shot)[0], mo.hits(tk.shot)[-1]))
    assert c["src"] + 0.1 < fall < full == mo.SCENES[tk.shot]["accent"]             # падение видно, а не только открытый чехол
    assert c["src"] + c["dur"] - full >= 1.0                                        # и секунда, чтобы разглядеть, что внутри


def test_words_are_short_honest_and_stay_in_the_safe_zone():
    text = " ".join(s for tk in mf.FILM for s, _ in tk.lines)
    low = text.lower().replace("’", "'")
    assert not any(w in low for w in BRAND["forbidden_phrases"] + BRAND["unverified_claims"]) and "!" not in text
    assert "ultra-slim" in low and "holds two" in low                              # факты — из brand.json
    assert {"Ultra-slim", "Holds 2"} <= set(BRAND["product"]["facts"])
    z = BRAND["safe_zone_9x16"]
    for tk, c in _screens():
        assert sum(len(s.split()) for s, _ in tk.lines) <= BRAND["text_rules"]["max_words_per_screen"]
        a, b = round(c["src"] * 30) + 1, round((c["src"] + c["dur"]) * 30)
        for m, center, size, when, _ in mf.rows(tk):
            pts = np.vstack([mf.box(tk, f, center, (size[0], size[1] * 0.72)) for f in (a, (a + b) // 2, b)])
            assert pts[:, 0].min() >= z["side"] - 2 and pts[:, 0].max() <= 1080 - z["side"] + 2, (tk.shot, pts[:, 0])
            assert pts[:, 1].min() >= z["top"] - 4 and pts[:, 1].max() <= 1920 - z["bottom"], (tk.shot, pts[:, 1])
            assert (when or 0) * mf.BEAT <= c["dur"] - 1.0, (tk.shot, "строку не успеть прочесть")
        assert c["dur"] >= 1.5, (tk.shot, "надпись мелькает")
    assert mf.timing()[-1]["dur"] - mf.SITE_AT * mf.BEAT >= 1.6                    # сайт — последнее, что запоминают


def test_letters_on_the_table_keep_the_shape_of_the_font():
    """Стол виден под углом: буквы вытянуты вглубь ровно настолько, чтобы на экране не казаться сплющенными."""
    for tk, c in _screens():
        f = round((c["src"] + c["dur"] / 2) * 30)
        for m, center, size, _, _ in mf.rows(tk):
            q = mf.box(tk, f, center, size)
            w = np.linalg.norm(q[1] - q[0] + q[2] - q[3])
            h = np.linalg.norm(q[3] - q[0] + q[2] - q[1])
            assert 0.9 < (w / h) / (m.shape[1] / m.shape[0]) < 1.1, tk.shot


def test_first_frame_already_reads():
    """Крючок виден с первого кадра, без ожидания анимации."""
    img = np.full((480, 270, 3), 200, np.float32)
    mf.letter(img, mf.FILM[0], round(mf.timing()[0]["src"] * 30) + 1, 0.0)
    assert (img.min(2) < 90).mean() > 0.01
    for tk in mf.FILM[1:]:                                                         # у остальных строки встают после склейки
        img = np.full((480, 270, 3), 200, np.float32)
        mf.letter(img, tk, 20, -0.01)
        assert np.allclose(img, 200), tk.shot


@pytest.mark.parametrize("rgb", [(176, 104, 62), (30, 30, 33)])
def test_cases_pass_in_front_of_the_words(rgb):
    """Буквы лежат на стене: там, где пролетает чехол, их нет, на свету и в тени — есть."""
    tk, f = mf.FILM[0], 20
    wall = np.full((960, 540, 3), (222, 202, 176), np.float32)
    wall[:, :200] = (138, 122, 108)                                                # тень на стене — не чехол
    img = wall.copy()
    img[100:360, 230:330] = rgb
    before = img.copy()
    mf.letter(img, tk, f, 0.0)
    ink = np.abs(img - before).max(2)
    assert ink[110:350, 240:320].max() < 6
    assert ink[:, :200].max() > 60 and ink[:, 340:].max() > 90


def test_logo_only_fades_in():
    tk = mf.FILM[-1]
    seen = []
    for beats in (mf.LOGO_AT, mf.LOGO_AT + 0.3, mf.LOGO_AT + 3):
        img = np.full((960, 540, 3), 210, np.float32)
        mf.letter(img, tk, 60, beats)
        m = np.abs(img - 210).max(2)                                               # финал светлее стены: солнечный свет, не краска
        seen.append((m.max(), np.argwhere(m > 0.5 * max(m.max(), 1))[:, 0].min() if m.max() > 1 else None))
    assert seen[0][0] == 0 < seen[1][0] < seen[2][0] and seen[1][1] == seen[2][1]


def test_sound_plan_has_hits_and_a_whoosh_on_every_cut(tmp_path):
    got = mf.cues(tmp_path)
    whoosh = [c for c in got if c["kind"] == "whoosh"]
    assert [c["cut"] for c in whoosh] == [1, 2, 3, 4, 5, 6, 7]
    scene = [c for c in got if c["kind"] == "scene"]
    assert len(scene) == 6 and all(c["accent"] is not None and (tmp_path / c["file"]).exists() for c in scene)
    downs = [d - mf.DOWN[0] + mf.BEAT for d in mf.DOWN]
    for c in scene:                                                                # главный удар — на первой доле
        assert min(abs(c["t"] + c["accent"] - d) for d in downs) < 0.03, c


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
def test_film_builds_from_library_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "W", 108)
    monkeypatch.setattr(mf, "H", 192)
    clips = tmp_path / "clips"
    clips.mkdir()
    for tk in mf.FILM:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xD8C8B0:s=108x192:r=30:d=2.5", "-frames:v",
                        "75", "-pix_fmt", "yuv420p", str(clips / mf.clip_name(tk))], check=True)
    out = mf.build(clips, None, tmp_path / "film.mp4", tmp_path / "sheet.jpg")
    import cv2
    v = cv2.VideoCapture(str(out))
    want = round((mf.timing()[-1]["t"] + mf.timing()[-1]["dur"]) * 30)
    assert v.get(cv2.CAP_PROP_FRAME_COUNT) == want and (tmp_path / "sheet.jpg").exists()
