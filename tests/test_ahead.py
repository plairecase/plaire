"""Ролики собираются на дни вперёд, чтобы их посмотрели до публикации (владелец 25.12 «Делай первый»): planner/ahead, ночь в
planner/release и вечерние агенты."""
import datetime as dt
import json

import pytest

from agents import evening
from analyze import drive as real_drive
from planner import ahead, release
from scripts import make_videos as mv, tidy_drive
from tests.test_release import Disk, LIVE
from tests.test_shelf import CFG as SHELF_CFG, PV, disk, laid, preview, publish  # noqa: F401 — фикстуры

ROOT = release.ROOT
D28 = dt.date(2026, 12, 28)
day = lambda n: D28 + dt.timedelta(days=n)                                                        # noqa: E731
CFG = {**SHELF_CFG, "ahead": {"enabled": True, "days": 5, "tries": 2}}
NOTE = "_autoedit_state/film/ahead.json"
CHOSEN = "_autoedit_state/agents/chosen/{}.json"


def test_the_live_settings_look_a_week_and_more_ahead():
    a = LIVE["ahead"]
    assert a["enabled"] and a["days"] >= 9 and a["tries"] == 2                                     # неделя и запас на замену слабых


# ------------------------------------------------------------------ что на какой день назначено
def test_the_line_in_config_wins_over_the_system(disk):
    ahead.assign(disk, CFG, D28, "_agents_TEST/50", D28, print)
    ahead.assign(disk, CFG, day(2), "_agents_TEST/51", D28, print)
    got = ahead.load(disk, CFG)
    assert release.planned(got) == {"2026-12-28": PV, "2026-12-30": "_agents_TEST/51"}
    assert "2026-12-30" not in CFG["releases"] and release.due(got, day(2)) == "_agents_TEST/51"   # сами настройки не тронуты


def test_the_last_good_build_of_the_day_comes_out(disk):
    for n in (51, 52):
        ahead.assign(disk, CFG, day(2), f"_agents_TEST/{n}", D28, print)
    assert release.due(ahead.load(disk, CFG), day(2)) == "_agents_TEST/52"
    said = []                                   # в журнале — то, что будет: прежняя сборка — не назначение человека (1.01)
    ahead.assign(disk, ahead.load(disk, CFG), day(2), "_agents_TEST/53", D28, said.append)
    ahead.assign(disk, ahead.load(disk, CFG), D28, "_agents_TEST/54", D28, said.append)
    assert said == ["2026-12-30: выйдет _agents_TEST/53", f"2026-12-28: _agents_TEST/54 прошёл ворота; назначен «{PV}»"]


def test_a_refused_video_never_returns(disk):
    """Владелец убрал папку: ни строка в config, ни прежняя слабая сборка этого дня её не вернут, а новая — выйдет."""
    ahead.assign(disk, CFG, D28, "_agents_TEST/40", D28, print)
    cfg = ahead.refuse(disk, ahead.load(disk, CFG), "2026-12-28", PV, dt.date(2026, 12, 27), print)
    assert release.due(cfg, D28) is None and release.due(ahead.load(disk, CFG), D28) is None
    ahead.assign(disk, cfg, D28, "_agents_TEST/60", dt.date(2026, 12, 27), print)
    assert release.due(ahead.load(disk, CFG), D28) == "_agents_TEST/60"


def test_unread_note_is_an_error_not_an_empty_plan(disk):
    """Диск отвечает «нет такого файла» и когда занят: без записи готовый ролик пропал бы из плана, а его папка — в корзину."""
    assert ahead.load(disk, CFG)["releases"] == CFG["releases"]                                    # записи ещё нет — это не сбой
    ahead.assign(disk, CFG, day(2), "_agents_TEST/51", D28, print)
    real, left = disk.read_json, [1]

    def busy(path, default):
        if path == NOTE and left[0]:
            left[0] -= 1
            return default
        return real(path, default)
    disk.read_json = busy
    assert release.due(ahead.load(disk, CFG), day(2)) == "_agents_TEST/51"                         # переспросили
    left[0] = 2
    with pytest.raises(RuntimeError, match="не прочитался"):
        ahead.load(disk, CFG)


def test_old_days_leave_the_note(disk):
    ahead.assign(disk, CFG, D28, "_agents_TEST/51", D28, print)
    ahead.assign(disk, CFG, day(40), "_agents_TEST/52", day(39), print)
    assert list(disk.read_json(NOTE, None)["days"]) == ["2027-02-06"]


