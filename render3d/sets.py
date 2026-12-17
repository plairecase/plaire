"""Студийная декорация для 3D-сцен без фона (владелец 17.12: «фон у 3D сцен пустой, добавь красивые детали как в
reference»). В Reference продукт стоит не на плоской заливке, а в пространстве: подиум, стена со светом и тенями,
предметы на втором плане в расфокусе (банки Monster на белой циклораме, Sauvage на камне, AirPods в дымке).

Декорация в цвет поля бренда (FIELDS — те же пары «поле / текст», что у монтажа): циклорама (пол плавно переходит в
стену), подиум, под которым чехол садится или над которым парит, низкая ступень подиума и арка на втором плане (тон
в тон, темнее — рамка для чехла и глубина), пятно света на стене за чехлом, мягкие косые тени жалюзи (свет из окна).

Два прохода одной сцены, один и тот же свет и камера:
* клип (webm с альфой) — только чехол; декорация — ловушка тени (тень и затенение от чехла на подиуме и стене),
  сама невидима, свет и тени жалюзи не ловит;
* «плита» (один кадр JPG на план и вариант поля) — декорация без чехла, камера шире в OVERSCAN раз (монтаж двигает
  и масштабирует сцену вместе с чехлом — края не открываются). Камера в планах без фона стоит — кадра хватает.

Монтаж кладёт плиту вместо заливки поля, крупное слово — между плитой и чехлом (как раньше «текст за чехлом»).
Чехол не генерируется и не меняется; цвет реальных кадров не трогается — это 3D-декорация.
"""
from __future__ import annotations

import math

# (поле, центр поля, текст) — два варианта под цвет чехла; монтаж берёт вариант по id сценария (planner/hybrid.py)
FIELDS = {
    "cognac": (("#E7E2DA", "#F5F4F0", "#121212"), ("#BAAC9B", "#D2C7BA", "#121212")),
    # на тане — тёмный текст (светлый на нём ~2.7:1, не читается), на коньячном — светлый (~8:1)
    "black": (("#C27F61", "#D69A7E", "#121212"), ("#7D3617", "#9B4A27", "#F5F4F0")),
}
OVERSCAN = 1.8                    # плита шире кадра: сцена финала сдвигается на 300 px и сжимается до 0.82
PLATE_RES = (1620, 2880)          # плита показывается в 1.8 раза больше кадра 1080×1920 — фон в расфокусе
PLATE_SAMPLES = 32                # + OIDN: плита неподвижна и матовая (96 — 20 мин на задание CI)
HOVER = 0.14                      # cut_float: чехол парит над подиумом (м сцены; чехол 0.6 м)
WALL_Y = 2.3                      # стена циклорамы за чехлом
INKS = ("#121212", "#F5F4F0")


