"""Тихая глубокая вода для 3D-сцен: дышит сама, от удара по ней расходятся круги.

Отражает по Френелю, вглубь видно едва: над водой остаётся только то, что стоит на ней. Без преломления — в наших
настройках рендера его лучей нет. Круг описан четвёркой чисел wave: ход, см/с; длина волны; ширина; высота, см; тает за, с.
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


def surface(frames: int, hit: float, wave: tuple, springs: tuple, high: float = 0.0, deep: str = "#7C756B", calm: float = 0.055):
    """Вода на высоте high, см. springs — откуда идут круги: ((x0, x1, y0, y1), late, part): край камня или точка."""
    from render3d.case_look import _G
    g = _G("water")
    n = g.node("ShaderNodeSeparateXYZ")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    g.link(co, n.inputs[0])
    air = g.noise(co, 5.5, 2.0, 0.45)
    air.noise_dimensions = "4D"
    top, far, keys = g.math("MULTIPLY", air.outputs["Fac"], calm), {}, [(air.inputs["W"], lambda t: 0.55 * (t + 10))]
    for box, late, part in springs:
        if box not in far:                                          # до края камня, углы скруглены
            q = [g.math("MAXIMUM", g.math("SUBTRACT", g.math("ABSOLUTE", g.math("SUBTRACT", g.math("DIVIDE", n.outputs[i], kit.CM), (a + b) / 2)), (b - a) / 2 - 1.0))
                 for i, a, b in ((0, *box[:2]), (1, *box[2:]))]
            far[box] = g.math("SUBTRACT", g.math("SQRT", g.math("ADD", g.math("MULTIPLY", q[0], q[0]), g.math("MULTIPLY", q[1], q[1]))), 1.0)
        way, big = g.node("ShaderNodeValue"), g.node("ShaderNodeValue")
        off = g.math("SUBTRACT", far[box], way.outputs[0])
        env = g.math("EXPONENT", g.math("MULTIPLY", g.math("MULTIPLY", off, off), -1.0 / wave[2] ** 2))
        crest = g.math("COSINE", g.math("MULTIPLY", off, 2 * math.pi / wave[1]))
        top = g.math("ADD", top, g.math("MULTIPLY", g.math("MULTIPLY", env, crest), big.outputs[0]))
        keys += [(s.outputs[0], lambda t, i=i, late=late, part=part: circle(t, wave, late, part)[i]) for i, s in enumerate((way, big))]
    for f in range(frames + 2):
        for sock, value in keys:
            sock.default_value = value((f - 1) / FPS - hit)
            sock.keyframe_insert("default_value", frame=f)
    b = g.node("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 1.0, kit.CM
    g.link(top, b.inputs["Height"])
    clear, shine, mix, edge = (g.node("ShaderNodeBsdfTransparent"), g.node("ShaderNodeBsdfAnisotropic"), g.node("ShaderNodeMixShader"),
                               g.node("ShaderNodeFresnel"))
    shine.inputs["Roughness"].default_value, edge.inputs["IOR"].default_value = 0.02, 1.62       # глубокая вода: зеркало плотнее
    for x in (shine, edge):
        g.link(b.outputs["Normal"], x.inputs["Normal"])
    clear.inputs["Color"].default_value = (*kit.rgb(deep), 1)
    under = g.node("ShaderNodeNewGeometry").outputs["Backfacing"]                              # снизу вода не зеркало: солнце доходит до дна
    g.link(g.math("MULTIPLY", edge.outputs[0], g.math("SUBTRACT", 1.0, under)), mix.inputs[0])
    g.link(clear.outputs[0], mix.inputs[1])
    g.link(shine.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], next(x for x in g.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return kit.mesh("water", [(-300, -300, high), (300, -300, high), (300, 300, high), (-300, 300, high)], [(0, 1, 2, 3)], g.m, False)