# ------------------------------------------------------------------ какой день собирать этой ночью
def test_first_free_day_ahead(disk):
    cfg = ahead.load(disk, {**CFG, "releases": {"2026-12-29": "a", "2026-12-30": PV, "2026-12-29 ": "b"}})
    assert ahead.next_day(disk, cfg, D28) == (day(1), False)                                       # «a» — не ролик: день свободен
    cfg = {**CFG, "releases": {day(k).isoformat(): PV for k in (1, 2, 4)}}
    assert ahead.next_day(disk, cfg, D28) == (day(3), False)
    assert ahead.next_day(disk, {**CFG, "releases": {day(k).isoformat(): PV for k in range(1, 6)}}, D28) is None
    assert ahead.next_day(disk, {**cfg, "ahead": {**CFG["ahead"], "enabled": False}}, D28) is None and ahead.next_day(disk, {**cfg, "ahead": {}}, D28) is None


def test_failed_build_gets_another_script_and_then_a_human(disk):
    """Ворота не пройдены — на тот же день другой сценарий; дважды не вышло — день ждёт человека, собираем следующий."""
    cfg = {**CFG, "releases": {}}
    disk.put(CHOSEN.format(day(1)), {"winner": "one"})
    assert ahead.next_day(disk, cfg, D28) == (day(1), False)                                       # сценарий есть, сборки не было — собрать
    release.keep(disk, cfg, day(1), "_agents_TEST/70", {"script_id": "one", "publish": False}, {})
    assert ahead.next_day(disk, cfg, D28) == (day(1), True)
    disk.put(CHOSEN.format(day(1)), {"winner": "two"})
    assert ahead.next_day(disk, cfg, D28) == (day(1), False)
    release.keep(disk, cfg, day(1), "_agents_TEST/71", {"script_id": "two", "publish": False}, {})
    assert ahead.next_day(disk, cfg, D28) == (day(2), False)
    disk.put(CHOSEN.format(day(2)), {"winner": None, "attempts": 2})
    assert ahead.next_day(disk, cfg, D28) == (day(3), False)


def test_film_moved_by_hand_leaves_its_old_day(disk):
    """Человек поставил собранный ролик на другой день: прежний день свободен, дважды он не выходит."""
    ahead.assign(disk, CFG, day(4), "_agents_TEST/70", D28, print)
    ahead.assign(disk, CFG, day(5), "_agents_TEST/71", D28, print)
    got = ahead.load(disk, {**CFG, "releases": {day(2).isoformat(): "_agents_TEST/70"}})["releases"]
    assert got == {day(2).isoformat(): "_agents_TEST/70", day(5).isoformat(): "_agents_TEST/71"}


def test_freed_day_does_not_get_the_same_script_again(disk):
    """Ролик прошёл ворота, а день снова свободен: его выложили раньше или поставили на другой день — второй такой же не нужен."""
    cfg = {**CFG, "releases": {}}
    disk.put(CHOSEN.format(day(1)), {"winner": "one"})
    release.keep(disk, cfg, day(1), "_agents_TEST/70", {"script_id": "one", "publish": True}, {})
    assert ahead.next_day(disk, cfg, D28) == (day(1), True)
    disk.put(CHOSEN.format(day(1)), {"winner": "two"})
    assert ahead.next_day(disk, cfg, D28) == (day(1), False)                                       # новый написан — собрать


# ------------------------------------------------------------------ ночь: разложить новое, выпустить сегодняшний
def test_the_night_lays_new_days_before_the_video_of_today(laid, tmp_path, monkeypatch):  # noqa: F811
    """Папка дня впереди появилась бы позже сегодняшней — и во вкладке стояла бы над ней."""
    preview(laid, 50, day(2), b"n" * 60, script="valet", color="cognac")
    ahead.assign(laid, CFG, day(2), "_agents_TEST/50", D28, print)
    order, real = [], laid.copy
    monkeypatch.setattr(laid, "copy", lambda src, path: (order.append(path), real(src, path)))
    assert release.night(laid, ahead.load(laid, CFG), D28, tmp_path, print) == 0
    assert [p for p in order if p.startswith("Done/")] == ["Done/2026-12-30/30 декабря/30 декабря.mp4", "Done/2026-12-28/28 декабря/28 декабря.mp4"]
    assert laid.days()[-1]["date"] == "2026-12-28" and "Done/_agents_TEST/50" in laid.bin          # вышел сегодняшний; проба лежит под датой
    order.clear()
    assert release.night(laid, ahead.load(laid, CFG), D28, tmp_path, print) == 0 and order == []   # второй раз — ничего нового


