"""Одна история на ролик (planner/story): действие по порядку времени, один дубль, в конце закрытый чехол с логотипом.

Владелец 22.12: «у тебя сейчас все в кучу. Надо придумать логическую цепочку видео… И видео должны тоже идти по логике».
"""
import json
import random
from pathlib import Path

import pytest

from audio import sfx_plan
from audio.music import Track
from planner import block2, hybrid, motion, script_video, story
from planner.templates import Ctx
from qc import inside, seen
from scripts import make_videos as mv

BPM = 120
TRACK = Track("x", "x", 60.0, 0.0, [round(i * 60 / BPM, 3) for i in range(120)])
LIB = {f"sc_mo_{n}_black": {"shot": f"sc_mo_{n}", "file": f"sc_mo_{n}_black_v3.mp4", "color": "black", "frames": 75,
                            "fps": 30, "kind": "scene", "ink": ink, "accent": 0.6, "desc": "a closed black case"}
       for n, ink in (("land", "#121212"), ("stack", "#F5F4F0"))}


def take(fid, letters, color="black", box=(0.42, 0.72), start=0.0, **vision):
    """Дубль: по букве на кадр карты (4 к/с) — c закрыт, o открывают/закрывают, i внутри видно, n чехла нет."""
    n = len(letters)
    vis = {"world": "street_hands", "color": color, "action": "open", "hands": "bare", "start_state": "closed", "end_state": "closed",
           "shows_inside": "i" in letters, "hero_score": 6, "case_bbox": [0.3, box[0], 0.4, box[1] - box[0]], "setting": "street",
           "both_colors_in_frame": False, "case_visible_ratio": 1.0, "focus_ok": True, **vision}
    e = {"v": inside.VERSION, "fps": 4, "a": start, "full": [float(x == "i") for x in letters], "crop": [None] * n,
         "flow": [8.0] * n, "st": letters}
    return {"file": {"id": fid, "name": f"{fid}.mov", "probe": {"hdr": False, "has_audio": True}},
            "shot": {"id": f"{fid}#{start:.2f}-{start + n / 4:.2f}", "start": start, "end": start + n / 4, "dur": n / 4,
                     "metrics": {"text_luma": 0.4}, "vision": vis, "inside": e}}


# 1.5 с закрыт, открывают, 4 с внутри видно, закрывают (8.0 с), ещё 3 с закрыт
WHOLE = "cccccc" + "oo" + "i" * 20 + "oooo" + "c" * 12


def studio(fid="st", letters="c" * 20, **k):
    st = "open" if "i" in letters else "closed"
    return take(fid, letters, world="studio_paper", hands="none", setting="studio", start_state=st, end_state=st, action="rotate", **k)


def script(mid="Room for two.", end="Now zero drama.", hook="Condoms, but tidy?", **k):
    return {"id": "s1", "type": "premium_product", "purpose": "organic", "world": "street_hands", "color": "black",
            "hook": {"text": [hook], "mechanic": "question"},
            "beats": [{"n": 1, "beats": [1, 5], "role": "problem_hook", "shot_need": {"need": "in_hand"}, "on_screen": hook},
                      {"n": 2, "beats": [6, 10], "role": "open_inside", "shot_need": {"need": "open_inside"}, "on_screen": mid},
                      {"n": 3, "beats": [11, 16], "role": "close_click", "shot_need": {"need": "close_click"}, "on_screen": end}],
            "audio": {"mode": "music"}, "captions": {"tiktok": "x"},
            "visual_pack": {"layout": "L1", "text_anim": "reveal", "transition_3d": None, "pace": "medium"}, **k}


def ctx(shots, past=(), card=True):
    c = Ctx(shots, [], random.Random(1), 30, 6)
    c.gates, c.lib3d, c.hybrid_on = {"relaxed": False}, LIB, True
    c.end_card = {"site": "plaire.eu", "logo": None, "aspect": None} if card else None
    c.block2 = {"texts_max": 3, "text_min_s": 1.5, "sfx_max": 5}
    c.story = {"real_every": 3, "tr3d": list(past), "hooks": [], "chains": []}
    return c


def build(shots, sc=None, **k):
    return script_video.build(ctx(shots, **k), sc or script(), TRACK, motion_on=True)


def real(p):
    return [s for s in p.segments if not s.name.startswith("lib3d/")]


