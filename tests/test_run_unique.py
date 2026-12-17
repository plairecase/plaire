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