def test_a_day_checked_alone_still_knows_the_other_captions(laid, tmp_path, capsys):  # noqa: F811
    preview(laid, 44, day(2), b"n" * 60)                                                           # то же описание, что у 28-го
    preview(laid, 50, day(2), b"n" * 60, script="valet", color="cognac")
    it = laid.read_json("_autoedit_state/previews/2026-12-30_50.json", None)
    was = laid.read_json("_autoedit_state/previews/2026-12-28_44.json", None)
    it["memory"]["caption_texts"] = was["memory"]["caption_texts"]
    laid.put("_autoedit_state/previews/2026-12-30_50.json", it)
    ahead.assign(laid, CFG, day(2), "_agents_TEST/50", D28, print)
    assert release.check(laid, ahead.load(laid, CFG), dt.date(2026, 12, 27), tmp_path, only={"2026-12-30"})
    assert "Done/2026-12-30/30 декабря/30 декабря.mp4" not in laid.f and "Done/2026-12-28/28 декабря/28 декабря.mp4" in laid.f


def test_the_check_takes_the_days_asked(laid, tmp_path, monkeypatch):  # noqa: F811
    """Сменили ролик одного дня — остальные тринадцать не перепроверяем: при занятом Диске это час (26.12)."""
    asked = []
    monkeypatch.setattr(ahead, "load", lambda drive, cfg: cfg)
    monkeypatch.setattr("planner.posted.early", lambda drive, cfg, today: cfg)
    monkeypatch.setattr(release, "check", lambda *a, only=None: asked.append(only) or [])
    assert release.main(["--check", "--days", "2026-12-27, 2026-12-30"]) == 0 and release.main(["--check", "--days", ""]) == 0
    assert asked == [{"2026-12-27", "2026-12-30"}, None]
    with pytest.raises(SystemExit):
        release.main(["--check", "--days", "27.12"])
    film = (ROOT / ".github" / "workflows" / "hybrid_film.yml").read_text(encoding="utf-8")
    assert "DAYS: ${{ inputs.days }}" in film and '--check --days "$DAYS"' in film


def test_the_night_asks_the_drive_little(laid, tmp_path, monkeypatch):  # noqa: F811
    """Ночью одна команда Диску — 15–20 с (25.12), на шаг 25 минут: дней впереди больше — вопросов почти столько же."""
    for k in range(2, 7):
        preview(laid, 50 + k, day(k), bytes([65 + k]) * 60, script=f"valet{k}", color="cognac")
        it = laid.read_json(f"_autoedit_state/previews/{day(k)}_{50 + k}.json", None)
        it["memory"]["caption_texts"] = [{"tiktok": f"{w} plaire.eu #plaire #condomcase #edc", "instagram": f"{w} plaire.eu #plaire #condomcase #edc", "pinned_comment": f"{w}? 👇"}
                                         for w in (("Umbrella", "Passport", "Ticket", "Lighter", "Compass")[k - 2],)]
        laid.put(f"_autoedit_state/previews/{day(k)}_{50 + k}.json", it)
        ahead.assign(laid, CFG, day(k), f"_agents_TEST/{50 + k}", dt.date(2026, 12, 27), print)
    assert release.check(laid, ahead.load(laid, CFG), dt.date(2026, 12, 27), tmp_path) == []
    preview(laid, 60, day(7), b"n" * 60, script="valet", color="black")
    ahead.assign(laid, CFG, day(7), "_agents_TEST/60", D28, print)
    asked = []
    for name in ("list_files", "list_dirs", "has_dir", "all_dirs", "folder_ids", "read_json", "write_json", "copy", "upload_dir", "download_dir", "verify_remote",
                 "download", "remove_video_folder", "move_video_folder"):
        monkeypatch.setattr(laid, name, lambda *a, _f=getattr(laid, name), _n=name, **k: (asked.append(_n), _f(*a, **k))[1])
    assert release.night(laid, ahead.load(laid, CFG), D28, tmp_path, print) == 0
    assert "Done/2027-01-04/4 января/4 января.mp4" in laid.f and laid.days()[-1]["date"] == "2026-12-28"
    assert len(asked) <= 75, sorted((asked.count(x), x) for x in set(asked))


