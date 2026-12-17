"""Пакет 3D-планов под reference владельца (16.12: «крупная типографика, чехол на цветных фонах, выноски, тёмное
кино-3D — гибрид в каждом ролике»).

Две группы планов на той же модели и том же подборе цвета, что и blender_library:

* cut_*  — чехол БЕЗ ФОНА (альфа-канал) с тенью на подиуме студийной декорации (render3d/sets.py, владелец 17.12:
           «фон у 3D сцен пустой»): монтаж кладёт его на плиту декорации (подиум, стена, арка, свет из окна; один
           JPG на вариант поля), крупное слово — между плитой и чехлом («текст за чехлом» без масок), поверх —
           выноски. Камера чуть сверху — видна толщина. Для выносок каждый кадр пишет точки деталей (магнит,
           окошко, ребро, лицевая сторона, тиснение) в points.json.
* dark_* — тёмное «кино»: чёрный фон, контровой свет, макро с малой глубиной резкости (как iPhone 16 Pro, AirPods,
           Sauvage в Reference).

Отдельный модуль, чтобы правки не перерендеривали готовые студийные планы blender_library (их ключ — хэш того файла).

Запуск: python -m render3d.blender_pack --model case.glb --color cognac --shot cut_float --out work/lib/x
         [--frames 90] [--samples 24] [--res 1080x1920] [--still 0.5] [--tune '{...}'] [--part 0/3]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path

from render3d import blender_library as bl

# id: (описание, кадров при 30 к/с, вид: alpha — без фона, dark — тёмная сцена)
SHOTS = {
    "cut_float": ("чехол без фона парит и медленно поворачивается — под цветное поле и крупное слово за ним", 90, "alpha"),
    "cut_drop": ("чехол без фона влетает сверху с поворотом и мягко садится", 60, "alpha"),
    "cut_open": ("чехол без фона открывается — окошко и ремешок; точки деталей для выносок", 90, "alpha"),
    "cut_edge": ("чехол без фона поворачивается почти на ребро — видно, какой он тонкий", 75, "alpha"),
    "dark_reveal": ("чехол в темноте: контровой свет обрисовывает силуэт, по коже проходит полоса света", 90, "dark"),
    "dark_macro_edge": ("макро в темноте: камера скользит вдоль ребра и прострочки, малая глубина резкости", 75, "dark"),
    "dark_macro_logo": ("макро в темноте: медленный наезд на тиснение PLAIRE", 75, "dark"),
    "dark_macro_open": ("макро в темноте: створка приоткрывается — магнит и окошко в контровом свете", 90, "dark"),
}
OPENING = {"cut_open": (0.2, 0.7, 115.0), "dark_macro_open": (0.15, 0.75, 105.0)}   # доля начала, конца, угол
FEATURES = ("magnet", "window", "edge", "face", "logo")


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def open_angles(shot: str, frames: int) -> list[float]:
    if shot not in OPENING:
        return [0.0] * frames
    a, b, deg = OPENING[shot]
    return [deg * bl._ease((i / max(frames - 1, 1) - a) / (b - a)) for i in range(frames)]


def _area(name, loc, rot, size, energy, color=(1, 1, 1), size_y=None, spread=None):
    import bpy
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
    L = bpy.context.object
    L.name = name
    L.data.size, L.data.energy, L.data.color = size, energy, color
    if size_y:
        L.data.shape, L.data.size_y = "RECTANGLE", size_y
    if spread:
        L.data.spread = math.radians(spread)
    return L


def _shadow_catcher(z: float, size: float = 4.0):
    """Пол-ловушка тени 4×4 м: края за кадром или так далеко от чехла, что тени там нет. 20 м ловили тёмную полосу
    горизонта, 1.6 м — видимую ступеньку по краю (мягкая тень больших софтбоксов шире чехла)."""
    import bpy
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0.5, z))
    p = bpy.context.object
    p.name = "shadow"
    p.is_shadow_catcher = True
    return p


def _aim(obj, target):
    c = obj.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"


def _dark_world():
    import bpy
    w = bpy.data.worlds.new("dark")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0, 0.0, 0.0, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0


def _ramp(light, pts, full=None):
    full = light.data.energy if full is None else full
    for f, k in pts:
        light.data.energy = full * k
        light.data.keyframe_insert("energy", frame=f)


DARK_SPEC = 0.5                                             # × блик кожи в тёмных планах
RIM_L_MACRO_EDGE = 0.2                                      # × левая контровая в макро ребра
KICK = 0.4      # × яркость кромочных полос: на декорации (render3d/sets.py) чехол и так отделён от фона, при 1.0
                # правое ребро светилось белой «хромовой» линией (проверочные кадры 17.12)
KICK_SHOTS = ("cut_float", "cut_drop")                # где кромочный свет (_kickers) рисует линии по рёбрам


def _kickers(case, objs, k: float = KICK) -> list:
    """Кромочный свет предметной съёмки: узкие полосы сзади-сверху и сзади-справа рисуют тонкую светлую линию по
    верхней кромке и правому ребру — чехол отделяется от цветного поля и читается объёмным, а не плоским квадратом.
    Свет связан только с чехлом (light linking): пол-ловушку не освещает — тень не светлеет; стоит за плоскостью
    чехла, по касательной — лицевая сторона и цвет кожи по калибровке не меняются; теней не даёт."""
    import bpy
    rec = bpy.data.collections.new("kick_receivers")
    for o in objs:
        if o.type == "MESH":
            rec.objects.link(o)
    out = []
    for name, loc, size, size_y, e in (("kick_top", (-0.2, 1.4, 1.3), 0.06, 1.8, 160.0),
                                       ("kick_side", (1.4, 1.5, 0.3), 0.06, 1.4, 110.0)):
        L = _area(name, loc, (0, 0, 0), size, e * k, (1.0, 0.96, 0.9), size_y=size_y)
        L.data.use_shadow = False
        L.light_linking.receiver_collection = rec
        _aim(L, case)
        out.append(L)
    return out


CAM_Z = 0.8                                                 # камера над чехлом: видна верхняя кромка и толщина,
CAM_AIM = -0.06                                             # подиум сверху (раньше — строго в лицо, «плоская карточка»)


def build(shot: str, model: str, color: str, frames: int, tune: dict | None = None, field: str | None = None):
    """field — цвет поля декорации (render3d/sets.py) для планов без фона; None — первый вариант под цвет чехла."""
    import bpy
    bl._reset()
    sc = bpy.context.scene
    sc.render.fps = 30
    F = frames
    angles = open_angles(shot, F)
    alpha = kind(shot) == "alpha"
    if alpha:
        bl._lights()                                        # тот же студийный свет, что у калибровки цвета
    else:
        _dark_world()                                       # без отражателей: на скользящем свете створка белела (17.12)
        # блик кожи по калибровке светлой студии; в темноте ключевой свет под скользящим углом делал створку и ребро
        # белёсыми (чёрный чехол читался серым, 17.12) — в кино-планах блик слабее
        tune = dict(tune or {})
        tune["spec"] = round(float(tune.get("spec", bl.DEFAULT_TUNE.get(color, {}).get("spec", 1.0))) * DARK_SPEC, 3)
    case, thick, objs, rig = bl.import_case(model, color, angles, tune)
    sc.frame_start, sc.frame_end = 1, F
    case.location = (0, 0, 0)
    bpy.context.view_layer.update()
    mn, mx = bl._world_box(objs)
    w, h = mx.x - mn.x, mx.z - mn.z
    zc = 0.0
    rz = tuple(case.rotation_euler)                         # копия: ключи не должны копить поворот
    if alpha:
        # чехол ≈ 45 % ширины кадра: по бокам место под крупное слово и выноски
        # f/2.8: дальний край чехла на повороте чуть мягче — глубина, как у предметной съёмки (было f/4 — всё резко)
        cam, tgt = bl._camera((0, -bl.CAM_DIST, CAM_Z), (0, 0, CAM_AIM), lens=75, fstop=2.8)
        # декорация: подиум под чехлом, стена, арка, свет на стене; в клипе — ловушка тени (sets.case_pass)
        from render3d import sets
        deco = sets.build(shot, field or sets.FIELDS[color][0][0], mn.z)
        sets.link_case_lights(sc, objs, deco)
        sets.case_pass(deco)
        for L in sc.objects:                                # тень даёт только ключевой свет: компактное пятно под
            if L.type == "LIGHT" and L.name != "key" and not L.name.startswith("set_"):   # чехлом, а не полоса во всю ширину
                L.data.use_shadow = False
        # кромочный свет — только когда к камере лицо чехла: открытая створка изнутри смотрит назад (подкладка
        # серо-белая), а торец на повороте cut_edge смотрит прямо в боковую полосу — блестящая кромка белела
        # целиком (лист рендера 17.12; без полос — тёмный торец с бликом)
        if shot in KICK_SHOTS:
            _kickers(case, objs)
        if shot == "cut_float":
            for f, a, dz in ((1, -35, 0.0), (F // 2, -5, 0.025), (F, 25, 0.0)):
                bl._key(case, "rotation_euler", f, (rz[0], rz[1], math.radians(a)))
                bl._key(case, "location", f, (0, 0, dz))
        elif shot == "cut_drop":
            # влёт сверху: кувырок и посадка с лёгким перелётом (как банки Monster в Reference), смаз движения
            sc.render.use_motion_blur = True
            sc.render.motion_blur_shutter = 0.5
            # садится на подиум: касание на 0.45 (DROP_LAND монтажа), маленький отскок вверх — не сквозь подиум
            for f, z, rx, a in ((1, 1.6, 70, -120), (int(F * 0.45), 0.0, -4, -22), (int(F * 0.55), 0.03, 2, -16),
                                (int(F * 0.66), 0.0, 0, -14), (F, 0.0, 0, -14)):
                bl._key(case, "location", f, (0, 0, z))
                bl._key(case, "rotation_euler", f, (rz[0] + math.radians(rx), rz[1], math.radians(a)))
        elif shot == "cut_open":
            for f, a in ((1, 24), (F, 14)):
                bl._key(case, "rotation_euler", f, (rz[0], rz[1], math.radians(a)))
            # камера стоит (под ней — плита декорации одним кадром): сразу так, чтобы открытый чехол был в кадре
            bl._fit_end(cam, tgt, objs, F, zc, fill=0.62)
            sc.frame_set(F)
            end_c, end_t = tuple(cam.location), tuple(tgt.location)
            bl._key(cam, "location", 1, end_c)
            bl._key(tgt, "location", 1, end_t)
            sc.frame_set(1)
        elif shot == "cut_edge":
            for f, a in ((1, -10), (int(F * 0.7), 78), (F, 82)):
                bl._key(case, "rotation_euler", f, (rz[0], rz[1], math.radians(a)))
        sc.render.film_transparent = True
    else:
        # тёмная сцена: контровые полосы почти в плоскости лицевой стороны (скользят по коже и рёбрам) + мягкий
        # ключевой спереди-сверху; яркость каждого — по сценарию плана
        from render3d import sets
        sets.build_dark(mn.z)                               # глянцевый камень, тёплое пятно и огоньки в глубине
        rimL = _area("rimL", (-1.3, 0.15, 0.5), (0, 0, 0), 0.12, 200, (1.0, 0.93, 0.85), size_y=1.6)
        rimR = _area("rimR", (1.3, 0.15, 0.5), (0, 0, 0), 0.12, 200, (1.0, 0.93, 0.85), size_y=1.6)
        top = _area("top", (-0.9, -1.8, 1.3), (0, 0, 0), 1.0, 60, (1.0, 0.96, 0.92))
        for L in (rimL, rimR, top):
            _aim(L, case)                                   # свет смотрит на чехол, а не в пол
        if shot != "dark_reveal":
            _ramp(top, ((1, 0.45),))                        # макро: ключевой приглушён — свет рисуют полосы
        if shot == "dark_reveal":
            # темно → полоса света проходит по коже → контур рёбер → мягкий ключевой: чехол целиком
            cam, tgt = bl._camera((0, -bl.CAM_DIST, 0.25), (0, 0, zc), lens=75, fstop=2.8)
            # ключевой поднимается, пока полоса ещё идёт, — без провала в темноту между ними
            _ramp(rimL, ((1, 0.0), (int(F * 0.1), 0.0), (int(F * 0.2), 0.3), (int(F * 0.5), 1.0)))
            _ramp(rimR, ((1, 0.0), (int(F * 0.25), 0.0), (int(F * 0.5), 1.0)))
            _ramp(top, ((1, 0.0), (int(F * 0.4), 0.0), (int(F * 0.55), 0.35), (F, 1.0)))
            bar = _area("bar", (-0.8, -1.2, 0.25), (math.radians(85), 0, 0), 0.08, 40, (1.0, 0.96, 0.9),
                        size_y=1.6, spread=20)
            bl._key(bar, "location", int(F * 0.12), (-0.8, -1.2, 0.25))
            bl._key(bar, "location", int(F * 0.6), (0.8, -1.2, 0.25))
            _ramp(bar, ((int(F * 0.1), 0.0), (int(F * 0.15), 1.0), (int(F * 0.55), 1.0), (int(F * 0.62), 0.0)))
            for f, a in ((1, -18), (F, 8)):
                bl._key(case, "rotation_euler", f, (rz[0], rz[1], math.radians(a)))
            bl._key(cam, "location", 1, (0, -bl.CAM_DIST, 0.25))
            bl._key(cam, "location", F, (0, -bl.CAM_DIST * 0.88, 0.2))
        elif shot == "dark_macro_edge":
            # правое ребро (сторона застёжки) развёрнуто к камере; камера скользит снизу вверх вдоль прострочки
            from mathutils import Vector
            case.rotation_euler = (rz[0], rz[1], math.radians(-70))
            bpy.context.view_layer.update()
            lmn, lmx = _local_box(objs, case)
            e = case.matrix_world @ Vector((lmx.x, (lmn.y + lmx.y) / 2, (lmn.z + lmx.z) / 2))
            off = Vector((0.25, -0.95, 0.0))
            cam, tgt = bl._camera(e + off + Vector((0, 0, -0.15)), e + Vector((0, 0, -0.15)), lens=100, fstop=2.0)
            for f, dz in ((1, -0.15), (F, 0.15)):
                bl._key(cam, "location", f, tuple(e + off + Vector((0, 0, dz))))
                bl._key(tgt, "location", f, tuple(e + Vector((0, 0, dz))))
            g = _area("graze", tuple(e + Vector((0.7, 0.1, 0.6))), (0, 0, 0), 0.3, 18, (1.0, 0.95, 0.88))
            _aim(g, tgt)                                    # скользящий свет — рельеф кожи и прострочки
            # лицевую сторону камера видит почти по касательной — она зеркалит левую контровую полосу целиком:
            # чёрный чехол на переднем плане читался серым, коньячный — персиковым (лист 17.12). Левую полосу
            # приглушаем: передний план тёмный, ребро рисуют правая полоса и скользящий свет
            _ramp(rimL, ((1, RIM_L_MACRO_EDGE),))
        elif shot == "dark_macro_logo":
            # тиснение PLAIRE — справа внизу лицевой стороны (см. листы библиотеки); наезд с лёгким поворотом
            lx, lz = mn.x + 0.72 * w, mn.z + 0.2 * h
            fy = mn.y
            cam, tgt = bl._camera((lx + 0.25, fy - 1.0, lz + 0.18), (lx, fy, lz), lens=100, fstop=2.2)
            bl._key(cam, "location", 1, (lx + 0.25, fy - 1.0, lz + 0.18))
            bl._key(cam, "location", F, (lx + 0.08, fy - 0.55, lz + 0.07))
            _ramp(top, ((1, 0.12),))
            g = _area("graze", (lx - 0.9, fy - 0.35, lz + 0.5), (0, 0, 0), 0.25, 15, (1.0, 0.94, 0.86))
            _aim(g, tgt)                                    # свет вдоль лицевой стороны — тиснение даёт тень
        elif shot == "dark_macro_open":
            for f, a in ((1, 24), (F, 14)):                 # ракурс как у cut_open: створка уходит влево
                bl._key(case, "rotation_euler", f, (rz[0], rz[1], math.radians(a)))
            # открытая створка шире чехла почти вдвое: камера дальше, чем у других макро
            cam, tgt = bl._camera((0.35, -3.3, 0.45), (-0.15, 0, 0.0), lens=55, fstop=2.8)
            bl._key(cam, "location", 1, (0.35, -3.3, 0.45))
            bl._key(cam, "location", F, (0.3, -2.9, 0.38))
            ins = _area("inside", (-0.6, -1.4, 0.8), (0, 0, 0), 0.5, 35, (1.0, 0.95, 0.9))
            _aim(ins, case)
    sc.frame_set(1)
    return sc, {"rig_curves": rig, "thickness": round(thick, 4), "objs": objs, "case": case,
                "set": deco if alpha else None}


# ------------------------------------------------------------------ точки деталей для выносок
def _local_box(objs, holder):
    """Габарит модели в осях держателя (кадр 1, створка закрыта)."""
    import bpy
    from mathutils import Vector
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    inv = holder.matrix_world.inverted()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type == "MESH":
            e = o.evaluated_get(dg)
            pts += [inv @ (e.matrix_world @ Vector(c)) for c in e.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _material_centroid(objs, word: str):
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    acc, n = Vector((0, 0, 0)), 0
    for o in objs:
        if o.type != "MESH":
            continue
        idx = [i for i, s in enumerate(o.material_slots) if s.material and word in s.material.name.lower()]
        if not idx:
            continue
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        for p in me.polygons:
            if p.material_index in idx:
                acc += e.matrix_world @ p.center
                n += 1
        e.to_mesh_clear()
    return acc / n if n else None


def points(sc, objs, holder, frames: list[int] | None = None) -> dict:
    """{кадр: {деталь: [x, y, видно]}} — x, y доли кадра от левого верхнего угла; видно — луч из камеры
    упирается в саму деталь (магнит под закрытой створкой — не виден)."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    cam = sc.camera
    mn, mx = _local_box(objs, holder)
    loc = {"edge": ((mx.x, (mn.y + mx.y) / 2, 0.0)), "face": ((0.0, mn.y, 0.05 * (mx.z - mn.z))),
           "logo": ((mn.x + 0.72 * (mx.x - mn.x), mn.y, mn.z + 0.2 * (mx.z - mn.z)))}
    out = {}
    for f in frames or range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        pos = {k: holder.matrix_world @ Vector(v) for k, v in loc.items()}
        for word in ("magnet", "window"):
            c = _material_centroid(objs, word)
            if c is not None:
                pos[word] = c
        row = {}
        cpos = cam.matrix_world.translation
        for k, p in pos.items():
            v = world_to_camera_view(sc, cam, p)
            d = (p - cpos)
            hit, hp, *_ = sc.ray_cast(dg, cpos, d.normalized(), distance=d.length + 1.0)
            seen = (not hit) or (hp - cpos).length >= d.length - 0.02 * bl.CASE_H
            row[k] = [round(v.x, 4), round(1 - v.y, 4), bool(seen and 0 <= v.x <= 1 and 0 <= v.y <= 1)]
        out[str(f)] = row
    sc.frame_set(1)
    return out


