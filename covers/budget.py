"""Учёт расходов Claude на агентов (лимит config.budget.monthly_usd, $10/мес на всё — plaire-agents-budget).

Журнал — `_autoedit_state/agents_budget.json`: {"months": {"2026-12": {"usd": 0.12, "calls": 40, "by": {...}}}}.
Обложки делают не больше двух дешёвых вызовов на ролик (выбор кадра, визуальная проверка); если лимит месяца
исчерпан — обходятся без API (кадр по сумме баллов, без визуальной проверки).
"""
from __future__ import annotations

from datetime import datetime, timezone


class Budget:
    def __init__(self, data: dict | None, monthly_usd: float, now: datetime | None = None):
        self.data = data or {}
        self.data.setdefault("months", {})
        self.limit = float(monthly_usd)
        self.key = (now or datetime.now(timezone.utc)).strftime("%Y-%m")
        self.month = self.data["months"].setdefault(self.key, {"usd": 0.0, "calls": 0, "by": {}})
        self.dirty = False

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
        self.dirty = True
