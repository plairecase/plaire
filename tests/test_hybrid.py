"""Гибрид (planner/hybrid.py): сцены хука и финала, выноски только с фактами brand.json, тёмная вставка."""
import json
from pathlib import Path

from planner import hybrid
from planner.templates import Plan, Segment

BRAND = json.loads((Path(__file__).resolve().parent.parent / "brand.json").read_text())


def _plan(texts, color="cognac", loop=False, dur=45):
    clips, screens, segs = [], [], []
    for i, t in enumerate(texts):
        clips.append({"src": "", "from": i * dur, "durationInFrames": dur, "pushIn": [1, 1.04], "role": f"r{i}",
                      "transitionIn": {"type": "zoom_blur", "frames": 7}})
        screens.append({"from": i * dur, "durationInFrames": dur, "text": t, "role": f"r{i}", "layout": "L1"})
        segs.append(Segment("f", "a.mp4", f"s{i}", 1.0, dur / 30, False, [0, 0, 1, 1]))
    if loop:
        clips.append({"src": "", "from": len(texts) * dur, "durationInFrames": 20, "role": "loop", "pushIn": [1, 1]})
        screens.append({**screens[0], "from": len(texts) * dur, "durationInFrames": 20, "role": "loop",
                        "holdEnd": True})
    total = clips[-1]["from"] + clips[-1]["durationInFrames"]
    p = Plan("script", "premium", {"fps": 30, "clips": clips, "screens": screens, "durationInFrames": total},
             segs, [{"t": 0.1, "kind": "whoosh"}], color=color)
    p.script = {"id": "x16a"}
    return p


def _lib(color="cognac", with_points=True):
    pts = {str(f): {"magnet": [0.62, 0.5, f > 40], "window": [0.35, 0.55, f > 45], "face": [0.5, 0.5, True],
                    "edge": [0.7, 0.5, True]} for f in range(1, 91)}
    lib = {f"{s}_{color}": {"file": f"{s}_{color}.webm", "frames": n, "fps": 30, "kind": "alpha"}
           for s, n in (("cut_float", 90), ("cut_drop", 60), ("cut_open", 90))}
    if with_points:
        lib[f"cut_open_{color}"]["points"] = pts
        lib[f"cut_float_{color}"]["points"] = pts
    for s in ("dark_reveal", "dark_macro_logo", "dark_macro_edge"):
        lib[f"{s}_{color}"] = {"file": f"{s}_{color}.mp4", "frames": 90, "fps": 30, "kind": "dark", "shot": s}
    return lib


def test_no_pack_clips_leaves_plan_alone():
    p = _plan(["Bold one.", "Slim.", "Hidden magnet", "Get yours."])
    notes = hybrid.apply(p, {}, BRAND)
    assert "stages" not in p.props and "гибрид" in notes[0]


def test_hook_and_end_stages_text_unchanged():
    texts = ["Bold one.", "Daily carry", "Hidden magnet", "In any pocket", "Get yours."]
    p = _plan(texts)
    notes = hybrid.apply(p, _lib(), BRAND, "brand_logo/plaire.png")
    st = p.props["stages"]
    kinds = [s["kind"] for s in st]
    assert kinds[0] == "hook" and kinds[-1] == "end"
    assert st[0]["from"] == 0 and st[0]["text"] == "Bold one." and not st[0]["animateIn"]
    assert st[-1]["text"] == "Get yours." and st[-1]["logo"] == "brand_logo/plaire.png"
    assert [s["text"] for s in p.props["screens"]] == texts              # тексты битов не меняются
    assert p.props["screens"][0]["stage"] and p.props["screens"][-1]["stage"]
    # 3D-битов не больше половины: 5 битов → хук, финал и ещё один
    used = sum(1 for s in st if s["kind"] in ("hook", "end", "feature")) + len(p.props["flashes"]) // 2
    assert used <= 3
    assert any("гибрид" in n for n in notes)


def test_feature_callouts_only_brand_facts_and_visible():
    p = _plan(["Bold one.", "Daily carry", "Opens with a magnet", "Pocket size", "Get yours."])
    hybrid.apply(p, _lib(), BRAND)
    feat = [s for s in p.props["stages"] if s["kind"] == "feature"]
    assert feat, p.props["stages"]
    facts = BRAND["product"]["facts"]
    for c in feat[0]["callouts"]:
        assert c["label"] in facts
    # «magnet» уже в надписи бита — факт про магнит второй раз не подписываем
    assert all("magnet" not in c["label"].lower() for c in feat[0]["callouts"])


def test_dark_insert_replaces_segment_with_flashes():
    p = _plan(["Bold one.", "Daily carry", "Made to last", "In any pocket", "Every day", "Simple.", "Get yours."])
    hybrid.apply(p, _lib(), BRAND)
    dark = [i for i, c in enumerate(p.props["clips"]) if c.get("lib3d")]
    assert len(dark) == 1                                               # одна тёмная вставка на ролик
    assert [s["kind"] for s in p.props["stages"]].count("feature") == 1  # и одна сцена с выносками
    i = dark[0]
    assert p.segments[i].name.startswith("lib3d/") and p.props["clips"][i]["transitionIn"]["type"] == "cut"
    ats = [f["at"] for f in p.props["flashes"]]
    c = p.props["clips"][i]
    assert c["from"] in ats and c["from"] + c["durationInFrames"] in ats


