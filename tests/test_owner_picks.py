"""Кадры, выбранные владельцем (21.12): «-2347671001860605263.MP4: сделай reverse и будет самое то»; «7027, тут
хороший момент доставания из кармана». Фильтр качества индекса эти дубли отсеивал — теперь кусок, названный
владельцем, идёт в монтаж с его разметкой; задом наперёд — заранее перевёрнутый кусок («виртуальный дубль»).
Без Диска и без Claude; ffmpeg — на синтетическом ролике."""
import json
import random
import subprocess
from pathlib import Path

import pytest

from agents import caster
from planner import picks, templates

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def _index():
    vis = {"color": "none", "world": "lifestyle_other", "setting": "street", "action": "static", "hands": "none",
           "case_visible_ratio": 0.2, "case_bbox": [0, 0, 0, 0], "hero_score": 2, "focus_ok": True,
           "start_state": "closed", "end_state": "closed"}
    met = {"sharpness": 1300.0, "clip_high": 0.0, "shake": 0.004, "exposure": 0.5}
    return {"files": {
        "F1": {"id": "F1", "name": "-2347671001860605263.MP4", "size": 100, "deleted": False,
               "probe": {"duration": 4.133, "hdr": False, "width": 720, "height": 1280, "rotation": 0},
               "shots": [{"id": "F1#0.00-4.13", "start": 0.0, "end": 4.133, "dur": 4.133, "metrics": dict(met),
                          "vision": dict(vis)}]},
        "F2": {"id": "F2", "name": "IMG_9001.MOV", "size": 200, "deleted": False,
               "probe": {"duration": 9.8, "hdr": True, "width": 2160, "height": 3840},
               "shots": [{"id": "F2#0.00-4.92", "start": 0.0, "end": 4.916, "dur": 4.916,
                          "metrics": {**met, "sharpness": 900.0}, "vision": {**vis, "color": "cognac",
                                                                             "case_visible_ratio": 0.9}},
                         {"id": "F2#4.92-9.83", "start": 4.916, "end": 9.832, "dur": 4.916,
                          "metrics": {**met, "sharpness": 900.0}, "vision": {**vis, "color": "cognac",
                                                                             "case_visible_ratio": 0.9}}]}}}


def test_config_has_owners_reverse_pick_with_landing_on_case():
    p = CFG["owner_picks"]["-2347671001860605263.MP4"][0]
    assert p["reverse"] is True and p["anchor"] == "end" and p["no_hook"] is True and p["frame"] == "full"
    assert p["vision"]["color"] == "cognac" and p["start"] == 0.0 and p["end"] > 3.0
    # «7027, тут хороший момент доставания из кармана»: по раскадровке рука в кармане с 1.5 с, чехол в руке к 4.6 с;
    # с 6.8 с — лица людей в клубе, их кусок не захватывает
    q = CFG["owner_picks"]["IMG_7027.MOV"][0]
    assert 1.0 <= q["start"] < 2.0 and 4.4 <= q["end"] < 6.8 and not q.get("reverse") and q["anchor"] == "end"
    assert q["vision"]["setting"] == "pocket_bag" and q["vision"]["color"] == "cognac" and q["no_hook"] is True
    # «Взять открытие»: сразу после кармана чехол открыт в руке — кадр «внутри», тоже до лиц (6.8 с)
    o = CFG["owner_picks"]["IMG_7027.MOV"][1]
    assert 4.0 <= o["start"] < 5.0 and o["end"] <= 6.8 and o["vision"]["shows_inside"] is True
    assert o["vision"]["start_state"] in caster.COMPAT[q["vision"]["end_state"]]      # карман → открытие подряд


def test_club_take_fills_open_inside_and_pocket_beats():
    from scripts.make_videos import load_shots
    from agents.beats import NEEDS
    idx = _index()
    f = idx["files"]["F2"]
    f["name"] = "IMG_7027.MOV"
    got = [s for s in load_shots(idx, {**CFG, "exclude_sources": {}, "exclude_ranges": {}})
           if s["file"]["name"] == "IMG_7027.MOV"]
    assert [s["shot"]["scheme"] for s in got if s["shot"].get("scheme")] == ["taken"]                 # начало «достают из кармана» — отдельный план
    got = [s for s in got if not s["shot"].get("scheme")]
    assert len(got) == 2 and all(s["shot"]["owner_pick"] for s in got)
    pull, opening = sorted(got, key=lambda s: s["shot"]["start"])
    assert NEEDS["pocket"](pull) and not NEEDS["open_inside"](pull)
    assert NEEDS["open_inside"](opening) and NEEDS["open_action"](opening)
    for s in got:                                       # чехол главный в кадре и бит помещается в кусок
        assert caster.case_big(s) and s["shot"]["dur"] - 2 * caster.EDGE >= 1.5


