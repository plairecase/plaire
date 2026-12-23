"""Тихая вода для 3D-сцен: дышит сама, от удара по ней расходятся круги.

Отражает по Френелю; глубокая — тёмное зеркало, мелкая (bed) — светлое дно, по которому солнце сквозь рябь водит живую
сетку. Без преломления — в наших настройках рендера его лучей нет. Круг описан пятью числами wave: ход, см/с; длина волны;
ширина; высота, см; тает за, с.
"""
from __future__ import annotations

import math

from render3d import motion_kit as kit
from render3d.motion_kit import FPS


def circle(t: float, wave: tuple, late: float = 0.0, part: float = 1.0) -> tuple[float, float]:
    """Круг через t секунд после удара: (путь, см; высота, см). late — пошёл позже, part — доля высоты."""
    u = t - late
    if u <= 0:
        return 1.0, 0.0
    k = min(u / 0.12, 1.0)
    return 1.0 + wave[0] * u, part * wave[3] * k * k * k * (k * (6 * k - 15) + 10) * math.exp(-u / wave[4])


def _rings(g, co, wave: tuple, springs: tuple) -> tuple:
    """Круги в узлах материала: → (сокет высоты, см; что ключевать: [(сокет, значение через t секунд после удара)])."""
    n = g.node("ShaderNodeSeparateXYZ")
    g.link(co, n.inputs[0])
    top, far, keys = None, {}, []
    for box, late, part in springs:
        if box not in far:                                          # до края камня, углы скруглены
            q = [g.math("MAXIMUM", g.math("SUBTRACT", g.math("ABSOLUTE", g.math("SUBTRACT", g.math("DIVIDE", n.outputs[i], kit.CM), (a + b) / 2)), (b - a) / 2 - 1.0))
                 for i, a, b in ((0, *box[:2]), (1, *box[2:]))]
            far[box] = g.math("SUBTRACT", g.math("SQRT", g.math("ADD", g.math("MULTIPLY", q[0], q[0]), g.math("MULTIPLY", q[1], q[1]))), 1.0)
        way, big = g.node("ShaderNodeValue"), g.node("ShaderNodeValue")
        off = g.math("SUBTRACT", far[box], way.outputs[0])
        env = g.math("EXPONENT", g.math("MULTIPLY", g.math("MULTIPLY", off, off), -1.0 / wave[2] ** 2))
        crest = g.math("COSINE", g.math("MULTIPLY", off, 2 * math.pi / wave[1]))
        one = g.math("MULTIPLY", g.math("MULTIPLY", env, crest), big.outputs[0])
        top = one if top is None else g.math("ADD", top, one)
        keys += [(s.outputs[0], lambda t, i=i, late=late, part=part: circle(t, wave, late, part)[i]) for i, s in enumerate((way, big))]
    return top, keys


def _keyed(keys: list, frames: int, hit: float) -> None:
    for f in range(frames + 2):
        for sock, value in keys:
            sock.default_value = value((f - 1) / FPS - hit)
            sock.keyframe_insert("default_value", frame=f)


def _breath(g, co, scale: float, speed: float, detail: float = 2.0):
    """Шум, который медленно меняется сам: → (узел, что ключевать)."""
    air = g.noise(co, scale, detail, 0.45)
    air.noise_dimensions = "4D"
    return air, (air.inputs["W"], lambda t: speed * (t + 10))


def surface(frames: int, hit: float, wave: tuple, springs: tuple, high: float = 0.0, deep: str = "#7C756B", calm: float = 0.055,
            ior: float = 1.62):
    """Вода на высоте high, см. springs — откуда идут круги: ((x0, x1, y0, y1), late, part): край камня или точка.
    deep — чем вода красит дно; ior — сколько зеркала: 1.62 глубокая и тёмная, 1.33 мелкая и прозрачная."""
    from render3d.case_look import _G
    g = _G("water")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    air, key = _breath(g, co, 5.5, 0.55)
    rings, keys = _rings(g, co, wave, springs)
    top = g.math("ADD", g.math("MULTIPLY", air.outputs["Fac"], calm), rings)
    _keyed(keys + [key], frames, hit)
    b = g.node("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 1.0, kit.CM
    g.link(top, b.inputs["Height"])
    clear, shine, mix, edge = (g.node("ShaderNodeBsdfTransparent"), g.node("ShaderNodeBsdfAnisotropic"), g.node("ShaderNodeMixShader"),
                               g.node("ShaderNodeFresnel"))
    shine.inputs["Roughness"].default_value, edge.inputs["IOR"].default_value = 0.02, ior
    for x in (shine, edge):
        g.link(b.outputs["Normal"], x.inputs["Normal"])
    clear.inputs["Color"].default_value = (*kit.rgb(deep), 1)
    under = g.node("ShaderNodeNewGeometry").outputs["Backfacing"]                              # снизу вода не зеркало: солнце доходит до дна
    g.link(g.math("MULTIPLY", edge.outputs[0], g.math("SUBTRACT", 1.0, under)), mix.inputs[0])
    g.link(clear.outputs[0], mix.inputs[1])
    g.link(shine.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], next(x for x in g.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return kit.mesh("water", [(-300, -300, high), (300, -300, high), (300, 300, high), (-300, 300, high)], [(0, 1, 2, 3)], g.m, False)


def bed(frames: int, hit: float, wave: tuple, springs: tuple, low: float, code: str, dim: float = 0.62):
    """Светлое дно мелкой воды на высоте low, см: солнце сквозь рябь рисует на нём живую сетку, под гребнем круга светлее.
    Только под водой, как на самом деле; dim — насколько темнее дно между линиями сетки."""
    from render3d.case_look import _G
    g = _G("bed")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    lines, keys = None, []
    for scale, speed in ((1.5, 0.30), (2.3, 0.42)):                 # две сетки с разным шагом: где обе светлые — яркая линия
        air, key = _breath(g, co, scale, speed, 1.0)
        ridge = g.math("SUBTRACT", 1.0, g.math("ABSOLUTE", g.math("SUBTRACT", g.math("MULTIPLY", air.outputs["Fac"], 2.0), 1.0)))
        ridge = g.math("POWER", ridge, 7.0)
        lines = ridge if lines is None else g.math("ADD", g.math("MULTIPLY", lines, 0.55), g.math("MULTIPLY", ridge, 0.55))
        keys.append(key)
    rings, more = _rings(g, co, wave, springs)
    lit = g.math("ADD", g.math("ADD", dim, g.math("MULTIPLY", lines, 1.0 - dim)), g.math("MULTIPLY", rings, 2.2), clamp=True)
    _keyed(keys + more, frames, hit)
    m = g.node("ShaderNodeMix")
    m.data_type = "RGBA"
    g.link(lit, m.inputs["Factor"])
    m.inputs["A"].default_value, m.inputs["B"].default_value = (0.0, 0.0, 0.0, 1.0), (*kit.rgb(code), 1)
    g.link(m.outputs["Result"], g.b.inputs["Base Color"])
    g.b.inputs["Roughness"].default_value, g.b.inputs["Specular IOR Level"].default_value = 0.9, 0.0
    return kit.mesh("bed", [(-300, -300, low), (300, -300, low), (300, 300, low), (-300, 300, low)], [(0, 1, 2, 3)], g.m, False)
