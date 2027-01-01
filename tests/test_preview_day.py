"""Превью будущего дня собирается с той памятью, что будет в его утро (24.12: превью на 29-е взяло чужой дубль — свой «отдыхал»
после фильма того же дня, а к 29-му отдохнул бы; владелец увидел бы одно, а вышло бы другое)."""
import datetime as dt
import json
from pathlib import Path

from agents import bank, evening
from planner import release
from scripts import make_videos as mv

CFG = {"drive": {"state": "st"}, "releases": {}}
SHOTS = [{"file": {"id": n[0], "name": n}, "shot": {"id": f"{n[0]}#1", "vision": {"color": c, "world": "w"}}, "start": 0.0, "end": 9.0}
         for n, c in (("A.MOV", "cognac"), ("B.MOV", "black"))]
D = dt.date


class Disk:
    def __init__(self, **chosen):
        self.files, self.asked = {f"st/agents/chosen/{k}.json": {"script": v} for k, v in chosen.items()}, []

    def read_json(self, p, default=None):
        self.asked.append(p)
        return self.files.get(p, default)

    def list_files(self, folder, missing_ok=False):
        return [{"Name": p.rsplit("/", 1)[1]} for p in self.files if p.rsplit("/", 1)[0] == folder]

    def write_json(self, p, d):
        self.files[p] = json.loads(json.dumps(d))


def _sc(take, name, act=False):
    return {"id": name, "take": [take], "act3d": act}


def test_the_day_is_read_from_the_command():
    assert mv.preview_day("agents:2026-12-29") == D(2026, 12, 29)
    for x in ("agents", "agents:", "agents:завтра", "agents/scripts/trial.json", "xmas:2026-12-19:x19a", None):
        assert mv.preview_day(x) is None


def test_a_video_for_today_knows_its_neighbours_too():
    """31.12: ролик на сегодня взял песню, которая уже стояла на 1 января."""
    d = D(2026, 12, 31)
    assert mv.shown_on(D(2027, 1, 2), d, False) == D(2027, 1, 2) and mv.shown_on(d, d, False) == d
    assert mv.shown_on(None, d, True) == d                                 # ролик дня
    assert mv.shown_on(None, d, False) is None and mv.shown_on(D(2026, 12, 30), d, False) is None


def test_memory_has_what_comes_out_before_that_day():
    disk = Disk(**{"2026-12-27": _sc("A.MOV", "n_cognac"), "2026-12-28": _sc("B.MOV", "b_black", "sc_st_lid"), "2026-12-29": _sc("A.MOV", "o_cognac")})
    was = [{"date": "2026-12-24", "first_shots": ["A#1"]}]
    got = evening.by_morning(disk, CFG, was, {}, SHOTS, D(2026, 12, 24), D(2026, 12, 29))
    assert [d["date"] for d in got] == ["2026-12-24", "2026-12-27", "2026-12-28"]                # сам день — не память
    assert got[0] == was[0] and got[2]["first_shots"] == ["B#1"] and got[2]["scenes3d"] == ["sc_st_lid"]
    assert was == [{"date": "2026-12-24", "first_shots": ["A#1"]}]                              # прежний список не тронут
    # сценарий, который сейчас меняют, прежним в память не идёт
    assert [d["date"] for d in evening.by_morning(disk, CFG, was, {}, SHOTS, D(2026, 12, 24), D(2026, 12, 29), skip=[D(2026, 12, 28)])] \
        == ["2026-12-24", "2026-12-27"]


def test_previews_of_neighbour_days_do_not_look_alike():
    """Превью на 28 и 29 декабря взяли одну песню, на 29 и 30 — один 3D-переход: о соседнем дне был известен только дубль."""
    disk = Disk(**{"2026-12-28": _sc("B.MOV", "b_black"), "2026-12-29": _sc("A.MOV", "o_cognac")})
    seen = {"first_shots": ["B#1"], "tr3d": ["tr_cards"], "music": [{"track": "x.mp3", "start": 9.0}]}
    for n, sid, one in ((9, "b_black", seen), (41, "b_black", {**seen, "tr3d": ["tr_slam"]}), (42, "other_black", {"tr3d": ["tr_fly"]})):
        release.keep(disk, CFG, D(2026, 12, 28), f"_agents_TEST/{n}", {"script_id": sid}, one)
    got = evening.by_morning(disk, CFG, [], {}, SHOTS, D(2026, 12, 24), D(2026, 12, 30))
    assert [d["date"] for d in got] == ["2026-12-28", "2026-12-29"]
    assert got[0]["tr3d"] == ["tr_slam"] and got[0]["music"] == seen["music"]                   # последнее превью этого сценария
    assert got[1]["tr3d"] == [] and got[1]["first_shots"] == ["A#1"]                            # превью нет — известен только дубль
    disk.list_files = lambda *a, **k: 1 / 0
    assert len(evening.by_morning(disk, CFG, [], {}, SHOTS, D(2026, 12, 24), D(2026, 12, 30))) == 2


