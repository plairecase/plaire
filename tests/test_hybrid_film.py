"""Гибридный ролик (render3d/hybrid_film.py): съёмка владельца + 3D. Владелец 22.12: «Я не хочу полностью 3д ролики»,
«Надо придумать логическую цепочку видео… чтобы видео имело смысл», «И видео должны тоже идти по логике», «Не надо цифры!»."""
import itertools
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from audio import scene_sound as ss
from qc import seen
from render3d import hero_scenes as hero, hybrid_film as hf, kinetic, leather, matte

ROOT = Path(__file__).resolve().parents[1]
BRAND = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
FILMS = list(hf.FILMS.values())
film = pytest.mark.parametrize("m", FILMS, ids=[m.name for m in FILMS])
# настоящий кадр, по которому снята поза 3D-чехла на склейке: сцена → (секунда дубля до неё, секунда дубля после)
JOINT = {"sc_mx_drop": (4.80, 0.0), "sc_mx_hall": (3.40, 8.60)}


@pytest.fixture(autouse=True)
def _logo(monkeypatch):
    """Логотипа в репозитории нет — вместо него плашка той же формы."""
    hf._M.clear()
    if not hf.fc.LOGO.exists():
        monkeypatch.setattr(hf.fc, "logo_mask", lambda w: np.ones((round(w * 0.25), w), np.float32))


def last_second(c):
    """Секунда исходника в последнем кадре плана."""
    return c["src"] + hf.shown(c["shot"], c["n"])[-1] / 30


# ------------------------------------------------------------------ порядок: одна история
@film
def test_real_footage_leads_and_3d_sits_between_it(m):
    """3D — только вместе с настоящей съёмкой: начало и конец настоящие, две 3D-сцены подряд не идут, их доля мала; где
    сцены нет, 3D — переход."""
    kinds = [s.three_d for s in m.shots]
    assert not kinds[0] and not kinds[-1] and (any(kinds) or m.sweeps)
    assert not any(a and b for a, b in zip(kinds, kinds[1:]))
    n3 = sum(c["n"] for c in hf.timing(m) if c["shot"].three_d)
    assert n3 / hf.total(m) < 0.28
    assert (n3 + sum(x["dur"] for x in hf.sweeps(m))) / hf.total(m) < 0.42


@film
def test_one_scene_one_case_in_the_order_it_happened(m):
    """Один чехол одного цвета; основа — один дубль, и время в нём идёт только вперёд; других мест — не больше двух."""
    real = [c for c in hf.timing(m) if not c["shot"].three_d]
    for c in real:
        assert m.color in leather.table()[c["shot"].src], c["shot"].src
    for s in (s for s in m.shots if s.three_d):
        assert s.src.endswith("_" + m.color)
    for a, b in itertools.combinations(real, 2):
        if a["shot"].src == b["shot"].src:
            assert b["src"] > last_second(a), (a["shot"].src, "повтор или шаг назад")
    names = [c["shot"].src for c in real]
    assert len({n for n in names[1:] if n != names[0]}) <= 2 and names[0] not in names[-1]


@film
def test_state_of_the_case_never_jumps(m):
    """Закрыт → раскрыт, внутри два → закрыт: один раз и по порядку, на склейках состояние то же. Что видно в дубле —
    qc/seen.json, в 3D — углы створки."""
    story, last = [], None
    for c in hf.timing(m):
        s = c["shot"]
        if s.three_d:
            now = [x[hf.scene(s)][2] > 60 for x in (hero.START, hero.END)]
        else:
            now = [{"c": False, "i": True, "e": True}.get(seen.letter(s.src, t)) for t in np.arange(c["src"] + 0.03, last_second(c), 0.1)]
            now = [x for x in now if x is not None]
        assert not now or last is None or now[0] == last, (s.src, "чехол сменил состояние на склейке")
        last = now[-1] if now else last
        story += now
    assert [k for k, _ in itertools.groupby(story)] == [False, True, False]


