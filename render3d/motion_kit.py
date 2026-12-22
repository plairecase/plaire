"""Заготовки для сцен 3D motion (motion_scenes.py): штукатурка в цветах сайта, ниши и арки, низкое солнце.

Владелец 22.12: «для 3д фона более красивый макет сзади и более сочное освещение», «чтобы 3д видео не выглядели как ИИ
видео, а скорее как 3d motion», «Слишком яркие цвета, нужны цвета больше подходящие по стилю сайта». Образец — фото на
plaire.eu: песочный бесшовный фон, низкое тёплое солнце сбоку, одна мягкая граница тени, длинная тень от чехла.
Размеры — в сантиметрах, единица сцены — 10 см (CM). Чужих моделей и картинок нет.
"""
from __future__ import annotations

import math

import numpy as np

CM, FPS = 0.1, 30


def turn(ob, frames: int, yaw) -> None:
    """Поворот вокруг вертикали на каждый кадр 0…frames+1 (крайние — для смаза); yaw — функция секунды клипа, °."""
    for f in range(frames + 2):
        ob.rotation_euler = (0.0, 0.0, math.radians(yaw((f - 1) / FPS)))
        ob.keyframe_insert("rotation_euler", frame=f)


# ------------------------------------------------------------------ цвет, свет
def rgb(code: str) -> tuple:
    """#RRGGBB → линейный свет."""
    v = np.array([int(code.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    return tuple(float(x) for x in np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4))


def direction(az: float, el: float):
    """Откуда светит: азимут от +X против часовой (−90 — от камеры), высота, градусы."""
    a, e = math.radians(az), math.radians(el)
    return np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])


def sun(az: float, el: float, energy: float, color=(1.0, 0.89, 0.75), angle: float = 3.4):
    """Солнце; angle — размер, °: край тени чуть мягкий, как в ясный день."""
    import bpy
    from mathutils import Vector
    d = bpy.data.lights.new("sun", "SUN")
    d.energy, d.angle, d.color = energy, math.radians(angle), color
    ob = bpy.data.objects.new("sun", d)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector(direction(az, el)).to_track_quat("Z", "Y")
    return ob


def shade(az: float, el: float, at_cm, edge: float, tilt: float, far: float = 160.0):
    """Мягкая граница тени наискосок через фон, как на фото сайта: солнце (az, el) наполовину закрыто краем стены за
    кадром. edge — на сколько см от точки at_cm проходит край (если смотреть от солнца), tilt — наклон края, °. Одна
    граница, не полосы (владелец 17.12); сам предмет в кадре не виден и свет неба не закрывает."""
    d = direction(az, el)
    side = np.cross((0, 0, 1.0), d)
    side /= np.linalg.norm(side)
    up = np.cross(d, side)
    a = math.radians(tilt)
    n, along = math.cos(a) * side + math.sin(a) * up, -math.sin(a) * side + math.cos(a) * up
    c = np.asarray(at_cm, float) + d * far + n * edge
    big = 900.0
    ob = mesh("shade", [c - along * big, c + along * big, c + along * big + n * big, c - along * big + n * big], [(0, 1, 2, 3)],
              dark(), False)
    ob.visible_camera = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
    return ob


