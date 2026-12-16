"""QC обложки (covers v3 §7). Провал — новая попытка со следующим кадром или рецептом (всего 3).

Автоматически: формат файла; ΔE на маске чехла ≤ 3, площадь чехла, клиппинг; качество маски для B2–B4;
текст в безопасных зонах, контраст ≥ 4.5:1, текст = cover_text сценариста; ≤ 2 графических элемента, нет красного;
уникальность (рецепт, SSIM < 0.75 и pHash ≥ 12 к последним 30, кадр не использован); кроп 3:4 и миниатюра 360 px.
Визуально — один дешёвый вызов Claude: настоящее фото, цвет чехла, читаемость, артефакты выреза.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

W, H = 1080, 1920
MAX_BYTES = 1_500_000
DE_MAX = 3.0
AREA_MIN = 0.18
SSIM_MAX, PHASH_MIN, RECENT = 0.75, 12, 30
GRID = (240, 1680)              # кроп 3:4 (1080×1440) по центру — сетка профиля
THUMB_MIN_PX = 12               # высота строки заголовка на миниатюре 360 px


def ssim(a, b) -> float:
    """SSIM (окно Гаусса 11 × σ 1.5) уменьшенных серых обложек 108×192."""
    import cv2
    import numpy as np
    def g(x):
        x = x if x.ndim == 2 else cv2.cvtColor(x, cv2.COLOR_BGR2GRAY)
        return cv2.resize(x, (108, 192), interpolation=cv2.INTER_AREA).astype(np.float64)
    a, b = g(a), g(b)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)        # noqa: E731
    ma, mb = blur(a), blur(b)
    va, vb, cov = blur(a * a) - ma ** 2, blur(b * b) - mb ** 2, blur(a * b) - ma * mb
    m = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))
    return float(m.mean())


def thumb_b64(img) -> str:
    """Миниатюра 54×96 (серый PNG) для SSIM с будущими обложками — хранится в covers_index.json."""
    import cv2
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (54, 96), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", g)
    return base64.b64encode(buf.tobytes()).decode("ascii")


def _from_b64(s: str):
    import cv2
    import numpy as np
    return cv2.imdecode(np.frombuffer(base64.b64decode(s), np.uint8), cv2.IMREAD_GRAYSCALE)


def uniqueness(img, index: dict) -> tuple[list[str], str]:
    """SSIM < 0.75 и pHash ≥ 12 к последним 30 обложкам. → (ошибки, pHash обложки)."""
    import cv2
    from agents.similarity import hamming, phash
    ph = phash(img)
    errs = []
    small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (54, 96), interpolation=cv2.INTER_AREA)
    for it in index.get("items", [])[-RECENT:]:
        if it.get("phash") and hamming(it["phash"], ph) < PHASH_MIN:
            errs.append(f"pHash близко к обложке {it.get('id')} ({hamming(it['phash'], ph)} < {PHASH_MIN})")
        if it.get("thumb"):
            s = ssim(small, _from_b64(it["thumb"]))
            if s >= SSIM_MAX:
                errs.append(f"SSIM с обложкой {it.get('id')} {s:.2f} ≥ {SSIM_MAX}")
    return errs, ph


def file_errors(jpg: Path) -> list[str]:
    from PIL import Image
    errs = []
    with Image.open(jpg) as im:
        if im.size != (W, H):
            errs.append(f"размер {im.size} ≠ 1080×1920")
        if im.format != "JPEG" or im.mode != "RGB":
            errs.append(f"формат {im.format}/{im.mode} — нужен JPEG RGB (sRGB)")
    if jpg.stat().st_size > MAX_BYTES:
        errs.append(f"файл {jpg.stat().st_size / 1e6:.2f} МБ > 1.5 МБ")
    return errs


def red_pixels(render_bgr, base_bgr) -> float:
    """Доля пикселей, где рендер добавил насыщенный красный (брендовый #D30909 на обложке не используется)."""
    import cv2
    import numpy as np
    diff = np.abs(render_bgr.astype(np.int16) - base_bgr.astype(np.int16)).max(axis=2) > 40
    hsv = cv2.cvtColor(render_bgr, cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] < 6) | (hsv[..., 0] > 172)) & (hsv[..., 1] > 170) & (hsv[..., 2] > 120)
    return float((diff & red).mean())


