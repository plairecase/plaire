"""10 сцен Plaire (владелец 18.12: «Давай сделаем еще 10 3д сцен которые подходят для стиля Plaire. Сделай каждую
уникальным»).

Полный кадр (mp4): чехол в декорации бренда — травертин, штукатурка, лён, галька — при естественном свете без полос
и узоров (владелец 17.12): солнце, окно, верхний свет галереи, пасмурное небо. У каждой сцены
своя декорация, свой свет, своя камера и своё действие (SCENES — тест сторожит, что они не повторяются).

Чехол — GLB владельца (как blender_library: не генерируется), цвет кожи — та же калибровка ΔE2000 к реальному кадру;
цвет декорации — палитра сайта (brand.json palette), без цветокоррекции кадра. Чехол ≈ 40–50 % ширины кадра
(владелец 16.12: «слишком сильный зум»), верхняя треть кадра — спокойная стена / ткань под надпись бита; цвет надписи
(тёмный или светлый) монтаж берёт из manifest (`ink`, по яркости зоны текста готового клипа).

В ролик сцена попадает вставкой середины гибрида (planner/hybrid.py, приём «scene»): по очереди давно не бывших.

Отдельный модуль: правки сцен не перерисовывают студийные планы и пакет (ключ — хэш файлов, library_plan.script_hash).

Запуск: python -m render3d.blender_scenes --model case.glb --color cognac --shot sc_morning_sun --out work/lib/x
         [--frames 90] [--samples 24] [--res 1080x1920] [--still 0.5] [--tune '{...}'] [--part 0/5]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from render3d import blender_library as bl

# id: (описание, кадров при 30 к/с, вид). Вид «scene» — полный кадр с декорацией (mp4)
SHOTS = {
    "sc_morning_sun": ("утро: чехол на травертиновом блоке, низкое солнце встаёт — тень укорачивается, свет теплеет", 90, "scene"),
    "sc_stone_steps": ("ступени из травертина, вечернее солнце, камера поднимается краном над ступенями", 75, "scene"),
    "sc_arcade_orbit": ("подиум перед тремя арками, дневное солнце справа, камера облетает чехол", 90, "scene"),
    "sc_pebble_stack": ("пасмурный свет из окна: чехол мягко опускается на стопку гладкой гальки", 75, "scene"),
    "sc_linen_flatlay": ("вид сверху: чехол ложится на льняную ткань, косое вечернее солнце, травертиновое блюдце", 75, "scene"),
    "sc_slot_slide": ("чехол выезжает из узкой щели между двумя плитами травертина — видно, какой он тонкий", 75, "scene"),
    "sc_table_open": ("край каменного стола на уровне глаз: створка открывается в контровом вечернем свете, ваза и чаша в глубине", 90, "scene"),
    "sc_gallery_turn": ("галерея: чехол на поворотном диске высокого постамента под верхним светом, камера снизу", 90, "scene"),
    "sc_wall_lean": ("чехол прислонён к стене, солнце сбоку кладёт его тень на стену, камера едет вбок", 90, "scene"),
    "sc_ring_float": ("чехол парит внутри каменного кольца и поворачивается, золотой боковой свет, камера отъезжает", 90, "scene"),
}

# Уникальность: у каждой сцены своя декорация, свет, камера, действие; tone — цвет декорации под цвет чехла
# (палитра brand.json; коньячный чехол — на светлом камне / бумаге / песке, чёрный — на любом тоне бренда);
# end_at — доля клипа, к которой бит должен кончиться (действие завершено: чехол сел, створка открыта), None — с 12 %
SCENES = {
    "sc_morning_sun": {"set": "низкий травертиновый блок, штукатурная стена", "light": "восход: солнце поднимается",
                       "camera": "медленный наезд", "action": "лёгкий поворот",
                       "tone": {"cognac": "paper", "black": "stone"}, "end_at": None},
    "sc_stone_steps": {"set": "три ступени", "light": "вечернее низкое солнце", "camera": "кран вверх",
                       "action": "стоит в 3/4", "tone": {"cognac": "sand", "black": "tan"}, "end_at": 0.95},
    "sc_arcade_orbit": {"set": "подиум и три арки", "light": "дневное солнце справа", "camera": "облёт",
                        "action": "стоит лицом", "tone": {"cognac": "stone", "black": "cognac"}, "end_at": None},
    "sc_pebble_stack": {"set": "стопка гальки", "light": "пасмурное окно", "camera": "сверху в 3/4, неподвижна",
                        "action": "опускается и садится", "tone": {"cognac": "stone", "black": "sand"}, "end_at": 0.95},
    "sc_linen_flatlay": {"set": "лён, блюдце, шар", "light": "косое вечернее солнце сверху", "camera": "сверху вниз",
                         "action": "ложится на ткань", "tone": {"cognac": "paper", "black": "paper"}, "end_at": 0.95},
    "sc_slot_slide": {"set": "две плиты на основании", "light": "дневное солнце справа спереди",
                      "camera": "лёгкий наезд сверху", "action": "выезжает из щели",
                      "tone": {"cognac": "stone", "black": "tan"}, "end_at": 0.85},
    "sc_table_open": {"set": "край стола, ваза и каменная чаша в глубине", "light": "контровое вечернее солнце",
                      "camera": "на уровне стола, макро", "action": "открывается",
                      "tone": {"cognac": "sand", "black": "stone"}, "end_at": 0.9},
    "sc_gallery_turn": {"set": "постамент, поворотный диск, ниша", "light": "верхний свет галереи",
                        "camera": "снизу, наезд", "action": "вращается на диске",
                        "tone": {"cognac": "paper", "black": "sand"}, "end_at": None},
    "sc_wall_lean": {"set": "стена и пол, шар на переднем плане", "light": "солнце сбоку, тень на стене",
                     "camera": "проезд вбок", "action": "прислонён к стене",
                     "tone": {"cognac": "sand", "black": "tan"}, "end_at": None},
    "sc_ring_float": {"set": "каменное кольцо на основании", "light": "золотой боковой свет", "camera": "отъезд",
                      "action": "парит и поворачивается", "tone": {"cognac": "stone", "black": "cognac"}, "end_at": None},
}
PALETTE = {"paper": "#F5F4F0", "stone": "#E7E2DA", "sand": "#BAAC9B", "tan": "#C27F61", "cognac": "#7D3617"}
OPENING = {"sc_table_open": (0.2, 0.75, 112.0)}            # доля начала, конца, угол створки
AIM_UP = 0.2                    # камера смотрит выше центра чехла: чехол в нижней половине, сверху место под текст
FILL = 0.66                      # открытый чехол — не шире этой доли кадра
OPEN_WIDE = 1.45                 # открытый чехол в кадре шире закрытого (створка уходит влево и к камере; лист 18.12)


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def field_of(shot: str, color: str) -> str:
    return PALETTE[SCENES[shot]["tone"][color]]


def open_angles(shot: str, frames: int) -> list[float]:
    if shot not in OPENING:
        return [0.0] * frames
    a, b, deg = OPENING[shot]
    return [deg * bl._ease((i / max(frames - 1, 1) - a) / (b - a)) for i in range(frames)]


# ------------------------------------------------------------------ декорация
def _cyc(z_floor: float, color, wall_y: float, R: float = 1.1, name: str = "cyc"):
    """Пол → плавный изгиб радиуса R → стена на wall_y (как sets._cyc, но стена на своём месте)."""
    import bmesh
    import bpy
    from render3d import sets
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    y0 = wall_y - R
    prof = [(y, z_floor) for y in (-7.0, -2.5, y0 - 0.5)]
    for k in range(13):
        a = math.radians(90 * k / 12)
        prof.append((y0 + R * math.sin(a), z_floor + R * (1 - math.cos(a))))
    prof += [(wall_y, z_floor + R + 1.0), (wall_y, z_floor + 9.0)]
    rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (-8.0, 8.0)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(sets._mat(f"set_{name}", color, 0.92, bump=0.015))
    return o


def _box(name, size, center, color, pores=0.0, bump=0.02, rough=0.8, bevel=0.012):
    """Брусок камня: размер (x, y, z) и центр, фаска, поры травертина."""
    import bpy
    from render3d import sets
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = bevel, 4
    m.limit_method = "ANGLE"
    o.data.materials.append(sets._mat(f"set_{name}", color, rough, bump=bump, pores=pores))
    return o


def _ball(name, radius, loc, color, rough=0.45, scale=(1.0, 1.0, 1.0)):
    import bpy
    from render3d import sets
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=96, ring_count=48)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(sets._mat(f"set_{name}", color, rough, bump=0.006))
    bpy.ops.object.shade_smooth()
    return o


def _cyl(name, r, z0, z1, xy, color, pores=0.0, bump=0.02):
    from render3d import sets
    return sets._cylinder(name, r, z0, z1, xy, color, pores=pores, bump=bump)


# ------------------------------------------------------------------ естественный свет (без полос и узоров)
def _world(color, strength):
    import bpy
    w = bpy.data.worlds.new("room")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"].inputs
    bg["Color"].default_value = (*color, 1)
    bg["Strength"].default_value = strength
    return bg


def _sun(keys, angle: float = 2.5):
    """Солнце: keys — [(кадр, куда идёт свет (x, y, z), Вт/м², цвет)]; одна точка — постоянное солнце.
    Поворот ключуется совместимыми углами — без рывка через ±180°."""
    import bpy
    from mathutils import Vector
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 5))
    sun = bpy.context.object
    sun.name = "set_sun"
    sun.data.angle = math.radians(angle)
    prev = None
    for f, d, energy, color in keys:
        e = (-Vector(d).normalized()).to_track_quat("Z", "Y").to_euler("XYZ", prev) if prev else \
            (-Vector(d).normalized()).to_track_quat("Z", "Y").to_euler()
        prev = e
        sun.rotation_euler = e
        sun.data.energy, sun.data.color = energy, color
        if len(keys) > 1:
            sun.keyframe_insert("rotation_euler", frame=f)
            sun.data.keyframe_insert("energy", frame=f)
            sun.data.keyframe_insert("color", frame=f)
    return sun


def _soft(name, loc, aim, size, energy, color, size_y=None):
    """Мягкий источник: окно, верхний фонарь галереи, отражённый от стены свет — большая ровная площадь."""
    import bpy
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.name = name
    if size_y:
        L.data.shape, L.data.size, L.data.size_y = "RECTANGLE", size, size_y
    else:
        L.data.size = size
    L.data.energy, L.data.color = energy, color
    bpy.ops.object.empty_add(location=aim)
    e = bpy.context.object
    e.name = f"{name}_aim"
    c = L.constraints.new("TRACK_TO")
    c.target = e
    c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    return L


WARM_SUN = (1.0, 0.9, 0.8)
GOLD_SUN = (1.0, 0.64, 0.36)
SKY = (0.95, 0.97, 1.0)


# ------------------------------------------------------------------ сцены
def _box_of(objs):
    import bpy
    bpy.context.view_layer.update()
    return bl._world_box(objs)


def _cam_track(cam, tgt, keys):
    """keys — [(кадр, камера (x, y, z), цель (x, y, z))]."""
    for f, c, t in keys:
        bl._key(cam, "location", f, c)
        bl._key(tgt, "location", f, t)


def _rot(case, f, rz=0.0, rx=0.0):
    bl._key(case, "rotation_euler", f, (math.radians(rx), 0.0, math.radians(rz)))


def _loc(case, f, x=0.0, y=0.0, z=0.0):
    bl._key(case, "location", f, (x, y, z))


# ------------------------------------------------------------------ сцены по одной: правка одной сцены
# перерисовывает только её (ключ рендера — source_key: общий код + своя функция + свои записи SHOTS/SCENES)
def _sc_morning_sun(k):
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    zf = zb - 0.28
    _cyc(zf, t["wall"], 1.9)
    _box("block", (1.05, 0.56, 0.28), (0.06, 0.06, zf + 0.14), t["podium"], pores=0.35, bump=0.03)
    _ball("pebble", 0.065, (0.43, 0.18, zb + 0.065), t["arch"])
    # восход: солнце низко слева (8°) поднимается до 24°, тёплый янтарь → мягкий тёплый белый
    # солнце спереди слева: длинная тень чехла лежит на стене за ним и укорачивается по мере подъёма
    _sun([(1, (0.5, 0.84, -0.16), 3.2, (1.0, 0.56, 0.3)),
          (F // 2, (0.48, 0.8, -0.3), 4.4, (1.0, 0.72, 0.5)),
          (F, (0.45, 0.76, -0.45), 5.4, (1.0, 0.86, 0.72))], angle=2.0)
    win = _soft("set_window", (-2.6, -1.0, zf + 1.9), (0, 0.3, zf + 0.6), 2.2, 110, SKY, size_y=2.8)
    for f, k in ((1, 0.6), (F, 1.0)):                    # утро: небо светлеет вместе с солнцем
        win.data.energy = 110 * k
        win.data.keyframe_insert("energy", frame=f)
    bg = _world((0.62, 0.56, 0.5), 0.12)
    for f, v in ((1, 0.12), (F, 0.28)):
        bg["Strength"].default_value = v
        bg["Strength"].keyframe_insert("default_value", frame=f)
    _rot(case, 1, -14)
    _rot(case, F, -4)
    cam, tgt = bl._camera((0, -3.95, zc + 0.6), (0, 0, zc + AIM_UP), lens=75, fstop=3.2)
    _cam_track(cam, tgt, [(1, (0, -3.95, zc + 0.6), (0, 0, zc + AIM_UP)),
                          (F, (0, -3.45, zc + 0.48), (0, 0, zc + AIM_UP))])


def _sc_stone_steps(k):
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    zf = zb - 0.66
    _cyc(zf, t["wall"], 2.2)
    # лестница уходит от камеры вверх и вправо-влево (не симметрично): чехол на средней ступени
    for i, (y0, y1, top, dx) in enumerate(((-0.95, -0.28, zb - 0.22, 0.28), (-0.28, 0.3, zb, 0.0),
                                           (0.3, 0.95, zb + 0.22, -0.3))):
        _box(f"step{i}", (1.5, y1 - y0, top - zf), (dx, (y0 + y1) / 2, (top + zf) / 2),
             (t["podium"], t["step"], t["podium"])[i], pores=0.3, bump=0.03, bevel=0.015)
    _sun([(1, (0.62, 0.7, -0.35), 6.0, GOLD_SUN)], angle=3.0)
    _soft("set_window", (-2.5, -0.9, zf + 1.9), (0, 0.25, zf + 0.75), 2.2, 70, (0.78, 0.86, 1.0), size_y=2.8)
    _world((0.45, 0.5, 0.6), 0.15)
    _rot(case, 1, 18)
    cam, tgt = bl._camera((0, -3.7, zb + 0.08), (0, 0, zc + 0.1), lens=75, fstop=3.2)
    # кран: снизу (видны подступенки) → сверху (видны проступи и тень чехла на ступени)
    _cam_track(cam, tgt, [(1, (0.1, -3.75, zb + 0.08), (0, 0, zc + 0.1)),
                          (F, (-0.05, -3.45, zc + 1.05), (0, 0, zc + AIM_UP))])


def _sc_arcade_orbit(k):
    from render3d import sets
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    zf = zb - 0.5
    wall = 1.7
    _cyc(zf, t["wall"], wall)
    _cyl("podium", 0.42, zf, zb, (0.0, 0.05), t["podium"], pores=0.35, bump=0.04)
    for i, x in enumerate((-1.05, 0.0, 1.05)):
        sets._arch(f"arch{i}", x, wall - 0.1, 0.78, 1.95, zf, 0.08, t["arch"])
    _sun([(1, (-0.65, 0.55, -0.55), 5.0, WARM_SUN)], angle=2.5)
    _soft("set_window", (2.6, -0.9, zf + 1.9), (0, 0.25, zf + 0.75), 2.2, 240, SKY, size_y=2.8)
    _world((0.62, 0.56, 0.5), 0.3)
    r, h = 3.75, zc + 0.55
    cam, tgt = bl._camera((0, -r, h), (0, 0, zc + AIM_UP), lens=75, fstop=3.5)
    keys = []
    for k in range(7):                                   # дуга облёта −22° → +20° ключами через 1/6 клипа
        a = math.radians(-22 + 42 * k / 6)
        f = 1 + round((F - 1) * k / 6)
        keys.append((f, (r * math.sin(a), -r * math.cos(a), h), (0, 0, zc + AIM_UP)))
    _cam_track(cam, tgt, keys)


def _sc_pebble_stack(k):
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    # три гладких камня; верхний — почти плоский: чехол на нём стоит
    # верхний камень шире чехла (0.6 против ~0.41): чехол стоит на почти плоской середине, а не на краю
    top = zb + 0.006                                     # низ чехла чуть утоплен в изгиб камня — касание
    zf = top - 0.415
    _cyc(zf, t["wall"], 2.0)
    for name, (rx, ry, rz_), z, col, spin in (("peb0", (0.42, 0.34, 0.1), zf + 0.1, t["arch"], 12),
                                              ("peb1", (0.34, 0.27, 0.075), zf + 0.255, t["step"], -20),
                                              ("peb2", (0.3, 0.21, 0.05), zf + 0.365, t["podium"], 8)):
        o = _ball(name, 1.0, (0.0, 0.05, z), col, rough=0.5, scale=(rx, ry, rz_))
        o.rotation_euler.z = math.radians(spin)
    # пасмурно: без солнца, большое окно слева и светлое небо — мягкие тени без края
    _soft("set_window", (-2.4, -1.1, zf + 1.6), (0, 0.1, zf + 0.5), 3.2, 520, SKY, size_y=3.2)
    _soft("set_bounce", (2.2, -1.6, zf + 0.9), (0, 0, zf + 0.5), 2.0, 90, (1.0, 0.95, 0.9))
    _world((0.6, 0.6, 0.6), 0.42)
    for f, z, a in ((1, 0.32, -26), (int(F * 0.55), 0.0, -10), (int(F * 0.63), 0.01, -9), (int(F * 0.72), 0.0, -8),
                    (F, 0.0, -8)):
        _loc(case, f, z=z)
        _rot(case, f, a)
    cam, tgt = bl._camera((0.35, -3.75, zc + 0.72), (0, 0, zc + 0.06), lens=75, fstop=3.5)
    _cam_track(cam, tgt, [(1, (0.35, -3.75, zc + 0.72), (0, 0, zc + 0.06))])


def _sc_linen_flatlay(k):
    import bpy
    from render3d import sets
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    # чехол лицом вверх (как hero_push), длинная сторона — вверх по кадру
    case.rotation_euler = (math.radians(-90), 0, 0)
    mn2, _ = _box_of(objs)
    zl = 0.0                                             # уровень ткани
    lift = zl + 0.006 - mn2.z                            # спина чехла на ткани
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=180, y_subdivisions=180, size=4.0, location=(0, 0, zl))
    cloth = bpy.context.object
    cloth.name = "linen"
    tex = bpy.data.textures.new("folds", type="CLOUDS")
    tex.noise_scale = 0.45
    d = cloth.modifiers.new("folds", "DISPLACE")
    d.texture, d.strength, d.mid_level = tex, 0.06, 0.5
    cloth.data.materials.append(sets._mat("set_linen", t["wall"], 0.95, bump=0.05))
    bpy.ops.object.shade_smooth()
    _cyl("dish", 0.17, zl, zl + 0.045, (-0.36, -0.52), t["podium"], pores=0.3, bump=0.02)
    _ball("sphere", 0.065, (0.43, -0.28, zl + 0.065), t["arch"])
    # низкое вечернее солнце из левого верхнего угла кадра: длинная мягкая тень вправо-вниз
    _sun([(1, (0.78, -0.42, -0.46), 4.6, (1.0, 0.72, 0.46))], angle=2.2)
    _soft("set_fill", (1.6, 1.2, zl + 2.2), (0, 0, zl), 2.0, 60, SKY)
    _world((0.55, 0.56, 0.6), 0.26)
    for f, z, a in ((1, 0.34, 30), (int(F * 0.55), 0.0, 12), (int(F * 0.62), 0.006, 11), (int(F * 0.7), 0.0, 10),
                    (F, 0.0, 10)):
        _loc(case, f, z=lift + 0.012 + z)          # складки ткани ±3 см: спина чехла над ними
        bl._key(case, "rotation_euler", f, (math.radians(-90), 0.0, math.radians(a)))
    # камера почти отвесно (наклон 3°: при строго отвесной у «верха кадра» нет направления); верх кадра — +y,
    # чехол в нижней половине, сверху — ткань под надпись
    H, ty = 2.75, 0.24
    cam, tgt = bl._camera((0, ty - 0.12, zl + H), (0, ty, zl), lens=50, fstop=3.2)
    _cam_track(cam, tgt, [(1, (-0.06, ty - 0.16, zl + H + 0.18), (-0.06, ty - 0.04, zl)),
                          (F, (0.03, ty - 0.1, zl + H), (0.03, ty + 0.02, zl))])


def _sc_slot_slide(k):
    import bpy
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    # чехол поднимается из щели между двумя вертикальными плитами (как карта из кармана): вся группа — в 3/4
    zs = -0.3                                            # верх плит
    zf = zs - 0.62 - 0.12
    _cyc(zf, t["wall"], 2.1)
    bpy.ops.object.empty_add(location=(0, 0, 0))
    grp = bpy.context.object
    grp.name = "slot"
    gap = thick / 2 + 0.012
    for i, s in enumerate((-1, 1)):
        sl = _box(f"slab{i}", (0.64, 0.07, 0.62), (0, s * (gap + 0.035), zs - 0.31), t["podium"], pores=0.35,
                  bump=0.03, bevel=0.01)
        sl.parent = grp
    base = _box("base", (1.0, 0.6, 0.12), (0, 0, zf + 0.06), t["step"], bump=0.02)
    base.parent = grp
    case.parent = grp
    grp.rotation_euler.z = math.radians(30)
    for f, z, a in ((1, zs - 0.14, 0), (int(F * 0.1), zs - 0.14, 0), (int(F * 0.66), zs + 0.37, -6),
                    (int(F * 0.74), zs + 0.355, -7), (F, zs + 0.36, -7)):
        _loc(case, f, z=z)
        _rot(case, f, a)
    _sun([(1, (-0.6, 0.55, -0.58), 5.0, WARM_SUN)], angle=2.5)
    _soft("set_window", (-2.5, -0.9, zf + 1.9), (0, 0.25, zf + 0.75), 2.2, 160, SKY, size_y=2.8)
    _world((0.62, 0.56, 0.5), 0.28)
    cam, tgt = bl._camera((0, -3.85, 0.85), (0, 0, 0.2), lens=75, fstop=3.5)
    _cam_track(cam, tgt, [(1, (0, -3.85, 0.85), (0, 0, 0.2)), (F, (0, -3.5, 0.78), (0, 0, 0.2))])


def _sc_table_open(k):
    import bpy
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    zf = zb - 0.8
    _cyc(zf, t["wall"], 3.4)
    # массивная каменная столешница до пола: низ кадра — камень, а не размытый пол под тонкой плитой
    _box("table", (3.0, 1.7, zb - zf), (0, 0.33, (zb + zf) / 2), t["podium"], pores=0.3, bump=0.02, bevel=0.018)
    # створка уходит влево — справа за чехлом спокойный натюрморт в расфокусе: высокая ваза, низкая каменная чаша
    # и шар в ней (владелец 18.12: «С фонарем выглядит нелепо, поменяй» — светящегося шара-лампы больше нет)
    _cyl("vase", 0.08, zb, zb + 0.4, (0.3, 1.25), t["arch"], bump=0.01)
    _cyl("bowl", 0.13, zb, zb + 0.055, (0.46, 0.72), t["step"], pores=0.3, bump=0.02)
    _ball("bowl_ball", 0.055, (0.44, 0.71, zb + 0.105), t["arch"])
    # вечернее солнце сзади слева: контур по кромкам и створке; стена не заслоняет его (не отбрасывает тень)
    _sun([(1, (0.42, -0.78, -0.33), 5.0, GOLD_SUN)], angle=3.0)
    for o in bpy.data.objects:
        if o.name.startswith("cyc"):
            o.visible_shadow = False
    # окно слева спереди: лицо чехла и стена в мягком свете (контровое солнце стену не освещает)
    _soft("set_window", (-2.4, -1.6, zb + 1.3), (0.2, 1.2, zb + 0.4), 2.6, 330, SKY, size_y=2.6)
    _world((0.6, 0.56, 0.52), 0.3)
    _rot(case, 1, 22)
    _rot(case, F, 14)
    # камера на уровне стола: открытый чехол целиком в кадре (≤ FILL ширины), сверху — место под текст
    # кадр — от ширины закрытого чехла: открытый в кадре в OPEN_WIDE раз шире (лист 18.12 на модели владельца).
    # Габарит модели на открытом кадре давал камеру втрое дальше — чехол был на 17 % ширины кадра
    lens = 85
    half = math.atan(18.0 * 9 / 16 / lens)
    dist = max(bl.CAM_DIST * 0.85, OPEN_WIDE * (mx.x - mn.x) / FILL / (2 * math.tan(half)) - mn.y)
    cx = -0.25 * (mx.x - mn.x)                           # створка уходит влево — кадр чуть левее центра чехла
    cam, tgt = bl._camera((cx + 0.12, -dist * 1.07, zb + 0.32), (cx, 0, zc + AIM_UP), lens=lens, fstop=2.4)
    _cam_track(cam, tgt, [(1, (cx + 0.12, -dist * 1.07, zb + 0.32), (cx, 0, zc + AIM_UP)),
                          (F, (cx + 0.06, -dist, zb + 0.3), (cx, 0, zc + AIM_UP))])


def _sc_gallery_turn(k):
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    disk_h = 0.025
    zf = zb - disk_h - 1.0
    wall = 1.8
    _cyc(zf, t["wall"], wall, R=0.3)
    _box("niche", (1.25, 0.08, 2.7), (0, wall - 0.05, zf + 1.35), t["step"], bump=0.015)
    _box("pedestal", (0.62, 0.62, 1.0), (0, 0.04, zf + 0.5), t["podium"], pores=0.3, bump=0.03)
    disk = _cyl("disk", 0.27, zb - disk_h, zb, (0.0, 0.04), t["arch"], bump=0.0)
    # верхний свет галереи (фонарь в потолке): ровный, сверху, без солнца; слабое тёплое отражение от пола
    _soft("set_sky", (0, 0.3, zb + 2.4), (0, 0.1, zb), 2.6, 420, SKY)
    _soft("set_bounce", (1.8, -2.0, zb + 0.2), (0, 0, zb + 0.2), 1.8, 110, (1.0, 0.92, 0.84))
    _world((0.66, 0.6, 0.54), 0.14)
    for f, a in ((1, -40), (F, 40)):
        _rot(case, f, a)
        bl._key(disk, "rotation_euler", f, (0.0, 0.0, math.radians(a)))
    cam, tgt = bl._camera((0, -3.6, zb - 0.06), (0, 0, zc + AIM_UP), lens=75, fstop=3.2)
    _cam_track(cam, tgt, [(1, (0, -3.7, zb - 0.06), (0, 0, zc + AIM_UP)),
                          (F, (0, -3.35, zb - 0.02), (0, 0, zc + AIM_UP))])


def _sc_wall_lean(k):
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    case.rotation_euler = (math.radians(-11), 0, math.radians(-8))   # верх уходит назад — к стене
    lmn, lmx = _box_of(objs)
    zf = lmn.z
    wall = lmx.y + 0.004
    _cyc(zf, t["wall"], wall, R=0.06)
    _box("block", (0.3, 0.26, 0.17), (0.58, wall - 0.16, zf + 0.085), t["podium"], pores=0.3, bump=0.02)
    _ball("fg", 0.16, (-0.48, -1.15, zf + 0.16), t["arch"])        # передний план в расфокусе
    # солнце справа: тень чехла ложится на стену влево; мягкий отсвет комнаты спереди слева
    _sun([(1, (-0.76, 0.55, -0.36), 5.4, (1.0, 0.8, 0.6))], angle=2.0)
    _soft("set_bounce", (-2.0, -2.2, zf + 0.9), (0, 0, zf + 0.35), 2.0, 80, (1.0, 0.95, 0.9))
    _world((0.6, 0.56, 0.52), 0.25)
    zc = (lmn.z + lmx.z) / 2
    cam, tgt = bl._camera((-0.45, -3.4, zc + 0.45), (-0.14, 0, zc + AIM_UP), lens=75, fstop=2.8)
    _cam_track(cam, tgt, [(1, (-0.45, -3.4, zc + 0.45), (-0.14, 0, zc + AIM_UP)),
                          (F, (0.45, -3.4, zc + 0.42), (0.14, 0, zc + AIM_UP))])


def _sc_ring_float(k):
    import bpy
    from render3d import sets
    sc, case, objs, F, t, zb, zc, mn, mx, thick = k
    R, r = 0.47, 0.055
    zr = zb - 0.22                                       # нижний край кольца — на основании
    zring = zr + R + r
    zf = zr - 0.12
    _cyc(zf, t["wall"], 2.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=160, minor_segments=32,
                                     location=(0, 0, zring), rotation=(math.radians(90), 0, 0))
    ring = bpy.context.object
    ring.name = "ring"
    ring.data.materials.append(sets._mat("set_ring", t["podium"], 0.8, bump=0.02, pores=0.3))
    bpy.ops.object.shade_smooth()
    _box("base", (0.5, 0.3, 0.13), (0, 0, zf + 0.065), t["step"], bump=0.02)
    _sun([(1, (0.86, 0.34, -0.28), 6.0, GOLD_SUN)], angle=2.5)
    _soft("set_bounce", (0.8, -2.6, zring + 0.3), (0, 0, zring), 2.0, 90, (1.0, 0.94, 0.88))
    _world((0.5, 0.52, 0.6), 0.18)
    for f, a, dz in ((1, -55, 0.0), (F // 2, -8, 0.022), (F, 35, 0.0)):
        _rot(case, f, a)
        _loc(case, f, z=zring + dz)
    zc = zring
    cam, tgt = bl._camera((0, -3.7, zc + 0.35), (0, 0, zc + 0.1), lens=75, fstop=3.5)
    _cam_track(cam, tgt, [(1, (0, -3.7, zc + 0.35), (0, 0, zc + 0.1)), (F, (0, -4.35, zc + 0.42), (0, 0, zc + 0.1))])


BUILDERS = {s: globals()[f"_{s}"] for s in SHOTS}


def build(shot: str, model: str, color: str, frames: int, tune: dict | None = None):
    import bpy
    from render3d import sets
    bl._reset()
    sc = bpy.context.scene
    sc.render.fps = 30
    F = frames
    case, thick, objs, rig = bl.import_case(model, color, open_angles(shot, F), tune)
    sc.frame_start, sc.frame_end = 1, F
    case.location = (0, 0, 0)
    mn, mx = _box_of(objs)
    zb = mn.z                                                # низ чехла в покое (чехол стоит, центр в 0)
    t = sets.tones(field_of(shot, color))
    BUILDERS[shot]((sc, case, objs, F, t, zb, 0.0, mn, mx, thick))
    sc.frame_set(1)
    return sc, {"rig_curves": rig, "thickness": round(thick, 4), "objs": objs, "case": case}


def source_key(shot: str) -> str:
    """Текст для ключа рендера сцены: общий код модуля без функций сцен и без таблиц SHOTS / SCENES / OPENING +
    своя функция сцены + свои записи таблиц. Правка одной сцены перерисовывает только её (владелец 18.12 правил стол)."""
    import ast
    src = Path(__file__).read_text()
    tree = ast.parse(src)
    tables = {"SHOTS", "SCENES", "OPENING"}
    cut, own = [], ""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("_sc_"):
            cut.append(node)
            if node.name == f"_{shot}":
                own = ast.get_source_segment(src, node)
        elif isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id in tables for x in node.targets):
            cut.append(node)
    lines = src.splitlines(keepends=True)
    drop = {i for n in cut for i in range(n.lineno - 1, n.end_lineno)}
    common = "".join(x for i, x in enumerate(lines) if i not in drop)
    return common + own + repr(SHOTS[shot]) + repr(SCENES[shot]) + repr(OPENING.get(shot))


# ------------------------------------------------------------------ цвет надписи бита над сценой
TEXT_ZONE = (0.1, 0.42, 0.12, 0.88)          # доли кадра: верх, низ, лево, право — где стоит надпись бита


def text_zone_rgb(img) -> tuple[float, float, float]:
    """Средний цвет (sRGB 0–1) зоны надписи на кадре (путь или массив BGR)."""
    import cv2
    im = cv2.imread(str(img)) if not hasattr(img, "shape") else img
    h, w = im.shape[:2]
    y0, y1, x0, x1 = TEXT_ZONE
    z = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    b, g, r = (float(z[..., i].mean()) / 255.0 for i in range(3))
    return (r, g, b)


def ink_of(frames: list) -> str:
    """Тёмная или светлая надпись — по самому тёмному/светлому из кадров клипа (худший случай для чтения)."""
    from render3d import sets
    zones = [text_zone_rgb(p) for p in frames]
    votes = [sets.pick_ink(z) for z in zones]
    return max(set(votes), key=votes.count)


def main(argv=None) -> int:
    import sys
    import time
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--color", required=True, choices=["cognac", "black"])
    ap.add_argument("--shot", required=True, choices=list(SHOTS))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--still", type=float)
    ap.add_argument("--tune", default="{}")
    ap.add_argument("--part", default="")
    a = ap.parse_args(argv)
    t0 = time.time()
    sc, info = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1], json.loads(a.tune or "{}"))
    print(f"  сцена {a.shot}/{a.color}: риг — {info['rig_curves']} кривых, толщина {info['thickness']} м", flush=True)
    w, h = (int(x) for x in a.res.split("x"))
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    paths = bl.render(sc, a.out, a.samples, (w, h), a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
