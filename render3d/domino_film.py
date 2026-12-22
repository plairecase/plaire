"""Фильм «40 condom cases. One push.» (владелец 22.12: «сделай что-то ахуенное … внедри новые функции или движок»).

Одним кадром: 39 чехлов стоят сердцем (правая половина — коньяк, левая — чёрный), первый толкнули — волна обходит обе
доли и захлопывает раскрытый чехол-остриё на магнит ровно на дроп трека; камера взлетает и показывает сердце.
Движение — физика MuJoCo (domino.py), чехол — двойник по размерам и кадрам владельца (case_v3, case_look), свет —
закатное небо (HDRI Poly Haven «venice_sunset», CC0) и солнце того же направления. Без полос на свету, без наезда на
логотип, без фильтров реальных кадров.

    python -m render3d.domino_film plan --out work/film/plan.npz
    python -m render3d.domino_film render --plan work/film/plan.npz --part 3/16 --out work/film/frames
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

from render3d import case_look, domino

CM = 0.1                                   # единиц сцены в сантиметре
FPS = 30
W, H = 1080, 1920
SUN_AZ, SUN_EL = 150.0, 32.0               # откуда светит солнце: азимут от +x, высота, градусы
SKY_AZ = 116.0                             # куда повёрнут закат панорамы: море и заря — вдали по ходу взгляда
HDRI = "https://raw.githubusercontent.com/mrdoob/three.js/r170/examples/textures/equirectangular/venice_sunset_1k.hdr"
HDRI_SUN_U = 0.60                          # где солнце на панораме (доля ширины), см. hdri_sun()
RIGHT = 20                                 # первые чехлы (правая половина) — коньяк
# тон кожи под закатным светом: с цветом студии коньяк уходил в кирпич (тон Lab 48–50° против 54° на съёмке владельца).
# LOOK двойника не трогаем — от него подобран цвет библиотеки ежедневных роликов
TONE = {"cognac": {"hue": 4, "sat": 1.08, "value": 0.80}}

# камера: время, с → (место, см), (куда смотрит, см; None — на волну), фокусное, мм
# до щелчка камера идёт снаружи сердца и почти не поворачивается (азимут 113–121°): волна бежит перед закатом, солнце
# всё время в кадре. Ход «изнутри, вслед за волной» (первая версия) закрывал кадр плоской полосой упавших чехлов
CAM = [
    (0.00, (17.0, -18.5, 12.6), (6.2, 8.2, 5.6), 40),
    (0.70, (22.0, -10.5, 12.2), None, 40),
    (1.40, (31.5, 2.0, 12.2), None, 40),
    (2.00, (35.0, 13.0, 13.2), None, 40),
    (2.50, (29.5, 17.0, 15.6), None, 40),
    (3.00, (19.0, 6.5, 20.0), None, 40),
    (3.50, (12.0, -11.5, 25.8), None, 40),                # отъезд над открытым чехлом: он входит в кадр снизу,
    (4.00, (12.0, -25.0, 28.5), None, 40),                # волна бежит к нему сверху — и он успевает постоять
    (4.45, (11.5, -24.5, 26.0), None, 40),
    (4.92, (9.0, -20.0, 21.5), (1.34, -3.53, 0.0), 40),   # щелчок: чехол-остриё чуть выше центра, под ним — место
    (5.55, (5.2, -20.5, 21.5), (0.64, -3.64, 0.0), 40),   # под надпись на камне
    (7.30, (0.0, -44.5, 56.0), (0.0, 52.0, 0.0), 26),     # отъезд краном: сердце целиком, над ним — закатное море
    (9.90, (0.0, -47.5, 59.5), (0.0, 54.0, 0.0), 26),     # дальше — только плавное торможение (без наезда на логотип)
]
SKY_END, SUN_DOWN = 102.0, 2.6             # в финале закат повёрнут к сердцу, солнце — у самой воды (градусы);
#                                            поворот — пока неба нет в кадре
FAR = 8.0                                  # дальний край плиты: ближе к сердцу — в кадре больше моря
LEAD, AIM_Z = 0.03, 4.6                    # взгляд чуть впереди волны; выше стола — над чехлами остаётся место тексту


# ------------------------------------------------------------------ движение
def _pch(x, y):
    f = [domino._pchip(x, [v[i] for v in y]) for i in range(len(y[0]))]
    return lambda t: np.array([float(g(t)) for g in f])


MEET = (3.20, 4.60)                        # взгляд переходит с волны на открытый чехол


def front(film: dict):
    """Где сейчас волна (см): место чехла, который падает в момент t."""
    ev = film["events"]
    ps = film["poses"][:, :2]
    t = [0.0] + [e["t"] for e in ev]
    fa = math.radians(film["final_deg"])
    c = np.array(film["final"]) + 3.8 * np.array([math.cos(fa), math.sin(fa)])
    pts = [tuple(p) for p in ps] + [tuple(c)]
    g = _pch(t, pts)
    return (lambda x: g(min(x, t[-1]))), c


def _gauss(a, sec, rate):
    q = max(int(sec * rate), 1)
    g = np.exp(-0.5 * (np.arange(-3 * q, 3 * q + 1) / q) ** 2)
    g /= g.sum()
    pad = np.pad(a, ((3 * q, 3 * q), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, i], g, mode="valid") for i in range(a.shape[1])], -1)


def camera_path(film: dict, n: int, fps: int = FPS, dense: bool = False):
    """Место, цель, фокусное и дистанция фокуса на каждый кадр. Цель — сглаженная волна (падающий чехол всегда в
    кадре), в начале и в конце — точки CAM; всё сглажено, без рывков скорости. dense — все 6 отсчётов на кадр."""
    k = 6                                                           # считаем чаще кадров — сглаживание точнее
    rate = fps * k
    ts = np.arange(n * k + 1) / rate
    x, end = [c[0] for c in CAM], CAM[-1][0]
    pos = _pch(x, [c[1] for c in CAM])
    P = np.array([pos(min(t, end)) for t in ts])
    f, c = front(film)
    F = np.array([np.append(f(min(t, film["click"])), 3.0) for t in ts])
    lead = np.array([np.append(f(min(t + LEAD, film["click"])), 0.0) for t in ts])
    w = domino._smooth01((ts - (film["click"] - 0.6)) / 0.6)
    lead[:, 2] = AIM_Z * (1 - w) + 2.4 * w                          # к щелчку взгляд опускается на чехол-остриё
    lead = _gauss(lead, 0.20, rate)
    T = lead.copy()
    keys = [(i, c_) for i, c_ in enumerate(CAM) if c_[1 + 1] is not None]
    for j, (i, c_) in enumerate(keys):                              # переходы: точка CAM ↔ волна ↔ точка CAM
        t0 = c_[0]
        if j == 0:
            w0 = domino._smooth01(1 - (ts - t0) / (CAM[i + 1][0] + 0.35 - t0))[:, None]
            T = T * (1 - w0) + np.array(c_[2]) * w0
    late = [c_ for _, c_ in keys[1:]]
    t0, t1 = MEET
    tl = _pch([c_[0] for c_ in late], [c_[2] for c_ in late])
    Tl = np.array([tl(min(max(t, late[0][0]), end)) for t in ts])
    wl = domino._smooth01((ts - t0) / (t1 - t0))[:, None]           # волна → первая точка с целью
    T = T * (1 - wl) + Tl * wl
    w = domino._smooth01((ts - (film["click"] - 0.92)) / 0.42)[:, None]
    F = F * (1 - w) + np.append(c, 1.6) * w                         # фокус: волна, перед щелчком — открытый чехол
    P, T, F = _gauss(P, 0.16, rate), _gauss(T, 0.10, rate), _gauss(F, 0.10, rate)
    d = T - P
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    foc = np.sum((F - P) * d, 1)
    lens = _gauss(np.interp(ts, x, [c_[3] for c_ in CAM])[:, None], 0.16, rate)[:, 0]
    if dense:
        return P, T, lens, k
    return P[::k][:n], T[::k][:n], lens[::k][:n], foc[::k][:n]


def look_quat(pos, tgt):
    from mathutils import Matrix, Vector
    d = (Vector(tgt) - Vector(pos)).normalized()
    right = d.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(d)
    return Matrix((right, up, -d)).transposed().to_quaternion()


# ------------------------------------------------------------------ сцена
def stone():
    """Тёплый известняк: пятна, мелкие раковины и крап — в сантиметрах настоящего стола."""
    from render3d.case_look import _G
    g = _G("stone")
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    big = g.noise(co, 0.55, 5.0, 0.55).outputs["Fac"]
    mid = g.noise(co, 4.5, 6.0, 0.62).outputs["Fac"]
    fine = g.noise(co, 42.0, 4.0, 0.65).outputs["Fac"]
    grit = g.noise(co, 170.0, 2.0, 0.6).outputs["Fac"]
    vein = g.math("ABSOLUTE", g.math("SUBTRACT", g.noise(co, 1.1, 8.0, 0.60).outputs["Fac"], 0.5))
    vein = g.ramp(vein, 0.0, 0.055, 1.0, 0.0)
    tone = g.math("ADD", g.ramp(big, 0.3, 0.7, 0.94, 1.03), g.ramp(mid, 0.3, 0.7, -0.028, 0.028))
    tone = g.math("ADD", tone, g.ramp(fine, 0.3, 0.7, -0.05, 0.05))
    tone = g.math("ADD", tone, g.ramp(grit, 0.25, 0.75, -0.035, 0.035))
    tone = g.math("SUBTRACT", tone, g.math("MULTIPLY", vein, 0.07))
    g.link(g.tint((0.56, 0.455, 0.335), tone), g.b.inputs["Base Color"])
    g.link(g.ramp(mid, 0.3, 0.7, 0.42, 0.60), g.b.inputs["Roughness"])
    h = g.math("ADD", g.math("MULTIPLY", fine, 0.5), g.math("MULTIPLY", grit, 0.28))
    h = g.math("SUBTRACT", h, g.math("MULTIPLY", g.ramp(fine, 0.60, 0.72), 0.55))
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.006
    g.link(h, bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


def table(far: float = 10.5):
    """Плита 150 × 170 см со скруглённым краем; far — дальний край (в единицах сцены)."""
    import bpy
    me = bpy.data.meshes.new("table")
    x0, x1, y0, y1, z0 = -7.5, 7.5, -6.5, far, -0.6
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new("table", me)
    bpy.context.scene.collection.objects.link(ob)
    b = ob.modifiers.new("b", "BEVEL")
    b.width, b.segments = 0.12, 6
    me.materials.append(stone())
    for p in me.polygons:
        p.use_smooth = True
    ob.modifiers.new("n", "WEIGHTED_NORMAL")
    return ob


def soft_sky(hdri: Path, width: int = 2048, radius_deg: float = 0.95):
    """Панорама для фона: зеркально (море — по обе стороны заката), крупнее и с мягким круглым размытием —
    1k-картинка вдали не распадается на пиксели, солнце — ровный диск."""
    import bpy
    src = bpy.data.images.load(str(hdri))
    w, h = src.size
    a = np.empty(w * h * 4, np.float32)
    src.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[:, ::-1, :3]
    W2, H2 = width, width // 2
    x, y = (np.arange(W2) + 0.5) * w / W2 - 0.5, (np.arange(H2) + 0.5) * h / H2 - 0.5
    x0, y0 = np.floor(x).astype(int), np.clip(np.floor(y).astype(int), 0, h - 2)
    fx, fy = (x - x0)[None, :, None], np.clip(y - y0, 0, 1)[:, None, None]
    g = lambda i, j: a[i][:, j % w]                                                  # noqa: E731
    big = ((g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy)
           + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy)
    r = radius_deg / 360.0 * W2
    yy, xx = np.mgrid[-H2 // 2:H2 // 2, -W2 // 2:W2 // 2]
    k = np.clip(r + 0.5 - np.hypot(xx, yy), 0, 1)
    k = np.fft.rfft2(np.fft.ifftshift(k / k.sum()))
    big = np.stack([np.fft.irfft2(np.fft.rfft2(big[..., c]) * k, s=(H2, W2)) for c in range(3)], -1)
    out = bpy.data.images.new("sky_soft", W2, H2, float_buffer=True, is_data=False)
    out.colorspace_settings.name = src.colorspace_settings.name
    px = np.ones((H2, W2, 4), np.float32)
    px[..., :3] = np.maximum(big, 0)
    out.pixels.foreach_set(px.ravel())
    out.update()
    out.pack()
    bpy.data.images.remove(src)
    return out


def world(hdri: Path, strength: float = 0.68):
    import bpy
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = soft_sky(hdri)
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    az_img = 180.0 - 360.0 * (1.0 - HDRI_SUN_U)                     # азимут солнца (зеркальной) панорамы без поворота
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(az_img - SKY_AZ))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg = nt.nodes["Background"]
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength


def water(frames: int = 300, level: float = -16.0):
    """Спокойное море до горизонта вместо мягкой панорамы: зеркалит её закат. Рябь — шум трёх размеров (волны ~1.3 м,
    40 и 12 см; единица сцены — 10 см), каждый бежит со скоростью настоящей волны такой длины (√(gλ/2π)) и чуть
    меняет форму. Дорожка — только от солнца, которое видно в кадре: лампы сцены до воды не достают (sea_off)."""
    import bpy
    from render3d.case_look import _G
    r = 6000.0
    me = bpy.data.meshes.new("water")
    me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("water", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location.z = level
    g = _G("water")
    g.b.inputs["Base Color"].default_value = (0.012, 0.026, 0.032, 1)
    g.b.inputs["Roughness"].default_value = 0.07
    g.b.inputs["IOR"].default_value = 1.33
    co = g.node("ShaderNodeTexCoord").outputs["Object"]
    h = None
    # размер шума (1/единица), высота, скорость (единиц/с), откуда ветер (градусы)
    for scale, amp, run, wind in ((0.075, 0.55, 14.2, 24.0), (0.26, 0.13, 7.9, -9.0), (0.85, 0.028, 4.3, 47.0)):
        mp = g.node("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(wind))
        mp.inputs["Scale"].default_value = (1.0, 1.9, 1.0)         # гребни длиннее поперёк хода волны
        g.link(co, mp.inputs["Vector"])
        loc = mp.inputs["Location"]
        for f in (0, frames):
            loc.default_value = (0.0, 1.9 * run * f / FPS, 0.0)
            loc.keyframe_insert("default_value", frame=f)
        n = g.node("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        g.link(mp.outputs["Vector"], n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 2.0
        n.inputs["Roughness"].default_value = 0.5
        w = n.inputs["W"]
        for f, v in ((0, 0.0), (frames, 0.35 * frames / FPS)):
            w.default_value = v
            w.keyframe_insert("default_value", frame=f)
        a = g.math("MULTIPLY", n.outputs["Fac"], amp)
        h = a if h is None else g.math("ADD", h, a)
    for c in _curves(g.m.node_tree):
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 1.0
    g.link(h, bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    me.materials.append(g.m)
    return ob


def _curves(idb) -> list:
    """Кривые анимации блока данных (в Blender 5 они лежат в слоях действия)."""
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    return [c for la in act.layers for st in la.strips for bag in st.channelbags for c in bag.fcurves]


def sea_off(sea, *lamps) -> None:
    """Лампы сцены не светят на воду — иначе рядом с дорожкой видимого солнца была бы вторая, от лампы."""
    import bpy
    col = bpy.data.collections.new("no_lamps")
    col.objects.link(sea)
    col.collection_objects[0].light_linking.link_state = "EXCLUDE"
    for ob in lamps:
        ob.light_linking.receiver_collection = col


def turn_sky(t0: float, t1: float, az: float = SKY_END, down: float = SUN_DOWN) -> None:
    """Плавно повернуть панораму к азимуту az и опустить солнце на down градусов к воде между t0 и t1 с — камера в
    это время смотрит вниз, на чехол."""
    import bpy
    nt = bpy.context.scene.world.node_tree
    mp = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeMapping")
    rot = mp.inputs["Rotation"]
    a = float(rot.default_value[2])
    for t, v, x in ((t0, a, 0.0), (t1, a + math.radians(SKY_AZ - az), math.radians(down))):
        rot.default_value = (x, 0, v)
        rot.keyframe_insert("default_value", frame=t * FPS)


def bounce(energy: float = 95.0):
    """Белое полотно со стороны камеры: мягкий отсвет солнца в тени и в раскрытый чехол (как на съёмке)."""
    import bpy
    from mathutils import Vector
    d = bpy.data.lights.new("bounce", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 7.0, 4.0, energy, (1.0, 0.86, 0.70)
    ob = bpy.data.objects.new("bounce", d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (4.6, -5.6, 3.4)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (Vector((0, 0.6, 0.2)) - ob.location).to_track_quat("-Z", "Y")
    ob.visible_camera = False
    return ob


def inside_light(ob, energy: float = 45.0):
    """Отсвет в раскрытый чехол со стороны камеры — только на него: без него подклад и фольга в тени створки, и не
    видно, что внутри. Фольга здесь светлее и мятая — как на свету у окна, а не тёмное зеркало кожи."""
    import bpy
    from mathutils import Vector
    d = bpy.data.lights.new("inside", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 2.4, 1.6, energy, (1.0, 0.88, 0.72)
    lamp = bpy.data.objects.new("inside", d)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.visible_camera = False
    lamp.location = (0.9, -3.6, 2.2)
    lamp.rotation_mode = "QUATERNION"
    lamp.rotation_quaternion = (Vector((0.05, -0.05, 0.25)) - lamp.location).to_track_quat("-Z", "Y")
    col = bpy.data.collections.new("only_open")
    col.objects.link(ob)
    lamp.light_linking.receiver_collection = col
    for s in ob.material_slots:
        if s.material.name.startswith("foil"):
            nt = s.material.node_tree
            b = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
            b.inputs["Base Color"].default_value = (1.0, 0.63, 0.15, 1)
            b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 0.78, 0.24
            for n in nt.nodes:
                if n.bl_idname == "ShaderNodeBump":
                    n.inputs["Strength"].default_value = 1.0
                    n.inputs["Distance"].default_value *= 7
    return lamp


def sun(energy: float = 6.0, angle: float = 1.6, color=(1.0, 0.75, 0.47)):
    import bpy
    d = bpy.data.lights.new("sun", "SUN")
    d.energy, d.angle, d.color = energy, math.radians(angle), color
    ob = bpy.data.objects.new("sun", d)
    bpy.context.scene.collection.objects.link(ob)
    a, e = math.radians(SUN_AZ), math.radians(SUN_EL)
    from mathutils import Vector
    to_sun = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = to_sun.to_track_quat("Z", "Y")
    return ob


def closed_case(color: str, detail: float = 1.0):
    """Закрытый чехол в тоне этого света (как case_look.closed, но с TONE)."""
    from render3d import case_look as cl
    v, q, m, st = cl.case_mesh(0.0, False, detail)
    return cl.mesh(f"case_{color}", v, q, cl.materials(color, False, TONE.get(color)), m, st)


def build(film: dict, hdri: Path, frames: list[int], detail: float = 1.0, fstop: float = 1.2):
    """Сцена с ключами движения для кадров frames (и соседних — для смаза)."""
    import bpy
    from mathutils import Matrix, Vector
    from render3d import case_look as cl
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    need = sorted({min(max(f + d, 0), len(film["pos"]) - 1) for f in frames for d in (-1, 0, 1)})
    base = {c: closed_case(c, detail) for c in ("cognac", "black")}
    for o in base.values():
        o.hide_render = True
        o.hide_viewport = True
    n = film["n"]
    for k in range(n):
        ob = bpy.data.objects.new(f"c{k:02d}", base["cognac" if k < RIGHT else "black"].data)
        sc.collection.objects.link(ob)
        ob.rotation_mode = "QUATERNION"
        P, Q = film["pos"][need, k] * CM, film["quat"][need, k]
        still = len(need) < 2 or (np.ptp(P, 0).max() < 1e-4 and np.abs(np.abs((Q * Q[:1]).sum(1)) - 1).max() < 1e-7)
        for i, f in enumerate(need[:1] if still else need):
            ob.location, ob.rotation_quaternion = P[i], Q[i]
            if not still:
                ob.keyframe_insert("location", frame=f)
                ob.keyframe_insert("rotation_quaternion", frame=f)
    # раскрытый чехол: лежит нижней створкой на столе, верхняя (с тиснением) — на сгибе
    a_ = [film["flap"][f] for f in need]
    lo, hi = max(min(a_) - 1, 0.0), min(max(a_) + 1, film["open_deg"])
    m = max(int(math.ceil((hi - lo) / 4.0)), 1)
    fin = cl.opening("cognac", list(np.linspace(lo, hi, m + 1)), "final", detail, TONE["cognac"])
    fa = math.radians(film["final_deg"])
    ax, up = Vector((math.cos(fa), math.sin(fa), 0)), Vector((-math.sin(fa), math.cos(fa), 0))
    fin.matrix_world = (Matrix.Translation((Vector((*film["final"], 0)) + ax * 3.8 - up * 4.0
                                            + Vector((0, 0, 0.522))) * CM)
                        @ Matrix.Rotation(fa, 4, "Z") @ Matrix.Rotation(math.radians(-90), 4, "X"))
    for i, f in enumerate(need):
        cl.set_angle(fin, a_[i], f if max(a_) - min(a_) > 0.05 else None)
    table(FAR)
    world(hdri)
    turn_sky(film["click"] + 0.1, film["click"] + 1.2)
    sea_off(water(len(film["pos"])), sun(), bounce())
    inside_light(fin)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.rotation_mode = "QUATERNION"
    cd.sensor_fit, cd.sensor_height, cd.sensor_width = "VERTICAL", 36.0, 20.25
    cd.clip_start, cd.clip_end = 0.02, 500
    cd.dof.use_dof = True
    cd.dof.aperture_blades, cd.dof.aperture_fstop = 0, fstop
    P, T, L, F = camera_path(film, len(film["pos"]))
    prev = None
    for f in need:
        cam.location = Vector(P[f]) * CM
        q = look_quat(P[f], T[f])
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        cam.rotation_quaternion = q
        cd.lens = L[f]
        cd.dof.focus_distance = float(F[f]) * CM
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.keyframe_insert("lens", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    return sc


def settings(sc, res: float, spp: int, blur: bool = True):
    import bpy
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", spp, True, 0.02
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 5, 3, 3, 0
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 4.0, False, False
    # с True Cycles на отдельных кадрах освещал тронувшийся чехол по старой позе — чёрный чехол мелькал белым
    sc.render.use_persistent_data = False
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = blur, 0.5
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = int(round(res * 100))
    sc.render.fps = FPS
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 40
    bpy.context.scene.render.threads_mode = "AUTO"


def render(film: dict, hdri: Path, frames: list[int], out: Path, res: float = 1.0, spp: int = 56,
           detail: float = 1.0) -> None:
    import bpy
    out.mkdir(parents=True, exist_ok=True)
    todo = [f for f in frames if not (out / f"f{f:04d}.png").exists()]
    if not todo:
        return
    case_look.brand_logo()
    sc = build(film, hdri, todo, detail)
    settings(sc, res, spp)
    for f in todo:
        t = time.time()
        sc.frame_set(f)
        sc.render.filepath = str(out / f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"кадр {f}: {time.time() - t:.0f} с", flush=True)


def get_hdri(path: Path) -> Path:
    if not path.exists():
        import urllib.request
        path.parent.mkdir(parents=True, exist_ok=True)
        for i in range(4):
            try:
                urllib.request.urlretrieve(HDRI, path)
                break
            except OSError as e:
                print(f"панорама неба не скачалась ({e}), попытка {i + 1}")
                time.sleep(5 * (i + 1))
        else:
            raise RuntimeError("нет панорамы неба")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("plan", "render"))
    ap.add_argument("--plan", default="work/film/plan.npz")
    ap.add_argument("--out", default="")
    ap.add_argument("--hdri", default="work/film/venice_sunset_1k.hdr")
    ap.add_argument("--part", default="1/1", help="i/n — каждый n-й кусок кадров")
    ap.add_argument("--frames", default="", help="a:b[:шаг] или список через запятую")
    ap.add_argument("--res", type=float, default=1.0)
    ap.add_argument("--spp", type=int, default=56)
    ap.add_argument("--detail", type=float, default=1.0)
    ap.add_argument("--beat", type=float, default=0.6153)
    ap.add_argument("--hold", type=float, default=4.9224)
    a = ap.parse_args()
    if a.cmd == "plan":
        fm = domino.film(beat=a.beat, hold=a.hold, fps=FPS)
        out = Path(a.out or a.plan)
        out.parent.mkdir(parents=True, exist_ok=True)
        domino.save(fm, out)
        case_look.brand_logo(out.with_name("plaire.png"))
        print(f"кадров {len(fm['pos'])}, щелчок {fm['click']} с, ударов {len(fm['events'])}, шаг {fm['step']:.2f} см")
        return 0
    film = domino.load(Path(a.plan))
    n = len(film["pos"])
    if a.frames:
        fr = (list(range(*[int(x) for x in a.frames.split(":")])) if ":" in a.frames
              else [int(x) for x in a.frames.split(",")])
    else:
        i, m = (int(x) for x in a.part.split("/"))
        fr = [f for f in range(n) if f * m // n == i - 1]
    render(film, get_hdri(Path(a.hdri)), [f for f in fr if 0 <= f < n], Path(a.out or "work/film/frames"), a.res, a.spp,
           a.detail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
