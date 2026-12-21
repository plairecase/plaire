"""Тень ИИ-агентов 19–21.12 (сравнение 21.12): ни один сценарий агентов не встал утром (0 из 3).
1) вечером кадров «хватало», утром монтаж отбрасывал планы проверкой «чехол в кадре» → память visible_bad.json,
   вечер эти планы не берёт; 2) не собрались ни сценарий агентов, ни запасной того же цвета → ролик другого цвета,
   а не день без ролика. Без Диска и без Claude."""
import datetime as dt
import json
from pathlib import Path

from agents import formats as fm
from planner import visible

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
DAY = dt.date(2026, 12, 21)


def _shot(sid, st, en, inside=False, world="studio_paper", colour="black"):
    return {"shot": {"id": sid, "dur": 5.0, "start": 0, "end": 5,
                     "vision": {"color": colour, "start_state": st, "end_state": en, "world": world, "hero_score": 8,
                                "shows_inside": inside, "case_bbox": [0.3, 0.3, 0.4, 0.3], "case_visible_ratio": 1.0}},
            "file": {"id": sid.split("#")[0], "name": sid.split("#")[0] + ".MOV"}}


SHOTS = [_shot("A#1", "closed", "closed"), _shot("B#1", "closed", "closed"), _shot("D#1", "closed", "closed"),
         _shot("C#1", "open", "open", True)]


def test_memory_remembers_shots_without_case_forgets_when_seen_again_and_after_30_days():
    m = visible.remember({}, {"C#1", "D#1"}, {"A#1"}, DAY)
    assert visible.remembered_bad(m, DAY) == {"C#1", "D#1"}
    # в этом запуске план и не нашёлся, и нашёлся (другой отрезок) — как утром: не годен
    m = visible.remember(m, {"C#1"}, {"C#1", "D#1"}, DAY + dt.timedelta(days=1))
    assert visible.remembered_bad(m, DAY + dt.timedelta(days=1)) == {"C#1"}
    assert m["shots"]["C#1"] == {"day": "2026-12-22", "times": 2}
    # старше 30 дней — забыт (и при чтении, и при следующей записи)
    late = DAY + dt.timedelta(days=1 + visible.MEMORY_DAYS + 1)
    assert visible.remembered_bad(m, late) == set()
    assert visible.remember(m, set(), set(), late) == {"shots": {}}


class _Drive:
    REMOTE = "gdrive:"

    def __init__(self, mem):
        self.mem = mem

    def read_json(self, path, default):
        if path.endswith("/" + visible.MEMORY):
            return self.mem
        return {"x": 1} if path.endswith("/clips_index.json") else default

    def _run(self, *a, **k):
        return ""


def test_evening_does_not_take_shots_the_morning_found_without_case(monkeypatch):
    import scripts.make_videos as mv
    from agents import evening
    monkeypatch.setattr(mv, "load_shots", lambda index, cfg: list(SHOTS))
    today = dt.datetime.now(dt.timezone.utc).date()
    st = evening.load_state(_Drive({"shots": {"C#1": {"day": today.isoformat(), "times": 1}}}), CFG)
    assert [s["shot"]["id"] for s in st["shots"]] == ["A#1", "B#1", "D#1"] and st["no_case"] == 1
    fmt = fm.catalogue(CFG)["studio3d"]
    # единственный открытый план утром отбрасывается → вечером формат не «годен», а в списке «снять»
    assert fm.feasible(SHOTS, "studio3d", fmt, "black", "studio_paper")[0]
    assert not fm.feasible(st["shots"], "studio3d", fmt, "black", "studio_paper")[0]
    assert "открытый чехол" in " ".join(fm.missing_needs(st["shots"], fmt, "black", "studio_paper"))
    st0 = evening.load_state(_Drive({}), CFG)
    assert len(st0["shots"]) == 4 and st0["no_case"] == 0


def test_agents_scenario_falls_back_to_same_colour_then_other_colour_video():
    from scripts.make_videos import agents_fallback
    sc = {"id": "2026-12-20_ai1_problem_solution_cognac", "color": "cognac"}
    day = [{"id": "2026-12-20_studio3d_black", "color": "black"},
           {"id": "2026-12-20_studio3d_cognac", "color": "cognac"}]
    out = agents_fallback(sc, day)
    chain, x = [], out
    while x.get("fallback"):
        x = x["fallback"]
        chain.append((x["id"], bool(x.get("day_alt"))))
    # тень 20.12: не собрались сценарий агентов и коньячный studio3d — теперь дальше чёрный, не пустой день
    assert chain == [("2026-12-20_studio3d_cognac", False), ("2026-12-20_studio3d_black", True)]
    assert "fallback" not in sc                                    # сценарий из chosen/<дата>.json не меняем
    assert agents_fallback(sc, []) == sc
    only_black = agents_fallback(sc, day[:1])
    assert only_black["fallback"]["id"] == "2026-12-20_studio3d_black"


