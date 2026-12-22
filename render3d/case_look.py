"""3D-двойник чехла в Blender: объекты и материалы (геометрия — case_v3.py, без Blender).

Цвета сняты с реальных кадров владельца (коньяк — кадр IMG_1951 на белом столе, чёрный — там же); фильтров и
цветокоррекции реальных кадров нет — это только материал 3D-модели. Зерно кожи, нить и фольга — процедурные,
в миллиметрах настоящего чехла, без чужих текстур.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from render3d import case_v3 as cv

U = 0.01                                   # единиц сцены в миллиметре (чехол 80 мм = 0.8)
LOGO = Path(__file__).resolve().parents[1] / "remotion" / "public" / "brand_logo" / "plaire.png"

# линейный RGB: кожа, урез, нить, ремешок
LOOK = {
    "cognac": {"leather": (0.208, 0.064, 0.0235), "edge": (0.105, 0.036, 0.016), "thread": (0.105, 0.034, 0.014),
               "strap": (0.33, 0.125, 0.055), "rough": 0.42, "spec": 0.34},
    "black": {"leather": (0.0066, 0.0070, 0.0080), "edge": (0.006, 0.006, 0.0065), "thread": (0.0125, 0.012, 0.0125),
              "strap": (0.030, 0.028, 0.030), "rough": 0.40, "spec": 0.24},
}
FOIL = (1.0, 0.56, 0.085)
NICKEL = (0.78, 0.76, 0.73)


# ------------------------------------------------------------------ узлы
class _G:
    """Короткая запись графа материала."""

    def __init__(self, name):
        import bpy
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.b = self.nt.nodes["Principled BSDF"]

    def node(self, kind, **kw):
        n = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def put(self, sock, v):
        if hasattr(v, "node"):
            self.link(v, sock)
        else:
            sock.default_value = v
        return sock

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def ramp(self, v, a, b, c=0.0, d=1.0, smooth=True):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for s, x in zip(n.inputs, (v, a, b, c, d)):
            self.put(s, x)
        return n.outputs[0]

    def noise(self, vec, scale, detail=3.0, rough=0.55):
        n = self.node("ShaderNodeTexNoise")
        self.link(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n

    def attr(self, name):
        return self.node("ShaderNodeAttribute", attribute_name=name).outputs["Vector"]

    def tint(self, color, factor):
        n = self.node("ShaderNodeVectorMath", operation="SCALE")
        self.put(n.inputs[0], color if hasattr(color, "node") else tuple(color[:3]))
        self.put(n.inputs["Scale"], factor)
        return n.outputs["Vector"]


def leather(color: str, name: str = "leather", inner: bool = False):
    """Кожа: ячейки зерна ~0.8 мм с тонкими складками, мелкая пора, мягкие пятна тона, живой блик."""
    lk = LOOK[color]
    g = _G(f"{name}_{color}")
    st = g.attr("st")
    warp = g.noise(st, 0.55, 2.0)
    add = g.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    g.link(warp.outputs["Color"], add.inputs[0])
    add.inputs[1].default_value = (0.9, 0.9, 0.9)
    g.link(st, add.inputs[2])
    v1 = g.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.link(add.outputs["Vector"], v1.inputs["Vector"])
    v1.inputs["Scale"].default_value = 1.18
    v2 = g.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.link(add.outputs["Vector"], v2.inputs["Vector"])
    v2.inputs["Scale"].default_value = 2.5
    c1 = g.ramp(v1.outputs["Distance"], 0.0, 0.34)              # мягкие «галечки», а не сетка трещин
    c2 = g.ramp(v2.outputs["Distance"], 0.0, 0.30)
    pore = g.noise(st, 5.5, 3.0, 0.6).outputs["Fac"]
    h = g.math("ADD", g.math("MULTIPLY", c1, 0.052), g.math("MULTIPLY", c2, 0.026))
    h = g.math("ADD", h, g.math("MULTIPLY", pore, 0.022))
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.85
    bump.inputs["Distance"].default_value = U
    g.link(h, bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    if "Coat Normal" in g.b.inputs:
        g.link(bump.outputs["Normal"], g.b.inputs["Coat Normal"])
    tone = g.ramp(g.noise(st, 0.05, 2.0).outputs["Fac"], 0.30, 0.70, 0.96, 1.04)
    crease = g.math("ADD", 0.86, g.math("MULTIPLY", c1, 0.14))
    col = g.tint(lk["leather"], g.math("MULTIPLY", tone, crease))
    g.link(col, g.b.inputs["Base Color"])
    r0 = lk["rough"] + (0.06 if inner else 0.0)
    r = g.math("ADD", r0 + 0.16, g.math("MULTIPLY", c1, -0.16))
    r = g.math("ADD", r, g.math("MULTIPLY", g.math("SUBTRACT", pore, 0.5), 0.12))
    g.link(r, g.b.inputs["Roughness"])
    g.b.inputs["Specular IOR Level"].default_value = lk["spec"]
    g.b.inputs["Coat Weight"].default_value = 0.05
    g.b.inputs["Coat Roughness"].default_value = 0.30
    return g.m


def edge_paint(color: str):
    g = _G(f"edge_{color}")
    g.b.inputs["Base Color"].default_value = (*LOOK[color]["edge"], 1)
    g.b.inputs["Roughness"].default_value = 0.36
    g.b.inputs["Coat Weight"].default_value = 0.25
    g.b.inputs["Coat Roughness"].default_value = 0.2
    n = g.noise(g.attr("st"), 1.6, 3.0)
    bump = g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = U * 0.05
    g.link(n.outputs["Fac"], bump.inputs["Height"])
    g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


def plain(name, color, rough=0.6, metal=0.0, sheen=0.0, coat=0.0, noise=None):
    g = _G(name)
    g.b.inputs["Base Color"].default_value = (*color, 1)
    g.b.inputs["Roughness"].default_value = rough
    g.b.inputs["Metallic"].default_value = metal
    g.b.inputs["Sheen Weight"].default_value = sheen
    g.b.inputs["Coat Weight"].default_value = coat
    if noise:
        scale, dist = noise
        co = g.node("ShaderNodeTexCoord").outputs["Object"]
        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.6
        bump.inputs["Distance"].default_value = dist
        g.link(g.noise(co, scale, 4.0).outputs["Fac"], bump.inputs["Height"])
        g.link(bump.outputs["Normal"], g.b.inputs["Normal"])
    return g.m


# ------------------------------------------------------------------ объекты
def mesh(name: str, verts, quads, mats, mat_idx=None, st=None, smooth=True):
    """Сетка в мм чехла → объект сцены (U единиц на мм)."""
    import bpy
    v = np.asarray(verts, np.float32) * U
    q = np.asarray(quads, np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel())
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, q.shape[1], dtype=np.int32))
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(mat_idx, np.int32))
    if st is not None:
        a = me.attributes.new("st", "FLOAT_VECTOR", "POINT")
        s3 = np.concatenate([np.asarray(st, np.float32), np.zeros((len(v), 1), np.float32)], 1)
        a.data.foreach_set("vector", s3.ravel())
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _join(sets):
    """[(verts, quads, mat, st|None)] → одна сетка."""
    vs, qs, ms, ss, n = [], [], [], [], 0
    for v, q, m, st in sets:
        vs.append(v)
        qs.append(q + n)
        ms.append(np.full(len(q), m) if np.isscalar(m) else m)
        ss.append(st if st is not None else np.asarray(v)[:, [0, 2]])
        n += len(v)
    return np.concatenate(vs), np.concatenate(qs), np.concatenate(ms), np.concatenate(ss)


def materials(color: str, inside: bool = True) -> list:
    lk = LOOK[color]
    ms = [leather(color), edge_paint(color), leather(color, "lining", True),
          plain(f"thread_{color}", lk["thread"], 0.62, sheen=0.15)]
    if inside:
        ms += [plain(f"strap_{color}", lk["strap"], 0.72, sheen=0.25, noise=(55.0, U * 0.06)),
               plain("foil", FOIL, 0.30, metal=1.0, noise=(9.0, U * 0.10)),
               plain("nickel", NICKEL, 0.20, metal=1.0)]
    return ms


_LOGO = None


def _logo():
    global _LOGO
    if _LOGO is None:
        _LOGO = cv.logo_field(LOGO)
    return _LOGO


def case_mesh(open_deg: float = 0.0, inside: bool = False, detail: float = 1.0):
    p = cv.parts(open_deg, _logo(), detail, inside)
    v, q, st, m = p["shell"]
    sets = [(v, q, m, st), (*p["thread"], 3, None)]
    if inside:
        sets += [(*p["thread_in"], 3, None), (*p["strap"], 4, None), (*p["foil"], 5, None), (*p["rim"], 1, None),
                 (*p["magnet0"], 6, None), (*p["magnet1"], 6, None)]
    return _join(sets)


def closed(color: str, name: str | None = None, detail: float = 1.0):
    """Закрытый чехол одним объектом (для копий: ob.data общий). Начало координат — середина нижнего ребра."""
    v, q, m, st = case_mesh(0.0, False, detail)
    return mesh(name or f"case_{color}", v, q, materials(color, False), m, st)


def opening(color: str, angles, name: str | None = None, detail: float = 1.0):
    """Чехол с раскрытием: формы на углах angles (°, по возрастанию); угол — через set_angle()."""
    mats = materials(color, True)
    first = case_mesh(angles[0], True, detail)
    ob = mesh(name or f"open_{color}", first[0], first[1], mats, first[2], first[3])
    ob.shape_key_add(name="Basis")
    for a in angles[1:]:
        v = case_mesh(a, True, detail)[0]
        k = ob.shape_key_add(name=f"a{a:g}")
        k.data.foreach_set("co", (np.asarray(v, np.float32) * U).ravel())
    sk = ob.data.shape_keys
    sk.use_relative = False
    ob["angles"] = [float(a) for a in angles]
    return ob


def set_angle(ob, deg: float, frame: float | None = None) -> None:
    """Угол раскрытия: абсолютные формы, между соседними углами — линейно (шаг 4–5° — ошибка < 0.1 мм)."""
    sk = ob.data.shape_keys
    an = list(ob["angles"])
    fr = [k.frame for k in sk.key_blocks]
    sk.eval_time = float(np.interp(deg, an, fr))
    if frame is not None:
        sk.keyframe_insert("eval_time", frame=frame)