def card(loc_cm, aim_cm, size_cm, energy: float, color=(1.0, 1.0, 1.0)):
    """Отражатель size (ш, в), см: мягкий свет на чехол; в кадре его нет."""
    import bpy
    from mathutils import Vector
    d = bpy.data.lights.new("card", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", size_cm[0] * CM, size_cm[1] * CM, energy, color
    ob = bpy.data.objects.new("card", d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = [c * CM for c in loc_cm]
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (Vector([c * CM for c in aim_cm]) - ob.location).to_track_quat("-Z", "Y")
    ob.visible_camera = False
    return ob


def sky(low: str, high: str, light=(0.62, 0.72, 0.88), strength: float = 0.62, top: float = 34.0) -> None:
    """Фон-градиент (low у горизонта → high на высоте top°) для камеры; светит отдельно — ровным светом неба light."""
    import bpy
    wd = bpy.data.worlds.new("sky")
    bpy.context.scene.world = wd
    wd.use_nodes = True
    nt = wd.node_tree
    nt.nodes.clear()
    n = nt.nodes.new
    co, xyz, ramp = n("ShaderNodeTexCoord"), n("ShaderNodeSeparateXYZ"), n("ShaderNodeValToRGB")
    nt.links.new(co.outputs["Generated"], xyz.inputs[0])
    m = n("ShaderNodeMapRange")
    m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = -0.02, math.sin(math.radians(top))
    nt.links.new(xyz.outputs["Z"], m.inputs["Value"])
    nt.links.new(m.outputs["Result"], ramp.inputs["Fac"])
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*rgb(low), 1), (*rgb(high), 1)
    seen, lit, mix, path, end = (n("ShaderNodeBackground"), n("ShaderNodeBackground"), n("ShaderNodeMixShader"),
                                 n("ShaderNodeLightPath"), n("ShaderNodeOutputWorld"))
    nt.links.new(ramp.outputs["Color"], seen.inputs["Color"])
    lit.inputs["Color"].default_value, lit.inputs["Strength"].default_value = (*light, 1), strength
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(lit.outputs[0], mix.inputs[1])
    nt.links.new(seen.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], end.inputs["Surface"])


# ------------------------------------------------------------------ материалы макета
def _g(name):
    from render3d.case_look import _G
    return _G(name)


BLEED = 0.30                                                       # сколько своего цвета стены и пол отдают соседям


def _paint(g, seen, code_or_rgb) -> None:
    """Цвет seen — для камеры; на соседние предметы отражается почти серым той же яркости (BLEED): чёрный чехол у
    песочной стены остаётся чёрным, коньячный — своего тона."""
    c = np.array(rgb(code_or_rgb) if isinstance(code_or_rgb, str) else code_or_rgb)
    grey = float(c @ (0.2126, 0.7152, 0.0722))
    m = g.node("ShaderNodeMix")
    m.data_type = "RGBA"
    g.link(g.node("ShaderNodeLightPath").outputs["Is Camera Ray"], m.inputs["Factor"])
    m.inputs["A"].default_value = (*(BLEED * c + (1 - BLEED) * grey), 1)
    if isinstance(seen, tuple):
        m.inputs["B"].default_value = (*seen, 1)
    else:
        g.link(seen, m.inputs["B"])
    g.link(m.outputs["Result"], g.b.inputs["Base Color"])


def plaster(code: str, wave: float = 0.5):
    """Матовая штукатурка: цвет чуть гуляет, на косом солнце видны следы мастерка. wave — насколько они заметны."""
    g = _g("plaster")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    _paint(g, g.tint(rgb(code), g.ramp(g.noise(co, 0.55, 4.0).outputs["Fac"], 0.3, 0.7, 0.955, 1.035)), code)
    g.b.inputs["Roughness"].default_value, g.b.inputs["Specular IOR Level"].default_value = 0.62, 0.28
    last = None
    for scale, detail, rough, force, dist in ((3.2, 5.0, 0.62, 0.22 * wave, 0.9), (34.0, 5.0, 0.6, 0.22, 0.05)):
        b = g.node("ShaderNodeBump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = force, dist * CM
        g.link(g.noise(co, scale, detail, rough).outputs["Fac"], b.inputs["Height"])
        if last:
            g.link(last.outputs["Normal"], b.inputs["Normal"])
        last = b
    g.link(last.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


def dark():
    """Заслонка от солнца: сама ничего не отражает (в кадре её нет)."""
    g = _g("dark")
    g.b.inputs["Base Color"].default_value, g.b.inputs["Specular IOR Level"].default_value = (0.0, 0.0, 0.0, 1.0), 0.0
    return g.m


# ------------------------------------------------------------------ формы, см
def mesh(name: str, verts_cm, faces, mat=None, soft: bool = True):
    import bpy
    v, f = np.asarray(verts_cm, np.float32) * CM, np.asarray(faces, np.int32)
    k = f.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(len(f), bool(soft)))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def bevel(ob, width_cm: float, segments: int = 5):
    b = ob.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method = width_cm * CM, segments, "ANGLE"
    ob.modifiers.new("n", "WEIGHTED_NORMAL")
    return ob


def block(x0, x1, y0, y1, z0, z1, mat, edge: float = 0.35):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    ob = mesh("block", v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, False)
    return bevel(ob, edge) if edge else ob


def turned(name: str, prof, mat, k: int = 96):
    """Тело вращения вокруг Z: prof — [(радиус, высота)] снизу вверх."""
    p = np.asarray(prof, float)
    th = np.linspace(0, 2 * np.pi, k, endpoint=False)
    V = np.stack([p[:, :1] * np.cos(th), p[:, :1] * np.sin(th), np.repeat(p[:, 1:], k, 1)], -1)
    i = np.arange(len(p) * k).reshape(len(p), k)
    j = np.roll(i, -1, 1)
    return mesh(name, V.reshape(-1, 3), np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4), mat)


