"""Сцены библиотеки с настоящей физикой (MuJoCo): камень у моря на закате, чехол — точный двойник (case_v3).

Движение посчитано заранее (bake) и лежит в render3d/motion/<сцена>.npz — позы чехлов на каждый кадр: куски клипа
рендерятся на разных машинах, и поза в кадре должна быть одна и та же. Свет, камень и море — из фильма
(domino_film.py). Верх кадра спокойный: там встаёт надпись бита (blender_scenes.TEXT_ZONE).

python -m render3d.sea_scenes bake            — пересчитать движение (нужен mujoco)
python -m render3d.sea_scenes --shot … --color … --out …   — как у других сцен (зовёт library_plan)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from render3d import domino

MOTION = Path(__file__).resolve().parent / "motion"
# id: (описание, кадров при 30 к/с, вид)
SHOTS = {
    "sc_sea_domino": ("закат у моря: чехлы на каменной плите падают волной, как домино, дорожкой к солнцу", 75, "scene"),
    "sc_sea_slide": ("закат у моря: брошенный чехол скользит по камню, разворачивается и замирает логотипом к зрителю", 75, "scene"),
}
SCENES = {
    "sc_sea_domino": {"set": "каменная плита у моря", "light": "закат", "camera": "низкая, едет за волной",
                      "action": "падают волной", "end_at": 0.95},
    "sc_sea_slide": {"set": "каменная плита у моря", "light": "закат", "camera": "низкая в 3/4, плавно подъезжает",
                     "action": "скользит по камню и замирает", "end_at": 0.95},
}
SLOW = {"sc_sea_domino": 4.2, "sc_sea_slide": 5.0}         # замедление съёмки: реальные доли секунды видно глазом
# камера: доля клипа → место и цель, см; фокус — на чехле, который движется
CAMS = {
    "sc_sea_domino": [(0.0, (7.5, -30.5, 13.0), (3.0, 8.0, 9.4)), (1.0, (4.5, -25.0, 15.0), (1.6, 12.0, 9.2))],
    # цель ниже прежней (22.12): чехол стоял на 72 % высоты кадра, под подписью платформы, а верх пустовал
    "sc_sea_slide": [(0.0, (3.0, -27.2, 14.6), (0.4, 6.0, 3.1)), (1.0, (1.8, -24.2, 13.7), (-0.1, 5.4, 2.8))],
}


def kind(shot: str) -> str:
    return SHOTS[shot][2]


def open_angles(shot: str, frames: int) -> list[float]:
    return [0.0] * frames


# ------------------------------------------------------------------ физика
def _model(bodies: list[tuple]) -> str:
    """bodies: [(x, y, z см, кватернион)] — свободные чехлы над каменной плитой."""
    b = "".join(
        f'<body name="c{k}" pos="{x / 100:.5f} {y / 100:.5f} {z / 100:.5f}" '
        f'quat="{" ".join(f"{v:.6f}" for v in q)}"><freejoint/><geom type="mesh" mesh="case" mass="{domino.MASS}" '
        f'friction="0.55 0.004 0.0001"/></body>' for k, (x, y, z, q) in enumerate(bodies))
    return f"""<mujoco><compiler angle="radian"/><option timestep="{domino.DT}" gravity="0 0 -9.81"
 integrator="implicitfast" cone="elliptic" impratio="3"/><default><geom condim="4" solref="0.0022 0.62"
 solimp="0.92 0.98 0.0006"/></default><asset><mesh name="case" vertex="{domino._hull()}"/></asset>
 <worldbody><geom name="floor" type="plane" size="3 3 0.1" friction="0.6 0.004 0.0001"/>{b}</worldbody></mujoco>"""


def _yaw(a: float) -> tuple:
    return (math.cos(a / 2), 0.0, 0.0, math.sin(a / 2))


def _run(bodies, seconds: float, vel=None, push: float = 0.0, heading: float = 0.0) -> dict:
    """Симуляция: время, позы, удары о соседа (в ряду) или о камень (бросок) — [(t, чехол, импульс)]."""
    import mujoco
    m = mujoco.MjModel.from_xml_string(_model(bodies))
    d = mujoco.MjData(m)
    ids = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"c{k}") for k in range(len(bodies))]
    if vel is not None:
        d.qvel[:6] = vel
    T, P, Q, seen, last, imp, force = [], [], [], {}, {}, {}, np.zeros(6)
    for i in range(int(seconds / domino.DT)):
        t = i * domino.DT
        d.xfrc_applied[:] = 0
        if push and t < 0.05:
            fv = np.array([math.cos(heading), math.sin(heading), 0]) * push * math.sin(math.pi * t / 0.05)
            r = np.array([0, 0, 0.074]) - (d.xipos[ids[0]] - d.xpos[ids[0]])
            d.xfrc_applied[ids[0], :3], d.xfrc_applied[ids[0], 3:] = fv, np.cross(r, fv)
        mujoco.mj_step(m, d)
        for c in range(d.ncon):
            pair = tuple(sorted((int(m.geom_bodyid[d.contact[c].geom1]), int(m.geom_bodyid[d.contact[c].geom2]))))
            if pair[0] == 0 and push:                               # ряд уже стоит на камне — это не удар
                continue
            if t - seen.get(pair, -1.0) > 0.03:                     # новый удар: до него пара 30 мс не касалась
                imp[(pair, t)] = 0.0
                last[pair] = t
            seen[pair] = t
            if t - last[pair] < 0.006:
                mujoco.mj_contactForce(m, d, c, force)
                imp[(pair, last[pair])] += abs(force[0]) * domino.DT
        if i % 4 == 0:
            T.append(t)
            P.append(d.xpos[ids] * 100)
            Q.append(d.xquat[ids].copy())
    hits = sorted((t, pair[1] - ids[0], v) for (pair, t), v in imp.items())
    return {"t": np.array(T), "pos": np.array(P), "quat": np.array(Q), "hits": hits}


def _axis(q, v) -> np.ndarray:
    """Куда смотрит ось чехла v после поворота q (w, x, y, z)."""
    w, u = q[0], np.asarray(q[1:])
    v = np.asarray(v, float)
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def row(n: int = 12, step: float = 3.05, x0: float = 1.6, y0: float = -1.0, bend: float = 34.0) -> list[tuple]:
    """Ряд чехлов дугой от камеры к морю: (x, y, угол хода)."""
    x, y, out = x0, y0, []
    for k in range(n):
        a = math.radians(90 - bend * (k / (n - 1) - 0.35))
        out.append((x, y, a))
        x, y = x + step * math.cos(a), y + step * math.sin(a)
    return out


def _frames(sim: dict, t0: float, slow: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Позы на кадры 0…n+1 (кадр 1 — первый кадр клипа, крайние — для смаза)."""
    P, Q = [], []
    for f in range(n + 2):
        tau = max(t0 + (f - 1) / 30 / slow, 0.0)
        p, q, _ = domino.sample({**sim, "flap": np.zeros(len(sim["t"]))}, tau)
        P.append(p)
        Q.append(q)
    return np.array(P), np.array(Q)


