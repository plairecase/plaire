"""Бриф 20.12: стиль референсов в цифрах (A), ссылки в Reference (B), звуки earshot (C)."""
from __future__ import annotations

import datetime as dt
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from agents import ref_links, style_profile as spf
from analyze import style_metrics as sm
from audio import mix
from planner import style_bias

W, H = 270, 480


# ------------------------------------------------------------------ A: метрики на синтетике
def _bg(seed: int, extra: int = 0) -> np.ndarray:
    import cv2

    r = np.random.default_rng(seed)
    b = r.random(((H + extra) // 24 + 3, (W + extra) // 24 + 3)).astype(np.float32)
    b = cv2.resize(b, (W + extra + 72, H + extra + 72), interpolation=cv2.INTER_CUBIC)
    b = (b - b.min()) / (b.max() - b.min() + 1e-6) * 0.6 + 0.2
    col = r.random(3) * 0.5 + 0.5
    return (np.stack([b * c for c in col], 2) * 255).astype(np.uint8)


def _text(img: np.ndarray, word: str, y: int) -> np.ndarray:
    import cv2

    img = img.copy()
    cv2.putText(img, word, (32, y + 2), cv2.FONT_HERSHEY_DUPLEX, 0.9, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, word, (30, y), cv2.FONT_HERSHEY_DUPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    return img


def test_cut_detector_finds_a_hard_cut_and_a_soft_one_but_not_motion_bumps():
    t = [i / 30 for i in range(150)]
    s = [1.0 + 0.3 * np.sin(i) for i in range(150)]
    s[30] = 40.0                      # резкая склейка
    s[90] = 8.5                       # склейка двух похожих планов: скромный, но резкий пик
    s[60] = 3.5                       # движение — небольшой бугор
    s[61] = 3.0
    cuts = sm.cuts_from_scores(t, s, threshold=12, floor=5, ratio=4)
    assert cuts == [pytest.approx(1.0, abs=0.01), pytest.approx(3.0, abs=0.01)]
    # две оценки ближе 0.25 с — одна склейка (сильнейшая)
    s2 = [1.0] * 60
    s2[20], s2[24] = 20.0, 30.0
    assert sm.cuts_from_scores(t[:60], s2, 12) == [pytest.approx(24 / 30, abs=0.01)]
    # кадр 0 — не склейка
    s3 = [50.0] + [1.0] * 59
    assert sm.cuts_from_scores(t[:60], s3, 12) == []


def test_frame_stats_static_pan_and_zoom():
    import cv2

    st = sm.FrameStats()
    base = _bg(1)[:H, :W]
    for _ in range(20):
        st.add(base)
    assert st.summary([])["motion_avg"] == 0.0
    big = _bg(2, extra=400)
    pan = sm.FrameStats()
    for i in range(20):                                   # 6 px за кадр (10 к/с) на 270 px ≈ 22 % ширины в секунду
        pan.add(np.ascontiguousarray(big[:H, i * 6:i * 6 + W]))
    m = pan.summary([])["motion_avg"]
    assert 15 < m < 30
    zoom = sm.FrameStats()
    img = _bg(3)[:H, :W]
    for i in range(20):
        z = 1.0 + 0.012 * i
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
        zoom.add(cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT))
    assert zoom.summary([])["zooms"] == 1
    assert pan.summary([])["zooms"] == 0


def test_text_ratio_and_changes_count_new_captions_not_animation_frames():
    st = sm.FrameStats()
    bg = _bg(4)[:H, :W]
    frames = [bg] * 10 + [_text(bg, "Condom case", 120)] * 10 + [_text(bg, "Holds two", 120)] * 10 + [bg] * 10
    for f in frames:
        st.add(f)
    r = st.summary([])
    assert r["text_changes"] == 2                         # «Condom case» → «Holds two» на том же месте — 2 надписи
    assert 0.4 <= r["text_frames_ratio"] <= 0.6
    plain = sm.FrameStats()
    for _ in range(10):
        plain.add(bg)
    assert plain.summary([])["text_frames_ratio"] == 0.0


def test_onsets_count_clicks():
    sr = 11025
    x = np.zeros(sr * 4, np.float32)
    for k in range(16):                                   # 4 удара в секунду
        i = int(k * sr / 4)
        x[i:i + 300] = np.sin(np.arange(300) * 0.3) * np.exp(-np.arange(300) / 60)
    v = sm.onsets_from_samples(x, sr)
    assert 3.4 <= v <= 4.1
    assert sm.onsets_from_samples(np.zeros(sr * 2, np.float32), sr) is None


def test_onsets_hear_new_notes_in_dense_music_not_only_loudness_jumps():
    """Плотная музыка: ровный бас и ноты легато 4 в секунду без перепадов громкости — удары всё равно слышны
    (спектральный поток). Прежний счёт по общей громкости тут давал почти ноль."""
    sr = 11025
    n = sr * 4
    freqs = np.repeat([440.0, 554.0, 659.0, 880.0] * 4, -(-n // 16))[:n]
    phase = np.cumsum(2 * np.pi * freqs / sr)                     # фаза без скачков: смена ноты без щелчка
    t = np.arange(n) / sr
    x = (0.3 * np.sin(2 * np.pi * 110 * t) + 0.3 * np.sin(phase)).astype(np.float32)
    v = sm.onsets_from_samples(x, sr)
    assert 3.2 <= v <= 4.2


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="нет ffmpeg")
def test_measure_on_a_synthetic_video(tmp_path):
    """3 плана по 2 с (склейки на 2 и 4 с), текст на втором; без звука — громкости нет."""
    segs = [_bg(10, 200), _bg(11, 200), _bg(12, 200)]
    p = tmp_path / "v.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(p)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(180):
        seg = i // 60
        fr = np.ascontiguousarray(segs[seg][(i % 60):(i % 60) + H, :W])
        if seg == 1:
            fr = _text(fr, "Condom case", 150)
        pr.stdin.write(fr.tobytes())
    pr.stdin.close()
    pr.wait()
    m = sm.measure(p)
    assert m["cuts"] == 2 and m["cut_times"] == [pytest.approx(2.0, abs=0.07), pytest.approx(4.0, abs=0.07)]
    assert m["avg_shot_s"] == pytest.approx(2.0, abs=0.05)
    assert m["first_cut_s"] == pytest.approx(2.0, abs=0.07)
    assert m["text_changes"] == 1 and 0.2 <= m["text_frames_ratio"] <= 0.45
    assert m["loudness_lufs"] is None and m["onsets_per_s"] is None
    assert m["motion_avg"] > 0


# ------------------------------------------------------------------ A: профиль, сравнение, дрейф
def _ref(shot, first, mot2, text=0.5):
    return {"avg_shot_s": shot, "first_cut_s": first, "motion_first_2s": mot2, "motion_avg": mot2,
            "cuts_per_10s": 10 / shot, "zooms_per_10s": 1.0, "text_frames_ratio": text, "text_changes_per_10s": 2.0,
            "loudness_lufs": -10.0, "onsets_per_s": 2.0, "brightness": 0.5, "saturation": 0.4, "duration_s": 15.0}


def test_profile_needs_three_refs_and_reports_only_what_is_outside_in_russian():
    today = dt.date(2026, 12, 21)
    early = spf.build_profile([_ref(1.6, 1.0, 12)] * 2, today, "Reference/style")
    assert early["status"] == "рано" and spf.compare(_ref(3.1, 2.4, 3), early) == []
    assert "положи 3+ ролика" in spf.report_lines(_ref(3.1, 2.4, 3), early)[0]
    prof = spf.build_profile([_ref(1.5, 0.9, 10), _ref(1.6, 1.0, 12), _ref(1.8, 1.2, 14)], today, "Reference/style")
    assert prof["status"] == "ok" and prof["metrics"]["avg_shot_s"]["median"] == 1.6
    ours = _ref(3.1, 2.4, 3)
    lines = spf.compare(ours, prof)
    assert lines[0] == "Склейки: у тебя 1 на 3,1 с, в референсах 1 на 1,6 с"
    assert any(x.startswith("Первая склейка: у тебя на 2,4 с") for x in lines)
    assert 2 <= len(lines) <= 4 and all("." not in x.split("(")[0].replace("...", "") for x in lines)
    # всё внутри диапазона — строк нет, в отчёте одна строка «в диапазоне»
    assert spf.compare(_ref(1.6, 1.0, 12), prof) == []
    assert "в диапазоне" in spf.report_lines(_ref(1.6, 1.0, 12), prof)[0]


def test_drift_keeps_14_days():
    prof = spf.build_profile([_ref(1.5, 0.9, 10), _ref(1.6, 1.0, 12), _ref(1.8, 1.2, 14)], dt.date(2026, 12, 1), "R")
    d = {}
    for k in range(20):
        day = (dt.date(2026, 12, 1) + dt.timedelta(days=k)).isoformat()
        d = spf.update_drift(d, day, f"{day}/1", _ref(3.1, 2.4, 3), prof)
    assert len(d["items"]) == 14 and d["items"][0]["date"] == "2026-12-07"
    assert "avg_shot_s" in d["items"][-1]["outside"]
    assert any("склейки вне диапазона в 14 из 14" in x for x in spf.drift_summary(d))


class FakeDrive:
    """Диск в памяти: Reference/style с 3 роликами, links.txt со ссылкой « style»."""

    def __init__(self):
        self.json: dict = {}
        self.files = {"Reference/style": [{"Name": f"r{i}.mp4", "Size": 100 + i, "ID": f"id{i}"} for i in range(3)]}
        self.text = {"Reference/links.txt": "# мои\nhttps://www.tiktok.com/@a/video/1?is_from_webapp=1 style\n"}
        self.downloads = 0

    def list_dirs(self, folder):
        return ["style"] if folder == "Reference" else []

    def list_files(self, folder, missing_ok=False):
        return self.files.get(folder, [])

    def download(self, folder, name, dest, size=None, file_id=None):
        self.downloads += 1
        Path(dest).write_bytes(b"x")
        return Path(dest)

    def read_json(self, path, default):
        return self.json.get(path, default)

    def write_json(self, path, data):
        assert path.startswith("_autoedit_state/")
        self.json[path] = data

    def read_text(self, path, default=""):
        return self.text.get(path, default)


def test_calibrate_skips_videos_gone_from_done_and_scores_the_plan_cuts(monkeypatch):
    """Ролик, убранный из Done, не качается (иначе ~3 мин повторов rclone на каждом); склейки плана находятся."""
    d = FakeDrive()
    st = "_autoedit_state"
    d.files[f"{st}/manifests"] = [{"Name": "2026-12-19.json"}, {"Name": "2026-12-20.json"}, {"Name": "notes.json"}]
    tl = [{"role": "hook", "from_s": 0.0, "dur_s": 2.0}, {"role": "b", "from_s": 2.0, "dur_s": 2.0},
          {"role": "c", "from_s": 4.0, "dur_s": 2.0}]
    for day in ("2026-12-19", "2026-12-20"):
        d.json[f"{st}/manifests/{day}.json"] = {"items": [{"beats_timeline": tl,
                                                          "files": {"music": f"{day}/1/video_music.mp4"}}]}
    d.files["Done/2026-12-19/1"] = [{"Name": "video_music.mp4"}]          # 2026-12-20/1 уже убран из Done
    times = [i / 30 for i in range(180)]
    scores = [1.0] * 180
    scores[60], scores[120] = 30.0, 9.0                                     # склейки на 2 и 4 с
    monkeypatch.setattr(sm, "measure", lambda p, keep_scores=False, scd=None: {
        "_scores": {"times": times, "scores": scores}, **{k: 1.0 for k in spf.METRICS}})
    log: list = []
    res = spf.calibrate({"drive": {"state": st, "done": "Done"}, "style": {}}, d, days=10, log=log)
    assert d.downloads == 1 and res["samples"] == 1 and res["cuts_truth"] == 2
    assert res["best"]["f1"] == 1.0 and res["per_video"][0]["tp"] == 2
    assert any("2026-12-20/1" in x for x in log)
    # рывок/вспышка меняют кадр за ~5 кадров до начала плана, наезд — через 6–7 кадров после: обе засчитываются
    assert spf.match_cuts([2.0], [1.83]) == (1, 0, 0) and spf.match_cuts([2.0], [2.23]) == (1, 0, 0)
    assert spf.match_cuts([2.0], [1.7]) == (0, 1, 1)


def test_refresh_measures_each_reference_once_and_caches_by_name_size(monkeypatch):
    cfg = {"drive": {"reference": "Reference", "state": "_autoedit_state"}, "style": {}}
    calls = []
    monkeypatch.setattr(spf, "measure", lambda p, c: calls.append(p) or _ref(1.6, 1.0, 12))
    monkeypatch.setattr(ref_links, "fetch", lambda url, out, cfg=None: (out.mkdir(parents=True, exist_ok=True),
                                                                        (out / "ref.mp4").write_bytes(b"x"),
                                                                        out / "ref.mp4")[2])
    d = FakeDrive()
    prof = spf.refresh(cfg, d, dt.date(2026, 12, 21), [])
    assert prof["status"] == "ok" and prof["n"] == 4 and len(calls) == 4      # 3 файла + 1 ссылка « style»
    cache = d.json["_autoedit_state/agents/style_metrics.json"]
    assert "r0.mp4#100" in cache and "https://tiktok.com/@a/video/1" in cache
    spf.refresh(cfg, d, dt.date(2026, 12, 22), [])
    assert len(calls) == 4                                # второй раз ничего не меряем — кэш
    d.files["Reference/style"].append({"Name": "r9.mp4", "Size": 7, "ID": "id9"})
    spf.refresh(cfg, d, dt.date(2026, 12, 23), [])
    assert len(calls) == 5


def test_refresh_without_style_subfolder_uses_whole_reference(monkeypatch):
    d = FakeDrive()
    d.files = {"Reference": [{"Name": "a.mov", "Size": 1}, {"Name": "notes.txt", "Size": 2}]}
    d.list_dirs = lambda folder: []
    folder, files = spf.ref_files(d, {"drive": {"reference": "Reference"}})
    assert folder == "Reference" and [f["Name"] for f in files] == ["a.mov"]


# ------------------------------------------------------------------ A4: влияние — только за флагом
def test_bias_is_off_until_owner_enables_it():
    prof = spf.build_profile([_ref(1.5, 0.9, 10), _ref(1.6, 1.0, 12), _ref(1.8, 1.2, 14)], dt.date(2026, 12, 21), "R")
    assert style_bias.bias_from({"style": {"enabled_bonus": False}}, prof) is None
    assert style_bias.bias_from({}, prof) is None
    assert style_bias.bias_from({"style": {"enabled_bonus": True}}, {"status": "рано"}) is None
    b = style_bias.bias_from({"style": {"enabled_bonus": True}}, prof)
    assert b["avg_shot_s"] == 1.6 and b["motion_bonus"] == pytest.approx(1.2)
    assert style_bias.first_motion_bonus(b, {"action": "open"}) > 0 > style_bias.first_motion_bonus(b, {"action": "static"})
    assert style_bias.first_motion_bonus(None, {"action": "open"}) == 0.0


def test_retime_keeps_whole_bars_and_clamps_to_30_percent():
    script = {"beats": [{"n": 1, "beats": [1, 4], "role": "a"}, {"n": 2, "beats": [5, 8], "role": "b"},
                        {"n": 3, "beats": [9, 14], "role": "c"}, {"n": 4, "beats": [15, 16], "role": "loop"}]}
    out, note = style_bias.retime(script, 0.5, 1.0)       # было 2 с на план, профиль 1 с → не короче −30 %
    spans = [b["beats"][1] - b["beats"][0] + 1 for b in out["beats"]]
    assert sum(spans) == 12 and spans[-1] == 2 and out["beats"][0]["beats"][0] == 1 and note
    assert all(a["beats"][1] + 1 == b["beats"][0] for a, b in zip(out["beats"], out["beats"][1:]))
    same, note2 = style_bias.retime(script, 0.5, 2.05)    # почти совпадает — без изменений
    assert same is script and note2 is None
    rej, note3 = style_bias.retime(script, 0.5, 1.0, validate=lambda s, u: ["нельзя"])
    assert rej is script and note3 is None


# ------------------------------------------------------------------ B: ссылки
def test_links_txt_parsing_marks_style_and_drops_duplicates_and_comments():
    links = ref_links.parse_links("# комментарий\n\nhttps://youtu.be/abc123?si=x style\n"
                                  "https://www.youtube.com/shorts/abc123\nне ссылка\n"
                                  "www.instagram.com/reel/XYZ/?igsh=1  \n")
    assert [x["url"] for x in links] == ["https://youtube.com/watch?v=abc123", "https://instagram.com/reel/XYZ"]
    assert links[0]["style"] is True and links[0]["line"] == 3 and links[1]["style"] is False


def test_url_normalization_strips_tracking_but_keeps_the_video():
    n = ref_links.normalize_url
    assert n("https://www.tiktok.com/@b/video/74?is_from_webapp=1&_r=1") == "https://tiktok.com/@b/video/74"
    assert n("https://m.youtube.com/watch?v=dQw&list=PL&t=30s&utm_source=x") == "https://youtube.com/watch?v=dQw"
    assert n("https://shop.example.com/v?id=42&utm_campaign=x&fbclid=y#top") == "https://shop.example.com/v?id=42"
    assert n("HTTP://Example.com/Path/") == "https://example.com/Path"


def test_failed_link_retries_after_7_days_and_at_most_3_times():
    st: dict = {}
    ln = {"url": "https://tiktok.com/@a/video/1", "line": 2, "style": True}
    d0 = dt.date(2026, 12, 21)
    assert ref_links.may_try(None, d0)
    e = ref_links.mark(st, ln, d0, False, "ERROR: blocked https://tiktok.com/x")
    assert e["tries"] == 1 and not ref_links.may_try(e, d0 + dt.timedelta(days=6))
    assert ref_links.may_try(e, d0 + dt.timedelta(days=7))
    ref_links.mark(st, ln, d0 + dt.timedelta(days=7), False)
    e = ref_links.mark(st, ln, d0 + dt.timedelta(days=14), False)
    assert e["tries"] == 3 and not ref_links.may_try(e, d0 + dt.timedelta(days=60))
    line = ref_links.fail_line(ln, e)
    assert line.startswith("Не смог скачать") and "положи файл в Reference вручную" in line and "больше не пробую" in line
    assert "tiktok.com/@a" not in line                    # отчёт публичный: строка links.txt и сайт, без ссылки


def test_ytdlp_command_is_720p_mp4_without_subs_comments_or_cookies(tmp_path):
    c = ref_links.ytdlp_cmd("https://example.com/v", tmp_path)
    j = " ".join(c)
    for flag in ("--no-playlist", "--no-write-subs", "--no-write-auto-subs", "--no-write-comments", "--no-cookies",
                 "--merge-output-format mp4", "height<=720"):
        assert flag in j
    assert "--cookies-from-browser" not in j and "--proxy" not in j
    assert c[-2:] == ["--", "https://example.com/v"]


def test_other_peoples_videos_rule_is_written_down():
    for mod in (ref_links, spf, sm):
        assert "только для анализа" in (mod.__doc__ or "")
    guide = (Path(__file__).resolve().parent.parent / "docs" / "OWNER_GUIDE.md").read_text(encoding="utf-8")
    assert "только для анализа" in guide


# ------------------------------------------------------------------ C: earshot
def test_classify_reads_the_kind_from_earshot_names():
    import importlib.util

    spec = importlib.util.spec_from_file_location("mse", Path(__file__).resolve().parent.parent / "scripts" / "make_sfx_earshot.py")
    mse = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mse)
    cases = {("rise", "rise/air"): "rise", ("flicker", "shine/air"): "flicker", ("pop", "thump/appear"): "pop",
             ("hit", "boom/short"): "hit", ("magnet", "lock/latch"): "magnet", ("click", "tick/soft"): "click",
             ("shutter", "camera/shutter"): "shutter", ("whoosh", "swoosh/in"): "whoosh",
             ("hit", "impact/crash-swell"): "hit", ("click", "box2"): "click"}
    for (kind, sid), want in cases.items():
        for n in (1, 2, 10):
            name = mse.es_name(kind, sid, n)
            assert name.startswith(f"es_{kind}_") and name.endswith(f"_{n}.wav")
            assert mix.classify(name) == want, name
            assert kind == "rise" or mse.usable(name), name     # подбор SFX его не отбросит
    for kind, recs in mse.RECIPES.items():                # у каждого вида из KINDS есть рецепт
        assert kind in mix.KINDS and recs
    assert set(mix.KINDS) == set(mse.RECIPES)
    # прежние имена — как раньше
    assert mix.classify("soft whoosh 1.wav") == "whoosh" and mix.classify("riser into hit.wav") == "rise"
    assert mix.classify("shutter 2.wav") == "shutter" and mix.classify("keyboard typing 1.wav") is None
    assert mse.next_numbers(["es_pop_pop-soft_3.wav", "es_pop_x_7.wav", "pop.wav"]) == {"pop": 7}
    assert mse.have_by_kind(["short swoosh x2.wav", "swoosh 1.wav", "charge with taps.wav", "tap.wav"]) == \
        {"whoosh": 1, "click": 1}


def test_sfx_preview_upload_never_overwrites_or_writes_elsewhere(monkeypatch, tmp_path):
    from analyze import drive

    seen = []
    monkeypatch.setattr(drive, "_run", lambda *a, **k: seen.append(a) or "")
    drive.upload_sfx_preview(tmp_path)
    args = seen[0]
    assert args[0] == "copy" and args[2] == "gdrive:SFX/_earshot_preview"
    assert "--ignore-existing" in args and "es_*.wav" in args
    with pytest.raises(drive.DriveError):
        drive.upload(tmp_path / "x.wav", "SFX/x.wav")     # в саму папку SFX — по-прежнему нельзя
