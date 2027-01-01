"""Владелец 31.12 о метке ИИ: «Живой голос, без метки». Строки начитывает человек, система находит их в записи сама."""
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pytest

from agents import bank, critic, writer
from audio import live_voice as live, physics
from planner import voice

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ITEMS = bank.items()
E = {e["id"]: e for e in ITEMS}
CFG["voice"]["engine"] = "live"          # ИИ-голос — tests/test_voice
CFG["agents"]["bank"]["problem_every"] = 0          # здесь — только очередь голоса; «каждый второй с проблемы» — tests/test_bank
DAY = dt.date(2027, 1, 20)
ST = voice.settings(CFG)


def said(*texts, step=2.0, dur=1.2):
    return [{"t": t, "a": round(1 + k * step, 2), "b": round(1 + k * step + dur, 2)} for k, t in enumerate(texts)]


def three(e, inside="inside"):
    return [e["hook"], e[inside], e["end"]]


def index(*ids, name="rec.m4a", time="2027-01-02"):
    lines = live.match(said(*[t for i in ids for t in three(E[i])]), live.lines_of(ITEMS))
    return {"files": {name: {"time": time, "lines": lines}}}


@pytest.fixture(autouse=True)
def clean():
    live.use(None)
    yield
    live.use(None)


# ---------------------------------------------------------------- строки в записи
def test_lines_are_found_by_words_not_by_order():
    got = live.match(said("Hello, one two.", "Now you do!", "Slim, magnetic, good-looking.", "a condom case", "Yes. Holds 2."), live.lines_of(ITEMS))
    assert {"now you do", "slim magnetic good looking", "a condom case", "yes holds two"} == set(got)
    assert got["now you do"] == [[3.0, 4.2]]


def test_a_line_said_in_pieces_is_one_line_and_its_piece_is_not_another():
    """«A condom case? Really?» — вопрос: его кусок не годится как ответ «A condom case.»."""
    got = live.match(said("A condom case?", "Really?", "A condom case.", step=1.6), live.lines_of(ITEMS))
    assert got == {"a condom case really": [[1.0, 3.8]], "a condom case": [[4.2, 5.4]]}
    far = live.match(said("A condom case?", "Really?", step=4.0), live.lines_of(ITEMS))
    assert set(far) == {"a condom case"}                                                      # пауза в три секунды — уже не одна строка


def test_the_last_try_wins_and_each_video_gets_its_own_answer():
    a, b = E["didntknow"], E["guess"]
    heard = said("Guess what", *three(b), *three(a), a["end"])
    at = live.match(heard, live.lines_of(ITEMS))
    hooks = {live.key(e["hook"]) for e in ITEMS}
    assert [p[0] for p in live.pick(at, three(b), hooks)] == [3.0, 5.0, 7.0]
    assert [p[0] for p in live.pick(at, three(a), hooks)] == [9.0, 11.0, 15.0]                # развязку сказали ещё раз — берём второй


def test_one_voice_per_video_and_the_newest_recording():
    one, two = index("guess", name="a.m4a", time="2027-01-02"), index("guess", name="b.m4a", time="2027-01-05")
    live.use({"files": {**one["files"], **two["files"]}})
    assert live.source(three(E["guess"])) == "b.m4a"
    half = index("guess", name="c.m4a", time="2027-01-09")
    del half["files"]["c.m4a"]["lines"][live.key(E["guess"]["end"])]
    live.use({"files": {**one["files"], **half["files"]}})
    assert live.source(three(E["guess"])) == "a.m4a" and not live.recorded(E["didntknow"])    # из двух файлов голос не собираем


# ---------------------------------------------------------------- звук
def tone(spans, total, noise=0.003):
    sr = physics.SR
    x = np.random.default_rng(1).normal(0, noise, int(total * sr))
    for a, b in spans:
        t = np.arange(int((b - a) * sr)) / sr
        x[int(a * sr):int(a * sr) + len(t)] += 0.2 * np.sin(2 * np.pi * 180 * t)
    return x


