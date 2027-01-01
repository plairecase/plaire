"""Середина истории в 3D (planner/story: closers): руки открывают чехол в съёмке, раскрытый чехол и щелчок — один кусок
сцены библиотеки (render3d/day_scenes), в конце — настоящая студия с логотипом.

Владелец 22.12: «Мне нужно соединять их вместе с настоящими», «И видео должны тоже идти по логике»; 19.12: «3д съемки
где открывается чехол уже в 12 видео подряд»."""
import datetime as dt
import math
import random
import shutil
import subprocess

import numpy as np
import pytest

from audio import live_click, scene_sound, sfx_plan
from audio.music import Track
from planner import block2, lines, motion, proof, script_video, story
from qc import inside, seen
from render3d import day_scenes as day
from scripts import make_videos as mv
from tests.test_story import WHOLE, ctx, real, script, studio, take

SHOT, OTHER, FPS = "sc_st_spin", "sc_st_lid", 30
HIT, N = day.HIT[SHOT], day.SHOTS[SHOT][1]
CID = f"{SHOT}_black"
SCENE = {"shot": SHOT, "file": f"{CID}_v3.mp4", "matte": f"{CID}_v3_matte.mkv", "color": "black", "frames": N, "fps": FPS,
         "kind": "scene", "ink": "#121212", "accent": HIT, "shut": HIT, "desc": "spin"}
OPENED = "cccccc" + "oo" + "i" * 20                                            # открыли и так и не закрыли


def world(shots, opens=(), scene=SCENE, **k):
    c = ctx(shots, **k)
    c.lib3d = {**c.lib3d, **({CID: scene} if scene else {})}
    c.story["opens"] = list(opens)
    return c


def track(bpm):
    return Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 4) for i in range(200)])


def build(shots, sc=None, bpm=120, **k):
    return script_video.build(world(shots, **k), sc or script(), track(bpm), motion_on=True)


def acts(p):
    return [(c, s) for c, s in zip(p.props["clips"], p.segments) if c.get("act")]


# ---------------------------------------------------------------- съёмка → 3D → съёмка
def test_hands_open_the_case_then_3d_shuts_it_then_the_studio_carries_the_logo():
    p = build([take("a", OPENED), studio()])
    names, roles = [s.name for s in p.segments], [c["role"] for c in p.props["clips"]]
    assert names == ["a.mov", f"lib3d/{CID}_v3.mp4", f"lib3d/{CID}_v3.mp4", "st.mov"]
    assert roles[1:3] == ["open_inside", "close_click"] and p.props["clips"][3]["pack"]
    assert not p.props["clips"][3].get("lib3d") and (p.props.get("endFrame") or {}).get("card")
    assert [s["text"].replace(" / ", " ") for s in p.props["screens"]] == ["Condoms, but tidy?", "Room for two.", "Now zero drama."]
    assert all(s["top"] == 300 for s in p.props["screens"][1:])                 # верх кадра в сцене пустой нарочно
    share = sum(c["durationInFrames"] for c, _ in acts(p)) / p.props["durationInFrames"]
    assert 0.35 < share < 0.6                                                   # не «полностью 3д ролик»


def test_captions_of_the_3d_scene_keep_the_height_of_the_hook(monkeypatch):
    """Хук ушёл с вещей в кадре на 270 px — надписи в 3D-сцене стоят там же, а не на 300."""
    monkeypatch.setattr(seen, "things", lambda name: 0.19 if name == "a.mov" else None)
    p = build([take("a", OPENED), studio()])
    assert acts(p) and {s["top"] for s in p.props["screens"]} == {270}


@pytest.mark.parametrize("bpm", [72, 77, 84, 92, 96, 104, 111, 120, 128, 140, 150, 160])
def test_two_pieces_are_one_continuous_shot_and_the_click_is_on_the_beat(bpm):
    p = build([take("a", "ccc" + OPENED), studio(letters="c" * 32)], bpm=bpm)
    (b, sb), (c, sc) = acts(p)
    first = [math.ceil(s.src_start * FPS - 1e-6) for s in (sb, sc)]
    assert first[1] == first[0] + b["durationInFrames"] and first[0] >= 0         # ни скачка, ни повтора кадра
    assert first[1] + c["durationInFrames"] <= N                                 # сцена не кончается раньше бита
    assert c["from"] == b["from"] + b["durationInFrames"]
    click = c["from"] / FPS + c["shut"]
    assert first[1] + round(c["shut"] * FPS) == round(HIT * FPS)                  # щелчок — на том кадре, где чехол закрылся
    half = 30.0 / bpm
    assert abs(click - round(click / half) * half) < 0.05                        # и в удар музыки
    assert [x["t"] for x in p.sfx if x["kind"] == "magnet"] == [pytest.approx(click, abs=0.01)]
    assert story.TOTAL_S[0] - 0.05 <= p.props["durationInFrames"] / FPS <= story.TOTAL_S[1] + 0.05


