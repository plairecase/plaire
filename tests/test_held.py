"""Картинка не стоит перед склейкой (planner/motion.held): превью на 30.12 — куску не хватило кадра, створка замерла."""
from planner import motion

CLIPS = [{"from": 0, "durationInFrames": 68}, {"from": 68, "durationInFrames": 67}, {"from": 135, "durationInFrames": 67},
         {"from": 202, "durationInFrames": 68, "lib3d": "sc_st_push"}]


def diffs(still=(), move=7.0):
    """Разница соседних кадров: съёмка движется, на склейках — скачок; still — кадры, где картинка стоит."""
    d = [0.0] + [move + 0.1 * (k % 5) for k in range(1, 270)]
    for k in (69, 136, 202):
        d[k] = 25.0
    for k in still:
        d[k] = 0.1
    return d


def test_moving_takes_have_no_notes():
    assert motion.held(diffs(), CLIPS) == []


def test_frozen_tail_is_found_with_its_time():
    assert motion.held(diffs(still=(134, 135)), CLIPS) == [(2, 134)]
    assert motion.held(diffs(still=(68,)), CLIPS) == [(1, 68)]                  # первый кадр нового плана повторил прошлый


def test_rest_that_is_meant_is_not_a_defect():
    calm = diffs(still=range(110, 136))                                       # чехол лежит: и до склейки ничего не двигалось
    assert motion.held(calm, CLIPS) == []
    assert motion.held(diffs(still=(200, 201, 268, 269)), CLIPS) == [(3, 200)]  # в 3D-сцене и в конце ролика покой нарочно