def bake_domino() -> dict:
    poses = row()
    sim = _run([(x, y, 0.02, _yaw(a - math.pi / 2)) for x, y, a in poses], 1.2, push=1.05, heading=poses[0][2])
    first = {}
    for t, k, v in sim["hits"]:                                     # первый удар по каждому чехлу
        if k > 0:
            first.setdefault(k, (t, k, v))
    if len(first) < len(poses) - 1:
        raise RuntimeError(f"волна не дошла: {len(first)} из {len(poses) - 1}")
    t0 = 0.45 * first[1][0]
    P, Q = _frames(sim, t0, SLOW["sc_sea_domino"], SHOTS["sc_sea_domino"][1])
    return {"pos": P, "quat": Q, "front": _wave(P), "hits": _heard(first.values(), t0, "sc_sea_domino", P)}


def _heard(hits, t0: float, shot: str, P) -> np.ndarray:
    """Удары для звука: (секунда клипа, сила 0…1, панорама −1…1)."""
    n, out = SHOTS[shot][1], []
    for t, k, v in hits:
        at = (t - t0) * SLOW[shot]
        if 0 <= at < n / 30:
            out.append((at, v, float(np.clip(P[min(int(at * 30) + 1, n), k, 0] / 14.0, -1, 1))))
    out = np.array(out).reshape(-1, 3)
    if len(out):
        out[:, 1] /= out[:, 1].max()
    return out


def _wave(P) -> np.ndarray:
    """Где волна на каждом кадре: чехол, который наклоняется сейчас (для фокуса и камеры)."""
    v = np.linalg.norm(np.diff(P, axis=0, append=P[-1:]), axis=2) + 1e-6
    return np.einsum("fk,fkc->fc", v ** 2 / (v ** 2).sum(1, keepdims=True), P)


