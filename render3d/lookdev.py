"""Лукдев чехла для 3D-библиотеки (владелец 17.12: «более реалистичный чехол — в нём слишком мало элементов;
сделай как профессиональный 3D-специалист обработку»).

Модель и её текстуры — владельца (кожа с прострочкой и тиснением в карте нормалей, краска уреза, подкладка, магнит,
окошко, ремешок); чехол не генерируется и форма не меняется. Поверх — то, что делает предметный 3D-визуализатор,
по реальным кадрам владельца:

* кожа: мягкий отлив (sheen) и тонкое финишное покрытие (coat), неровная матовость пятнами, мелкое зерно поверх
  текстуры, «полость» — стежки и буквы тиснения темнее (по отклонению карты нормалей от поверхности): прострочка
  читается и на общем плане, как на реальных кадрах (раньше видна была только в макро);
* кромки ловят свет (Bevel в шейдере: скругление только в освещении, силуэт тот же);
* урез — глянцевая краска;
* окошко: за ним фольга презерватива (мятая золотая фольга с кольцом, по краю окна — тень от кожи), как на
  реальных кадрах «Holds 2»; было — плоское тёмное пятно;
* магнит — полированный никель (на реальных кадрах светлый металл, в 3D был тёмно-серым);
* студийные отражатели: видны только в бликах (кожа, магнит, фольга), сцену не подсвечивают, в кадр не попадают;
* размытие движения, как у камеры с выдержкой 1/60 (влёт, поворот).

Цвет кожи после лукдева снова подбирается к реальному кадру (calibrate в плане библиотеки: хэш скриптов сменился).
"""
from __future__ import annotations

import math

# золотая фольга (линейный RGB): sRGB ≈ (214, 178, 62) — упаковка в реальных кадрах владельца
FOIL = (0.67, 0.44, 0.048)
NICKEL = (0.80, 0.78, 0.75)
NORMAL_KEEP = 0.75                 # сила карты нормалей кожи: крупная фактура текстуры издалека читалась «картоном»
CAVITY = (0.90, 1.0, 0.62)         # отклонение нормали (cos) от … до → затемнение полости до 0.62
SHEEN = {"cognac": 0.04, "black": 0.04}     # больше — на скользящем свете кожа белёсая (тёмные макро 17.12)
COAT = {"cognac": 0.08, "black": 0.0}          # у чёрной кожи лак на скользящем свете даёт серо-белую створку
BEVEL_LEATHER = 0.001              # радиус скругления кромки кожи в шейдере, м настоящего чехла
MOTTLE = 0.045                     # ± неровность тона кожи крупными пятнами


def _principled(m):
    return next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)


def _inp(b, *names):
    for n in names:
        s = b.inputs.get(n)
        if s is not None:
            return s
    return None