def test_captions_of_the_other_days_wait_in_the_note(laid, tmp_path, monkeypatch):  # noqa: F811
    x = laid.read_json("_autoedit_state/film/shelf.json", None)["2026-12-28"]
    assert x["caps"]["tiktok"].endswith("#datenight")
    laid.put("_autoedit_state/film/shelf.json", {"2026-12-28": {k: v for k, v in x.items() if k != "caps"}})      # запись до 25.12, 17 часов
    release.shelve(laid, CFG, dt.date(2026, 12, 27))
    assert laid.read_json("_autoedit_state/film/shelf.json", None)["2026-12-28"] == x and not laid.bin              # дописали, не перекладывая


def test_a_folder_missing_from_the_big_list_is_asked_again(laid, tmp_path, monkeypatch):  # noqa: F811
    """Общий список папок отстал — ролик с плана не снимаем."""
    monkeypatch.setattr(laid, "all_dirs", lambda folder: set())
    cfg = release.settle(laid, ahead.load(laid, CFG), dt.date(2026, 12, 27), tmp_path, print)
    assert release.due(cfg, D28) == PV


def test_removed_folder_frees_the_day(laid, tmp_path):  # noqa: F811
    """«Не нравится — удалите папку»: ролик снят, день первым в очереди на сборку."""
    laid.remove_video_folder("Done/2026-12-28/28 декабря")
    cfg = release.settle(laid, ahead.load(laid, CFG), dt.date(2026, 12, 27), tmp_path, print)
    assert release.due(cfg, D28) is None and ahead.next_day(laid, cfg, dt.date(2026, 12, 27)) == (D28, False)
    assert laid.list_dirs("Done/2026-12-28") == []                                                 # и та же ночь его не вернёт
    assert release.settle(laid, ahead.load(laid, CFG), dt.date(2026, 12, 27), tmp_path, print)["releases"] == cfg["releases"]


def test_removed_on_the_day_itself_gives_the_day_to_the_agents(laid, tmp_path):  # noqa: F811
    laid.remove_video_folder("Done/2026-12-28/28 декабря")
    assert release.night(laid, ahead.load(laid, CFG), D28, tmp_path, print) == 0
    assert release.due(ahead.load(laid, CFG), D28) is None and not laid.read_json("_autoedit_state/manifests/2026-12-28.json", None)


def test_a_preview_published_from_the_tests_frees_its_day(disk, tmp_path):
    publish(disk, f"Done/{PV}", at="2026-12-26T10:00:00+00:00")
    assert release.check(disk, CFG, dt.date(2026, 12, 27), tmp_path)
    assert release.due(ahead.load(disk, CFG), D28) is None


def test_a_removed_preview_frees_its_day(disk, tmp_path):
    disk.remove_video_folder(f"Done/{PV}")
    assert "убрали" in release.check(disk, CFG, dt.date(2026, 12, 27), tmp_path)[0]
    assert release.due(ahead.load(disk, CFG), D28) is None


def test_night_steps_do_not_hold_each_other(monkeypatch, tmp_path):
    did, log = [], []
    monkeypatch.setattr("planner.posted.early", lambda *a: 1 / 0)
    monkeypatch.setattr(release, "settle", lambda *a: 1 / 0)
    monkeypatch.setattr(release, "put", lambda *a: 1 / 0)
    monkeypatch.setattr("planner.posted.put_away", lambda *a, **k: did.append(a[2]))
    assert release.night(None, CFG, D28, tmp_path, log.append) == 1 and did == [D28] and \
        all(x in y for x, y in zip(("раньше срока", "не разложены", "не вышел"), log))


# ------------------------------------------------------------------ вечерние агенты
class Reached(Exception):
    pass


@pytest.fixture
def eve(laid, monkeypatch, tmp_path):  # noqa: F811
    """Вечерний запуск в ночь на 28-е: его ролик готов."""
    class Now(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 27, 22, 10, tzinfo=tz)
    monkeypatch.setattr(evening.dt, "datetime", Now)
    monkeypatch.setattr(evening, "WORK", tmp_path)
    monkeypatch.setattr(real_drive, "read_json", laid.read_json)
    monkeypatch.setattr(real_drive, "write_json", laid.write_json)
    monkeypatch.setattr(real_drive, "list_files", laid.list_files)
    monkeypatch.setattr(evening, "load_state", lambda drive, cfg, day: (_ for _ in ()).throw(Reached(str(day))))
    conf = tmp_path / "conf"
    conf.mkdir()
    (conf / "config.json").write_text(json.dumps({**LIVE, **CFG}), encoding="utf-8")
    monkeypatch.setattr(evening, "ROOT", conf)
    laid.order = tmp_path / evening.AHEAD
    return laid