# ------------------------------------------------------------------ плиты декорации (render3d/sets.py)
def plates(shot: str, model: str, color: str, tune: dict | None, out: Path, res=None, samples=None) -> list[dict]:
    """Декорация без чехла для каждого варианта поля (sets.FIELDS): plate_<k>.jpg + текст под плиту (тёмный/светлый —
    по зоне крупного текста). Камера та же, шире в OVERSCAN раз; кадр 1 (камера в планах без фона стоит)."""
    import cv2
    from render3d import sets
    res_ = res or sets.PLATE_RES
    got = []
    for k, (field, _f2, _ink) in enumerate(sets.FIELDS[color]):
        sc, info = build(shot, model, color, SHOTS[shot][1], tune, field=field)
        sets.plate_pass(sc, info["set"], info["objs"])
        sc.frame_set(1)
        tmp = out / f"_plate{k}"
        png = bl.render(sc, tmp, samples or sets.PLATE_SAMPLES, res_, still=0.0)[0]
        jpg = out / f"plate_{k}.jpg"
        cv2.imwrite(str(jpg), cv2.imread(str(png)), [cv2.IMWRITE_JPEG_QUALITY, 93])
        shutil.rmtree(tmp, ignore_errors=True)              # f0001.png плиты не должен попасть к кадрам клипа
        z = sets.text_zone_rgb(jpg)
        got.append({"file": jpg.name, "field": field, "ink": sets.pick_ink(z), "zone": [round(x, 3) for x in z]})
        print(f"  плита {shot}/{color} {k}: поле {field}, зона текста {got[-1]['zone']} → текст {got[-1]['ink']}",
              flush=True)
    (out / "plates.json").write_text(json.dumps(got))
    return got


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
    a.out.mkdir(parents=True, exist_ok=True)
    if kind(a.shot) == "alpha" and a.still is None and (part is None or part[0] == 0):
        pts = points(sc, info["objs"], info["case"])         # точки деталей — один раз на клип (кусок 0)
        (a.out / "points.json").write_text(json.dumps(pts, separators=(",", ":")))
        print(f"  точки деталей: {len(pts)} кадров, {sorted(next(iter(pts.values())))}", flush=True)
    paths = bl.render(sc, a.out, a.samples, (w, h), a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    if kind(a.shot) == "alpha" and a.still is None and (part is None or part[0] == 0):
        t1 = time.time()
        plates(a.shot, a.model, a.color, json.loads(a.tune or "{}"), a.out)    # декорация — один раз на клип
        print(f"  плиты декорации за {time.time() - t1:.0f} с", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
