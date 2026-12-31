"""У каждого ролика, который выкладывать, — дата; вышедшие лежат отдельно (владелец 25.12: «отсортируй мне диск, поставь на каждое
видео, которое я должен выложить дату, когда выкладываю»). planner/shelf, planner/posted и раскладка в planner/release."""
import datetime as dt
import json
import threading
import time

import pytest

from agents import archivist
from analyze import drive
from planner import posted, release, shelf
from scripts import remove_videos, undo_preview
from tests.test_release import CFG as FILMS_CFG, Disk, LIVE, SAID

PV = "_agents_TEST/44"
CFG = {**FILMS_CFG, "releases": {"2026-12-28": PV}}
D27, D28, D29 = (dt.date(2026, 12, n) for n in (27, 28, 29))
HOME = "Done/2026-12-28/28 декабря"
KEEP = "_autoedit_state/film/release/test44.mp4"


def preview(disk, n=44, day=D28, data=b"v" * 50, script="butler", color="black", scene="sc_st_toss"):
    """Превью в папке проб и запись о нём — как их оставляет scripts/make_videos."""
    said = SAID if n == 44 else {"tiktok": "Table for two, please. plaire.eu #plaire #condomcase #couplegoals", "pinned_comment": "Who gets the second seat?"}
    folder, caps = f"_agents_TEST/{n}", {**said, "instagram": said["tiktok"]}
    disk.f[f"Done/{folder}/video_music.mp4"] = data
    it = {"id": "2026-12-24_01", "style": "premium", "script_id": f"{day}_bank_{script}_{color}", "color": color, "duration_s": 8.8, "publish": True,
          "files": {k: f"{folder}/{x}" for k, x in (("music", "video_music.mp4"), ("caption_tiktok", "caption_tiktok.txt"))},
          "on_screen": ["Your condoms are served.", "Two, as usual.", "Will that be all?"], "format": "punchline", "beats_timeline": [],
          "captions": {k: caps[k] for k in ("tiktok", "instagram")}, "pinned_comment": caps["pinned_comment"], "hook_text": "Your condoms are served.",
          "hook_id": f"{day}_bank_{script}_{color}:hook", "template": "script_organic", "world": "gloves", "source_clips": ["ID1#0.00-2.00"],
          "cast": [{"shot": "ID1#0.00-4.70", "in": 0.7}, {"shot": f"lib3d:{scene}_{color}", "in": 0.1}], "music": {"title": "a", "start_s": 3.0}}
    release.keep(disk, CFG, day, folder, it, {"date": "2026-12-24", "hooks": [it["hook_id"]], "caption_texts": [caps], "first_shots": ["ID1#0.00-4.70"],
                                              "tr3d": [], "scenes3d": [scene], "music": [{"track": "a.mp3", "start": 3.0}]})
    disk.put(f"_autoedit_state/manifests/_agents_TEST_{n}_manual.json", {"date": "2026-12-24", "mode": "manual", "items": [it]})
    return it


def publish(disk, folder, at="2026-12-28T10:12:00+00:00", ok=True, where="done"):
    """Ответ вкладки «Публикации» под номером папки."""
    box, n = folder.rsplit("/", 1)
    disk.put(f"_publish/{where}/{disk.folder_ids(box)[n]}.json", {"results": {"tiktok": {"ok": ok}, "instagram": {"ok": False}}, "at": at})


@pytest.fixture
def disk(monkeypatch):
    monkeypatch.setattr(release.time, "sleep", lambda s: None)
    monkeypatch.setattr(release, "bad_file", lambda path, long: [])
    d = Disk()
    preview(d)
    return d


@pytest.fixture
def laid(disk, tmp_path):
    assert release.check(disk, CFG, D27, tmp_path) == [] and f"{HOME}/28 декабря.mp4" in disk.f
    disk.bin.clear()
    return disk


# ------------------------------------------------------------------ имена
def test_names():
    assert [shelf.name("2026-12-27", n) for n in (1, 2)] == ["27 декабря", "27 декабря 2"] and shelf.name("_agents_TEST", 7) == "7"
    assert shelf.label("2027-01-03") == "3 января" and shelf.label(dt.date(2027, 5, 9)) == "9 мая"
    assert [shelf.number(x) for x in ("3", "27 декабря", "27 декабря 2", "Опубликовано", "2026-12-27", "27 dec", "кадры")] == [3, 1, 2, None, None, None, None]
    assert shelf.video("2026-12-27/27 декабря") == "27 декабря.mp4" and shelf.video("_agents_TEST/71") == shelf.video("2026-12-20/2") == "video_music.mp4"
    for m in range(1, 13):
        folder = f"2027-{m:02d}-09/{shelf.label(dt.date(2027, m, 9), 2)}"
        assert drive.VIDEO_FOLDER.fullmatch(f"Done/{folder}") and drive.PUBLIC_FOLDER.fullmatch(f"Done/Опубликовано/{folder}")


