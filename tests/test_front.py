"""Надпись за чехлом (render/front, planner/lines, planner/story): руки и чехол проходят поверх прочитанных букв.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла». Без Диска и ffmpeg.
"""
import json
import random
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from agents.beats import reading_s
from planner import lines, motion, script_video, story
from qc import seen
from render import front
from scripts import make_videos as mv
from tests.test_lines import BPM, FPS, WHOLE
from tests.test_story import build, script, studio, take

FREE, ALL = "999" * front.COLS, "000" * front.COLS


def table(monkeypatch, secs=20.0, high=lambda t: 0.6, name="a.mov", pieces=None):
    """Дубль вырезан: верх рук и чехла — high(t), доля высоты, одинаково во всех столбцах."""
    rows = [f"{round(high(i * front.STEP) * 999):03d}" * front.COLS for i in range(round(secs / front.STEP) + 1)]
    d = {name: {"pieces": pieces or [["a_0.00", 0.0, round(secs * 30)]], "from": 0.0, "top": rows}}
    monkeypatch.setattr(front, "takes", lambda: d)
    return d


def timed():
    """План истории с камерой и щелчком, как перед рендером; чехол в кадре крупно — план показан целиком, без кропа."""
    p = build([take("a", WHOLE, box=(0.35, 0.9)), studio()])
    clips, seg = p.props["clips"], p.segments[2]
    motion.camera(clips, [], FPS, random.Random(1), "apple")
    p.sfx = [x for x in p.sfx if x.get("kind") != "magnet"] + [{"kind": "magnet", "t": clips[2]["from"] / FPS + 8.0 - seg.src_start}]
    for k, c in enumerate(clips):
        c["src"] = f"clips/c{k}.mp4"
    return p, lines.assign(p.props, p.segments, p.sfx, BPM)


# ---------------------------------------------------------------- таблица: где на экране руки и чехол
def test_a_piece_is_ready_only_when_cut_out_from_end_to_end(monkeypatch):
    table(monkeypatch, pieces=[["a_1.00", 1.0, 30], ["a_1.95", 1.95, 60]])
    assert front.ready("a.mov", 1.0, 3.9) and front.ready("a.mov", 1.5, 2.5)            # куски внахлёст
    assert not front.ready("a.mov", 0.8, 1.5) and not front.ready("a.mov", 3.0, 4.2) and not front.ready("b.mov", 1.0, 1.5)
    table(monkeypatch, pieces=[["a_1.00", 1.0, 30], ["a_2.30", 2.3, 60]])
    assert not front.ready("a.mov", 1.5, 2.6)                                           # между кусками дыра


def test_share_of_a_word_under_the_case(monkeypatch):
    table(monkeypatch, high=lambda t: 300 / 1920 if t < 1 else 340 / 1920 if t < 2 else 1.0)
    word = [("Two.", 200, 300, 400, 380)]
    assert front.hidden("a.mov", 0.5, word) == pytest.approx([1.0], abs=0.02)
    assert front.hidden("a.mov", 1.5, word) == pytest.approx([0.5], abs=0.02)
    assert front.hidden("a.mov", 2.5, word) == [0.0] and front.hidden("a.mov", 99.0, word) is None
    # крупнее план — чехол выше: та же полоса кадра на экране поднимается к надписи
    assert front.hidden("a.mov", 1.5, word, k=1.1)[0] > 0.9 and front.hidden("a.mov", 1.5, word, off=60)[0] == 0.0


def test_the_worst_word_of_the_reading_time_counts(monkeypatch):
    table(monkeypatch, high=lambda t: 0.6 if t < 1.3 else 0.1)
    assert front.covered("a.mov", 0.0, 1.0, "Two words.", 300) == 0.0
    assert front.covered("a.mov", 0.0, 1.5, "Two words.", 300) == 1.0
    assert front.covered("a.mov", 0.0, 99.0, "Two words.", 300) is None and front.covered("a.mov", 0.0, 1.0, "", 300) == 0.0


def test_words_stand_where_remotion_draws_them():
    got = front.words("Where do condoms / live?", 300)
    assert [w for w, *_ in got] == ["Where", "do", "condoms", "live?"]
    assert got[0][1] == 120 and got[3][1] == 120 and got[3][2] - got[0][2] == front.LINE
    assert all(x1 > x0 and y1 > y0 for _, x0, y0, x1, y1 in got) and got[2][3] <= 960
    src = (Path(__file__).parents[1] / "remotion/src/components/MotionText.tsx").read_text(encoding="utf-8")
    assert "104" in src                                                                 # высота строки L1


