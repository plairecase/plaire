"""Владелец 16.12: «$10 в месяц, аккуратно» — лимит дня растягивает остаток месяца на оставшиеся дни."""
from datetime import datetime

from covers.budget import Budget, day_limit, gate

CFG = {"budget": {"monthly_usd": 10.0, "daily_hard_usd": 0.6}}


def test_pace_spreads_month():
    b = Budget({}, 10, now=datetime(2027, 1, 1))
    assert abs(day_limit(CFG, b) - 10 / 31) < 1e-3


def test_daily_cap_and_month_cap():
    d: dict = {}
    b = Budget(d, 10, now=datetime(2026, 12, 30))
    assert day_limit(CFG, b) == 0.6
    b.add(0.6, who="qc")
    assert "день" in gate(CFG, d, 0.01, now=datetime(2026, 12, 30))[1]
    d2 = {"months": {"2026-12": {"usd": 10.0}}}
    assert "месяц" in gate(CFG, d2, now=datetime(2026, 12, 30))[1]