def test_folders_from_a_manual_run():
    assert shelf.folders(["2026-12-27/27 декабря, 2026-12-28/2"]) == ["2026-12-27/27 декабря", "2026-12-28/2"]
    assert shelf.folders(["2026-12-27/27 декабря 2,2026-12-28/28 декабря"]) == ["2026-12-27/27 декабря 2", "2026-12-28/28 декабря"]
    assert shelf.folders(["2026-12-19/1 2026-12-19/2"]) == ["2026-12-19/1", "2026-12-19/2"]
    for bad in ("", "2026-12-27", "Videos/x", "2026-12-27/27 декабря, Music", "../2026-12-27/1"):
        with pytest.raises(SystemExit):
            shelf.folders([bad])
    for tool in (remove_videos, undo_preview):
        with pytest.raises(SystemExit):
            tool.main(["Videos/IMG_1.mov"])


def test_numbers_are_not_used_twice(disk):
    assert shelf.next_number(disk, CFG, "2026-12-30") == 1 and shelf.next_number(disk, CFG, "_agents_TEST") == 45
    disk.f = {k: v for k, v in disk.f.items() if not k.startswith("Done/_agents_TEST")}
    assert shelf.next_number(disk, CFG, "_agents_TEST") == 45                                      # пробу убрали, запись о ней осталась
    disk.put("_autoedit_state/tidy/numbers.json", {"_agents_TEST": 71, "_xmas_TEST": 45})
    assert [shelf.next_number(disk, CFG, x) for x in ("_agents_TEST", "_xmas_TEST")] == [72, 46]
    disk.f["Done/Опубликовано/2026-12-30/30 декабря/30 декабря.mp4"] = disk.f["Done/2026-12-30/30 декабря 2/30 декабря 2.mp4"] = b"x"
    assert shelf.next_number(disk, CFG, "2026-12-30") == 3                                         # вышедший первый — тоже этого дня


def test_only_video_folders_can_be_removed_moved_or_renamed(monkeypatch):
    did, how = [], []
    monkeypatch.setattr(drive, "_run", lambda *a, **k: how.append(k) or did.append(a) or "")
    for bad in ("Done", "Done/2026-12-27", "Videos/1", "Done/Опубликовано/2026-12-24/24 декабря", "Done/_film_TEST/1", "Done/2026-12-27/../../Videos",
                "Pinterest/1", "Done/_agents_TEST", "Done/2026-12-27/27 декабря/x"):
        with pytest.raises(drive.DriveError):
            drive.remove_video_folder(bad)
        with pytest.raises(drive.DriveError):
            drive.move_video_folder(bad, "Done/_xmas_TEST/9")
    for src, dst in (("Done/2026-12-27/1", "Videos/2026-12-27/1"), ("Done/2026-12-27/1", "Done/Опубликовано"), ("Done/_agents_TEST/3", "Done/2026-12-27")):
        with pytest.raises(drive.DriveError):
            drive.move_video_folder(src, dst)
    for args in (("Videos", "a.mp4", "b.mp4"), ("Done/2026-12-27/1", "a.mp4", "../b.mp4"), ("Done/2026-12-27/1", "a.mp4", "b.txt")):
        with pytest.raises(drive.DriveError):
            drive.rename_video(*args)
    for bad in ("Done", "Videos", "Done/_film_TEST", "Done/Опубликовано", "_autoedit_state/film"):
        with pytest.raises(drive.DriveError):
            drive.remove_empty(bad)
    for bad in ("_autoedit_state", "_autoedit_state/film", "_autoedit_state/film/release", "_autoedit_state/used.json", "Music", "Done/_agents_TEST", "Done"):
        with pytest.raises(drive.DriveError):
            drive.remove_spare(bad)
    for folder, x in (("_autoedit_state", "used.json"), ("_autoedit_state/film/release", "black.mp4"), ("_autoedit_state/peek", "../used.json"), ("_autoedit_state/peek", "look_IMG_1.jpg"),
                      ("Videos", "IMG_1.mp4"), ("_autoedit_state/mattes", "a.mp4")):
        with pytest.raises(drive.DriveError):
            drive.remove_spare_files(folder, [x])
    assert did == []
    drive.remove_video_folder("Done/2026-12-27/27 декабря")
    drive.remove_video_folder("Done/_agents_TEST/71")
    drive.remove_spare("Done/_film_TEST")
    drive.remove_spare_files("_autoedit_state/film/release", ["test45.mp4"])
    drive.remove_empty("Done/2026-12-27")
    assert how[-1].get("missing_ok")                                                                 # папки уже нет — тоже готово
    assert len(did) == 5 and all(a[-1] == "--drive-use-trash=true" for a in did)                     # только в корзину: 30 дней можно вернуть


