"""Дубль с настоящим замедлением (qc/seen: slow, 25.12): у фонтана чехол открывали и закрывали так быстро, что открытие
попадало на 1,5 с ролика. Снято на 60 к/с, поэтому кусок после открытия идёт вдвое медленнее своими же кадрами."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from planner import picks
from qc import inside, seen
from render import front
from tests.test_seen import index_file

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
NAME = "a.mov~slow.mp4"
T = {"who": "me", "scene": "s", "stage": {"id": "x"}, "things": 0.3, "spans": [[0, 1, "c"], [1, 2, "o"], [2, 5, "i"], [5, 6, "o"], [6, 8, "c"]],
     "shut": [6.0], "hand": [[2.5, 4.0]], "path": [[0.0, 10, 20], [2.0, 20, 40], [2.5, 30, 50], [3.0, 40, 60], [6.0, 50, 70]],
     "cuts": [{"start": 0.0, "end": 8.0}], "slow": {"from": 2.0, "to": 3.0, "speed": 0.5}}


@pytest.fixture
def slow(monkeypatch):
    d = {"a.mov": T, NAME: seen._slower(T)}
    monkeypatch.setattr(seen, "takes", lambda: d)
    return d


def test_the_take_gets_its_own_clock(slow):
    t = slow[NAME]
    assert t["spans"] == [[0, 1, "c"], [1, 2, "o"], [2, 6, "i"], [6, 7, "o"], [7, 9, "c"]]
    assert t["shut"] == [7.0] and t["hand"] == [[3.0, 5.0]] and t["cuts"] == [{"start": 0, "end": 9.0}]
    assert t["who"] == "me" and t["things"] == 0.3 and t["stage"] == {"id": "x"}
    assert [2.5, 25, 45] in t["path"] and [4.0, 40, 60] in t["path"]             # между отметками не дальше 0,75 с — иначе span их не свяжет
    assert seen.span(NAME, 2.4, 2.6)
    assert [seen.as_source(NAME, x) for x in (1.0, 2.0, 3.0, 4.0, 5.0)] == [1.0, 2.0, 2.5, 3.0, 4.0]
    assert [seen.as_take(NAME, x) for x in (1.0, 2.0, 2.5, 3.0, 4.0)] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert seen.as_source("a.mov", 2.7) == seen.as_take("a.mov", 2.7) == 2.7 and seen.slowed("a.mov") is None
    assert seen.base(NAME) == "a.mov" and seen.as_shot(NAME, 3.0, 5.0) == ("a.mov", 2.5, 4.0)


def test_a_take_can_be_slowed_twice(monkeypatch):
    """Дубль на 6 с (27.12): вдвое медленнее и открытый чехол, и закрытый — его убрали через полсекунды после щелчка."""
    t = {**T, "slow": [{"from": 6.0, "to": 6.4, "speed": 0.5}, {"from": 2.0, "to": 3.0, "speed": 0.5}]}
    monkeypatch.setattr(seen, "takes", lambda: {"a.mov": t, NAME: seen._slower(t)})
    assert seen.slowed(NAME) == ((2.0, 3.0, 0.5), (6.0, 6.4, 0.5))
    assert seen._slower(t)["spans"] == [[0, 1, "c"], [1, 2, "o"], [2, 6, "i"], [6, 7, "o"], [7, 9.4, "c"]] and seen._slower(t)["shut"] == [7.0]
    for x in (0.5, 2.0, 2.7, 3.0, 5.5, 6.0, 6.2, 6.4, 7.7):
        assert seen.as_source(NAME, seen.as_take(NAME, x)) == pytest.approx(x, abs=2e-3)
    assert [seen.as_take(NAME, x) for x in (2.5, 5.0, 6.2, 8.0)] == [3.0, 6.0, 7.4, 9.4]
    assert [seen.pace(NAME, x) for x in (1.0, 3.0, 5.0, 7.4, 8.5)] == [1.0, 0.5, 1.0, 0.5, 1.0] and seen.pace("a.mov", 3.0) == 1.0


def test_it_replaces_the_plain_take_in_the_base(slow):
    from scripts.make_videos import load_shots
    f = index_file()
    f["probe"].update(rotation=270, hdr=True)
    cfg = {**CFG, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {}}
    got, = load_shots({"files": {"ID": f}}, cfg)
    assert got["file"]["name"] == NAME and got["file"]["id"] == "ID" and got["file"]["slow_of"] == "a.mov"       # тот же дубль: память одна
    assert got["shot"]["id"] == "ID#0.00-9.00" and got["file"]["probe"]["rotation"] == 0
    assert picks.is_virtual(NAME) and picks.VIRTUAL[NAME]["slow"] == ((2.0, 3.0, 0.5),) and picks.VIRTUAL[NAME]["of"] == "a.mov"
    # запрет — в секундах исходника
    assert not load_shots({"files": {"ID": f}}, {**cfg, "exclude_ranges": {"a.mov": [[4.0, 4.2]]}})


def test_the_map_of_the_plain_take_is_enough(slow):
    from scripts.make_videos import load_shots
    cfg = {**CFG, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {}}
    got = load_shots({"files": {"ID": index_file()}}, cfg)
    mp = {"ID#0.00-8.00": {"v": inside.VERSION, "fps": 4, "a": 0.0, "st": "c" * 32, "full": [0.0] * 32, "crop": [None] * 32, "flow": [8.0] * 32}}
    assert inside.merge(got, mp) == 1
    e = got[0]["shot"]["inside"]
    assert inside.proof(e) == {"on": 2.0, "off": 6.0, "open": True} and len(e["flow"]) == 36
    assert inside.mean_flow(e, 0.0, 1.8) == 8.0 and inside.mean_flow(e, 2.3, 3.7) == 4.0                 # вдвое медленнее — вдвое тише
    calls = []
    assert inside.ensure(got, lambda n: calls.append(n), mp, None) == 0 and not calls                    # досчитывать нечего


def test_the_map_is_always_in_the_seconds_of_the_source(slow, monkeypatch):
    """27.12: новый короткий дубль система замедляет сама — карта, снятая с замедленной копии, легла бы в секунды исходника."""
    from scripts.make_videos import load_shots
    cfg = {**CFG, "owner_picks": {}, "exclude_sources": {}, "exclude_ranges": {}}
    got = load_shots({"files": {"ID": {**index_file(), "path": "папка/a.mov"}}}, cfg)
    p = seen.plain(got[0])
    assert p["shot"]["id"] == "ID#0.00-8.00" and (p["shot"]["start"], p["shot"]["end"], p["shot"]["dur"]) == (0.0, 8.0, 8.0)
    assert (p["file"]["name"], p["file"]["path"]) == ("a.mov", "папка/a.mov") and seen.plain(p) is p        # мерить есть что: настоящий файл
    asked, mp = [], {}

    def scan(src, sh, hdr, lab):                           # в исходнике до 5-й секунды тихо, дальше быстро
        ts = seen._ts(sh)
        asked.append((src, sh["start"], sh["end"]))
        return {"v": inside.VERSION, "fps": 4, "a": sh["start"], "st": "c" * len(ts), "full": [0.0] * len(ts), "crop": [None] * len(ts),
                "flow": [2.0 if t < 5 else 10.0 for t in ts]}
    monkeypatch.setattr(inside, "scan", scan)
    assert inside.ensure(got, lambda n: n, mp, None) == 1 and asked == [("a.mov", 0.0, 8.0)] and list(mp) == ["ID#0.00-8.00"]
    inside.merge(got, mp)
    e = got[0]["shot"]["inside"]
    assert inside.mean_flow(e, 4.2, 5.8) == 2.0 and inside.mean_flow(e, 6.3, 8.8) == 10.0 and inside.mean_flow(e, 2.3, 3.7) == 1.0


def test_cut_out_hands_are_found_by_the_source_seconds(slow, monkeypatch):
    rows = [f"{k:03d}" * front.COLS for k in range(80)]
    monkeypatch.setattr(front, "takes", lambda: {"a.mov": {"pieces": [["a_0.00", 0.0, 120]], "from": 0.0, "top": rows}})
    assert front.ready("a.mov", 1.0, 4.0) and front.ready(NAME, 1.0, 5.0) and not front.ready(NAME, 1.0, 5.2)
    assert front.top(NAME, 3.0) == front.top("a.mov", 2.5) and front.top(NAME, 5.0) == front.top("a.mov", 4.0)


def test_the_click_is_heard_in_the_source(slow, monkeypatch):
    from types import SimpleNamespace as NS

    from audio import live_click
    asked = []
    monkeypatch.setattr(live_click, "find", lambda path, a, b: asked.append((path, round((a + b) / 2, 3))) or 6.05)
    props = {"clips": [{"from": 0, "durationInFrames": 90, "startFrom": 0}], "fps": 30, "screens": []}
    got, unknown = live_click.closings(props, [NS(name=NAME, src_start=6.0, src_dur=3.0, reverse=False, shot_id="ID#0", slow=None)], 30, lambda n: n)
    assert asked == [("a.mov", 6.0)] and not unknown and [x["t"] for x in got] == [pytest.approx(1.05)]


def test_the_fountain_opens_within_the_first_second():
    """Открывают на 1,1–1,65 с, закрывают на 4,72: обычным ходом хук и «внутри» не помещались, и открытие ждали 1,5 с."""
    t = seen.takes()["IMG_8801.MOV~slow.mp4"]
    go, on = seen.reveal("IMG_8801.MOV~slow.mp4", 1.7)
    assert t["shut"][0] - on >= 3.6 and on - go <= 0.7 and t["stage"]["id"] == "fountain"


@pytest.fixture
def as_filmed():
    """Плавное замедление выключено: дубли идут как сняты, кроме кусков, которые замедлены в qc/seen.json."""
    seen.smooth(False)
    yield
    seen.smooth(None)


def test_a_backwards_take_can_be_slowed_too(as_filmed):
    """Белые перчатки, чёрный чехол: закрытие, пущенное задом наперёд, после раскрытия идёт вдвое медленнее."""
    n = "IMG_1393.mov~rev.mp4"
    t, plain = seen.takes()[n], seen.takes()["IMG_1393.mov"]
    (lo, hi, v), = seen.slowed(n)
    go, on = seen.reveal(n, 2.5)
    assert v == 0.5 and lo == pytest.approx(on) and hi - lo == pytest.approx(0.8)
    for x in (1.2, 2.4, 2.8, 3.2, 4.1, 5.5):
        assert seen.as_source(n, seen.as_take(n, x)) == pytest.approx(x, abs=2e-3)
    assert seen.as_source(n, 0.0) == pytest.approx(5.7) and seen.as_take(n, 1.0) == pytest.approx(t["cuts"][0]["end"], abs=2e-3)
    assert seen.as_shot(n, 1.0, 2.0) == ("IMG_1393.mov", 3.7, 4.7) and plain["spans"][0][2] == "i"
    assert "".join(c for *_, c in t["spans"]) == "coi" and seen.states(n, [0.5, 2.0, 3.0, 5.4]) == "coii"


@pytest.fixture
def eased():
    """Плавное замедление включено — как в пробе (владелец 01.01 «Делай 3,4 пункт»)."""
    seen.smooth(True)
    yield seen.takes()
    seen.smooth(None)


def test_the_slow_down_is_on_since_the_owner_said_so():
    """Владелец 01.01 посмотрел пробу: «Включить замедление». Выключить — config.slowmo.smooth: false, тогда дубли идут как сняты."""
    assert CFG["slowmo"]["smooth"] is True and seen.easing()
    assert "IMG_1278.mov~slow.mp4" in seen.takes()
    seen.smooth(False)
    try:
        assert {n for n in seen.takes() if seen.SLOW in n} == {"IMG_2081.MOV~slow.mp4", "IMG_8801.MOV~slow.mp4"}
    finally:
        seen.smooth(None)


def test_the_opening_and_the_fall_of_the_lid_ease_in_and_out(eased):
    names = [n for n in eased if seen.slowed(n)]
    assert len(names) >= 11 and not any("-674" in n or "7027" in n for n in names)        # снято на 30 к/с — как снято
    for n in names:
        raw = lambda x: seen._sooner(x, seen.slowed(n))                                # noqa: E731
        end = eased[n]["spans"][-1][1]
        pace = [round((raw(t + .02) - raw(t)) / .02, 3) for t in (k * .02 for k in range(int(end / .02) - 2))]
        assert min(pace) >= 0.49, n                                                     # вдвое, не больше: каждый кадр настоящий
        assert max(abs(a - b) for a, b in zip(pace, pace[1:])) <= 0.4, n                # скорость меняется плавно, а не рывком
        for x in (0.7, 1.9, 3.3, 4.6):
            assert seen.as_source(n, seen.as_take(n, x)) == pytest.approx(x, abs=3e-3)


@pytest.mark.parametrize("name", ["IMG_2007.MOV", "IMG_2012.MOV"])
def test_slow_when_it_opens_and_sharp_when_it_clicks(eased, name):
    plain, lazy = eased[name], f"{name}{seen.SLOW}.mp4"
    on, shut = next(a for a, b, c in plain["spans"] if c == "i"), plain["shut"][0]
    at = lambda x: seen.pace(lazy, seen.as_take(lazy, x) + 1e-3)                         # noqa: E731
    assert at(on + 0.1) == 0.5 and at(shut - 0.2) == 0.5                                # раскрылся и падает — медленно
    assert at(on - 0.5) == at(on + 1.0) == at(shut - 0.7) == at(shut + 0.02) == at(shut + 0.5) == 1.0         # щелчок — обычным ходом
    assert eased[lazy]["shut"] == [pytest.approx(seen.as_take(lazy, shut), abs=2e-3)]
    assert 0.8 <= eased[lazy]["spans"][-1][1] - plain["spans"][-1][1] <= 1.2             # история длиннее всего на секунду


def test_the_lid_that_is_pressed_for_long_falls_as_filmed(eased):
    """Проба 1.01: в перчатках створка ложится за полсекунды до щелчка — замедлялось то, как её прижимают, и кадр стоял."""
    pace = lambda n, x: seen.pace(f"{n}{seen.SLOW}.mp4", seen.as_take(f"{n}{seen.SLOW}.mp4", x) + 1e-3)        # noqa: E731
    gloves, desk = eased["IMG_1278.mov"], eased["IMG_1955.mov"]
    (a, b), t = gloves["lid"][0], gloves["shut"][0]
    assert t - b > seen.PRESS_S and {pace("IMG_1278.mov", a + k * (t - a) / 20) for k in range(21)} == {1.0}
    (a, b), t = desk["lid"][0], desk["shut"][0]
    assert t - b <= seen.PRESS_S and pace("IMG_1955.mov", (a + b) / 2) == 0.5 and pace("IMG_1955.mov", t - 0.05) == 1.0


def test_the_closing_shows_the_lid_and_not_how_it_is_pressed(eased, monkeypatch):
    """Кусок закрытия начинается, пока створка ещё падает, — если до щелчка её потом прижимают."""
    from planner import story
    name = f"IMG_1278.mov{seen.SLOW}.mp4"
    t = eased[name]["shut"][0]
    a, b = seen.falls(name, t)
    assert a < b < t and seen.falls(f"IMG_2012.MOV{seen.SLOW}.mp4", eased[f"IMG_2012.MOV{seen.SLOW}.mp4"]["shut"][0]) is None
    monkeypatch.setattr(story, "shuts", lambda s: [t])
    monkeypatch.setattr(story, "_in", lambda *x: True)
    monkeypatch.setattr(story, "_true", lambda *x: True)
    monkeypatch.setattr(story, "_states", lambda s, x, d: "".join(seen.letter(name, x + k * 0.1) or "c" for k in range(max(1, int(d / 0.1)))))
    s, text = {"file": {"name": name}, "shot": {"id": "x"}}, {"n": 3, "screen_text": "Slim when closed."}
    best = story._closings(text, s, 1.92, 0.48, True)[0]
    assert best[1] < b - 0.3                                  # видно, как она ложится
    seen.smooth(False)
    assert seen.falls("IMG_1278.mov", 4.76) is None           # выключено — ролики дня режутся как раньше


def test_a_slowed_opening_still_counts_as_motion(eased):
    """Машина 1.01: раскрытие вдвое медленнее «стояло» для ворот движения, хук начинался раньше, и чехол раскрывался на склейке."""
    name = "IMG_2150.MOV~rev.mp4"
    t, of = eased[name], eased["IMG_2150.MOV"]
    shot = {"id": "ID~rev#0", "start": 0.0, "end": t["spans"][-1][1], "dur": t["spans"][-1][1]}
    s = {"file": {"name": name, "id": "ID~rev", "reverse_of": "IMG_2150.MOV"}, "shot": shot}
    n = int(of["dur"] * inside.FPS)
    mp = {"ID#0": {"v": inside.VERSION, "fps": inside.FPS, "a": 0.0, "st": "c" * n, "full": [0.0] * n, "crop": [None] * n, "flow": [6.0] * n}}
    assert inside.merge([s], mp) == 1
    go, on = seen.reveal(name, next(a for a, b, c in t["spans"] if c == "i"))
    assert inside.mean_flow(shot["inside"], on, on + 1.0) == pytest.approx(3.0, abs=0.3)          # на экране — вдвое тише
    assert inside.hook_flow(shot, go, 1.9) == pytest.approx(6.0, abs=0.3)                       # снято живо — это не «хук без движения»


def test_trial_asks_for_the_slow_down():
    from planner import trial
    assert trial.parse("try:softtouch@gloves:calm:smooth") == {"smooth": True, "bank": "softtouch", "scene": "gloves", "tracks": ["calm"]}
    assert "smooth" not in trial.parse("try:softtouch@gloves:calm") and trial.parse("try:softtouch:smooth")["tracks"] == ["calm", "medium", "energetic"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_eased_frames_keep_their_order_and_number(tmp_path, monkeypatch):
    src = tmp_path / "a.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=60:d=4", "-pix_fmt", "yuv420p", str(src)], check=True)
    s = seen.ramps(seen.ease({"spans": [[0, .8, "c"], [.8, 1.2, "o"], [1.2, 2.4, "i"], [2.4, 3.2, "o"], [3.2, 4, "c"]], "shut": [3.3]}))
    monkeypatch.setitem(picks.VIRTUAL, NAME, {"of": "a.mov", "lo": 0.0, "hi": 4.0, "hdr": False, "slow": s})
    out = picks.prepare(NAME, src, tmp_path / "rev" / NAME)
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(out)],
                       capture_output=True, text=True, check=True).stdout.split()
    ts = sorted(float(x.strip(",")) for x in q)
    step = [b - a for a, b in zip(ts, ts[1:])]
    assert len(ts) == 240 and ts[-1] == pytest.approx(seen._later(4 - 1 / 60, s), abs=0.02)
    assert min(step) >= 1 / 60 - 0.002 and max(step) <= 1 / 30 + 0.002                  # ролику 30 к/с хватает настоящих кадров


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
@pytest.mark.parametrize("name", [NAME, "a.mov~rev.mp4"])
def test_frames_are_real_and_only_their_time_changes(tmp_path, monkeypatch, name):
    src = tmp_path / "a.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=60:d=3", "-pix_fmt", "yuv420p", str(src)], check=True)
    monkeypatch.setitem(picks.VIRTUAL, name, {"of": "a.mov", "lo": 0.0, "hi": 3.0, "hdr": False, "slow": ((0.4, 0.6, 0.5), (1.0, 1.8, 0.5))})
    out = picks.prepare(name, src, tmp_path / "rev" / name)
    assert [p.name for p in out.parent.iterdir()] == [name]                                    # рабочих файлов не осталось
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(out)],
                       capture_output=True, text=True, check=True).stdout.split()
    ts = sorted(float(x.strip(",")) for x in q)
    step = [round(b - a, 3) for a, b in zip(ts, ts[1:])]
    assert len(ts) == 180 and ts[-1] == pytest.approx(4.0 - 1 / 60, abs=0.02)                 # ни одного лишнего кадра
    for k, x in {10: 60, 30: 30, 45: 60, 90: 30, 170: 60}.items():
        assert step[k] == pytest.approx(1 / x, abs=0.002), k


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_slowing_down_does_not_recode_the_pictures(tmp_path, monkeypatch):
    """Проба 1.01: 4K пережималось по десять минут на дубль, два дубля из трёх падали по времени."""
    src = tmp_path / "a.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=108x192:r=60:d=2", "-c:v", "libx264", "-bf", "3", "-g", "60",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    monkeypatch.setitem(picks.VIRTUAL, NAME, {"of": "a.mov", "lo": 0.0, "hi": 2.0, "hdr": False, "slow": ((0.5, 1.0, 0.5),)})
    out = picks.prepare(NAME, src, tmp_path / "rev" / NAME)

    def look(f, *a):
        return subprocess.run(["ffmpeg", "-v", "error", *a, "-i", str(f), "-fps_mode", "passthrough", "-f", "framemd5", "-"],
                              capture_output=True, text=True, check=True).stdout.splitlines()
    pics = [[x.split(",")[-1] for x in look(f) if not x.startswith("#")] for f in (src, out)]
    assert pics[0] == pics[1] and len(pics[0]) == 120
    at = [x.split(",")[-1] for x in look(out, "-ss", "1.0", "-t", "0.02") if not x.startswith("#")]      # нарезка с середины дубля
    assert at and at[0] == pics[0][45]


def test_a_copy_slowed_in_another_way_is_kept_apart(tmp_path, monkeypatch):
    """Кэш исходников общий: плавно замедленный в пробе дубль не должен попасть в ролик дня под тем же именем."""
    v = {"of": "a.mov", "lo": 0.0, "hi": 4.0, "hdr": False}
    at = []
    for slow in (((1.0, 2.0, 0.5),), ((0.9, 1.0, 0.8), (1.0, 2.0, 0.5)), ((1.0, 2.0, 0.5),)):
        monkeypatch.setitem(picks.VIRTUAL, NAME, {**v, "slow": slow})
        at.append(picks.place(NAME, tmp_path))
    assert at[0] == at[2] != at[1] and {x.name for x in at} == {NAME}
