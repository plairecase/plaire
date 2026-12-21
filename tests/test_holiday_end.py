"""Владелец 21.12: «Можешь уже убрать праздничные ролики» — с 22.12 праздничный план не делает ролик дня;
calendar.json на Диске (промо, отсечка — переключатели владельца) не меняется."""
import datetime as dt
import json
from pathlib import Path

from planner import xmas

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def test_holiday_plan_ends_on_owners_day():
    last = CFG["holiday"]["xmas_2026_last_day"]
    assert last == "2026-12-21"
    cal = xmas.clipped(xmas.DEFAULT_CALENDAR, last)
    assert xmas.phase_for(dt.date(2026, 12, 21), cal) == "final_days"
    for d in range(22, 29):
        assert xmas.phase_for(dt.date(2026, 12, d), cal) is None
    # календарь владельца не меняется: копия, промо и отсечка те же
    assert xmas.DEFAULT_CALENDAR["seasons"][0]["to"] == "2026-12-28"
    assert cal["promo"] == xmas.DEFAULT_CALENDAR["promo"] and cal["xmas_cutoff"] == xmas.DEFAULT_CALENDAR["xmas_cutoff"]
    assert xmas.clipped(xmas.DEFAULT_CALENDAR, None)["seasons"][0]["to"] == "2026-12-28"


def test_evening_writes_the_agents_script_for_tomorrow_again():
    # этап 3 включён владельцем; праздничный слот больше не перекрывает сценарий агентов
    from agents import evening
    ac = CFG["agents"]
    cal = xmas.clipped(None, CFG["holiday"]["xmas_2026_last_day"])
    holiday = xmas.phase_for(dt.date(2026, 12, 22), cal)
    assert holiday is None and evening.active(ac, dt.date(2026, 12, 21))
    assert not evening.holiday_shadow(ac, dt.date(2026, 12, 21), holiday)