def test_the_table_in_the_repository_is_whole():
    raw = json.loads(front.FILE.read_text(encoding="utf-8"))
    front.takes.cache_clear()
    t = front.takes()
    assert len(t) >= 8 and set(raw) - set(t) == {"_note"}
    for name, d in t.items():
        a = min(p[1] for p in d["pieces"])
        b = max(p[1] + p[2] / 30 for p in d["pieces"])
        assert front.ready(name, a, b), name
        assert all(len(r) == 3 * front.COLS and r.isdigit() for r in d["top"] if r), name
        assert front.top(name, a + 0.05) and front.top(name, b - 0.1), name
        assert all(stem.replace("_", "").replace(".", "").replace("IMG", "").isdigit() for stem, *_ in d["pieces"]), name     # имя дубля, не ID Диска


def test_a_take_of_60_frames_has_a_mask_on_every_frame():
    """Маска через кадр отстаёт от быстрой створки, и буквы мелькают поверх чехла: у съёмки 60 к/с у каждого куска есть
    пара со сдвигом в полкадра. Терраса снята в 30 к/с — там кадр и есть кадр."""
    for name, d in front.takes().items():
        if name == "-6741131299191009673.MP4":
            continue
        for stem, t0, n in d["pieces"]:
            assert any(abs(abs(t1 - t0) - 1 / 60) < 0.003 and abs(n1 - n) <= 1 for _, t1, n1 in d["pieces"]), (name, stem)


# ---------------------------------------------------------------- маска клипа
def test_mask_of_the_light_copy_follows_the_clip():
    """Клип кадрирован чуть иначе, чем копия: маска едет вместе с предметом."""
    rng = np.random.default_rng(3)
    back = cv2.GaussianBlur(rng.integers(90, 200, (front.SH, front.SW, 3), np.uint8), (0, 0), 6)

    def shot(x):
        im, m = back.copy(), np.zeros((front.SH, front.SW), np.uint8)
        cv2.rectangle(im, (x, 400), (x + 180, 760), (30, 40, 90), -1)
        cv2.rectangle(im, (x + 40, 470), (x + 90, 520), (200, 220, 230), -1)
        cv2.rectangle(m, (x, 400), (x + 180, 760), 255, -1)
        return im, m

    copy = [shot(150 + 4 * i) for i in range(6)]
    light = [(1.0, [f for f, _ in copy], np.stack([m for _, m in copy]))]
    clip = [shot(150 + 4 * i + 2) for i in range(4)]                                    # половина шага между кадрами копии
    masks, off = front.carry([f for f, _ in clip], [1.0 + i / 30 for i in range(4)], light)
    for got, (_, want) in zip(masks, clip):
        a, b = got > 127, want > 127
        assert (a & b).sum() / (a | b).sum() > 0.97
    assert max(off) < front.FIT
    with pytest.raises(RuntimeError, match="не вырезана"):
        front.carry([clip[0][0]], [9.0], light)


def test_a_mask_that_falls_behind_for_one_frame_is_refused(monkeypatch):
    """Превью на 31.12: маски считали через кадр, и на быстрой створке буквы мелькнули поверх чехла. Мигает маска —
    надпись остаётся перед чехлом и гаснет до него (make_videos.front_matte → lines.apart)."""
    rng = np.random.default_rng(5)
    back = cv2.GaussianBlur(rng.integers(90, 200, (front.SH, front.SW, 3), np.uint8), (0, 0), 6)
    skin = cv2.GaussianBlur(rng.integers(20, 120, (580, 180, 3), np.uint8), (0, 0), 3)
    frames, masks = [], np.zeros((7, front.SH, front.SW), np.uint8)
    for i in range(7):
        im, x = back.copy(), 60 + 22 * i
        im[120:700, x:x + 180], masks[i, 120:700, x:x + 180] = skin, 255
        frames.append(im)
    late, low = masks.copy(), masks.copy()
    late[3] = np.roll(masks[3], -20, 1)                                                 # край отстал на 20 px из 22
    low[3, 500:600] = 0                                                                 # щель внизу, надписи там нет
    assert max(front.blink(list(m), frames) for m in (masks, low)) < front.BLINK / 3
    assert front.blink(list(late), frames) > front.BLINK

    from render import matte
    monkeypatch.setattr(front, "takes", lambda: {"a.mov": {"pieces": [["a_1.00", 1.0, 7]], "from": 1.0, "top": []}})
    monkeypatch.setattr(matte, "_frames", lambda clip, ff: ([cv2.resize(f, (front.W, front.H)) for f in frames], frames))
    monkeypatch.setattr(front, "read_light", lambda path: frames)
    done = []
    monkeypatch.setattr(matte, "encode", lambda clip, a, out, fps, ff: done.append(len(a)))
    for m, ok in ((masks, True), (late, False)):
        monkeypatch.setattr(front, "read_mask", lambda path, ff: m)
        r = front.make(Path("c0.mp4"), Path("m0.webm"), "a.mov", 1.0, 30, Path)
        assert r["ok"] is ok and (ok or "отстаёт" in r["why"])
    assert done == [7]


