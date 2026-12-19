"""«3 уникальных видео» (владелец 17.12 вечер): ролики одного запуска не открываются тем же дублем, не берут те же
дубли и не повторяют 3D-приём середины."""
import random
import types

from agents import caster
from planner import hybrid
from tests.test_hybrid import BRAND, _lib, _plan


def _ctx(**kw):
    base = dict(bad_shots=set(), rng=random.Random(0), recent_shots=set(), avoid_first=set(), avoid_segments={},
                first_files=set(), recent_files=set(), run_files={}, run_hook_worlds=set())
    base.update(kw)
    return types.SimpleNamespace(**base)


def _mk(sid, fname, st="closed", en="closed", world="studio_paper", hero=8):
    return {"shot": {"id": sid, "dur": 5.0, "start": 0, "end": 5,
                     "vision": {"color": "black", "start_state": st, "end_state": en, "world": world,
                                "hero_score": hero}},
            "file": {"id": fname, "name": fname}}


HOOK = {"n": 1, "beats": [1, 2], "role": "a_introducing_open", "shot_need": {"need": "hero_closed"}}


def test_hook_avoids_other_shot_of_same_take():
    # у дубля IMG_1384 два плана; первым уже был IMG_1384#1 → второй план того же дубля тоже «затёрт»
    shots = [_mk("IMG_1384#1", "IMG_1384.MOV", hero=9), _mk("IMG_1384#2", "IMG_1384.MOV", hero=9),
             _mk("hand#1", "hand.MP4", world="street_hands", hero=6)]
    ctx = _ctx(avoid_first={"IMG_1384#1"}, first_files={"IMG_1384.MOV"})
    for seed in range(5):
        ctx.rng = random.Random(seed)
        r = caster.cast({"beats": [HOOK]}, shots, ctx, 0.5, ["black"])
        assert r["ok"] and r["chosen"][0]["shot"]["file"]["name"] == "hand.MP4"


def test_worn_hook_pool_widens_to_any_view():
    # единственный «закрыт → закрыт» уже открывал ролики → берём сильный план другого вида (открыт), а не тот же
    shots = [_mk("IMG_1384#1", "IMG_1384.MOV", hero=9), _mk("IMG_1386#1", "IMG_1386.MOV", "open", "open", hero=8)]
    ctx = _ctx(avoid_first={"IMG_1384#1"}, first_files={"IMG_1384.MOV"})
    r = caster.cast({"beats": [HOOK]}, shots, ctx, 0.5, ["black"])
    assert r["ok"] and r["chosen"][0]["shot"]["file"]["name"] == "IMG_1386.MOV"
    # хук свежий — как раньше, только «закрыт → закрыт»
    r2 = caster.cast({"beats": [HOOK]}, shots, _ctx(), 0.5, ["black"])
    assert r2["chosen"][0]["shot"]["file"]["name"] == "IMG_1384.MOV"


def test_take_used_by_earlier_video_of_run_goes_last():
    beat = {"n": 1, "beats": [1, 2], "role": "a_fact_single", "shot_need": {"need": "any"}}
    shots = [_mk("hand#1", "hand.MP4", hero=9), _mk("gl#1", "gloves.MOV", world="gloves", hero=7)]
    ctx = _ctx(run_files={"hand.MP4": 1})
    for seed in range(5):
        ctx.rng = random.Random(seed)
        r = caster.cast({"beats": [beat]}, shots, ctx, 0.5, ["black"])
        assert r["chosen"][0]["shot"]["file"]["name"] == "gloves.MOV"


def test_hybrid_mid_technique_differs_within_run():
    texts = ["Bold one.", "Daily carry", "Hidden magnetic closure", "In any pocket", "Get yours."]
    p1 = _plan(texts)
    hybrid.apply(p1, _lib(), BRAND)
    assert p1.hybrid_mid == ["feature_open"]             # по смыслу надписи — выноски на открытом чехле
    p2 = _plan(texts)
    hybrid.apply(p2, _lib(), BRAND, avoid_mid=set(p1.hybrid_mid))
    assert p2.hybrid_mid and p2.hybrid_mid[0] != "feature_open"
    p3 = _plan(texts)
    hybrid.apply(p3, _lib(), BRAND, avoid_mid=set(p1.hybrid_mid) | set(p2.hybrid_mid))
    assert p3.hybrid_mid and p3.hybrid_mid[0] not in set(p1.hybrid_mid) | set(p2.hybrid_mid)
    kinds = [[s["kind"] for s in p.props["stages"]] for p in (p1, p2, p3)]
    assert all(k[-1] == "end" for k in kinds)


def test_band_crop_skips_3d_library_clips(tmp_path):
    """Тёмная 3D-вставка (пол и фон почти чёрные) не режется как «плашка» — иначе чехол растягивался на весь кадр."""
    import shutil
    import subprocess
    import pytest
    from planner import media
    if not shutil.which("ffmpeg"):
        pytest.skip("нет ffmpeg")
    for sub in ("src", "lib3d"):
        d = tmp_path / sub
        d.mkdir()
        f = d / "dark.mp4"
        # тёмный кадр 1080×1920: чёрные верх и низ, светлее только середина (как dark_reveal)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x101010:s=1080x1920:d=1",
                        "-vf", "drawbox=x=300:y=800:w=480:h=420:color=0x606060:t=fill", "-frames:v", "5",
                        str(f)], check=True)
    assert media.band_crop(tmp_path / "src" / "dark.mp4", 0.05).startswith("crop=")   # обычный исходник — как раньше
    assert media.band_crop(tmp_path / "lib3d" / "dark.mp4", 0.05) == ""


