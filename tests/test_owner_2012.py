"""Ролик 20.12 (x20a): «Condom case, holds 2» лёг на закрытый чехол — визуальная проверка ❌ text_matches_shot."""
import datetime as dt

from planner import xmas

THREE_D = ("a_hero_show_3d", "a_detail_light_line")


def test_holiday_3d_beat_never_takes_a_line_that_needs_the_open_case():
    # 3D-бит праздничного ролика ждёт закрытый чехол (need hero_closed) — надпись про открытый чехол или действие
    # («holds 2», «room for two», «magnetic», «a condom case») остаётся на своём кадре
    seen = 0
    for d in range(15, 29):
        for sc in xmas.scripts_for(dt.date(2026, 12, d)):
            for s in (sc, sc.get("fallback") or {}):
                for b in s.get("beats", []):
                    if b["role"] in THREE_D:
                        seen += 1
                        assert xmas._need_prefs(b["on_screen"])[0] == "hero_closed", (s["id"], b["on_screen"])
                    if "holds 2" in b["on_screen"].lower():
                        assert b["role"] == "open_inside" and b["shot_need"]["need"] == "open_inside", s["id"]
    assert seen                                               # 3D-бит в праздничных роликах остался


def _seg(world="studio_paper", zoom=(1.0, 0.0, 0.0), stab=False):
    from planner.templates import Segment
    return Segment("f", "IMG_1440.MOV", "s1", 0.15, 2.9, False, [0.3, 0.2, 0.4, 0.6], stabilize=stab, zoom=zoom,
                   world=world, color="cognac")


def _p(top=300, text="Condom case, holds 2", push=(1.0, 1.04)):
    from planner.templates import Plan
    clips = [{"src": "", "from": 0, "durationInFrames": 87, "pushIn": list(push), "role": "open_inside"}]
    screens = [{"from": 0, "durationInFrames": 87, "text": text, "layout": "L1", "top": top}]
    return Plan("script", "premium", {"fps": 30, "clips": clips, "screens": screens, "durationInFrames": 87}, [])


def _clear(p, k, sg, box):
    from planner.script_video import _block, clear_text
    why = clear_text(p, k, sg, box)
    c, sc = p.props["clips"][k], p.props["screens"][0]
    s = max(c["pushIn"]) * (1.04 if sg.stabilize else 1.0)
    top_s = 960 + (box[0] * 1920 - 960) * s + (c.get("offsetY") or 0)
    bot_s = 960 + (box[1] * 1920 - 960) * s + (c.get("offsetY") or 0)
    clear = sc["top"] + _block(sc) + 30 <= top_s + 0.5 or sc["top"] >= bot_s + 29.5
    return why, clear


def test_text_moves_off_a_case_that_rises_into_it():
    # ролик 20.12 x20a: открытый чехол поворачивался, верх по кадрам отрезка — 0.22 (на первом кадре 0.26)
    p = _p()
    why, clear = _clear(p, 0, _seg(), (0.22, 0.78))
    c = p.props["clips"][0]
    assert why and clear and c["fill"] and c["offsetY"] > 0
    # улица (пёстрый фон): поле не подставить — замечание в отчёт, кадр не трогаем
    p2 = _p()
    why2, clear2 = _clear(p2, 0, _seg("street_hands"), (0.22, 0.78))
    assert why2 and "касается" in why2 and not clear2 and not p2.props["clips"][0].get("offsetY")


def test_bottom_text_on_the_case_goes_above_it_when_there_is_no_room_below():
    # репетиция 22.12: режиссёр сдвинул надпись вниз, план сменился — «Shuts with a click» легла на тиснение
    p = _p(top=1100)
    why, clear = _clear(p, 0, _seg("gloves"), (0.38, 0.78))
    assert why and clear and p.props["screens"][0]["top"] == 300
    p2 = _p(top=1100)
    why2, clear2 = _clear(p2, 0, _seg("street_hands"), (0.2, 0.78))     # и сверху тесно — только замечание
    assert "касается" in why2 and not clear2 and p2.props["screens"][0]["top"] == 1100


def test_text_goes_under_a_small_case_and_untouched_when_clear():
    p = _p()
    why, clear = _clear(p, 0, _seg("street_hands"), (0.24, 0.5))       # под чехлом место есть
    assert why and clear and p.props["screens"][0]["top"] > 960 and p.props["clips"][0]["noPunch"]
    p2 = _p()
    why2, clear2 = _clear(p2, 0, _seg(), (0.36, 0.8))                   # чехол ниже надписи с зазором
    assert why2 is None and clear2 and p2.props["screens"][0]["top"] == 300 and "offsetY" not in p2.props["clips"][0]
    from planner.script_video import clear_text
    assert clear_text(_p(), 0, _seg(), None) is None                   # нет замера — не трогаем