def _iso_coords(nt, dims):
    """Generated-координаты (по недеформированной сетке — фактура не «плывёт», когда створка открывается),
    растянутые до пропорций сетки: шум одинаковый по всем осям. Единица — самая длинная сторона (8 см)."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    big = max(dims) or 1.0
    mp.inputs["Scale"].default_value = tuple(d / big for d in dims)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _noise(nt, vec, scale, detail=3.0, rough=0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    if "Roughness" in n.inputs:
        n.inputs["Roughness"].default_value = rough
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _map(nt, src, a, b, c, d):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.clamp = True
    m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = a, b
    m.inputs["To Min"].default_value, m.inputs["To Max"].default_value = c, d
    nt.links.new(src, m.inputs["Value"])
    return m.outputs["Result"]


def _math(nt, op, a, b=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def _scale_color(nt, color_src, factor):
    """Цвет × коэффициент (Vector Math: цвет как вектор)."""
    v = nt.nodes.new("ShaderNodeVectorMath")
    v.operation = "MULTIPLY"
    if isinstance(color_src, tuple):
        v.inputs[0].default_value = color_src[:3]
    else:
        nt.links.new(color_src, v.inputs[0])
    if isinstance(factor, (int, float)):
        v.inputs[1].default_value = (factor, factor, factor)
    else:
        nt.links.new(factor, v.inputs[1])
    return v.outputs["Vector"]


def _bevel_normal(nt, normal_src, radius):
    bv = nt.nodes.new("ShaderNodeBevel")
    bv.samples = 6
    bv.inputs["Radius"].default_value = radius
    if normal_src is not None:
        nt.links.new(normal_src, bv.inputs["Normal"])
    return bv.outputs["Normal"]


def leather(m, color: str, dims, coat: bool = True, scale: float = 1.0) -> None:
    nt = m.node_tree
    b = _principled(m)
    if b is None:
        return
    L = nt.links
    vec = _iso_coords(nt, dims)
    # 1. карта нормалей владельца (зерно, стежки, тиснение) — мягче; поверх мелкое зерно
    nsock = b.inputs["Normal"]
    nmap_out = nsock.links[0].from_socket if nsock.is_linked else None
    if nmap_out is not None and nmap_out.node.type == "NORMAL_MAP":
        st = nmap_out.node.inputs["Strength"]
        st.default_value = st.default_value * NORMAL_KEEP
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    L.new(_noise(nt, vec, 420.0, 4.0, 0.6), bump.inputs["Height"])
    if nmap_out is not None:
        L.new(nmap_out, bump.inputs["Normal"])
    # кромка ≈ 1 мм: сложенная и прошитая кожа скруглена — край ловит свет мягкой полосой (0.5 мм читался острым
    # «картонным» углом, владелец 17.12: «слишком нереалистично»)
    normal = _bevel_normal(nt, bump.outputs["Normal"], BEVEL_LEATHER * scale)
    L.new(normal, b.inputs["Normal"])
    cn = _inp(b, "Coat Normal")
    if cn is not None:
        L.new(normal, cn)
    # 2. полость: где карта нормалей отклоняется от поверхности (стежки, края букв, глубокое зерно) — темнее
    bc = b.inputs["Base Color"]
    if nmap_out is not None:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        L.new(nmap_out, dot.inputs[0])
        L.new(geo.outputs["Normal"], dot.inputs[1])
        cav = _map(nt, dot.outputs["Value"], CAVITY[0], CAVITY[1], CAVITY[2], 1.0)
        src = bc.links[0].from_socket if bc.is_linked else tuple(bc.default_value)
        L.new(_scale_color(nt, src, cav), bc)
    # 2б. тон кожи неровный крупными пятнами ±MOTTLE (натуральная кожа прокрашена не идеально ровно)
    src = bc.links[0].from_socket if bc.is_linked else tuple(bc.default_value)
    mot = _map(nt, _noise(nt, vec, 3.5, 2.0, 0.5), 0.3, 0.7, 1.0 - MOTTLE, 1.0 + MOTTLE)
    L.new(_scale_color(nt, src, mot), bc)
    # 3. матовость пятнами (кожа неровно впитывает пропитку) ±15 %
    rs = b.inputs["Roughness"]
    patch = _map(nt, _noise(nt, vec, 5.0, 2.0, 0.5), 0.3, 0.7, 0.85, 1.15)
    if rs.is_linked:
        src = rs.links[0].from_socket
        L.new(_math(nt, "MULTIPLY", src, patch), rs)
    else:
        L.new(_math(nt, "MULTIPLY", rs.default_value, patch), rs)
    # 4. отлив кожи и тонкое финишное покрытие
    sw = _inp(b, "Sheen Weight", "Sheen")
    if sw is not None:
        sw.default_value = SHEEN.get(color, 0.35)
        sr = _inp(b, "Sheen Roughness")
        if sr is not None:
            sr.default_value = 0.3
    if coat:
        cw = _inp(b, "Coat Weight", "Clearcoat")
        if cw is not None:
            cw.default_value = COAT.get(color, 0.0)
            cr = _inp(b, "Coat Roughness", "Clearcoat Roughness")
            if cr is not None:
                cr.default_value = 0.4               # мягкий широкий блик, не «пятно»


def edge_paint(m, scale: float = 1.0) -> None:
    b = _principled(m)
    if b is None:
        return
    b.inputs["Roughness"].default_value = 0.3
    cw = _inp(b, "Coat Weight", "Clearcoat")
    if cw is not None:
        cw.default_value = 0.35
    nt = m.node_tree
    nsock = b.inputs["Normal"]
    src = nsock.links[0].from_socket if nsock.is_linked else None
    nt.links.new(_bevel_normal(nt, src, 0.0004 * scale), nsock)


def nickel(m, scale: float = 1.0) -> None:
    b = _principled(m)
    if b is None:
        return
    if b.inputs["Base Color"].is_linked:
        m.node_tree.links.remove(b.inputs["Base Color"].links[0])
    b.inputs["Base Color"].default_value = (*NICKEL, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.14
    nt = m.node_tree
    nt.links.new(_bevel_normal(nt, None, 0.0003 * scale), b.inputs["Normal"])


def window_region(obj, slot_index: int, verts: set | None = None):
    """Окошко в Generated-координатах (0–1 по габаритам сетки): центр и полуоси по двум осям плоскости окна.
    verts — только эти вершины (без ремешка поверх окна), если их достаточно."""
    me = obj.data
    vs = me.vertices
    if not len(vs):
        return None
    lo = [min(v.co[i] for v in vs) for i in range(3)]
    hi = [max(v.co[i] for v in vs) for i in range(3)]
    span = [max(hi[i] - lo[i], 1e-9) for i in range(3)]
    idx = {i for p in me.polygons if p.material_index == slot_index for i in p.vertices}
    if verts and len(verts & idx) >= 6:
        idx &= verts
    if not idx:
        return None
    pts = [[(vs[i].co[k] - lo[k]) / span[k] for k in range(3)] for i in idx]
    wlo = [min(p[k] for p in pts) for k in range(3)]
    whi = [max(p[k] for p in pts) for k in range(3)]
    ext = [(whi[k] - wlo[k]) * span[k] for k in range(3)]
    axes = sorted(range(3), key=lambda k: -ext[k])[:2]              # плоскость окна — две длинные оси
    ctr = [(wlo[k] + whi[k]) / 2 for k in range(3)]
    half = [(whi[k] - wlo[k]) / 2 for k in range(3)]
    return {"center": ctr, "half": half, "axes": axes, "dims": span}


def _upstream_image(sock):
    """Первая картинка-текстура выше по графу от входа (через узлы подстройки цвета)."""
    seen, stack = set(), [lk.from_node for lk in sock.links]
    while stack:
        nd = stack.pop()
        if nd.name in seen:
            continue
        seen.add(nd.name)
        if nd.type == "TEX_IMAGE" and getattr(nd, "image", None) is not None:
            return nd
        for i in nd.inputs:
            stack += [lk.from_node for lk in i.links]
    return None


# ремешок в развёртке модели (доли UV, 4 угла), найденный на чёрном чехле: у обоих цветов модель одна и та же,
# а на коньячном ткань ремешка по яркости почти как окно — порог её не отделяет (17.12)
STRAP_UV = [[0.6875, 0.9988], [0.3105, 0.9988], [0.3105, 0.0], [0.6875, 0.0]]   # лог плана 17.12, чёрный
_LAST_BOX: list | None = None                           # последний найденный ремешок в этом процессе


def _box_ok(box_n, lsm, msk) -> bool:
    """Ремешок из другой модели подходит: внутри окна, разумной доли и с другой фактурой (яркость в 1.12 раза)."""
    import cv2
    import numpy as np
    h, w = msk.shape
    sm = np.zeros(msk.shape, np.uint8)
    cv2.fillPoly(sm, [np.round(np.array(box_n) * [w, h]).astype(np.int32)], 1)
    inside = (sm > 0) & msk
    out = (~(sm > 0)) & msk
    sh = float(inside.sum()) / max(float(msk.sum()), 1.0)
    if not 0.1 < sh < 0.7 or inside.sum() < 30 or out.sum() < 30:
        return False
    a, b = float(lsm[inside].mean()), float(lsm[out].mean())
    return max(a, b) >= 1.12 * max(min(a, b), 1e-4)


def strap_split(users, img_node) -> dict | None:
    """В модели окошко и ремешок поперёк него — один материал «Window» с текстурой: окно тёмное, ремешок светлее
    (бежевый на коньячном, серый на чёрном). Порог линейной яркости — по пикселям текстуры под полигонами окна
    (Оцу), части различаются по яркости в разы; ремешок из двух — по форме. ok=False — ремешка не нашли."""
    global _LAST_BOX
    import cv2
    import numpy as np
    im = img_node.image
    W, H = int(im.size[0]), int(im.size[1])
    if W < 8 or H < 8:
        return None
    px = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(px)
    rgb = px.reshape(H, W, 4)[..., :3]
    if not im.is_float and im.colorspace_settings.name.lower().startswith("srgb"):
        rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    mask = np.zeros((H, W), np.uint8)
    loops = []                                          # (объект, вершина, пиксель UV)
    for obj, slot_index in users:                       # материал окна может быть на нескольких объектах
        me = obj.data
        uv = me.uv_layers.active
        if uv is None:
            continue
        for p in me.polygons:
            if p.material_index != slot_index:
                continue
            pts = [(uv.data[li].uv[0] % 1.0 * W, uv.data[li].uv[1] % 1.0 * H) for li in p.loop_indices]
            cv2.fillPoly(mask, [np.round(np.array(pts)).astype(np.int32)], 1)
            loops += [(obj.name, me.loops[li].vertex_index, pts[k]) for k, li in enumerate(p.loop_indices)]
    vals = lum[mask > 0]
    if vals.size < 50:
        return None
    k = max(1, int(math.ceil(max(W, H) / 1024)))
    msk = mask[::k, ::k] > 0
    lsm = lum[::k, ::k]

    def shape(mm):
        """(заполнение описанного прямоугольника, вытянутость, прямоугольник) самой большой части маски.
        Ткань ремешка с мелким узором режется порогом на «рябь» — сначала закрытие, потом открытие."""
        sm = cv2.morphologyEx(mm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        sm = cv2.morphologyEx(sm, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(sm, connectivity=8)
        if n < 2:
            return 0.0, 1.0, None
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        if st[big, cv2.CC_STAT_AREA] < 30:
            return 0.0, 1.0, None
        ys, xs = np.nonzero(lab == big)
        box = cv2.minAreaRect(np.stack([xs, ys], 1).astype(np.float32))
        (rw, rh) = box[1]
        return (float(st[big, cv2.CC_STAT_AREA]) / max(rw * rh, 1.0), max(rw, rh) / max(min(rw, rh), 1.0), box)

    # ремешок — прямая вытянутая полоса другой яркости, чем окно (в текстуре бывает и светлее, и темнее окна):
    # перебор порогов, у каждого — обе стороны; лучшая полоса по заполнению прямоугольника
    best = None
    for q in [0.5] + [x / 20 for x in range(2, 19)]:
        t = float(np.quantile(vals, q))
        for side in ("hi", "lo"):
            part = (lsm > t) & msk if side == "hi" else (lsm <= t) & msk
            sh = float(part.sum()) / max(float(msk.sum()), 1.0)
            if not 0.06 < sh < 0.6:
                continue
            a_in = vals[vals > t] if side == "hi" else vals[vals <= t]
            a_out = vals[vals <= t] if side == "hi" else vals[vals > t]
            if a_in.size < 20 or a_out.size < 20:
                continue
            m_in, m_out = float(a_in.mean()), float(a_out.mean())
            if max(m_in, m_out) < 1.25 * max(min(m_in, m_out), 1e-3):
                continue
            fill, el, box = shape(part)
            if el >= 1.8 and (best is None or fill > best[0]):
                best = (fill, el, t, side, sh, m_in, m_out, box)
    ok = best is not None and best[0] >= 0.86
    if best is None:
        best = (0.0, 1.0, float(np.median(vals)), "hi", 0.0, 0.0, 0.0, None)
    fill, el, t_cut, side, share, m_in, m_out, box = best
    hh, ww = msk.shape
    src = "texture" if ok else None
    box_pts = cv2.boxPoints(box) if ok and box is not None else None
    if not ok:                                          # ремешок с другой модели (та же развёртка)
        for cand, name in ((STRAP_UV, "layout"), (_LAST_BOX, "other colour")):
            if cand is not None and _box_ok(cand, lsm, msk):
                box_pts = np.array(cand, np.float32) * [ww, hh]
                ok, src = True, name
                break
    box_n = None
    if ok and box_pts is not None:
        box_n = [[round(float(x) / ww, 4), round(float(y) / hh, 4)] for x, y in box_pts]
        if src == "texture":
            _LAST_BOX = box_n
    # маска ремешка — чистый прямоугольник найденной полосы (в пределах окна), край смягчён: в шейдере по ней,
    # а не по порогу яркости (иначе узор ткани даёт «штрихкод» из фольги и ремешка)
    strap_mask = None
    if ok and box_pts is not None:
        sm = np.zeros(msk.shape, np.uint8)
        cv2.fillPoly(sm, [np.round(box_pts).astype(np.int32)], 255)
        sm = cv2.GaussianBlur(sm, (0, 0), 1.2) * msk
        strap_mask = sm.astype(np.float32) / 255.0
    # порог шейдера — посередине щели между частями (для двухцветной текстуры порог Оцу/квантиль = цвет одной части)
    lower, upper = vals[vals <= t_cut], vals[vals > t_cut]
    thr = math.sqrt(max(float(lower.max()) if lower.size else t_cut, 1e-4)
                    * max(float(upper.min()) if upper.size else t_cut, 1e-4))
    strap_hi = side == "hi"
    m_hi, m_lo = (m_in, m_out) if strap_hi else (m_out, m_in)
    rect = {"fill": round(fill, 3), "elong": round(el, 2)}
    # вершины окна (не ремешка) — для эллипса окна (кольцо, тень у края)
    win = None
    if ok:
        hh, ww = msk.shape
        win = {(on, vi) for on, vi, (x, y) in loops
               if strap_mask is None or strap_mask[min(int(y) // k, hh - 1), min(int(x) // k, ww - 1)] < 0.5}
    return {"ok": ok, "thr": round(thr, 4), "share": round(share, 3), "lo": round(m_lo, 4), "hi": round(m_hi, 4),
            "rect": rect, "strap": "hi" if strap_hi else "lo", "strap_lum": round(m_in, 4),
            "src": src, "box": box_n, "dark_verts": win, "mask": strap_mask}


def _strap_shader(m, b, img_node, color_src, normal_src, sp: dict, color: str) -> None:
    """Ремешок поверх окна — кожа/ткань из текстуры модели (не металл); у чёрного чехла ремешок чёрный, как у
    настоящего (в текстуре модели — серый)."""
    nt, L = m.node_tree, m.node_tree.links
    st = nt.nodes.new("ShaderNodeBsdfPrincipled")
    st.inputs["Metallic"].default_value = 0.0
    st.inputs["Roughness"].default_value = 0.72
    if color_src is not None:
        dark_it = color == "black" and sp.get("strap_lum", 0.0) > 0.03
        L.new(_scale_color(nt, color_src, 0.3) if dark_it else color_src, st.inputs["Base Color"])
    if normal_src is not None:
        L.new(normal_src, st.inputs["Normal"])
    st.inputs["Roughness"].default_value = 0.8
    spec = _inp(st, "Specular IOR Level", "Specular")
    if spec is not None:
        spec.default_value = 0.2                        # ткань/кожа ремешка без блика (в темноте белела)
    mk = sp.get("mask")
    if mk is not None:
        import numpy as np
        import bpy
        h, w = mk.shape
        im = bpy.data.images.new(f"strap_mask_{m.name}", w, h, alpha=False, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        px = np.zeros((h, w, 4), np.float32)
        px[..., 0] = px[..., 1] = px[..., 2] = mk
        px[..., 3] = 1.0
        im.pixels.foreach_set(px.ravel())
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        tn.interpolation = "Linear"
        if img_node.inputs["Vector"].is_linked:           # та же развёртка, что у текстуры окна
            L.new(img_node.inputs["Vector"].links[0].from_socket, tn.inputs["Vector"])
        fac = tn.outputs["Color"]
    else:
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        L.new(img_node.outputs["Color"], bw.inputs["Color"])
        thr = sp["thr"]
        fac = _map(nt, bw.outputs["Val"], thr * 0.93, thr * 1.07,
                   *((0.0, 1.0) if sp.get("strap") == "hi" else (1.0, 0.0)))
    mix = nt.nodes.new("ShaderNodeMixShader")
    L.new(fac, mix.inputs["Fac"])
    L.new(b.outputs["BSDF"], mix.inputs[1])
    L.new(st.outputs["BSDF"], mix.inputs[2])
    out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
    if out is not None:
        L.new(mix.outputs["Shader"], out.inputs["Surface"])


def foil(m, region: dict | None, dims, strap: dict | None = None, color: str = "cognac") -> None:
    """Окошко → фольга упаковки за ним: золото, мятая (Voronoi + шум в рельеф), кольцо презерватива, тень по краю."""
    nt = m.node_tree
    b = _principled(m)
    if b is None:
        return
    L = nt.links
    img_node = _upstream_image(b.inputs["Base Color"])
    color_src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    normal_src = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
    for s in ("Base Color", "Roughness", "Metallic", "Normal"):
        sock = b.inputs[s]
        for lk in list(sock.links):
            L.remove(lk)
    vec = _iso_coords(nt, dims)
    b.inputs["Metallic"].default_value = 1.0
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 7.0              # редкие тонкие заломы (ячейки целиком читались «кракелюром»)
    L.new(vec, vor.inputs["Vector"])
    crease = _map(nt, vor.outputs["Distance"], 0.0, 0.025, 1.0, 0.0)
    # фольга в основном гладкая: мягкие волны + тонкие вмятины-заломы
    crinkle = _math(nt, "SUBTRACT", _noise(nt, vec, 6.0, 3.0, 0.55), _math(nt, "MULTIPLY", crease, 0.35))
    height = crinkle
    shade = None
    if region:
        a0, a1 = region["axes"]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Generated"], sep.inputs["Vector"])
        comp = [sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]]
        c, h = region["center"], region["half"]
        # эллипс окна: e = √((du/a)² + (dv/b)²), 1 — край окна
        du = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", comp[a0], c[a0]), max(h[a0], 1e-6))
        dv = _math(nt, "DIVIDE", _math(nt, "SUBTRACT", comp[a1], c[a1]), max(h[a1], 1e-6))
        e = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", du, du), _math(nt, "MULTIPLY", dv, dv)))
        # кольцо свёрнутого презерватива под фольгой: валик на 0.66 полуоси окна
        ring = _map(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", e, 0.66)), 0.0, 0.09, 1.0, 0.0)
        height = _math(nt, "ADD", crinkle, _math(nt, "MULTIPLY", ring, 1.6))
        # фольга лежит под кожей: у края окна — тень
        shade = _map(nt, e, 0.72, 1.0, 1.0, 0.35)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    L.new(height, bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    L.new(_map(nt, _noise(nt, vec, 12.0, 2.0, 0.5), 0.3, 0.7, 0.1, 0.26), b.inputs["Roughness"])
    if shade is not None:
        L.new(_scale_color(nt, FOIL, shade), b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*FOIL, 1)
    if strap and strap.get("ok") and img_node is not None:
        _strap_shader(m, b, img_node, color_src, normal_src, strap, color)


def apply(objs, color: str, scale: float = 1.0) -> dict:
    """Лукдев всех материалов модели. scale — во сколько раз сцена больше настоящего чехла (радиусы кромок)."""
    done, out = set(), {"leather": 0, "edge": 0, "magnet": 0, "foil": 0, "window_found": False}
    for o in objs:
        if o.type != "MESH":
            continue
        dims = [max(d, 1e-6) for d in _mesh_dims(o)]
        for si, slot in enumerate(o.material_slots):
            m = slot.material
            if not m or not m.use_nodes or m.name in done:
                continue
            done.add(m.name)
            n = m.name.lower()
            b = _principled(m)
            if b is None:
                continue
            if "window" in n:
                img = _upstream_image(b.inputs["Base Color"])
                # все объекты с этим материалом; эллипс окна — по объекту, где у окна больше всего полигонов
                users = [(x, k) for x in objs if x.type == "MESH" for k, sl in enumerate(x.material_slots)
                         if sl.material is m]
                cnt = {(x.name, k): sum(1 for p in x.data.polygons if p.material_index == k) for x, k in users}
                ro, rk = max(users, key=lambda u: cnt[(u[0].name, u[1])]) if users else (o, si)
                sp = None
                if img is not None:
                    try:
                        sp = strap_split(users, img)
                    except ImportError:                         # нет OpenCV в задании — ошибка настройки: рендер
                        raise                                   # с золотым ремешком хуже, чем упавшее задание (17.12)
                    except Exception as ex:                     # без ремешка лучше, чем без ролика
                        print(f"  лукдев: ремешок не отделён ({type(ex).__name__})", flush=True)
                dv = {vi for on, vi in (sp or {}).get("dark_verts") or () if on == ro.name}
                reg = window_region(ro, rk, dv or None)
                out["window_found"] = reg is not None
                out["strap"] = {k: v for k, v in (sp or {}).items() if k not in ("dark_verts", "mask")} or None
                foil(m, reg, dims, sp, color)
                out["foil"] += 1
            elif "magnet" in n or b.inputs["Metallic"].default_value > 0.5:
                nickel(m, scale)
                out["magnet"] += 1
            elif "edge" in n:
                edge_paint(m, scale)
                out["edge"] += 1
            else:                                               # Leather, Lining, ремешок
                leather(m, color, dims, coat="lining" not in n, scale=scale)
                out["leather"] += 1
    return out


def _mesh_dims(o):
    vs = o.data.vertices
    if not len(vs):
        return (1.0, 1.0, 1.0)
    return tuple(max(v.co[i] for v in vs) - min(v.co[i] for v in vs) for i in range(3))


def reflectors(strength: float = 3.0, target=(0.0, 0.0, 0.0)) -> list:
    """Отражатели предметной съёмки: светятся только в бликах (кожа, магнит, фольга); камере, диффузу и теням
    не видны — свет сцены и цвет кожи (калибровка) почти не меняются."""
    import bpy
    mat = bpy.data.materials.new("reflector")
    mat.use_nodes = True
    nt = mat.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    em.inputs["Color"].default_value = (1.0, 0.98, 0.95, 1)
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], outn.inputs["Surface"])
    bpy.ops.object.empty_add(location=target)
    tgt = bpy.context.object
    tgt.name = "refl_target"
    cards = []
    # большой «потолочный» софтбокс спереди сверху и две узкие полосы по бокам (контур кромок и магнита)
    for name, loc, sx, sy in (("refl_top", (0.0, -1.7, 2.3), 4.0, 2.0),
                              ("refl_left", (-2.1, -0.9, 0.5), 0.3, 2.0),
                              ("refl_right", (2.1, -0.6, 0.7), 0.3, 2.0)):
        bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
        p = bpy.context.object
        p.name = name
        p.scale = (sx, sy, 1)
        p.data.materials.append(mat)
        c = p.constraints.new("TRACK_TO")
        c.target = tgt
        c.track_axis, c.up_axis = "TRACK_Z", "UP_Y"
        for attr in ("visible_camera", "visible_diffuse", "visible_shadow", "visible_transmission",
                     "visible_volume_scatter"):
            if hasattr(p, attr):
                setattr(p, attr, False)
        p.visible_glossy = True
        cards.append(p)
    return cards


def motion_blur(sc, shutter: float = 0.5) -> None:
    """Выдержка 1/60 при 30 к/с: смаз движения у влёта и поворота, как у настоящей камеры."""
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = shutter
