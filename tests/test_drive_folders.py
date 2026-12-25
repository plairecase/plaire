"""Папка нового дня: её отсутствие видно сразу, а сбой Диска не принимаем за пустую папку (analyze/drive.list_dirs)."""
import json
from types import SimpleNamespace as NS

import pytest

from analyze import drive

TREE = {"": ["Done"], "Done": ["2026-12-24", "2026-12-25"], "Done/2026-12-24": ["1", "2"], "Done/2026-12-25": []}


@pytest.fixture
def disk(monkeypatch):
    """rclone lsjson на дереве TREE; busy — папки, на которые Диск сначала отвечает «нет такой»."""
    calls, busy, slept = [], {}, []

    def run(cmd, **_):
        folder = cmd[2].removeprefix(drive.REMOTE)
        calls.append(folder)
        if busy.get(folder, 0) > 0 or folder not in TREE:
            busy[folder] = busy.get(folder, 0) - 1
            return NS(returncode=3, stdout="", stderr="ERROR : error listing: directory not found")
        return NS(returncode=0, stdout=json.dumps([{"Name": n} for n in TREE[folder]]), stderr="")
    monkeypatch.setattr(drive.subprocess, "run", run)
    monkeypatch.setattr("time.sleep", slept.append)
    return NS(calls=calls, busy=busy, slept=slept)


def test_folder_of_a_new_day_is_known_to_be_missing_at_once(disk):
    assert drive.list_dirs("Done/2026-12-26") == [] and disk.slept == []
    assert drive.list_dirs("Done/2026-12-26/1/2") == [] and disk.slept == []                  # и папок над ней тоже нет


def test_missing_folder_and_silent_drive_are_different_answers(disk, monkeypatch):
    """list_dirs на сбой отвечает «пусто»; has_dir — ошибкой: «папки нет» значит «ролик убрал владелец» (planner/release)."""
    assert drive.has_dir("Done/2026-12-24/2") and not drive.has_dir("Done/2026-12-24/3") and not drive.has_dir("Done/2026-12-26/1")
    disk.busy["Done/2026-12-24"] = 2
    assert drive.has_dir("Done/2026-12-24/1")
    monkeypatch.setattr(drive.subprocess, "run", lambda *a, **k: NS(returncode=1, stdout="", stderr="ERROR : 403 forbidden"))
    assert drive.list_dirs("Done/2026-12-24") == []
    with pytest.raises(drive.DriveError):
        drive.has_dir("Done/2026-12-24/1")


def test_busy_drive_is_not_taken_for_an_empty_day(disk):
    """Иначе новый ролик лёг бы в папку 1 поверх готового."""
    disk.busy["Done/2026-12-24"] = 2
    assert drive.list_dirs("Done/2026-12-24") == ["1", "2"] and disk.slept
    assert drive.list_dirs("Done/2026-12-25") == []
