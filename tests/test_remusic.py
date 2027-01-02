"""Тот же ролик на другой музыке (planner/remusic). Владелец 02.01.2027: «Поменяй музыку на ролике 2 января»."""
import datetime as dt
import types
from pathlib import Path

import pytest

from agents import caster
from planner import release, remusic
from scripts import make_videos as mv
from tests.test_release import DATES, PV_DAY, Disk, CFG  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
OLD = {"made": "_agents_TEST/130",
       "item": {"script_id": "2027-01-02_bank_softtouch_cognac", "beat_grid_bpm": 125.4, "beats_timeline": [{"cut_s": 0.0}, {"cut_s": 2.87}, {"cut_s": 4.8}],
                "cast": [{"file": "IMG_1278.mov", "in": 0.4, "shot": "ID1#0"}, {"file": "IMG_1440~slow.mp4", "in": 1.9, "shot": "ID2#0"},
                         {"file": "lib3d/sc_st_wave_cognac.mp4", "in": 0.0, "shot": "lib3d:sc_st_wave_cognac"}]},
       "memory": {"tracks": ["old.mp3"], "music": [{"track": "old.mp3", "start": 5.7, "pace": "medium"}], "first": {"on": False}, "segments": ["ID1#0.40-3.27", "ID2#1.90-3.81", "ID1#4.28-6.19"]}}


def test_the_argument():
    assert remusic.parse("agents:2027-01-02:other") == ("2027-01-02", "other")
    assert remusic.parse("agents:2027-01-02:ssstik.io_17") == ("2027-01-02", "ssstik.io_17")
    assert not any(map(remusic.parse, ("agents:2027-01-02", "agents", "", None, "try:softtouch:calm", "agents/scripts/x.json:id1")))
    assert mv.preview_day("agents:2027-01-02") == dt.date(2027, 1, 2)                       # обычное превью дня — как было


def test_everything_but_the_song_is_taken_from_the_old_film():
    was = remusic.old(OLD, "other")
    assert (was["track"], was["bpm"], was["smooth"], was["first"]) == ("old.mp3", 125.4, True, False)
    assert was["three"] == {"sc_st_wave_cognac"} and not any("~" in n or "lib3d" in n for n in was["takes"]) and len(was["takes"]) == 2
    cfg = {"first_second": {"enabled": True, "inside_by_s": 0.7}, "releases": {}}
    assert remusic.modes(cfg, was)["first_second"] == {"enabled": False, "inside_by_s": 0.7} and cfg["first_second"]["enabled"] is True
    lib = {"sc_st_wave_cognac": 1, "sc_st_toss_cognac": 2, "cut_float_cognac": 3}
    assert set(remusic.clips(lib, was)) == {"sc_st_wave_cognac", "cut_float_cognac"}
    assert remusic.clips({"sc_st_toss_cognac": 2}, was) == {"sc_st_toss_cognac": 2}         # прежней сцены в библиотеке уже нет


def test_neighbours_do_not_hold_its_own_takes():
    """Ролик с этой же съёмкой выложили ночью: «отдых» дублей не должен помешать собрать тот же ролик."""
    days = [{"film": "_agents_TEST/130", "shots": ["a"]}, {"film": "_agents_TEST/133", "shots": ["a"], "first_shots": ["a"], "segments": ["x"], "tracks": ["b.mp3"]}]
    assert remusic.days(days, remusic.old(OLD, "other")) == [{"film": "_agents_TEST/133", "tracks": ["b.mp3"]}]


def test_the_same_seconds_of_the_takes():
    """Проба 02.01: в середине взяли другой кусок того же дубля — с 0,15 с вместо 1,90."""
    free = remusic.hold(remusic.old(OLD, "other"))
    ctx = types.SimpleNamespace(avoid_segments=free)
    shot = lambda fid: {"file": {"id": fid}}                                                  # noqa: E731
    assert caster.overlap(ctx, shot("ID2"), 1.9, 3.81) == 0 and caster.overlap(ctx, shot("ID1"), 4.28, 6.19) == 0
    assert caster.overlap(ctx, shot("ID2"), 0.15, 2.06) > 0.5 and caster.overlap(ctx, shot("ID1"), 3.3, 4.2) > 0.9


