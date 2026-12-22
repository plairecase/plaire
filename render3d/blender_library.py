"""Библиотека 3D-кадров в Blender (этап E брифа движков; владелец 16.12: «делай улучшение 3D и библиотеку Blender»).

Фотореалистичные короткие планы чехла (Cycles, CPU, шумоподавление OpenImageDenoise) на светлой студийной площадке
в стиле сайта: тёплый бежевый фон-«циклорама», травертиновый подиум, мягкий ключевой свет, контровой, глубина
резкости. Рендер — workflow blender_library.yml (раз в неделю и вручную, только изменившиеся планы), готовые
планы — `_autoedit_state/3d_library/` на Диске; ежедневный монтаж берёт готовое (Blender на сервере без видеокарты
слишком долгий для утра).

Модель — GLB владельца (Plaire／3D, `*-open-rig.glb`: клип Open, время = угол / 100, 0–180°), чехол не генерируется
ИИ. Цвет реальных кадров не меняется — это отдельные 3D-планы; подстраивается только материал 3D (как в
check_models): оттенок / насыщенность / светлота кожи до ΔE2000 ≤ 3 к реальному кадру того же цвета.
Blender — GPL (рендеры можно использовать свободно); пакет `bpy` с PyPI, ставится при запуске.

Запуск: python -m render3d.blender_library --model case.glb --color cognac --shot turntable --out work/lib
         [--model2 black.glb] [--frames 75] [--samples 32] [--res 1080x1920] [--still 0.5] [--tune '{"value":0.7}']
         python -m render3d.blender_library calibrate --model case.glb --color cognac --real-lab 38,22,30
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

SHOTS = {
    # id: описание (в отчёт и для монтажа), длительность по умолчанию в кадрах (30 к/с)
    "turntable": ("чехол стоит на травертиновом подиуме и плавно поворачивается", 75),
    "open_reveal": ("чехол стоит на подиуме, створка открывается — видно окошко и ремешок внутри", 90),
    "light_sweep": ("световая полоса проходит по коже чехла, камера медленно наезжает", 75),
    "hero_push": ("чехол лежит под углом 3/4, камера наезжает с общего на крупный", 75),
    "float_spin": ("чехол парит над подиумом и делает пол-оборота, мягкая тень снизу", 75),
    "edge_reveal": ("чехол поворачивается с лица на ребро — видно, какой он тонкий", 75),
    "two_colours": ("оба цвета рядом на подиуме, камера медленно облетает", 75),
}
BG = (0.93, 0.84, 0.72)            # тёплый бежевый фон (палитра сайта: бумага / лён)
# подсветка фона (в студии — отдельный свет на бумагу): без неё AgX делал фон серым (195,193,191), а студийная
# бумага в реальных планах — тёплая (~222,211,201); 16.12 Claude-проверка: «планы не как одно место»
BG_GLOW = (1.0, 0.64, 0.36)
BG_GLOW_STRENGTH = 1.0
STONE = (0.86, 0.82, 0.76)         # травертин
CASE_H = 0.6                       # длинная сторона чехла в сцене, м (настоящий 8 см — масштаб для глубины резкости)
CAM_DIST = 3.6                     # чехол ≈ 55 % ширины кадра 9:16 (владелец 16.12: «слишком сильный зум»)
DEFAULT_TUNE = {"black": {"value": 0.35, "spec": 0.5}, "cognac": {"spec": 0.7}}
TWIN = "twin"                      # вместо пути к GLB: точный двойник чехла (case_v3, case_look)


def start_tune(model: str, color: str) -> dict:
    """Материал до подстройки: у двойника цвет уже снят с реальных кадров — только уровень блика."""
    d = DEFAULT_TUNE.get(color, {})
    return {k: v for k, v in d.items() if k == "spec"} if model == TWIN else dict(d)


def _ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def open_angles(shot: str, frames: int) -> list[float]:
    """Угол створки (°) по кадрам: открывается только в open_reveal (25 % держим закрытым → 80 % — 115°)."""
    if shot != "open_reveal":
        return [0.0] * frames
    return [115.0 * _ease((i / max(frames - 1, 1) - 0.25) / 0.55) for i in range(frames)]


def _reset():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import addon_utils
    addon_utils.enable("cycles", default_set=True)
    addon_utils.enable("io_scene_gltf2", default_set=True)


def _mat(name: str, color, rough: float = 0.6, noise: float = 0.0):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if noise:
        # лёгкая фактура камня/ткани (процедурный шум в рельеф), без текстур со стороны
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 60.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = noise
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _stage(plinth: bool = True, wide: bool = False) -> float:
    """Циклорама (пол, плавно переходящий в стену) и подиум; возвращает высоту верха подиума."""
    import bmesh
    import bpy
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "cyc"
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(floor.data)
    for v in bm.verts:
        v.co.x *= 14
        v.co.y *= 12
    bm.edges.ensure_lookup_table()
    back = [e for e in bm.edges if all(v.co.y > 5 for v in e.verts)][0]
    r = bmesh.ops.extrude_edge_only(bm, edges=[back])
    for v in [x for x in r["geom"] if isinstance(x, bmesh.types.BMVert)]:
        v.co.z += 10
    bmesh.update_edit_mesh(floor.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    floor.location.y = 2.0
    mod = floor.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments = 3.0, 24
    m_bg = _mat("bg", BG, 0.9, 0.02)
    b_bg = m_bg.node_tree.nodes["Principled BSDF"]
    b_bg.inputs["Emission Color"].default_value = (*BG_GLOW, 1)
    b_bg.inputs["Emission Strength"].default_value = BG_GLOW_STRENGTH
    floor.data.materials.append(m_bg)
    bpy.ops.object.shade_smooth()
    if not plinth:
        return 0.0
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=0.36, location=(0, 0, 0.18), vertices=128)
    p = bpy.context.object
    p.name = "plinth"
    if wide:
        p.scale = (1.7, 1.2, 1.0)
    bev = p.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.02, 6
    p.data.materials.append(_mat("stone", STONE, 0.75, 0.08))
    bpy.ops.object.shade_smooth()
    return 0.36


def _lights(warm: bool = True):
    import bpy

    def area(name, loc, rot, size, energy, color=(1, 1, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        L = bpy.context.object
        L.name = name
        L.data.size, L.data.energy, L.data.color = size, energy, color
        return L
    key = area("key", (-1.8, -2.0, 2.4), (math.radians(55), 0, math.radians(-40)), 1.8, 300,
               (1.0, 0.95, 0.88) if warm else (1, 1, 1))
    # заполняющий слабее ключевого в 5.5 раз (было 3.75): светотень по лицу чехла — объём, а не ровная заливка
    area("fill", (2.2, -1.7, 1.3), (math.radians(70), 0, math.radians(50)), 2.5, 55)
    area("rim", (0.7, 1.7, 1.9), (math.radians(-60), 0, math.radians(170)), 1.0, 200, (0.92, 0.95, 1.0))
    from render3d import lookdev
    lookdev.reflectors(1.6)                                 # блики предметной съёмки (кожа, магнит, фольга)
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (*BG, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
    return key


# ------------------------------------------------------------------ модель
def _anim_curves(id_) -> tuple[object, list]:
    """(action, F-кривые) анимации объекта / формы; клип из NLA делаем активным (импортёр glTF кладёт туда лишние)."""
    ad = getattr(id_, "animation_data", None)
    if ad is None:
        return None, []
    act = ad.action
    if act is None:
        for tr in ad.nla_tracks:
            st = next((s for s in tr.strips if s.action), None)
            if st:
                act = st.action
                break
        if act is None:
            return None, []
        for tr in ad.nla_tracks:
            tr.mute = True
        ad.action = act
    curves = []
    try:                                                    # Blender 4.4+: «слоты» действий
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        cb = action_get_channelbag_for_slot(act, ad.action_slot)
        curves = list(cb.fcurves) if cb else []
    except ImportError:
        curves = list(getattr(act, "fcurves", []))
    return act, curves


def retime_open(objs, angles: list[float]) -> int:
    """Клип Open (0–180° на всю длину клипа) → угол створки по кадрам плана; без рига — 0 кривых."""
    ids = []
    for o in objs:
        ids.append(o)
        sk = getattr(getattr(o, "data", None), "shape_keys", None)
        if sk is not None:
            ids.append(sk)
    n = 0
    for id_ in ids:
        act, curves = _anim_curves(id_)
        if not curves:
            continue
        f0, f1 = act.frame_range
        for fc in curves:
            vals = [fc.evaluate(f0 + (f1 - f0) * min(max(a, 0.0), 180.0) / 180.0) for a in angles]
            kps = fc.keyframe_points
            kps.clear()
            kps.add(len(vals))
            for i, v in enumerate(vals):
                kps[i].co = (i + 1, v)
                kps[i].interpolation = "LINEAR"
            fc.update()
            n += 1
    return n


def tune_materials(objs, tune: dict) -> int:
    """Подстройка кожи 3D (не реальных кадров): оттенок (°), насыщенность ×, светлота ×, roughness.

    Металл (магнит) и «окно» не трогаем. Цвет из текстуры — через узел Hue/Saturation/Value перед BSDF.
    """
    import colorsys
    hue, sat, val = float(tune.get("hue", 0.0)), float(tune.get("sat", 1.0)), float(tune.get("value", 1.0))
    rough = tune.get("roughness")
    spec = tune.get("spec")                                  # × «Specular IOR Level»: блик светлой студии на коже
    n, seen = 0, set()
    for o in objs:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not m or not m.use_nodes or m.name in seen:
                continue
            seen.add(m.name)
            nt = m.node_tree
            b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
            if b is None or b.inputs["Metallic"].default_value > 0.5 or "window" in m.name.lower():
                continue
            if rough is not None and not b.inputs["Roughness"].is_linked:
                b.inputs["Roughness"].default_value = float(rough)
            if spec is not None:
                si = b.inputs.get("Specular IOR Level") or b.inputs.get("Specular")
                if si is not None and not si.is_linked:
                    si.default_value = 0.5 * float(spec)
            if abs(hue) < 0.05 and abs(sat - 1) < 1e-3 and abs(val - 1) < 1e-3:
                continue
            bc = b.inputs["Base Color"]
            if bc.is_linked:
                src = bc.links[0].from_socket
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Hue"].default_value = (0.5 + hue / 360.0) % 1.0
                hsv.inputs["Saturation"].default_value = sat
                hsv.inputs["Value"].default_value = val
                nt.links.new(src, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], bc)
            else:
                c = bc.default_value
                h, s, v = colorsys.rgb_to_hsv(c[0], c[1], c[2])
                r, g, bl = colorsys.hsv_to_rgb((h + hue / 360.0) % 1.0, min(s * sat, 1.0), v * val)
                bc.default_value = (r, g, bl, 1)
            n += 1
    return n


def _world_box(objs):
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type != "MESH":
            continue
        e = o.evaluated_get(dg)
        pts += [e.matrix_world @ Vector(c) for c in e.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def import_case(path: str, color: str, angles: list[float], tune: dict | None = None):
    """GLB → держатель (его и анимируем) → ориентация (масштаб, тонкая ось к камере, длинная — вверх) → модель.

    Возвращает (держатель, толщина в сцене, объекты модели, число кривых рига).
    """
    import bpy
    from mathutils import Matrix
    if path == TWIN:
        from render3d import case_look
        return case_look.library_case(color, angles, tune, CASE_H, DEFAULT_TUNE[color]["spec"])
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    rig = retime_open(objs, angles)
    bpy.context.scene.frame_set(1)
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    mn, mx = _world_box(objs)
    size, ctr = mx - mn, (mn + mx) / 2
    for o in roots:
        o.location -= ctr
    bpy.ops.object.empty_add(location=(0, 0, 0))
    orient = bpy.context.object
    orient.name = f"orient_{color}"
    for o in roots:
        o.parent = orient
    order = sorted(range(3), key=lambda i: size[i])          # тонкая, средняя, длинная
    thin, mid, long_ = order
    R = Matrix.Identity(3)
    for src, dst in ((mid, 0), (thin, 1), (long_, 2)):
        for j in range(3):
            R[dst][j] = 1.0 if j == src else 0.0
    if R.determinant() < 0:
        R[0] = -R[0]
    s = CASE_H / size[long_]
    orient.matrix_world = Matrix.Diagonal((s, s, s, 1.0)) @ R.to_4x4()
    bpy.ops.object.empty_add(location=(0, 0, 0))
    holder = bpy.context.object
    holder.name = f"case_{color}"
    orient.parent = holder
    t = dict(DEFAULT_TUNE.get(color, {}))
    t.update(tune or {})
    tune_materials(objs, t)
    from render3d import lookdev
    ld = lookdev.apply(objs, color, scale=s)               # отлив, покрытие, полость, кромки, фольга, никель
    print(f"  лукдев {color}: {ld}", flush=True)
    bpy.context.view_layer.update()
    return holder, size[thin] * s, objs, rig


def _camera(loc, target, lens=75, fstop=2.8):
    import bpy
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    bpy.ops.object.empty_add(location=target)
    tgt = bpy.context.object
    tgt.name = "target"
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    cam.data.dof.focus_object = tgt
    bpy.context.scene.camera = cam
    return cam, tgt


def _key(obj, attr, frame, value):
    setattr(obj, attr, value)
    obj.keyframe_insert(data_path=attr, frame=frame)


def _fit_end(cam, tgt, objs, frame: int, zmid: float, fill: float = 0.74):
    """Камера в последнем кадре: чехол (с открытой створкой) занимает не больше fill ширины кадра 9:16."""
    import bpy
    sc = bpy.context.scene
    sc.frame_set(frame)
    bpy.context.view_layer.update()
    mn, mx = _world_box(objs)
    w = max(mx.x - mn.x, (mx.z - mn.z) * 9 / 16 / 0.9)
    half = math.atan(18.0 * 9 / 16 / cam.data.lens)                 # сенсор 36 мм по высоте кадра 9:16
    d = max(CAM_DIST * 0.9, w / fill / (2 * math.tan(half)) + max(0.0, -mn.y))
    cx = (mn.x + mx.x) / 2
    _key(cam, "location", frame, (cx, -d, zmid + 0.4 * d / CAM_DIST))
    _key(tgt, "location", frame, (cx, 0, zmid))
    sc.frame_set(1)


def _sit(holder, objs, top: float, gap: float = 0.0):
    """Опустить чехол так, чтобы низ касался подиума (в кадре 1)."""
    import bpy
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    mn, _ = _world_box(objs)
    holder.location.z += top + gap - mn.z
    bpy.context.view_layer.update()
    return holder.location.z


def build(shot: str, model: str, color: str, frames: int, model2: str | None = None, tune: dict | None = None,
          tune2: dict | None = None, transparent: bool = False):
    import bpy
    _reset()
    sc = bpy.context.scene
    sc.render.fps = 30
    angles = open_angles(shot, frames)
    top = _stage(plinth=shot != "hero_push", wide=shot == "two_colours")
    _lights()
    case, thick, objs, rig = import_case(model, color, angles, tune)
    sc.frame_start, sc.frame_end = 1, frames                # импортёр glTF мог поменять диапазон
    case.location = (0, 0, 0)
    zc = _sit(case, objs, top) - 0.0                        # центр чехла по высоте
    zmid = zc                                               # holder в центре модели → середина чехла
    cam, tgt = _camera((0, -CAM_DIST, zmid + 0.4), (0, 0, zmid))
    F = frames
    rz = case.rotation_euler
    if shot == "turntable":
        for f, a in ((1, -30), (F, 30)):
            _key(case, "rotation_euler", f, (rz.x, rz.y, math.radians(a)))
    elif shot == "open_reveal":
        # 3/4: створка (петля слева) открывается к зрителю — видно окошко и ремешок; камера в конце сама
        # отъезжает и сдвигается так, чтобы открытый чехол целиком был в кадре (16.12: створка уходила за край)
        for f, a in ((1, 24), (F, 16)):
            _key(case, "rotation_euler", f, (rz.x, rz.y, math.radians(a)))
        _key(cam, "location", 1, (0, -CAM_DIST, zmid + 0.4))
        _key(tgt, "location", 1, (0, 0, zmid))
        _fit_end(cam, tgt, objs, F, zmid)
    elif shot == "light_sweep":
        # «край → заполнение» (Apple): чехол в полутьме под контровым, световая полоса проходит слева направо,
        # следом разгорается основной свет. Полоса видна бликом на коже, свет — на фоне
        bpy.ops.object.light_add(type="AREA", location=(-1.4, -1.5, zmid + 0.3))
        bar = bpy.context.object
        bar.data.shape, bar.data.size, bar.data.size_y, bar.data.energy = "RECTANGLE", 0.08, 1.8, 140
        bar.data.color = (1.0, 0.97, 0.92)
        bar.data.spread = math.radians(7)                  # «сотовая решётка»: узкий луч — полоса света, а не заливка
        bar.rotation_euler = (math.radians(80), 0, 0)
        _key(bar, "location", 1, (-1.4, -1.5, zmid + 0.3))
        _key(bar, "location", int(F * 0.8), (1.4, -1.5, zmid + 0.3))
        for name in ("key", "fill"):
            L = bpy.data.objects[name].data
            full = L.energy
            for f, k in ((1, 0.08), (int(F * 0.3), 0.12), (int(F * 0.85), 1.0)):
                L.energy = full * k
                L.keyframe_insert("energy", frame=f)
        bgs = sc.world.node_tree.nodes["Background"].inputs["Strength"]
        glow = bpy.data.materials["bg"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for f, v in ((1, 0.05), (int(F * 0.3), 0.07), (int(F * 0.85), 0.25)):
            bgs.default_value = v
            bgs.keyframe_insert("default_value", frame=f)
            glow.default_value = BG_GLOW_STRENGTH * v / 0.25          # фон разгорается вместе со светом
            glow.keyframe_insert("default_value", frame=f)
        _key(case, "rotation_euler", 1, (rz.x, rz.y, math.radians(-14)))
        _key(case, "rotation_euler", F, (rz.x, rz.y, math.radians(-6)))
        _key(cam, "location", 1, (0, -CAM_DIST, zmid + 0.4))
        _key(cam, "location", F, (0, -CAM_DIST * 0.9, zmid + 0.34))
    elif shot == "hero_push":
        case.rotation_euler = (math.radians(-90), 0, math.radians(-32))   # лежит лицом вверх, под углом
        case.location = (0, 0, 0)
        bpy.context.view_layer.update()
        _sit(case, objs, 0.0, 0.001)
        tgt.location = (0, 0, case.location.z)
        _key(cam, "location", 1, (0, -2.6, 2.1))
        _key(cam, "location", F, (0, -1.7, 1.3))
    elif shot == "float_spin":
        z1 = case.location.z + 0.14
        # пол-оборота «к герою»: с 3/4 справа до 3/4 слева (16.12: ±90° — половину плана чехол стоял ребром)
        for f, a, dz in ((1, -55, 0.0), (F // 2, -8, 0.03), (F, 30, 0.0)):
            _key(case, "rotation_euler", f, (rz.x, rz.y, math.radians(a)))
            _key(case, "location", f, (0, 0, z1 + dz))
        tgt.location.z = z1
    elif shot == "edge_reveal":
        for f, a in ((1, 0), (int(F * 0.75), 90), (F, 90)):
            _key(case, "rotation_euler", f, (rz.x, rz.y, math.radians(a)))
    elif shot == "two_colours" and model2:
        other = "black" if color == "cognac" else "cognac"
        c2, _, objs2, _ = import_case(model2, other, angles, tune2)
        sc.frame_start, sc.frame_end = 1, frames
        # 9:16 узкий: ставим «лесенкой» (один ближе, другой глубже), иначе оба режутся краями кадра
        case.location.x, case.location.y = -0.2, -0.12
        case.rotation_euler.z = math.radians(18)
        c2.location = (0.22, 0.22, 0)
        c2.rotation_euler.z = math.radians(-16)
        _sit(c2, objs2, top)
        for f, x in ((1, -0.45), (F, 0.45)):
            _key(cam, "location", f, (x, -CAM_DIST * 1.2, zmid + 0.5))
    if transparent:
        sc.render.film_transparent = True
        for n in ("cyc", "plinth"):
            o = bpy.data.objects.get(n)
            if o:
                o.hide_render = True
    sc.frame_set(1)
    return sc, {"rig_curves": rig, "thickness": round(thick, 4)}


def render(sc, out: Path, samples: int, res: tuple[int, int], still: float | None = None,
           part: tuple[int, int] | None = None) -> list[Path]:
    """part = (номер, всего): кадры делятся на куски для параллельных заданий GitHub Actions."""
    import bpy
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    # светлая матовая студия: хватает 4 отскоков (2 диффузных, 3 бликовых), без каустик — кадр ~в 1.5 раза быстрее
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces = 4, 2, 3
    sc.cycles.transmission_bounces, sc.cycles.volume_bounces, sc.cycles.transparent_max_bounces = 2, 0, 4
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    # сцену между кадрами не переиспользуем: тронувшийся чехол на отдельных кадрах освещался по старой позе
    # (чёрный мелькал белым, 22.12); пересборка — секунды на кадр
    sc.render.use_persistent_data = False
    from render3d import lookdev
    lookdev.motion_blur(sc)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if sc.render.film_transparent else "RGB"
    sc.view_settings.view_transform = "AgX"
    looks = [x.identifier for x in sc.view_settings.bl_rna.properties["look"].enum_items]
    sc.view_settings.look = next((x for x in looks if x.endswith("Base Contrast")), "None")
    out.mkdir(parents=True, exist_ok=True)
    frames = [max(1, round(still * sc.frame_end))] if still is not None else list(range(sc.frame_start, sc.frame_end + 1))
    if part and still is None:
        k, n = part
        frames = frames[k::n]                                   # вперемешку: куски одинаковые по сложности
    paths = []
    for f in frames:
        sc.frame_set(f)
        p = out / f"f{f:04d}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    return paths


# ------------------------------------------------------------------ цвет 3D к реальному кадру (как check_models)
def case_lab(png: Path):
    """Средний Lab кожи на кадре с прозрачным фоном: центральная половина чехла (как mean_lab_real у реального)."""
    import cv2
    import numpy as np
    im = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
    a = im[..., 3] > 250
    a = cv2.erode(a.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    ys, xs = np.nonzero(a)
    if len(xs) < 50:
        return None
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    box = np.zeros_like(a)
    box[int(cy - h * 0.25):int(cy + h * 0.25), int(cx - w * 0.25):int(cx + w * 0.25)] = True
    m = a & box
    lab = cv2.cvtColor(im[..., :3].astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)
    return lab[m].mean(0)


def next_tune(t: dict, real, got) -> dict:
    """Шаг подстройки: светлота — по L (линейный свет ~ ((L+16)/116)^3), насыщенность — по хроме, оттенок — по углу a/b."""
    t = dict(t)
    real, got = [float(x) for x in real], [float(x) for x in got]
    ratio = min(max(((real[0] + 16) / max(got[0] + 16, 1)) ** 3, 0.5), 1.6)
    if ratio < 1:
        # 3D светлее: темнее кожа и слабее блик светлой студии (16.12: чёрный упирался в value 0.25 и оставался
        # серым — серость давал блик, а не цвет кожи)
        t["value"] = round(min(max(t.get("value", 1.0) * ratio ** 0.6, 0.08), 2.5), 3)
        t["spec"] = round(min(max(t.get("spec", 1.0) * ratio ** 0.4, 0.15), 1.0), 3)
    else:
        t["value"] = round(min(max(t.get("value", 1.0) * ratio, 0.08), 2.5), 3)
    cr, cg = math.hypot(real[1], real[2]), math.hypot(got[1], got[2])
    if cr > 8 and cg > 4:
        t["sat"] = round(min(max(t.get("sat", 1.0) * min(max(cr / cg, 0.75), 1.35), 0.4), 2.0), 3)
        hr, hg = math.degrees(math.atan2(real[2], real[1])), math.degrees(math.atan2(got[2], got[1]))
        dh = (hr - hg + 180) % 360 - 180
        t["hue"] = round(min(max(t.get("hue", 0.0) + 0.8 * dh, -30.0), 30.0), 2)
    return t


def calibrate(model: str, color: str, real_lab, out: Path, tries: int = 5, target: float = 3.0) -> dict:
    """Подбор материала 3D под реальный кадр: рендер 3/4 без фона → ΔE2000 → шаг; лучшая попытка."""
    from render3d.check_models import delta_e2000
    t = start_tune(model, color)
    best = None
    log = []
    for i in range(tries):
        sc, _ = build("turntable", model, color, 75, tune=t, transparent=True)
        p = render(sc, out / f"cal_{color}_{i}", 16, (360, 640), still=0.35)[0]
        got = case_lab(p)
        got = None if got is None else [float(x) for x in got]
        if got is None:
            log.append({"try": i + 1, "tune": t, "error": "чехол не виден"})
            break
        de = round(float(delta_e2000(real_lab, got)), 2)
        log.append({"try": i + 1, "tune": t, "dE": de, "lab3d": [round(float(x), 1) for x in got]})
        if best is None or de < best[0]:
            best = (de, t)
        if de <= target:
            break
        t = next_tune(t, real_lab, got)
    return {"tune": best[1] if best else t, "dE": best[0] if best else None, "log": log}


def main(argv=None) -> int:
    import sys
    import time
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["calibrate"]:
        ap = argparse.ArgumentParser()
        ap.add_argument("--model", required=True)
        ap.add_argument("--color", required=True, choices=["cognac", "black"])
        ap.add_argument("--real-lab", required=True, help="L,a,b реального кадра (OpenCV Lab, float)")
        ap.add_argument("--out", type=Path, default=Path("work/bl_cal"))
        ap.add_argument("--json", type=Path)
        a = ap.parse_args(argv[1:])
        real = [float(x) for x in a.real_lab.split(",")]
        res = calibrate(a.model, a.color, real, a.out)
        print(json.dumps(res, ensure_ascii=False), flush=True)
        if a.json:
            a.json.write_text(json.dumps(res, ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--model2")
    ap.add_argument("--color", required=True, choices=["cognac", "black"])
    ap.add_argument("--shot", required=True, choices=list(SHOTS))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--frames", type=int)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--still", type=float, help="только один кадр (доля длительности) — для проверки")
    ap.add_argument("--tune", default="{}", help="JSON подстройки материала (из calibrate)")
    ap.add_argument("--tune2", default="{}", help="то же для второго цвета (two_colours)")
    ap.add_argument("--part", default="", help="кусок кадров k/n (0/3, 1/3, 2/3) для параллельного рендера")
    a = ap.parse_args(argv)
    t0 = time.time()
    sc, info = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1], a.model2,
                     json.loads(a.tune or "{}"), json.loads(a.tune2 or "{}"))
    print(f"  сцена {a.shot}/{a.color}: риг — {info['rig_curves']} кривых, толщина {info['thickness']} м", flush=True)
    w, h = (int(x) for x in a.res.split("x"))
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    paths = render(sc, a.out, a.samples, (w, h), a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