# ---------------------------------------------------------------- порядок действия
def test_one_take_in_time_order_then_the_packshot():
    p = build([take("a", WHOLE), take("b", WHOLE, world="gloves"), studio()])
    segs = real(p)
    assert len({s.file_id for s in segs}) == 1 and len(segs) == 3              # один дубль, а не три места
    ends = [s.src_start + s.src_dur for s in segs]
    assert all(b.src_start >= a - story.LAP_S - 1e-6 for a, b in zip(ends, segs[1:]))        # время назад не идёт
    shut = 8.0                                                                # o → c в карте
    assert segs[2].src_start < shut < ends[2]
    roles = [c["role"] for c in p.props["clips"]]
    assert roles[1:3] == ["open_inside", "close_click"] and p.props["clips"][3]["pack"]
    assert p.segments[3].name.startswith("lib3d/sc_mo_")


def test_pieces_of_one_take_join_frame_to_frame():
    """Превью на 30.12: перед склейкой кадр стоял, а створка возвращалась на два кадра — место на ленте оказалось на кадр
    длиннее куска, а подбор терпел нахлёст до 0,1 с."""
    from planner import media
    for bpm in (80.05, 92, 100, 104.3, 117.6, 120, 128, 133.3):
        tr = Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 4) for i in range(160)])
        p = script_video.build(ctx([take("a", WHOLE)]), script(), tr, motion_on=True)
        clips = p.props["clips"]
        for c, sg in zip(clips, p.segments):
            assert round(sg.src_dur * 30) >= c["durationInFrames"], (bpm, c["role"])        # ffmpeg округляет -t до кадра
        for k, c in enumerate(clips[1:], 1):
            if c.get("same") and not (c.get("transitionIn") or {}).get("jump"):
                first = [media.first_frame(p.segments[i].src_start, 30) for i in (k - 1, k)]
                assert first[0] + clips[k - 1]["durationInFrames"] == first[1], (bpm, k)


def test_remembered_cuts_do_not_change_the_chain(monkeypatch):
    """26.12: подбор помнит, где в дубле видно, что внутри, и не спрашивает об этом для каждой пары «хук — закрытие». Цепочка
    с памятью и без неё — одна: и когда всё действие в одном дубле, и когда «внутри» и закрытие берут из других."""
    short, shut = "c" * 5 + "oo" + "i" * 6, "i" * 5 + "oo" + "c" * 9
    sets = {"один дубль": [take("a", WHOLE), take("b", WHOLE, start=2.0), studio(), studio("st2", "i" * 16)],
            "из разных": [take("h", short), take("k", "e" * 9 + "i" * 11, box=(0.45, 0.7)), take("m", "i" * 4 + "e" * 9 + "i" * 9), take("e", shut)]}
    whole, got, mids = story._middle, {}, set()
    for f in (whole, lambda *x: whole(*x[:-1])):
        monkeypatch.setattr(story, "_middle", f)
        for name, shots in sets.items():
            for bpm in (104, 128):
                c = story.cast(script(mid="Two."), shots, ctx(shots), 60 / bpm, bpm)
                got.setdefault((name, bpm), []).append(
                    (c["ok"], c.get("score"), [(x["shot"]["shot"]["id"], x["src_start"], x["dur"]) for x in c["chosen"]]))
                mids |= {(name, x["join"]) for x in c["chosen"][1:2]}
    assert all(a == b for a, b in got.values())
    assert ("один дубль", "take") in mids and ("из разных", "cut") in mids                  # оба пути пройдены


@pytest.mark.parametrize("mid,only", [("In my bag.", {"a", "b"}), ("A condom case.", {"a", "b", "so"})])
def test_a_line_that_names_a_thing_stands_over_that_thing(monkeypatch, mid, only):
    """Проба на 7 января: «A condom case in my bag.» стояла над студией — сумка была только в хуке и в конце."""
    about = {"so": "a light studio table", "sc": "a light studio table"}
    monkeypatch.setattr(seen, "about", lambda name: about.get(name.split(".")[0], "a white table with a black handbag"))
    short, closing = "cccc" + "oo" + "i" * 8, "i" * 20 + "oooo" + "c" * 12
    shots = [take("a", short), take("b", closing), studio("so", "i" * 20), studio("sc")]
    got = story.cast(script(mid=mid), shots, ctx(shots), 0.5, 120)
    assert got["ok"] and got["chosen"][1]["shot"]["file"]["id"] in only
    sc = script(mid=mid)
    b2, so = sc["beats"][1], shots[2]
    assert story._true(b2, so, so["shot"]["start"], 2.0) == ("so" in only)


