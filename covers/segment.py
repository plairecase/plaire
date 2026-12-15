"""Маски обложки (covers v3 §5.1): «чехол» и «чехол + рука».

Основная модель — rembg `birefnet-general`, проверочная — `isnet-general-use` (QC §7: IoU масок двух моделей ≥ 0.9,
иначе студийные фоны B2–B4 для кадра запрещены). Модели кэшируются в ~/.u2net (actions/cache в workflow).
Маска чехла = передний план ∩ оболочка чехла по цвету (analyze.pose3d.case_mask); «чехол + рука» — куски переднего
плана, которые касаются чехла. Без rembg — запасной путь GrabCut по цвету (маска считается нечистой).
"""
from __future__ import annotations

import os

PRIMARY, SECOND = "birefnet-general", "isnet-general-use"
WORK = (1080, 1920)        # рабочее разрешение масок (ш × в)
_sessions: dict = {}


def _session(name: str):
    if name not in _sessions:
        import onnxruntime as ort
        from rembg import new_session
        # birefnet по умолчанию берёт ~10 ГБ (арена памяти onnxruntime) — у раннера GitHub 16 ГБ на всё;
        # без арены и шаблонов памяти — в разы меньше, скорость почти та же
        so = ort.SessionOptions()
        so.enable_cpu_mem_arena = False
        so.enable_mem_pattern = False
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        _sessions[name] = new_session(name, sess_opts=so, providers=["CPUExecutionProvider"])
    return _sessions[name]



def rembg_mask(img_bgr, model: str):
    """Маска переднего плана 0..1 (float32) того же размера, что кадр.
    birefnet на CPU берёт 7–8 ГБ памяти — считаем его в отдельном процессе: память сразу возвращается рендеру."""
    if model.startswith("birefnet") and not os.environ.get("PLAIRE_REMBG_CHILD"):
        return _child_mask(img_bgr, model)
    return _mask_here(img_bgr, model)


def _child_mask(img_bgr, model: str):
    import subprocess
    import sys
    import tempfile
    from pathlib import Path

    import cv2
    import numpy as np
    with tempfile.TemporaryDirectory() as td:
        src, dst = Path(td) / "in.png", Path(td) / "out.npy"
        cv2.imwrite(str(src), img_bgr)
        res = subprocess.run([sys.executable, "-m", "covers.segment", str(src), str(dst), model],
                             cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, timeout=600,
                             env={**os.environ, "PLAIRE_REMBG_CHILD": "1"})
        if res.returncode != 0 or not dst.exists():
            raise RuntimeError(f"{model}: процесс завершился с кодом {res.returncode} {res.stderr.strip()[-200:]}")
        return np.load(dst)


def _mask_here(img_bgr, model: str):
    import cv2
    import numpy as np
    from PIL import Image
    from rembg import remove
    rgb = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    m = remove(rgb, session=_session(model), only_mask=True, post_process_mask=False)
    m = np.asarray(m, dtype=np.float32) / 255.0
    if m.shape[:2] != img_bgr.shape[:2]:
        m = cv2.resize(m, (img_bgr.shape[1], img_bgr.shape[0]), interpolation=cv2.INTER_LINEAR)
    return m


def available() -> bool:
    if os.environ.get("PLAIRE_NO_REMBG"):
        return False
    import importlib.util
    return importlib.util.find_spec("rembg") is not None