def grid(bpm):
    return {"beats": [i * 60 / bpm for i in range(40)]}


def test_song_of_the_same_pace_goes_first():
    """Тот же темп — те же места склеек; прежняя песня не вернётся."""
    ent = {"slow.mp3": grid(90), "near.mp3": grid(124), "old.mp3": grid(125.4), "half.mp3": grid(63), "close.mp3": grid(118)}
    was = remusic.old(OLD, "other")
    assert remusic.tracks(["slow.mp3", "old.mp3", "close.mp3", "none.mp3", "near.mp3", "half.mp3"], ent, was) == ["near.mp3", "half.mp3", "close.mp3"]
    assert remusic.tracks(["slow.mp3", "old.mp3", "none.mp3"], ent, was) == ["slow.mp3", "none.mp3"]      # близких нет — любая другая
    assert remusic.tracks(["slow.mp3", "near.mp3"], ent, remusic.old(OLD, "SLOW")) == ["slow.mp3"]
    with pytest.raises(SystemExit):
        remusic.tracks(["slow.mp3", "old.mp3"], ent, remusic.old(OLD, "old"))
    taken = {**was, "busy": {"near.mp3"}}                                                     # стоит на другом дне
    assert remusic.tracks(["slow.mp3", "near.mp3", "half.mp3"], ent, taken) == ["half.mp3"]
    assert remusic.tracks(["near.mp3", "old.mp3"], ent, taken) == ["near.mp3"]                # других нет — лучше она, чем ничего


def test_a_song_of_the_same_character():
    """Вторая проба 02.01: песня того же темпа, но вдвое плотнее — первая склейка ушла с 2,9 с на 1,9."""
    ent, was = {n: grid(125) for n in ("hard.mp3", "even.mp3")}, remusic.old(OLD, "other")
    assert was["kind"] == "medium"
    assert remusic.tracks(["hard.mp3", "even.mp3"], ent, was, {"hard.mp3": "energetic", "even.mp3": "medium"}) == ["even.mp3", "hard.mp3"]
    text = (ROOT / "scripts" / "make_videos.py").read_text(encoding="utf-8")
    assert '"only": swap_["kind"]' in text[text.index("def line_up("):text.index("def least_words(")]


def test_says_what_else_has_changed():
    was = remusic.old(OLD, "other")
    same = [(c["file"], c["in"]) for c in OLD["item"]["cast"]]
    assert remusic.differs(was, same, [0.0, 2.9, 4.7]) == []
    assert "другие дубли" in remusic.differs(was, same[:2], [0.0, 2.9])[0]
    assert "другой кусок" in remusic.differs(was, [(same[0][0], 2.0), *same[1:]], [0.0, 2.87, 4.8])[0]
    assert "склейки" in remusic.differs(was, same, [0.0, 3.4, 4.8])[0]
    assert remusic.told(was, "_agents_TEST/148", OLD["item"], "new.mp3") == \
        "другая музыка: _agents_TEST/130 → _agents_TEST/148, old.mp3 → new.mp3; кадры и склейки те же"


# ------------------------------------------------------------------ новая сборка — в папку сегодняшнего дня
A, B = "_agents_TEST/44", "_agents_TEST/51"
DONE = "Done/2026-12-28/28 декабря"