def test_holes_between_fingers_are_filled_but_open_sides_stay():
    m = np.zeros((1, 200, 200), np.uint8)
    m[0, 60:, 50:150] = 255
    m[0, 100:106, 90:96] = 0                                                            # щель
    got = front.solid(m)[0]
    assert got[102, 92] > 200 and got[30, 100] == 0 and got[150, 20] == 0


def test_profile_keeps_the_top_edge_of_every_column():
    m = np.zeros((4, 960, 540), np.uint8)
    m[:, 480:, :270] = 255
    row = front.profile(m)[0]
    v = [int(row[3 * i:3 * i + 3]) for i in range(front.COLS)]
    assert v[0] == pytest.approx(500, abs=2) and v[-1] == 999


# ---------------------------------------------------------------- вопрос стоит там, куда придёт створка
def tall(t):
    """Чехол низко, а с 1,7 с дубля раскрытая створка закрывает верх кадра."""
    return 0.6 if t < 1.95 else 0.05


def high_take(**k):
    return take("a", WHOLE, box=(0.05, 0.72), **k)                                      # рядом с таким чехлом места нет


def test_a_question_may_stand_where_the_flap_will_come(monkeypatch):
    b, s = {"n": 1, "on_screen": "Condoms, but tidy?"}, high_take()
    assert story.places(b, s, 0.5, 2.5, 0.0, 300) == []                                 # не вырезано — места нет
    table(monkeypatch, high=tall)
    got = story.places(b, s, 0.5, 2.5, 0.0, 300)
    assert got and all(under for *_, under in got)
    assert story.places({**b, "n": 2}, s, 0.5, 2.5, 0.0, 300) == []                     # ответ и развязку чехол не закрывает
    assert story.places(b, s, 0.9, 2.5, 0.0, 300) == []                                 # створка придёт раньше, чем прочтут
    assert [f[2] for f in story.places(b, take("a", WHOLE), 0.5, 2.5, 0.0, 300)][:1] == [False]      # место есть и так — обычная надпись


def test_a_caption_does_not_lie_on_things_in_the_shot(monkeypatch):
    """Превью на 30.12: второй ряд хука, «Perfume.», лёг на край флакона на столе."""
    shots = [take("a", WHOLE), studio(), studio("so", "i" * 20)]
    tops = lambda p: {s["top"] for s in p.props["screens"]}                             # noqa: E731
    assert tops(build(shots)) == {300}
    edge = 0.234
    monkeypatch.setattr(seen, "things", lambda name: edge if name == "a.mov" else None)
    p = build(shots)
    assert tops(p) == {270}                                                             # одна высота у всех
    for c, sg, sc in zip(p.props["clips"], p.segments, p.props["screens"]):
        if sg.name == "a.mov":
            low = 270 + script_video._block(sc)
            assert low < 960 + (edge * 1920 - 960) * c["pushIn"][0] + (c.get("offsetY") or 0)
    edge = 0.1                                                                          # места над вещами нет вовсе — как раньше
    assert tops(build(shots)) == {300}


def test_the_chosen_question_knows_how_long_it_stays_open(monkeypatch):
    table(monkeypatch, high=tall)
    p = build([high_take(), studio(), studio("so", "i" * 20)])
    c = p.props["clips"][0]
    assert c["under"] / FPS == pytest.approx(reading_s("Condoms, but tidy?"), abs=0.05)
    a = p.segments[0].src_start
    assert front.covered("a.mov", a, a + c["under"] / FPS, "Condoms, but tidy?", p.props["screens"][0]["top"]) <= front.HIDE