def _grabcut(fr, hull):
    import cv2
    import numpy as np
    small = cv2.resize(fr, (540, 960), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hull.astype(np.uint8), (540, 960), interpolation=cv2.INTER_NEAREST)
    gc = np.full(hs.shape, cv2.GC_BGD, np.uint8)
    gc[cv2.dilate(hs, np.ones((25, 25), np.uint8)) > 0] = cv2.GC_PR_BGD
    gc[hs > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(hs, np.ones((15, 15), np.uint8)) > 0] = cv2.GC_FGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(small, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    m = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
    return cv2.resize(m, (fr.shape[1], fr.shape[0]), interpolation=cv2.INTER_LINEAR)


def _color_fill(fr, hull):
    """Коньячная кожа по цвету (как analyze.pose3d.case_mask), закрытая и без дыр, в пределах оболочки."""
    import cv2
    import numpy as np
    lab = cv2.cvtColor(fr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    a, b = lab[..., 1] - 128, lab[..., 2] - 128
    chroma = np.sqrt(a * a + b * b)
    hue = np.degrees(np.arctan2(b, a))
    m = ((chroma > 16) & (hue > 30) & (hue < 80) & (L > 8)).astype(np.uint8)
    m &= cv2.dilate(hull, np.ones((15, 15), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    inv = (1 - m).astype(np.uint8)
    ff = inv.copy()
    cv2.floodFill(ff, np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8), (0, 0), 2)
    filled = m | (ff == 1).astype(np.uint8)                 # дыры (тиснение, швы) — внутри чехла
    return filled if filled.sum() > 0.6 * hull.sum() else hull


def _edges(binm, pad: int = 6) -> set[str]:
    out = set()
    if binm[:pad].any():
        out.add("top")
    if binm[-pad:].any():
        out.add("bottom")
    if binm[:, :pad].any():
        out.add("left")
    if binm[:, -pad:].any():
        out.add("right")
    return out


def iou(a, b) -> float:
    inter = float((a & b).sum())
    union = float((a | b).sum())
    return inter / union if union else 0.0


def masks(fr, color: str, check: bool = True) -> dict | None:
    """fr — кадр 1080×1920 (BGR). → {"case", "fg" (float 0..1), "iou", "clean", "touch", "model"} или None."""
    import cv2
    import numpy as np
    from analyze.pose3d import case_mask
    hull, solidity = case_mask(fr, color)
    if hull is None or hull.sum() < 2000:
        return None
    hull = hull.astype(np.uint8)
    use_rembg = available()
    model, second = PRIMARY, SECOND
    if use_rembg:
        try:
            fg = rembg_mask(fr, PRIMARY)
        except Exception as e:                           # noqa: BLE001 — не хватило памяти / модель не скачалась
            print(f"  обложка: rembg {PRIMARY}: {e}", flush=True)
            model, second = SECOND, None                 # isnet без второй модели → маска «нечистая» (без B2–B4)
            try:
                fg = rembg_mask(fr, SECOND)
            except Exception as e2:                      # noqa: BLE001
                print(f"  обложка: rembg {SECOND}: {e2}", flush=True)
                use_rembg = False
    if not use_rembg:
        fg = _grabcut(fr, hull)
    fgb = fg > 0.5
    region = hull
    if color != "black":                                 # коньяк: форма по цвету (вогнутые края — без коробки за ним)
        region = _color_fill(fr, hull)
    if color != "black":
        # без расширения: край коньяка — по цвету; серые пиксели у края (коробка/тень за чехлом) убираем
        lab = cv2.cvtColor(fr, cv2.COLOR_BGR2LAB).astype(np.float32)
        grey = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128) < 12
        band = (region > 0) & ~(cv2.erode(region, np.ones((13, 13), np.uint8)) > 0)
        case = fgb & (region > 0) & ~(band & grey)
        case = cv2.morphologyEx(case.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    else:
        near = cv2.dilate(region, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
        case = (fgb & near)
    if case.sum() < 0.5 * hull.sum():                    # передний план не нашёл чехол — маска по цвету
        case = hull > 0
    # «чехол + рука»: куски переднего плана рядом с чехлом, которые входят в кадр с края (рука, пальцы).
    # Отдельные предметы (коробка, телефон на столе) в вырез не идут — для B1/B5 они остаются размытым фоном.
    case_d = cv2.dilate(case.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    rest = (fgb & ~case_d).astype(np.uint8)
    n, lbl = cv2.connectedComponents(rest)
    near = cv2.dilate(case.astype(np.uint8), np.ones((31, 31), np.uint8)) > 0
    obj = case.copy()
    ycc = cv2.cvtColor(fr, cv2.COLOR_BGR2YCrCb)
    skin = (ycc[..., 1] >= 135) & (ycc[..., 1] <= 180) & (ycc[..., 2] >= 85) & (ycc[..., 2] <= 135) & (ycc[..., 0] > 60)
    glove = (ycc[..., 0] > 150) & (np.abs(ycc[..., 1].astype(int) - 128) < 12) & (np.abs(ycc[..., 2].astype(int) - 128) < 12)
    for k in range(1, n):
        comp = lbl == k
        # рука — кусок у края кадра рядом с чехлом и по цвету кожа (коробка/телефон у края в вырез не идут)
        if (comp & near).any() and _edges(comp) and (float(skin[comp].mean()) >= 0.35 or
                                                    float(glove[comp].mean()) >= 0.5):
            obj |= comp
    # мягкий край 1–2 px, без ореола: альфа основной модели внутри объекта
    case_soft = cv2.GaussianBlur(case.astype(np.float32), (3, 3), 0)
    near_obj = cv2.dilate(obj.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
    fg_soft = np.maximum(fg * near_obj, case_soft).astype(np.float32)
    m_iou = 0.0
    if use_rembg and check and second:
        try:
            fg2 = rembg_mask(fr, second) > 0.5
            ys, xs = np.nonzero(cv2.dilate(obj.astype(np.uint8), np.ones((41, 41), np.uint8)))
            roi = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
            m_iou = iou(obj[roi], fg2[roi] & (cv2.dilate(obj.astype(np.uint8), np.ones((41, 41), np.uint8))[roi] > 0))
        except Exception as e:                           # noqa: BLE001
            print(f"  обложка: rembg {SECOND}: {e}", flush=True)
    return {"case": case_soft, "fg": fg_soft, "iou": round(m_iou, 3), "clean": bool(use_rembg and second and m_iou >= 0.9),
            "touch": sorted(_edges(obj)), "model": model if use_rembg else "grabcut", "solidity": round(solidity, 3)}


def mask_check(mk: dict, fr, color: str, tol: float = 0.25, holes_max: float = 0.02) -> tuple[bool, str]:
    """Проверка маски BiRefNet (движки качества, этап C §4.1): площадь рамки маски ≈ рамке чехла по цвету
    (analyze.pose3d.case_mask, независимый детектор) ±25 %, дыр внутри маски не больше 2 % её площади."""
    import cv2
    import numpy as np
    from analyze.pose3d import case_mask
    m = (mk["case"] > 0.5).astype(np.uint8)
    if m.sum() < 500:
        return False, "маска чехла пустая"
    hull, _ = case_mask(fr, color)
    if hull is not None and hull.sum() > 2000:
        def _area(b):
            ys, xs = np.nonzero(b)
            return float((xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1))
        r = _area(m) / _area(hull > 0)
        if abs(r - 1) > tol:
            return False, f"маска не по размеру чехла ({r:.0%} рамки)"
    ff = m.copy()
    ff = np.pad(ff, 1)
    cv2.floodFill(ff, None, (0, 0), 1)
    holes = float((ff[1:-1, 1:-1] == 0).sum())
    hr = holes / float(m.sum())
    if hr > holes_max:
        return False, f"дыры в маске {hr:.1%} > 2 %"
    return True, ""


if __name__ == "__main__":                               # дочерний процесс для birefnet (см. rembg_mask)
    import sys

    import cv2
    import numpy as np
    _src, _dst, _model = sys.argv[1:4]
    np.save(_dst, _mask_here(cv2.imread(_src), _model).astype(np.float32))