@film
def test_3d_starts_and_ends_in_the_pose_of_the_real_case(m):
    """Склейка съёмка ↔ 3D незаметна: в 3D поза снята с того самого кадра, и кадр на стыке не увеличен."""
    clips = hf.timing(m)
    for k, c in enumerate(clips):
        if not c["shot"].three_d:
            continue
        before, after = clips[k - 1], clips[k + 1]
        a, b = JOINT[hf.scene(c["shot"])]
        assert abs(last_second(before) - a) <= 0.08 and abs(after["src"] - b) <= 0.03
        assert c["src"] <= 0.04 and round(c["src"] * 30) + c["n"] >= hero.SHOTS[hf.scene(c["shot"])][1] - 1
        for x, t in ((before, 1.0), (c, 0.0), (c, 1.0), (after, 0.0)):
            d = x["n"] / 30
            assert hf.camera(x["shot"], t * d, d) == (1.0, 0.0, 0.0), x["shot"].src


@film
def test_all_words_stand_at_one_height_and_fade_in_place(m):
    """Владелец 23.12: «Я не хочу чтобы он поднимался», «Мне не нравится как текст уходит вниз, пусть он будет на одной
    высоте»: первая строка каждой надписи — на TOP, вторая — под ней; руки и чехол проходят перед словами."""
    assert m.text[0].enter == "stay" and all(ln.enter == "soft" for ln in m.text[1:])
    assert {ln.leave for ln in m.text} <= {"soft", "cut"}
    cuts = hf.timing(m)
    for ln in m.text:
        beside = [o for o in m.text if o is not ln and o.a < ln.b and ln.a < o.b]
        above = [o for o in beside if o.y == kinetic.TOP and o.y < ln.y]
        assert ln.y == kinetic.TOP or (above and all(30 <= ln.y - o.base <= 55 for o in above)), ln.text
        for c in cuts[:-1]:
            a, b = max(hf.frame_of(m, ln.a), c["from"]), min(hf.frame_of(m, ln.b), c["from"] + c["n"])
            if b - a > 2 and ln.behind and not c["shot"].three_d and c["shot"].melt == 0:
                assert {"case", "hands"} <= set(hf.things(c["shot"])), (ln.text, c["shot"].src, "надпись легла бы на руку")


def test_words_meet_the_click():
    """«Just in case.», «Private party.» — точка ровно на щелчок чехла."""
    for m in FILMS:
        ends = [ln.dot for ln in m.text if ln.dot is not None]
        clicks = [hf.beat_of(m, c["from"] + hf.moment(c["shot"], c["shot"].shut) * 30) for c in hf.timing(m) if c["shot"].shut is not None]
        assert all(min(abs(x - c) for c in clicks) * m.beat <= 0.035 for x in ends), (m.name, ends, clicks)
        assert ends or m.name == "pocket"


def test_no_doors_and_no_water_in_the_films():
    """Владелец 23.12: «открытие двери на 3д анимации вообще не подходит»; 24.12: «Убери 3д motion с водой. Не добавляй ее никогда»."""
    assert {hf.scene(s) for m in FILMS for s in m.shots if s.three_d} == {"sc_mx_drop", "sc_mx_hall"}
    assert not any(w in ln.text.lower() for m in FILMS for ln in m.text for w in ("door", "water", "lake", "sea"))


def test_no_workflow_builds_an_all_3d_film():
    names = {p.name for p in (ROOT / ".github" / "workflows").glob("*.yml")}
    assert "hybrid_film.yml" in names and not names & {"film.yml", "motion_film.yml"}
    text = (ROOT / ".github" / "workflows" / "hybrid_film.yml").read_text(encoding="utf-8")
    assert "autoedit-reports" not in text and "push_lib_report" not in text        # в раскадровке — кадры владельца