# ---------------------------------------------------------------- чехол проходит перед надписью
def test_the_case_passes_in_front_of_the_caption_where_it_is_cut_out(monkeypatch):
    p, notes = timed()
    assert not any(c.get("front") for c in p.props["clips"]) and "перед буквами" not in " ".join(notes)
    table(monkeypatch)
    p, notes = timed()
    c, sc = p.props["clips"], p.props["screens"]
    assert c[0]["front"] and c[1]["front"] and not c[2].get("front")                    # развязка стоит до склейки
    assert "перед буквами" in notes[0] and "перед буквами" in notes[1]
    for k in (0, 1):
        x = sc[k]["motion"]["exit"]
        assert x["preset"] == "blur_out" and set(x) == {"preset", "start", "end"}       # гаснет там же, где стоит
        assert x["end"] + sc[k]["from"] <= c[k]["from"] + c[k]["durationInFrames"] - lines.smear(c[k], "transitionOut")
    assert (sc[0]["motion"]["exit"]["start"]) / FPS >= reading_s(sc[0]["text"]) - lines.SEEN_S - 0.05


def test_fingers_over_the_words_keep_the_caption_in_front(monkeypatch):
    table(monkeypatch, high=lambda t: 0.1)                                              # пальцы у верха кадра весь дубль
    p, notes = timed()
    assert not any(c.get("front") for c in p.props["clips"]) and "перед буквами" not in " ".join(notes)


def test_reversed_or_cropped_takes_are_not_matched_with_the_mask(monkeypatch):
    table(monkeypatch)
    c, sc = {"durationInFrames": 60, "pushIn": [1.0, 1.04]}, {"text": "Both of them.", "top": 300, "layout": "L1"}
    sg = dict(name="a.mov", src_start=1.0, slow=None, reverse=False, zoom=None)
    assert lines.behind(c, NS(**sg), sc, 0, 45, FPS) == 0
    assert lines.behind(c, NS(**{**sg, "reverse": True}), sc, 0, 45, FPS) is None
    assert lines.behind(c, NS(**{**sg, "zoom": (1.2, 0, 0)}), sc, 0, 45, FPS) is None
    assert lines.behind(c, NS(**sg), {**sc, "layout": "L2"}, 0, 45, FPS) is None and lines.behind(c, NS(**sg), sc, 45, 45, FPS) is None


def test_fingers_leaving_the_words_pass_under_the_caption_first(monkeypatch):
    """Ролик 23.12: в первом кадре рука закрыла начало слова condoms. Пока пальцы сходят со слов, надпись поверх них."""
    c, sc = {"durationInFrames": 60, "pushIn": [1.0, 1.04]}, {"text": "Both of them.", "top": 300, "layout": "L1"}
    sg = NS(name="a.mov", src_start=1.0, slow=None, reverse=False, zoom=None)
    table(monkeypatch, high=lambda t: 0.15 if t < 1.15 else 0.6)                        # уходят за две десятых
    assert lines.behind(c, sg, sc, 0, 45, FPS) == 7 and front.since("a.mov", 1.0, 2.5, "Both of them.", 300) == 0.2
    table(monkeypatch, high=lambda t: 0.15 if t < 1.65 else 0.6)                        # держат слова дольше — надпись спереди весь план
    assert lines.behind(c, sg, sc, 0, 45, FPS) is None
    table(monkeypatch, high=lambda t: 0.15 if t < 1.15 or 1.8 < t < 2.1 else 0.6)       # вернулись, пока читают
    assert lines.behind(c, sg, sc, 0, 45, FPS) is None
    table(monkeypatch, high=lambda t: 0.15 if t < 1.15 else 0.6)
    p, _ = timed()
    k = next(i for i, x in enumerate(p.props["clips"]) if x.get("front"))
    assert p.props["clips"][k]["matteFrom"] >= 0
    ui = (mv.ROOT / "remotion" / "src" / "components" / "ClipLayer.tsx").read_text(encoding="utf-8")
    assert "frame < (clip.matteFrom ?? 0)" in ui


