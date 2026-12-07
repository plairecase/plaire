"""Выбор кадра для обложки (covers v3 §3).

Кадр берётся из исходника в полном разрешении (не из готового ролика), только из отрезков, вошедших в ролик.
Кандидаты — 4 кадра в секунду. Отсев без API: резкость (дисперсия Лапласиана на чехле не ниже медианы клипа),
чехол виден целиком, достаточно крупный, без пересвета/провала, без лица, есть место под текст, кадр не
использовался (файл + тайм-код ± 1 с, pHash < 10). Топ-6 → один дешёвый вызов Claude (миниатюры 512 px) или,
если бюджет исчерпан / API недоступен, — первый по сумме баллов.
"""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920
FPS = 4
TOP_N = 6
MIN_AREA = 0.18 / 1.5 ** 2        # ≥ 18 % площади после кропа при увеличении ≤ 1.5×
CLIP_MAX = 0.02                    # клиппинг на чехле < 2 %
PHASH_MIN = 10                     # расстояние pHash к архивным кадрам
FACE_MODEL = Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"
_face = {}


def _tm(hdr: bool) -> str:
    from planner.media import TONEMAP
    return TONEMAP["mobius"] + "," if hdr else ""


def _crop916(cx: float) -> str:
    """Кроп 9:16 в полном разрешении исходника, по центру чехла (как в нарезке роликов)."""
    return (f"crop='min(iw,trunc(ih*9/16/2)*2)':'min(ih,trunc(iw*16/9/2)*2)':"
            f"'max(0,min(iw-ow,iw*{cx:.3f}-ow/2))':'(ih-oh)/2'")


def _cx(bbox) -> float:
    return (bbox[0] + bbox[2] / 2) if bbox and len(bbox) >= 3 and bbox[2] > 0 else 0.5


