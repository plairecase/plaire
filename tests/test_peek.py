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
    assert up == ["_autoedit_state/peek/Done__2026-12-21__x21a__video_music.mp4.jpg",
                  "_autoedit_state/peek/Done__2026-12-21__x21a__video_music_small.mp4"]                  # лист и лёгкая копия


def test_done_path_cannot_climb_out(monkeypatch):
    monkeypatch.setattr(ps.drive, "list_files_recursive", lambda folder: 1 / 0)
    assert ps.main(["--", "Done/../Videos"]) == 1


def test_moments_names_with_minus_and_cuts():
    assert ps.moments("IMG_1955.mov@1.5+2.9, -674.MP4@6.5+0.3-3.3") == [
        ("IMG_1955.mov", [1.5, 2.9], []), ("-674.MP4", [6.5], [(0.3, 3.3)])]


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
    assert ps.pieces("A.MOV@1.5+2-4,нет.MOV@1", cfg) == 0
    st = cfg["drive"]["state"]
    assert up == [f"{st}/peek/full_A.MOV_1.50.jpg", f"{st}/peek/cut_A.MOV_2.00.mp4"]
    assert cmds[1][cmds[1].index("-t") + 1] == "2.000"


def _copies(monkeypatch, tmp_path, vids, have, broken=()):
    up, got = [], []
    (tmp_path / "config.json").write_text((ps.ROOT / "config.json").read_text())
    monkeypatch.setattr(ps, "ROOT", tmp_path)
    monkeypatch.setattr(ps.drive, "list_files_recursive", lambda folder: vids)
    monkeypatch.setattr(ps.drive, "list_files", lambda folder, missing_ok=False: have)

    def dl(folder, path, dest, size=None, fid=None):
        got.append(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"0")
        return dest

    def run(cmd, **kw):
        if any(b in " ".join(cmd) for b in broken):
            return subprocess.CompletedProcess(cmd, 1, "", "битый файл")
        Path(cmd[-1]).write_bytes(b"x")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(ps.drive, "download", dl)
    monkeypatch.setattr(ps.drive, "upload_dir", lambda local, path: up.extend(
        (f"{path}/{f.name}", int(f.stat().st_mtime)) for f in sorted(local.iterdir())))
    monkeypatch.setattr(ps.subprocess, "run", run)
    return got, up


def _v(path, t):
    return {"Path": path, "Name": path.split("/")[-1], "Size": 1, "ID": path, "ModTime": t}


def test_copies_for_crm_only_new_and_replaced(monkeypatch, tmp_path):
    """«Done» целиком: копия и кадр — только у роликов без копии или заменённых; тестовые папки и Done не трогаются."""
    vids = [_v("2026-12-24/1/video_music.mp4", "2026-12-23T22:47:52.352Z"), _v("2026-12-24/1/caption_tiktok.txt", "2026-12-23T23:57:03Z"),
            _v("2026-12-23/4/video_music.mp4", "2026-12-23T19:11:47.250Z"), _v("2026-12-22/1/video_music.mp4", "2026-12-22T14:25:12.963123456Z"),
            _v("_agents_TEST/29/video_music.mp4", "2026-12-24T00:30:00Z")]
    have = [{"Name": "Done__2026-12-23__4__video_music_small.mp4", "ModTime": "2026-12-23T19:11:47Z"},
            {"Name": "Done__2026-12-23__4__video_music_poster.jpg", "ModTime": "2026-12-23T19:11:47Z"},
            {"Name": "Done__2026-12-24__1__video_music_small.mp4", "ModTime": "2026-12-23T20:00:00Z"}]      # копия прошлого варианта
    got, up = _copies(monkeypatch, tmp_path, vids, have)
    assert ps.main(["--", "Done"]) == 0
    assert got == ["2026-12-24/1/video_music.mp4", "2026-12-22/1/video_music.mp4"]
    st = "_autoedit_state/peek/Done__2026-12-"
    assert [p for p, _ in up] == [st + "24__1__video_music_poster.jpg", st + "24__1__video_music_small.mp4",
                                  st + "22__1__video_music_poster.jpg", st + "22__1__video_music_small.mp4"]
    assert [t for _, t in up] == [1798066072] * 2 + [1797949512] * 2                 # время копии = время ролика


def test_copies_last_days_and_one_broken_video(monkeypatch, tmp_path):
    vids = [_v(f"2026-12-{d:02d}/1/video_music.mp4", f"2026-12-{d:02d}T07:00:00Z") for d in range(1, 21)]
    got, up = _copies(monkeypatch, tmp_path, vids, [], broken=("2026-12-20",))
    assert ps.main(["--", "Done"]) == 1                                                # о сбое видно, остальные сделаны
    assert len(got) == ps.COPY_DAYS and got[-1].startswith("2026-12-07")
    assert len(up) == 2 * (ps.COPY_DAYS - 1)


def test_copies_stop_in_time_and_go_on_next_run(monkeypatch, tmp_path, capsys):
    """24.12: Диск отвечал минуту на файл, запуск сняли по времени. Теперь останавливается сам — без ошибки, новые первыми."""
    vids = [_v(f"2026-12-{d:02d}/1/video_music.mp4", f"2026-12-{d:02d}T07:00:00Z") for d in range(1, 6)]
    got, up = _copies(monkeypatch, tmp_path, vids, [])
    clock = iter([0, 1, ps.COPY_BUDGET_S - 1, *[ps.COPY_BUDGET_S + 1] * 9])
    monkeypatch.setattr(ps.time, "monotonic", lambda: next(clock))
    assert ps.main(["--", "Done"]) == 0
    assert got == ["2026-12-05/1/video_music.mp4", "2026-12-04/1/video_music.mp4"] and len(up) == 4
    assert "ещё 3 — в следующий раз" in capsys.readouterr().out


def test_light_copy_always_fits_the_connector(monkeypatch, tmp_path):
    sizes, crf = iter([ps.LIGHT_MAX + 1, ps.LIGHT_MAX - 1]), []

    def run(cmd, **kw):
        crf.append(cmd[cmd.index("-crf") + 1])
        with open(cmd[-1], "wb") as f:
            f.truncate(next(sizes))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(ps.subprocess, "run", run)
    assert ps.light(tmp_path / "a.mp4", tmp_path / "b.mp4") == "" and crf == ["21", "26"]
