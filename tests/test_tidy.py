"""Порядок на Диске: что считается ненужным и что трогать нельзя (scripts/tidy_drive, владелец 25.12 «Удали ненужные видео»)."""
import datetime as dt

import pytest

from analyze import drive
from planner import release
from scripts import tidy_drive as tidy
from tests.test_release import Disk
from tests.test_shelf import CFG as BASE, preview, publish

TODAY = dt.date(2026, 12, 25)
CFG = {**BASE, "releases": {"2026-12-26": "black", "2026-12-27": "_agents_TEST/71", "2026-12-28": "_agents_TEST/56"}}


@pytest.fixture
def disk(monkeypatch):
    d = Disk(two=b"2" * 20, black=b"b" * 40)
    d.VIDEO_FOLDER, d.SPARE, d.SPARE_FILES = drive.VIDEO_FOLDER, drive.SPARE, drive.SPARE_FILES
    for n, day in ((71, 27), (56, 28), (54, 27), (37, 24)):
        preview(d, n, dt.date(2026, 12, day), f"video {n}".encode())
    for p in ("_xmas_TEST/5", "_xmas_TEST/6", "2026-12-20/1", "2026-12-20/2", "2026-12-24/1", "2026-12-25/1", "2026-12-26/26 декабря"):
        d.f[f"Done/{p}/video_music.mp4"] = d.f[f"Done/{p}/caption_tiktok.txt"] = p.encode()
    for p in ("film/release/black.mp4", "film/release/two.mp4", "film/release/test71.mp4", "film/release/test54.mp4", "film/release/test45.mp4", "film/trial/Done/2026-12-26/1/video_music.mp4",
              "film/approved_2212/two.mp4", "film/heard.json", "peek/Done___agents_TEST__26__video_music_small.mp4", "peek/look_IMG_1.jpg",
              "peek/Done___agents_TEST__71__video_music_small.mp4",
              "3d_library/sc_st_toss_black.mp4", "mattes/a.npz"):
        d.f[f"_autoedit_state/{p}"] = b"x" * 10
    for p in ("Videos/IMG_1.mov", "Music/a.mp3", "SFX/pop.wav", "Reference/r.mp4", "Pinterest/pin.png", "Codex-State/a"):
        d.f[p] = b"owner"
    publish(d, "Done/_xmas_TEST/5", "2026-12-17T21:38:00+00:00")
    publish(d, "Done/_agents_TEST/37", "2026-12-24T13:18:00+00:00")
    publish(d, "Done/2026-12-20/2", "2026-12-20T19:00:00+00:00")
    publish(d, "Done/2026-12-25/1", "2026-12-25T13:53:00+00:00")
    monkeypatch.setattr(tidy, "drive", d)
    monkeypatch.setattr(tidy, "tree", lambda folder: [
        {"path": p, "dir": False, "size": len(b), "time": "", "id": f"файл {p}"} for p, b in d.f.items() if p.startswith(folder + "/")] + [
        {"path": f"{at}/{n}", "dir": True, "size": 0, "time": "", "id": i} for at in sorted({p[:k] for p in d.f if p.startswith(folder + "/") for k, c in enumerate(p) if c == "/"})
        if at == folder or at.startswith(folder + "/") for n, i in d.folder_ids(at).items()])
    return d


def paths(p, k):
    return [x["path"] for x in p[k]]


def test_plan_takes_only_what_nobody_will_publish(disk, capsys):
    was = dict(disk.f)
    p = tidy.plan(CFG, TODAY)
    assert paths(p, "videos") == ["Done/2026-12-20/1", "Done/2026-12-24/1", "Done/_agents_TEST/54", "Done/_xmas_TEST/6", "Done/_film_TEST"]
    assert paths(p, "spare") == ["_autoedit_state/film/approved_2212", "_autoedit_state/film/trial"]
    assert paths(p, "loose") == ["_autoedit_state/film/release/test45.mp4", "_autoedit_state/film/release/test54.mp4",
                                 "_autoedit_state/peek/Done___agents_TEST__26__video_music_small.mp4"]
    assert [m[1] for m in p["moves"]] == ["_xmas_TEST/5", "2026-12-20/2", "_agents_TEST/37"] and disk.f == was
    tidy.show(p)
    said = capsys.readouterr().out
    assert "·" not in said and "файл " not in said and p["sign"] in said                      # журнал открыт всем: номеров в нём нет


def test_film_folder_stays_until_its_copy_is_safe(disk):
    del disk.f["_autoedit_state/film/release/black.mp4"]
    assert "Done/_film_TEST" not in paths(tidy.plan(CFG, TODAY), "videos")