def test_smear_frames_of_a_cut_belong_to_the_cut():
    assert lines.smear({"transitionOut": {"type": "whip", "frames": 5}}, "transitionOut") == 5
    assert lines.smear({"transitionOut": {"type": "punch", "frames": 5}}, "transitionOut") == 0
    assert lines.smear({}, "transitionOut") == lines.smear({"transitionIn": None}, "transitionIn") == 0


def test_without_the_mask_the_question_leaves_before_the_flap_comes():
    x = lambda: {"preset": "blur_out", "start": 50, "end": 64}                          # noqa: E731
    props = {"clips": [{"from": 0, "durationInFrames": 70, "under": 36}, {"from": 70, "durationInFrames": 60}],
             "screens": [{"from": 0, "durationInFrames": 70, "motion": {"exit": x()}}, {"from": 70, "durationInFrames": 60, "motion": {"exit": x()}}]}
    lines.apart(props, 0)
    a, b = (s["motion"]["exit"] for s in props["screens"])
    assert (a["start"], a["end"]) == (36, 50) and b == x()                              # чужой план не трогаем
    lines.apart(props, 1)
    assert props["screens"][1]["motion"]["exit"] == x()                                 # чехол надпись не закрывает — всё как было


# ---------------------------------------------------------------- шаг сборки
def _plan():
    x = {"preset": "blur_out", "start": 50, "end": 64}
    clips = [{"src": "clips/c1.mp4", "from": 0, "durationInFrames": 70, "under": 36, "front": True},
             {"src": "clips/c2.mp4", "from": 70, "durationInFrames": 60, "front": True}, {"src": "clips/c3.mp4", "from": 130, "durationInFrames": 60}]
    return NS(props={"fps": 30, "clips": clips, "screens": [{"from": 0, "durationInFrames": 70, "motion": {"exit": x}}]},
              segments=[NS(name=f"{n}.mov", src_start=1.0, slow=None) for n in "abc"])


def test_the_build_lays_hands_and_case_over_the_letters(monkeypatch, tmp_path):
    seen_ = []
    monkeypatch.setattr(front, "make", lambda clip, out, name, *a, **k: seen_.append((clip.name, out.name, name)) or
                        {"ok": True, "fit": 0.02, "time_s": 1.0})
    p = _plan()
    mv.front_matte(p, tmp_path, None)
    assert seen_ == [("c1.mp4", "m1.webm", "a.mov"), ("c2.mp4", "m2.webm", "b.mov")]
    assert [c.get("matte") for c in p.props["clips"]] == ["clips/m1.webm", "clips/m2.webm", None]
    assert not any("front" in c for c in p.props["clips"]) and p.text_behind["applied"] and p.text_behind["clips"] == 2
    assert "надпись за чехлом: да (планов 2" in mv.quality_c_line({"text_behind": p.text_behind}, {})


def test_a_missing_mask_never_stops_the_video(monkeypatch, tmp_path):
    def broken(*a, **k):
        raise RuntimeError("нет файла на Диске")
    monkeypatch.setattr(front, "make", broken)
    p = _plan()
    mv.front_matte(p, tmp_path, None)
    assert not any(c.get("matte") for c in p.props["clips"]) and p.text_behind["applied"] is False
    assert p.props["screens"][0]["motion"]["exit"]["start"] == 36                       # уходит до того, как придёт створка
    assert "нет (маски не подошли)" in mv.quality_c_line({"text_behind": p.text_behind}, {})


def test_background_is_measured_only_while_the_question_is_open(monkeypatch):
    """После створки фон под надписью другой, но букв там уже нет: цвет — по кадрам, где их читают."""
    p, _ = timed()
    monkeypatch.setattr(mv, "told", lambda _: True)
    for under in (None, 36):
        at = []
        p.props["clips"][0].pop("under", None)
        if under:
            p.props["clips"][0]["under"] = under
        mv.text_colors(p, lambda c, f: at.append((c["from"], f)) or np.full((1920, 1080, 3), 200, np.uint8))
        first = [f for a, f in at if a == 0]
        assert len(first) >= 3 and (max(first) <= 36 if under else max(first) > 40), (under, first)


def test_the_judge_knows_the_case_passes_over_a_read_caption():
    assert "case may pass in front of it" in " ".join(story.NOTE.split())
    assert random.Random(1) and motion.PRESETS and script()["beats"]