def test_reverse_pick_becomes_virtual_take_in_forward_time():
    cfg = {"owner_picks": {"-2347671001860605263.MP4": [{"start": 0.0, "end": 3.4, "reverse": True, "anchor": "end",
                                                         "vision": {"color": "cognac", "hero_score": 6}}]}}
    out = picks.shots(_index(), cfg)
    assert len(out) == 1
    s = out[0]
    name = "-2347671001860605263.MP4~rev0.mp4"
    assert s["file"]["name"] == name and s["file"]["reverse_of"] == "-2347671001860605263.MP4"
    assert picks.VIRTUAL[name] == {"of": "-2347671001860605263.MP4", "lo": 0.0, "hi": 3.55, "hdr": False}
    # кусок исходника 0–3.4 в перевёрнутом файле (исходник 0–3.55 задом наперёд) — 0.15–3.55
    assert (s["shot"]["start"], s["shot"]["end"], s["shot"]["dur"]) == (0.15, 3.55, 3.4)
    assert s["shot"]["id"] == "F1~rev0#0.15-3.55"
    v = s["shot"]["vision"]
    assert v["color"] == "cognac" and v["hero_score"] == 6 and v["focus_ok"] is True and v["world"] == "lifestyle_other"
    assert s["shot"]["owner_pick"] and s["shot"]["anchor"] == "end"


def test_forward_pick_bypasses_quality_filter_and_replaces_overlapping_index_shot():
    from scripts.make_videos import load_shots
    cfg = {**CFG, "exclude_sources": {}, "exclude_ranges": {},
           "owner_picks": {"IMG_9001.MOV": [{"start": 3.6, "end": 6.4, "anchor": "start",
                                              "vision": {"setting": "pocket_bag", "hands": "bare"}}]}}
    idx = _index()
    got = load_shots(idx, cfg)
    ids = {s["shot"]["id"] for s in got}
    # оба плана дубля по фильтру качества годны, но перекрывают кусок владельца — остаётся только его кусок
    assert "F2#3.60-6.40" in ids and not {"F2#0.00-4.92", "F2#4.92-9.83"} & ids
    pick = next(s for s in got if s["shot"]["id"] == "F2#3.60-6.40")
    assert pick["shot"]["vision"]["setting"] == "pocket_bag" and pick["file"]["name"] == "IMG_9001.MOV"
    # обратный кусок того же файла индекс не трогает; исключённый владельцем дубль — не берётся и как кадр владельца
    cfg2 = {**cfg, "exclude_sources": {"IMG_9001.MOV": "test"}}
    assert not any(s["file"]["name"] == "IMG_9001.MOV" for s in load_shots(_index(), cfg2))


def test_owner_pick_segment_is_locked_and_not_zoomed():
    s = picks.shots(_index(), {"owner_picks": {"-2347671001860605263.MP4": [
        {"start": 0.0, "end": 3.4, "reverse": True, "frame": "full",
         "vision": {"color": "cognac", "case_bbox": [0.37, 0.52, 0.28, 0.15]}}]}})[0]
    sg = templates.seg(s, 1.4, 2.0)
    assert sg.locked is True and sg.reverse is False and sg.zoom == (1.0, 0.0, 0.0)
    assert templates.framing_variants(s) == [(1.0, 0.0, 0.0)]
    # обычный план — как раньше
    plain = {"shot": {**_index()["files"]["F2"]["shots"][0]}, "file": _index()["files"]["F2"]}
    assert templates.seg(plain, 0.2, 2.0).locked is False


class _Ctx:
    def __init__(self):
        self.rng = random.Random(1)
        self.avoid_first, self.recent_shots, self.avoid_segments = set(), set(), {}
        self.bad_shots = set()


def _studio(i):
    return {"shot": {"id": f"S{i}#0.00-5.00", "start": 0.0, "end": 5.0, "dur": 5.0,
                     "vision": {"color": "cognac", "world": "studio_paper", "hero_score": 5, "action": "rotate",
                                "start_state": "closed", "end_state": "closed", "case_bbox": [0.3, 0.3, 0.4, 0.3],
                                "case_visible_ratio": 1.0, "hands": "none"}},
            "file": {"id": f"S{i}", "name": f"S{i}.MOV", "probe": {"width": 1080, "height": 1920}}}