def test_place_text_uses_the_shots_own_world_in_mixed_videos():
    # смешанный праздничный ролик: мир сценария None — сдвиг кадра с полем решает мир самого плана
    from planner import script_video
    from planner.templates import Plan  # noqa: F401
    shot = {"shot": {"id": "s1", "vision": {"world": "studio_paper", "case_bbox": [0.3, 0.23, 0.4, 0.55]},
                     "metrics": {}}, "file": {"id": "f", "name": "a.mov", "probe": {"hdr": False}}}
    sc = {"text": "Condom case, holds 2", "layout": "L1"}
    clips = [{"from": 0, "durationInFrames": 87, "pushIn": [1.0, 1.04]}]
    script_video._place_text(sc, shot, clips, 0, None)
    assert clips[0].get("fill") is True
    clips2 = [{"from": 0, "durationInFrames": 87, "pushIn": [1.0, 1.04]}]
    shot2 = {**shot, "shot": {**shot["shot"], "vision": {**shot["shot"]["vision"], "world": "street_hands"}}}
    script_video._place_text(dict(sc), shot2, clips2, 0, None)
    assert not clips2[0].get("fill")


def test_tracker_case_box_covers_every_frame_of_the_segment():
    import numpy as np
    from planner import visible
    m = np.zeros((960, 540), bool)
    m[300:700, 100:400] = True
    assert visible.extent(m) == (round(300 / 960, 4), round(700 / 960, 4))
    tr = [(0.1, True, 0, 0, 0, False, (0.30, 0.70)), (0.4, True, 0, 0, 0, False, (0.22, 0.72)),
          (0.9, False, 0, 0, 0, False, None), (3.5, True, 0, 0, 0, False, (0.05, 0.9))]
    assert visible.case_box(tr, 0.15, 3.0) == (0.22, 0.72)                # кадр вне отрезка не считается


def test_short_caption_is_hook_site_and_three_tags():
    """20.12 (критик): подпись x26a длиннее 150 знаков теряла стрелку владельца. С 21.12 владелец выбрал «максимально
    коротким»: только первая фраза (хук) + plaire.eu + #plaire #condomcase + 1 тег — промо-хвост и стрелка уходят."""
    from qc.text_check import short_caption
    cap = short_caption("got some christmas money? an eco-leather condom case, free shipping across the EU → plaire.eu"
                        " · €19 for the first 20, no code needed #plaire #condomcase #mensaccessories")
    assert cap == "got some christmas money? plaire.eu #plaire #condomcase #mensaccessories"
    cap2 = short_caption("stocking stuffer, grown-up edition 😏 condom case, holds 2. link in bio #plaire #condomcase")
    assert cap2 == "stocking stuffer, grown-up edition 😏 plaire.eu #plaire #condomcase #giftforhim"
    # меньше 3 слов — вместе со следующей фразой; длинная фраза — до запятой / двоеточия
    assert short_caption("to: him. from: you. an eco-leather condom case 🎁 plaire.eu").startswith("to: him. from: you. plaire.eu")
    assert short_caption("a one-person brand making one thing: a condom case that holds 2. ships free") \
        .startswith("a one-person brand making one thing plaire.eu")
    for c in (cap, cap2):
        assert short_caption(c) == c


def test_sweep_has_one_whoosh_even_on_a_zoom_cut():
    """Критик 20.12 (предпросмотр 22.12): 3D-пролёт лёг на склейку с наездом — «вжух» наезда (2.3 с) и «вжух»
    пролёта (2.4 с) звучали оба. Один звук на событие (владелец 16.12): остаётся один «вжух» с громкостью
    наезда, удар склейки и магнит остаются, мелкий звук рядом уходит."""
    from types import SimpleNamespace
    from planner import hybrid
    plan = SimpleNamespace(sfx=[
        {"t": 2.3, "kind": "whoosh", "gain_db": -8, "force": True, "zcut": True},
        {"t": 2.5, "kind": "hit", "gain_db": -15, "force": True},
        {"t": 2.45, "kind": "pop", "gain_db": -10},
        {"t": 2.6, "kind": "magnet", "gain_db": -7, "force": True},
        {"t": 5.0, "kind": "whoosh", "gain_db": -11, "force": True}])
    hybrid._whoosh(plan, 2.4, 30)
    near = [x for x in plan.sfx if abs(x["t"] - 2.4) <= 0.3]
    wh = [x for x in near if x["kind"] == "whoosh"]
    assert len(wh) == 1 and wh[0]["t"] == 2.4 and wh[0]["gain_db"] == -8
    assert {x["kind"] for x in near} == {"whoosh", "hit", "magnet"}
    assert any(x["t"] == 5.0 for x in plan.sfx)            # дальняя склейка не тронута
    # без наезда рядом — тихий «вжух» свайпа, как раньше
    plan2 = SimpleNamespace(sfx=[{"t": 4.0, "kind": "whoosh", "gain_db": -11, "force": True}])
    hybrid._whoosh(plan2, 2.4, 30)
    assert [x["gain_db"] for x in plan2.sfx if x["t"] == 2.4] == [-14]