def text_errors(items: list[dict], cover_text: str) -> list[str]:
    """Текст в безопасных зонах; заголовок = cover_text сценариста; виден в кропе 3:4 и на миниатюре 360 px."""
    from covers.layout import in_safe, plain
    errs = []
    head = [it for it in items if it["kind"] == "head"]
    got = " ".join(w["t"] for it in head for ln in it["lines"] for w in ln)
    if cover_text and got != plain(cover_text):
        errs.append(f"текст обложки «{got}» ≠ cover_text сценариста «{plain(cover_text)}»")
    for it in items:
        x, y, w, h = it["rect"]
        if not in_safe(it["rect"]):
            errs.append(f"текст «{it['kind']}» вне безопасной зоны")
        if y < GRID[0] or y + h > GRID[1]:
            errs.append(f"текст «{it['kind']}» не входит в кроп 3:4")
        if it["kind"] == "head" and it["size"] * 360 / W < THUMB_MIN_PX:
            errs.append(f"заголовок на миниатюре 360 px мельче {THUMB_MIN_PX} px")
    return errs


VISION = {"type": "object", "properties": {
    "looks_like_real_photo": {"type": "boolean"}, "case_true_color": {"type": "boolean"},
    "text_readable": {"type": "boolean"}, "cutout_artifacts": {"type": "boolean"},
    "texture_natural": {"type": "boolean"}, "notes": {"type": "string"}},
    "required": ["looks_like_real_photo", "case_true_color", "text_readable", "cutout_artifacts",
                 "texture_natural", "notes"],
    "additionalProperties": False}


def vision(cover_jpg: Path, src_bgr, color: str, client, model: str, usage=None) -> dict:
    """Один дешёвый вызов: обложка (уменьшенная) + исходный кадр. Провал при false/true в любом пункте."""
    import cv2
    def enc(img, w, h):
        ok, buf = cv2.imencode(".jpg", cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA),
                               [cv2.IMWRITE_JPEG_QUALITY, 85])
        return base64.standard_b64encode(buf.tobytes()).decode("ascii")
    cov = cv2.imread(str(cover_jpg))
    colour = {"cognac": "Cognac Brown", "black": "Midnight Black"}.get(color, color)
    content = [{"type": "text", "text": "Cover:"},
               {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": enc(cov, 432, 768)}},
               {"type": "text", "text": "Original video frame it was made from:"},
               {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": enc(src_bgr, 288, 512)}},
               {"type": "text", "text": f"This is a product cover for a {colour} eco-leather condom case. Does the cover "
                "look like a real considered product photo (not a video still, not CGI)? Is the case the same colour as "
                "in the original frame? Is the headline readable? Are there cutout artifacts (halo, jagged or missing "
                "edges, cut fingers)? Is the leather texture natural (texture_natural: not waxy/plastic, no painted-on "
                "grain, logo and stitching not smeared)? notes — short, in Russian."}]
    resp = client.messages.create(model=model, max_tokens=500, messages=[{"role": "user", "content": content}],
                                  output_config={"effort": "low", "format": {"type": "json_schema", "schema": VISION}})
    if usage is not None:
        usage.add(resp)
    if resp.stop_reason == "refusal":
        raise RuntimeError("модель отказалась отвечать")
    r = json.loads("".join(b.text for b in resp.content if b.type == "text"))
    r["failed"] = [k for k in ("looks_like_real_photo", "case_true_color", "text_readable", "texture_natural")
                   if not r.get(k, True)] + \
        (["cutout_artifacts"] if r.get("cutout_artifacts") else [])
    return r