def test_a_thing_is_looked_for_under_its_own_line(monkeypatch):
    from qc import claims
    p = build([take("a", WHOLE), studio()], script(mid="In my bag."))
    by = {"a": take("a", WHOLE)["shot"]}
    by = {v["id"]: v for v in by.values()}
    monkeypatch.setattr(seen, "about", lambda name: "a table with a handbag")
    assert not any("сумку" in x for x in claims.check(p, by, 30))
    p.segments[1].name = "studio.mov"                                                       # под строкой — другая съёмка
    monkeypatch.setattr(seen, "about", lambda name: "a studio table" if name == "studio.mov" else "a table with a handbag")
    assert [x for x in claims.check(p, by, 30) if "сумку" in x and "под ней" in x]


def test_hook_stays_where_it_was_when_the_take_starts_too_late_for_a_clean_join():
    p = build([take("a", WHOLE)])
    segs = real(p)
    late = [{"shot": take("a", WHOLE), "beat": b, "src_start": x, "dur": d, "join": "take"}
            for b, x, d in zip(script()["beats"], (0.02, 2.44, 4.88), (2.5, 2.5, 3.0))]
    story._flow(late, False)
    assert [c["src_start"] for c in late] == [0.02, 2.44, 4.88]                # раньше нуля съёмки нет — остаётся нахлёст
    assert segs[0].src_start >= 0


def test_texts_stay_word_for_word_and_answer_and_payoff_keep_their_places():
    p = build([take("a", WHOLE)])
    assert [s["text"].replace(" / ", " ") for s in p.props["screens"]] == ["Condoms, but tidy?", "Room for two.", "Now zero drama."]
    # «Room for two.» — про внутри: если сценарист поставил её последней, она всё равно ложится на открытый чехол
    p2 = build([take("a", WHOLE)], script(mid="Now zero drama.", end="Room for two."))
    by = {s["role"]: s["text"] for s in p2.props["screens"]}
    assert by["open_inside"] == "Room for two." and by["close_click"] == "Now zero drama."


def test_click_is_on_the_beat_and_the_payoff_comes_with_it():
    p = build([take("a", WHOLE)])
    cl, sc = p.props["clips"][2], p.props["screens"][2]
    click = cl["from"] / 30 + 8.0 - p.segments[2].src_start
    assert abs(click / 0.25 - round(click / 0.25)) < 0.15                     # доля или полудоля (120 BPM)
    assert cl["from"] <= sc["from"] and sc["from"] / 30 <= click - 0.2        # к щелчку развязка уже проявилась
    assert any(x["kind"] == "magnet" and abs(x["t"] - click) < 0.06 for x in p.sfx)


@pytest.mark.parametrize("bpm", [92, 100, 120, 140])
def test_case_on_its_way_into_the_bag_is_shown_to_the_end(monkeypatch, bpm):
    """25.12: на террасе чехол закрывают и кладут в сумку, а склейка приходилась на полпути — он ещё в воздухе."""
    bag = WHOLE[:32] + "c" * 6 + "n" * 4                                       # щелчок на 8,0 с, в сумке — с 9,5
    monkeypatch.setattr(seen, "away", lambda name, t: 9.5)
    tr = Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 4) for i in range(160)])
    p = script_video.build(ctx([take("a", bag)]), script(), tr, motion_on=True)
    assert 9.45 <= p.segments[2].src_start + p.props["clips"][2]["durationInFrames"] / 30 <= 10.5


def test_seen_away_is_the_end_of_the_same_action():
    ends = {n: seen.away(n, t["shut"][0]) for n, t in seen.takes().items() if t.get("shut")}
    assert ends["-6741131299191009673.MP4"] == 13.65 and ends["IMG_2007.MOV"] == 10.6                  # кладут в сумку
    assert ends["IMG_8801.MOV"] is None and ends["IMG_1945.mov"] is None                                # остаётся в руках
    # 31.12: в машине чехол после щелчка поворачивают логотипом к камере — склейка была раньше, чем логотип виден
    assert ends["IMG_2150.MOV"] == 4.4


