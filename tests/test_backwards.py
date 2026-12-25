"""Дубль задом наперёд (qc/seen: back, 24.12): закрытие становится открытием, открытие — закрытием.

Чёрный чехол открывают только в двух дублях, и каждый возвращался через четыре дня. Приём — владельца (21.12, кадр с пляжем: «сделай reverse и будет самое то»)."""
import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from agents import scenes
from planner import picks, story
from qc import inside, seen
from tests.test_seen import index_file
from tests.test_story import WHOLE, build, real, script, studio, take

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
BACK = "cccc" + "ooo" + "i" * 9                          # 4 с: закрыт, открывают, внутри видно


def test_states_and_places_run_from_the_end():
    t = {"who": "gloves", "spans": [[0, 1, "c"], [1, 2, "o"], [2, 6, "i"], [6, 7, "o"], [7, 9, "c"]], "shut": [7.05],
         "path": [[1.0, 10, 20], [4.0, 30, 60], [8.0, 40, 70]], "hand": [[0.2, 0.9], [1.0, 3.0], [4.1, 5.0]],
         "back": {"from": 1.5, "to": 8.0, "shut": [1.9], "scene": "hands open it", "vision": {"hero_score": 8}}}
    b = seen._backwards(t)
    assert b["of"] == [1.4, 8.1] and b["who"] == "gloves"
    assert b["spans"] == [[0.0, 1.1, "c"], [1.1, 2.1, "o"], [2.1, 6.1, "i"], [6.1, 6.7, "o"]]
    assert b["hand"] == [[3.1, 4.0], [5.1, 6.7]]                                      # пальцы — тоже от конца куска
    assert b["shut"] == [6.2] and b["path"] == [[0.1, 40, 70], [4.1, 30, 60]]        # щелчок самого дубля сюда не переходит
    assert [(c["start"], c["end"]) for c in b["cuts"]] == [(0.1, 6.6)] and b["cuts"][0]["vision"] == {"hero_score": 8}


def test_gloves_open_the_black_case_backwards():
    """Перчатки: первый кадр — закрытый чёрный чехол, потом открывают."""
    t = seen.takes()
    b = t["IMG_1393.mov~rev.mp4"]
    a, z = b["cuts"][0]["start"], b["cuts"][0]["end"]
    assert b["spans"][0][0] == 0.0 and all(abs(x[1] - y[0]) < 1e-6 for x, y in zip(b["spans"], b["spans"][1:]))
    assert b["spans"][-1][1] >= z - 1e-6 and z - a >= 3.0 and b["path"][0][0] <= 0.75 and b["path"][-1][0] >= z - 0.75
    assert "".join(c for *_, c in b["spans"]) == "coi" and b["shut"] == [] and b["stage"]["open"]
    assert b["stage"]["place"] == t["IMG_1278.mov"]["stage"]["place"]                 # место то же, что в прямом дубле: сцена одна
    assert seen.base("IMG_1393.mov~rev.mp4") == "IMG_1393.mov" and seen.base("F1~rev") == "F1" and seen.base("a.mov") == "a.mov"


def test_terrace_shuts_the_case_for_real():
    """25.12: конец дубля с сумкой был запрещён целиком из-за чужой марки на фольге, и закрытие показывали задом наперёд. Марку
    видно только до 10,6 с — дальше настоящий конец: два внутри, щелчок, чехол кладут в сумку."""
    t = seen.takes()["-6741131299191009673.MP4"]
    assert "back" not in t and "-6741131299191009673.MP4~rev.mp4" not in seen.takes()
    x, c = t["shut"][0], t["cuts"][-1]
    assert c["end"] - x >= 1.5 and x - c["start"] >= 1.0 and "handbag" in t["stage"]["shut"]
    ban = CFG["exclude_ranges"]["-6741131299191009673.MP4"]
    assert ban and all(b <= k["start"] or a >= k["end"] for a, b in ban for k in t["cuts"])