def test_a_preview_leaves_the_same_record_as_a_real_video():
    """Превью в общую память не пишет, но кладёт рядом ту же запись, что и ролик дня, — с неё оно и выйдет в свой день."""
    text = (Path(__file__).resolve().parent.parent / "scripts" / "make_videos.py").read_text(encoding="utf-8")
    at = text.index('elif pv_day and folder == "_agents_TEST":')
    assert "day_record(results)" in text[at - 400:at] and "release_mod.keep(" in text[at:at + 500] and "day_record([r])" in text[at:at + 500]


def test_the_real_video_of_a_day_wins_over_its_plan():
    disk = Disk(**{"2026-12-27": _sc("A.MOV", "n_cognac")})
    real = [{"date": "2026-12-27", "first_shots": ["B#1"], "tr3d": ["tr_fly"]}]
    assert evening.by_morning(disk, CFG, real, {}, SHOTS, D(2026, 12, 27), D(2026, 12, 28)) == real


def test_planned_films_are_in_the_memory_too():
    cfg = {**CFG, "releases": {"2026-12-25": "pocket"}}
    got = evening.by_morning(Disk(), cfg, [], {}, [], D(2026, 12, 24), D(2026, 12, 27))
    assert [d["date"] for d in got] == ["2026-12-25"] and got[0]["film"] == "pocket"
    assert release.ahead(cfg, got, {}, [], D(2026, 12, 27)) == []                                 # второй раз фильм не добавится


def test_what_comes_out_right_after_is_remembered_too():
    """25.12: ролик на 5 января собирали, когда 6, 7 и 8 января уже стояли. Без их записей он мог взять песню и 3D-сцену шестого."""
    pv = lambda n: f"_agents_TEST/{n}"                                                                 # noqa: E731
    disk, day = Disk(), D(2027, 1, 5)
    cfg = {"drive": {"state": "st", "done": "Done"}, "releases": {"2027-01-04": pv(4), "2027-01-06": pv(6), "2027-01-08": pv(8), "2027-01-20": pv(20)}}
    for n in (4, 6, 8, 20):
        release.keep(disk, cfg, D(2027, 1, n), pv(n), {"publish": True, "duration_s": 9.0, "files": {}, "captions": {}},
                     {"tracks": [f"{n}.mp3"], "scenes3d": [f"sc_{n}"], "caption_texts": [{}], "hooks": [f"2027-01-0{n}_bank_joke{n}_cognac:hook"]})
    got = evening.by_morning(disk, cfg, [], {}, SHOTS, D(2027, 1, 4), day)
    assert [(d["date"], d.get("after"), d["tracks"]) for d in got] == [
        ("2026-12-21", "2027-01-20", ["20.mp3"]),                          # и через две недели: 29 декабря и 6 января взяли одну песню (26.12)
        ("2027-01-02", "2027-01-08", ["8.mp3"]), ("2027-01-04", "2027-01-06", ["6.mp3"]), ("2027-01-04", None, ["4.mp3"])]        # вчерашний — последним
    assert release.ahead(cfg, got, {}, SHOTS, day, disk) == []                                                                   # второй раз не добавится
    assert set(bank.shown(got, day)) == {"joke4", "joke6", "joke8", "joke20"}
    # по цвету и формату соседний день узнают из его записи, а не из старого сценария: план дней 25.12 сдвинулся
    state = {"archive": [], "used": {"days": got}}
    assert evening.beside(state, day, {"2027-01-06": {"script": {"color": "black"}}, "2027-01-04": {"script": {"color": "black"}}}) is state
    assert "near" in evening.beside({**state, "used": {"days": got[:2]}}, day, {"2027-01-04": {"script": {"color": "black"}}})


def test_a_planned_day_does_not_count_as_a_transition():
    """Каким будет 3D-переход запланированного дня, неизвестно: не «пролёт» и не «три дня подряд»."""
    from planner import tr3d
    days = [evening.as_shown(_sc("A.MOV", "n_cognac"), SHOTS, D(2026, 12, 25 + k)) for k in range(3)]
    assert tr3d.history(days) == [[], [], []] and not tr3d.resting(tr3d.history(days))


def test_a_hand_pick_knows_the_scripts_picked_before(monkeypatch):
    """Сценарии выбраны в два захода: второй видит дубли первого."""
    today = dt.datetime.now(dt.timezone.utc).date()
    a, b = today + dt.timedelta(days=2), today + dt.timedelta(days=3)
    disk, seen = Disk(**{a.isoformat(): _sc("A.MOV", "n_cognac"), b.isoformat(): _sc("B.MOV", "old_black")}), {}
    monkeypatch.setattr(evening, "load_state", lambda *_: {"shots": SHOTS, "used": {"days": []}, "archive": [], "bank": {}})

    def choose(cfg, state, day, name, scene=None):
        seen["days"] = state["used"]["days"]
        return {"id": f"{day}_bank_{name}_black", "bank": name, "color": "black", "beats": [{"on_screen": "One."}], "take": ["B.MOV"]}
    monkeypatch.setattr(bank, "choose", choose)
    log = evening.pick(disk, CFG, [(b, "nice", None)])
    assert log[0].startswith("✅") and [d["date"] for d in seen["days"]] == [a.isoformat()] and seen["days"][0]["first_shots"] == ["A#1"]


