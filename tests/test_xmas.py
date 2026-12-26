"""Праздничный план 15–28.12 (docs/xmas-2026.md): тексты дословно, промо/отсечка, факты 3.1."""
import datetime as dt
import json

from planner import xmas

D15, D21, D23, D26 = (dt.date(2026, 12, d) for d in (15, 21, 23, 26))


def cal(cutoff=None, promo=True):
    c = json.loads(json.dumps(xmas.DEFAULT_CALENDAR))
    c["xmas_cutoff"], c["promo"]["first20"]["active"] = cutoff, promo
    return c


def test_plan_has_28_unique_videos():
    plan = xmas.load_plan()
    ids = [v["id"] for d in plan["days"] for v in d["videos"]]
    assert len(ids) == 28 == len(set(ids))


def test_season_bounds():
    assert xmas.phase_for(dt.date(2026, 12, 14)) is None
    assert xmas.phase_for(D15) == "gift" and xmas.phase_for(D23) == "final_days"
    assert xmas.phase_for(dt.date(2026, 12, 25)) == "christmas" and xmas.phase_for(D26) == "new_year"
    assert xmas.phase_for(dt.date(2026, 12, 29)) is None
    assert xmas.scripts_for(dt.date(2026, 12, 29)) == []


def test_x15a_texts_verbatim_and_promo_swap():
    a = xmas.scripts_for(D15, calendar=cal())[0]
    assert [b["on_screen"] for b in a["beats"]] == ["Gift for him / that isn't socks", "A condom case",
                                                    "Looks like a mini wallet", "Holds 2", "€19 for the first 20",
                                                    "plaire.eu"]
    assert a["promo"] == "FIRST20" and a["audio"]["mode"] == "music" and a["clean_source_audio"]
    off = xmas.scripts_for(D15, calendar=cal(promo=False))[0]
    assert "€29 · Free EU shipping" in [b["on_screen"] for b in off["beats"]]
    shown = {k: v for k, v in off.items() if k not in ("_xmas", "fallback")}
    assert "€19" not in json.dumps(shown, ensure_ascii=False)


def test_cutoff_lines():
    c = cal("2026-12-20")
    on = [b["on_screen"] for b in xmas.scripts_for(dt.date(2026, 12, 15), calendar=c)[0]["beats"]]
    assert on[-3] == "Order by Dec 20 for Christmas" and on[-1] == "plaire.eu"
    d20 = [b["on_screen"] for b in xmas.scripts_for(dt.date(2026, 12, 20), calendar=c)[0]["beats"]]
    assert "Order today for Christmas" in d20
    late = [b["on_screen"] for b in xmas.scripts_for(D21, calendar=c)[0]["beats"]]
    assert not any(t.startswith("Order ") for t in late)
    none = [b["on_screen"] for b in xmas.scripts_for(D15, calendar=cal())[0]["beats"]]
    assert not any(t.startswith("Order ") for t in none)


def test_organic_only_not_promote():
    b = xmas.scripts_for(dt.date(2026, 12, 16), calendar=cal())[0]
    assert b["plan_id"] == "x16a" and b["promote_ok"] is False


def test_fact_errors():
    assert xmas.fact_errors("Genuine leather gift box", True, None)
    assert xmas.fact_errors("€19 for the first 20", False, None)
    assert not xmas.fact_errors("€19 for the first 20 · No code needed", True, None)
    assert xmas.fact_errors("Order by Dec 19 for Christmas", True, None)
    assert not xmas.fact_errors("Order by Dec 19 for Christmas", True, dt.date(2026, 12, 19))


def test_hashtags_condomcase_and_pool():
    tags = xmas.hashtags("gift", 1, []).split()
    assert tags[:2] == ["#plaire", "#condomcase"] and len(tags) == 3
    assert all(t in xmas.HASHTAG_POOLS["gift"] for t in tags[2:])
    assert xmas.hashtags("gift", 1, [frozenset(tags)]) != " ".join(tags)