def bake_slide(come: float = 198.0, rest_yaw: float = -9.0, at=(0.0, 2.2)) -> dict:
    """Чехол бросили по камню справа: касается плиты, скользит, разворачивается и замирает. На ровной плите итог
    не зависит от того, где и как повёрнут весь бросок, — поэтому готовое движение целиком ставим так, чтобы чехол
    остановился в at буквами к зрителю, а прилетел с направления come (подбираем, каким краем вперёд его бросить)."""
    best = None
    for lead in range(0, 360, 6):
        a = math.radians(lead)
        q = _ax((1, 0, 0), math.radians(-90 + 7))
        sim = _run([(0.0, 0.0, 1.5, q)], 0.75, vel=[1.95 * math.cos(a), 1.95 * math.sin(a), -0.2, 0.6, 0.9, 11.0])
        up, face = _axis(sim["quat"][-1, 0], (0, 0, 1)), _axis(sim["quat"][-1, 0], (0, -1, 0))
        if face[2] < 0.995 or np.abs(sim["pos"][-400:, 0] - sim["pos"][-1, 0]).max() > 0.03:
            continue
        turn = math.radians(rest_yaw) - math.atan2(-up[0], up[1])
        off = (math.degrees(a + turn) - come + 180) % 360 - 180
        if best is None or abs(off) < abs(best[0]):
            best = (off, lead, sim, turn)
    if best is None:
        raise RuntimeError("чехол не лёг логотипом вверх")
    off, lead, sim, turn = best
    c, s_ = math.cos(turn), math.sin(turn)
    P = sim["pos"] @ np.array([[c, s_, 0], [-s_, c, 0], [0, 0, 1.0]])
    Q = np.array([[_mul(_yaw(turn), q) for q in f] for f in sim["quat"]])
    mid = P[-1, 0] + _axis(Q[-1, 0], (0, 0, 4.0))
    P = P + np.array([at[0] - mid[0], at[1] - mid[1], 0.0])
    sim = {**sim, "pos": P, "quat": Q}
    gone = np.linalg.norm(P[:, 0] - P[-1, 0], axis=1)
    stop = sim["t"][np.where(gone > 0.05)[0][-1]]
    print(f"  бросок: край {lead}°, направление {come + off:.0f}°, путь {gone[0]:.1f} см, замер через {stop:.2f} с")
    n = SHOTS["sc_sea_slide"][1]
    t0 = float(sim["t"][np.argmax(gone < 8.4)])                    # с первого кадра чехол уже виден у края
    P, Q = _frames(sim, t0, SLOW["sc_sea_slide"], n)
    front = P[:, 0] + np.array([_axis(q, (0, 0, 4.0)) for q in Q[:, 0]])
    return {"pos": P, "quat": Q, "front": front, "hits": _heard(sim["hits"], t0, "sc_sea_slide", P)}


def _ax(axis, a) -> tuple:
    return (math.cos(a / 2), *(math.sin(a / 2) * v for v in axis))


def _mul(p, q) -> tuple:
    w1, x1, y1, z1 = p
    w2, x2, y2, z2 = q
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)


def bake() -> None:
    MOTION.mkdir(exist_ok=True)
    for shot, f in (("sc_sea_domino", bake_domino), ("sc_sea_slide", bake_slide)):
        got = f()
        np.savez_compressed(MOTION / f"{shot}.npz", **{k: v.astype(np.float32) for k, v in got.items()})
        print(f"  {shot}: {got['pos'].shape[1]} чехлов, {got['pos'].shape[0] - 2} кадров", flush=True)


def motion(shot: str) -> dict:
    z = np.load(MOTION / f"{shot}.npz", allow_pickle=False)
    return {k: z[k] for k in z.files}


