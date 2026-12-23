"""Предпросмотр, записанный как ролик дня (18.12 после полуночи по Таллину), — обратно в тест."""
import json

import pytest

from analyze import drive
from scripts import undo_preview as up


def _item(folder, segs, n=1):
    return {"id": f"2026-12-19_{n:02d}", "source_clips": segs,
            "files": {"music": f"{folder}/video_music.mp4", "caption_tiktok": f"{folder}/caption_tiktok.txt"}}


def test_drops_only_the_preview_runs_from_used():
    a, b = ["f1#0.56-2.88", "f2#3.58-5.91"], ["f1#0.30-2.62", "f3#1.00-3.00"]
    days = [{"date": "2026-12-18", "segments": a}, {"date": "2026-12-19", "segments": a},
            {"date": "2026-12-19", "segments": b}, {"date": "2026-12-19", "segments": ["other#0-1"]}]
    keep, n = up.drop_days(days, [_item("2026-12-19/1", a), _item("2026-12-19/2", b)])
    assert n == 2 and keep == [days[0], days[3]]          # тот же монтаж вчера и чужой запуск дня — остаются


def test_drops_log_lines_of_moved_folders_and_rewrites_paths():
    log = "\n".join(json.dumps({"date": "2026-12-19", "folder": f}) for f in ("2026-12-18/1", "2026-12-19/1",
                                                                             "2026-12-19/2")) + "\n"
    text, n = up.drop_log(log, {"2026-12-19/1", "2026-12-19/2"})
    assert n == 2 and json.loads(text.strip())["folder"] == "2026-12-18/1"
    it = up.moved_item(_item("2026-12-19/1", []), "2026-12-19/1", "_xmas_TEST/9")
    assert it["files"]["music"] == "_xmas_TEST/9/video_music.mp4" and it["preview"] is True


def test_move_only_video_folders_inside_done():
    for src, dst in (("Done/2026-12-19", "Done/_xmas_TEST/9"), ("Videos/x/1", "Done/_xmas_TEST/9"),
                     ("Done/2026-12-19/1", "3D/_xmas_TEST/9")):
        with pytest.raises(drive.DriveError):
            drive.move_video_folder(src, dst)


def test_preview_prefix_and_future_date():
    import datetime as dt
    from scripts import make_videos as mv
    assert mv.split_preview("preview:xmas:2026-12-19:x19a") == ("xmas:2026-12-19:x19a", True)
    assert mv.split_preview("xmas:2026-12-19:x19a") == ("xmas:2026-12-19:x19a", False)
    assert mv.split_preview(None) == (None, False)
    d18, d19 = dt.date(2026, 12, 18), dt.date(2026, 12, 19)
    assert mv.is_preview(False, [d19], d18)                     # сценарий завтрашнего дня — предпросмотр
    assert not mv.is_preview(False, [d19], d19)                 # после полуночи по Таллину — уже ролик дня…
    assert mv.is_preview(True, [d19], d19)                      # …если не сказано preview: (18.12)
    assert not mv.is_preview(False, [], d19)


def test_any_preview_goes_to_test_folder_not_day_folder():
    """19.12: «preview:daily:…» клал ролик в Done/<сегодня> — ежедневный запуск дня пропустил бы свой ролик."""
    import datetime as dt
    from scripts import make_videos as mv
    d19, d20 = dt.date(2026, 12, 19), dt.date(2026, 12, 20)
    assert mv.run_folder(d19, None, [], True) == "_xmas_TEST"
    assert mv.run_folder(d19, None, [], False) == "2026-12-19"
    assert mv.run_folder(d19, d20, [], False) == "_xmas_TEST"
    assert mv.run_folder(d19, None, ["2026-12-19"], False) == "2026-12-19"
    assert mv.run_folder(d19, None, ["2026-12-19", "2026-12-20"], False) == "_xmas_TEST"


def test_script_file_of_agents_is_not_the_script_of_the_day():
    """23.12: «preview:agents/scripts/trial_studio.json» искал сценарий на сегодня и падал."""
    from scripts import make_videos as mv
    path, preview = mv.split_preview("preview:agents/scripts/trial_studio.json")
    assert preview and mv.agents_source(path) == "file" and mv.agents_source(path + ":trial_studio_handbag_black") == "file"
    assert mv.agents_source("agents") == mv.agents_source("agents:2026-12-27") == "day"
    assert [mv.agents_source(x) for x in (None, "", "daily:black", "xmas:2026-12-19:x19a", "work/x.json")] == [None] * 5