def test_length_is_whole_bars_inside_the_limits():
    for bpm in (92, 100, 120, 140):
        tr = Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 4) for i in range(160)])
        p = script_video.build(ctx([take("a", WHOLE)]), script(), tr, motion_on=True)
        s = p.props["durationInFrames"] / 30
        bar = 4 * 60 / bpm
        assert story.TOTAL_S[0] - 0.05 <= s <= story.TOTAL_S[1] + 0.05 and abs(s / bar - round(s / bar)) < 0.03


def test_open_case_never_follows_a_closed_one():
    """Внутри показывает студия — чехол и там уже открыт; закрытый план вместо «внутри» не берётся."""
    short = "cccc" + "oo" + "i" * 9                                           # открывают, но не закрывают
    closing = "i" * 6 + "oo" + "c" * 10
    p = build([take("a", short), take("b", closing), studio("so", "i" * 20), studio("sc")])
    names = [s.name for s in real(p)]
    assert names[0] == "a.mov" and names[-1] == "b.mov"
    st = {s.name: s for s in real(p)}
    assert "sc.mov" not in st


def test_no_take_that_closes_falls_back_to_the_old_way():
    sh = [take("a", "cccc" + "oo" + "i" * 20), studio()]
    assert story.build(ctx(sh), script(), 0.5, BPM) is None


def test_yesterdays_hook_take_waits_its_turn():
    sh = [take("a", WHOLE), take("b", WHOLE)]
    c = ctx(sh)
    first = script_video.build(c, script(), TRACK, motion_on=True).segments[0].file_id
    c2 = ctx(sh)
    c2.story["hooks"] = [(1, {first})]
    assert script_video.build(c2, script(), TRACK, motion_on=True).segments[0].file_id != first


def test_the_same_hands_shut_the_case_while_other_tracks_are_left():
    """Щелчок, снятый в другом месте, — «все в кучу»: пока есть другие треки, такой ролик не собираем."""
    other = take("b", "cc" + "oo" + "i" * 8 + "oo" + "c" * 12, world="gloves")
    sc = script(hook="Condoms?", end="Nobody will ever know.", take=["a.mov"])
    c = ctx([take("a", WHOLE, box=(0.22, 0.72)), other, studio()])            # две строки над чехлом не встают
    assert [s.name for s in real(script_video.build(c, sc, TRACK, motion_on=True))][2] == "b.mov"
    c.story["own_hands"] = True
    with pytest.raises(script_video.ScriptError, match="длина: .* в другое место"):
        script_video.build(c, sc, TRACK, motion_on=True)
    assert real(script_video.build(c, {**sc, "beats": script(hook="Condoms?")["beats"]}, TRACK, motion_on=True))[2].name == "a.mov"
    # строки написаны под дубль a, а вопрос над ним не встаёт: на другую сцену — только когда треки кончились
    tall, own = [take("a", WHOLE, box=(0.05, 0.72)), take("b", WHOLE, world="gloves"), studio()], script(take=["a.mov"])
    assert real(script_video.build(ctx(tall), own, TRACK, motion_on=True))[0].name == "b.mov"
    c = ctx(tall)
    c.story["own_hands"] = True
    with pytest.raises(script_video.ScriptError, match="длина: .* в другое место"):
        script_video.build(c, own, TRACK, motion_on=True)
    # эти руки чехол не закрывают ни в одном дубле — ждать нечего
    c = ctx([take("a", WHOLE[:28], box=(0.22, 0.72)), other, studio()])
    c.story["own_hands"] = True
    assert [s.name for s in real(script_video.build(c, sc, TRACK, motion_on=True))][2] == "b.mov"


@pytest.mark.parametrize("past", [(), (None, None)])
def test_every_video_ends_with_the_logo(past):
    """Ролик 23.12: на 77 BPM последнему плану досталось 1,6 с, логотип за 3D-переходом не влез. past — дни без
    3D-перехода: после двух упаковка — студия."""
    for bpm in range(72, 166, 4):
        t = Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 3) for i in range(int(bpm))])
        p = script_video.build(ctx([take("a", WHOLE), studio()], past=past), script(), t, motion_on=True)
        end = p.props["endFrame"]
        assert end["card"] and end["durationInFrames"] >= 30 * (story.CARD_S - story.SLACK_S) - 1, bpm
        assert end["from"] - p.props["clips"][-1]["from"] >= 30 * story.CARD_WAIT[0] - 1


