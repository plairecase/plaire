"""Раскадровка готовых роликов дня (владелец 21.12 «пересмотри всю систему монтажа как критик»): папка Done/<день>
→ по листу на каждый .mp4, на Диск в _autoedit_state/peek; ролик только читается. Без Диска и без ffmpeg."""
import subprocess
from pathlib import Path

from scripts import peek_source as ps


def test_done_folder_gives_a_sheet_and_a_light_copy_per_video(monkeypatch, tmp_path):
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
    assert sorted(up) == ["_autoedit_state/peek/Done__2026-12-21__x21a__video_music.mp4.jpg",
                          "_autoedit_state/peek/Done__2026-12-21__x21a__video_music_small.mp4"]          # лист и лёгкая копия, уходят вместе


def test_done_path_cannot_climb_out(monkeypatch):
    monkeypatch.setattr(ps.drive, "list_files_recursive", lambda folder: 1 / 0)
    assert ps.main(["--", "Done/../Videos"]) == 1


def test_moments_names_with_minus_and_cuts():
    assert ps.moments("IMG_1955.mov@1.5+2.9, -674.MP4@6.5+0.3-3.3+0=3") == [
        ("IMG_1955.mov", [1.5, 2.9], [], []), ("-674.MP4", [6.5], [(0.3, 3.3)], [(0.0, 3.0)])]


def test_pieces_go_only_to_the_state_folder(monkeypatch, tmp_path):
    up, cmds = [], []
    monkeypatch.setattr(ps, "ROOT", tmp_path)
    monkeypatch.setattr(ps.drive, "read_json", lambda *a: {"files": {"1": {"name": "A.MOV", "probe": {"hdr": False}}}})

    def dl(folder, path, dest, size=None, fid=None):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"0")
        return dest

    def run(cmd, **kw):
        cmds.append(cmd)
        Path(cmd[-1]).write_bytes(b"x")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(ps.drive, "download", dl)
    monkeypatch.setattr(ps.drive, "upload", lambda local, path: up.append(path))
    monkeypatch.setattr(ps.subprocess, "run", run)
    import json
    cfg = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text())
    assert ps.pieces("A.MOV@1.5+2-4+0=3,нет.MOV@1", cfg) == 0
    st = cfg["drive"]["state"]
    assert up == [f"{st}/peek/full_A.MOV_1.50.jpg", f"{st}/peek/cut_A.MOV_2.00.mp4", f"{st}/peek/raw_A.MOV_0.00.mov"]
    assert cmds[1][cmds[1].index("-t") + 1] == "2.000"
    assert "copy" in cmds[2] and "-vf" not in cmds[2]                # как снято: ни пересжатия, ни перевода из HDR