def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin_srgb(c: float) -> float:
    c = max(c, 0.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def rel_lum(rgb) -> float:
    r, g, b = (srgb_lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def pick_ink(bg_rgb) -> str:
    """Тёмный или светлый текст — что контрастнее на средней яркости зоны текста плиты."""
    return max(INKS, key=lambda h: contrast(hex_rgb(h), bg_rgb))


def tones(field_hex: str) -> dict:
    """Цвета декорации из цвета поля (линейный RGB): стена — само поле, арка — темнее, подиум — светлее и теплее."""
    base = [srgb_lin(x) for x in hex_rgb(field_hex)]
    warm = (1.0, 0.93, 0.84)
    return {
        "wall": tuple(base),
        "arch": tuple(x * 0.62 for x in base),
        "podium": tuple(min(0.85, x * 0.8 + 0.2 * w * max(base)) for x, w in zip(base, warm)),
        "step": tuple(x * 0.82 for x in base),
    }


# ------------------------------------------------------------------ Blender
def _mat(name: str, color, rough: float = 0.85, bump: float = 0.0, pores: float = 0.0):
    """Матовая штукатурка / камень: лёгкий рельеф шумом, поры травертина (Voronoi) — процедурно, без текстур."""
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    spec = b.inputs.get("Specular IOR Level")
    if spec is not None:
        spec.default_value = 0.25
    if bump or pores:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = max(bump, pores)
        h = None
        if bump:
            n = nt.nodes.new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = 9.0
            n.inputs["Detail"].default_value = 8.0
            nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
            h = n.outputs["Fac"]
        if pores:
            v = nt.nodes.new("ShaderNodeTexVoronoi")
            v.inputs["Scale"].default_value = 38.0
            nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 0.07
            mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = -1.0, 0.0
            nt.links.new(v.outputs["Distance"], mr.inputs["Value"])
            if h is None:
                h = mr.outputs["Result"]
            else:
                add = nt.nodes.new("ShaderNodeMath")
                add.operation = "ADD"
                nt.links.new(h, add.inputs[0])
                nt.links.new(mr.outputs["Result"], add.inputs[1])
                h = add.outputs[0]
            # поры чуть темнее
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mr2 = nt.nodes.new("ShaderNodeMapRange")
            mr2.inputs["From Min"].default_value, mr2.inputs["From Max"].default_value = 0.0, 0.05
            mr2.inputs["To Min"].default_value, mr2.inputs["To Max"].default_value = 0.35, 0.0
            nt.links.new(v.outputs["Distance"], mr2.inputs["Value"])
            nt.links.new(mr2.outputs["Result"], mix.inputs["Factor"])
            mix.inputs["A"].default_value = (*color, 1)
            mix.inputs["B"].default_value = (*(c * 0.7 for c in color), 1)
            nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        nt.links.new(h, bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _cyc(z_floor: float, color):
    """Циклорама: пол → плавный изгиб → стена на WALL_Y."""
    import bmesh
    import bpy
    me = bpy.data.meshes.new("cyc")
    bm = bmesh.new()
    prof = []                                               # профиль (y, z): пол, дуга радиуса R, стена
    R = 1.1
    y0 = WALL_Y - R
    for y in (-6.0, -2.0, y0 - 1.0):
        prof.append((y, z_floor))
    for k in range(13):
        a = math.radians(90 * k / 12)
        prof.append((y0 + R * math.sin(a), z_floor + R * (1 - math.cos(a))))
    for z in (z_floor + R + 1.0, z_floor + 8.0):
        prof.append((WALL_Y, z))
    xs = (-7.0, 7.0)
    rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in xs]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("cyc", me)
    bpy.context.scene.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    if hasattr(me, "shade_smooth"):
        me.shade_smooth()
    o.data.materials.append(_mat("set_wall", color, 0.92, bump=0.015))
    return o


def _cylinder(name, r, z0, z1, loc_xy, color, pores=0.0, bump=0.0, bevel=0.012):
    import bpy
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=z1 - z0, location=(loc_xy[0], loc_xy[1], (z0 + z1) / 2),
                                        vertices=160)
    o = bpy.context.object
    o.name = name
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = bevel, 5
    m.limit_method = "ANGLE"
    o.data.materials.append(_mat(f"set_{name}", color, 0.8, bump=bump, pores=pores))
    bpy.ops.object.shade_smooth()
    return o


def _arch(name, x, y, w, h, z0, thick, color):
    """Арка: плита с полукруглым верхом (как ниши и арки в предметной съёмке косметики)."""
    import bmesh
    import bpy
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    r = w / 2
    pts = [(-r, 0.0), (r, 0.0)]
    pts += [(r * math.cos(math.radians(a)), h - r + r * math.sin(math.radians(a))) for a in range(0, 181, 6)]
    # контур: низ слева → низ справа → дуга справа налево
    outline = [(-r, 0.0), (r, 0.0)] + pts[2:]
    vs = [bm.verts.new((px, 0.0, pz)) for px, pz in outline]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += thick
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = (x, y, z0)
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = 0.01, 4
    m.limit_method = "ANGLE"
    o.data.materials.append(_mat(f"set_{name}", color, 0.9, bump=0.012))
    return o


def build(shot: str, field_hex: str, case_bottom: float, key_loc=(-1.8, -2.0, 2.4)) -> dict:
    """Декорация под план. case_bottom — низ чехла в покое (z): подиум под ним (cut_float — ниже на HOVER).
    key_loc — где ключевой свет чехла: свой ключевой у декорации там же, тень чехла на подиуме с той же стороны."""
    import bpy
    t = tones(field_hex)
    top = case_bottom - (HOVER if shot == "cut_float" else 0.0)
    z_floor = top - 0.62
    objs = [_cyc(z_floor, t["wall"])]
    objs.append(_cylinder("podium", 0.4, z_floor, top, (0.0, 0.08), t["podium"], pores=0.35, bump=0.04))
    objs.append(_cylinder("step", 0.3, z_floor, z_floor + 0.3, (0.52, 0.62), t["step"], bump=0.02))
    objs.append(_arch("arch", -0.06, 1.35, 0.84, 1.78, z_floor, 0.08, t["arch"]))
    # шар на низкой ступени справа — предмет второго плана в расфокусе (как в предметной съёмке Reference)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(0.5, 0.6, z_floor + 0.4), segments=96, ring_count=48)
    sp = bpy.context.object
    sp.name = "sphere"
    sp.data.materials.append(_mat("set_sphere", t["arch"], 0.45))
    bpy.ops.object.shade_smooth()
    objs.append(sp)
    col = bpy.data.collections.new("set")
    for o in objs:
        col.objects.link(o)
    lights = _set_lights(objs, z_floor, key_loc)
    return {"objs": objs, "lights": lights["lights"], "slats": lights["slats"], "solid": lights["solid"],
            "sun_block": lights["sun_block"], "top": top, "floor": z_floor}


SET_WINDOW = 380.0                # Вт: большое окно слева — мягкий дневной свет на чехол и декорацию
SET_SUN = 5.0                     # Вт/м²: солнце (пятно на чехле и подиуме, полосы жалюзи на стене)
SUN_DIR = (0.7, 0.5, -0.5)        # куда идёт солнце: слева спереди сверху (≈ 30° над горизонтом)
WINDOW_LOC = (-2.5, -0.9, 1.9)    # над полом: окно слева чуть спереди, выше чехла
WINDOW_SIZE = (2.2, 2.8)          # ширина × высота проёма, м сцены (чехол 0.6 м)
DAYLIGHT = (0.97, 0.98, 1.0)      # небо в окне — нейтрально-холодный
SUNLIGHT = (1.0, 0.9, 0.78)       # солнце — тёплое
WORLD = ((0.62, 0.56, 0.5), 0.35)  # отражённый от комнаты свет: тёплый, слабый


def _set_lights(objs, z_floor: float, key_loc) -> dict:
    from mathutils import Matrix, Vector
    """Естественный свет (владелец 17.12: «освещение пустое, нужно естественное»): один свет на всю сцену — и на
    чехол, и на декорацию, как в комнате. Большое окно слева — мягкий дневной свет с падением яркости слева
    направо и мягкой тенью чехла на подиуме; солнце сквозь жалюзи — тёплые косые полосы на чехле, подиуме, стене;
    отражённый от стен свет (GI) и слабый свет комнаты (мир). Студийных софтбоксов, отражателей и кромочных
    полос нет. key_loc не используется (совместимость)."""
    import bpy

    def aim(L, loc):
        bpy.ops.object.empty_add(location=loc)
        e = bpy.context.object
        e.name = f"{L.name}_aim"
        c = L.constraints.new("TRACK_TO")
        c.target = e
        c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    out = []
    wx, wy, wz = WINDOW_LOC
    bpy.ops.object.light_add(type="AREA", location=(wx, wy, z_floor + wz))
    win = bpy.context.object
    win.name = "set_window"
    win.data.shape = "RECTANGLE"
    win.data.size, win.data.size_y = WINDOW_SIZE
    win.data.energy, win.data.color = SET_WINDOW, DAYLIGHT
    aim(win, (0.0, 0.25, z_floor + 0.75))
    out.append(win)
    # солнце сквозь окно с жалюзи слева спереди сверху: чехол, подиум, арка и стена — в косых полосах света,
    # чёткая тень чехла на подиуме и ступени
    sun_dir = Vector(SUN_DIR).normalized()                  # куда идёт свет
    bpy.ops.object.light_add(type="SUN", location=(-3.0, -1.0, z_floor + 4.0))
    sun = bpy.context.object
    sun.name = "set_sun"
    sun.data.energy, sun.data.angle, sun.data.color = SET_SUN, math.radians(1.2), SUNLIGHT
    sun.rotation_euler = (-sun_dir).to_track_quat("Z", "Y").to_euler()
    out.append(sun)
    case_at = Vector((0.0, 0.0, z_floor + 0.95))            # середина чехла (на подиуме)
    wall_at = Vector((0.35, WALL_Y, z_floor + 1.3))         # куда на стене ложатся полосы жалюзи
    C = (case_at + wall_at) / 2 - sun_dir * 3.0             # окно — плоскость поперёк луча
    side = sun_dir.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(sun_dir).normalized()
    rot = math.radians(22)                                  # планки наклонены — полосы косые
    across = (up * math.cos(rot) + side * math.sin(rot)).normalized()
    along = (side * math.cos(rot) - up * math.sin(rot)).normalized()

    def uv(P):
        return (P - C).dot(along), (P - C).dot(across)
    (uc, vc), (uw, vw) = uv(case_at), uv(wall_at)
    pu, pv = 0.6, 0.62                                      # запас проёма вокруг чехла и полос
    u0, u1 = min(uc, uw) - pu, max(uc, uw) + pu
    v0, v1 = min(vc, vw) - pv, max(vc, vw) + pv
    occ = []

    def board(u, v, su, sv, name):
        """Плоская доска с центром (u, v) в плоскости окна: su вдоль along, sv вдоль across (нормаль — по лучу)."""
        center = C + along * u + across * v
        bpy.ops.mesh.primitive_plane_add(size=1, location=center)
        b_ = bpy.context.object
        b_.name = name
        n = along.cross(across).normalized()
        m = Matrix((along, across, n)).transposed()
        b_.matrix_world = Matrix.Translation(center) @ m.to_4x4() @ Matrix.Diagonal((su, sv, 1.0, 1.0))
        b_.visible_camera = b_.visible_glossy = b_.visible_diffuse = False
        occ.append(b_)
    # рама: четыре широкие доски вокруг проёма (за ними — тень, солнце только в окне)
    big, um, vm, wu, wv = 6.0, (u0 + u1) / 2, (v0 + v1) / 2, u1 - u0, v1 - v0
    board(um, v1 + big / 2, wu + 2 * big, big, "win_top")
    board(um, v0 - big / 2, wu + 2 * big, big, "win_bottom")
    board(u1 + big / 2, vm, big, wv, "win_right")
    board(u0 - big / 2, vm, big, wv, "win_left")
    # жалюзи на всё окно: шаг 9 см, планка 5 см — солнце ложится полосами на чехол, подиум и стену, как в комнате
    # (вариант «жалюзи только на стену» оставлял чехол в ровном пятне — снова «пустой» студийный свет)
    for k_ in range(int((v1 - v0) / 0.09)):
        board(um, v0 + 0.045 + k_ * 0.09, wu, 0.05, f"slat_{k_}")
    # тени солнца: рама с планками, декорация и чехол (его добавляет link_case_lights)
    sun_block = bpy.data.collections.new("set_sun_block")
    for o in occ + list(objs):
        sun_block.objects.link(o)
    sun.light_linking.blocker_collection = sun_block
    # окно с дневным светом — по другую сторону рамы солнца: рама его не затеняет, тени — от декорации и чехла
    solid = bpy.data.collections.new("set_solid")
    for o in objs:
        solid.objects.link(o)
    win.light_linking.blocker_collection = solid
    w = bpy.context.scene.world
    if w is not None and w.use_nodes and "Background" in w.node_tree.nodes:
        bg = w.node_tree.nodes["Background"].inputs
        bg["Color"].default_value = (*WORLD[0], 1)
        bg["Strength"].default_value = WORLD[1]
    return {"lights": out, "slats": occ, "solid": solid, "sun_block": sun_block}


def link_case_lights(sc, case_objs, set_: dict) -> None:
    """Естественный свет: студийные источники пакета (ключевой, заполняющий, контровой, отражатели) убираются —
    чехол освещают окно, солнце и отражённый от декорации свет. Чехол отбрасывает тени от окна и солнца."""
    import bpy
    for o in case_objs:
        if o.type == "MESH":
            set_["solid"].objects.link(o)
            set_["sun_block"].objects.link(o)
    for o in list(sc.objects):
        if (o.type == "LIGHT" and not o.name.startswith("set_")) or o.name.startswith("refl_"):
            bpy.data.objects.remove(o, do_unlink=True)


def case_pass(set_: dict) -> None:
    """Клип: декорация и рама окна — ловушки тени (сами невидимы): свет на чехле тот же, что в плите (отражения
    стен, тени декорации), а в альфу попадает только тень чехла — тень рамы и декорации уже есть в плите и
    не удваивается (у ловушек она есть в обоих членах отношения)."""
    for o in set_["objs"] + set_["slats"]:
        o.is_shadow_catcher = True
        o.visible_shadow = True


def plate_pass(sc, set_: dict, case_objs) -> None:
    """Плита: декорация без чехла, весь свет, камера шире в OVERSCAN раз, фон непрозрачный."""
    for o in case_objs:
        o.hide_render = True
    for o in set_["objs"] + set_["slats"]:
        o.is_shadow_catcher = False
        o.visible_shadow = True
    for L in set_["lights"]:
        L.hide_render = False
    sc.render.film_transparent = False
    cam = sc.camera.data
    cam.sensor_fit = "AUTO"
    cam.sensor_width = cam.sensor_width * OVERSCAN


def text_zone_rgb(jpg) -> tuple[float, float, float]:
    """Средний цвет (sRGB 0–1) зоны крупного текста на плите: кадр 1080×1920 — центральная 1/OVERSCAN плиты, зона —
    от 14 до 42 % высоты кадра, середина по ширине (и со сдвигом сцены финала вниз — с запасом выше)."""
    import cv2
    im = cv2.imread(str(jpg))
    h, w = im.shape[:2]
    fw, fh = w / OVERSCAN, h / OVERSCAN
    x0, y0 = (w - fw) / 2, (h - fh) / 2
    zone = im[int(y0 + 0.08 * fh):int(y0 + 0.42 * fh), int(x0 + 0.12 * fw):int(x0 + 0.88 * fw)]
    b, g, r = (float(zone[..., i].mean()) / 255.0 for i in range(3))
    return (r, g, b)


# ------------------------------------------------------------------ тёмные кино-планы (dark_*)
DARK_GLOW = (0.42, 0.13, 0.035)   # тёплый коньячный отсвет в глубине (линейный RGB)
DARK_GLOW_STRENGTH = 0.22         # фон остаётся тёмным: белый текст вставки читается


def build_dark(case_bottom: float) -> list:
    """Тёмная сцена не пустая (как Sauvage на камне, AirPods в дымке в Reference): чехол стоит на глянцевом чёрном
    камне — отражение и контровые блики на нём, в глубине — тусклое тёплое пятно света. Фон остаётся тёмным."""
    import bpy
    objs = []
    # глянцевый тёмный камень: верх — на уровне низа чехла, передний край под камерой, задний — далеко в расфокусе
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.5, case_bottom - 0.25))
    st = bpy.context.object
    st.name = "dark_stone"
    st.scale = (10.0, 12.0, 0.5)
    m = _mat("dark_stone", (0.012, 0.011, 0.01), 0.2, bump=0.004)
    b = m.node_tree.nodes["Principled BSDF"]
    spec = b.inputs.get("Specular IOR Level")
    if spec is not None:
        spec.default_value = 0.5
    st.data.materials.append(m)
    objs.append(st)
    # тёплое пятно в глубине: светящаяся плоскость с радиальным градиентом (видна камере, сцену не светит)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.0, 8.0, case_bottom + 1.2))
    gl = bpy.context.object
    gl.name = "dark_glow"
    gl.scale = (16.0, 12.0, 1.0)
    gl.rotation_euler = (math.radians(90), 0, 0)
    gm = bpy.data.materials.new("dark_glow")
    gm.use_nodes = True
    nt = gm.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    gr = nt.nodes.new("ShaderNodeTexGradient")
    gr.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (4.0, 3.2, 1.0)          # пятно ≈ 4 × 3.7 м на плоскости 16 × 12 м
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.0                             # мягкий спад к краям
    nt.links.new(gr.outputs["Fac"], pw.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*DARK_GLOW, 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = DARK_GLOW_STRENGTH
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], em.inputs["Strength"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    gl.data.materials.append(gm)
    gl.visible_diffuse = gl.visible_glossy = gl.visible_shadow = False
    objs.append(gl)
    objs.append(_smoke(case_bottom))
    return objs


SMOKE = 0.14                      # яркость дымки на тёплом пятне (аддитивно, не светит сцену)
SMOKE_FRAMES, SMOKE_RISE = 90, 0.12   # за 3 с струи уходят вверх на долю текстуры


def _smoke(case_bottom: float):
    """Тонкая дымка за чехлом (как в Reference AirPods/Sauvage): вытянутый шум на прозрачной плоскости,
    в расфокусе читается струями дыма. Без объёма — дёшево для CPU."""
    import bpy
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.25, 4.5, case_bottom + 1.0))
    sm = bpy.context.object
    sm.name = "dark_smoke"
    sm.scale = (5.0, 4.0, 1.0)
    sm.rotation_euler = (math.radians(90), math.radians(-14), 0)
    m = bpy.data.materials.new("dark_smoke")
    m.use_nodes = True
    nt = m.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.4, 0.45, 1.0)       # струи вытянуты вверх
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    loc = mp.inputs["Location"]                                 # дым медленно поднимается за клип
    for f, dz in ((1, 0.0), (SMOKE_FRAMES, -SMOKE_RISE)):
        loc.default_value = (0.0, dz, 0.0)
        loc.keyframe_insert("default_value", frame=f)
    wv = nt.nodes.new("ShaderNodeTexNoise")                     # изгиб струй
    wv.inputs["Scale"].default_value = 1.6
    wv.inputs["Detail"].default_value = 2.0
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.2
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.62
    if "Distortion" in nz.inputs:
        nz.inputs["Distortion"].default_value = 1.8
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "ADD"
    nt.links.new(mp.outputs["Vector"], mix.inputs[0])
    nt.links.new(wv.outputs["Color"], mix.inputs[1])
    nt.links.new(mix.outputs["Vector"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")                   # только плотные струи, между ними пусто
    ramp.inputs["From Min"].default_value = 0.52
    ramp.inputs["From Max"].default_value = 0.78
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Value"])
    gr = nt.nodes.new("ShaderNodeTexGradient")                  # гаснет к краям плоскости
    gr.gradient_type = "SPHERICAL"
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], gr.inputs["Vector"])
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    nt.links.new(ramp.outputs["Result"], a.inputs[0])
    nt.links.new(gr.outputs["Fac"], a.inputs[1])
    k = nt.nodes.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = SMOKE
    nt.links.new(a.outputs[0], k.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.72, 0.5, 1)
    nt.links.new(k.outputs[0], em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(em.outputs["Emission"], add.inputs[0])
    nt.links.new(tr.outputs["BSDF"], add.inputs[1])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    sm.data.materials.append(m)
    sm.visible_diffuse = sm.visible_glossy = sm.visible_shadow = False
    return sm