def test_open_case_of_the_scene_counts_as_the_proof():
    """Превью на 31 декабря: хук 2,05 с, дальше раскрытый чехол в 3D, а ворота считали только съёмку: «внутри видно
    0,75 с» — и хороший ролик получил «не публиковать»."""
    shots = [take("a", OPENED), studio()]
    by, p = {s["shot"]["id"]: s["shot"] for s in shots}, build(shots, bpm=117)
    clips, (b, c) = p.props["clips"], [x for x, _ in acts(p)]
    enter = b["from"] / FPS
    p.segments[0].src_start = round(p.segments[0].src_start - 0.75, 3)           # строка в хуке длинная — раскрывают позже
    got = proof.measure(p, by, FPS)
    for x in (b, c):
        x["act"] = False
    real = proof.measure(p, by, FPS)                                             # одна съёмка, как было
    b["act"] = c["act"] = True
    assert not real["ok"] and real["inside_s"] < 1.0 and enter < inside.WINDOW
    assert got["ok"] and got["inside_s"] == pytest.approx(real["inside_s"] + inside.WINDOW - enter, abs=0.05)
    assert got["first_s"] == real["first_s"]
    c["shut"] = enter - c["from"] / FPS + proof.SHUTTING                         # створка пошла вниз сразу — внутри не видно
    assert proof.measure(p, by, FPS)["inside_s"] == real["inside_s"]
    c["shut"] += 5.0
    p.props["stages"] = [{"from": b["from"], "durationInFrames": 60}]            # сцену закрыл другой слой — тоже
    assert proof.measure(p, by, FPS)["inside_s"] == real["inside_s"] and len(clips) == 4


def test_joint_has_no_transition_no_whoosh_and_no_camera_of_the_edit():
    p = build([take("a", OPENED), studio()])
    (b, _), (c, _) = acts(p)
    assert c["transitionIn"]["type"] == "cut" and not b.get("transitionOut")
    joint = c["from"] / FPS
    assert not [x for x in p.sfx if x["kind"] == "whoosh" and abs(x["t"] - joint) < 0.3]
    before, clips = [dict(x) for x, _ in acts(p)], p.props["clips"]
    motion.camera(clips, [{"start": (0.0, 2.0), "end": (0.0, 2.0)}] * len(clips), FPS, random.Random(1))
    assert [b, c] == before                                                      # у сцены своя камера


def test_whoosh_is_on_the_change_of_place_and_not_on_the_hidden_joint():
    """Проба 24.12: на смене «съёмка → 3D» было тихо (её место занимал звук самой сцены), а «вжух» стоял на скрытой склейке."""
    p = build([take("a", OPENED), studio()])
    clips, cues = p.props["clips"], [x for x in p.sfx]
    (b, _), (c, _) = acts(p)
    assert scene_sound.goes_on(clips, clips.index(c)) and not scene_sound.goes_on(clips, clips.index(b))
    enter, joint, leave = b["from"] / FPS, c["from"] / FPS, (c["from"] + c["durationInFrames"]) / FPS
    cues.append({"t": round(enter, 3), "kind": "scene", "force": True, "file": "scene.wav", "len": 4.8, "gain_db": -8})
    got = block2.events_only(sfx_plan.transitions(p.props, cues, FPS), 5)
    cuts = [x["t"] for x in got if x["kind"] in ("whoosh", "shutter", "flicker")]
    assert [t for t in cuts if abs(t - enter) < 0.25] and not [t for t in cuts if abs(t - joint) < 0.4]
    assert {"scene", "magnet"} <= {x["kind"] for x in got} and all(min(abs(t - x) for x in (0.0, enter, leave)) < 0.25 for t in cuts)