def test_phrases_are_cut_at_the_silence():
    spans = [(0.6, 1.5), (1.62, 2.4), (3.0, 3.9), (5.0, 5.03)]                               # 0.12 с тишины — ещё одна фраза, 0.03 с — стук
    x = tone(spans, 6)
    got = live.phrases(x)
    assert len(got) == 2 and np.allclose(got, [[0.55, 2.48], [2.95, 3.98]], atol=0.05)
    y = live.cut(x, *got[1])
    assert abs(len(y) / physics.SR - 1.03) < 0.06 and abs(y[0]) < 1e-6 and abs(y[-1]) < 1e-6
    assert live.quality(x, got)["over_noise_db"] > 25 and live.phrases(tone([], 4)) == [] and live.phrases(np.zeros(100)) == []


class Disk:
    def __init__(self, files=()):
        self.files, self.json, self.asked, self.name = list(files), {}, [], "Voice"

    def list_files(self, folder, missing_ok=False):
        assert missing_ok
        return self.files if folder == self.name else []

    def list_dirs(self, folder):
        return ["Music", self.name] if folder == "" else []

    def download(self, folder, name, dest, file_id=None):
        assert folder == self.name
        self.asked.append(name)
        return dest

    def read_json(self, p, d=None):
        return json.loads(json.dumps(self.json.get(p, d)))

    def write_json(self, p, x):
        assert p.startswith("_autoedit_state/")                                               # папку владельца только читаем
        self.json[p] = json.loads(json.dumps(x))


def test_a_recording_is_listened_to_once(monkeypatch):
    monkeypatch.setattr(live, "pcm", lambda path, *a, **k: tone([(1, 2)], 4))
    f = {"Name": "New Recording 7.M4A", "Size": 10, "ModTime": "2027-01-02", "ID": "x"}
    d, log = Disk([f, {"Name": "notes.txt", "Size": 1, "ModTime": "2027-01-02", "ID": "y"}]), []
    listen = lambda x, spans: said(*three(E["guess"]))                                        # noqa: E731
    live.sync(d, CFG, ITEMS, log.append, listen)
    assert live.recorded(E["guess"]) and d.asked == [f["Name"]] and "строк найдено: 3" in log[0]
    live.sync(d, CFG, ITEMS, log.append, listen)
    assert d.asked == [f["Name"]]                                                             # второй раз не качаем и не слушаем
    live.use(None)
    live.load(d, CFG)
    assert live.recorded(E["guess"])
    d.files = [{**f, "Size": 11}]                                                             # запись заменили — слушаем заново
    live.sync(d, CFG, ITEMS, log.append, listen)
    assert len(d.asked) == 2


@pytest.mark.parametrize("name", ["voice", "VOICE", "Голос"])
def test_the_folder_may_be_spelled_differently(monkeypatch, name):
    monkeypatch.setattr(live, "pcm", lambda path, *a, **k: tone([(1, 2)], 4))
    d = Disk([{"Name": "a.m4a", "Size": 10, "ModTime": "2027-01-02", "ID": "x"}])
    d.name = name
    live.sync(d, CFG, ITEMS, lambda m: None, lambda x, spans: said(*three(E["guess"])))
    assert live.recorded(E["guess"]) and d.asked == ["a.m4a"]
    live.speaker(d, CFG, three(E["guess"]))(E["guess"]["hook"])                               # и звук берём из неё же
    assert d.asked == ["a.m4a"] * 2


def test_the_last_words_come_from_the_same_recording(monkeypatch):
    """Владелец 31.12: «пусть под конец голос говорит "link in bio"» — призыв ищем в той же записи; нет его — три фразы."""
    monkeypatch.setattr(live, "fetch", lambda drive, cfg, name: np.arange(60 * physics.SR) / physics.SR)
    monkeypatch.setattr(live, "cut", lambda x, a, b: a)
    a, b, last = E["guess"], E["didntknow"], CFG["voice"]["cta"]
    heard = said(*three(a), "Link in bio", *three(b), "link in bio.")
    lines = [*live.lines_of(ITEMS), live.cta(CFG)]
    live.use({"files": {"a.m4a": {"time": "1", "lines": live.match(heard, lines)}}})
    assert [live.speaker(None, CFG, three(e))(last) for e in (a, b)] == [7.0, 15.0]           # у каждого ролика — свой раз
    live.use({"files": {"a.m4a": {"time": "1", "lines": live.match(said(*three(b), *three(a), "Link in bio"), lines)}}})
    assert live.speaker(None, CFG, three(b))(last) == 13.0                                    # сказали один раз — он на все ролики
    live.use(index("guess"))
    take = voice.Take(three(a), ST, live.speaker(None, CFG, three(a)))
    assert take.last(1.0) is None and take.at(1.0) == [1.0, 3.0, 5.0]


