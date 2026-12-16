"""Поза чехла в кадре для 3D-переходов (инструкция 3D, раздел 2, «Механика»).

case_pose()  — маска чехла по цвету (чёрный / коньяк) → центр, размер, угол в плоскости (minAreaRect),
               уверенность. Работает на кадре того клипа, который реально идёт в ролик (после
               стабилизации и кадрирования), с учётом наезда pushIn из плана.
ask_angles() — наклон чехла (yaw / pitch) по двум кадрам — Claude API, ±15° достаточно.
landing()    — проверка 3d_landing: IoU маски 3D-чехла в последнем кадре перехода и чехла в плане B,
               разница угла в плоскости.

Соглашения об углах совпадают с three.js в Case3D.tsx:
  yaw  > 0 — левый край чехла ближе к камере, правый дальше (поворот вокруг вертикали);
  pitch > 0 — верхний край ближе к камере;
  roll > 0 — чехол повёрнут против часовой стрелки на экране.
"""
from __future__ import annotations

import base64
import json
import math
from pathlib import Path

W, H = 1080, 1920


def read_frame(clip: Path, idx: int):
    import cv2
    cap = cv2.VideoCapture(str(clip))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, idx)))
    ok, fr = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"нет кадра {idx} в {clip.name}")
    if fr.shape[1] != W or fr.shape[0] != H:
        fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
    return fr