def test_the_case_ends_up_where_it_was_closed(monkeypatch):
    """30.12 владелец снял пары: чехол закрывают за рулём — и он лежит на консоли той же машины, 2,6 с. День студии за
    3D-переходом — ролик кончается там же; закрытый чехол из чужого места под логотип не идёт."""
    home = take("h", "c" * 10, box=(0.42, 0.66), world="lifestyle_other", hands="none", action="static")
    shots, at = [take("a", WHOLE), home, studio()], {"a.mov": "car", "h.mov": "car"}
    monkeypatch.setattr(story, "_spot", at.get)
    ends = []
    for bpm in (86, 100, 104, 112, 120, 128, 140):
        t = Track("x", "x", 60.0, 0.0, [round(i * 60 / bpm, 3) for i in range(int(bpm))])
        p = script_video.build(ctx(shots, past=(None, None)), script(), t, motion_on=True)
        ends.append(p.segments[-1].name)
        assert p.props["endFrame"]["card"] and p.segments[-1].src_start + p.segments[-1].src_dur <= 2.52
    assert set(ends) == {"h.mov"}
    # 3D-переход был позавчера: студии ещё рано, а своему месту — в самый раз; вчера — рано и ему
    for past, end in ((("tr_slam", None), "h.mov"), ((None, "tr_slam"), "lib3d/")):
        p = script_video.build(ctx(shots, past=past), script(), TRACK, motion_on=True)
        assert p.segments[-1].name.startswith(end) and p.props["endFrame"]["card"]
    at["h.mov"] = "a mossy rock"
    assert script_video.build(ctx(shots, past=("tr_slam", None)), script(), TRACK, motion_on=True).segments[-1].name.startswith("lib3d/")
    assert script_video.build(ctx(shots, past=(None, None)), script(), TRACK, motion_on=True).segments[-1].name == "st.mov"


def test_the_hook_keeps_away_from_the_edge_of_motion(monkeypatch):
    """31.12: подбор взял хук на самой границе движения, раскладка по кадрам сдвинула его на 0,04 с — и ворота запретили ролик."""
    start = lambda: build([take("a", WHOLE), studio()]).segments[0].src_start                    # noqa: E731
    edge = start() + 0.03
    monkeypatch.setattr(inside, "hook_flow", lambda sh, x, d: 5.0 if x <= edge else 3.0)
    assert start() + story.NUDGE_S <= edge + 1e-6


# ---------------------------------------------------------------- склейка внутри дубля
def test_cut_inside_the_take_is_a_soft_move_without_its_own_whoosh():
    p = build([take("a", WHOLE)])
    clips = p.props["clips"]
    for a, b in zip(clips, clips[1:3]):
        assert b["same"] and b["transitionIn"]["type"] == "snap" and "transitionOut" not in a
        assert abs(b["pushIn"][0] - a["pushIn"][0]) >= story.STEP             # крупность меняется — видно, что склейка
    cues = sfx_plan.transitions(p.props, [x for x in p.sfx], 30)
    for c in clips[1:3]:
        near = [x for x in cues if abs(x["t"] - c["from"] / 30) < 0.2 and x["kind"] in ("whoosh", "shutter", "flicker")]
        assert not near or (len(near) == 1 and near[0]["gain_db"] <= -14)     # тихий воздух, а не «вжух» смены места


def test_a_gap_in_the_take_is_marked_as_a_jump():
    long = "cccccc" + "oo" + "i" * 40 + "oooo" + "c" * 12                      # между хуком и закрытием — 10 с открытого чехла
    p = build([take("a", long)])
    segs, clips = real(p), p.props["clips"]
    for k in (1, 2):
        gap = segs[k].src_start - segs[k - 1].src_start - segs[k - 1].src_dur
        assert bool(clips[k]["transitionIn"].get("jump")) == (gap > story.JUMP_S)


def test_camera_does_not_move_the_case_into_the_text():
    clips = [{"from": 0, "durationInFrames": 60, "pushIn": [1.0, 1.0], "role": "hook", "level": True},
             {"from": 60, "durationInFrames": 60, "pushIn": [1.0, 1.0], "role": "open_inside", "level": True}]
    motion.camera(clips, [{"start": (0.0, 2.0), "end": (0.0, 2.0)}] * 2, 30, random.Random(1))
    assert all(c["camera"]["pan"][3] == 0 for c in clips if "pan" in c["camera"])