@pytest.mark.parametrize("bpm", [72, 84, 104, 126, 150, 188])
def test_every_change_of_place_has_its_whoosh(bpm):
    """Владелец 17.12: «больше SFX при переходах — именно вжух больше всего»."""
    p = build([take("a", OPENED), studio()], bpm=bpm)
    clips, cues = p.props["clips"], [x for x in p.sfx]
    for i, c in enumerate(clips):
        if c.get("lib3d") and not scene_sound.goes_on(clips, i):
            cues.append({"t": round(c["from"] / FPS, 3), "kind": "scene", "force": True, "file": "scene.wav", "gain_db": -8})
    got = [x["t"] for x in block2.events_only(sfx_plan.transitions(p.props, cues, FPS), 5) if x["kind"] in ("whoosh", "shutter", "flicker")]
    for i, c in enumerate(clips[1:], 1):
        if not scene_sound.goes_on(clips, i):
            assert [t for t in got if -0.25 < t - c["from"] / FPS < 0.05], (bpm, i)


def test_the_case_of_the_scene_passes_in_front_of_the_caption():
    p = build([take("a", OPENED), studio()])
    lines.assign(p.props, p.segments, p.sfx, 120.0)
    (b, sb), _ = acts(p)
    m = p.props["screens"][1]["motion"]
    assert m["exit"]["preset"] == "blur_out" and b["front"] is True
    assert len({s["top"] for s in p.props["screens"]}) == 1                      # и в сцене надпись на той же высоте
    b["mask"] = None                                                             # маски нет — надпись гаснет перед чехлом
    assert lines.behind(b, sb, p.props["screens"][1], 0, 60, FPS) is None


# ---------------------------------------------------------------- когда сцена, а когда съёмка
def test_open_case_in_3d_rests_for_days():
    shots = [take("a", WHOLE), studio()]
    assert acts(build(shots)) and acts(build(shots, opens=[story.SCENE_DAYS]))
    for opens in ([1], [story.SCENE_DAYS - 1, 9]):
        p = build(shots, opens=opens)
        assert not acts(p) and [s.name for s in real(p)][:3] == ["a.mov"] * 3      # всё действие — теми же руками
    assert not acts(build(shots, script(act3d=False))) and acts(build(shots, script(act3d=True), opens=[1]))


def test_without_the_scene_or_the_studio_the_action_stays_real():
    assert not acts(build([take("a", WHOLE), studio()], scene=None))
    assert not acts(build([take("a", WHOLE)]))                                    # 3D в середине и 3D в конце — «полностью 3д»
    assert not acts(build([take("a", WHOLE), studio()], scene={**SCENE, "color": "cognac"}))
    c = world([take("a", WHOLE), studio()])
    c.bad_shots = {f"lib3d:{CID}"}                                                # режиссёр забраковал сцену
    assert not acts(script_video.build(c, script(), track(120), motion_on=True))


def test_on_a_scene_day_the_take_that_never_shuts_comes_first():
    """Терраса: руки открыли, а как закрывают, не снято. В другие дни ей кончиться нечем — её очередь в день сцены."""
    p = build([take("a", WHOLE), take("b", OPENED), studio()])
    assert p.segments[0].name == "b.mov" and acts(p)


def test_evening_gives_the_scene_day_to_the_take_without_an_ending(monkeypatch):
    from agents import scenes
    monkeypatch.setattr(scenes, "every", lambda shots: [("a.mov", "black", "street_hands", "open"), ("b.mov", "black", "gloves", "open")])
    monkeypatch.setattr(scenes, "stage", lambda name: {"id": name[0], "place": "a place", "open": "hands open it"} if name in ("a.mov", "b.mov") else {})
    shots = [take("a", WHOLE), take("b", OPENED, world="gloves"), studio()]
    day31 = dt.date(2026, 12, 31)
    try:
        story.use({CID: SCENE})
        got = scenes.ready(shots, [], day31)
        assert {x["id"]: x["lone"] for x in got} == {"a": False, "b": True} and [x["id"] for x in scenes.fresh(got)] == ["b"]
        shown = [{"date": "2026-12-25", "first_shots": ["b#0.00-7.00"]}]                 # терраса недавно была — очередь других
        assert [x["id"] for x in scenes.fresh(scenes.ready(shots, shown, day31))] == ["a", "b"]
        story.use({})
        assert not any(x["lone"] or x["act3d"] for x in scenes.ready(shots, [], day31))
    finally:
        story.use({})


