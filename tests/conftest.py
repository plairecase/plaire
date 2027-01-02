"""Общее для всех тестов: схемы ролика (planner/scheme) и первая секунда (planner/first) включаются на запуск, а не на один
вызов — после каждого теста возвращаем как было, чтобы тесты не зависели от порядка."""
import copy

import pytest

from planner import first, scheme


@pytest.fixture(autouse=True)
def _modes_as_they_were():
    was = [(m.STATE, copy.deepcopy(m.STATE)) for m in (scheme, first)]
    yield
    for state, old in was:
        state.clear()
        state.update(old)
