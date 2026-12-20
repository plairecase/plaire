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