# ---------------------------------------------------------------- надпись, логотип
def test_text_is_never_on_the_case():
    for box in ((0.42, 0.72), (0.36, 0.66), (0.08, 0.36)):
        p = build([take("a", WHOLE, box=box)])
        for sc in p.props["screens"]:
            c = next(c for c in p.props["clips"] if c["from"] <= sc["from"] < c["from"] + c["durationInFrames"])
            top, bot = (960 + (y * 1920 - 960) * c["pushIn"][0] + c.get("offsetY", 0) for y in box)
            y0, y1 = sc["top"], sc["top"] + script_video._block(sc)
            assert y1 <= top or y0 >= bot, (box, sc["text"], y0, y1, top, bot)


def test_picture_grows_away_from_the_caption():
    """Проба 24.12: наезд от центра поднял чехол на вторую строку в первом же кадре. Кадр растёт от строки под надписью."""
    p = build([take("a", WHOLE)])
    for sc, c in zip(p.props["screens"], p.props["clips"]):
        k, line = c["pushIn"][0], sc["top"] + script_video._block(sc)
        assert c["pivot"] == line
        at = lambda y, s: 960 + (y - 960) * s + motion.drop(c, s)      # noqa: E731, B023 — где точка кадра на экране
        same = 960 + (line - 960 - motion.drop(c, k)) / k              # что в кадре лежит на этой строке
        for s in (k, 1.04 * k, 1.12 * k):                              # толчок первых кадров, наезд к концу плана
            assert abs(at(same, s) - line) < 1e-6
            assert at(same + 90, s) >= at(same + 90, k) and at(0, s) <= 0 and at(1920, s) >= 1920      # ниже — только вниз; без краёв
    old = {"pushIn": [1.0, 1.05], "offsetY": 40}
    assert motion.drop(old, 1.05) == 40                                # без надписи у чехла — от центра, как раньше
    tsx = (Path(__file__).resolve().parent.parent / "remotion/src/components/ClipLayer.tsx").read_text(encoding="utf-8")
    assert "(c.offsetY ?? 0) * r + (960 - (c.pivot ?? 960)) * (r - 1)" in tsx            # на экране — та же формула


def test_director_cannot_put_the_text_on_the_case():
    sc = script()
    for b in sc["beats"]:
        b["text_zone"] = "bottom"
    a, b = build([take("a", WHOLE)]), build([take("a", WHOLE)], sc)
    assert [x["top"] for x in a.props["screens"]] == [x["top"] for x in b.props["screens"]]


def test_logo_stands_over_the_closed_case_of_the_scene_in_its_own_ink():
    p = build([take("a", WHOLE)])
    ef, last = p.props["endFrame"], p.props["clips"][-1]
    assert ef["fixed"] and not ef["scrim"] and ef["from"] >= last["from"] + 0.3 * 30
    ink = LIB[last["lib3d"]]["ink"]
    assert ef["color"] == ("white" if ink == script_video.LIGHT_INK else "ink")
    # на щелчке логотипа нет: развязка не спорит с ним
    assert all(s["from"] + s["durationInFrames"] <= last["from"] for s in p.props["screens"])


def test_every_third_video_ends_in_the_studio_behind_a_3d_transition():
    sh = [take("a", WHOLE), studio()]
    assert story.want_real(ctx(sh, past=[[], []])) and not story.want_real(ctx(sh, past=[["tr_slam"], []]))
    p = build(sh, past=[[], []])
    assert p.segments[-1].name == "st.mov" and p.props["clips"][-1]["pack"]


def test_neighbours_are_counted_by_days_on_both_sides():
    """26.12: ролик собирали посреди готовых. Записи соседей с обеих сторон лежат в памяти вперемешку — «последние две»
    были одним днём, и шесть роликов с коричневым чехлом подряд кончались одним студийным кадром."""
    import datetime as dt
    sh = [take("a", WHOLE), studio()]
    c = ctx(sh, past=[["tr_cards"], ["tr_hover"], [], []])
    c.story["swept"] = [2, 2]                              # переход был два дня назад и будет через два дня
    assert not story.want_real(c, "black")
    c.story["swept"] = [3]
    assert story.want_real(c, "black")
    for age, real_ in ((story.PACK_REST, False), (story.PACK_REST + 1, True)):
        c.story["chains"] = [(age, ["a", "st"])]           # тот же студийный дубль под логотипом рядом
        assert story.want_real(c, "black") is real_ and story.want_real(c, "cognac")
    days = [{"date": "2026-12-20"}, {"date": "2026-12-23", "after": "2026-12-29", "tr3d": ["tr_fly"]}, {"date": "2026-12-25", "tr3d": []},
            {"date": "2026-12-26"}, {"date": "?"}]
    assert story.lately(days, dt.date(2026, 12, 26), 3) == days[1:3]
    assert story.memory(days, dt.date(2026, 12, 26))["swept"] == [3]