def test_loop_gets_hook_stage_copy():
    p = _plan(["Bold one.", "Daily carry", "Hidden magnet", "Get yours."], loop=True)
    hybrid.apply(p, _lib(), BRAND)
    loop = [s for s in p.props["stages"] if s["kind"] == "loop"]
    assert loop and loop[0]["text"] == "Bold one." and loop[0]["from"] == p.props["clips"][-1]["from"]
    assert all(s.get("stage") for s in p.props["screens"] if s["role"] == "loop")


def test_hook_opens_case_unless_middle_shows_opening():
    # тест x16a 16.12: хук — первая строка с кадра 0, чехол поднимается и открывается (видно, что внутри)
    p = _plan(["Secret Santa idea. / Bold one.", "A condom case", "Ultra-slim, eco-leather", "€19 · No code needed",
               "plaire.eu"])
    hybrid.apply(p, _lib(), BRAND)
    hook = p.props["stages"][0]
    assert hook["src"].startswith("lib3d/cut_open_") and hook["hookIn"] and hook["caseRise"] > 0
    assert hook["startFrom"] == hybrid.HOOK_OPEN_AT
    # в середине сцена с открытием (выноски к магниту) — в хуке чехол парит, открытие не повторяем
    p2 = _plan(["Bold one.", "Daily carry", "Opens with a magnet", "Pocket size", "Get yours."])
    hybrid.apply(p2, _lib(), BRAND)
    assert p2.props["stages"][0]["src"].startswith("lib3d/cut_float_")


def test_end_card_lands_before_text_and_no_double_site():
    p = _plan(["Bold one.", "A condom case", "Ultra-slim, eco-leather", "€19 · No code needed", "plaire.eu"])
    hybrid.apply(p, _lib(), BRAND, "brand_logo/plaire.png")
    end = p.props["stages"][-1]
    land = hybrid.DROP_LAND - hybrid.DROP_AT
    assert end["startFrom"] - end["pre"] == hybrid.DROP_AT              # чехол уже в кадре на свайпе — не пустое поле
    assert end["logoAt"] > land and end["textAt"] > land                # текст и логотип — после посадки
    assert end["site"] is None                                          # «plaire.eu» уже в тексте бита
    assert any(abs(x["t"] - (end["from"] + land) / 30) < 0.02 and x["kind"] == "magnet" for x in p.sfx)


def test_dark_shots_use_lit_tail_and_logo_start():
    from planner.script_video import lib3d_segment
    e = {"file": "x.mp4", "frames": 75, "fps": 30}
    edge = lib3d_segment("dark_macro_edge_cognac", {**e, "shot": "dark_macro_edge"}, 1.9, "cognac")
    assert abs(edge.src_start - (2.5 - 1.9)) < 0.01                     # хвост: ребро освещено целиком
    logo = lib3d_segment("dark_macro_logo_cognac", {**e, "shot": "dark_macro_logo"}, 1.9, "cognac")
    assert logo.src_start == 0.0                                        # начало: PLAIRE целиком, не «LAIR»


def test_pro_edit_impact_whoosh_and_dark_text_ends_before_flash():
    p = _plan(["Bold one.", "A condom case", "Ultra-slim, eco-leather", "€19 · No code needed", "plaire.eu"])
    p.sfx.append({"t": round(p.props["clips"][0]["durationInFrames"] / 30, 2), "kind": "click", "gain_db": -10})
    hybrid.apply(p, _lib(), BRAND, "brand_logo/plaire.png")
    end = p.props["stages"][-1]
    assert end["impactAt"] == hybrid.DROP_LAND - hybrid.DROP_AT          # удар камеры — на посадке чехла
    wh = [x for x in p.sfx if x["kind"] == "whoosh" and x.get("force")]
    assert len(wh) == 2                                                  # два свайпа сцены — два тихих «вжуха»
    assert not any(x["kind"] == "click" for x in p.sfx)                  # щелчок у свайпа хука убран (один звук)
    dark = [i for i, c in enumerate(p.props["clips"]) if c.get("lib3d")]
    for ci in dark:
        c = p.props["clips"][ci]
        s = next(s for s in p.props["screens"] if s["from"] == c["from"] and s.get("role") != "loop")
        assert s["from"] + s["durationInFrames"] <= c["from"] + c["durationInFrames"] - 4   # гаснет до вспышки


def test_end_early_moves_motion_exit():
    s = {"durationInFrames": 60, "motion": {"enter": {"land": 12}, "accent": {"land": 58},
                                            "exit": {"preset": "depth_push", "start": 52, "end": 60},
                                            "pulse": {"start": 12, "end": 52}}}
    hybrid._end_early(s, 4)
    m = s["motion"]
    assert s["durationInFrames"] == 56 and m["exit"] == {"preset": "depth_push", "start": 48, "end": 56}
    assert m["accent"] is None and m["pulse"]["end"] == 48