def test_apply_does_exactly_the_plan(disk):
    p = tidy.plan(CFG, TODAY)
    disk.put("_autoedit_state/tidy/plan.json", p)
    owner = {k: v for k, v in disk.f.items() if k.split("/")[0] not in ("Done", "_autoedit_state")}
    did = tidy.apply(CFG, TODAY, p["sign"])
    assert did["left"] == [] and set(disk.bin) == {x["path"] for k in ("videos", "spare", "loose") for x in p[k]}
    assert sorted(disk.list_dirs("Done")) == ["2026-12-25", "2026-12-26", "_agents_TEST", "Опубликовано"] and disk.list_dirs("Done/_agents_TEST") == ["56", "71"]
    assert disk.list_dirs("Done/Опубликовано") == ["2026-12-17", "2026-12-20", "2026-12-24"]
    assert disk.f["Done/Опубликовано/2026-12-20/20 декабря/20 декабря.mp4"] == b"2026-12-20/2"
    assert {k: v for k, v in disk.f.items() if k in owner} == owner and "_autoedit_state/3d_library/sc_st_toss_black.mp4" in disk.f
    assert disk.read_json("_autoedit_state/tidy/numbers.json", None) == {"_agents_TEST": 71, "_xmas_TEST": 6}
    log = next(k for k in disk.f if k.startswith("_autoedit_state/tidy/done_"))
    assert len(disk.read_json(log, None)["trashed"]) == len(disk.bin) and disk.read_json(log, None)["moved"]


def test_empty_day_folders_do_not_stop_the_tidy_up(disk, monkeypatch):
    """25.12: пустую папку дня убрали два раза подряд — «directory not found», и запуск упал после того, как всё переехало."""
    disk.empty = {"2026-12-22"}                                    # осталась пустой с прошлого раза
    real = Disk.list_dirs
    monkeypatch.setattr(disk, "list_dirs", lambda folder: sorted({*real(disk, folder), *(disk.empty if folder == "Done" else ())}))
    gone = []

    def remove_empty(path):
        x = path.rsplit("/", 1)[1]
        assert x in disk.empty, f"{path}: такой папки уже нет"
        disk.empty.remove(x)
        gone.append(x)
    monkeypatch.setattr(disk, "remove_empty", remove_empty)
    p = tidy.plan(CFG, TODAY)
    disk.put("_autoedit_state/tidy/plan.json", p)
    tidy.apply(CFG, TODAY, p["sign"])
    assert gone == ["2026-12-22"] and "2026-12-24" not in disk.list_dirs("Done")


def test_apply_checks_again(disk):
    """Между планом и делом владелец выложил одну из проб, а другую назначили на день."""
    p = tidy.plan(CFG, TODAY)
    disk.put("_autoedit_state/tidy/plan.json", p)
    publish(disk, "Done/_xmas_TEST/6", "2026-12-25T20:00:00+00:00")
    did = tidy.apply({**CFG, "releases": {**CFG["releases"], "2026-12-29": "_agents_TEST/54"}}, TODAY, p["sign"])
    assert "Done/_xmas_TEST/6" in did["left"] and "Done/_agents_TEST/54" in did["left"] and "_autoedit_state/film/release/test54.mp4" in did["left"]
    assert "Done/_agents_TEST/54/video_music.mp4" in disk.f and "Done/Опубликовано/2026-12-25/25 декабря 2/25 декабря 2.mp4" in disk.f


def test_apply_needs_the_code_of_a_read_plan(disk):
    p = tidy.plan(CFG, TODAY)
    was = dict(disk.f)
    for saved, code in ((None, p["sign"]), (p, "0" * 10), ({**p, "videos": p["videos"] + [{"path": "Done/2026-12-25/1", "id": "x", "size": 1}]}, p["sign"])):
        if saved:
            disk.put("_autoedit_state/tidy/plan.json", saved)
        with pytest.raises(SystemExit):
            tidy.apply(CFG, TODAY, code)
    assert {k: v for k, v in disk.f.items() if k in was} == was and not disk.bin
    for argv in ([], ["apply"], ["apply", ""], ["delete"]):
        with pytest.raises(SystemExit):
            tidy.main(argv)


def test_workflow():
    text = (release.ROOT / ".github" / "workflows" / "tidy.yml").read_text(encoding="utf-8")
    assert "options: [list, plan, apply]" in text and "inputs.mode == 'apply' && 'plaire-autoedit'" in text      # правит, когда ролик не собирается
    assert 'python -m scripts.tidy_drive "$IN_MODE" "$IN_CODE"' in text