def test_without_a_studio_take_the_scene_closes_the_video():
    """Студии этого цвета нет — ролик всё равно собирается, со сценой Blender."""
    assert build([take("a", WHOLE)], past=[[], []]).segments[-1].name.startswith("lib3d/")


def test_hybrid_puts_no_other_3d_into_the_action():
    sh = [take("a", WHOLE), studio()]
    p = build(sh)
    lib = {**LIB, "tr_slam_black": {"shot": "tr_slam", "file": "tr_slam_black_v3.webm", "color": "black", "frames": 25, "fps": 30,
                                    "kind": "alpha", "alpha": True, "cut": 8, "world": "impact", "dir": -1}}
    brand = json.loads((Path(__file__).resolve().parent.parent / "brand.json").read_text(encoding="utf-8"))
    before = [s.name for s in p.segments]
    hybrid.apply(p, lib, brand, None, set(), {}, False, {"past": [], "rest_after": 3})
    assert [s.name for s in p.segments] == before
    for sw in p.props.get("sweeps") or []:
        assert p.props["clips"][sw["clip"]].get("pack")                       # 3D-переход — только к упаковке


# ---------------------------------------------------------------- проверки готового ролика
def test_checks_look_at_the_case_only_while_the_text_is_on_screen(monkeypatch):
    from types import SimpleNamespace as NS
    calls = []
    monkeypatch.setattr(seen, "span", lambda name, a, b: calls.append((round(a, 2), round(b, 2))) or (0.4, 0.7))
    mv.eye_boxes(NS(name="x", src_start=5.0, src_dur=3.0, reverse=False), 1.0, 0.5)
    assert calls == [(5.5, 7.0), (7.0, 8.0)]
    props = {"fps": 30, "clips": [{"from": 0, "durationInFrames": 60}, {"from": 60, "durationInFrames": 60}],
             "screens": [{"from": 0, "durationInFrames": 60, "text": "a"}, {"from": 75, "durationInFrames": 45, "text": "b"}]}
    assert mv.text_wait(props, 0) == 0.0 and mv.text_wait(props, 1) == 0.5


def test_director_is_told_that_the_story_is_on_purpose():
    p = build([take("a", WHOLE)])
    assert mv.told(p) and story.NOTE in " ".join(mv.shot_notes(p))


def test_settings_and_memory():
    assert story.settings({"story": {"enabled": True, "real_every": 4}}) == {"real_every": 4}
    assert story.settings({"story": {"enabled": False}}) is None and story.settings({}) is None
    import datetime as dt
    m = story.memory([{"date": "2026-12-20", "first_shots": ["f1#0.00-3.00"], "segments": ["f1#0-1", "f1#1-2"]},
                      {"date": "2026-11-01", "first_shots": ["f2#0.00-3.00"]}, {"date": "?"}], dt.date(2026, 12, 23))
    assert m == {"hooks": [(3, {"f1"})], "chains": [(3, ["f1", "f1"])], "opens": [], "swept": []}


def test_takes_seen_by_eye_know_whose_hands_they_are():
    t = seen.takes()
    assert seen.who("IMG_2007.MOV") == seen.who("IMG_2012.MOV") == "nails" and seen.who("нет.mov") is None
    for name, x in t.items():
        if x.get("scene"):
            assert x["scene"].isascii() and x["scene"][0].islower()           # для сценариста — по-английски


def test_payoff_waits_for_the_click():
    assert block2.wait_s(1.0, 2.6, "Now zero drama.", 0.5) == 0.75
    assert block2.wait_s(0.3, 2.6, "Now zero drama.", 0.5) == 0.0              # щелчок сразу — ждать нечего


@pytest.mark.parametrize("text,claim", [("Room for two.", True), ("Now zero drama.", False)])
def test_shape_puts_the_claim_about_inside_on_the_open_case(text, claim):
    sc = story.shape(script(mid=None, end=text))
    assert (sc["beats"][1]["on_screen"] == text) == claim