def _own(monkeypatch, back):
    t = {"spans": [[0, 1, "c"], [1, 2, "o"], [2, 5, "i"], [5, 6, "o"], [6, 8, "c"]], "shut": [6.0], "cuts": [{"start": 0.0, "end": 8.0}],
         "back": {"scene": "hands open it", **back}}
    monkeypatch.setattr(seen, "takes", lambda: {"a.mov": t, "a.mov~rev.mp4": seen._backwards(t)})
    return t


def test_a_second_take_appears_in_the_base(monkeypatch):
    from scripts.make_videos import load_shots
    _own(monkeypatch, {"from": 2.5, "to": 7.5, "vision": {"hero_score": 8}})
    f = index_file()
    f["probe"].update(rotation=270, hdr=True)
    cfg = {**CFG, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {}}
    whole, back = load_shots({"files": {"ID": f}}, cfg)
    assert whole["file"]["name"] == "a.mov" and back["file"]["name"] == "a.mov~rev.mp4" and back["file"]["reverse_of"] == "a.mov"
    assert back["shot"]["id"] == "ID~rev#0.10-5.10" and back["file"]["probe"]["rotation"] == 0      # ffmpeg уже повернул
    assert back["file"]["probe"]["duration"] == pytest.approx(5.2) and back["shot"]["vision"]["hero_score"] == 8
    assert (back["shot"]["vision"]["start_state"], back["shot"]["vision"]["end_state"], back["shot"]["vision"]["action"]) == ("closed", "open", "open")
    assert picks.VIRTUAL["a.mov~rev.mp4"] == {"of": "a.mov", "lo": 2.4, "hi": 7.6, "hdr": True}
    # запрет — в секундах исходника: чужая марка на 7,0–7,2 с не попадёт и в перевёрнутый кусок
    got = load_shots({"files": {"ID": f}}, {**cfg, "exclude_ranges": {"a.mov": [[7.0, 7.2]]}})
    assert not any("~rev" in s["file"]["name"] for s in got)
    # дубль короче, чем описан, — куска нет
    short = index_file(dur=7.0, parts=((0.0, 3.5), (3.5, 7.0)))
    assert [s["file"]["name"] for s in load_shots({"files": {"ID": short}}, cfg)] == ["a.mov"]


def test_motion_is_measured_once(monkeypatch):
    """Поток перевёрнутого куска — из карты исходника: первый бит ролика должен двигаться, а ещё раз файл не считаем."""
    from scripts.make_videos import load_shots
    _own(monkeypatch, {"from": 2.5, "to": 7.5})
    f = index_file()
    whole, back = load_shots({"files": {"ID": f}}, {**CFG, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {}})
    e = {"v": inside.VERSION, "fps": 4, "a": 0.0, "st": "c" * 32, "full": [0.0] * 32, "crop": [None] * 32, "flow": [float(k) for k in range(32)]}
    assert inside.merge([whole, back], {whole["shot"]["id"]: e}) == 2
    got = back["shot"]["inside"]
    # t дубля = 7,6 − t исходника; поток исходника растёт на единицу за кадр карты (0,25 с)
    assert got["flow"][0] == pytest.approx(((7.6 - 0.225) - 0.125) * 4, abs=0.01) and np.all(np.diff(got["flow"]) == pytest.approx(-1.0, abs=0.01))
    assert got["st"].startswith("ccccc") and set(got["st"][-8:]) == {"i"}
    assert inside.hook_flow(back["shot"], 0.1, 2.0) > inside.FLOW_MIN
    inside.merge([back], {})
    assert not back["shot"]["inside"]["flow"] and inside.hook_flow(back["shot"], 0.1, 2.0) is None       # карты нет — хуком не встанет