def test_the_evening_writes_for_the_first_free_day(eve, capsys):
    assert evening.main([]) == 0 and not eve.order.exists()                                        # ролик ещё не в папке дня: ночь — для него
    eve.put("_autoedit_state/manifests/2026-12-28.json", {"items": [{"film": PV}]})
    with pytest.raises(Reached, match="2026-12-29"):
        evening.main([])
    assert "Собираю заранее" in capsys.readouterr().out and not eve.order.exists()                 # сценария нет — и собирать нечего
    eve.put(CHOSEN.format(day(1)), {"winner": "one"})
    assert evening.main([]) == 0 and eve.order.read_text() == "2026-12-29"                         # сценарий ждёт — собрать по нему
    eve.order.unlink()
    release.keep(eve, CFG, day(1), "_agents_TEST/70", {"script_id": "one", "publish": False}, {})
    with pytest.raises(Reached, match="2026-12-29"):                                               # по нему уже не вышло — пишем другой
        evening.main([])


def test_a_day_named_by_hand_is_not_moved(eve, capsys):
    eve.put("_autoedit_state/manifests/2026-12-28.json", {"items": [{"film": PV}]})
    assert evening.main(["--day", "2026-12-28"]) == 0 and not eve.order.exists() and "не пишем" in capsys.readouterr().out


def test_a_new_script_replaces_the_failed_one(eve, monkeypatch):
    """Прежний сценарий ворота не прошёл: победителя нет — берём из запаса, а не собираем прежний ещё раз."""
    eve.put("_autoedit_state/manifests/2026-12-28.json", {"items": [{"film": PV}]})
    eve.put(CHOSEN.format(day(1)), {"winner": "one", "script": {"id": "one"}, "attempts": 1})
    release.keep(eve, CFG, day(1), "_agents_TEST/70", {"script_id": "one", "publish": False}, {})
    state = {"shots": [], "archive": [], "budget": {}, "calendar": None, "bank": {}, "trends": {"date": "2026-12-27"}, "used": {"days": []}}
    monkeypatch.setattr(evening, "load_state", lambda *a: state)
    monkeypatch.setattr(evening.llm, "make_client", lambda: None)
    monkeypatch.setattr(evening, "run_writer_critic", lambda *a: {"date": "2026-12-29", "winner": None, "why": "нет", "candidates": []})
    monkeypatch.setattr(evening.bank, "fallback", lambda cfg, st, d, out, log: {**out, "winner": "spare", "script": {"id": "spare", "bank": "spare"}})
    monkeypatch.setattr("agents.scout.due", lambda *a: False)
    monkeypatch.setattr(evening, "report", lambda *a: "")
    assert evening.main([]) == 0
    assert eve.read_json(CHOSEN.format(day(1)), None)["winner"] == "spare" and eve.order.read_text() == "2026-12-29"


# ------------------------------------------------------------------ связи
def test_the_night_run_builds_one_video_today_or_ahead():
    """В общей очереди ждёт один запуск, новый вытесняет прежнего: ролик дня и ролик на день впереди вместе не ставим."""
    text = (ROOT / ".github" / "workflows" / "agents_evening.yml").read_text(encoding="utf-8")
    step = text[text.index("- name: Ролик дня — сразу после сценария"):text.index("- name: Отчёт в ветку")]
    assert step.index(f"[ -f work/{evening.AHEAD} ]") < step.index("run videos.yml") < step.index("elif") < step.index("run daily.yml")
    assert 'preview:agents:$d' in step and '"$EVENT" = "schedule"' in step
    look = (ROOT / ".github" / "workflows" / "videos.yml").read_text(encoding="utf-8")
    assert look.index("scripts.make_videos") < look.index("peek_source.py") and "work/preview_folder.txt" in look


def test_the_build_and_the_tidy_up_know_the_days_ahead():
    text = (ROOT / "scripts" / "make_videos.py").read_text(encoding="utf-8")
    assert text.index("cfg = ahead.load(drive, cfg)") < text.index("release.morning(")
    at = text.index("release_mod.keep(")
    assert 'get("publish")' in text[at:at + 300] and "ahead.assign(drive, cfg, pv_day, at_" in text[at:at + 400] and "preview_folder.txt" in text[at:at + 600]
    assert "ahead.load" in (ROOT / "scripts" / "tidy_drive.py").read_text(encoding="utf-8") and tidy_drive.ahead is ahead and mv.ROOT == ROOT
    assert isinstance(Disk(), Disk)