def test_stage_3_on_with_holiday_shadow_until_28_12():
    from agents import evening
    a = CFG["agents"]
    assert a["enabled"] is True and a["shadow"] is True and a["shadow_until"] == "2026-12-28"   # владелец 21.12
    eve = dt.date(2026, 12, 21)
    # праздничный слот: ролик дня — праздничный план, сценарий агентов — тень (ролик для сравнения)
    assert evening.holiday_shadow(a, eve, "final_days") and not evening.shadow_on(a, eve)
    assert evening.active(a, eve)
    # 29.12 не праздник — сценарий агентов идёт в ролик дня, тени нет; после 28.12 праздничной тени нет
    assert not evening.holiday_shadow(a, dt.date(2026, 12, 28), None)
    assert not evening.holiday_shadow(a, dt.date(2026, 12, 29), "new_year")
    assert not evening.holiday_shadow({**a, "enabled": False}, eve, "final_days")


def test_director_never_changes_holiday_texts():
    from agents import fixes
    sc = {"id": "x21a", "locked_text": True, "hook": {"text": ["Order today for Christmas"]},
          "hook_backup": "Slim case.", "beats": [
              {"n": 1, "role": "a_introducing_open", "beats": [1, 4], "on_screen": "Order today for Christmas"},
              {"n": 2, "role": "a_fact_single", "beats": [5, 8], "on_screen": "Arrives in a Plaire box"},
              {"n": 3, "role": "loop", "beats": [9, 10]}]}
    new_sc, _, notes = fixes.apply(sc, [{"op": "shorten_text", "beat": 1}, {"op": "shorten_text", "beat": 2},
                                        {"op": "move_text", "beat": 2, "zone": "top"}], None)
    assert [b.get("on_screen") for b in new_sc["beats"][:2]] == ["Order today for Christmas", "Arrives in a Plaire box"]
    assert new_sc["hook"]["text"] == ["Order today for Christmas"]
    assert new_sc["beats"][1].get("text_zone") == "top"                  # место надписи — можно
    assert sum("праздничный текст не меняем" in n for n in notes) == 2


def test_shots_with_both_cases_go_to_mixed_and_cta_beats_only():
    """Владелец 21.12 «научи»: планы, где в кадре оба чехла (IMG_2008, IMG_1951, IMG_2012), не брал ни один бит."""
    from agents import caster
    both = _shot("E#1", "closed", "closed", world="street_hands", colour="both")
    black = _shot("A#1", "closed", "closed", world="street_hands", colour="black")
    shots = [both, black]
    ids = lambda beat: {s["shot"]["id"] for s in caster.candidates(beat, shots, "black", None, 1.0)}
    mixed = {"n": 2, "role": "a_fact_single", "beats": [5, 8], "shot_need": {"need": "any", "mix_colors": True}}
    cta = {"n": 4, "role": "cta", "beats": [13, 16], "shot_need": {"need": "any"}}
    hook = {"n": 1, "role": "a_introducing_open", "beats": [1, 4], "shot_need": {"need": "any"}}
    plain = {"n": 2, "role": "a_fact_single", "beats": [5, 8], "shot_need": {"need": "any"}}
    named = {"n": 3, "role": "cta", "beats": [9, 12], "shot_need": {"need": "any", "color": "black"}}
    assert ids(mixed) == {"E#1", "A#1"} and ids(cta) == {"E#1", "A#1"}
    assert ids(hook) == {"A#1"} and ids(plain) == {"A#1"}        # хук и обычный бит — только цвет ролика
    assert ids(named) == {"A#1"}                                  # надпись про один цвет — не «оба»


def test_case_in_frame_check_sees_either_case_when_both_are_in_frame():
    import numpy as np
    fr = np.full((1920, 1080, 3), 235, np.uint8)                  # светлый стол
    fr[700:1100, 150:500] = (20, 20, 20)                           # чёрный чехол (BGR)
    fr[700:1100, 600:950] = (40, 95, 160)                          # коньячный чехол (BGR)
    assert visible.blob(fr, "black") is not None and visible.blob(fr, "cognac") is not None
    m = visible.blob(fr, "both")
    assert m is not None and float(m.mean()) > 0.01
    assert visible.blob(np.full((1920, 1080, 3), 235, np.uint8), "both") is None
