"""Обложки TikTok по инструкции владельца «plaire-tiktok-covers v2» (01.12.2026).

Обложка — отдельный PNG 1080×1920 (видео не меняется: кадр 0 ролика остаётся для бесшовного лупа).
Шаблоны, для которых сейчас есть материал: statement, loop, objection. Остальные (greater, problem_solution,
behind, photo) требуют кадров, которых нет в исходниках — подключаются после досъёмки.

Чехол на обложке — настоящее вырезанное фото: лучший кадр из клипов ролика (чехол закрыт, целиком в кадре,
маска по цвету плотная), вырезка GrabCut, мягкая тень рисуется в Remotion.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

# шаблон по ролику: первый подходящий, который не совпадает с предыдущей обложкой в профиле
TEMPLATES_FOR = {"p_gloves_pov": ["loop", "statement"], "p_studio_to_life": ["statement", "loop"],
                 "p_street_pov": ["statement", "loop"], "p_life_pov": ["statement", "loop"],
                 "p_studio_pov": ["loop", "statement"],
                 "promote": ["objection"]}

# заголовки, слова и вопросы — из инструкции владельца и банка cover_texts.json (все прошли qc/text_check)
_BANK = json.loads((Path(__file__).resolve().parent.parent / "cover_texts.json").read_text(encoding="utf-8"))
STATEMENT_LINES = _BANK["statement"]
ACCENTS = ("wallet", "crushed", "pocket", "condoms", "magnetic", "slim", "flat", "crumple", "home", "loose")
LOOP_WORDS = _BANK["loop"]
OBJECTIONS = _BANK["objection"]


def pick_template(template: str, purpose: str, prev: str | None) -> str:
    opts = TEMPLATES_FOR["promote"] if purpose == "promote" else TEMPLATES_FOR.get(template, ["statement", "loop"])
    return next((t for t in opts if t != prev), opts[0])


def hook_headline(hook: str) -> list | None:
    """Хук ролика как заголовок statement: ≤ 6 слов, ≤ 2 строк по ~16 знаков, одно акцентное слово."""
    words = hook.split()
    if len(words) > 6:
        return None
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > 16:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    if len(lines) > 2:
        return None
    acc = next((w for w in words if w.strip(".,!?").lower() in ACCENTS), None)
    if not acc:
        return None
    out, done = [], False
    for ln in lines:
        parts = []
        for i, w in enumerate(ln.split()):
            sep = " " if i else ""
            if not done and w == acc:
                core = w.rstrip(".,!?")
                parts += ([{"t": sep}] if sep else []) + [{"t": core, "accent": True}]
                if w[len(core):]:
                    parts.append({"t": w[len(core):]})
                done = True
            else:
                parts.append({"t": sep + w})
        out.append(parts)
    return out


def content(tpl: str, hook: str, rng: random.Random, recent: set[str]) -> dict:
    """Тексты обложки; recent — заголовки последних дней (не повторять, пока есть другие)."""
    key = lambda lines: "".join(p["t"] for ln in lines for p in ln)
    if tpl == "loop":
        words = [w for w in LOOP_WORDS if w not in recent] or LOOP_WORDS
        w = rng.choice(words)
        return {"eyebrow": "CONDOM CASE · MAGNETIC CLOSURE", "headline": [], "word": [{"t": w, "accent": True}],
                "_key": w}
    if tpl == "objection":
        opts = [o for o in OBJECTIONS if key(o["q"]) not in recent] or OBJECTIONS
        o = rng.choice(opts)
        return {"eyebrow": "CONDOM CASE · FAQ", "headline": o["q"], "list": o["list"], "_key": key(o["q"])}
    lines = hook_headline(hook)
    if lines is None or key(lines) in recent:
        opts = [x for x in STATEMENT_LINES if key(x) not in recent] or STATEMENT_LINES
        lines = rng.choice(opts)
    return {"eyebrow": "CONDOM CASE · ECO-LEATHER", "headline": lines, "callout": {"num": "01", "label": "Holds 2"},
            "_key": key(lines)}


def _read(clip: Path, frac: float):
    import cv2
    cap = cv2.VideoCapture(str(clip))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, int(n * frac))))
    ok, fr = cap.read()
    cap.release()
    return fr if ok else None


def cutout(clips: list[Path], color: str, out_png: Path) -> float | None:
    """Лучший кадр с целым закрытым чехлом → PNG с прозрачностью. Возвращает ширину/высоту выреза."""
    import cv2
    import numpy as np
    from analyze.pose3d import case_mask
    best = None
    for clip in clips:
        for frac in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9):
            fr = _read(clip, frac)
            if fr is None:
                continue
            fr = cv2.resize(fr, (1080, 1920), interpolation=cv2.INTER_AREA) if fr.shape[:2] != (1920, 1080) else fr
            hull, solidity = case_mask(fr, color)
            if hull is None:
                continue
            ys, xs = np.nonzero(hull)
            if len(xs) < 500:
                continue
            area = len(xs) / (1080 * 1920)
            edge = xs.min() < 12 or ys.min() < 12 or xs.max() > 1067 or ys.max() > 1907
            if edge or area < 0.03 or solidity < 0.8:
                continue
            score = solidity * 2 + min(area, 0.25)
            if best is None or score > best[0]:
                best = (score, fr, hull)
    if best is None:
        return None
    _, fr, hull = best
    # GrabCut: оболочка — «вероятно чехол», её сжатие — «точно чехол», всё за расширенной оболочкой — фон
    small = cv2.resize(fr, (540, 960), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hull.astype(np.uint8), (540, 960), interpolation=cv2.INTER_NEAREST)
    gc = np.full(hs.shape, cv2.GC_BGD, np.uint8)
    gc[cv2.dilate(hs, np.ones((25, 25), np.uint8)) > 0] = cv2.GC_PR_BGD
    gc[hs > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(hs, np.ones((15, 15), np.uint8)) > 0] = cv2.GC_FGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(small, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    m = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:                                             # только самый крупный кусок (без бликов фона)
        k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = np.where(lbl == k, 255, 0).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    m = cv2.resize(m, (1080, 1920), interpolation=cv2.INTER_LINEAR)
    m = cv2.GaussianBlur(m, (5, 5), 0)                    # мягкий край 1–2 px
    ys, xs = np.nonzero(m > 127)
    if len(xs) < 500:
        return None
    pad = 16
    x0, x1 = max(0, xs.min() - pad), min(1080, xs.max() + pad)
    y0, y1 = max(0, ys.min() - pad), min(1920, ys.max() + pad)
    rgba = cv2.cvtColor(fr, cv2.COLOR_BGR2BGRA)
    rgba[..., 3] = m
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_png), rgba[y0:y1, x0:x1])
    return round((x1 - x0) / max(1, (y1 - y0)), 3)


def candidate_clips(plan, public: Path) -> list[Path]:
    """Клипы ролика с закрытым чехлом (без хука на открытом чехле, без лупа и улицы)."""
    out = []
    for c in plan.props["clips"]:
        if c.get("role") in ("close", "palm", "studio_closed", "profile", "card") and c.get("src"):
            out.append(public / c["src"])
    return out


def props(tpl: str, txt: dict, brand: dict, model: str | None = None, tune: dict | None = None,
          color: str = "black", cutout_rel: str | None = None, aspect: float | None = None) -> dict:
    """Чехол — 3D-модель (владелец 01.12: «можешь пользоваться 3д моделью, но сделай красивую графику»);
    вырезка из кадра — только если модели нет."""
    p = {"template": tpl, "eyebrow": txt["eyebrow"], "headline": txt.get("headline", [])}
    if model:
        p.update(model=model, tune=tune or None, warm=color == "cognac")
    else:
        p.update(cutout=cutout_rel, cutoutAspect=aspect)
    if tpl == "statement":
        p["callout"] = txt["callout"]
    if tpl == "loop":
        p["word"] = txt["word"]
    if tpl == "objection":
        p.update(list=txt["list"], price=brand["product"]["price"], site=brand["product"]["site"].upper(),
                 fine=brand["product"].get("shipping_short", "Free EU shipping"))
    return p


def dump(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False))
    return path


def from_script(cover: dict, hook: str, rng: random.Random, recent: set[str]) -> dict | None:
    """Обложка по сценарию: шаблон и заголовок — от сценариста (« / » — перенос строки, `accent` — акцентное
    слово). Шаблоны без материала (problem_solution, behind, photo …) пока рисуются как statement."""
    tpl = cover.get("template")
    head = (cover.get("headline") or "").strip()
    if tpl == "loop" and cover.get("word"):
        return {"eyebrow": "CONDOM CASE · MAGNETIC CLOSURE", "headline": [],
                "word": [{"t": cover["word"], "accent": True}], "_key": cover["word"], "_tpl": "loop"}
    if tpl == "objection" or not head:
        return None
    acc = (cover.get("accent") or "").lower()
    lines = []
    for ln in head.split(" / "):
        parts = []
        for w in ln.split(" "):
            bare = w.strip(".,!?").lower()
            hit = bool(acc) and bare == acc or (not acc and bare in ACCENTS)
            if hit:
                acc = acc or bare
            parts.append({"t": w + " ", "accent": hit})
        parts[-1]["t"] = parts[-1]["t"].rstrip()
        lines.append(parts)
    return {"eyebrow": cover.get("eyebrow") or "CONDOM CASE · ECO-LEATHER", "headline": lines,
            "callout": cover.get("callout") or {"num": "01", "label": "Holds 2"},
            "_key": "".join(p["t"] for ln in lines for p in ln), "_tpl": "statement"}
