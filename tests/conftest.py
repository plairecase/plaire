"""Общее для всех тестов: схемы ролика (planner/scheme) включаются на запуск, а не на один вызов — после каждого теста
возвращаем как было, чтобы тесты не зависели от порядка."""
import pytest

from planner import scheme


@pytest.fixture(autouse=True)
def _scheme_as_it_was():
    was = dict(scheme.STATE)
    yield
    scheme.STATE.clear()
    scheme.STATE.update(was)
