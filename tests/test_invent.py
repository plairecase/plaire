"""Новые 3D-сцены придумывает система, а в ролики они попадают только после «да» владельца (25.12). Без MuJoCo, Blender и ffmpeg."""
import json
import re

import numpy as np
import pytest

from audio import scene_sound
from planner import hybrid
from render3d import day_scenes as day, hero_scenes as hero, ideas, invent, library_plan as lp, scene_rules as rules
from tests.test_no_rocking import SWAY

PURE = ("pair", "dock", "grow", "lift", "shuffle", "reel", "leap", "reveal", "vortex")                    # движение без физики: проверяются и там, где MuJoCo нет
KEPT = sorted(p.stem for p in invent.HOME.glob("sc_st_*.json"))
NEVER = re.compile(r"вод[аыуе]\b|волн|мор[яе]|шар|двер|домик|дерев|цифр|упаков|презерват|water|ball|door", re.I)


def good(idea: str, tries: int = 40) -> tuple[int, dict]:
    """Первый бросок, который прошёл все правила."""
    for seed in range(tries):
        try:
            got = ideas.IDEAS[idea][0](np.random.default_rng(seed))
        except ideas.Miss:
            continue
        if not invent.judge(got):
            return seed, got
    raise AssertionError(f"{idea}: ни одного годного броска")


@pytest.fixture
def clean(monkeypatch, tmp_path):
    """Своя память и своя папка принятых сцен; после теста о пробной сцене никто не помнит."""
    monkeypatch.setattr(invent, "HOME", tmp_path / "invented")
    monkeypatch.setattr(invent, "LOG", tmp_path / "invented" / "log.json")
    monkeypatch.setitem(ideas.IDEAS, "trial", ideas.IDEAS["dock"])                            # проба только для тестов: её никто никогда не примет
    tables = [day.SHOTS, day.HIT, day.SCENES, day.FSTOP, day.TONE, day.PAL, day.LIGHT, day.PATHS, day.TAPES, day.BUILD, day.MOVES, day.CAMERA,
              hero.BUILD, hero.MOVES, hero.CAMERA, hero.FSTOP, hero.TONE, hero.HIT]
    was = [dict(t) for t in tables]
    alone = set(day.ALONE)
    yield tmp_path
    for t, w in zip(tables, was):
        t.clear()
        t.update(w)
    day.ALONE.clear()
    day.ALONE.update(alone)


# ---------------------------------------------------------------- замыслы
def test_ideas_are_only_about_the_case_in_the_studio():
    """Ни декораций, ни воды, ни шаров, ни дверей, ни упаковок в воздухе; чехол не качается и не шагает."""
    assert len(ideas.IDEAS) >= 15 and set(ideas.IDEAS) == set(ideas.MADE)
    for word, (make, what) in ideas.IDEAS.items():
        assert re.fullmatch(r"[a-z]+(_[a-z]+)?", word) and callable(make) and re.search(r"чех[ол]|стопк|ряд", what)
        assert not NEVER.search(what) and not SWAY.search(what), what
        assert f"sc_st_{word}" not in set(day.SHOTS) - set(KEPT)                             # не повторяет то, что уже есть


@pytest.mark.parametrize("idea", PURE)
def test_idea_gives_a_packshot_that_passes_every_rule(idea):
    seed, got = good(idea)
    assert got["pos"].shape == got["quat"].shape[:2] + (3,) == (day.SHORT + 2, got["pos"].shape[1], 3)
    assert got["hits"][:, 1].max() == 1.0 and 0.5 <= got["hit"] <= 1.32
    assert np.abs(got["hits"][:, 0] - got["hit"]).min() < 0.01 and np.isfinite(invent.score(got))
    again = ideas.IDEAS[idea][0](np.random.default_rng(seed))
    assert (again["pos"] == got["pos"]).all() and again["path"] == got["path"]               # то же число — та же сцена


