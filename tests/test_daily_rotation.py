"""09.12 «ролики повторяются»: мир дня чередуется (студия / второй мир цвета), музыка — без повторов подряд."""
import datetime as dt

from planner import daily_format as df


def _shot(fid, colour, world, start="closed", end="closed", inside=False, dur=3.0):
    return {"file": {"id": fid}, "shot": {"dur": dur, "vision": {
        "color": colour, "world": world, "start_state": start, "end_state": end,
        "shows_inside": inside, "focus_ok": True}}}


SHOTS = [
    _shot("a", "cognac", "studio_paper"), _shot("b", "cognac", "studio_paper", inside=True),
    _shot("c", "cognac", "street_hands"), _shot("d", "cognac", "street_hands", end="open"),
    _shot("e", "black", "studio_paper"), _shot("f", "black", "studio_paper", inside=True),
    _shot("g", "black", "gloves"), _shot("h", "black", "gloves", inside=True),
]


def test_without_shots_all_studio():
    for sc in df.scripts_for(dt.date(2026, 12, 9)):
        assert sc["world"] == "studio_paper" and "fallback" not in sc


def test_worlds_alternate_and_have_fallback():
    days = [dt.date(2026, 12, 9) + dt.timedelta(days=i) for i in range(4)]
    seen = {"cognac": set(), "black": set()}
    for d in days:
        scs = df.scripts_for(d, SHOTS)
        assert len(scs) == 2
        for sc in scs:
            colour = "cognac" if "cognac" in sc["id"] else "black"
            seen[colour].add(sc["world"])
            if sc["world"] != "studio_paper":
                assert sc["fallback"]["world"] == "studio_paper"
        # каждый день хотя бы один мир не повторяет вчерашний набор
    assert seen["cognac"] >= {"studio_paper", "street_hands"}
    assert seen["black"] >= {"studio_paper", "gloves"}
    a = [sc["world"] for sc in df.scripts_for(days[0], SHOTS)]
    b = [sc["world"] for sc in df.scripts_for(days[1], SHOTS)]
    assert a != b


def test_world_skipped_without_footage():
    only_studio = [s for s in SHOTS if s["shot"]["vision"]["world"] == "studio_paper"]
    assert df.worlds_for("cognac", only_studio) == [("studio_paper", "open_inside")]


def test_least_recent_world_wins():
    # вчера и сегодня у чёрного была студия → следующим идёт мир в перчатках, в какой бы день ни запустили
    hist = [{"shots": ["e#0-1", "f#0-1", "a#0-1"]}, {"shots": ["e#1-2", "c#0-1"]}]
    for k in range(4):
        scs = df.scripts_for(dt.date(2026, 12, 9) + dt.timedelta(days=k), SHOTS, hist)
        w = {("cognac" if "cognac" in sc["id"] else "black"): sc["world"] for sc in scs}
        assert w == {"black": "gloves", "cognac": "studio_paper"}


def test_small_case_shot_not_cast():
    from agents.caster import case_big
    bag = _shot("bag", "cognac", "street_hands")
    bag["shot"]["vision"]["case_bbox"] = [0.8, 0.8, 0.12, 0.12]
    assert not case_big(bag) and case_big(SHOTS[0])


def test_black_gloves_story_without_closed_shots():
    shots = [_shot("e", "black", "studio_paper"), _shot("f", "black", "studio_paper", inside=True),
             _shot("g", "black", "gloves", end="open"), _shot("h", "black", "gloves", start="open", end="open", inside=True),
             _shot("i", "black", "gloves", start="open", end="closed")]
    assert ("gloves", "story") in df.worlds_for("black", shots)
    sc = [x for x in df.scripts_for(dt.date(2026, 12, 9), shots, [{"shots": ["e#0-1"]}]) if x["color"] == "black"][0]
    assert sc["world"] == "gloves" and sc["visual_pack"]["transition_3d"] is None
    assert [b["shot_need"]["need"] for b in sc["beats"][:3]] == list(df.STORY)