def test_reverse_pick_never_opens_video_and_beat_ends_on_landing(monkeypatch):
    from planner import worlds
    monkeypatch.setattr(worlds, "fresh_start", lambda ctx, s, lo, hi, d, prefer=None: prefer)
    rev = picks.shots(_index(), {"owner_picks": {"-2347671001860605263.MP4": [
        {"start": 0.0, "end": 3.4, "reverse": True, "anchor": "end", "no_hook": True,
         "vision": {"color": "cognac", "hero_score": 10, "case_visible_ratio": 0.55,
                    "case_bbox": [0.37, 0.52, 0.28, 0.15]}}]}})[0]
    shots = [rev, _studio(1), _studio(2)]
    script = {"id": "t", "color": "cognac", "beats": [
        {"n": 1, "role": "problem_hook", "beats": [0, 3], "shot_need": {"need": "any"}},
        {"n": 2, "role": "answer", "beats": [4, 7], "shot_need": {"need": "any"}}]}
    res = caster.cast(script, shots, _Ctx(), 0.5, ["cognac"])
    assert res["ok"], res["why"]
    first, second = res["chosen"]
    assert not first["shot"]["shot"].get("owner_pick")
    if second["shot"]["shot"].get("owner_pick"):
        sh = second["shot"]["shot"]
        assert abs(second["src_start"] + second["dur"] - (sh["end"] - caster.EDGE)) < 1e-6   # кончается посадкой
    # бит 2 — только кадр владельца: он и встаёт, концом к посадке на чехол
    script["beats"][1]["shot_need"] = {"need": "any", "world": "lifestyle_other"}
    res = caster.cast(script, shots, _Ctx(), 0.5, ["cognac"])
    assert res["ok"], res["why"]
    sec = res["chosen"][1]
    assert sec["shot"]["shot"]["id"] == rev["shot"]["id"]
    assert abs(sec["src_start"] + sec["dur"] - (rev["shot"]["end"] - caster.EDGE)) < 1e-6
    # хук только из кадра владельца без чехла в первом кадре — нет хука (а не ролик, начатый без чехла)
    script["beats"][0]["shot_need"] = {"need": "any", "world": "lifestyle_other"}
    assert not caster.cast(script, shots, _Ctx(), 0.5, ["cognac"])["ok"]


def _ffmpeg_ok():
    try:
        return subprocess.run(["ffmpeg", "-version"], capture_output=True).returncode == 0
    except OSError:
        return False