# ------------------------------------------------------------------ раскладка заранее
def test_dated_video_is_the_newest_folder_on_its_day(laid):
    """Вкладка ставит новые папки сверху: в свой день ролик кладётся заново, той же папкой."""
    assert [d["date"] for d in laid.days()] == ["2026-12-23"] and not laid.read_json("_autoedit_state/manifests/2026-12-28.json", None)
    assert release.put(laid, CFG, D28) == "2026-12-28/28 декабря" and laid.bin == [HOME]
    assert laid.f[f"{HOME}/28 декабря.mp4"] == b"v" * 50 and laid.list_dirs("Done/2026-12-28") == ["28 декабря"]
    assert laid.days()[-1]["date"] == "2026-12-28" and laid.read_json("_autoedit_state/film/shelf.json", None) == {}
    was = dict(laid.f)
    assert release.put(laid, CFG, D28) is None and laid.f == was


@pytest.mark.parametrize("step", ["copy", "upload_dir", "write_json"])
def test_interrupted_day_is_finished_and_not_taken_for_a_refusal(laid, monkeypatch, step):
    real, left = getattr(laid, step), [1]

    def once(*a):
        if left:
            left.pop()
            raise RuntimeError("Диск не ответил")
        return real(*a)
    monkeypatch.setattr(laid, step, once)
    with pytest.raises(RuntimeError):
        release.put(laid, CFG, D28)
    assert release.put(laid, CFG, D28) == "2026-12-28/28 декабря" and laid.list_dirs("Done/2026-12-28") == ["28 декабря"]


def test_published_ahead_of_time_stays_and_counts(laid):
    """Владелец выложил ролик раньше его даты: папка остаётся, в свой день второй не выходит, а в памяти он есть."""
    publish(laid, HOME, "2026-12-27T15:00:00+00:00")
    was = laid.f[f"{HOME}/28 декабря.mp4"]
    assert release.put(laid, CFG, D28) == "2026-12-28/28 декабря" and not laid.bin and laid.f[f"{HOME}/28 декабря.mp4"] == was
    assert laid.days()[-1]["film"] == PV


def test_day_given_to_another_video(laid, tmp_path):
    preview(laid, 45, D28, b"w" * 60, "twoseater", "cognac")
    new = {**CFG, "releases": {"2026-12-28": "_agents_TEST/45", "2026-12-29": PV}}
    assert release.check(laid, new, D27, tmp_path) == []
    assert laid.f[f"{HOME}/28 декабря.mp4"] == b"w" * 60 and laid.f["Done/2026-12-29/29 декабря/29 декабря.mp4"] == b"v" * 50
    assert laid.list_dirs("Done/2026-12-28") == ["28 декабря"] and not laid.list_dirs("Done/_agents_TEST")
    # превью собирали на 28-е, а выходит оно 29-го — запись о нём находится по номеру
    assert release.put(laid, new, D29) == "2026-12-29/29 декабря" and laid.days()[-1]["date"] == "2026-12-29"


def test_line_removed_from_the_plan(laid, tmp_path):
    none = {**CFG, "releases": {}}
    assert release.morning(laid, none, D28, tmp_path / "r.md") is False and laid.bin == [HOME]          # день соберёт обычный ролик — он один
    assert not laid.list_dirs("Done/2026-12-28")


def test_folder_removed_by_the_owner_means_no(laid, tmp_path):
    """Владелец убрал папку дня с Диска — этот ролик ему не нужен: система не кладёт его снова, день получает другой."""
    laid.f = {k: v for k, v in laid.f.items() if not k.startswith(HOME)}
    errs = release.check(laid, CFG, D27, tmp_path)
    assert len(errs) == 1 and "владелец убрал" in errs[0] and not laid.list_dirs("Done/2026-12-28")
    assert release.morning(laid, CFG, D28, tmp_path / "r.md") is False and not laid.list_dirs("Done/2026-12-28")
    preview(laid, 45, D28, b"w" * 60, "twoseater", "cognac")
    assert release.check(laid, {**CFG, "releases": {"2026-12-28": "_agents_TEST/45"}}, D27, tmp_path) == []
    assert laid.f[f"{HOME}/28 декабря.mp4"] == b"w" * 60


