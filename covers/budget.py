"""Учёт расходов Claude на агентов (лимит config.budget.monthly_usd, $10/мес на всё — plaire-agents-budget).

Журнал — `_autoedit_state/agents_budget.json`: {"months": {"2026-12": {"usd": 0.12, "calls": 40, "by": {...}}}}.
Обложки делают не больше двух дешёвых вызовов на ролик (выбор кадра, визуальная проверка); если лимит месяца
исчерпан — обходятся без API (кадр по сумме баллов, без визуальной проверки).
"""
from __future__ import annotations

from datetime import datetime, timezone


class Budget:
    def __init__(self, data: dict | None, monthly_usd: float, now: datetime | None = None):
        self.data = data if data is not None else {}
        self.data.setdefault("months", {})
        self.limit = float(monthly_usd)
        self.key = (now or datetime.now(timezone.utc)).strftime("%Y-%m")
        self.month = self.data["months"].setdefault(self.key, {"usd": 0.0, "calls": 0, "by": {}})
        # владелец 16.12: «распоряжайся аккуратно, прошлый раз 5 € улетело за день» — учёт и по дням (все запуски)
        self.dkey = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
        self.days = self.data.setdefault("days", {})
        self.dirty = False

    @property
    def today(self) -> float:
        return float(self.days.get(self.dkey, 0.0))

    @property
    def spent(self) -> float:
        return float(self.month.get("usd", 0.0))

    def allow(self, est_usd: float = 0.01) -> bool:
        return self.spent + est_usd <= self.limit

    def add(self, usd: float, calls: int = 1, who: str = "covers") -> None:
        self.month["usd"] = round(self.spent + float(usd), 5)
        self.month["calls"] = int(self.month.get("calls", 0)) + calls
        by = self.month.setdefault("by", {})
        by[who] = round(float(by.get(who, 0.0)) + float(usd), 5)
        self.days[self.dkey] = round(self.today + float(usd), 5)
        for k in sorted(self.days)[:-40]:                 # журнал дней — последние 40
            self.days.pop(k, None)
        self.dirty = True


def gate(cfg: dict, data: dict | None, est: float = 0.02, now: datetime | None = None) -> tuple["Budget", str | None]:
    """Можно ли сейчас тратить Claude: лимит месяца (budget.monthly_usd) и дня (budget.daily_hard_usd) — на ВСЕ
    запуски (ежедневные и ручные) вместе. → (журнал, причина отказа или None)."""
    bc = cfg.get("budget") or {}
    b = Budget(data, bc.get("monthly_usd", 10.0), now=now)
    hard = day_limit(cfg, b)
    if not b.allow(est):
        return b, f"лимит Claude на месяц ${b.limit:.2f} исчерпан (потрачено ${b.spent:.2f})"
    if b.today + est > hard:
        return b, f"лимит Claude на день ${hard:.2f} исчерпан (сегодня ${b.today:.2f})"
    return b, None


def day_limit(cfg: dict, b: "Budget") -> float:
    """Лимит дня: остаток месяца (без сегодняшнего) поровну на оставшиеся дни, включая сегодня, но не больше
    budget.daily_hard_usd — деньги растягиваются на весь месяц, а не уходят за день (как 5 € в прошлый раз)."""
    import calendar
    bc = cfg.get("budget") or {}
    y, m, d = (int(x) for x in b.dkey.split("-"))
    days_left = calendar.monthrange(y, m)[1] - d + 1
    pace = max(0.0, b.limit - (b.spent - b.today)) / days_left
    return round(min(float(bc.get("daily_hard_usd", 0.6)), pace), 4)


def left_today(cfg: dict, b: "Budget") -> float:
    return max(0.0, min(day_limit(cfg, b) - b.today, b.limit - b.spent))