def test_rules_catch_what_the_owner_would_reject():
    _, got = good("dock")
    at, q, eye = invent.seen(got)
    say = lambda at=at, q=q, eye=eye, **k: " ".join(rules.packshot(at, q, eye, 3, k.get("hit", got["hit"]), k.get("hits", got["hits"])) + rules.lively(at, q, eye, k.get("hit", got["hit"])))  # noqa: E731
    assert say() == ""
    assert "качается" in say(q=np.array([[ideas.mul(ideas.axis((0, 1, 0), 6 * np.sin(f / 5)), x) for x in row] for f, row in enumerate(q)]))
    assert "под бумагу" in say(at=at - (0, 0, 1.0)) and "залезает под логотип" in say(at=at + (0, 9, 0)) and "обрезан" in say(at=at + (4, 0, 0))
    assert "ещё движется" in say(at=at + np.linspace(0, 12, len(at))[:, None, None] * (1, 0, 0) - (12, 0, 0))
    whirl = np.array([[ideas.mul(ideas.axis((0, 0, 1), 22.0 * max(15 - f, 0)), x) for x in row] for f, row in enumerate(q)])
    assert "закручивает смазом" in say(q=whirl) and rules.whirl(at, q, eye) < 8               # вертится быстро — на коже круги, как отпечаток пальца
    assert rules.whirl(at + np.linspace(90, 0, len(at))[:, None, None] * (0, 1, 0), whirl, eye) < 8                                   # за кадром — можно
    turned = np.array([[ideas.mul(ideas.axis((1, 0, 0), 180), x) for x in row] for row in q])
    assert "логотип не к зрителю" in say(q=turned)
    assert "сквозь" in say(at=np.where(np.arange(4)[None, :, None] == 0, at[:, 1:2] + (1, 0, 0), at))
    assert "пустой" in say(at=at + np.where(np.arange(len(at)) < 5, 40, 0)[:, None, None] * (1, 0, 0))
    still = np.broadcast_to(at[-1], at.shape)
    assert "стоит на месте" in say(at=still, q=np.broadcast_to(q[-1], q.shape)) and "не хватит времени" in say(hit=1.6)


def test_a_case_out_of_frame_does_not_count():
    """Ждёт сбоку или улетел насовсем: ни обрезан, ни «под логотипом», ни столкновений за кадром."""
    _, got = good("lift")
    at, q, eye = invent.seen(got)
    assert (np.abs(at[-1, 1:]).max(-1) >= rules.AWAY).all() and invent.judge(got) == []
    both = np.stack([np.array([[90.0, 0, 0.5]]), np.array([[90.0, 0, 0.5]])], 1)
    assert not rules.overlap(both, np.tile(ideas.FLAT, (1, 2, 1)), 0, 1)


# ---------------------------------------------------------------- проба живёт отдельно от роликов
def test_a_trial_scene_can_be_rendered_but_never_reaches_a_video(clean):
    seed, got = good("trial")
    home = invent.write("trial", seed, 1, clean / "new")
    r = json.loads(home.with_suffix(".json").read_text(encoding="utf-8"))
    assert r["shot"] == "sc_st_trial" and r["seed"] == seed and set(r["paper"]) == {"cognac", "black"} and r["light"]["sun"][0] > -90          # солнце справа
    assert "sc_st_trial" not in day.SHOTS and "sc_st_trial" not in lp.in_use()
    shot = invent.learn(home)["shot"]
    assert day.SHOTS[shot][1:] == (day.SHORT, "scene") and shot not in day.OPENING and lp.module_of(shot) is day
    at, q, eye = invent.seen(got)
    for f in (0, 20, 75):
        m = day.recorded(shot, f / 30, 3)
        assert np.allclose(m["at"], at[f, 3], atol=0.01) and np.allclose(np.abs(m["q"] @ q[f, 3]), 1, atol=1e-5)
        assert np.allclose(np.array(day.CAMERA[shot](f / 30)), np.array(eye[f]), atol=0.05)
    assert not (invent.HOME / "sc_st_trial.json").exists()                                   # пока владелец не сказал «да», в роликах её нет