def test_silent_drive_is_not_a_refusal(laid, monkeypatch, tmp_path):
    """Диск не ответил — это не «владелец убрал»: ролик на своём месте и выходит, как только Диск ответит."""
    real, left = laid.has_dir, [2]

    def once(path):
        if left[0] and path == HOME:
            left[0] -= 1
            raise RuntimeError("Диск не ответил")
        return real(path)
    monkeypatch.setattr(laid, "has_dir", once)
    assert release.check(laid, CFG, D27, tmp_path) != [] and laid.list_dirs("Done/2026-12-28") == ["28 декабря"]
    assert release.morning(laid, CFG, D28, tmp_path / "r.md") is True and laid.days()[-1]["film"] == PV


def test_failed_check_does_not_remove_the_laid_video(laid, monkeypatch, tmp_path):
    del laid.f[KEEP]
    laid.f[f"Done/{PV}/video_music.mp4"] = b"n" * 70                                                     # новая сборка под тем же номером
    monkeypatch.setattr(release, "bad_file", lambda path, long: ["тишина"])
    assert release.check(laid, CFG, D27, tmp_path) == [f"{PV}: тишина"]
    assert laid.f[f"{HOME}/28 декабря.mp4"] == b"v" * 50 and not laid.bin


def test_an_old_one_line_caption_is_laid_out_anew(disk):
    """26.12: готовые ролики хранят описание прежним видом — рядом с роликом ложится новый: фраза, где купить, хэштеги."""
    preview(disk, 45)
    one = release.ready(disk, {**CFG, "releases": {D28.isoformat(): "_agents_TEST/45"}}, D28.isoformat())
    said = one.caps["tiktok"].split("\n\n")
    assert said[0] == "Table for two, please." and "plaire.eu" in said[1] and "ink in bio" in said[1] and said[2] == "#plaire #condomcase #couplegoals"
    assert one.memory()["caption_texts"] == [one.caps] and one.item("2026-12-28/28 декабря")["captions"]["instagram"] == one.caps["instagram"]


def test_a_finished_video_takes_its_description_from_the_stock(disk):
    """26.12: у 1 января повторялся закреплённый комментарий. Строку правят в запасе, ролик не пересобирают."""
    from agents import bank
    e = next(x for x in bank.items() if x["id"] == "newme")
    preview(disk, 45, script="newme")
    at = "_autoedit_state/previews/2026-12-28_45.json"
    p, cfg = disk.read_json(at, None), {**CFG, "releases": {D28.isoformat(): "_agents_TEST/45"}}
    p["item"]["pinned_comment"] = "Old one? 👇"
    was = release.ready(disk, cfg, D28.isoformat()).caps["tiktok"]                             # на экране другой хук — и слова прежние
    assert not was.startswith(e["caption"])
    p["item"]["on_screen"] = [e["hook"], e["inside"], e["end"]]
    disk.put(at, p)
    one = release.ready(disk, cfg, D28.isoformat())
    assert one.caps["tiktok"].startswith(e["caption"] + "\n\n") and one.caps["tiktok"].endswith(e["tag"]) and one.caps["pinned_comment"] == e["pinned"]
    assert one.item("2026-12-28/28 декабря")["pinned_comment"] == e["pinned"] and one.memory()["caption_texts"] == [one.caps]


def test_changed_caption_or_file_is_laid_again(laid, tmp_path):
    at = "_autoedit_state/previews/2026-12-28_44.json"
    p = laid.read_json(at, None)
    p["memory"]["caption_texts"][0]["tiktok"] = "At your service. plaire.eu #plaire #condomcase #datenight"
    laid.put(at, p)
    assert release.check(laid, CFG, D27, tmp_path) == [] and laid.bin == [HOME]
    assert laid.f[f"{HOME}/caption_tiktok.txt"].decode().startswith("At your service.")


# ------------------------------------------------------------------ несколько дней сразу
WORDS = ("Umbrella", "Passport", "Ticket", "Lighter", "Compass", "Notebook", "Sunglasses", "Headphones", "Charger", "Wallet")


def week(disk, first, size=60):
    """Десять дней с 28 декабря: у каждого новая сборка (номера с first)."""
    plan = {}
    for k, w in enumerate(WORDS):
        day, n = D28 + dt.timedelta(days=k), first + k
        preview(disk, n, day, bytes([65 + k]) * size, script=f"valet{n}", color="cognac")
        at = f"_autoedit_state/previews/{day}_{n}.json"
        it = disk.read_json(at, None)
        it["memory"]["caption_texts"] = [{**{k_: f"{w} plaire.eu #plaire #condomcase #edc" for k_ in ("tiktok", "instagram")}, "pinned_comment": f"{w}? 👇"}]
        disk.put(at, it)
        plan[day.isoformat()] = f"_agents_TEST/{n}"
    return {**CFG, "releases": plan}