def frames(src: Path, start: float, dur: float, hdr: bool, bbox) -> list[tuple[float, object]]:
    """Кадры отрезка 4 к/с, кроп 9:16 → 1080×1920 (для оценки)."""
    import numpy as np
    from planner.media import band_crop
    band = band_crop(src, start + dur / 2)
    for tm in ([_tm(hdr), ""] if hdr else [""]):
        vf = f"{tm}{band}{_crop916(_cx(bbox))},scale={W}:{H}:flags=area,fps={FPS}"
        res = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
                              "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=600)
        n = len(res.stdout) // (W * H * 3)
        if res.returncode == 0 and n:
            arr = np.frombuffer(res.stdout[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)
            return [(round(start + (i + 0.5) / FPS, 3), arr[i].copy()) for i in range(n)]
    return []


def full_frame(src: Path, t: float, hdr: bool, bbox):
    """Один кадр в полном разрешении исходника (кроп 9:16, без масштаба)."""
    import cv2
    import numpy as np
    from planner.media import band_crop
    band = band_crop(src, t)
    for tm in ([_tm(hdr), ""] if hdr else [""]):
        res = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                              "-vf", f"{tm}{band}{_crop916(_cx(bbox))}", "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True, timeout=300)
        if res.returncode == 0 and res.stdout:
            img = cv2.imdecode(np.frombuffer(res.stdout, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                return img
    raise RuntimeError(f"кадр {src.name}@{t:.2f} не извлёкся")


def _faces(fr) -> int:
    """Лица в кадре (YuNet, MIT). Без модели — 0."""
    import cv2
    if not FACE_MODEL.exists():
        return 0
    small = cv2.resize(fr, (360, 640), interpolation=cv2.INTER_AREA)
    if "d" not in _face:
        _face["d"] = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (360, 640), 0.8, 0.3, 50)
    _, found = _face["d"].detect(small)
    if found is None:
        return 0
    return sum(1 for f in found if f[2] >= 0.03 * 360)          # лицо шире 3 % кадра


def measure(fr, color: str) -> dict | None:
    """Оценка кадра без API. None + причина в ключе "why" — кадр не подходит."""
    import cv2
    import numpy as np
    from analyze.pose3d import case_mask
    hull, solidity = case_mask(fr, color)
    if hull is None:
        return {"why": "чехол не найден"}
    m = hull > 0
    area = float(m.mean())
    ys, xs = np.nonzero(m)
    x0, x1, y0, y1 = xs.min() / W, (xs.max() + 1) / W, ys.min() / H, (ys.max() + 1) / H
    if x0 < 0.004 or y0 < 0.004 or x1 > 0.996 or y1 > 0.996:
        return {"why": "чехол у края кадра (виден не целиком)"}
    if solidity < 0.6:                                   # маска по цвету рваная (блики, пальцы поперёк)
        return {"why": f"чехол по цвету цельный на {solidity:.0%} (< 60 %)"}
    if area < MIN_AREA:
        return {"why": f"чехол {area:.1%} кадра — мелко"}
    gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
    ring = cv2.dilate(m.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F)[ring].var())
    px = fr[m]
    clip = float(((px.max(axis=1) >= 254) | (px.max(axis=1) <= 1)).mean())
    if clip >= CLIP_MAX:
        return {"why": f"пересвет/провал на чехле {clip:.1%}"}
    if _faces(fr):
        return {"why": "в кадре лицо"}
    top_free, bottom_free = y0 >= 0.35, y1 <= 0.50
    if not (top_free or bottom_free):
        return {"why": "нет места под текст (ни сверху, ни снизу)"}
    return {"why": None, "area": round(area, 4), "solidity": round(solidity, 3), "sharp": sharp,
            "clip": round(clip, 4), "bbox": [round(x0, 4), round(y0, 4), round(x1 - x0, 4), round(y1 - y0, 4)],
            "top_free": top_free, "bottom_free": bottom_free}


def used_before(src_name: str, t: float, ph: str, index: dict) -> str | None:
    from agents.similarity import hamming
    for it in index.get("items", []):
        fr = it.get("frame_src") or {}
        if fr.get("file") == src_name and abs(float(fr.get("t", -9)) - t) <= 1.0:
            return f"кадр уже был на обложке {it.get('id')}"
        if it.get("frame_phash") and hamming(it["frame_phash"], ph) < PHASH_MIN:
            return f"похож на кадр обложки {it.get('id')} (pHash < {PHASH_MIN})"
    return None


LAST_REJECTED: dict[str, int] = {}                     # почему отсеяны кадры последнего ролика (для отчёта)


def rejected_text(rej: dict) -> str:
    return ", ".join(f"{k}: {v}" for k, v in sorted(rej.items(), key=lambda x: -x[1]))


def candidates(segments: list, get_src, color: str, index: dict, log=print,
               visible: dict | None = None) -> list[dict]:
    """Все годные кадры отрезков ролика, лучшие первыми. segments — planner.templates.Segment;
    visible — доля видимого чехла по индексу клипов (shot_id → case_visible_ratio), < 0.8 — план пропускаем."""
    import cv2
    import numpy as np
    from agents.similarity import phash
    seen, out, rejected = set(), [], {}
    for sg in segments:
        key = (sg.name, round(sg.src_start, 1))
        if sg.shot_id.endswith("#loop") or key in seen:
            continue                                     # луп — повтор первого плана
        seen.add(key)
        vr = (visible or {}).get(sg.shot_id)
        if vr is not None and vr < 0.8:
            rejected["чехол виден < 80 % (индекс)"] = rejected.get("чехол виден < 80 % (индекс)", 0) + 1
            continue
        try:
            fr_list = frames(get_src(sg.name), sg.src_start, sg.src_dur, sg.hdr, sg.bbox)
        except Exception as e:                           # noqa: BLE001
            log(f"  обложка: кадры {sg.name}: {e}")
            continue
        clip_c = []
        for t, fr in fr_list:
            m = measure(fr, color)
            if m["why"]:
                rejected[m["why"].split(" (")[0]] = rejected.get(m["why"].split(" (")[0], 0) + 1
                continue
            ph = phash(fr)
            why = used_before(sg.name, t, ph, index)
            if why:
                rejected["кадр уже был на обложке"] = rejected.get("кадр уже был на обложке", 0) + 1
                continue
            clip_c.append({"file": sg.name, "t": t, "hdr": sg.hdr, "bbox_src": sg.bbox, "phash": ph,
                           "shot": sg.shot_id, "thumb": cv2.resize(fr, (540, 960), interpolation=cv2.INTER_AREA), **m})
        if clip_c:                                       # резкость — не ниже медианы клипа (без смаза)
            med = float(np.median([c["sharp"] for c in clip_c]))
            for c in clip_c:
                if c["sharp"] >= med:
                    c["sharp_rel"] = c["sharp"] / max(med, 1e-6)
                    out.append(c)
    for c in out:
        c["score"] = round(min(c["sharp_rel"], 2.0) + c["solidity"] + (1 - abs(c["area"] - 0.25) * 2)
                           + (1 - abs(c["bbox"][0] + c["bbox"][2] / 2 - 0.5)) + (0.3 if c["top_free"] else 0), 3)
    out.sort(key=lambda c: -c["score"])
    LAST_REJECTED.clear()
    LAST_REJECTED.update(rejected)
    if rejected:
        log("  обложка: отсеяно — " + rejected_text(rejected))
    # кадры, отстоящие друг от друга ≥ 1 с (иначе топ-6 — шесть соседних кадров одного момента)
    picked: list[dict] = []
    for c in out:
        if all(c["file"] != p["file"] or abs(c["t"] - p["t"]) >= 1.0 for p in picked):
            picked.append(c)
    return picked


ASK = ("These are candidate frames from a product video of Plaire, a slim eco-leather condom case that looks like a "
       "mini wallet. Which frame best sells the product and looks like a photo rather than a video still: the "
       "clearest angle, a beautiful moment of action (opening, a hand, a pocket), a clean composition? "
       "Answer with the frame number and a short reason in Russian.")
SCHEMA = {"type": "object", "properties": {"best": {"type": "integer"}, "reason": {"type": "string"}},
          "required": ["best", "reason"], "additionalProperties": False}


def ask_best(cands: list[dict], client, model: str, usage=None) -> tuple[int, str]:
    """Один вызов Claude (дешёвая модель с vision): какой из кадров лучше. → (индекс, причина)."""
    import cv2
    content = []
    for i, c in enumerate(cands, 1):
        th = cv2.resize(c["thumb"], (288, 512), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", th, [cv2.IMWRITE_JPEG_QUALITY, 82])
        content += [{"type": "text", "text": f"Frame {i}:"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.standard_b64encode(buf.tobytes()).decode("ascii")}}]
    content.append({"type": "text", "text": ASK})
    resp = client.messages.create(model=model, max_tokens=400, messages=[{"role": "user", "content": content}],
                                  output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}})
    if usage is not None:
        usage.add(resp)
    if resp.stop_reason == "refusal":
        raise RuntimeError("модель отказалась отвечать")
    r = json.loads("".join(b.text for b in resp.content if b.type == "text"))
    k = int(r["best"]) - 1
    if not 0 <= k < len(cands):
        raise RuntimeError(f"ответ вне диапазона: {r['best']}")
    return k, str(r.get("reason", ""))[:200]