def test_films_do_not_look_alike():
    for a, b in itertools.combinations(FILMS, 2):
        assert a.track != b.track and a.shots[0].src != b.shots[0].src
        assert not {hf.scene(s) for s in a.shots if s.three_d} & {hf.scene(s) for s in b.shots if s.three_d}
        assert {(k, c) for k, c, _ in a.sweeps} != {(k, c) for k, c, _ in b.sweeps}
        assert len({s.src for s in a.shots} & {s.src for s in b.shots}) <= 1, (a.name, b.name)


# ------------------------------------------------------------------ время
@film
def test_cuts_are_continuous_and_takes_long_enough(m):
    at = 0
    for c in hf.timing(m):
        assert c["from"] == at and c["n"] >= 20, c
        at += c["n"]
        if c["shot"].three_d:
            shot = hf.scene(c["shot"])
            assert c["src"] >= 0 and round(c["src"] * 30) + c["n"] <= hf._of(shot).SHOTS[shot][1], c
            hit = c["from"] + (hf.accent(c["shot"]) - c["src"]) * 30
            assert hit == pytest.approx(hf.frame_of(m, m.hit), abs=0.6)             # удар сцены — на своей доле музыки
            assert min(abs(h[0] - hf.accent(c["shot"])) for h in ss._move(shot)[0]) <= 0.02     # и это правда удар
    assert at == hf.total(m) and 9 <= at / 30 <= 15


def test_slow_part_shows_every_frame_twice_as_long():
    s = hf.Shot("x.mov", 0, 1.0, slow=(1.2, 1.4))
    assert hf.shown(s, 24)[:20] == [0, 1, 2, 3, 4, 5, 6, 6.5, 7, 7.5, 8, 8.5, 9, 9.5, 10, 10.5, 11, 11.5, 12, 13]
    for sec in (1.1, 1.3, 1.5):
        assert 1.0 + hf.shown(s, 40)[round(hf.moment(s, sec) * 30)] / 30 == pytest.approx(sec, abs=1e-6)


@film
def test_forbidden_moments_are_never_used(m):
    """Чужой бренд в кадре и исключённые дубли — нигде (config.exclude_*)."""
    ranges = {k: v for k, v in (CONFIG.get("exclude_ranges") or {}).items() if not k.startswith("_")}
    for c in hf.timing(m):
        s, a, b = c["shot"], c["src"], c["src"] + c["take"] / 30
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


@film
def test_real_click_lands_on_the_beat(m):
    """Щелчок — в миг, когда в кадре владельца створка легла на магнит, и этот миг стоит на доле. Фильмы вышли 24–26.12 с
    отметкой по кадрам; с 01.01.2027 в qc/seen.json стоит слышимый щелчок, он рядом, но не дальше 0,16 с."""
    got = [c for c in hf.timing(m) if c["shot"].shut is not None]
    assert len(got) == 1
    for c in got:
        s, at = c["shot"], hf.moment(c["shot"], c["shot"].shut)
        assert min(abs(s.shut - x) for x in seen.shuts(s.src)) <= 0.16, s
        beat = hf.beat_of(m, c["from"] + at * 30)
        assert abs(beat - round(beat)) * m.beat <= 0.03, (s.src, beat)
        assert 0.4 < at < c["n"] / 30 - 0.2                                         # видно и как закрывают, и что закрыт


# ------------------------------------------------------------------ слова
@film
def test_words_are_honest_readable_and_in_the_safe_zone(m):
    text = " ".join(ln.text for ln in m.text)
    low = text.lower().replace("’", "'")
    assert not any(w in low for w in BRAND["forbidden_phrases"] + BRAND["unverified_claims"]) and "!" not in text
    assert not any(c.isdigit() for c in text)                                       # владелец 22.12: «Не надо цифры!»
    z, box = BRAND["safe_zone_9x16"], {}
    for ln in m.text:
        x0, y0, x1, y1 = box[ln] = kinetic.box(ln)
        assert x0 >= z["side"] and y0 >= z["top"] and x1 <= 1080 - z["side"] and y1 <= 1920 - z["bottom"], ln.text
        assert (ln.b - ln.a) * m.beat >= (1.15 if " " in ln.text else 1.05), (ln.text, "не успеть прочесть")
    for b in np.arange(m.shots[0].beat, m.end, 0.25):
        on = [ln for ln in m.text if ln.a <= b < ln.b]
        assert sum(len(ln.text.split()) for ln in on) <= 6
        for p, q in itertools.combinations(on, 2):
            (a0, b0, a1, b1), (c0, d0, c1, d1) = box[p], box[q]
            assert a1 <= c0 or c1 <= a0 or b1 <= d0 or d1 <= b0, (p.text, q.text, "строки налезают")
    assert (m.end - m.logo) * m.beat >= 1.6                                         # логотип и сайт запоминаются
    assert all(ln.b <= m.logo + 0.01 for ln in m.text)                              # и ничто на них не лежит


