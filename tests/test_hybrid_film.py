"""Гибридный ролик (render3d/hybrid_film.py): съёмка владельца + 3D. Владелец 22.12: «Я не хочу полностью 3д ролики»."""
import itertools
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from render3d import hybrid_film as hf, motion_scenes as mo, transitions as tr

ROOT = Path(__file__).resolve().parents[1]
BRAND = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SEEN = {k: v for k, v in json.loads((ROOT / "qc" / "seen.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}
FILMS = list(hf.FILMS.values())
film = pytest.mark.parametrize("m", FILMS, ids=[m.name for m in FILMS])


@pytest.fixture(autouse=True)
def _logo(monkeypatch):
    """Логотипа в репозитории нет — вместо него плашка той же формы."""
    hf._M.clear()
    if not hf.fc.LOGO.exists():
        monkeypatch.setattr(hf.fc, "logo_mask", lambda w: np.ones((round(w * 0.25), w), np.float32))


@film
def test_real_footage_leads_and_3d_sits_between_it(m):
    """3D — только вместе с настоящей съёмкой: начало и конец настоящие, две 3D-сцены подряд не идут, их доля мала."""
    kinds = [s.three_d for s in m.shots]
    assert not kinds[0] and not kinds[-1] and any(kinds)
    assert not any(a and b for a, b in zip(kinds, kinds[1:]))
    n3 = sum(c["n"] for c in hf.timing(m) if c["shot"].three_d)
    assert n3 / hf.total(m) < 0.20
    solid = n3 + sum(x["dur"] for x in hf.sweeps(m))
    assert solid / hf.total(m) < 0.42


def test_no_workflow_builds_an_all_3d_film():
    names = {p.name for p in (ROOT / ".github" / "workflows").glob("*.yml")}
    assert "hybrid_film.yml" in names and not names & {"film.yml", "motion_film.yml"}
    text = (ROOT / ".github" / "workflows" / "hybrid_film.yml").read_text(encoding="utf-8")
    assert "autoedit-reports" not in text and "push_lib_report" not in text        # в раскадровке — кадры владельца


def test_films_do_not_look_alike():
    for a, b in itertools.combinations(FILMS, 2):
        assert a.track != b.track and a.shots[0].src != b.shots[0].src
        assert not {hf.scene(s) for s in a.shots if s.three_d} & {hf.scene(s) for s in b.shots if s.three_d}
        assert not set(a.sweeps) & set(b.sweeps) and {(k, c) for k, c, _ in a.sweeps} != {(k, c) for k, c, _ in b.sweeps}
        assert len({s.src for s in a.shots} & {s.src for s in b.shots}) <= 2, (a.name, b.name)
    assert len({k for m in FILMS for k, _, _ in m.sweeps}) == len(tr.SHOTS)         # все виды переходов в деле


@film
def test_cuts_are_continuous_and_takes_long_enough(m):
    at = 0
    for c in hf.timing(m):
        assert c["from"] == at and c["n"] >= 24, c
        at += c["n"]
        if c["shot"].three_d:
            last = mo.SHOTS[hf.scene(c["shot"])][1]
            assert c["src"] >= 0 and round(c["src"] * 30) + c["n"] <= last, c
            hit = c["from"] + (hf.accent(c["shot"]) - c["src"]) * 30
            assert hit == pytest.approx(hf.frame_of(m, m.hit), abs=0.6)             # удар сцены — на своей доле музыки
            hits = mo.hits(hf.scene(c["shot"]))
            assert hits is None or min(abs(h[0] - hf.accent(c["shot"])) for h in hits) <= 0.02      # и это правда удар
    assert at == hf.total(m) and 9 <= at / 30 <= 15


@film
def test_forbidden_moments_are_never_used(m):
    """Чужой бренд в кадре и исключённые дубли — нигде (config.exclude_*)."""
    ranges = {k: v for k, v in (CONFIG.get("exclude_ranges") or {}).items() if not k.startswith("_")}
    for c in hf.timing(m):
        s, a, b = c["shot"], c["src"], c["src"] + c["n"] / 30
        assert s.src not in (CONFIG.get("exclude_sources") or {})
        for r in ranges.get(s.src, []):
            lo, hi = (r["start"], r.get("end") or 1e9) if isinstance(r, dict) else (r[0], (r[1] if len(r) > 1 else None) or 1e9)
            assert b <= lo or a >= hi, (s.src, a, b, r)


@film
def test_transitions_fit_between_their_neighbours(m):
    clips = hf.timing(m)
    cuts = {c["from"]: k for k, c in enumerate(clips)}
    for x in hf.sweeps(m):
        k = cuts[x["at"]]                                                           # переход стоит ровно на склейке
        assert k > 0 and x["pre"] <= 0.65 * clips[k - 1]["n"] and x["dur"] - x["pre"] <= 0.5 * clips[k]["n"], x
    assert not {hf.frame_of(m, b) for b in m.whip} & {x["at"] for x in hf.sweeps(m)}
    assert all(hf.frame_of(m, b) in cuts for b in m.whip)


@film
def test_real_click_lands_on_the_beat(m):
    """Щелчок — в миг, когда в кадре владельца створка легла на магнит (qc/seen.json), и этот миг стоит на доле."""
    got = [c for c in hf.timing(m) if c["shot"].shut is not None]
    assert got
    for c in got:
        s = c["shot"]
        assert min(abs(s.shut - x) for x in SEEN[s.src]["shut"]) <= 0.02, s
        beat = hf.beat_of(m, c["from"] + (s.shut - c["src"]) * 30)
        assert abs(beat - round(beat)) * m.beat <= 0.03, (s.src, beat)
        assert c["src"] + 0.4 < s.shut < c["src"] + c["n"] / 30 - 0.2                # видно и как закрывают, и что закрыт


@film
def test_words_are_honest_readable_and_in_the_safe_zone(m):
    text = " ".join(ln.text for ln in m.text)
    low = text.lower().replace("’", "'")
    assert not any(w in low for w in BRAND["forbidden_phrases"] + BRAND["unverified_claims"]) and "!" not in text
    z = BRAND["safe_zone_9x16"]
    assert hf.X >= z["side"] and hf.Y >= z["top"]
    for ln in m.text:
        w = hf._mask(ln.text, hf.SIZE).shape[1]
        assert hf.X + w <= 1080 - z["side"], ln.text
        assert (ln.b - ln.a) * m.beat >= 1.2, (ln.text, "не успеть прочесть")
    beats = np.arange(m.shots[0].beat, m.end, 0.25)
    for b in beats:
        on = [ln for ln in m.text if ln.a <= b < ln.b]
        assert len({ln.row for ln in on}) == len(on) and sum(len(ln.text.split()) for ln in on) <= 6
    assert (m.end - m.logo) * m.beat >= 1.8                                         # логотип и сайт запоминаются


@film
def test_hook_reads_from_the_first_frame_and_logo_only_fades(m):
    img = np.full((960, 540, 3), 90, np.float32)
    hf.words(img, m, 0)
    assert (img.min(2) > 230).mean() > 0.004
    seen = []
    for dt in (-1, 4, 40):
        img = np.full((960, 540, 3), 210, np.float32)
        hf.card(img, m, hf.frame_of(m, m.logo) + dt)
        d = 210 - img.min(2)
        seen.append((d.max(), np.argwhere(d > 0.5 * max(d.max(), 1))[:, 0].min() if d.max() > 1 else None))
    assert seen[0][0] <= 1 < seen[1][0] < seen[2][0] and seen[1][1] == seen[2][1]


def test_match_cut_puts_the_real_case_where_the_3d_one_was():
    """3D-чехол и настоящий на стыке: тот же центр и размер (замер 22.12: 0,512; 0,992; 0,857 и 0,517; 0,827; 0,814)."""
    def where(cam, x, y, size):
        s, dx, dy = cam
        return np.array([540 + (x * 1080 - 540) * s + dx, 960 + (y * 1080 - 960) * s + dy, size * 1080 * s])
    m = hf.FILMS["two"]
    three, real = (next(c for c in hf.timing(m) if c["shot"].move == k) for k in ("match_out", "match_in"))
    assert real["from"] == three["from"] + three["n"]
    a = where(hf.camera(three["shot"], three["n"] / 30, three["n"] / 30), 0.512, 0.992, 0.857)
    b = where(hf.camera(real["shot"], 0.0, real["n"] / 30), 0.517, 0.827, 0.814)
    assert np.abs(a - b).max() < 1.0


@film
def test_camera_never_shows_the_edge_of_a_take(m):
    for c in hf.timing(m):
        d = c["n"] / 30
        for t in np.linspace(0, d, 9):
            s, x, y = hf.camera(c["shot"], t, d)
            assert abs(x) <= (s - 1) * 540 + 0.5 and abs(y) <= (s - 1) * 960 + 0.5, (c["shot"].src, t, s, x, y)
            assert c["shot"].three_d or s <= 1.5


@film
def test_every_transition_has_its_own_sound_and_click_is_real(m, tmp_path):
    got = hf.cues(m, tmp_path)
    for x in hf.sweeps(m):
        t = x["at"] / 30
        assert any(c["kind"] == "whoosh" and c.get("t3d") and abs(c["t"] - t) < 0.6 for c in got), x
    own = [c for c in got if c["kind"] == "scene"]
    assert len(own) == len(m.sweeps) + sum(s.three_d for s in m.shots) and all((tmp_path / c["file"]).exists() for c in own)
    for c in (c for c in hf.timing(m) if c["shot"].shut is not None):
        t = c["from"] / 30 + c["shot"].shut - c["src"]
        assert any(x["kind"] == "magnet" and x.get("live") and x.get("shut") and abs(x["t"] - t) < 0.01 for x in got)
    for b in m.whip:
        assert any(c["kind"] == "whoosh" and abs(c["t"] + 0.1 - hf.frame_of(m, b) / 30) < 0.02 for c in got)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
def test_film_builds_from_takes_and_library_clips(tmp_path):
    m = hf.FILMS["two"]
    for k, c in enumerate(hf.timing(m)):
        n = 75 if c["shot"].three_d else c["n"]
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xD8C8B0:s=108x192:r=30:d=4", "-frames:v", str(n),
                        "-pix_fmt", "yuv420p", str(hf.take_file(tmp_path, k, c["shot"]))], check=True)
    for x in hf.sweeps(m):
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black@0.0:s=108x192:r=30:d=2,format=yuva420p",
                        "-frames:v", str(x["dur"]), "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", str(hf.sweep_file(tmp_path, x))], check=True)
    out = hf.build(m, tmp_path, None, tmp_path / "film.mp4", tmp_path / "sheet.jpg", (108, 192))
    import cv2
    assert cv2.VideoCapture(str(out)).get(cv2.CAP_PROP_FRAME_COUNT) == hf.total(m) and (tmp_path / "sheet.jpg").exists()


@film
def test_no_ghost_of_the_old_words_on_the_new_shot(m):
    """Сборка 22.12: доля приходилась между кадрами, и на первом кадре нового плана оставалась тень прежней надписи."""
    for ln in m.text:
        f = hf.frame_of(m, ln.b)
        if any(x is not ln and x.a <= hf.beat_of(m, f) and f < hf.frame_of(m, x.b) for x in m.text):
            continue
        img = np.full((192, 108, 3), 128, np.float32)
        hf.words(img, m, f)
        assert (img == 128).all(), ln.text
        before = np.full((192, 108, 3), 128, np.float32)
        hf.words(before, m, f - 5)
        assert (before != 128).any(), ln.text


def test_the_workflow_knows_every_film():
    y = (Path(hf.ROOT) / ".github/workflows/hybrid_film.yml").read_text(encoding="utf-8")
    assert json.dumps(list(hf.FILMS)) in y                         # «all» — все ролики таблицы