def test_every_memory_window_of_the_edit_uses_that_day():
    """Окна памяти («3 дня», «2 дня», «неделя», одна история) считаются от дня превью, а не от даты запуска."""
    code = Path(mv.__file__).read_text(encoding="utf-8")
    head = code.index("seen_on = now.date()")
    rest = code[head + 30:]
    assert "now - dt.timedelta(days=" not in rest and rest.count("seen_on - dt.timedelta(days=") == 3
    assert "seen_on, shots))" in rest[rest.index("story_mod.memory("):][:80]


def test_a_new_build_waiting_for_its_line_is_a_neighbour_too(capsys):
    """26.12: новые тексты на две недели вперёд, сборки идут подряд, а в releases на соседние дни ещё прежние ролики. Следующая
    сборка знала только их — и могла взять песню только что собранного соседа."""
    pv = lambda n: f"_agents_TEST/{n}"                                                                 # noqa: E731
    disk, day = Disk(), D(2027, 1, 2)
    cfg = {"drive": {"state": "st", "done": "Done"}, "releases": {"2026-12-30": pv(63), "2027-01-01": pv(60), "2027-01-05": pv(72)}}
    row = {"publish": True, "duration_s": 9.0, "files": {}, "captions": {}}
    for date, n in (("2026-12-30", 63), ("2026-12-30", 41), ("2026-12-30", 74), ("2027-01-01", 60), ("2027-01-05", 72), ("2027-01-05", 76)):
        release.keep(disk, cfg, D.fromisoformat(date), pv(n), row, {"tracks": [f"{n}.mp3"], "caption_texts": [{}]})
    disk.asked.clear()
    got = evening.by_morning(disk, cfg, [], {}, SHOTS, D(2026, 12, 30), day)
    assert [(d["date"], d.get("after"), d["tracks"]) for d in got] == [
        ("2026-12-30", "2027-01-05", ["72.mp3"]), ("2026-12-30", "2027-01-05", ["76.mp3"]),
        ("2026-12-30", None, ["63.mp3"]), ("2026-12-30", None, ["74.mp3"]), ("2027-01-01", None, ["60.mp3"])]        # назначенный и собранный ему на смену
    assert sum("previews" in p for p in disk.asked) == 5                                          # проба 41 старее назначенной — её не читаем
    assert release.ahead(cfg, got, {}, SHOTS, day, disk) == []                                    # второй раз не добавятся
    disk.files["st/previews/2027-01-05_76.json"] = {"made": pv(76)}                               # запись испорчена — сборка идёт дальше
    assert len(evening.by_morning(disk, cfg, [], {}, SHOTS, D(2026, 12, 30), day)) == 4 and "2027-01-05" in capsys.readouterr().out


def test_the_neighbours_come_in_one_request(capsys):
    """26.12: записи о соседних днях читались по одной — 160 с в начале каждой сборки. Одной командой приходит то же самое."""
    pv = lambda n: f"_agents_TEST/{n}"                                                                 # noqa: E731
    cfg = {"drive": {"state": "st", "done": "Done"}, "releases": {"2026-12-31": pv(61), "2027-01-01": pv(60), "2027-01-05": pv(72)}}
    row = {"publish": True, "duration_s": 9.0, "files": {}, "captions": {}, "script_id": "b_black"}
    one, two = (Disk(**{"2027-01-02": _sc("B.MOV", "b_black")}) for _ in range(2))
    for d in (one, two):
        for date, n in (("2026-12-31", 61), ("2027-01-01", 60), ("2027-01-01", 74), ("2027-01-02", 55), ("2027-01-05", 72)):
            release.keep(d, cfg, D.fromisoformat(date), pv(n), row, {"tracks": [f"{n}.mp3"], "caption_texts": [{}]})
    calls = []

    def all_at_once(folder, dest, include):
        calls.append((folder, include))
        for p, x in two.files.items():
            if p.rsplit("/", 1)[0] == folder:
                (dest / p.rsplit("/", 1)[1]).write_text(json.dumps(x), encoding="utf-8")
    two.download_dir = all_at_once
    got = [evening.by_morning(d, cfg, [], {}, SHOTS, D(2026, 12, 31), D(2027, 1, 3)) for d in (one, two)]
    assert got[0] == got[1] and [t for d in got[1] for t in d["tracks"]] == ["61.mp3", "72.mp3", "60.mp3", "74.mp3", "55.mp3"]
    assert calls == [("st/previews", "*.json")] and not any("previews" in p for p in two.asked)
    assert "по одной" in capsys.readouterr().out                                                   # у первого Диска такой команды нет
    disk = release.AtOnce(two, cfg)                                                                # что записали сами — видно сразу
    note = release._note(disk, cfg, pv(60))
    disk.write_json("st/previews/2027-01-01_60.json", {**note, "posted": "2026-12-26"})
    assert release._note(disk, cfg, pv(60))["posted"] == two.files["st/previews/2027-01-01_60.json"]["posted"] == "2026-12-26"