@film
def test_hook_reads_from_the_first_frame_and_logo_only_fades(m):
    sec = lambda b: hf.frame_of(m, b) / 30                                          # noqa: E731
    played = [kinetic.play(ln, sec, 40) for ln in m.text if ln.a <= m.shots[0].beat]
    img = np.full((960, 540, 3), 90, np.float32)
    kinetic.paint(img, played, 0)
    assert played and (np.abs(img.min(2) - 90) > 60).mean() > 0.004
    seen_ = []
    for dt in (-1, 4, 40):
        img = np.full((960, 540, 3), 210, np.float32)
        hf.card(img, m, hf.frame_of(m, m.logo) + dt)
        d = 210 - img.min(2)
        seen_.append((d.max(), np.argwhere(d > 0.5 * max(d.max(), 1))[:, 0].min() if d.max() > 1 else None))
    assert seen_[0][0] <= 1 < seen_[1][0] < seen_[2][0] and seen_[1][1] == seen_[2][1]


@film
def test_no_ghost_of_the_old_words_on_the_new_shot(m):
    """Сборка 22.12: доля приходилась между кадрами, и на первом кадре нового плана оставалась тень прежней надписи."""
    for ln in m.text:
        p = kinetic.play(ln, lambda b: hf.frame_of(m, b) / 30, hf.total(m))
        f = hf.frame_of(m, ln.b)
        assert not p.on(f) and p.on(f - 6), ln.text
        img = np.full((192, 108, 3), 128, np.float32)
        kinetic.paint(img, [p], f)
        assert (img == 128).all(), ln.text


# где середина чехла в финальном дубле, px кадра 1080 (замер 23.12): каждые 0.2 с от начала куска
PATH = {"two": (514, 506, 513, 526, 536, 550, 555, 562, 559, 566, 584, 590), "black": (619, 621, 621, 613, 588, 584, 580, 561, 562, 565, 561, 550, 541, 538, 551, 565)}


