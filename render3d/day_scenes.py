"""3D-сцены роликов дня: чистая студия — бумажный фон без швов, солнце и только чехол.

Владелец 23.12: «Домики с деревьями тоже хуйня. Сделай просто как студию», «сцены должны быть уникальными для 3д motion»,
«добавь больше солнечного освещения». Декораций нет ни одной; у каждой сцены своё движение и своя причина.

Середина истории (planner/story): руки открыли чехол в съёмке, дальше одним куском 3D — внутри два, закрылся, — а в конце
снова съёмка («Мне нужно соединять их вместе с настоящими»):

    sc_st_spin    волчок: раскрытый чехол крутится на бумаге, вращение держит его раскрытым; замедлился — закрылся
    sc_st_float   парит над бумагой, падает — и створка захлопывается вслед за ударом
    sc_st_sun     стоит, а солнце обходит его: тень ползёт по студии, как стрелка часов, и останавливается со щелчком
    sc_st_rock    качели: лежит на корешке, качается с половинки на половинку и перекачивается в закрытый
    sc_st_lid     раскрыт, как ноутбук: крышка поднимается, проходит вертикаль и падает на магнит
    sc_st_walk    идёт к зрителю с угла на угол, как двигают шкаф; последний шаг захлопывает створку

Упаковки в конце ролика (закрытый чехол, рядом встаёт логотип) — движение из записей физики (motion_bake):

    sc_st_stand   упал на ребро, качается и остаётся стоять        sc_st_toss    подбросили, как монету: лёг логотипом вверх
    sc_st_jump    подпрыгнул с оборотом и завис над своей тенью    sc_st_push    прокатился по бумаге, толкнул второй и замер
    sc_st_pile    чехлы ложатся стопкой, главный — сверху          sc_st_wave    ряд чехлов падает волной

Правила — как в hero_scenes: ни букв, ни цифр, ни летающих упаковок; тела с весом, движение гаснет само и не замирает.
Верх кадра пустой: там плоская надпись монтажа. Щелчок и удары (HIT) монтаж ставит на долю музыки.

python -m render3d.day_scenes --shot sc_st_spin --color cognac --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import functools
import hashlib
import math

import numpy as np

from render3d import hero_scenes as hero, motion_bake as mb, motion_kit as kit
from render3d.hero_scenes import MID, SPINE, X, Y, Z, bump, go, knock, soft, turns
from render3d.motion_kit import CM, FPS
from render3d.scene_key import used

LONG, SHORT, CLICK = 156, 75, 3.10                                 # кадров в середине и в упаковке; секунда щелчка в середине
SHOTS = {
    "sc_st_spin": ("раскрытый чехол крутится на бумаге, как волчок, замедляется и закрывается", LONG, "scene"),
    "sc_st_float": ("раскрытый чехол парит над бумагой, падает, и створка захлопывается", LONG, "scene"),
    "sc_st_sun": ("раскрытый чехол стоит, солнце обходит его, тень доходит до места — и он закрывается", LONG, "scene"),
    "sc_st_rock": ("чехол лежит на корешке, качается с половинки на половинку и закрывается", LONG, "scene"),
    "sc_st_lid": ("чехол раскрыт, как ноутбук; крышка поднимается и падает на магнит", LONG, "scene"),
    "sc_st_walk": ("раскрытый чехол шагает к зрителю с угла на угол, от последнего шага закрывается", LONG, "scene"),
    "sc_st_stand": ("чехол падает на ребро, качается и остаётся стоять (физика)", SHORT, "scene"),
    "sc_st_toss": ("чехол подбросили, как монету: два оборота, лёг логотипом вверх (физика)", SHORT, "scene"),
    "sc_st_jump": ("чехол подпрыгивает с оборотом и зависает над своей тенью", SHORT, "scene"),
    "sc_st_push": ("чехол скользит по бумаге, толкает второй и замирает (физика)", SHORT, "scene"),
    "sc_st_pile": ("чехлы ложатся стопкой, последним — главный, логотипом к зрителю (физика)", SHORT, "scene"),
    "sc_st_wave": ("ряд чехлов падает волной от зрителя (физика)", SHORT, "scene"),
}
OPENING = {"sc_st_spin", "sc_st_float", "sc_st_sun", "sc_st_rock", "sc_st_lid", "sc_st_walk"}      # раскрыт → закрылся: середина истории
HIT = {**dict.fromkeys(OPENING, CLICK), "sc_st_stand": 0.66, "sc_st_toss": 0.94, "sc_st_jump": 0.60, "sc_st_push": 0.62,
       "sc_st_pile": 1.28, "sc_st_wave": 1.29}                      # секунда главного удара от начала клипа
_ROOM = {"set": "чистая студия, бумажный фон"}
SCENES = {                                                         # shut — чехол закрывается на этой секунде, до неё раскрыт
    s: {**_ROOM, "light": light, "camera": cam, "action": act, "accent": HIT[s], **({"shut": HIT[s]} if s in OPENING else {"end_at": end})}
    for s, light, cam, act, end in (
        ("sc_st_spin", "солнце слева, длинная тень", "сверху, подъезжает", "крутится, замедляется, закрывается", 0),
        ("sc_st_float", "солнце слева сверху", "сбоку, поднимается над чехлом", "парит, падает, захлопывается", 0),
        ("sc_st_sun", "солнце идёт слева направо", "сверху, обходит дугой, опускается", "тень ползёт, чехол закрывается", 0),
        ("sc_st_rock", "солнце слева", "сверху в 3/4", "качается, закрывается", 0),
        ("sc_st_lid", "солнце слева", "низкая, поднимается", "крышка поднимается и падает", 0),
        ("sc_st_walk", "низкое солнце слева", "чуть сверху, навстречу", "шагает с угла на угол, закрывается", 0),
        ("sc_st_stand", "солнце слева", "прямо, медленный наезд", "падает на ребро и встаёт", 0.80),
        ("sc_st_toss", "солнце слева", "сверху в 3/4, наезд", "взлетает, два оборота, лёг", 0.80),
        ("sc_st_jump", "солнце слева", "прямо, медленно обходит", "подпрыгивает и зависает", 0.80),
        ("sc_st_push", "солнце слева", "сверху в 3/4, плывёт", "скользит, толкает второй", 0.80),
        ("sc_st_pile", "солнце слева", "сверху в 3/4, наезд", "ложатся стопкой", 0.82),
        ("sc_st_wave", "солнце слева", "низкая, едет за волной", "падают волной", 0.66))}
FSTOP = {**dict.fromkeys(SHOTS, 2.8), "sc_st_wave": 2.0}
# кожа — как в студийных дублях владельца (закрытый чехол, Lab: IMG_1438 — L 31/40/48, a 22, b 31; IMG_1384 — L 1/9/21). Чёрная — чёрная:
# серой её делает только блик (gloss), а не краска
TONE = dict.fromkeys(SHOTS, {"cognac": {"hue": 1, "sat": 0.97, "value": 1.22, "shine": 0.5}, "black": {"sat": 0.3, "value": 1.0, "shine": 0.6}})
# grain — высота бугорков зерна, мм, dark — насколько темнее складки между ними; leather и lining — отражение кожи снаружи и внутри;
# soft — глубина пологих волн подклада, мм; thread — нить; tone, strap и foil — множители цвета подклада, ремешка (золотисто-коричневый, IMG_1440) и фольги (лимонная)
SKIN = {"cognac": {"grain": 0.125, "dark": 0.35, "soft": 1.3, "leather": 0.22, "lining": 0.12, "tone": (0.80, 0.86, 0.84), "thread": (0.050, 0.013, 0.008),
                   "strap": (0.65, 0.56, 0.28), "foil": (1.04, 1.24, 1.12)},
        "black": {"grain": 0.10, "dark": 0.35, "soft": 0.9, "leather": 0.30, "lining": 0.11, "thread": (0.006, 0.006, 0.007), "foil": (1.04, 1.24, 1.12)}}
GLOW = {"cognac": (5.5, (1.0, 0.84, 0.64)), "black": (5.5, (0.96, 0.98, 1.0))}      # софтбокс: сила и цвет
WHITE, SAND, STONE = "#ECE6DE", "#E4DACD", "#E1DDD5"               # бумага: как в настоящей студии владельца, песочнее, серее
PAL = {s: {"cognac": a, "black": b} for s, a, b in (
    ("sc_st_spin", WHITE, SAND), ("sc_st_float", SAND, STONE), ("sc_st_sun", WHITE, WHITE), ("sc_st_rock", STONE, SAND),
    ("sc_st_lid", WHITE, STONE), ("sc_st_walk", SAND, WHITE), ("sc_st_stand", WHITE, SAND), ("sc_st_toss", STONE, WHITE),
    ("sc_st_jump", SAND, WHITE), ("sc_st_push", WHITE, SAND), ("sc_st_pile", SAND, STONE), ("sc_st_wave", WHITE, WHITE))}
# солнце: азимут от +X против часовой (−90 — от камеры) и высота, °; reach — радиус светлого круга, см: дальше свет мягко гаснет
# Солнце сбоку и невысоко: рельеф кожи, строчка и тиснение читаются, тень длинная (проба 24.12: свет в лоб — чехол плоский)
LIGHT = {"sc_st_spin": {"sun": (-156.0, 28.0), "reach": 58.0, "power": 1.15}, "sc_st_float": {"sun": (-148.0, 40.0), "reach": 80.0, "power": 1.08},
         "sc_st_sun": {"aim": (0.0, 1.0, 3.0), "reach": 84.0, "gloss": (20.0, None, 1.0)}, "sc_st_rock": {"sun": (-150.0, 28.0), "reach": 78.0, "power": 1.2},
         "sc_st_lid": {"sun": (-162.0, 30.0), "aim": (0.0, 12.0, 2.0), "reach": 86.0, "power": 1.15},
         "sc_st_walk": {"sun": (-166.0, 28.0), "reach": 90.0, "power": 1.25},
         "sc_st_stand": {"sun": (-164.0, 29.0), "aim": (0.0, 12.0, 4.0), "reach": 84.0, "power": 1.2},
         "sc_st_toss": {"sun": (-150.0, 30.0), "reach": 74.0, "power": 1.2},
         "sc_st_jump": {"sun": (-142.0, 55.0), "aim": (0.0, 12.0, 4.0), "reach": 90.0, "power": 1.0},
         "sc_st_push": {"sun": (-154.0, 28.0), "reach": 70.0, "power": 1.2}, "sc_st_pile": {"sun": (-154.0, 29.0), "reach": 74.0, "power": 1.2},
         "sc_st_wave": {"sun": (-160.0, 29.0), "aim": (2.0, 14.0, 4.0), "reach": 96.0, "power": 1.15, "gloss": (6.0, -26.0, 0.5)}}
SEE = {                                                             # что видно под строками сценария (agents/scenes)
    "sc_st_spin": {"inside": "3D, plain sunny studio, seen from above: the same case spins wide open on white paper like a spinning top, two condoms under the strap",
                   "shut": "3D: the spin slows down and the case shuts by itself with a click; then a studio shot of the closed case"},
    "sc_st_float": {"inside": "3D, plain sunny studio: the same case hangs open in the air above its own shadow, two condoms under the strap",
                    "shut": "3D: it drops onto the paper and snaps shut with a click; then a studio shot of the closed case"},
    "sc_st_sun": {"inside": "3D, plain sunny studio: the same case stands open while the sun moves round it and its shadow turns like a clock hand, two condoms under the strap",
                  "shut": "3D: the shadow stops and the case shuts with a click; then a studio shot of the closed case"},
    "sc_st_rock": {"inside": "3D, plain sunny studio: the same case lies open on its spine and rocks from half to half like a seesaw, two condoms under the strap",
                   "shut": "3D: it rocks over and shuts with a click; then a studio shot of the closed case"},
    "sc_st_lid": {"inside": "3D, plain sunny studio: the same case lies open like a tiny laptop, two condoms under the strap",
                  "shut": "3D: the lid rises, tips over and drops shut with a click; then a studio shot of the closed case"},
    "sc_st_walk": {"inside": "3D, plain sunny studio: the same case stands open and walks towards the viewer corner by corner, two condoms under the strap",
                   "shut": "3D: with the last step it shuts with a click; then a studio shot of the closed case"}}
SHOWN = {                                                           # то же для режиссёра готового ролика (planner/story: act_note)
    "sc_st_spin": "seen from above in a plain sunny studio, it spins wide open on the paper like a top, slows down and shuts by itself with a click",
    "sc_st_float": "in a plain sunny studio it hangs open in the air above its own shadow, drops onto the paper and snaps shut with a click",
    "sc_st_sun": "in a plain studio it stands open while the sun travels round it and its shadow turns like a clock hand; the shadow stops "
                 "and it shuts by itself with a click",
    "sc_st_rock": "in a plain sunny studio it lies open on its spine, rocks from half to half like a seesaw, tips over and shuts with a click",
    "sc_st_lid": "in a plain sunny studio it lies open like a tiny laptop, the lid rises, tips over and drops shut with a click",
    "sc_st_walk": "in a plain sunny studio it walks towards the viewer corner by corner, standing open, and shuts with a click on the last step"}


def kind(shot: str) -> str:
    return SHOTS[shot][2]


# ------------------------------------------------------------------ студия: бумага без швов и солнце
SUNRAY, COOL = (1.0, 0.95, 0.885), (0.76, 0.84, 0.96)              # солнце тёплое, тень от него — прохладная
FAR, ROLL, BACK = 230.0, 26.0, 46.0                                # лампа-солнце, см; радиус изгиба бумаги; где она уходит вверх


def paper(code: str):
    """Плотная матовая бумага: чуть живая по тону и на ощупь."""
    g = kit._g("paper")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    kit._paint(g, g.tint(kit.rgb(code), g.ramp(g.noise(co, 0.35, 2.0).outputs["Fac"], 0.3, 0.7, 0.985, 1.012)), code)
    g.b.inputs["Roughness"].default_value, g.b.inputs["Specular IOR Level"].default_value = 0.9, 0.12
    grain = g.node("ShaderNodeBump")
    grain.inputs["Strength"].default_value, grain.inputs["Distance"].default_value = 0.12, 0.03 * CM
    g.link(g.noise(co, 55.0, 4.0, 0.65).outputs["Fac"], grain.inputs["Height"])
    g.link(grain.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


def shine(ob, aim, az: float, el: float) -> None:
    """Поставить лампу-солнце: светит в aim (см) с азимута az и высоты el."""
    from mathutils import Vector
    way = np.array(kit.direction(az, el), float)
    ob.location = [(aim[k] + way[k] * FAR) * CM for k in range(3)]
    ob.rotation_quaternion = Vector(way).to_track_quat("Z", "Y")


def studio(shot: str, color: str, sun: tuple | None = None, power: float = 5.5):
    """Бумага, солнце с чёткой прохладной тенью и мягкий отблеск окна. → (лампа, куда светит)."""
    import bpy
    code, light = PAL[shot][color], LIGHT[shot]
    aim = light.get("aim", (0.0, 4.0, 2.0))
    kit.sky(code, code, COOL, 0.32, 24.0)
    d = bpy.data.lights.new("lamp", "SPOT")
    d.energy, d.color = power * light.get("power", 1.0) * 4 * math.pi * (FAR * CM) ** 2, SUNRAY
    d.spot_size, d.spot_blend = 2 * math.atan(light["reach"] / FAR), 1.0
    d.shadow_soft_size = FAR * CM * math.tan(math.radians(0.75))
    ob = bpy.data.objects.new("lamp", d)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_mode = "QUATERNION"
    shine(ob, aim, *(sun or light["sun"]))
    kit.card((-40, -34, 70), (0, 4, 0), (70, 70), 24.0, (1.0, 0.98, 0.95))
    a = np.linspace(0, np.pi / 2, 24)[1:]
    line = [(-260.0, 0.0), (BACK - ROLL, 0.0), *((BACK - ROLL + ROLL * math.sin(u), ROLL - ROLL * math.cos(u)) for u in a), (BACK, 220.0)]
    kit.mesh("paper", [(x, y, z) for y, z in line for x in (-260.0, 260.0)],
             [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(line) - 1)], paper(code), True)
    gloss(shot, color)
    return ob, aim


def gloss(shot: str, color: str) -> None:
    """Софтбокс, который виден только в отражениях: ни на бумаге, ни в тенях его нет. Стоит там, куда закрытый чехол в конце сцены
    отражает камеру, чуть в стороне: блик ложится на дальний край и гаснет к ближнему, а пока чехол движется — бежит по коже."""
    c = min(HIT[shot] + 1.2, SHOTS[shot][1] / FPS)
    m = MOVES[shot](c)
    at, n = np.asarray(m["at"], float), mb.spin(m["q"], np.array([0.0, -1.0, 0.0]))
    v = np.asarray(CAMERA[shot](c)[0], float) - at
    v /= np.linalg.norm(v)
    r = 2 * float(n @ v) * n - v
    az, el = math.degrees(math.atan2(r[1], r[0])), math.degrees(math.asin(r[2]))
    side, up, k = LIGHT[shot].get("gloss", (6.0, -14.0, 1.0) if el > 34 else (-20.0, None, 1.0))
    el = el + up if el > 34 else 24.0                                     # стоит — в коже отражается пол, лампа поднята над ним
    glow, tint = GLOW[color]
    lamp = kit.card(tuple(at + 36 * kit.direction(az + side, el)), tuple(at), (15.6, 15.6), k * glow * math.pi * (15.6 * CM) ** 2, tint)
    lamp.visible_diffuse = False


def pebbles(nt, grain: float, dark: float) -> None:
    """Зерно настоящего чехла (IMG_1438 в тройном увеличении): плотные округлые бугорки ~0.7 мм, между ними тёмные складки. Раньше
    высоту задавали границы ячеек — прямые рёбра бликовали белыми чёрточками, и кожа была похожа на мятую фольгу."""
    big, small = sorted((n for n in nt.nodes if n.type == "TEX_VORONOI"), key=lambda n: n.inputs["Scale"].default_value)
    big.feature, big.voronoi_dimensions = "SMOOTH_F1", "2D"
    big.inputs["Scale"].default_value, big.inputs["Smoothness"].default_value = 1.42, 0.3
    top, low = (n.outputs["Distance"].links[0].to_node for n in (big, small))
    for name, v in (("From Min", 0.0), ("From Max", 0.65), ("To Min", 1.0), ("To Max", 0.0)):            # центр ячейки — вершина
        top.inputs[name].default_value = v
    pore = next(n for n in nt.nodes if n.type == "TEX_NOISE" and n.inputs["Scale"].default_value > 5)
    for of, part, to in ((top, 1.0, grain), (low, 1.0, 0.0), (pore, 1.0, 0.006)):
        for link in of.outputs[0].links:
            n = link.to_node
            if n.type == "MATH" and n.operation == "MULTIPLY" and 0 < n.inputs[1].default_value < 0.1:
                n.inputs[1].default_value = to * part
            elif of is top and n.operation == "MULTIPLY" and n.inputs[1].default_value > 0.1:           # складки: цвет темнее
                n.inputs[1].default_value = dark
                n.outputs[0].links[0].to_node.inputs[0].default_value = 1.0 - 0.75 * dark


def skin(ob, color: str, **own):
    """Кожа для камеры вплотную, как в студийных дублях владельца: зерно — pebbles, блик собраннее, подклад мягкий (пологие волны, как у
    раскрытого IMG_1440), нить тёмная, торец без лака, кнопки светлые; остальное — по SKIN, own — поправки сцены к нему."""
    k = {**SKIN[color], **own}
    for m in ob.data.materials:
        part, nt = m.name.split("_")[0], m.node_tree
        b, mul, add = nt.nodes["Principled BSDF"], k.get("tone" if part == "lining" else part), (0.0, 0.0, 0.0)
        if part in ("leather", "lining"):
            pebbles(nt, k["grain"], k["dark"])
            b.inputs["Specular IOR Level"].default_value = k[part]
        if part == "lining":
            bump, wave, soft = next(n for n in nt.nodes if n.type == "BUMP"), nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
            wave.inputs["Scale"].default_value, wave.inputs["Detail"].default_value = 0.045, 1.0
            soft.inputs["Strength"].default_value, soft.inputs["Distance"].default_value = 1.0, k["soft"] * bump.inputs["Distance"].default_value
            nt.links.new(next(n for n in nt.nodes if n.type == "ATTRIBUTE").outputs["Vector"], wave.inputs["Vector"])
            nt.links.new(wave.outputs[0], soft.inputs["Height"])
            nt.links.new(soft.outputs["Normal"], bump.inputs["Normal"])
        elif part == "thread":
            b.inputs["Base Color"].default_value = (*mul, 1)
            b.inputs["Roughness"].default_value, b.inputs["Specular IOR Level"].default_value, b.inputs["Sheen Weight"].default_value = 0.85, 0.15, 0.0
            mul = None
        elif part == "edge":
            b.inputs["Roughness"].default_value, b.inputs["Coat Weight"].default_value, b.inputs["Specular IOR Level"].default_value = 0.55, 0.0, 0.25
        elif part == "nickel":                                            # была тёмной «пластинкой» с бороздками
            next(n for n in nt.nodes if n.type == "BUMP").inputs["Strength"].default_value, b.inputs["Roughness"].default_value = 0.25, 0.34
            mul, add = (0.55, 0.55, 0.55), (0.30, 0.285, 0.255)
        if mul and part != "leather":
            step, to = nt.nodes.new("ShaderNodeVectorMath"), b.inputs["Base Color"]
            step.operation, step.inputs[1].default_value, step.inputs[2].default_value = "MULTIPLY_ADD", mul, add
            nt.links.new(to.links[0].from_socket, step.inputs[0])
            nt.links.new(step.outputs[0], to)
    return ob


def orbit(aim, d: float, az: float, el: float) -> tuple:
    """Камера на расстоянии d от точки aim: азимут (−90 — спереди) и высота, °."""
    aim = np.asarray(aim, float)
    return aim + d * np.array(kit.direction(az, el)), aim


# ------------------------------------------------------------------ чехол: общее
LIE = 0.55                                                         # середина лежащего чехла над бумагой, см


def snap(t: float) -> float:
    """Створка ударилась о магнит: отскок на пару градусов."""
    return 2.4 * math.sin(math.pi * t / 0.11) * (1 - t / 0.11) if 0 <= t < 0.11 else 0.0


def shutting(t: float, wide: float, take: float, slow: float = 0.30, a: float = 2.2, b: float = 4.6) -> float:
    """Угол створки, t — секунды от щелчка: поднимается не спеша, за вертикалью падает, чуть отскакивает от магнита."""
    if t >= 0:
        return snap(t)
    u = max(0.0, 1 + t / take)
    return wide * (1 - slow * u ** a - (1 - slow) * u ** b)


# ------------------------------------------------------------------ волчок
def spin_yaw(c: float) -> float:
    """Поворот на бумаге, °: раскручен, трение тормозит, к щелчку почти встал и чуть докатывается."""
    t, slow = c - CLICK, 1.35
    return -15.0 - 260.0 * (math.exp(-c / slow) - math.exp(-CLICK / slow)) + (3.0 * (1 - go(t, 0.25)) + 5.0 * knock(t, 0.22, 1.5) if t > 0 else 0.0)


def spinning(c: float) -> dict:
    t = c - CLICK
    k = soft((t + 0.70) / 0.90)                                      # крутится вокруг корешка, закрытый — вокруг своей середины
    return {"at": np.array([0.0, 0.0, LIE + 0.10 * knock(t, 0.10, 3.2)]), "q": turns((Z, spin_yaw(c)), (X, -90.0)),
            "pivot": MID + (SPINE - MID) * (1 - k), "flap": shutting(t, 172.0, 0.78)}


def spin_camera(c: float) -> tuple:
    t = c - CLICK
    k = soft((t + 0.74) / 1.35)                                      # раскрытый — во весь кадр; закрывается — камера подходит за ним
    return orbit([0.0, 2.6 - 1.3 * k, 0.8], 58.5 - 19.0 * k - 0.9 * c + 0.3 * knock(t, 0.14, 2.6), -90.0, 79.0)


def sc_st_spin(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_spin", color)
    return skin(hero._act("sc_st_spin", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ парит и падает
LANDS, FALLS = -0.13, 0.17                                         # лёг на бумагу за столько до щелчка; падает, с


def floating(c: float) -> dict:
    t = c - CLICK
    u, after = min(max((t - LANDS + FALLS) / FALLS, 0.0), 1.0), t - LANDS
    high = (7.4 + 0.7 * math.sin(1.6 * c + 0.5)) * (1 - u * u)
    hop = 0.42 * abs(math.sin(after * 17.0)) * math.exp(-after / 0.07) if after > 0 else 0.0
    flat = soft((after + 0.55) / 0.55)
    yaw = -30.0 + 17.0 * min(c, CLICK) - 2.6 * min(c, CLICK) ** 2 + (2.7 * (1 - go(t, 0.3)) if t > 0 else 0.0)
    air = turns((Z, yaw), (Y, -9.0 + 7.0 * math.sin(1.3 * c + 0.4)), (X, -42.0 + 7.0 * math.sin(1.7 * c)))
    q = hero.slerp(air, turns((Z, yaw + 2.0 * knock(t, 0.2, 1.6)), (X, -90.0)), flat)
    flap = shutting(t, 150.0 + 8.0 * math.sin(2.3 * c + 0.6), 0.62, 0.42, 1.8, 5.0)
    return {"at": np.array([0.0, 0.8, LIE + high + hop + 3.4 * (1 - flat)]), "q": q,
            "pivot": MID + (SPINE - MID) * 0.75 * soft(-(t + 0.05) / 0.8), "flap": flap}


def float_camera(c: float) -> tuple:
    t = c - CLICK
    k, low = soft((t + 0.75) / 1.15), soft((t + 0.35) / 0.80)
    return orbit([-0.4 * (1 - low), 1.6 + 0.2 * low, 10.2 - 8.6 * low], 60.0 - 23.5 * k - 0.9 * c + 0.7 * knock(t, 0.14, 2.6), -101.0 + 2.5 * c, 25.0 + 22.0 * low)


def sc_st_float(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_float", color)
    return skin(hero._act("sc_st_float", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ солнце обходит чехол
def day_sun(c: float) -> tuple:
    """Где солнце: (азимут, высота). Идёт ровно, замедляется и встаёт со щелчком."""
    u = min(max((c - 0.05) / (CLICK - 0.05), 0.0), 1.0)
    p = 0.5 * u * u * (3 - 2 * u) + 0.5 * u + (0.012 * knock(c - CLICK, 0.16, 2.6) if c > CLICK else 0.0)
    return -182.0 + 156.0 * p, 29.0 + 18.0 * math.sin(math.pi * min(p, 1.0) * 0.86)


def standing(c: float) -> dict:
    """Стоит на ребре; створка закрывается сама, щелчок чуть бросает чехол следом."""
    t = c - CLICK
    yaw = -16.0 + 20.0 * soft((t + 0.30) / 0.62) - 5.0 * bump(t + 0.86, 0.62) * soft(-t / 0.3) + 7.0 * knock(t, 0.20, 1.7) + 1.4 * math.sin(1.1 * t)
    return {"at": np.array([0.0, 0.25 * (1 - go(t, 0.09)), 4.0]), "q": turns((Z, yaw), (X, 3.0 * knock(t, 0.16, 2.0))), "pivot": MID,
            "flap": shutting(t, 146.0, 0.86, 0.34) + (2.0 * math.sin(2.1 * t) * soft(-t / 0.86) if t < 0 else 0.0)}


def sun_camera(c: float) -> tuple:
    t = c - CLICK
    k = soft((t + 0.80) / 1.25)
    return orbit([-2.8 * (1 - k), 2.6 - 2.0 * k, 5.4 - 0.6 * k], 55.0 - 18.0 * k - 0.9 * c + 0.6 * knock(t, 0.14, 2.6), -98.0 + 2.7 * c, 38.0 - 0.8 * c - 13.0 * k)


def sc_st_sun(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    ob, aim = studio("sc_st_sun", color, day_sun(0.0))
    power = ob.data.energy
    for f in range(frames + 2):
        az, el = day_sun((f - 1) / FPS)
        w = min(max((el - 28.0) / 14.0, 0.0), 1.0)                   # низкое — золотистое, к полудню белее; бумага светлая всё время
        shine(ob, aim, az, el)
        ob.data.color, ob.data.energy = (1.0, 0.88 + 0.065 * w, 0.74 + 0.13 * w), power * (1.45 - 0.45 * w)
        for ch in ("rotation_quaternion", "location"):
            ob.keyframe_insert(ch, frame=f)
        for ch in ("color", "energy"):
            ob.data.keyframe_insert(ch, frame=f)
    return skin(hero._act("sc_st_sun", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ качели
SWAY, OVER = 16.0, 0.86                                            # качается на столько, ° (раскрыт на 180 − 2·16); за сколько закрывается, с
BEAT = 1.16                                                        # полный период качания, с


def rocking(c: float) -> dict:
    t = c - CLICK
    phi = SWAY if t >= -OVER else SWAY * math.cos(2 * math.pi * (t + OVER) / BEAT) * (0.72 + 0.28 * min(1.0, max(c, 0.0) / 1.2))
    q = turns((Z, 9.0 + 1.5 * math.sin(1.1 * t) + 5.0 * knock(t, 0.2, 1.5)), (Y, phi - SWAY), (X, -90.0))
    return {"at": np.array([-3.4 + 0.11 * phi, 0.4, LIE]), "q": q, "pivot": SPINE, "flap": shutting(t, 180.0 - 2 * SWAY, OVER, 0.26, 1.7, 4.0)}


def rock_camera(c: float) -> tuple:
    t = c - CLICK
    k = soft((t + 0.36) / 1.20)                                      # створка прошла верх — теперь можно ближе: над ней надпись
    return orbit([-2.6 + 4.2 * k, 3.6 - 2.0 * k, 1.6], 59.0 - 19.5 * k - 0.9 * c + 0.6 * knock(t, 0.14, 2.6), -95.0 + 1.7 * c, 44.0 + 1.35 * c)


def sc_st_rock(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_rock", color)
    return skin(hero._act("sc_st_rock", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ крышка, как у ноутбука
def lid(c: float) -> dict:
    """Кожа сама поднимает крышку, та проходит вертикаль и падает на магнит; чехол от удара сдвигается."""
    t = c - CLICK
    u = max(0.0, 1 + t / 0.60)
    a = (132.0 - 34.0 * soft((t + 2.9) / 2.25) + 1.2 * math.sin(3.1 * t)) * (1 - 0.30 * u ** 2.4 - 0.70 * u ** 4.4) if t < 0 else snap(t)
    yaw = -17.0 + 13.0 * soft((c - 0.2) / 3.0) + 4.0 * knock(t, 0.2, 1.6)
    q = mb.mul(turns((Z, yaw), (X, 1.6 * knock(t, 0.12, 2.6))), hero.quat(np.array([[0.0, 0, 1.0], [-1.0, 0, 0], [0, -1.0, 0]])))
    return {"at": np.array([0.0, -1.2 - 0.35 * (1 - go(t, 0.10)), LIE + 0.10 * knock(t, 0.1, 3.2)]), "q": q, "pivot": MID, "flap": a}


def lid_camera(c: float) -> tuple:
    t = c - CLICK
    k = soft((t + 0.55) / 1.05)
    return orbit([0.0, 1.8 - 1.0 * k, 4.0 - 2.6 * k], 50.0 - 9.0 * k - 0.9 * c + 0.6 * knock(t, 0.14, 2.6), -100.0 + 3.1 * c, 27.0 + 24.0 * k)


def sc_st_lid(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_lid", color)
    return skin(hero._act("sc_st_lid", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ шаги
STEPS, STEP, REST, SWING = 4, 0.40, 0.14, 27.0                     # шагов; шаг и пауза, с; поворот за шаг, °
LEGS, FIRST, LIFT = 118.0, 0.30, 3.6                               # раскрыт на, °; когда первый шаг, с; как поднимает ногу, °


def stride(c: float) -> tuple:
    """Где чехол на секунду c, если первый шаг — от начала координат: поворот (°), место (см), ось и угол наклона, опора."""
    a = math.radians(LEGS)
    feet = np.array([3.8, 0.0]), np.array([-3.8 + 7.6 * math.cos(a), -7.6 * math.sin(a)])
    yaw, at, tilt = -90.0 + LEGS / 2 - SWING / 2, np.zeros(2), None
    on = lambda d: np.array([[math.cos(math.radians(d)), -math.sin(math.radians(d))], [math.sin(math.radians(d)), math.cos(math.radians(d))]])   # noqa: E731
    for i in range(STEPS):
        u = min(max((c - FIRST - i * (STEP + REST)) / STEP, 0.0), 1.0)
        if u <= 0:
            break
        stay, side = feet[i % 2], (1, -1)[i % 2]
        P, d = at + on(yaw) @ stay, side * SWING * u * u * (3 - 2 * u)
        at, yaw = P + on(d) @ (at - P), yaw + d
        if u < 1:
            leg = at + on(yaw) @ feet[1 - i % 2] - P
            tilt = (leg / np.linalg.norm(leg), LIFT * math.sin(math.pi * u) ** 0.9, P)
    return yaw, at, tilt


def walking(c: float) -> dict:
    t, (end_yaw, end, _), (yaw, at, tilt) = c - CLICK, stride(9.0), stride(c)
    q = turns((Z, yaw + (3.0 - end_yaw) * soft((t + 0.45) / 0.75) + 7.0 * knock(t, 0.2, 1.7)))
    P = np.array([*(at - end), 4.0])
    if tilt:                                                         # нога в воздухе: чехол наклонён через ту, на которой стоит
        (x, y), a, on = tilt
        foot, over = np.array([*(on - end), 0.0]), mb.axis((-y, x, 0.0), -a)
        q, P = mb.mul(over, q), foot + mb.spin(over, P - foot)
    return {"at": P, "q": q, "pivot": MID, "flap": shutting(t, LEGS, 0.72, 0.30, 1.8, 4.0)}


def walk_camera(c: float) -> tuple:
    t = c - CLICK
    k = soft((t + 0.70) / 1.15)
    return orbit([-2.2 * (1 - k), 1.6 - 1.0 * k, 5.8 - 0.8 * k], 54.0 - 15.5 * k - 0.9 * c + 0.6 * knock(t, 0.14, 2.6), -94.0 + 1.9 * c, 25.0 - 0.6 * c)


def sc_st_walk(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_walk", color)
    return skin(hero._act("sc_st_walk", color, frames, detail, nodes), color)


# ------------------------------------------------------------------ упаковки: записи физики в той же студии
TAPES = {"sc_st_stand": ("sc_mo_land", 0), "sc_st_toss": ("sc_st_toss", 0), "sc_st_push": ("sc_mo_slide", 0), "sc_st_pile": ("sc_mo_stack", -1),
         "sc_st_wave": ("sc_sea_domino", 0)}                        # запись и кто в ней главный
ALONE = {"sc_st_stand", "sc_st_toss"}                              # в кадре только он


@functools.lru_cache(8)
def tape(name: str) -> dict:
    z = np.load(mb.MOTION / f"{name}.npz", allow_pickle=False)
    return {k: z[k] for k in z.files}


def recorded(shot: str, c: float, who: int | None = None) -> dict:
    """Чехол из записи (кадры 0…N+1) на секунду клипа c: место середины, см, и поворот."""
    name, main = TAPES[shot]
    mv = tape(name)
    f, k = min(max(round(c * FPS) + 1, 0), len(mv["pos"]) - 1), main if who is None else who
    q = mv["quat"][f, k].astype(float)
    return {"at": mv["pos"][f, k] + mb.spin(q, MID) + (0, 0, 0.02), "q": q, "pivot": MID, "flap": 0.0}


def crew(shot: str, color: str, frames: int, detail: float) -> None:
    """Остальные чехлы записи — того же цвета: ролик рассказывает про один."""
    import bpy
    name, main = TAPES[shot]
    n = tape(name)["pos"].shape[1]
    base = skin(hero.rig(color, [0.0], TONE[shot][color], False, detail), color)
    base.hide_render = True
    for k in set(range(n)) - {main % n}:
        ob, prev = bpy.data.objects.new(f"case{k}", base.data), None
        bpy.context.scene.collection.objects.link(ob)
        for f in range(frames + 2):
            m = recorded(shot, (f - 1) / FPS, k)
            prev = hero.key(ob, f, m["at"] - mb.spin(m["q"], MID), m["q"], prev)


def played(shot: str, color: str, frames: int, detail: float, nodes: int):
    studio(shot, color)
    if shot not in ALONE:
        crew(shot, color, frames, detail)
    return skin(hero._act(shot, color, frames, detail, nodes), color)


def glide(c: float, d0: float, d1: float, aim0, aim1, az: tuple, el: tuple) -> tuple:
    """Ровный медленный проезд за весь клип упаковки: главное движение — у чехла."""
    u = c / (SHORT / FPS)
    mix = lambda a, b: np.asarray(a, float) * (1 - u) + np.asarray(b, float) * u                                   # noqa: E731
    return orbit(mix(aim0, aim1), float(mix(d0, d1)), float(mix(*az)), float(mix(*el)))


def stand_case(c: float) -> dict:
    return recorded("sc_st_stand", c)


def stand_camera(c: float) -> tuple:
    return glide(c, 44.0, 33.5, (1.3, 0.0, 6.2), (0.0, 0.0, 5.3), (-86.0, -91.0), (15.0, 13.0))


def sc_st_stand(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    return played("sc_st_stand", color, frames, detail, nodes)


def toss_case(c: float) -> dict:
    return recorded("sc_st_toss", c)


def toss_camera(c: float) -> tuple:
    return glide(c, 49.0, 38.5, (0.0, 2.6, 3.0), (0.0, 1.8, 1.0), (-94.0, -88.0), (42.0, 52.0))


def sc_st_toss(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    return played("sc_st_toss", color, frames, detail, nodes)


def jump_case(c: float) -> dict:
    """Стоял на бумаге, подпрыгнул: скорость гаснет сама, как у брошенного вверх, — и завис, чуть покачиваясь."""
    t = max(c - 0.10, 0.0)
    up, turn, live = go(t, 0.24), go(t, 0.36), 1 - go(t, 0.5)
    sway = go(t, 0.70) * math.cos(2 * math.pi * 0.95 * t) * live
    at = [0.0, 0.0, 4.0 + 7.6 * (1 - up) + 0.24 * math.sin(2 * math.pi * 0.42 * (t - 0.9)) * live]
    return {"at": np.array(at), "q": turns((X, -6.0 * live - 7.0 * sway), (Y, -5.0 * live - 8.0 * sway), (Z, -14.0 - 360.0 * turn + 5.0 * t * live)),
            "pivot": MID, "flap": 0.0}


def jump_camera(c: float) -> tuple:
    return glide(c, 44.0, 34.5, (0.0, 0.0, 10.2), (0.0, 0.0, 12.4), (-96.0, -86.0), (16.0, 12.0))


def sc_st_jump(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    studio("sc_st_jump", color)
    return skin(hero._act("sc_st_jump", color, frames, detail, nodes), color)


def push_case(c: float) -> dict:
    return recorded("sc_st_push", c)


def push_camera(c: float) -> tuple:
    return glide(c, 56.0, 52.0, (-2.2, 3.8, 1.0), (-3.4, 3.4, 1.0), (-84.0, -90.0), (49.0, 51.0))


def sc_st_push(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    return played("sc_st_push", color, frames, detail, nodes)


def pile_case(c: float) -> dict:
    """Верхний чехол; пока его черёд не пришёл, он ждёт за краем кадра на глубине стопки: резкость — на ней."""
    got = recorded("sc_st_pile", c)
    return got if got["at"][2] < 100 else {**got, "at": np.array([90.0, 9.0, 4.0])}


def pile_camera(c: float) -> tuple:
    return glide(c, 48.0, 41.0, (0.0, 1.2, 6.2), (0.0, 0.8, 6.0), (-84.0, -88.0), (39.0, 41.0))


def sc_st_pile(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    return played("sc_st_pile", color, frames, detail, nodes)


def wave_case(c: float) -> dict:
    return recorded("sc_st_wave", c)


def wave_camera(c: float) -> tuple:
    return glide(c, 50.0, 46.0, (3.0, 8.0, 6.4), (1.6, 10.6, 5.0), (-83.0, -86.0), (10.0, 23.0))


def sc_st_wave(color: str, frames: int, detail: float = 1.0, nodes: int = 36):
    return played("sc_st_wave", color, frames, detail, nodes)


def hits(shot: str) -> np.ndarray | None:
    """Удары упаковки для звука (audio/scene_sound): (секунда клипа, сила 0…1, панорама, тон). None — ударов нет."""
    if shot not in TAPES:
        return None
    name, main = TAPES[shot]
    h = tape(name)["hits"]
    if h.shape[1] == 3:                                              # домино: каждый следующий чуть выше тоном
        return np.array([(t, 0.55 + 0.45 * f ** 0.5, x, 0.92 + 0.022 * k) for k, (t, f, x) in enumerate(h)])
    tone = {"sc_st_stand": 0.92, "sc_st_toss": 0.80, "sc_st_push": 0.84, "sc_st_pile": 0.74}[shot]
    return np.array([(t, f, x, tone + 0.05 * (k % 4)) for t, f, x, k in h if shot not in ALONE or k == main])


BUILD = {s: globals()[s] for s in SHOTS}
MOVES = {"sc_st_spin": spinning, "sc_st_float": floating, "sc_st_sun": standing, "sc_st_rock": rocking, "sc_st_lid": lid, "sc_st_walk": walking,
         "sc_st_stand": stand_case, "sc_st_toss": toss_case, "sc_st_jump": jump_case, "sc_st_push": push_case, "sc_st_pile": pile_case,
         "sc_st_wave": wave_case}
CAMERA = {s: globals()[f"{s[6:]}_camera"] for s in SHOTS}
for mine, theirs in ((BUILD, hero.BUILD), (MOVES, hero.MOVES), (CAMERA, hero.CAMERA), (FSTOP, hero.FSTOP), (TONE, hero.TONE), (HIT, hero.HIT)):
    theirs.update(mine)                                              # сборка, камера и рендер — общие с hero_scenes
hero.OPENING |= OPENING


def open_angles(shot: str, frames: int) -> list[float]:
    return [MOVES[shot](f / FPS)["flap"] for f in range(frames)]


def source_key(shot: str) -> str:
    """Что решает вид клипа: своя функция и всё, на что она ссылается здесь, в hero_scenes и motion_kit, свой свет и запись."""
    files = (("day_scenes.py", ""), ("hero_scenes.py", "hero."), ("motion_kit.py", "kit."))
    film = hashlib.sha1((mb.MOTION / f"{TAPES[shot][0]}.npz").read_bytes()).hexdigest() if shot in TAPES else ""
    return used(files, [f.__name__ for f in (BUILD[shot], MOVES[shot], CAMERA[shot])] + ["hero.build", "hero.render", "hero.matte"]) \
        + repr((SHOTS[shot][1:], HIT[shot], FSTOP[shot], TONE[shot], PAL[shot], LIGHT[shot])) + film


def main(argv=None) -> int:
    hero.SHOTS = {**hero.SHOTS, **SHOTS}                             # только в этом процессе: разбор ключей и длина клипа
    return hero.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