def _luma(path, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=8:8", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    return sum(r.stdout) / max(1, len(r.stdout))


@pytest.mark.skipif(not _ffmpeg_ok(), reason="нет ffmpeg")
def test_prepare_reverses_the_piece(tmp_path):
    src = tmp_path / "ramp.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "nullsrc=s=64x64:d=4:r=30,geq=lum='min(255,T*60)':cb=128:cr=128", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    name = "ramp.mp4~rev0.mp4"
    picks.VIRTUAL[name] = {"of": "ramp.mp4", "lo": 0.0, "hi": 3.0, "hdr": False}
    out = picks.prepare(name, src, tmp_path / "rev" / name)
    # было: темно → светло (0…3 с); стало: светло → темно
    assert _luma(out, 0.05) > _luma(out, 2.9) + 60
    assert abs(_luma(out, 0.05) - _luma(src, 2.95)) < 25


# ---------------------------------------------------------------- владелец 21.12: «1951 должен остаться. Это
# показывает размеры чехла» — ролик x21a: режиссёр забраковал план («кейс мелкий среди ключей, часов и слитка»,
# «растение перекрывает текст»), а мелкий чехол среди предметов и есть масштаб
def test_config_keeps_scale_shot_whole_and_marked():
    p = CFG["owner_picks"]["IMG_1951.MOV"][0]
    assert p["frame"] == "full" and p["vision"]["shows_size"] is True and p["end"] - p["start"] >= 3.0
    assert "IMG_1951.MOV" not in CFG.get("exclude_sources", {})


def _scale():
    return {"shot": {"id": "Z#0.00-3.30", "start": 0.0, "end": 3.3, "dur": 3.3, "owner_pick": True, "frame": "full",
                     "vision": {"color": "both", "world": "studio_paper", "hero_score": 5, "action": "static",
                                "start_state": "closed", "end_state": "closed", "case_bbox": [0.42, 0.56, 0.42, 0.23],
                                "case_visible_ratio": 0.8, "hands": "none", "shows_size": True}},
            "file": {"id": "Z", "name": "IMG_1951.MOV", "probe": {"width": 1080, "height": 1920}}}


def test_scale_shot_goes_under_the_size_text():
    shots = [_scale()] + [_studio(i) for i in range(1, 5)]
    script = {"id": "t", "color": "cognac", "mix": True, "beats": [
        {"n": 1, "role": "a_introducing_open", "beats": [0, 3], "shot_need": {"need": "any"},
         "on_screen": "Late gift for him?"},
        {"n": 2, "role": "a_fact_single", "beats": [4, 7], "shot_need": {"need": "any", "mix_colors": True},
         "on_screen": "Condom case, eco-leather"},
        {"n": 3, "role": "a_fact_single", "beats": [8, 11], "shot_need": {"need": "any", "mix_colors": True},
         "on_screen": "Looks like a mini wallet"}]}
    for seed in range(6):                       # случайная добавка рейтинга ≤ 0.8 — бонус +3 её перекрывает
        ctx = _Ctx()
        ctx.rng = random.Random(seed)
        res = caster.cast(script, shots, ctx, 0.5, ["cognac"])
        assert res["ok"], res["why"]
        where = [ch["beat"]["n"] for ch in res["chosen"] if ch["shot"]["shot"]["id"] == "Z#0.00-3.30"]
        assert where == [3], (seed, where)


def test_scale_shot_allowed_in_one_colour_video_only_under_size_text():
    b = {"n": 2, "role": "a_fact_single", "beats": [4, 7], "shot_need": {"need": "any"}}
    shots = [_scale(), _studio(1)]
    ids = lambda beat: {s["shot"]["id"] for s in caster.candidates(beat, shots, "cognac", None, 2.0)}  # noqa: E731
    assert "Z#0.00-3.30" in ids({**b, "on_screen": "Ultra-slim"})
    assert "Z#0.00-3.30" not in ids({**b, "on_screen": "Hidden magnetic closure"})
    # бит, чья надпись называет один цвет, — нет: в кадре оба чехла
    assert "Z#0.00-3.30" not in ids({**b, "on_screen": "Ultra-slim", "shot_need": {"need": "any", "color": "cognac"}})


def test_director_is_told_the_scale_shot_is_intended():
    from qc import vision_check
    script = {"beats": [{"n": 1, "role": "hook", "on_screen": "A"}, {"n": 2, "role": "fact", "on_screen": "B"}]}
    lines = vision_check.script_lines(script, [{"n": 2, "size": True}, {"n": 1}]).splitlines()
    assert "size reference" not in lines[0] and "size reference shot, intended" in lines[1]
    assert vision_check.script_lines(script) == vision_check.script_lines(script, None)
    assert "size reference" in vision_check.SIZE_NOTE and "keys" in vision_check.SIZE_NOTE


def test_director_rebuild_survives_a_spent_attempt_budget():
    # 21.12 x21a: правки режиссёра были, но «время на попытки вышло (40 мин)» — бюджет съели Диск (10 мин) и музыка
    from scripts.make_videos import out_of_time
    m = 60
    assert not out_of_time(30 * m, 40 * m, 75 * m, False)
    assert out_of_time(42 * m, 40 * m, 75 * m, False)                 # обычная попытка — как раньше
    assert not out_of_time(42 * m, 40 * m, 75 * m, True)              # пересборка по правкам режиссёра — да
    assert out_of_time(80 * m, 40 * m, 75 * m, True)                  # но не позже жёсткого предела (job 110 мин)


def test_a_crashed_build_never_repeats_itself():
    """24.12: сборка на прежнем пролёте падала — и все три попытки упали бы в том же месте: день без ролика."""
    from scripts.make_videos import after_crash, crash_note
    spare = {"id": "запас"}
    sc = {"id": "день", "tr3d_skip": ["tr_slam"], "fallback": spare}
    once = after_crash(sc, 1)
    assert once["id"] == "день" and once["tr3d_off"] and "tr3d_off" not in sc         # тот же ролик, но без 3D-перехода
    assert after_crash(once, 2) is spare                                              # упал и так — запасной сценарий дня
    assert after_crash({"id": "x"}, 2)["tr3d_off"]                                    # запаса нет — хотя бы без перехода
    try:
        json.loads("{")
    except ValueError as ex:
        assert crash_note(ex).startswith("decoder.py:") and "JSONDecodeError" in crash_note(ex)
    long_id = "aB3" * 11                                                              # похоже на id файла Диска: в публичный лог нельзя
    assert long_id not in crash_note(KeyError(f"{long_id}#0")) and "#0" in crash_note(KeyError(f"{long_id}#0"))
