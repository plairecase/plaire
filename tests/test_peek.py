"""Раскадровка готовых роликов дня (владелец 21.12 «пересмотри всю систему монтажа как критик»): папка Done/<день>
→ по листу на каждый .mp4, на Диск в _autoedit_state/peek; ролик только читается. Без Диска и без ffmpeg."""
import subprocess
from pathlib import Path

from scripts import peek_source as ps


def test_done_folder_gives_one_sheet_per_video(monkeypatch, tmp_path):
    up, got = [], []
    (tmp_path / "config.json").write_text((ps.ROOT / "config.json").read_text())
    monkeypatch.setattr(ps, "ROOT", tmp_path)
    monkeypatch.setattr(ps.drive, "list_files_recursive", lambda folder: [
        {"Path": "x21a/video_music.mp4", "Size": 10, "ID": "a"}, {"Path": "x21a/caption.txt", "Size": 1, "ID": "b"}])

    def dl(folder, path, dest, size=None, fid=None):
        got.append((folder, path))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"0")
        return dest

    def run(cmd, **kw):
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"jpg")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return subprocess.CompletedProcess(cmd, 0, "12.5\n", "")

    monkeypatch.setattr(ps.drive, "download", dl)
    monkeypatch.setattr(ps.drive, "upload", lambda local, path: up.append(path))
    monkeypatch.setattr(ps.subprocess, "run", run)
    assert ps.main(["--fps", "2", "--", "Done/2026-12-21"]) == 0
    assert got == [("Done/2026-12-21", "x21a/video_music.mp4")]
    assert up == ["_autoedit_state/peek/Done__2026-12-21__x21a__video_music.mp4.jpg"]


def test_done_path_cannot_climb_out(monkeypatch):
    monkeypatch.setattr(ps.drive, "list_files_recursive", lambda folder: 1 / 0)
    assert ps.main(["--", "Done/../Videos"]) == 1