def test_yes_puts_the_scene_into_the_library_and_no_forbids_the_idea_for_good(clean):
    seed, _ = good("pair")
    home = invent.write("pair", seed, 0, clean / "new")
    first = invent.unseen()
    assert first == list(ideas.IDEAS)
    invent.remember("pair", invent.WAIT)
    assert "pair" not in invent.unseen()                                                     # показали — второй раз не предлагаем
    assert invent.keep(home) == "sc_st_pair" and invent.memory()["pair"]["state"] == invent.YES
    kept = json.loads((invent.HOME / "sc_st_pair.json").read_text(encoding="utf-8"))
    day.learn(kept, str(invent.HOME / "sc_st_pair"))
    assert "sc_st_pair" in lp.in_use() and "sc_st_pair" in lp.all_shots() and len(lp.script_hash("sc_st_pair")) == 10
    e = {"file": "a.mp4", "kind": "scene", "shot": "sc_st_pair", "color": "black", "frames": 75, "fps": 30, "end_at": 0.8, "accent": kept["hit"]}
    assert hybrid.scene_pick({"sc_st_pair_black": e}, "black", 1.8, "", "x")                 # такая же упаковка, как остальные
    invent.drop("sc_st_pair", "не нравится")
    assert not list(invent.HOME.glob("sc_st_pair.*")) and "pair" not in invent.unseen()
    invent.drop("dock", state=invent.WEAK)
    assert invent.unseen()[-1] == "dock"                                                     # свою слабую пробу система ещё переделает


def test_system_does_not_pile_up_questions(clean, monkeypatch):
    monkeypatch.setattr(invent, "search", lambda idea, start: (start, {"tries": 1, "good": 1, "score": 1.0, "why": {}}))
    monkeypatch.setattr(invent, "write", lambda idea, seed, look, out: None)
    assert invent.make(clean / "new", 2, log=lambda *_: None) == list(ideas.IDEAS)[:2]
    line = list(ideas.IDEAS)
    for idea, more in zip(line, (line[1:3], line[2:3], [])):                                  # ждёт один — ещё две, ждут два — ещё одна
        invent.remember(idea, invent.WAIT)
        assert invent.make(clean / "new", 2, log=lambda *_: None) == more
    assert invent.make(clean / "new", only="lens", log=lambda *_: None) == ["lens"]          # руками — любой


def test_owner_sees_the_scene_with_the_end_of_a_video_over_it(tmp_path):
    """Логотип, кнопка и сайт — там же, где в ролике, над чехлом; появляются после удара."""
    Image = pytest.importorskip("PIL.Image")
    Image.new("RGBA", (988, 243), (255, 255, 255, 255)).save(tmp_path / "logo.png")
    layers = invent.card(tmp_path, (540, 960), tmp_path / "logo.png")
    assert [after for _, after in layers] == [0.13, 0.25, 0.40]
    a = [np.asarray(Image.open(p)) for p, _ in layers]
    assert all(x.shape == (960, 540, 4) for x in a)
    rows = [np.flatnonzero(x[:, :, 3].max(1) > 40) * 2 for x in a]
    assert rows[0][0] >= 298 and rows[0][-1] < rows[1][0] and rows[1][-1] < rows[2][0] and rows[2][-1] <= rules.CAPTION
    for x in a:
        cols = np.flatnonzero(x[:, :, 3].max(0) > 40)
        assert abs((cols[0] + cols[-1]) / 2 - 270) < 3                                       # по середине кадра
    assert a[1][int(1.02 * rows[1][0] / 2) + 4, 270 - 40, :3].max() < 40                     # кнопка тёмная, буквы на ней белые
    assert invent.moments(0.56)[0] == 1 and invent.moments(0.56)[-1] == day.SHORT - 3