def test_a_broken_file_or_no_folder_does_not_stop_the_day(monkeypatch):
    def broken(*a, **k):
        raise OSError("не звук")
    monkeypatch.setattr(live, "pcm", broken)
    log = []
    live.sync(Disk([{"Name": "a.mp3", "Size": 1, "ModTime": "x", "ID": "y"}]), CFG, ITEMS, log.append)
    assert "не разобран" in log[0] and not live.recorded(E["guess"])
    live.sync(Disk(), CFG, ITEMS, log.append)
    assert len(log) == 1


# ---------------------------------------------------------------- кому голос и метка
def script(i, inside="inside", **k):
    return {"id": f"2027-01-20_bank_{i}_black", "bank": i, "beats": [{"on_screen": t} for t in three(E[i], inside)], **k}


def test_only_recorded_texts_get_a_voice():
    assert voice.live(ST) and ST["name"] == "live"
    assert voice.decide(script("guess"), ST, set(), DAY) == (False, "живым голосом этот текст не начитан")
    live.use(index("guess"))
    assert voice.decide(script("guess"), ST, set(), DAY)[0]
    assert not voice.decide({**script("guess"), "bank": None}, ST, set(), DAY)[0]             # сценарий сценариста никто не читал
    assert not voice.decide(script("guess"), ST, {"2027-01-19"}, DAY)[0]                      # не два дня подряд
    assert not voice.decide(script("guess", voice={"ban": True}), ST, set(), DAY)[0]
    assert not voice.needed(script("guess", voice={"fit": 3}), ST)                            # движок ИИ не ставим
    take, _ = voice.cast(script("guess"), {**ST, "speaker": lambda lines: lambda t, n, v: np.ones(int(physics.SR / v))}, set(), DAY)
    assert take.lens(1.0) == [1.0] * 3 and take.lens(1.12)[0] < 0.9


def test_recorded_texts_go_first_only_when_the_voice_has_a_day():
    live.use(index("tomyself", "guess"))
    first = lambda days: [e["id"] for e in bank.queue({}, DAY, days, CFG)]                    # noqa: E731
    yesterday = [{"date": "2027-01-19", "voice": [{"on": True}]}]
    assert set(first([])[:2]) == {"tomyself", "guess"} and set(first(yesterday)[-2:]) == {"tomyself", "guess"}
    live.use(None)
    assert [e["id"] for e in bank.queue({}, DAY, [], CFG)] == [e["id"] for e in bank.queue({}, DAY)]


def test_the_label_is_only_for_a_machine_voice():
    assert not voice.synthetic({"on": True, "name": "live"}) and voice.synthetic({"on": True, "name": "af_heart"})
    assert not voice.synthetic({"on": False}) and not voice.synthetic(None)
    assert "живой" in voice.line({"on": True, "name": "live", "why": "-"})
    from planner import release
    src = (ROOT / "scripts/make_videos.py").read_text(encoding="utf-8")
    assert src.count("voice_mod.label(") == 2 and "voice_mod.LABEL" not in src and "voice.label(" in Path(release.__file__).read_text(encoding="utf-8")


def test_the_owner_decides_about_the_label():
    """01.01: «Включи тот голос, который был до этого. Просто я не буду ставить ИИ метку»."""
    real = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    ai, man = {"on": True, "name": "af_heart"}, {"on": True, "name": "live"}
    assert real["voice"]["enabled"] and not voice.live(voice.settings(real)) and voice.settings(real)["name"] == "af_heart"
    assert real["voice"]["label"] is False and voice.label(real, ai) == ""
    on = {**real, "voice": {k: x for k, x in real["voice"].items() if k != "label"}}                # не сказано — метка нужна
    assert voice.label(on, ai) == voice.LABEL and voice.label(on, man) == voice.label(on, {"on": False}) == voice.label(on, None) == ""
    assert "af_heart" in voice.line({**ai, "why": "-"})                         # в отчёте голос назван, как есть


def test_agents_are_not_asked_about_a_voice_they_cannot_give():
    assert not critic.voiced(CFG)
    assert "voice" not in writer.schema(CFG)["properties"]["candidates"]["items"]["properties"]
    assert critic.voiced({**CFG, "voice": {**CFG["voice"], "engine": "kokoro"}})
