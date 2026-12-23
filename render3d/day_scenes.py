"""3D-сцены, которые делают в ролике дня середину истории между двумя настоящими планами (planner/story).

У части дублей нет конца: чехол достали и раскрыли, а как его закрывают, не снято. Раньше щелчок брали из другого места,
и выходило «все в кучу» (владелец 22.12). Теперь руки открывают чехол в съёмке, дальше одним куском идёт 3D — внутри два,
закрылся, — а в конце снова съёмка («Мне нужно соединять их вместе с настоящими»).

    sc_mx_ball    из маленькой арки по жёлобу в полу выкатывается каменный шар, огибает раскрытый чехол и сам его
                  закрывает: толкает створку, за вертикалью её забирает магнит, щелчок — шар качнулся в лунке и встал
    sc_mx_arena   раскрытый чехол стоит на каменном полу; пол вокруг него расходится кругами и поднимается ступенями —
                  амфитеатр, на сцене чехол и две упаковки. Створка идёт сама, за вертикалью падает, у края её дёргает
                  магнит — и от щелчка ступени волной падают обратно: ровный пол, закрытый чехол, тишина

Правила — как в hero_scenes: ни букв, ни цифр, ни летающих упаковок; тела с весом, движение гаснет само и не замирает;
штукатурка и солнце с фото plaire.eu. Верх кадра спокойный: там плоская надпись монтажа, рядом с кадрами — маска чехла
(m0001.png), чтобы буквы могли уйти за него. Щелчок (HIT) монтаж ставит на долю музыки.

python -m render3d.day_scenes --shot sc_mx_arena --color cognac --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np

from render3d import hero_scenes as hero, motion_bake as mb, motion_kit as kit
from render3d.hero_scenes import CREAM, DUNE, SAND, STONE, X, Z, bump, go, knock, soft, turns
from render3d.motion_kit import FPS

SHOTS = {
    "sc_mx_arena": ("вокруг раскрытого чехла поднимается каменный амфитеатр; чехол закрывается, и от щелчка ступени падают", 156, "scene"),
    "sc_mx_ball": ("из арки по жёлобу выкатывается каменный шар, обходит раскрытый чехол и закрывает его", 156, "scene"),
    "sc_mx_pool": ("раскрытый чехол стоит на камне над тихой водой; закрывается, и от щелчка по воде расходится круг", 156, "scene"),
}
HIT = {"sc_mx_arena": 3.10, "sc_mx_ball": 3.10, "sc_mx_pool": 3.10}  # секунда щелчка от начала клипа
SCENES = {                                                         # shut — чехол закрывается на этой секунде, до неё раскрыт
    "sc_mx_arena": {"set": "круглый каменный амфитеатр", "light": "низкое солнце слева", "camera": "обходит дугой и подъезжает",
                    "action": "пол поднимается ступенями, чехол закрывается, ступени падают", "accent": 3.10, "shut": 3.10},
    "sc_mx_ball": {"set": "каменный пол с жёлобом и арка в стене", "light": "солнце справа", "camera": "обходит дугой и подъезжает",
                   "action": "шар катится из арки по жёлобу, толкает створку, чехол закрывается", "accent": 3.10, "shut": 3.10},
    "sc_mx_pool": {"set": "камень в воде и круглые ворота в стене", "light": "солнце слева, за воротами светлое небо",
                   "camera": "спускается к воде, обходит дугой и подъезжает", "action": "вода дышит, чехол закрывается, от щелчка идёт круг",
                   "accent": 3.10, "shut": 3.10},
}
FSTOP = {"sc_mx_arena": 2.0, "sc_mx_ball": 2.0, "sc_mx_pool": 2.2}
TONE = {"sc_mx_arena": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
        "sc_mx_ball": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}},
        "sc_mx_pool": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}}}
PAL = {"sc_mx_arena": {c: {"arena": STONE, "steps": ("#DFD6C9", "#D8CDBD", "#D1C5B4", "#C9BBA9", "#C3B3A2"), "wall": w}
                       for c, w in (("cognac", DUNE), ("black", SAND))},
       "sc_mx_ball": {"cognac": {"floor": CREAM, "wall": SAND, "ball": "#26282C", "vein": "#D8CDBD"},
                      "black": {"floor": SAND, "wall": CREAM, "ball": "#663A28", "vein": "#C9A184"}},
       "sc_mx_pool": {c: {"stone": SAND, "wall": w, "bed": "#4A4239", "dawn": "#F6EBD9"}
                      for c, w in (("cognac", CREAM), ("black", CREAM))}}
SEE = {"sc_mx_arena": {                                             # что видно под строками сценария (agents/scenes)
    "inside": "3D: the same case stands open on a round stone floor, two condoms under the strap, stone steps rise around it like a small theatre",
    "shut": "3D: the case shuts by itself with a click and the steps drop flat; then a studio shot of the closed case"},
       "sc_mx_ball": {
    "inside": "3D: the same case stands open on a stone floor, two condoms under the strap; a stone ball rolls out of a small arch towards it",
    "shut": "3D: the ball rolls round and nudges the case shut with a click; then a studio shot of the closed case"},
       "sc_mx_pool": {
    "inside": "3D: the same case stands open on a flat stone above calm water, two condoms under the strap; a round gate glows behind it",
    "shut": "3D: the case shuts with a click and one ring spreads across the still water; then a studio shot of the closed case"}}
SHOWN = {"sc_mx_arena": "it stands open on a round stone floor, stone steps rise around it, it shuts by itself with a click and the steps drop back",
         "sc_mx_ball": "it stands open on a stone floor, a polished stone ball rolls out of a small arch along a groove, goes round it and "
                       "nudges it shut with a click, then comes to rest",
         "sc_mx_pool": "it stands open on a flat stone above calm dark water in front of a round gate, shuts by itself with a click, and a "
                       "ring spreads across its reflection"}                   # то же для режиссёра готового ролика (planner/story: act_note)
OPENING = {"sc_mx_arena", "sc_mx_ball", "sc_mx_pool"}               # видно нутро чехла


def kind(shot: str) -> str:
    return SHOTS[shot][2]


# ------------------------------------------------------------------ амфитеатр поднимается, чехол закрывается, ступени падают
ARENA, STEP, RISE, HIGH = 10.2, 3.7, 1.3, 9.0                      # арена: радиус; ступени: ширина, высота; толщина камня, см
OPEN, TAKE = 146.0, 0.86                                           # угол раскрытия и за сколько секунд створка проходит путь
HEAD = 0.30                                                        # чехол уже стоит, пол ещё ровный — запас на медленную музыку, с
FIRST, NEXT, SLOW = HEAD + 0.10, 0.20, 0.13                        # ступени встают: первая, каждая следующая через, плавность, с
RUN, FALL = 0.07, 490.0                                            # толчок доходит до следующей за; камень идёт вниз, см/с²


def shut_flap(t: float) -> float:
    """Угол створки, t — секунды от щелчка: поднимается не спеша, за вертикалью падает, чуть отскакивает от магнита."""
    if t >= 0:
        return 2.4 * math.sin(math.pi * t / 0.11) * (1 - t / 0.11) if t < 0.11 else 0.0
    u = max(0.0, 1 + t / TAKE)
    return OPEN * (1 - 0.34 * u ** 2.2 - 0.66 * u ** 4.6) + 2.0 * math.sin(2.1 * t) * soft(-t / TAKE)


def landing(k: int) -> float:
    """Секунда клипа, когда ступень k легла на место."""
    return HIT["sc_mx_arena"] + RUN * k + math.sqrt(2 * RISE * k / FALL)


def level(k: int, c: float) -> float:
    """Высота верха ступени k, см. Нулевая — круг, где стоит чехол: от щелчка только вздрагивает."""
    if k == 0:
        return -0.9 * knock(c - HIT["sc_mx_arena"], 0.15, 2.3) / 0.537
    high, t = RISE * k * hero.crit(c - FIRST - NEXT * (k - 1), SLOW), c - HIT["sc_mx_arena"] - RUN * k
    if t <= 0:
        return high
    down = c - landing(k)
    return high - FALL * t * t / 2 if down < 0 else 0.10 * math.sqrt(k) * RISE * knock(down, 0.08, 3.5) / 0.537


def arena_camera(c: float) -> tuple:
    """Кран обходит чехол одной дугой и опускается; пока чехол раскрыт, он целиком в кадре, вслед за створкой камера
    подаётся вперёд и дальше едет не останавливаясь."""
    t, c = c - HIT["sc_mx_arena"], c - HEAD
    u = c / 4.6
    k = soft((t + 0.80) / 1.15)
    az = math.radians(-120.0 + 46.0 * u * (1.15 - 0.15 * u))
    el = math.radians(29.0 - 14.0 * soft((c - 0.2) / 2.7) - 3.5 * soft((t + 0.1) / 1.7))
    d = 52.5 - 10.0 * k - 1.8 * c + 0.7 * knock(t, 0.14, 2.6)
    aim = np.array([-3.4 * (1 - k), 0.0, 6.6 + 0.4 * k])
    return aim + d * np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)]), aim


def arena(c: float) -> dict:
    """Створка идёт против часовой (если смотреть сверху), чехол от неё чуть доворачивает назад, а щелчок бросает его следом."""
    t = c - HIT["sc_mx_arena"]
    yaw = -19.0 + 23.0 * soft((t + 0.30) / 0.62) - 5.0 * bump(t + TAKE, 0.62) * soft(-t / 0.3) + 7.0 * knock(t, 0.20, 1.7) + 1.6 * math.sin(1.1 * t)
    fall = -FALL * t * t if t > 0 else 0.0                           # камень ушёл вниз — чехол догоняет его падая
    low = max(level(0, c), fall) if 0 < t < 0.05 else level(0, c)
    lean = 3.0 * knock(t, 0.16, 2.0)                                 # качнулся от удара створки
    q = turns((Z, yaw), (X, lean))
    at = np.array([0.0, 0.25 * (1 - go(t, 0.09)) if t > 0 else 0.0, 4.0 + low])
    return {"at": at, "q": q, "pivot": hero.MID, "flap": shut_flap(t)}


def ring(inner: float, outer: float, high: float, mat, edge: float = 0.4):
    """Каменное кольцо с верхом на нуле, края верха скруглены."""
    a = np.linspace(0, np.pi / 2, 8)
    prof = [(outer, -high)] + [(outer - edge + edge * math.cos(x), -edge + edge * math.sin(x)) for x in a] \
        + [(inner + edge - edge * math.sin(x), -edge + edge * math.cos(x)) for x in a] + [(inner, -high)]
    ob = kit.turned("ring", prof, mat, 160)
    ob.modifiers.new("e", "EDGE_SPLIT").split_angle = math.radians(50)
    return ob


def sc_mx_arena(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot, pal = "sc_mx_arena", PAL["sc_mx_arena"][color]
    az, el = hero._light(shot, pal["wall"], (-146.0, 35.0, 5.6, (1.0, 0.87, 0.72)), 0.34, 32.0)
    kit.shade(az, el, (0, 30, 20), edge=13.0, tilt=50.0, far=70.0)
    pose = lambda k: lambda c: ((0.0, 0.0, level(k, c)), (0.0, 0.0, 0.0))                                        # noqa: E731
    hero.moved(kit.puck(ARENA, HIGH, kit.plaster(pal["arena"], 0.35), 0.4), frames, pose(0))
    n = len(pal["steps"])
    for k, code in enumerate(pal["steps"], 1):
        r = ARENA + STEP * (k - 1) + 0.12
        hero.moved(ring(r, r + STEP - 0.12 if k < n else 260.0, HIGH, kit.plaster(code, 0.4)), frames, pose(k))
    kit.block(-120, 120, 34.0, 38.0, -6, 140, kit.plaster(pal["wall"]), 0)
    return hero._act(shot, color, frames, detail, nodes)


# ------------------------------------------------------------------ шар выкатывается из арки и закрывает чехол
BALL, ROUND, SPOT = 1.7, 6.0, (-3.8, 0.0)                          # радиус шара; жёлоб огибает корешок чехла: радиус дуги, середина, см
CUT, WIDE, DIMPLE = 0.85, 2.2, 0.22                                # жёлоб: глубина, скругление дна; лунка в конце глубже на, см
TURN, REST, STOP = 202.0, 84.0, 60.0                               # углы вокруг корешка, °: прямая входит в дугу; лунка; конец жёлоба
BACK = 22.0                                                        # стена с аркой, см
WIDE_OPEN, LET, PULL = 146.0, 78.0, 0.30                           # створка ждёт раскрытой; отсюда её забирает магнит — за столько секунд
SPEED = (18.0, 15.5, 11.0, 2.0)                                    # шар, см/с: у створки, сразу после касания, когда отпустил её; разгон до неё, см/с²
ROCK, CALM = 1.3, 0.55                                             # качается в лунке, Гц; успокаивается, с
SKIN = ((0, 30, 60, 90, 120, 146, 180), (0.50, 0.39, 0.32, 0.32, 0.38, 0.44, 0.50))     # наружная сторона створки от оси корешка, см


def behind(flap: float) -> float:
    """На сколько градусов середина шара отстаёт от створки, пока он её толкает."""
    return math.degrees(math.asin((BALL + float(np.interp(flap, *SKIN))) / ROUND))


def arc(beta: float) -> float:
    """Путь по жёлобу до угла beta (от корешка: 0 — закрытая створка, 90 — к зрителю), см; ноль — где прямая вошла в дугу."""
    return ROUND * math.radians(TURN - beta)


def way(s: float) -> tuple[np.ndarray, np.ndarray]:
    """Точка жёлоба на пути s и куда он там идёт (x, y)."""
    b = math.radians(TURN) - max(s, 0.0) / ROUND
    at, to = np.array([math.cos(b), -math.sin(b)]), np.array([math.sin(b), math.cos(b)])
    return np.array(SPOT) + ROUND * at + min(s, 0.0) * to, to


def touch() -> float:
    """Когда шар дотрагивается до створки: секунды от щелчка (меньше нуля)."""
    return -PULL - 2 * (arc(LET + behind(LET)) - arc(WIDE_OPEN + behind(WIDE_OPEN))) / (SPEED[1] + SPEED[2])


def ball_path(t: float) -> float:
    """Где шар, см пути; t — секунды от щелчка. Катится ровно, у створки теряет часть хода, отпустив её — закатывается в
    лунку и качается."""
    meet, free, end, t0 = arc(WIDE_OPEN + behind(WIDE_OPEN)), arc(LET + behind(LET)), arc(REST), touch()
    v0, v1, v2, a = SPEED
    push = -PULL - t0
    if t < t0:
        return meet + v0 * (t - t0) + a * (t - t0) ** 2 / 2
    if t < -PULL:
        return meet + v1 * (t - t0) + (v2 - v1) / push * (t - t0) ** 2 / 2
    w, u, x = 2 * math.pi * ROCK, t + PULL, free - end
    return end + math.exp(-u / CALM) * (x * math.cos(w * u) + (v2 + x / CALM) / w * math.sin(w * u))


def ball_flap(t: float) -> float:
    """Угол створки: стоит, пока шар не коснётся; идёт перед ним; за вертикалью её забирает магнит, у края чуть отскакивает."""
    if t >= 0:
        return 2.4 * math.sin(math.pi * t / 0.11) * (1 - t / 0.11) if t < 0.11 else 0.0
    if t >= -PULL:                                                  # вошла со скоростью шара, дальше — всё быстрее
        u, v = 1 + t / PULL, math.degrees(SPEED[2] / ROUND) * PULL
        return LET - v * u - (LET - v) * (0.55 * u ** 2 + 0.45 * u ** 4)
    beta = TURN - math.degrees(ball_path(t) / ROUND)
    a = np.linspace(LET - 2, WIDE_OPEN, 120)
    return float(np.interp(beta, [x + behind(x) for x in a], a))


def deep(s) -> np.ndarray:
    """Глубина жёлоба на пути s: у конца — лунка."""
    return CUT + DIMPLE * np.exp(-((np.asarray(s, float) - arc(REST)) / 1.7) ** 2)


def ball_at(t: float) -> tuple[np.ndarray, np.ndarray]:
    """Место середины шара (см) и его поворот: катится без скольжения."""
    s = ball_path(t)
    n = max(2, int(abs(s) / 0.15) + 1)
    q = np.array([1.0, 0, 0, 0])
    for a, b in zip(np.linspace(0, s, n), np.linspace(0, s, n)[1:]):
        x, y = way((a + b) / 2)[1]
        q = mb.mul(mb.axis((-y, x, 0.0), math.degrees((b - a) / BALL)), q)
    return np.array([*way(s)[0], BALL - float(deep(s))]), q


def ball_camera(c: float) -> tuple:
    """Кран спускается и обходит чехол слева направо; за створкой камера подаётся вперёд и дальше едет не останавливаясь."""
    t, c = c - HIT["sc_mx_ball"], c - HEAD
    u, k = c / 4.8, soft((t + 0.80) / 1.15)
    az = math.radians(-114.0 + 33.0 * u * (1.12 - 0.12 * u))
    el = math.radians(24.0 - 14.0 * soft((c - 0.4) / 2.7) - 2.0 * soft((t + 0.1) / 1.7))
    d = 55.0 - 10.5 * k - 1.6 * c + 0.7 * knock(t, 0.14, 2.6)
    aim = np.array([-3.9 + 3.0 * k, 0.0, 6.6 + 0.4 * k])
    return aim + d * np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)]), aim


def ball_case(c: float) -> dict:
    """Чехол стоит, пока шар закрывает его; от щелчка вздрагивает, отъезжает на пару миллиметров и чуть поворачивается."""
    t = c - HIT["sc_mx_ball"]
    q = turns((Z, 5.0 * (1 - go(t, 0.12)) + 5.0 * knock(t, 0.20, 1.7)), (X, 2.6 * knock(t, 0.16, 2.0)))
    return {"at": np.array([0.0, 0.25 * (1 - go(t, 0.09)), 4.0]), "q": q, "pivot": hero.MID, "flap": ball_flap(t)}


def carved(mat):
    """Каменный пол с жёлобом: от арки прямо, потом вокруг корешка чехла, в конце — лунка."""
    fine = lambda a, b, far: np.concatenate([-np.geomspace(far, 1.0, 14) + a + 1.0 - 1e-6, np.arange(a, b, 0.11), np.geomspace(1.0, far, 14) + b - 1.0])   # noqa: E731
    X_, Y_ = np.meshgrid(fine(-14.0, 9.0, 260.0), fine(-9.5, BACK + 2, 260.0))
    start, to = way(0.0)
    rel = np.stack([X_ - start[0], Y_ - start[1]], -1)
    line = np.clip(rel @ to, -BACK - 30.0, 0.0)
    near = np.linalg.norm(rel - line[..., None] * to, axis=-1)
    px, py = X_ - SPOT[0], Y_ - SPOT[1]
    beta = np.degrees(np.arctan2(-py, px)) % 360.0
    s = ROUND * np.radians(TURN - np.clip(np.where(beta > TURN + 90, beta - 360.0, beta), STOP, TURN))
    b = math.radians(TURN) - s / ROUND
    bow = np.hypot(px - ROUND * np.cos(b), py + ROUND * np.sin(b))
    s, off = np.where(near < bow, line, s), np.minimum(near, bow)
    low = np.sqrt(np.maximum(WIDE ** 2 - off ** 2, 0.0)) - (WIDE - deep(s))
    z = -0.10 * np.log1p(np.exp(np.clip(low / 0.10, -40, 40)))       # края жёлоба скруглены
    i = np.arange(X_.size).reshape(X_.shape)
    F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return kit.mesh("floor", np.stack([X_, Y_, z], -1).reshape(-1, 3), F, mat)


def marble(code: str, vein: str):
    """Полированный камень с редкими жилами: по ним видно, что шар катится."""
    from render3d.case_look import _G
    g = _G("marble")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    wave = g.noise(co, 4.5, 5.0, 0.55).outputs["Fac"]
    gap, some = g.node("ShaderNodeMath", operation="SUBTRACT"), g.node("ShaderNodeMath", operation="MULTIPLY")
    g.link(g.ramp(wave, 0.488, 0.5), gap.inputs[0])
    g.link(g.ramp(wave, 0.5, 0.512), gap.inputs[1])
    g.link(gap.outputs[0], some.inputs[0])
    g.link(g.ramp(g.noise(co, 2.6, 2.0).outputs["Fac"], 0.42, 0.6), some.inputs[1])      # жила то видна, то уходит в камень
    m = g.node("ShaderNodeMix")
    m.data_type = "RGBA"
    g.link(some.outputs[0], m.inputs["Factor"])
    m.inputs["A"].default_value, m.inputs["B"].default_value = (*kit.rgb(code), 1), (*kit.rgb(vein), 1)
    g.link(m.outputs["Result"], g.b.inputs["Base Color"])
    g.b.inputs["Roughness"].default_value, g.b.inputs["Specular IOR Level"].default_value = 0.22, 0.5
    return g.m


def sc_mx_ball(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot, pal = "sc_mx_ball", PAL["sc_mx_ball"][color]
    az, el = hero._light(shot, pal["wall"], (-40.0, 31.0, 4.7, (1.0, 0.88, 0.74)), 0.36, 30.0)
    kit.shade(az, el, (0, BACK, 22), edge=21.0, tilt=-75.0, far=70.0)
    carved(kit.plaster(pal["floor"], 0.35))
    wall = kit.plaster(pal["wall"])
    door = float(way(-(BACK - way(0.0)[0][1]) / -way(0.0)[1][1])[0][0])                        # где жёлоб уходит в стену
    kit.opening(kit.arched(4.7, 2.0), wall, BACK, thick=8.0, edge=0.35, x=door)
    for box in ((door - 14, door + 14, BACK + 14, BACK + 16, -4, 14), (door - 14, door + 14, BACK + 7.5, BACK + 16, 9, 11),
                (door - 16, door - 14, BACK + 7.5, BACK + 16, -4, 11), (door + 14, door + 16, BACK + 7.5, BACK + 16, -4, 11)):
        kit.block(*box, wall, 0)                                                               # за аркой — тёмная комната
    a = np.linspace(-np.pi / 2, np.pi / 2, 49)
    ball, prev = kit.turned("ball", np.stack([BALL * np.cos(a) + 1e-4, BALL * np.sin(a)], -1), marble(pal["ball"], pal["vein"]), 96), None
    for f in range(frames + 2):
        prev = hero.key(ball, f, *ball_at((f - 1) / FPS - HIT[shot]), prev)
    return hero._act(shot, color, frames, detail, nodes)


# ------------------------------------------------------------------ чехол над водой: от щелчка расходится круг
ISLE, SEA, BED = (-12.0, 6.6, -2.4, 5.6), -0.9, -4.6               # камень, на котором чехол: x0, x1, y0, y1; уровень воды; дно, см
GATE = (-1.0, 1.0, 7.0, 26.0)                                      # круглые ворота: x, высота середины, радиус, где стена, см
RING = (10.5, 2.6, 3.1, 0.11, 1.2)                                 # круг по воде: ход, см/с; волна; ширина; высота, см; тает за, с
STONES = ((9.5, 9.0, 2.9), (4.6, 15.0, 2.6), (0.6, 20.6, 2.3))     # камни дорожкой к воротам: x, y, радиус, см


def rings(t: float) -> tuple:
    """Два круга от щелчка — от удара створки и от того, как чехол качнулся: (путь, см; высота, см) каждого."""
    out = []
    for late, part in ((0.0, 1.0), (0.42, 0.45)):
        u = t - late
        out.append((1.0 + RING[0] * max(u, 0.0), part * RING[3] * soft(u / 0.12) * go(u, RING[4]) if u > 0 else 0.0))
    return tuple(out)


def pool_camera(c: float) -> tuple:
    """Кран опускается почти к воде, обходит камень дугой; за створкой камера подаётся вперёд и дальше едет не останавливаясь."""
    t, c = c - HIT["sc_mx_pool"], c - HEAD
    u, k = c / 4.8, soft((t + 0.80) / 1.15)
    az = math.radians(-118.0 + 39.0 * u * (1.12 - 0.12 * u))
    el = math.radians(21.0 - 9.5 * soft((c - 0.2) / 2.9) - 2.0 * soft((t + 0.1) / 1.7))
    d = 54.0 - 10.0 * k - 1.6 * c + 0.7 * knock(t, 0.14, 2.6)
    aim = np.array([-3.6 + 3.2 * k, 0.0, 6.3 + 0.5 * k])
    return aim + d * np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)]), aim


def pool_case(c: float) -> dict:
    t = c - HIT["sc_mx_pool"]
    yaw = -16.0 + 20.0 * soft((t + 0.30) / 0.62) - 5.0 * bump(t + TAKE, 0.62) * soft(-t / 0.3) + 7.0 * knock(t, 0.20, 1.7) + 1.4 * math.sin(1.1 * t)
    return {"at": np.array([0.0, 0.25 * (1 - go(t, 0.09)), 4.0]), "q": turns((Z, yaw), (X, 3.0 * knock(t, 0.16, 2.0))), "pivot": hero.MID,
            "flap": shut_flap(t)}


def water(frames: int):
    """Тихая глубокая вода: дышит сама, от щелчка по ней идут круги вдоль края камня. Отражает по Френелю, вглубь видно едва:
    над водой — только тонкая плита. Без преломления — в наших настройках рендера его лучей нет."""
    from render3d.case_look import _G
    g = _G("water")
    n = g.node("ShaderNodeSeparateXYZ")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    g.link(co, n.inputs[0])
    x0, x1, y0, y1 = ISLE
    q = [g.math("MAXIMUM", g.math("SUBTRACT", g.math("ABSOLUTE", g.math("SUBTRACT", g.math("DIVIDE", n.outputs[i], kit.CM), (a + b) / 2)), (b - a) / 2 - 1.0))
         for i, a, b in ((0, x0, x1), (1, y0, y1))]
    away = g.math("SUBTRACT", g.math("SQRT", g.math("ADD", g.math("MULTIPLY", q[0], q[0]), g.math("MULTIPLY", q[1], q[1]))), 1.0)
    calm = g.noise(co, 5.5, 2.0, 0.45)
    calm.noise_dimensions = "4D"
    high = g.math("MULTIPLY", calm.outputs["Fac"], 0.055)
    keys = [(calm.inputs["W"], lambda t: 0.55 * (t + 10))]
    for i in (0, 1):
        way_, big = g.node("ShaderNodeValue"), g.node("ShaderNodeValue")
        off = g.math("SUBTRACT", away, way_.outputs[0])
        env = g.math("EXPONENT", g.math("MULTIPLY", g.math("MULTIPLY", off, off), -1.0 / RING[2] ** 2))
        crest = g.math("COSINE", g.math("MULTIPLY", off, 2 * math.pi / RING[1]))
        high = g.math("ADD", high, g.math("MULTIPLY", g.math("MULTIPLY", env, crest), big.outputs[0]))
        keys += [(way_.outputs[0], lambda t, i=i: rings(t)[i][0]), (big.outputs[0], lambda t, i=i: rings(t)[i][1])]
    for f in range(frames + 2):
        for sock, value in keys:
            sock.default_value = value((f - 1) / FPS - HIT["sc_mx_pool"])
            sock.keyframe_insert("default_value", frame=f)
    b = g.node("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 1.0, kit.CM
    g.link(high, b.inputs["Height"])
    clear, shine, mix, edge = (g.node("ShaderNodeBsdfTransparent"), g.node("ShaderNodeBsdfAnisotropic"), g.node("ShaderNodeMixShader"),
                               g.node("ShaderNodeFresnel"))
    shine.inputs["Roughness"].default_value, edge.inputs["IOR"].default_value = 0.02, 1.62       # глубокая вода: зеркало плотнее
    for x in (shine, edge):
        g.link(b.outputs["Normal"], x.inputs["Normal"])
    clear.inputs["Color"].default_value = (*kit.rgb("#7C756B"), 1)
    under = g.node("ShaderNodeNewGeometry").outputs["Backfacing"]                              # снизу вода не зеркало: солнце доходит до дна
    g.link(g.math("MULTIPLY", edge.outputs[0], g.math("SUBTRACT", 1.0, under)), mix.inputs[0])
    g.link(clear.outputs[0], mix.inputs[1])
    g.link(shine.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], next(x for x in g.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return g.m


def dawn(code: str):
    """Светлое небо за воротами: видно в них самих и в воде, комнату не освещает."""
    from render3d.case_look import _G
    g = _G("dawn")
    e = g.node("ShaderNodeEmission")
    e.inputs["Color"].default_value, e.inputs["Strength"].default_value = (*kit.rgb(code), 1), 0.95
    g.link(e.outputs[0], next(x for x in g.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    y = GATE[3] + 9
    ob = kit.mesh("dawn", [(-90, y, -60), (90, y, -60), (90, y, 60), (-90, y, 60)], [(0, 1, 2, 3)], g.m, False)
    ob.visible_diffuse = ob.visible_shadow = False
    return ob


def sc_mx_pool(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    shot, pal = "sc_mx_pool", PAL["sc_mx_pool"][color]
    hero._light(shot, pal["wall"], (-130.0, 32.0, 4.7, (1.0, 0.88, 0.74)), 0.36, 30.0)
    dawn(pal["dawn"])
    stone, wall = kit.plaster(pal["stone"], 0.35), kit.plaster(pal["wall"])
    kit.block(*ISLE, BED, 0.0, stone, 0.5)
    for k, (x, y, r) in enumerate(STONES):
        kit.puck(r, 5.0, stone, 0.4).location = (x * kit.CM, y * kit.CM, (SEA + 0.35) * kit.CM)
    kit.block(-300, 300, -300, 300, BED - 2, BED, kit.plaster(pal["bed"], 0.4), 0)
    kit.opening(kit.round_hole(GATE[2], GATE[1], 160), wall, GATE[3], thick=5.0, edge=0.4, x=GATE[0])
    kit.mesh("water", [(-300, -300, SEA), (300, -300, SEA), (300, 300, SEA), (-300, 300, SEA)], [(0, 1, 2, 3)], water(frames), False)
    return hero._act(shot, color, frames, detail, nodes)


BUILD = {"sc_mx_arena": sc_mx_arena, "sc_mx_ball": sc_mx_ball, "sc_mx_pool": sc_mx_pool}
MOVES = {"sc_mx_arena": arena, "sc_mx_ball": ball_case, "sc_mx_pool": pool_case}
CAMERA = {"sc_mx_arena": arena_camera, "sc_mx_ball": ball_camera, "sc_mx_pool": pool_camera}
for mine, theirs in ((BUILD, hero.BUILD), (MOVES, hero.MOVES), (CAMERA, hero.CAMERA), (FSTOP, hero.FSTOP), (TONE, hero.TONE), (HIT, hero.HIT)):
    theirs.update(mine)                                              # сборка, камера и рендер — общие с hero_scenes
hero.OPENING |= OPENING


def pocket(shot: str, t: float) -> tuple[float, float]:
    """Где на экране карман чехла (у сгиба, чуть выше середины), доли кадра: туда уходят прочитанные буквы (planner/flight)."""
    m = MOVES[shot](t)
    x, y = hero.screen(shot, t, [m["at"] + mb.spin(m["q"], np.array([-3.4, 0.0, 1.0]) + hero.MID - m["pivot"])])[0]
    return float(x), float(y)


def open_angles(shot: str, frames: int) -> list[float]:
    return [MOVES[shot](f / FPS)["flap"] for f in range(frames)]


def source_key(shot: str) -> str:
    """Что решает вид клипа: своя функция и всё, на что она ссылается здесь, в hero_scenes и motion_kit. Правка чужой
    сцены эту не перерисовывает."""
    here, defs = Path(__file__).resolve().parent, {}
    for name, pre in (("day_scenes.py", ""), ("hero_scenes.py", "hero."), ("motion_kit.py", "kit.")):
        src = (here / name).read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            who = [node.name] if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
                [t.id for a in node.targets for t in ast.walk(a) if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else []
            for w in who:
                defs[pre + w] = (ast.get_source_segment(src, node), node, pre)
    tables = {"SHOTS", "HIT", "SCENES", "START", "END", "TONE", "PAL", "FSTOP", "COLORS_OF", "OPENING", "BUILD", "MOVES", "CAMERA"}
    todo, seen = [f.__name__ for f in (BUILD[shot], MOVES[shot], CAMERA[shot])] + ["hero.build", "hero.render", "hero.matte"], set()
    while todo:
        k = todo.pop()
        k = next((x for x in (k, "hero." + k.split(".")[-1], "kit." + k.split(".")[-1]) if x in defs), k)
        if k in seen or k not in defs or k.split(".")[-1] in tables:
            continue
        seen.add(k)
        _, node, pre = defs[k]
        for n in ast.walk(node):
            if isinstance(n, ast.Name):
                todo.append(pre + n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                todo.append(f"{n.value.id}.{n.attr}")
    return "\n".join(defs[k][0] for k in sorted(seen)) + repr((SHOTS[shot][1:], HIT[shot], FSTOP[shot], TONE[shot], PAL[shot]))


def main(argv=None) -> int:
    hero.SHOTS = {**hero.SHOTS, **SHOTS}                             # только в этом процессе: разбор ключей и длина клипа
    return hero.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