def test_dark_insert_drops_real_shot_camera_pan():
    texts = ["Bold one.", "Daily carry", "Eco-leather", "In any pocket", "Get yours."]
    p = _plan(texts)
    for c in p.props["clips"]:
        c["camera"] = {"pan": [0, 0, 3.0, 0], "roll": [0, 1.2]}
    hybrid.apply(p, _lib(), BRAND, avoid_mid={"feature_open", "feature_float"})
    dark = [c for c in p.props["clips"] if c.get("lib3d")]
    assert dark, p.hybrid_mid
    assert all("pan" not in (c.get("camera") or {}) and "roll" not in (c.get("camera") or {}) for c in dark)


def test_fresh_hook_first_even_if_scored_lower():
    # затёртый хук без штрафа запуска набирает больше очков, чем свежий, взятый дважды в запуске, —
    # но первым всё равно ставим свежий: «уникальное видео» начинается с другого кадра
    shots = [_mk("IMG_1384#1", "IMG_1384.MOV", hero=9), _mk("IMG_1386#1", "IMG_1386.MOV", "open", "open", hero=6)]
    ctx = _ctx(avoid_first={"IMG_1384#1"}, first_files={"IMG_1384.MOV"}, run_files={"IMG_1386.MOV": 2})
    beat = {**HOOK, "shot_need": {"need": "any"}}
    r = caster.cast({"beats": [beat]}, shots, ctx, 0.5, ["black"])
    assert r["chosen"][0]["shot"]["file"]["name"] == "IMG_1386.MOV"
    # свежего нет — затёртый (ролик всё равно собирается)
    r2 = caster.cast({"beats": [beat]}, shots[:1], ctx, 0.5, ["black"])
    assert r2["ok"] and r2["chosen"][0]["shot"]["file"]["name"] == "IMG_1384.MOV"


def test_closed_case_from_same_take_not_twice_in_a_row():
    # предпросмотр x19a 18.12: хук и бит 2 — один дубль IMG_1384 (закрытый чехол) → 4.4 с одной картинки.
    # Есть другой план — бит 2 берёт его (дубль с действием, например открытием, продолжать можно, как раньше)
    b1 = {"n": 2, "beats": [3, 4], "role": "a_fact_single", "shot_need": {"need": "any"}}
    shots = [_mk("IMG_1384#1", "IMG_1384.MOV", hero=9), _mk("IMG_1384#2", "IMG_1384.MOV", hero=9),
             _mk("IMG_1438#1", "IMG_1438.MOV", hero=7)]
    for seed in range(8):
        r = caster.cast({"beats": [HOOK, b1]}, shots, _ctx(rng=random.Random(seed)), 0.5, ["black"])
        files = [c["shot"]["file"]["name"] for c in r["chosen"]]
        assert r["ok"] and files[0] != files[1], files


def test_hybrid_3d_beat_takes_either_colour():
    # гибрид: 3D-бит рисует реальный план — цвет 3D-модели не держит его на единственном чёрном дубле хука
    def mk(sid, fname, color):
        s = _mk(sid, fname, hero=8)
        s["shot"]["vision"]["color"] = color
        return s
    shots = [mk("IMG_1384#1", "IMG_1384.MOV", "black"), mk("IMG_1384#2", "IMG_1384.MOV", "black"),
             mk("IMG_1438#1", "IMG_1438.MOV", "cognac")]
    b3 = {"n": 2, "beats": [3, 4], "role": "a_detail_light_line",
          "shot_need": {"need": "hero_closed", "color": "black"}}
    script = {"beats": [HOOK, b3], "mix": True}
    for seed in range(6):
        r = caster.cast(script, shots, _ctx(rng=random.Random(seed), hybrid_on=True), 0.5, ["black"])
        assert [c["shot"]["file"]["name"] for c in r["chosen"]] == ["IMG_1384.MOV", "IMG_1438.MOV"]
    # без гибрида 3D рисуется моделью цвета ролика — бит 2 остаётся чёрным
    r = caster.cast(script, shots, _ctx(), 0.5, ["black"])
    assert r["chosen"][1]["shot"]["shot"]["vision"]["color"] == "black"


def test_take_seen_earlier_in_video_goes_back():
    # предпросмотр x19a 19.12: бит 5 снова взял перчатки IMG_1948 из бита 2 (другой кусок того же дубля) —
    # есть другой дубль → берём его; если другого нет — повтор допустим (праздничный reuse_shots)
    def b(n, k):
        return {"n": n, "beats": [k, k + 1], "role": "a_fact_single", "shot_need": {"need": "any"}}
    shots = [_mk("IMG_1384#1", "IMG_1384.MOV", hero=9), _mk("IMG_1948#1", "IMG_1948.MOV", hero=9),
             _mk("IMG_1948#2", "IMG_1948.MOV", hero=9), _mk("IMG_1438#1", "IMG_1438.MOV", hero=9),
             _mk("IMG_1393#1", "IMG_1393.MOV", hero=7)]
    script = {"beats": [HOOK, b(2, 3), b(3, 5), b(4, 7)], "reuse_shots": True}
    for seed in range(8):
        r = caster.cast(script, shots, _ctx(rng=random.Random(seed)), 0.5, ["black"])
        files = [c["shot"]["file"]["name"] for c in r["chosen"]]
        assert r["ok"] and len(set(files)) == len(files), files