# ------------------------------------------------------------------ сцена
def source_key(shot: str) -> str:
    """Что решает вид клипа: свой код и записи сцены, движение, свет/камень/море из фильма (но не камера фильма)."""
    import ast
    import hashlib

    def parts(path: Path, names: tuple) -> str:
        src = path.read_text(encoding="utf-8")
        got = []
        for node in ast.parse(src).body:
            who = ([node.name] if isinstance(node, ast.FunctionDef) else
                   [t.id for t in node.targets if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else [])
            if set(who) & set(names):
                got.append(ast.get_source_segment(src, node))
        return "\n".join(got)
    here = Path(__file__).resolve().parent
    own = parts(here / "sea_scenes.py", ("camera", "build", "render"))
    look = parts(here / "domino_film.py", ("CM", "SUN_AZ", "SUN_EL", "SKY_AZ", "HDRI", "HDRI_SUN_U", "stone", "table",
                                           "soft_sky", "world", "bounce", "sun", "settings", "look_quat", "TONE",
                                           "closed_case", "water", "_curves", "sea_off"))
    move = hashlib.sha1((MOTION / f"{shot}.npz").read_bytes()).hexdigest()
    return own + look + move + repr(SHOTS[shot][1:]) + repr(CAMS[shot])


def camera(shot: str, mv: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Место, цель и дистанция фокуса на кадры 0…n+1 (см): плавный проезд, фокус — на движущемся чехле."""
    n = len(mv["pos"])
    (_, p0, t0), (_, p1, t1) = CAMS[shot]
    w = domino._smooth01(np.linspace(-0.08, 1.08, n))[:, None]
    P, T = np.array(p0) * (1 - w) + np.array(p1) * w, np.array(t0) * (1 - w) + np.array(t1) * w
    d = (T - P) / np.linalg.norm(T - P, axis=1, keepdims=True)
    f = np.sum((mv["front"] - P) * d, 1)
    k = np.hanning(17)
    f = np.convolve(np.pad(f, 8, mode="edge"), k / k.sum(), mode="valid")
    return P, T, f


def build(shot: str, model: str, color: str, frames: int, tune: dict | None = None):
    """Сцена как у blender_scenes.build. Свет — закат, для него цвет двойника уже подобран: tune студии не нужен."""
    import bpy
    from mathutils import Vector
    from render3d import case_look as cl, domino_film as film
    cl.brand_logo()
    hdri = film.get_hdri(Path("work/film/venice_sunset_1k.hdr"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    mv = motion(shot)
    base = film.closed_case(color)
    base.hide_render = base.hide_viewport = True
    objs, C = [], film.CM
    for k in range(mv["pos"].shape[1]):
        ob = bpy.data.objects.new(f"c{k:02d}", base.data)
        sc.collection.objects.link(ob)
        ob.rotation_mode = "QUATERNION"
        prev = None
        for f in range(len(mv["pos"])):
            q = mv["quat"][f, k]
            q = -q if prev is not None and float((q * prev).sum()) < 0 else q
            prev = q
            ob.location, ob.rotation_quaternion = mv["pos"][f, k] * C, q
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_quaternion", frame=f)
        objs.append(ob)
    film.table()
    film.world(hdri)
    film.sea_off(film.water(len(mv["pos"])), film.sun(), film.bounce())
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera, cam.rotation_mode = cam, "QUATERNION"
    cd.sensor_fit, cd.sensor_height, cd.sensor_width, cd.lens = "VERTICAL", 36.0, 20.25, 40
    cd.clip_start, cd.clip_end = 0.02, 500
    cd.dof.use_dof, cd.dof.aperture_blades, cd.dof.aperture_fstop = True, 0, 0.9
    P, T, F = camera(shot, mv)
    prev = None
    for f in range(len(P)):
        cam.location, q = Vector(P[f]) * C, film.look_quat(P[f], T[f])
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        cam.rotation_quaternion, cd.dof.focus_distance = q, float(F[f]) * C
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    sc.frame_start, sc.frame_end = 1, frames
    sc.frame_set(1)
    return sc, {"rig_curves": 0, "thickness": domino.T, "objs": objs, "case": objs[0]}


def render(sc, out: Path, samples: int, res: tuple[int, int], still: float | None = None,
           part: tuple[int, int] | None = None) -> list[Path]:
    """Как blender_library.render, но со светом и цветом фильма."""
    import bpy
    from render3d import domino_film as film
    film.settings(sc, 1.0, samples)
    sc.render.resolution_x, sc.render.resolution_y = res
    out.mkdir(parents=True, exist_ok=True)
    frames = [max(1, round(still * sc.frame_end))] if still is not None else list(range(1, sc.frame_end + 1))
    if part and still is None:
        frames = frames[part[0]::part[1]]
    got = []
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = str(out / f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        got.append(out / f"f{f:04d}.png")
    return got


def main(argv=None) -> int:
    import sys
    import time
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["bake"]:
        bake()
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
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
    sc, _ = build(a.shot, a.model, a.color, a.frames or SHOTS[a.shot][1])
    part = tuple(int(x) for x in a.part.split("/")) if a.part else None
    paths = render(sc, a.out, max(a.samples, 40), tuple(int(x) for x in a.res.split("x")), a.still, part)
    print(f"{a.shot}/{a.color}: {len(paths)} кадров за {time.time() - t0:.0f} с → {a.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
