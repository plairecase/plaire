"""3D-сцены, которые делают в ролике дня середину истории между двумя настоящими планами (planner/story).

У части дублей нет конца: чехол достали и раскрыли, а как его закрывают, не снято. Раньше щелчок брали из другого места,
и выходило «все в кучу» (владелец 22.12). Теперь руки открывают чехол в съёмке, дальше одним куском идёт 3D — внутри два,
закрылся, — а в конце снова съёмка («Мне нужно соединять их вместе с настоящими»).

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

from render3d import hero_scenes as hero, motion_kit as kit
from render3d.hero_scenes import DUNE, SAND, STONE, X, Z, bump, go, knock, soft, turns
from render3d.motion_kit import FPS

SHOTS = {
    "sc_mx_arena": ("вокруг раскрытого чехла поднимается каменный амфитеатр; чехол закрывается, и от щелчка ступени падают", 156, "scene"),
}
HIT = {"sc_mx_arena": 3.10}                                        # секунда щелчка от начала клипа
SCENES = {                                                         # shut — чехол закрывается на этой секунде, до неё раскрыт
    "sc_mx_arena": {"set": "круглый каменный амфитеатр", "light": "низкое солнце слева", "camera": "обходит дугой и подъезжает",
                    "action": "пол поднимается ступенями, чехол закрывается, ступени падают", "accent": 3.10, "shut": 3.10},
}
FSTOP = {"sc_mx_arena": 2.0}
TONE = {"sc_mx_arena": {"cognac": {"hue": 1, "sat": 0.90, "value": 1.25}, "black": {"sat": 1.2, "value": 4.6}}}
PAL = {"sc_mx_arena": {c: {"arena": STONE, "steps": ("#DFD6C9", "#D8CDBD", "#D1C5B4", "#C9BBA9", "#C3B3A2"), "wall": w}
                       for c, w in (("cognac", DUNE), ("black", SAND))}}
SEE = {"sc_mx_arena": {                                             # что видно под строками сценария (agents/scenes)
    "inside": "3D: the same case stands open on a round stone floor, two condoms under the strap, stone steps rise around it like a small theatre",
    "shut": "3D: the case shuts by itself with a click and the steps drop flat; then a studio shot of the closed case"}}
OPENING = {"sc_mx_arena"}                                           # видно нутро чехла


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


BUILD = {"sc_mx_arena": sc_mx_arena}
MOVES = {"sc_mx_arena": arena}
CAMERA = {"sc_mx_arena": arena_camera}
for mine, theirs in ((BUILD, hero.BUILD), (MOVES, hero.MOVES), (CAMERA, hero.CAMERA), (FSTOP, hero.FSTOP), (TONE, hero.TONE), (HIT, hero.HIT)):
    theirs.update(mine)                                              # сборка, камера и рендер — общие с hero_scenes
hero.OPENING |= OPENING


def pocket(shot: str, t: float) -> tuple[float, float]:
    """Где на экране карман чехла (у сгиба, чуть выше середины), доли кадра: туда уходят прочитанные буквы (planner/flight)."""
    from render3d import motion_bake as mb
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