def test_pinned_and_instagram():
    a = xmas.scripts_for(D15, calendar=cal())[0]
    assert a["captions"]["pinned_comment"].startswith("Ships free across the EU")
    ig = a["captions"]["instagram"]
    assert len(ig.split("\n\n")) == 3 and len(ig) <= 240 and "plaire.eu" in ig and "link in bio" in ig.lower()
    late = xmas.scripts_for(D26, calendar=cal())[0]
    assert late["captions"]["pinned_comment"].startswith("Holds 2, eco-leather")


def test_expire_marks():
    import datetime as dt
    from planner import xmas
    man = {"items": [
        {"season": "xmas_2026", "plan_id": "x20a", "cutoff_used": True, "promo": None,
         "files": {"caption_tiktok": "2026-12-20/1/caption_tiktok.txt"}},
        {"season": "xmas_2026", "plan_id": "x20b", "cutoff_used": False, "promo": "FIRST20",
         "files": {"caption_tiktok": "2026-12-20/2/caption_tiktok.txt"}},
        {"season": "xmas_2026", "plan_id": "x19a", "cutoff_used": True, "promo": None,
         "files": {"caption_tiktok": "2026-12-20/3/caption_tiktok.txt"}},
    ]}
    cut = dt.date(2026, 12, 20)
    assert xmas.expire_marks(man, set(), dt.date(2026, 12, 20), cut, True) == []      # в день отсечки ещё можно
    got = xmas.expire_marks(man, {"2026-12-20/3"}, dt.date(2026, 12, 21), cut, True)
    assert got == ["x20a (2026-12-20/1)"]                                              # опубликованный не трогаем
    assert man["items"][0]["cutoff_expired"] is True and "cutoff_expired" not in man["items"][2]
    got = xmas.expire_marks(man, set(), dt.date(2026, 12, 21), cut, False)
    assert [g.split()[0] for g in got] == ["x20b", "x19a"]                             # промо выключили
    assert man["items"][1]["promo_expired"] is True


def test_pick_one_per_day():
    import datetime as dt
    import json
    from planner import xmas
    cal = json.loads(json.dumps(xmas.DEFAULT_CALENDAR))
    cal["xmas_cutoff"] = "2026-12-20"
    got = []
    for k in range(14):
        d = dt.date(2026, 12, 15) + dt.timedelta(days=k)
        one = xmas.pick_one(xmas.scripts_for(d, None, [], cal, one_colour=True), d, cal)
        assert len(one) == 1
        got.append((one[0]["plan_id"], one[0]["color"]))
    assert [g[0] for g in got[:6]] == ["x15a", "x16b", "x17b", "x18b", "x19a", "x20a"]   # со строкой отсечки
    assert all(g[0].endswith("a") for g in got[6:])                                       # потом слот A
    assert all(got[i][1] != got[i + 1][1] for i in range(13))                             # цвет через день


def test_relayout_keeps_replaced_3d_transition():
    a = xmas.scripts_for(D15, calendar=cal())[0]
    assert a["visual_pack"]["transition_3d"]                   # 16.12: в праздничных роликах есть 3D-переход
    for alt in ("t_toss", None):                              # первый не сел → другой; потом — склейка
        b = {**a, "visual_pack": {**a["visual_pack"], "transition_3d": alt}}
        assert xmas.relayout(b, 0.5, None)["visual_pack"]["transition_3d"] == alt


def test_pinned_repeat_not_error_for_fixed_text():
    from qc import captions as capqc
    a = {"tiktok": "one", "instagram": "two", "pinned_comment": xmas.pinned(D15, True)}
    b = {"tiktok": "three", "instagram": "four", "pinned_comment": xmas.pinned(D15, True)}
    assert capqc.repeats(a, [b, b]) == [capqc.repeats(a, [b])[0]]          # одна и та же причина — один раз
    assert capqc.repeats(a, [b], keys=("tiktok", "instagram")) == []