def puck(r: float, h: float, mat, edge: float = 0.35, k: int = 128):
    """Круглая тумба высотой h (верх — ноль) со скруглённым краем."""
    a = np.linspace(0, np.pi / 2, 8)
    prof = [(1e-3, -h), (r, -h)] + [(r - edge + edge * math.cos(x), -edge + edge * math.sin(x)) for x in a] + [(1e-3, 0.0)]
    ob = turned("puck", prof, mat, k)
    ob.modifiers.new("e", "EDGE_SPLIT").split_angle = math.radians(50)
    return ob


def arched(w: float, h: float, low: float = -4.0, k: int = 48) -> np.ndarray:
    """Контур арки шириной w с пятой на высоте h: верх — полукруг, низ — на low (уходит под пол). (x, z), см."""
    t = np.linspace(0, np.pi, k + 1)
    r = w / 2
    side = np.linspace(h, low, 14)[1:]
    foot = np.linspace(-r, r, 14)[1:-1]
    return np.concatenate([np.stack([r * np.cos(t), h + r * np.sin(t)], -1), np.stack([np.full(13, -r), side], -1),
                           np.stack([foot, np.full(12, low)], -1), np.stack([np.full(13, r), side[::-1]], -1)])


def round_hole(r: float, cz: float, k: int = 128) -> np.ndarray:
    """Контур круга радиуса r с центром на высоте cz."""
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return np.stack([r * np.cos(t), cz + r * np.sin(t)], -1)


def opening(contour, mat, y: float, thick: float = 9.0, edge: float = 0.5, big: float = 260.0, x: float = 0.0):
    """Стена с проёмом (contour — (x, z)): передняя плоскость на y, глубина проёма thick, край мягко скруглён."""
    c = np.asarray(contour, float) + (x, 0.0)
    d = c - c.mean(0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    a = np.linspace(0, np.pi / 2, 7)
    rings = [(c.mean(0) + d * big, 0.0)] + [(c + d * edge * (1 - math.sin(u)), edge * (1 - math.cos(u))) for u in a] + [(c, thick)]
    V = np.concatenate([np.column_stack([r[:, 0], np.full(len(r), y + q), r[:, 1]]) for r, q in rings])
    i = np.arange(len(V)).reshape(len(rings), len(c))
    j = np.roll(i, -1, 1)
    F = np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4)
    ob = mesh("wall", V, F, mat, True)
    ob.modifiers.new("e", "EDGE_SPLIT").split_angle = math.radians(40)
    return ob


def light_window(az: float, el: float, at_cm, contour, far: float = 60.0, tilt: float = 0.0):
    """Солнце в комнату через один проём: на полу и стене — одно мягкое пятно света формы contour. Стены с проёмом в
    кадре не видно, свет неба она не закрывает. at_cm — куда попадает середина пятна."""
    d = direction(az, el)
    side = np.cross((0, 0, 1.0), d)
    side /= np.linalg.norm(side)
    up = np.cross(d, side)
    c = np.asarray(contour, float)
    c = c - (c.min(0) + c.max(0)) / 2
    r = math.radians(tilt)
    c = c @ np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]])
    out_ = c / np.linalg.norm(c, axis=1, keepdims=True) * 900.0
    at = np.asarray(at_cm, float) + d * far
    V = [at + side * u + up * v for u, v in np.concatenate([c, out_])]
    n = len(c)
    ob = mesh("window", V, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], dark(), False)
    ob.visible_camera = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
    return ob