@pytest.fixture
def day(monkeypatch):
    """28 декабря: ролик 44 уже в папке дня, на день назначен 51 — он же на другой музыке."""
    monkeypatch.setattr(release.time, "sleep", lambda s: None)
    monkeypatch.setattr(release, "bad_file", lambda p, m: [])
    disk = Disk()
    for name, song, body in ((A, "a.mp3", b"a" * 50), (B, "b.mp3", b"b" * 70)):
        caps = {"tiktok": "A condom case. plaire.eu", "instagram": "A condom case. plaire.eu", "pinned_comment": "Black or cognac? 👇"}
        disk.f[f"Done/{name}/video_music.mp4"] = body
        files = {k: f"{name}/{n}" for k, n in (("music", "video_music.mp4"), ("caption_tiktok", "caption_tiktok.txt"), ("caption_instagram", "caption_instagram.txt"))}
        release.keep(disk, CFG, PV_DAY, name, {"id": "x", "style": "premium", "script_id": "s", "color": "black", "duration_s": 8.8, "files": files, "publish": True,
                                               "on_screen": ["Soft to the touch.", "A condom case.", "Slim when closed."], "captions": {k: caps[k] for k in ("tiktok", "instagram")}},
                     {"date": "2026-12-28", "hooks": ["s:hook"], "caption_texts": [caps], "tracks": [song]})
    release.put(disk, {**CFG, "releases": {**DATES, "2026-12-28": A}}, PV_DAY)
    assert disk.f[f"{DONE}/28 декабря.mp4"] == b"a" * 50
    return disk, {**CFG, "releases": {"2026-12-28": B}}


def test_songs_of_the_other_days_are_known(day):
    disk, cfg = day
    plan = {**cfg, "releases": {"2026-12-24": "two", "2026-12-28": A, "2026-12-30": B, "2026-12-31": "_agents_TEST/99"}}
    was = remusic.read(disk, plan, "2026-12-28", "other")
    assert (was["film"], was["track"], was["busy"]) == (A, "a.mp3", {"b.mp3"})
    with pytest.raises(SystemExit):
        remusic.read(disk, plan, "2026-12-29", "other")


def test_the_new_song_lands_in_the_same_folder(day, tmp_path):
    """И описание остаётся: ночью владелец выложил пробу с теми же строками, но в папке этого дня оно уже лежало."""
    disk, cfg = day
    caps = disk.days()[-1]["caption_texts"]
    disk.put("_autoedit_state/used.json", {"days": [{"date": "2026-12-28", "film": "_agents_TEST/47", "hooks": ["try:hook"], "caption_texts": caps}, *disk.days()]})
    assert release.check(disk, cfg, PV_DAY, tmp_path) == []
    assert disk.f[f"{DONE}/28 декабря.mp4"] == b"b" * 70 and disk.list_dirs("Done/2026-12-28") == ["28 декабря"]
    man = disk.read_json("_autoedit_state/manifests/2026-12-28.json", None)
    assert [(i["id"], i["film"]) for i in man["items"]] == [("2026-12-28_01", B)]
    assert [(d["film"], d.get("tracks")) for d in disk.days() if d["date"] == "2026-12-28"] == [("_agents_TEST/47", None), (B, ["b.mp3"])]
    was = dict(disk.f)
    assert release.check(disk, cfg, PV_DAY, tmp_path) == [] and release.put(disk, cfg, PV_DAY) is None and disk.f == was


@pytest.mark.parametrize("where", ["queue", "done"])
def test_a_published_film_stays_as_people_saw_it(day, tmp_path, where):
    disk, cfg = day
    jid = disk.folder_ids("Done/2026-12-28")["28 декабря"]
    disk.put(f"_publish/{where}/{jid}.json", {})
    errs = release.check(disk, cfg, PV_DAY, tmp_path)
    assert len(errs) == 1 and "уже выкладывают" in errs[0] and disk.f[f"{DONE}/28 декабря.mp4"] == b"a" * 50
    assert [d["film"] for d in disk.days() if d["date"] == "2026-12-28"] == [A]


def test_a_bad_file_does_not_replace_the_film(day, monkeypatch, tmp_path):
    disk, cfg = day
    monkeypatch.setattr(release, "bad_file", lambda p, m: ["звук 200 кбит/с"])
    assert release.check(disk, cfg, PV_DAY, tmp_path) and disk.f[f"{DONE}/28 декабря.mp4"] == b"a" * 50