def case_mask(fr, color: str):
    """Маска чехла: чёрный — тёмный и почти без цвета; коньяк — насыщенный оранжево-коричневый.
    Белые перчатки, серый фон и бумага в маску не попадают. Берём самый крупный кусок и его оболочку."""
    import cv2
    import numpy as np
    small = cv2.resize(fr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a, b = lab[..., 1] - 128, lab[..., 2] - 128
    chroma = np.sqrt(a * a + b * b)
    hue = np.degrees(np.arctan2(b, a))
    if color == "black":
        m = (L < 30) & (chroma < 14)
    else:
        # кожа рук: краснее (оттенок 26–34° против 43–57° у коньячной эко-кожи на улице и в студии) и бледнее
        # (насыщенность/светлота ≈ 0.5–0.8 против ≈ 1) — без этого чехол в руках сливался с пальцами
        # (владелец 04.12, уличные 3D-переходы; замер по кадрам у фонтана, IMG_8801)
        m = (chroma > 20) & (hue > 36) & (hue < 75) & (L < 62) & (L > 12) & (chroma > 0.6 * L)
    m = m.astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(m)
    if n <= 1:
        return None, 0.0
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    comp = (lbl == k).astype(np.uint8)
    cnts, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
    full = np.zeros_like(comp)
    cv2.fillPoly(full, [hull], 1)
    solidity = float(comp.sum()) / max(1.0, float(full.sum()))
    full = cv2.resize(full, (W, H), interpolation=cv2.INTER_NEAREST)
    return full, solidity


def case_pose(clip: Path, idx: int, color: str, scale: float = 1.0, dy: float = 0.0, min_solidity: float = 0.5) -> dict:
    """Поза чехла на кадре idx клипа. scale — наезд кадра в ролике (pushIn) в этот момент, dy — сдвиг вниз, px."""
    import cv2
    import numpy as np
    fr = read_frame(clip, idx)
    mask, solidity = case_mask(fr, color)
    if mask is None:
        return {"ok": False, "why": "чехол не найден по цвету"}
    if scale != 1.0 or dy:                              # кадр в ролике увеличен вокруг центра и сдвинут
        M = np.float32([[scale, 0, W / 2 * (1 - scale)], [0, scale, H / 2 * (1 - scale) + dy]])
        mask = cv2.warpAffine(mask, M, (W, H), flags=cv2.INTER_NEAREST)
        fr = cv2.warpAffine(fr, M, (W, H))
    area = float(mask.sum()) / (W * H)
    ys, xs = np.nonzero(mask)
    if len(xs) < 50:
        return {"ok": False, "why": "чехол вне кадра"}
    (cx, cy), (rw, rh), ang = cv2.minAreaRect(np.column_stack([xs, ys]).astype(np.float32))
    # чехол почти квадратный: угол в плоскости берём в пределах ±45°, «высота» — сторона ближе к вертикали
    roll = -((ang + 45) % 90 - 45)                     # cv2: по часовой (y вниз) → у нас против часовой > 0
    a0 = math.radians(ang)
    side_w_vert = abs(math.sin(a0))                    # насколько сторона rw близка к вертикали
    h_px = rw if side_w_vert > 0.7071 else rh
    w_px = rh if side_w_vert > 0.7071 else rw
    edge = xs.min() < 8 or ys.min() < 8 or xs.max() > W - 9 or ys.max() > H - 9
    # пальцы и перчатки закрывают часть чехла — маска «с выемками» нормальна, её закрывает оболочка;
    # край кадра допустим, если чехол виден почти целиком (обрезан не больше чем с одной стороны)
    sides = sum([xs.min() < 8, ys.min() < 8, xs.max() > W - 9, ys.max() > H - 9])
    ok = 0.012 <= area <= 0.6 and solidity >= min_solidity and sides <= 2
    why = [] if ok else [w for w, bad in (("чехол слишком мал/велик в кадре", not 0.012 <= area <= 0.6),
                                         (f"маска рваная (заполнение {solidity:.2f})", solidity < min_solidity),
                                         ("чехол обрезан краями кадра", sides > 2)) if bad]
    return {"ok": ok, "why": "; ".join(why), "cx": round(cx, 1), "cy": round(cy, 1), "h": round(h_px, 1),
            "w": round(w_px, 1), "roll": round(roll, 1), "area": round(area, 4), "solidity": round(solidity, 3),
            "frame": fr, "mask": mask}


ANGLES = {
    "type": "object",
    "properties": {
        "a": {"type": "object", "properties": {"yaw": {"type": "number"}, "pitch": {"type": "number"}},
              "required": ["yaw", "pitch"], "additionalProperties": False},
        "b": {"type": "object", "properties": {"yaw": {"type": "number"}, "pitch": {"type": "number"}},
              "required": ["yaw", "pitch"], "additionalProperties": False},
        "confident": {"type": "boolean"},
    },
    "required": ["a", "b", "confident"],
    "additionalProperties": False,
}


def _jpg(fr) -> str:
    import cv2
    small = cv2.resize(fr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    return base64.standard_b64encode(cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()).decode()


def ask_angles(client, usage, frA, frB, model: str) -> dict:
    """Наклон чехла на двух кадрах (yaw / pitch, градусы) — Claude, ±15° достаточно."""
    content = [{"type": "text", "text": "Image A"},
               {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _jpg(frA)}},
               {"type": "text", "text": "Image B"},
               {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _jpg(frB)}},
               {"type": "text", "text": (
                   "Each image shows a small flat square case (like a mini wallet, 7.6 × 8 × 1 cm). For each image "
                   "estimate how the case is turned relative to the camera, in degrees (±15° accuracy is fine):\n"
                   "- yaw: rotation around the vertical axis. 0 = front face straight to the camera. Positive = the "
                   "LEFT edge is closer to the camera and the RIGHT edge farther. ±90 = only the thin edge is seen.\n"
                   "- pitch: rotation around the horizontal axis. Positive = the TOP edge is closer to the camera.\n"
                   "confident = false if the case is mostly hidden by hands or you cannot tell.")}]
    # 16.12 x16b: «Expecting value: line 1 column 1» — 400 токенов не хватало (ответ обрывался до JSON) и
    # переход убирался целиком; запас 1500 (Haiku: < $0.001), пустой/оборванный ответ → None (угол по маске)
    resp = client.beta.messages.create(
        model=model, max_tokens=1500, messages=[{"role": "user", "content": content}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": ANGLES}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if usage:
        usage.add(resp)
    txt = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not txt or getattr(resp, "stop_reason", None) in ("max_tokens", "refusal"):
        return {"confident": False, "why": f"нет ответа ({getattr(resp, 'stop_reason', None)})"}
    r = json.loads(txt)
    for k in ("a", "b"):
        r[k]["yaw"] = max(-90.0, min(90.0, float(r[k]["yaw"])))
        r[k]["pitch"] = max(-60.0, min(60.0, float(r[k]["pitch"])))
    return r


def landing(final_video: Path, idx: int, color: str, target: dict, debug: Path | None = None) -> dict:
    """3d_landing: маска 3D-чехла в кадре ролика idx против маски чехла плана B (раздел 7).
    debug — картинка для отчёта: кадр ролика, контур 3D-чехла (зелёный) и чехла плана B (красный)."""
    import numpy as np
    p = case_pose(final_video, idx, color)
    if "mask" not in p:
        return {"ok": False, "iou": 0.0, "angle_diff": None, "why": p.get("why")}
    a, b = p["mask"].astype(bool), target["mask"].astype(bool)
    iou = float((a & b).sum()) / max(1.0, float((a | b).sum()))
    d = abs(((p["roll"] - target["roll"]) + 45) % 90 - 45)
    if debug is not None:
        try:
            import cv2
            img = p["frame"].copy()
            for m_, col in ((b, (0, 0, 255)), (a, (0, 200, 0))):
                cs, _ = cv2.findContours(m_.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                cv2.drawContours(img, cs, -1, col, 6)
            side = np.hstack([cv2.resize(img, (540, 960)), cv2.resize(target["frame"], (540, 960))])
            cv2.putText(side, f"IoU {iou:.2f}  roll {d:.1f}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
            cv2.imwrite(str(debug), side, [cv2.IMWRITE_JPEG_QUALITY, 85])
        except Exception:                                # noqa: BLE001 — картинка для отчёта не обязательна
            pass
    return {"ok": iou >= 0.8 and d <= 5, "iou": round(iou, 3), "angle_diff": round(d, 1)}


def pose_for_3d(p: dict, angles: dict | None) -> dict:
    """Поза для Case3D (без кадра и маски)."""
    out = {k: p[k] for k in ("cx", "cy", "h", "w", "roll")}
    out["yaw"] = (angles or {}).get("yaw", 0.0)
    out["pitch"] = (angles or {}).get("pitch", 0.0)
    if angles is None and p["w"] < 0.9 * 0.95 * p["h"]:
        # без Claude: поворот по сужению лицевой стороны (знак неизвестен — берём положительный)
        out["yaw"] = round(math.degrees(math.acos(min(1.0, p["w"] / (0.95 * p["h"])))), 1)
    return out