def test_the_video_opens_with_the_reversed_piece_and_closes_with_the_take():
    """Чехол в самом дубле уже раскрыт: открывают его задом наперёд, а закрывают — как снято; место одно."""
    fwd, back = take("x", "i" * 12 + "ooo" + "c" * 12), take("x~rev", BACK)
    p = build([fwd, back, studio()])
    assert [s.name for s in real(p)][:3] == ["x~rev.mov", "x.mov", "x.mov"]
    assert story.link(back, fwd) == story.link(fwd, back) == "back" and story.closes(back, [fwd])
    clips = p.props["clips"][:3]
    assert [c.get("transitionIn", {}).get("type") for c in clips[1:]] == ["cut", "cut"] or all(
        (c.get("transitionIn") or {}).get("type") in ("cut", "snap") for c in clips[1:])            # место не меняется — без вжуха
    k = [c["pushIn"][0] for c in clips]
    assert abs(k[0] - k[1]) >= story.STEP and abs(k[1] - k[2]) >= story.STEP                          # видно, что это склейка


def test_the_same_gesture_is_not_shown_twice_in_a_row(monkeypatch):
    """Превью на 28.12: в конце хука (дубль задом наперёд) пальцы легли на резинку — и ещё раз в следующем кадре."""
    hook, same, room = ({"file": {"name": n}} for n in ("IMG_1393.mov~rev.mp4", "IMG_1393.mov", "IMG_1386.MOV"))
    name = hook["file"]["name"]
    cut = lambda a, d: (a, round(seen._later(a + d, seen.slowed(name)) - a, 3))                        # noqa: E731 — тогда дубль шёл без замедления
    assert story._again(hook, cut(1.48, 2.24), same, (0.0, 2.24)) > 1              # так стояло в превью
    assert story._again(hook, cut(1.63, 2.9), same, (0.0, 1.94)) == 2              # и ещё 0,7 с тех же кадров, но вперёд
    assert story._again(hook, cut(0.64, 2.24), same, (0.0, 2.24)) == 0             # хук кончился раньше, чем пришли пальцы
    assert story._again(hook, cut(1.48, 2.24), room, (0.15, 2.24)) == 0            # внутри — студия: рук там нет
    fwd, back = take("x", "i" * 12 + "ooo" + "c" * 12), take("x~rev", BACK)

    def twice(touch):
        """Пальцы ложатся на резинку и в хуке, и в следующем кадре. touch — секунда этого жеста в каждом дубле."""
        a, b = real(build([fwd, back, studio()]))[:2]
        assert (a.name, b.name) == ("x~rev.mov", "x.mov")
        return all(x.src_start + story.LAP_S < touch[x.name] < x.src_start + x.src_dur - story.LAP_S for x in (a, b))
    touch = {"x.mov": 0.8, "x~rev.mov": 2.35}
    assert twice(touch)
    monkeypatch.setattr(seen, "hands", lambda name: [(touch[name], touch[name] + 1.6)] if name in touch else [])
    assert not twice(touch)


def test_a_take_that_is_never_closed_closes_backwards():
    fwd = take("y", "cccccc" + "oo" + "i" * 14)
    back = take("y~rev", "i" * 6 + "oo" + "c" * 8)
    p = build([fwd, back, take("z", WHOLE), studio()], script(take=["y.mov"]))
    names = [s.name for s in real(p)][:3]
    assert names[0] == "y.mov" and names[2] == "y~rev.mov"


def _scenes(monkeypatch):
    own = {f"{n}.mov": {"stage": {"id": n, "place": place, "open": "open", "inside": "inside", "shut": "shut"}, "who": n, "shut": [8.0]}
           for n, place in (("g1", "grey, white gloves"), ("g2", "grey, white gloves"), ("desk", "a desk"), ("park", "a park"))}
    monkeypatch.setattr(seen, "takes", lambda: own)
    return [take("g1", WHOLE, "cognac"), take("g2", WHOLE, "black"), take("desk", WHOLE, "black"), take("park", WHOLE, "cognac"),
            studio("st", "c" * 20, color="cognac"), studio("st2", "c" * 20, color="black")]