def test_evening_sees_the_same_library_as_the_morning(monkeypatch):
    """Ключ config 3d.blender.twin: вечер и утро выбирают середину из одних и тех же клипов."""
    import json
    from agents import evening
    from render3d.library_plan import daily_clips
    man = {"clips": {"sc_old_black": {"file": "old.mp4", "color": "black"}}, "twin": {CID: SCENE}}

    class Drive:
        REMOTE = "gdrive:"

        def read_json(self, path, default):
            return {"x": 1} if path.endswith("/clips_index.json") else man if path.endswith("/3d_library/manifest.json") else default

        def _run(self, *a, **k):
            return ""

    cfg = json.loads((mv.ROOT / "config.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(mv, "load_shots", lambda index, c: [])
    try:
        story.use({})
        evening.load_state(Drive(), cfg)
        assert story.LIB == daily_clips(man, True) and CID in story.LIB
        cfg["3d"]["blender"]["use_library"] = False
        evening.load_state(Drive(), cfg)
        assert not story.LIB
    finally:
        story.use({})


def test_lines_written_for_the_scene_wait_for_a_track_where_it_fits():
    short = {**SCENE, "frames": 100, "shut": 2.0, "accent": 2.0}
    c = world([take("a", WHOLE), studio()], scene=short)
    c.story["own_hands"] = True
    with pytest.raises(script_video.ScriptError, match="длина"):
        script_video.build(c, script(act3d=True), track(92), motion_on=True)
    c.story["own_hands"] = False                                                 # треки кончились — ролик всё равно выходит
    assert not acts(script_video.build(c, script(act3d=True), track(92), motion_on=True))


def test_director_turns_down_the_scene_or_the_studio_and_the_video_is_cut_from_footage():
    """Режиссёр просит другой план вместо 3D (бит 2 или 3) или вместо студии: ролик собирается сразу, а не после шести
    треков, на которых «3D-сцена не встаёт»."""
    from agents import fixes
    shots, sc = [take("a", WHOLE), studio()], script(act3d=True)
    p = build(shots, sc)
    for n, gone in ((2, f"lib3d:{CID}"), (3, f"lib3d:{CID}"), (story.BEAT_N, "st#0.00-5.00")):
        new, bad, notes = fixes.apply(sc, [{"op": "swap_shot", "beat": n}], p.cast)
        assert bad == {gone}, (n, bad, notes)
        c = world(shots)
        c.bad_shots, c.story["own_hands"] = set(bad), True
        q = script_video.build(c, new, track(120), motion_on=True)
        assert not acts(q) and [s.name for s in real(q)][:3] == ["a.mov"] * 3


def test_memory_knows_the_days_with_an_open_case_in_3d():
    days = [{"date": "2026-12-20", "scenes3d": [SHOT]}, {"date": "2026-12-22", "tr3d": ["tr_open"]},
            {"date": "2026-12-23", "scenes3d": ["sc_mo_table"], "tr3d": ["tr_doors"]}]
    assert story.memory(days, dt.date(2026, 12, 24))["opens"] == [4, 2]


# ---------------------------------------------------------------- звук
def test_closing_in_the_scene_clicks_and_its_sound_is_one_file_for_both_pieces(tmp_path):
    p = build([take("a", OPENED), studio()])
    (b, _), (c, _) = acts(p)
    found, unknown = live_click.closings(p.props, p.segments, FPS)
    assert not unknown & {1, 2}                                                  # у выдуманных дублей карты нет, у сцены — всё известно
    assert [x["t"] for x in found] == [pytest.approx(c["from"] / FPS + c["shut"], abs=0.01)]
    cues = []
    scene_sound.add(cues, p.props["clips"], p.segments, FPS, tmp_path)
    assert len(cues) == 1 and cues[0]["t"] == pytest.approx(b["from"] / FPS, abs=0.05)


def loud(shot):
    x = scene_sound.track(shot, 0.0, N / FPS)
    return lambda a, b: float(np.sqrt((x[int(a * 48000):int(b * 48000)] ** 2).mean()))


@pytest.mark.parametrize("shot", sorted(day.OPENING))
def test_every_scene_is_quiet_until_the_click_and_still_after_it(shot):
    """Удар створки — главный звук сцены: до него только то, что видно в кадре, после — тишина под надпись и музыку."""
    lev = loud(shot)
    assert lev(HIT, HIT + 0.1) > 4 * max(lev(k / 5, k / 5 + 0.1) for k in range(14))
    assert lev(N / FPS - 0.5, N / FPS) < 0.01 and scene_sound.main_hit(shot, 0.0, N / FPS) == HIT


def test_sound_of_the_scene_follows_its_motion():
    spin, sun, lid = loud("sc_st_spin"), loud("sc_st_sun"), loud("sc_st_lid")
    assert spin(0.1, 0.4) > 2 * spin(1.0, 1.3) > 4 * spin(2.2, 2.3)                         # волчок тормозит — шорох гаснет
    assert sun(0.0, 0.1) < sun(1.0, 1.6) and lid(2.55, 2.75) < lid(2.95, 3.05)              # крышка падает — свистит у самого магнита
    assert loud("sc_st_float")(HIT + day.LANDS, HIT + day.LANDS + 0.05) > 8 * loud("sc_st_float")(1.0, 2.0)      # лёг — и захлопнулся


# ---------------------------------------------------------------- вечер: сценарист знает, что под строками будет 3D
def test_evening_offers_the_scene_and_the_morning_gets_the_same(monkeypatch):
    from agents import bank, scenes, writer
    monkeypatch.setattr(scenes, "every", lambda shots: [("a.mov", "black", "street_hands", "open")])
    monkeypatch.setattr(scenes, "stage", lambda name: {"id": "knee", "place": "a street bench", "open": "hands open it",
                                                       "inside": "real inside", "shut": "real shut"} if name == "a.mov" else {})
    shots = [take("a", WHOLE), studio()]
    try:
        story.use({CID: SCENE})
        x, = scenes.ready(shots, [], dt.date(2026, 12, 31))
        assert x["act3d"] and x["see"][0] == "hands open it" and x["see"][1:] == [day.SEE[SHOT]["inside"], day.SEE[SHOT]["shut"]]
        assert "3D" in x["see"][1] and not any(ch.isdigit() for s in x["see"] for ch in s.replace("3D", ""))
        yesterday = [{"date": "2026-12-30", "scenes3d": [SHOT]}]
        y, = scenes.ready(shots, yesterday, dt.date(2026, 12, 31))
        assert not y["act3d"] and y["see"][1:] == ["real inside", "real shut"]
        sc = {**script(), "take": ["a.mov"]}
        assert scenes.fits({**sc, "act3d": True}, shots) is None and scenes.fits({**sc, "act3d": False}, shots) is None
        story.use({})                                                             # сцены в библиотеке нет — под неё не пишем
        z, = scenes.ready(shots, [], dt.date(2026, 12, 31))
        assert not z["act3d"] and scenes.fits({**sc, "act3d": True}, shots)
    finally:
        story.use({})
    cfg = mv.json.loads((mv.ROOT / "config.json").read_text(encoding="utf-8"))
    c = writer.expand({"scene": "knee", "format": "punchline", "hook": "Condoms, but tidy?", "inside": "Room for two.", "click": "Now zero drama.",
                       "captions": {"tiktok": "x", "instagram": "x", "pinned_comment": "x"}}, cfg, [x])
    assert c["act3d"] == SHOT and writer.to_script(c, cfg, dt.date(2026, 12, 31), 0)["act3d"] == SHOT
    e = bank.items()[0]
    assert bank.raw(e, cfg, "black", "street_hands", x)["act3d"] == SHOT and bank.raw(e, cfg, "black", "street_hands", y)["act3d"] is False
    assert "act3d" not in bank.raw(e, cfg, "black", "street_hands", None)


def test_two_scenes_take_turns_and_the_morning_shows_the_one_the_lines_were_written_for(monkeypatch):
    """Сцены чередуются: вечером берём ту, что была давно; строка под волчок не попадёт на шаги."""
    from agents import scenes
    monkeypatch.setattr(scenes, "every", lambda shots: [("a.mov", "black", "street_hands", "open")])
    monkeypatch.setattr(scenes, "stage", lambda name: {"id": "knee", "place": "a bench", "open": "hands open it"} if name == "a.mov" else {})
    walk = {**SCENE, "file": f"{OTHER}_black_v3.mp4", "shot": OTHER}
    shots, both = [take("a", WHOLE), studio()], {CID: SCENE, f"{OTHER}_black": walk}
    try:
        story.use(both)
        for last, want in ((SHOT, OTHER), (OTHER, SHOT)):
            old = [{"date": "2026-12-20", "scenes3d": [last]}]
            x, = scenes.ready(shots, old, dt.date(2026, 12, 31))
            assert x["act3d"] == want and x["see"][1:] == [day.SEE[want]["inside"], day.SEE[want]["shut"]]
        for name in (SHOT, OTHER):
            c = world(shots)
            c.lib3d.update(both)
            c.recent_scenes = {name: 1}                                          # монтаж сам взял бы другую — но строки написаны под эту
            p = script_video.build(c, script(act3d=name), track(120), motion_on=True)
            assert [x["lib3d"] for x, _ in acts(p)] == [f"{name}_black"] * 2
            c.bad_shots = {f"lib3d:{name}_black"}                                # её забраковали — съёмка, а не чужая сцена
            assert not acts(script_video.build(c, script(act3d=name), track(120), motion_on=True))
    finally:
        story.use({})


def test_the_judge_knows_the_way_is_on_purpose():
    p = build([take("a", OPENED), studio()])
    note = " ".join(mv.shot_notes(p))
    assert "real → 3D → real on purpose" in note and "one continuous take" not in note and "like a top" in note
    own = {"sc_st_spin": "like a top", "sc_st_float": "hangs open in the air", "sc_st_sun": "clock hand", "sc_st_lid": "laptop"}
    assert set(own) == day.OPENING
    for shot in day.OPENING:                                                     # про крышку не говорим «волчок»
        note = story.act_note(shot)
        assert day.SHOWN[shot] in note and "{" not in note and len(note) < 1700
        assert [s for s, w in own.items() if w in note] == [shot]
    note = " ".join(mv.shot_notes(build([take("a", WHOLE), studio()], opens=[1])))
    assert "one continuous take" in note and "real → 3D" not in note


# ---------------------------------------------------------------- настоящая нарезка: стык и маска по кадрам
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нет ffmpeg")
def test_real_cut_keeps_every_frame_and_the_mask_lies_on_the_same_ones(tmp_path):
    from planner import media
    from render import front
    from render3d import matte as mask3d
    n1, n2, first = 21, 24, 9
    count = np.zeros((60, 192, 108), np.uint8)
    for f in range(60):                                                          # номер кадра — светлыми полосами
        for k in range(6):
            count[f, 30 * k + 6:30 * k + 36] = 230 if f >> k & 1 else 20
    src = tmp_path / "lib3d" / "n.mp4"
    src.parent.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "108x192", "-r", "30", "-i", "-",
                    "-vf", "scale=1080:1920:flags=neighbor", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", str(src)],
                   input=count.tobytes(), check=True)
    mask3d.write(tmp_path / "m.mkv", count)

    def numbers(path, pix="gray", dec=()):
        raw = subprocess.run(["ffmpeg", "-v", "error", *dec, "-i", str(path), "-vf", ("alphaextract," if dec else "") + "scale=108:192:flags=area",
                              "-f", "rawvideo", "-pix_fmt", pix, "-"], capture_output=True, check=True).stdout
        return [sum(int(x[30 * k + 21, 54] > 125) << k for k in range(6)) for x in np.frombuffer(raw, np.uint8).reshape(-1, 192, 108)]
    got = []
    for a, n in ((first, n1), (first + n1, n2)):
        start = round((a - 0.3) / 30, 4)                                         # как в script_video.act3d
        clip = media.cut(src, start, round((n + 0.1) / 30, 4), tmp_path / f"c{a}.mp4", 30, 20, False, [0, 0, 1, 1])
        got.append(numbers(clip)[:n])
        out = tmp_path / f"m{a}.webm"
        front.make3d(clip, out, tmp_path / "m.mkv", media.first_frame(start, 30), 30)
        assert numbers(out, dec=("-c:v", "libvpx-vp9"))[:n] == got[-1]             # маска — тех же кадров
    assert got[0] + got[1] == list(range(first, first + n1 + n2))