@pytest.mark.parametrize("name", sorted(PATH))
def test_the_case_stays_under_the_logo(name):
    """Чехол в руке уплывал от логотипа на 90 px вправо: кадр едет за ним — плавно, без рывков."""
    m = hf.FILMS[name]
    c = hf.timing(m)[-1]
    d, logo = c["n"] / 30, (hf.frame_of(m, m.logo) - c["from"]) / 30
    t = np.arange(0, d, 1 / 30)
    cam = np.array([hf.camera(c["shot"], x, d) for x in t])
    x = 540 + (np.interp(t, 0.2 * np.arange(len(PATH[name])), PATH[name]) - 540) * cam[:, 0] + cam[:, 1]
    assert np.abs(x[t >= logo + 0.3] - 540).max() <= 30, name
    move = np.diff(cam[:, 1])[t[1:] > hf.GLIDE]
    assert np.abs(move).max() <= 6 and np.abs(np.diff(move)).max() <= 1.2             # px за кадр и как резко меняется


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="нет ffmpeg")
def test_quiet_intro_is_lifted_to_the_beat_and_the_beat_is_not_touched(tmp_path):
    """15.12: «Не было музыки» — тихое вступление хука поднято; удар и всё после него — как в треке."""
    from audio import music as ms, physics
    m, sr = hf.FILMS["black"], 48000
    k, n = round(m.drop * sr), round((m.drop + 6) * sr)
    x = np.random.default_rng(3).normal(0, 0.12, (n, 2))
    quiet, near = x.copy(), x.copy()
    quiet[:k] *= 0.1
    near[:k] *= 0.6
    for name, y, lo, hi in (("тихое", quiet, 8.5, 9.01), ("обычное", near, 0.0, 0.0)):
        ms._write_f32(y, tmp_path / "a.wav")
        got, up = hf.lift(m, tmp_path / "a.wav", tmp_path / "b.wav")
        z, start = physics.load(got), round(-m.shots[0].beat * m.beat * sr)
        assert lo <= up <= hi, (name, up)
        assert np.abs(z[start:start + sr] - y[k:k + sr]).max() < 1e-3
        assert physics.lufs(z[:start - sr // 5]) - physics.lufs(y[k - start:k - sr // 5]) == pytest.approx(up, abs=0.2)


@film
def test_camera_never_shows_the_edge_of_a_take(m):
    for c in hf.timing(m):
        d = c["n"] / 30
        for t in np.linspace(0, d, 9):
            s, x, y = hf.camera(c["shot"], t, d)
            assert abs(x) <= (s - 1) * 540 + 0.5 and abs(y) <= (s - 1) * 960 + 0.5, (c["shot"].src, t, s, x, y)
            assert c["shot"].three_d or s <= 1.5


# ------------------------------------------------------------------ звук и сборка
@film
def test_every_transition_has_its_own_sound_and_click_is_real(m, tmp_path):
    got = hf.cues(m, tmp_path)
    for x in hf.sweeps(m):
        t = x["at"] / 30
        assert any(c["kind"] == "whoosh" and c.get("t3d") and abs(c["t"] - t) < 0.6 for c in got), x
    own = [c for c in got if c["kind"] == "scene"]
    assert len(own) == len(m.sweeps) + sum(s.three_d for s in m.shots) and all((tmp_path / c["file"]).exists() for c in own)
    for c in (c for c in hf.timing(m) if c["shot"].shut is not None):
        t = c["from"] / 30 + hf.moment(c["shot"], c["shot"].shut)
        assert any(x["kind"] == "magnet" and x.get("live") and x.get("shut") and abs(x["t"] - t) < 0.01 for x in got)


def _clip(path, n, color="0xD8C8B0", alpha=False):
    pix = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p"] if alpha else ["-pix_fmt", "yuv420p"]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=108x192:r=30:d=6" + (",format=yuva420p" if alpha else ""),
                    "-frames:v", str(n), *pix, str(path)], check=True)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
@film
def test_film_builds_from_takes_and_library_clips(m, tmp_path):
    for k, c in enumerate(hf.timing(m)):
        s = c["shot"]
        n = hero.SHOTS[hf.scene(s)][1] if s.three_d else c["take"]
        _clip(hf.take_file(tmp_path, k, s), n)
        for g in hf.things(s):
            v = np.zeros((n, 192, 108), np.uint8)
            v[:, 90:150, 30:80] = 255
            matte.write(hf.mask_file(tmp_path, k, s, g), v)
    for x in hf.sweeps(m):
        _clip(hf.sweep_file(tmp_path, x), x["dur"], "black@0.0", True)
    out = hf.build(m, tmp_path, None, tmp_path / "film.mp4", tmp_path / "sheet.jpg", (108, 192))
    import cv2
    assert cv2.VideoCapture(str(out)).get(cv2.CAP_PROP_FRAME_COUNT) == hf.total(m) and (tmp_path / "sheet.jpg").exists()


def test_the_workflow_knows_every_film_and_cuts_the_masks():
    y = (Path(hf.ROOT) / ".github/workflows/hybrid_film.yml").read_text(encoding="utf-8")
    assert json.dumps(list(hf.FILMS)) in y                         # «all» — все ролики таблицы
    assert y.index("--fetch") < y.index("--masks") < y.index("--sfx-list") and "sam2==" in y