def test_the_same_place_does_not_stand_two_days_in_a_row(monkeypatch):
    shots, day = _scenes(monkeypatch), dt.date(2027, 1, 5)
    ago = lambda n, k: {"date": (day - dt.timedelta(days=n)).isoformat(), "first_shots": [f"{k}#0"], "shots": [f"{k}#0"], "segments": []}     # noqa: E731
    got = {x["id"]: x for x in scenes.ready(shots, [ago(1, "g1")], day)}
    assert got["g1"]["rest"] and got["g2"]["rest"] and got["g2"]["age"] is None and got["g1"]["age"] == 1
    assert [x["id"] for x in scenes.fresh([got["g2"], got["desk"]])] == ["desk"]
    got = {x["id"]: x for x in scenes.ready(shots, [ago(3, "g1")], day)}
    assert got["g1"]["rest"] and not got["g2"]["rest"]                                               # через день место уже другое


def test_every_scene_waits_for_its_turn(monkeypatch):
    """Цвет — через день, сцен на цвет по три: сцена, показанная четыре дня назад, ещё отдыхает."""
    shots, day = _scenes(monkeypatch), dt.date(2027, 1, 5)
    ago = lambda n, k: {"date": (day - dt.timedelta(days=n)).isoformat(), "first_shots": [f"{k}#0"], "shots": [], "segments": []}     # noqa: E731
    got = {x["id"]: x for x in scenes.ready(shots, [ago(4, "desk"), ago(6, "park")], day)}
    assert got["desk"]["rest"] and not got["park"]["rest"]
    # отдыхают все — берём ту, что была раньше
    got = {x["id"]: x for x in scenes.ready(shots, [ago(4, "desk"), ago(3, "g2")], day)}
    assert [x["id"] for x in scenes.fresh([got["g2"], got["desk"]])] == ["desk"]


def test_no_sound_is_searched_in_a_reversed_take(monkeypatch):
    """Задом наперёд звук магнита стоит до удара: щелчок ставим по кадру, где створка легла."""
    from tests.test_live_click import _clicks, _run, _sg
    monkeypatch.setattr(seen, "takes", lambda: {"a.mov~rev.mp4": {"spans": [[0, 2, "i"], [2, 2.2, "o"], [2.2, 4, "c"]], "shut": [2.15]}})
    from audio import physics

    def never(p):
        raise AssertionError("звук перевёрнутого дубля не читаем")
    monkeypatch.setattr(physics, "load", never)
    assert _clicks(_run([_sg("a.mov~rev.mp4", 1.0, 3.0)])) == [pytest.approx(1.15)]


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="нет ffmpeg")
def test_a_big_take_is_turned_in_pieces_and_loses_no_frame(tmp_path, monkeypatch):
    src = tmp_path / "ramp.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "nullsrc=s=64x64:d=3:r=30,geq=lum='N*3-10':cb=128:cr=128",
                    "-c:v", "libx264", "-crf", "4", "-pix_fmt", "yuv420p", str(src)], check=True)
    monkeypatch.setattr(picks, "CHUNK", 64 * 64 * 3 * 30 * 0.7)
    assert len(picks._parts(src, 0.5, 2.5)) == 3
    monkeypatch.setitem(picks.VIRTUAL, "ramp.mp4~rev.mp4", {"of": "ramp.mp4", "lo": 0.5, "hi": 2.5, "hdr": False})
    out = picks.prepare("ramp.mp4~rev.mp4", src, tmp_path / "rev" / "ramp.mp4~rev.mp4")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-fps_mode", "passthrough", "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).astype(float)                                       # яркость растёт на 3 за кадр (в 0–255 — на 3,5)
    assert list(np.round((v[0] - v) / (3 * 255 / 219))) == list(range(60))                                   # каждый кадр — один раз, с конца
    assert [x.name for x in out.parent.iterdir()] == [out.name]                                              # рабочие куски убраны