def test_days_are_laid_together_but_cards_stay_in_order(disk, tmp_path, monkeypatch):
    """26.12: тринадцать дней по одному раскладывались 43 минуты — каждый отказ Диска ждал начала минуты. Папки при этом создаются
    от дальнего дня к ближнему: вкладка показывает новые сверху."""
    assert release.check(disk, week(disk, 50), D27, tmp_path) == []
    made, writes, busy, most, lock = [], [], [0], [0], threading.Lock()

    def slow(name, note=None):
        real = getattr(disk, name)

        def run(*a, **k):
            with lock:
                busy[0] += 1
                most[0] = max(most[0], busy[0])
                if note:
                    note(*a)
            time.sleep(0.002)
            while threading.current_thread().name.startswith("day") and most[0] < 3 and time.monotonic() < until:       # машина занята — встретятся позже
                time.sleep(0.002)
            try:
                return real(*a, **k)
            finally:
                with lock:
                    busy[0] -= 1
        monkeypatch.setattr(disk, name, run)
    until = time.monotonic() + 5
    monkeypatch.setattr(release, "time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    slow("copy")
    slow("list_files")
    slow("upload_dir", lambda local, path: made.append(path))
    slow("write_json", lambda path, data: writes.append(path))
    cfg = week(disk, 70, 61)
    disk.bin.clear()
    assert release.check(disk, cfg, D27, tmp_path) == []
    days = [p for p in made if p.startswith("Done/")]
    assert len(days) == 10 and days == sorted(days, reverse=True) and most[0] >= 3
    laid_ = disk.read_json("_autoedit_state/film/shelf.json", None)
    assert {k: v["film"] for k, v in laid_.items()} == cfg["releases"] and {v["size"] for v in laid_.values()} == {61}
    for k, w in enumerate(WORDS):                                                                        # в каждой папке — свой ролик и своё описание
        day = D28 + dt.timedelta(days=k)
        home = f"Done/{day}/{shelf.label(day)}"
        assert disk.f[f"{home}/{shelf.label(day)}.mp4"] == bytes([65 + k]) * 61 and disk.f[f"{home}/caption_tiktok.txt"].decode().startswith(w)
        assert disk.list_dirs(f"Done/{day}") == [shelf.label(day)]
    assert sorted(x for x in disk.bin if "/2026-" in x or "/2027-" in x) == sorted(days)                 # прежние десять папок — в корзине


def test_one_bad_day_does_not_hold_the_others(disk, tmp_path, monkeypatch):
    cfg, real = week(disk, 50), disk.upload_dir

    def broken(local, path):
        if "2027-01-02" in path:
            raise RuntimeError("Диск не ответил")
        return real(local, path)
    monkeypatch.setattr(disk, "upload_dir", broken)
    errs = release.check(disk, cfg, D27, tmp_path)
    assert len(errs) == 1 and errs[0].startswith("2027-01-02: ") and len(disk.read_json("_autoedit_state/film/shelf.json", None)) == 9
    monkeypatch.setattr(disk, "upload_dir", real)
    assert release.check(disk, cfg, D27, tmp_path) == [] and disk.list_dirs("Done/2027-01-02") == ["2 января"]


def test_unfinished_folder_is_continued(disk, tmp_path):
    """Описания легли, ролик не успел — доделываем в той же папке, а не рядом."""
    disk.f[f"{HOME}/caption_tiktok.txt"] = b"old"
    assert release.check(disk, CFG, D27, tmp_path) == [] and disk.list_dirs("Done/2026-12-28") == ["28 декабря"]
    assert disk.f[f"{HOME}/28 декабря.mp4"] == b"v" * 50 and disk.f[f"{HOME}/caption_tiktok.txt"] != b"old"


def test_the_shelf_note_is_written_for_several_days_at_once(disk, monkeypatch):
    """Пока одна запись идёт, остальные дни складываются в следующую; не записалось — день остаётся прежним, его папку не трогаем."""
    at, gate, real, wrote = "_autoedit_state/film/shelf.json", threading.Event(), disk.write_json, []
    disk.put(at, {"2026-12-28": {"film": "a"}})
    book = release.Laid(disk, CFG)
    monkeypatch.setattr(disk, "write_json", lambda path, data: (gate.wait(5), wrote.append(sorted(data)), real(path, data)))
    jobs = [threading.Thread(target=book.put, args=(f"2027-01-0{n}", {"film": str(n)})) for n in range(1, 9)]
    for j in jobs:
        j.start()
    while len(book.now) < 9:
        time.sleep(0.001)
    gate.set()
    for j in jobs:
        j.join()
    assert len(wrote) <= 2 and len(disk.read_json(at, None)) == 9 and disk.read_json(at, None) == book.now
    monkeypatch.setattr(disk, "write_json", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        book.put("2026-12-28", None)
    assert book.now["2026-12-28"] == {"film": "a"}


# ------------------------------------------------------------------ владелец выложил пробу
def test_video_posted_from_the_tests_never_comes_again(disk, tmp_path):
    """25.12: владелец выложил из папки проб ролик, который стоял на 28-е."""
    publish(disk, f"Done/{PV}", "2026-12-25T22:30:00+00:00")                                             # по Таллину — уже 26-е
    errs = release.check(disk, CFG, D27, tmp_path)
    assert errs and all("уже выложил" in e for e in errs) and not disk.list_dirs("Done/2026-12-28")
    assert [(d["date"], d.get("film")) for d in disk.days()][-1] == ("2026-12-26", PV)
    assert disk.read_json("_autoedit_state/previews/2026-12-28_44.json", None)["posted"] == "2026-12-26"
    assert release.morning(disk, CFG, D28, tmp_path / "r.md") is False
    n = len(disk.days())
    release.check(disk, CFG, D27, tmp_path)
    assert len(disk.days()) == n                                                                         # в памяти — один раз


def test_another_build_of_a_posted_video_never_comes(disk, tmp_path):
    """27.12: владелец выложил пробу 84, а на 4 января стояла 87 — те же три строки с другой песней."""
    preview(disk, 41, dt.date(2027, 1, 4), b"o" * 40)                                                    # прежняя сборка тех же строк
    preview(disk, 45, dt.date(2027, 1, 5), b"w" * 30)
    short = disk.read_json("_autoedit_state/previews/2026-12-28_44.json", None)                          # та же шутка, середина короче
    short["item"]["on_screen"][1] = "Two."
    disk.put("_autoedit_state/previews/2026-12-28_44.json", short)
    other = disk.read_json("_autoedit_state/previews/2027-01-05_45.json", None)
    other["item"]["on_screen"] = ["We need to talk.", "About your condoms.", "They need a case."]
    disk.put("_autoedit_state/previews/2027-01-05_45.json", other)
    publish(disk, "Done/_agents_TEST/41", "2026-12-26T12:51:00+00:00")
    assert posted.put_away(disk, CFG, D27) == ["2026-12-26/26 декабря"]
    note = lambda x: disk.read_json(f"_autoedit_state/previews/{x}.json", None).get("posted")            # noqa: E731
    assert (note("2027-01-04_41"), note("2026-12-28_44"), note("2027-01-05_45")) == ("2026-12-26", "2026-12-26", None)
    with pytest.raises(release.Off):
        release.put(disk, CFG, D28)


@pytest.mark.parametrize("today, when", [(D27, "2026-12-26T18:00:00+00:00"), (D28, "2026-12-27T18:00:00+00:00")])
def test_video_posted_before_its_date_frees_the_day(laid, monkeypatch, tmp_path, today, when):
    """28 и 30.12 владелец выложил ролики на 31 декабря и 2 января — и в эти дни выкладывать стало нечего."""
    laid.f["Done/Опубликовано/2026-12-26/26 декабря/26 декабря.mp4"] = laid.f["Done/2026-12-27/27 декабря/27 декабря.mp4"] = b"x"
    publish(laid, HOME, when)
    jid = laid.folder_ids("Done/2026-12-28")["28 декабря"]
    said = []
    assert release.night(laid, CFG, today, tmp_path, said.append) == 0
    was, name = ("2026-12-26", "26 декабря 2") if today == D27 else ("2026-12-27", "27 декабря 2")
    assert laid.f[f"Done/Опубликовано/{was}/{name}/{name}.mp4"] == b"v" * 50 and not laid.list_dirs("Done/2026-12-28")
    assert laid.folder_ids(f"Done/Опубликовано/{was}")[name] == jid                                      # вкладка помнит, что вышел
    assert [(d["date"], d.get("film")) for d in laid.days()][-1] == (was, PV) and not laid.bin
    note = laid.read_json("_autoedit_state/manifests/_agents_TEST_44_manual.json", None)["items"][0]
    assert note["files"]["music"] == f"{was}/{name}/{name}.mp4"
    from planner import ahead
    free = ahead.load(laid, CFG)
    assert not release.planned(free) and any("день свободен" in x for x in said)
    preview(laid, 46, D28, b"n" * 70)                                                                    # на свободный день — другой
    assert release.check(laid, {**CFG, "releases": {"2026-12-28": "_agents_TEST/46"}}, D27, tmp_path) == []
    assert laid.f[f"{HOME}/28 декабря.mp4"] == b"n" * 70


def test_the_day_whose_video_went_out_earlier_takes_another_one(laid, tmp_path):
    """31.12: ролик этого дня вышел 28-го, а манифест дня уже был — новый ролик лёг бы только завтра."""
    publish(laid, HOME, "2026-12-26T18:00:00+00:00")
    release.put(laid, CFG, D28)
    posted.early(laid, CFG, D28)
    note = laid.read_json("_autoedit_state/manifests/2026-12-28.json", None)["items"][0]
    assert note["files"]["music"] == "2026-12-26/26 декабря/26 декабря.mp4"
    preview(laid, 46, D28, b"n" * 70, scene="sc_st_dock")
    new = {**CFG, "releases": {"2026-12-28": "_agents_TEST/46"}}
    assert release.check(laid, new, D28, tmp_path) == []
    assert release.have(laid, new, D28, tmp_path / "r.md") and laid.f[f"{HOME}/28 декабря.mp4"] == b"n" * 70
    assert [(d["date"], d.get("film")) for d in laid.days()][-2:] == [("2026-12-26", PV), ("2026-12-28", "_agents_TEST/46")]
    assert release.put(laid, new, D28) is None and release.have(laid, new, D28, tmp_path / "r.md")       # второй раз не кладётся


def test_video_posted_on_its_date_stays_till_night(laid, tmp_path):
    release.put(laid, CFG, D28)
    publish(laid, HOME, "2026-12-28T10:00:00+00:00")
    assert posted.early(laid, CFG, D28) == CFG and laid.list_dirs("Done/2026-12-28") == ["28 декабря"]


def test_laid_copy_of_a_posted_test_goes_away(laid, tmp_path):
    preview(laid)                                                                                        # проба ещё лежит — из неё и выложили
    publish(laid, f"Done/{PV}")
    with pytest.raises(release.Off):
        release.put(laid, CFG, D28)
    assert laid.bin == [HOME] and not laid.list_dirs("Done/2026-12-28")


@pytest.mark.parametrize("where, ok, comes", [("queue", True, False), ("done", True, False), ("done", False, True)])
def test_failed_publication_does_not_cancel_the_day(disk, where, ok, comes):
    publish(disk, f"Done/{PV}", ok=ok, where=where)
    if comes:
        assert release.put(disk, CFG, D28) == "2026-12-28/28 декабря"
    else:
        with pytest.raises(release.Off):
            release.put(disk, CFG, D28)


# ------------------------------------------------------------------ вышло → «Опубликовано»
@pytest.fixture
def posted_disk(disk):
    """Как было 25.12: ролик дня вышел, проба вышла, сегодняшний и неопубликованный — на месте."""
    disk.f["Music/a.mp3"] = b"m"
    preview(disk, 37, dt.date(2026, 12, 24), b"n" * 20, "nicewallet", "cognac", "sc_st_wave")
    del disk.f["_autoedit_state/previews/2026-12-24_37.json"]                                            # проба старше записей о превью
    for d, n in (("2026-12-23", 4), ("2026-12-23", 3), ("2026-12-25", 1)):
        disk.f[f"Done/{d}/{n}/video_music.mp4"] = f"{d}/{n}".encode()
        disk.f[f"Done/{d}/{n}/caption_tiktok.txt"] = b"t"
    disk.put("_autoedit_state/manifests/2026-12-23.json", {"date": "2026-12-23", "items": [
        {"id": f"2026-12-23_0{n}", "files": {"music": f"2026-12-23/{n}/video_music.mp4", "caption_tiktok": f"2026-12-23/{n}/caption_tiktok.txt"}} for n in (3, 4)]})
    publish(disk, "Done/2026-12-23/4", "2026-12-23T20:53:00+00:00")
    publish(disk, "Done/_agents_TEST/37", "2026-12-24T13:18:00+00:00")
    publish(disk, "Done/2026-12-25/1", "2026-12-25T13:53:00+00:00")
    return disk


def test_put_away(posted_disk):
    d, done = posted_disk, "Done/Опубликовано"
    ids = {n: d.folder_ids(f"Done/{a}")[n] for a, n in (("2026-12-23", "4"), ("_agents_TEST", "37"))}
    assert posted.put_away(d, CFG, dt.date(2026, 12, 25)) == ["2026-12-23/23 декабря", "2026-12-24/24 декабря"]
    assert d.f[f"{done}/2026-12-23/23 декабря/23 декабря.mp4"] == b"2026-12-23/4" and d.f[f"{done}/2026-12-24/24 декабря/24 декабря.mp4"] == b"n" * 20
    assert d.folder_ids(f"{done}/2026-12-23")["23 декабря"] == ids["4"] and d.folder_ids(f"{done}/2026-12-24")["24 декабря"] == ids["37"]
    assert d.list_dirs("Done/2026-12-23") == ["3"] and d.list_dirs("Done/2026-12-25") == ["1"] and not d.bin    # не вышло и сегодняшнее — на месте
    files = [i["files"] for i in d.read_json("_autoedit_state/manifests/2026-12-23.json", None)["items"]]
    assert files[0]["music"] == "2026-12-23/3/video_music.mp4"
    assert files[1] == {"music": "2026-12-23/23 декабря/23 декабря.mp4", "caption_tiktok": "2026-12-23/23 декабря/caption_tiktok.txt"}
    # проба — в памяти, как ролик того дня: сцена, музыка (имя файла) и дубли
    mem = next(x for x in d.days() if x.get("film") == "_agents_TEST/37")
    assert (mem["date"], mem["scenes3d"], mem["tracks"], mem["shots"][0]) == ("2026-12-24", ["sc_st_wave"], ["a.mp3"], "ID1#0.00-4.70")
    assert [x["date"] for x in d.days()] == sorted(x["date"] for x in d.days())
    was = dict(d.f)
    assert posted.put_away(d, CFG, dt.date(2026, 12, 25)) == [] and d.f == was
    # архив видит обе записи на новом месте
    real = {f"2026-12-24/24 декабря": "ID"}
    rec, = archivist.from_manifest(d.read_json("_autoedit_state/manifests/_agents_TEST_37_manual.json", None), "_autoedit_state/manifests/x.json", {}, real, {"ID": {"tiktok": True}})
    assert (rec["origin"], rec["file"], rec["published"]["tiktok"]) == ("daily", "24 декабря.mp4", True)


def test_two_posted_in_one_day_get_two_names(posted_disk):
    publish(posted_disk, f"Done/{PV}", "2026-12-25T10:12:00+00:00")
    got = posted.put_away(posted_disk, CFG, dt.date(2026, 12, 26))
    assert got == ["2026-12-23/23 декабря", "2026-12-24/24 декабря", "2026-12-25/25 декабря 2", "2026-12-25/25 декабря"]
    assert posted_disk.f["Done/Опубликовано/2026-12-25/25 декабря/25 декабря.mp4"] == b"2026-12-25/1"
    assert posted_disk.f["Done/Опубликовано/2026-12-25/25 декабря 2/25 декабря 2.mp4"] == b"v" * 50
    assert posted_disk.read_json("_autoedit_state/previews/2026-12-28_44.json", None)["posted"] == "2026-12-25"


def test_dated_video_keeps_its_name(laid):
    release.put(laid, CFG, D28)
    publish(laid, HOME)
    assert posted.put_away(laid, CFG, D28) == [] and posted.put_away(laid, CFG, D29) == ["2026-12-28/28 декабря"]
    assert laid.f["Done/Опубликовано/2026-12-28/28 декабря/28 декабря.mp4"] == b"v" * 50 and not laid.list_dirs("Done/2026-12-28")
    man = laid.read_json("_autoedit_state/manifests/2026-12-28.json", None)
    assert man["items"][0]["files"]["music"] == "2026-12-28/28 декабря/28 декабря.mp4"                    # путь в манифесте прежний: где искать, знает shelf.places
    assert shelf.places("2026-12-28/28 декабря") == ("2026-12-28/28 декабря", "Опубликовано/2026-12-28/28 декабря")


def test_the_night_run_puts_away_even_when_the_day_failed(monkeypatch, capsys):
    did = []
    monkeypatch.setattr("planner.ahead.load", lambda drive, cfg: cfg)
    monkeypatch.setattr(release, "settle", lambda drive, cfg, *a: cfg)
    monkeypatch.setattr(posted, "early", lambda drive, cfg, *a: cfg)
    monkeypatch.setattr(release, "put", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(posted, "put_away", lambda *a, **k: did.append(a[2]))
    assert release.main([]) == 1 and len(did) == 1 and "не вышел" in capsys.readouterr().out


def test_plan_of_days_uses_every_preview_once():
    plan = {k: v for k, v in LIVE["releases"].items() if not k.startswith("_")}
    assert len(set(plan.values())) == len(plan)
    assert not {"_agents_TEST/53", "_agents_TEST/37", "_agents_TEST/18"} & set(plan.values())                # их владелец уже выложил из проб


def test_make_videos_names_folders_by_date():
    text = (release.ROOT / "scripts" / "make_videos.py").read_text(encoding="utf-8")
    assert "shelf.next_number(drive, cfg, folder)" in text and 'f"{folder}/{first_no' not in text            # номер вместо даты больше нигде
    story = (release.ROOT / ".github" / "workflows" / "storyboard.yml").read_text(encoding="utf-8")
    assert "video_music.mp4" not in story and "tr ' ' '_'" in story
    json.dumps(LIVE["releases"])