def test_look_changes_from_scene_to_scene():
    _, got = good("pair")
    looks = [invent.recipe("pair", 0, got, k) for k in range(5)]
    assert len({tuple(r["light"]["sun"]) for r in looks}) == 5 and len({tuple(r["paper"].values()) for r in looks}) == 5
    for r in looks:
        az, el = r["light"]["sun"]
        assert 50 <= abs(az + 90) <= 85 and 28 <= el <= 60                                   # сбоку и невысоко: рельеф кожи и длинная тень
        assert not NEVER.search(" ".join(r["say"])) and not SWAY.search(" ".join(r["say"]))


def test_weekly_workflow_only_shows_and_never_decides():
    """Раз в неделю, бесплатно, в своей очереди; принять сцену сам workflow не может."""
    flows = invent.ROOT / ".github" / "workflows"
    text, lib = ((flows / n).read_text(encoding="utf-8") for n in ("new_scenes.yml", "blender_library.yml"))
    code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
    assert re.findall(r'cron: "([^"]+)"', code) == ["23 5 * * 3"] and "workflow_dispatch:" in code
    assert "ANTHROPIC" not in code and "group: new-3d-scenes" in code and "group: new-3d-scenes" not in lib
    assert not re.search(r"invent (keep|mark|drop)", code) and "git push" not in code and "REP_DIR: 3d_new" in code
    for word in ("BPY_VERSION", "MUJOCO_VERSION"):
        mine, other = (re.search(rf'{word}: "([\d.]+)"', x) for x in (code, lib))
        assert mine and (other is None or mine[1] == other[1])                               # Blender — тот же, что рисует библиотеку
    for word in re.findall(r"(numpy|opencv-python-headless)==([\d.]+)", code):
        assert "==".join(word) in (invent.ROOT / "requirements.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------- звук и принятые сцены
def test_trial_scene_sounds_from_its_own_movement(clean):
    seed, got = good("trial")
    shot = invent.learn(invent.write("trial", seed, 0, clean / "new"))["shot"]
    x = scene_sound.track(shot, 0.0, 2.5)
    loud = lambda a, b: float(np.sqrt((x[int(a * 48000):int(b * 48000)] ** 2).mean()))        # noqa: E731
    assert loud(got["hit"], got["hit"] + 0.06) > 4 * loud(got["hit"] - 0.2, got["hit"] - 0.1) > 0      # удар громче шороха, но шорох есть
    assert loud(2.0, 2.4) < 0.05 * loud(got["hit"], got["hit"] + 0.06) and scene_sound._invented(shot) == -4.0
    assert scene_sound.main_hit(shot, 0.0, 2.5) == pytest.approx(got["hit"], abs=0.002) and scene_sound._invented("sc_st_toss") is None


def test_every_kept_scene_has_the_owners_yes():
    log = json.loads((day.INVENTED / "log.json").read_text(encoding="utf-8")) if (day.INVENTED / "log.json").exists() else {}
    assert {s.removeprefix("sc_st_") for s in KEPT} == {i for i, v in log.items() if v["state"] == invent.YES}
    assert set(log) <= set(ideas.IDEAS) and {v["state"] for v in log.values()} <= {invent.WAIT, invent.YES, invent.NO, invent.WEAK}
    assert all((day.INVENTED / f"{s}.npz").exists() and s in day.SHOTS for s in KEPT)


def test_path_of_the_camera_is_smooth_and_goes_through_its_points():
    path = [(0.0, 50.0, -100.0, 40.0, (0.0, 0.0, 3.0)), (0.8, 44.0, -95.0, 44.0, (0.0, 1.0, 2.0)), (2.5, 40.0, -90.0, 50.0, (0.0, 0.0, 0.5))]
    for t, d, az, el, aim in path:
        assert np.allclose(np.array(day.along(path, t)), np.array(day.orbit(np.array(aim), d, az, el)))
    v = np.diff([day.along(path, t)[0] for t in np.arange(-0.03, 2.56, 1 / 30)], axis=0)
    assert np.linalg.norm(np.diff(v, axis=0), axis=1).max() < 0.05                           # без рывка и на краях
    two = [path[0], path[2]]
    assert np.allclose(np.linalg.norm(np.array(day.along(two, 1.25)[0]) - (0, 0, 1.75)), 45.0)
