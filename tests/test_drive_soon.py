"""Чтение с Диска заранее (analyze/drive.soon): 26.12 сборка читала файлы по очереди и на каждом ждала своей минуты —
теперь всё, что понадобится, она запрашивает сразу. Без Диска и без rclone."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

import pytest

from analyze import drive
from render import front
from scripts import make_videos as mv


@pytest.fixture
def disk(monkeypatch):
    """rclone на словаре files; fail — сколько раз подряд файл не читается."""
    d = NS(files={}, asked=[], fail={}, gate=None)

    def run(cmd, **kw):
        path = cmd[2].removeprefix(drive.REMOTE)
        d.asked.append(path)
        if d.gate:
            d.gate.wait(5)
        if d.fail.get(path, 0) > 0:
            d.fail[path] -= 1
            return NS(returncode=1, stdout="", stderr="ERROR : 403 rateLimitExceeded")
        if cmd[1] == "rcat":
            d.files[path] = kw["input"]
        elif cmd[1] == "copyto":
            mv.Path(cmd[3]).write_text(d.files[path])
        elif cmd[1] == "cat" and path not in d.files:
            return NS(returncode=3, stdout="", stderr="ERROR : object not found")
        return NS(returncode=0, stdout=d.files.get(path, ""), stderr="")
    monkeypatch.setattr(drive.subprocess, "run", run)
    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(drive, "_early", {})
    with ThreadPoolExecutor(drive.AT_ONCE) as pool:        # чтения, которых никто не дождался, кончаются вместе со своим тестом
        monkeypatch.setattr(drive, "_pool", pool)
        yield d


def test_everything_is_asked_at_once_and_given_once(disk):
    disk.files = {f"_autoedit_state/{n}.json": json.dumps({"n": n}) for n in "abc"}
    disk.gate = threading.Barrier(3)                       # откроется, только когда спросят все три: по очереди встали бы тут
    for n in "abc":
        drive.soon("read_json", f"_autoedit_state/{n}.json")
    assert [drive.read_json(f"_autoedit_state/{n}.json", None) for n in "abc"] == [{"n": n} for n in "abc"]
    disk.gate = None
    disk.files["_autoedit_state/a.json"] = '{"n": "new"}'  # второй раз читают перед записью: нужен свежий файл
    assert drive.read_json("_autoedit_state/a.json", None) == {"n": "new"} and len(disk.asked) == 4


def test_a_missing_or_refused_file_is_read_as_usual(disk):
    drive.soon("read_json", "_autoedit_state/no.json")
    assert drive.read_json("_autoedit_state/no.json", {"d": 1}) == {"d": 1}
    disk.files["_autoedit_state/x.json"] = "[1]"
    disk.fail["_autoedit_state/x.json"] = 1                # Диск отказал заранее — читаем ещё раз, обычным порядком
    drive.soon("read_json", "_autoedit_state/x.json")
    assert drive.read_json("_autoedit_state/x.json", None) == [1]
    disk.fail["_autoedit_state/x.json"] = 9
    with pytest.raises(drive.DriveError):
        drive.read_json("_autoedit_state/x.json", None)    # сбой — не «файла нет»


def test_own_write_beats_what_was_read_before(disk):
    disk.files["_autoedit_state/x.json"] = "[1]"
    drive.soon("read_json", "_autoedit_state/x.json")
    drive.write_json("_autoedit_state/x.json", [2])
    assert drive.read_json("_autoedit_state/x.json", None) == [2]


def test_a_file_is_downloaded_once(disk, tmp_path):
    disk.files["Music/a.mp3"] = "abc"
    drive.soon("download", "Music", "a.mp3", tmp_path / "a.mp3", size=3, file_id="i")
    drive.soon("download", "Music", "a.mp3", tmp_path / "a.mp3", size=3, file_id="i")
    assert drive.download("Music", "a.mp3", tmp_path / "a.mp3", size=3, file_id="i").read_text() == "abc"
    assert drive.download("Music", "a.mp3", tmp_path / "a.mp3", size=3, file_id="i") and disk.asked == ["Music/a.mp3"]


def test_build_asks_for_its_start_at_once(disk, monkeypatch, tmp_path):
    """Записи о соседях и обе 3D-модели приходят в фоне; главные файлы уже спрошены, когда до них дойдёт сборка."""
    monkeypatch.setattr(mv, "REMOTION", tmp_path)
    cfg = {"drive": {"state": "_autoedit_state", "music": "Music", "sfx": "SFX", "models3d": "3D"}}
    disk.files = {"3D": json.dumps([{"Name": n, "Size": 1, "ID": n} for n in ("case-cognac-open-rig.glb", "case-black-open-rig.glb")]),
                  "3D/case-cognac-open-rig.glb": "c", "3D/case-black-open-rig.glb": "b",
                  "_autoedit_state/used.json": '{"days": [1]}', "Music": "[]", "SFX": "[]"}
    notes, models = mv.read_early(cfg, "2027-01-08")
    got, said = models.result()
    assert got == {"cognac": "models/cognac.glb", "black": "models/black.glb"} and len(said) == 2
    assert (tmp_path / "public/models/black.glb").read_text() == "b" and notes.result().ready().at == "_autoedit_state/previews"
    assert drive.read_json("_autoedit_state/used.json", None) == {"days": [1]} and drive.list_files("Music") == []
    assert all(job.exception() is None for job in list(drive._early.values()))                 # остальные ждут сборку уже прочитанными
    for f in ("used.json", "clips_index.json", "calendar.json", "agents/chosen/2027-01-08.json", "agents/bank.json"):
        assert disk.asked.count(f"_autoedit_state/{f}") == 1


def test_masks_of_a_piece():
    """Какие маски качать заранее: те же куски, что возьмёт make, и только они."""
    for name, d in front.takes().items():
        for stem, at, n in d["pieces"]:
            got = front.files(name, at + 0.1, at + n / front.FPS - 0.1)
            assert {f"{stem}.mp4", f"{stem}.mkv"} <= set(got) and len(got) % 2 == 0
        assert not front.files(name, 900.0, 901.0)
    assert front.files("нет такого.mov", 0.0, 1.0) == []


def test_an_unreadable_take_is_not_remembered_as_having_no_case(monkeypatch):
    """Замеры планов живут на Диске месяцами: сбой чтения кадра не должен стать «чехла тут не найти»."""
    from planner import media
    monkeypatch.setattr(media.subprocess, "run", lambda *a, **k: NS(returncode=1, stdout=b"", stderr=b"moov atom not found"))
    with pytest.raises(RuntimeError, match="не прочитался"):
        media.fg_extent(media.Path("x.mov"), 0.0, 2.0, False)
    grey = b"\x80" * (270 * 480 * 3)                       # кадр есть, предмета на нём нет — это уже ответ
    monkeypatch.setattr(media.subprocess, "run", lambda *a, **k: NS(returncode=0, stdout=grey, stderr=b""))
    assert media.fg_extent(media.Path("x.mov"), 0.0, 2.0, False) is None
