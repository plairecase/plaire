"""«Это чехол?» — CLIP (OpenAI ViT-B/32, MIT; open_clip_torch, MIT) по вырезке вокруг пятна цвета чехла.

Владелец 16.12: «некоторые фрагменты не имеют чехла» и «используй все движки». Детектор по цвету
(analyze.pose3d.case_mask) принимает за чёрный чехол всё тёмное и плотное — чёрный ложемент подарочной коробки,
тень, телефон (ролик 16.12/3: коробка вместо чехла). Разметка новых дублей — без Claude (autolabel), так что
вторым мнением служит CLIP: вырезка вокруг пятна сравнивается с описаниями «кожаный чехол / картхолдер» против
«коробка, ложемент, бумага, тень, рука, телефон, ключ».

Без сети и Claude API: веса качаются при запуске в кэш (~/.cache/huggingface), ничего не коммитится.
Нет пакета или весов — available() False, проверка остаётся только по цвету (как раньше).
"""
from __future__ import annotations

POS = ["a photo of a small leather card wallet", "a photo of a slim leather case held in a hand",
       "a close-up photo of a leather card holder", "a photo of a leather wallet lying on paper"]
NEG = ["a photo of an open gift box", "a photo of black foam inside a box", "a photo of a white cardboard box",
       "a photo of tissue paper", "a photo of a shadow on a table", "a photo of a hand", "a photo of a smartphone",
       "a photo of a car key", "a photo of a plant leaf", "a photo of a dark background", "a photo of a gold bar",
       "a photo of a perfume bottle", "a photo of a watch"]
P_MIN = 0.5                     # доля вероятности на «чехол» среди всех описаний

_M: dict = {}


def _load():
    if "model" in _M:
        return _M["model"]
    _M["model"] = None
    try:
        import open_clip
        import torch
        torch.set_num_threads(max(1, (__import__("os").cpu_count() or 2)))
        model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai")
        model.eval()
        tok = open_clip.get_tokenizer("ViT-B-32")
        with torch.no_grad():
            t = model.encode_text(tok(POS + NEG))
            t = t / t.norm(dim=-1, keepdim=True)
        _M["model"] = (model, pre, t, float(model.logit_scale.exp().item()))
    except Exception as e:                               # noqa: BLE001 — без CLIP проверка как раньше (по цвету)
        print(f"  CLIP: не загрузился ({str(e)[:160]}) — чехол в кадре проверяем только по цвету", flush=True)
    return _M["model"]


def available() -> bool:
    return _load() is not None


def text_emb(prompts: list[str]):
    """Нормированные вектора описаний (кэш по набору) — для других вопросов к тому же CLIP (qc/inside.py)."""
    m = _load()
    if m is None:
        return None
    key = ("text",) + tuple(prompts)
    if key not in _M:
        import open_clip
        import torch
        tok = open_clip.get_tokenizer("ViT-B-32")
        with torch.no_grad():
            t = m[0].encode_text(tok(list(prompts)))
            _M[key] = t / t.norm(dim=-1, keepdim=True)
    return _M[key]


def image_emb(images: list):
    """Кадры BGR (numpy) → нормированные вектора CLIP (тензор N×512); None — CLIP недоступен."""
    m = _load()
    if m is None:
        return None
    import torch
    from PIL import Image
    model, pre, _, _ = m
    out = []
    for i in range(0, len(images), 32):
        x = torch.stack([pre(Image.fromarray(c[..., ::-1].copy())) for c in images[i:i + 32]])
        with torch.no_grad():
            f = model.encode_image(x)
            out.append(f / f.norm(dim=-1, keepdim=True))
    return torch.cat(out) if out else torch.zeros((0, 512))


def group_p(images: list, yes: list[str], no: list[str]) -> list[float] | None:
    """Вероятность группы описаний «да» среди «да + нет» для каждого кадра (софтмакс CLIP)."""
    m = _load()
    if m is None:
        return None
    if not images:
        return []
    t = text_emb(list(yes) + list(no))
    f = image_emb(images)
    pr = (m[3] * f @ t.T).softmax(dim=-1)
    return [float(r[:len(yes)].sum()) for r in pr]


def p_case(crops: list) -> list[float] | None:
    """Вырезки BGR (numpy) → вероятность «это чехол» для каждой; None — CLIP недоступен."""
    m = _load()
    if m is None:
        return None
    if not crops:
        return []
    import torch
    from PIL import Image
    model, pre, t, scale = m
    out: list[float] = []
    for i in range(0, len(crops), 32):
        x = torch.stack([pre(Image.fromarray(c[..., ::-1].copy())) for c in crops[i:i + 32]])
        with torch.no_grad():
            f = model.encode_image(x)
            f = f / f.norm(dim=-1, keepdim=True)
            pr = (scale * f @ t.T).softmax(dim=-1)
        out += [float(r[:len(POS)].sum()) for r in pr]
    return out


def crop_around(fr, mask, pad: float = 0.35):
    """Вырезка кадра вокруг маски (с запасом pad по каждой стороне), квадратная — как видит CLIP."""
    import cv2
    import numpy as np
    h, w = fr.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    side = max(x1 - x0, y1 - y0) * (1 + 2 * pad)
    side = max(side, 0.25 * min(w, h))
    a, b = int(max(0, cx - side / 2)), int(min(w, cx + side / 2))
    c, d = int(max(0, cy - side / 2)), int(min(h, cy + side / 2))
    return fr[c:d, a:b]


# --- «глаз оператора» (владелец 16.12: «реально крутая система, встрой движки»): эстетическая оценка кадра —
# LAION Aesthetics Predictor V1 (MIT, github.com/LAION-AI/aesthetic-predictor): линейная голова 512 → 1 поверх
# того же CLIP ViT-B/32 (файл 3 КБ, качается при запуске в кэш). Шкала ≈ 1–10; сравниваем моменты внутри дубля.
AES_URL = "https://raw.githubusercontent.com/LAION-AI/aesthetic-predictor/main/sa_0_4_vit_b_32_linear.pth"


def _aes_head():
    if "aes" in _M:
        return _M["aes"]
    _M["aes"] = None
    if _load() is None:
        return None
    try:
        import os
        import urllib.request
        from pathlib import Path
        import torch
        p = Path(os.path.expanduser("~/.cache/huggingface/plaire/sa_0_4_vit_b_32_linear.pth"))
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(AES_URL, p.with_suffix(".tmp"))
            p.with_suffix(".tmp").rename(p)
        sd = torch.load(p, map_location="cpu", weights_only=True)
        lin = torch.nn.Linear(512, 1)
        lin.load_state_dict(sd)
        lin.eval()
        _M["aes"] = lin
    except Exception as e:                               # noqa: BLE001 — без оценки выбираем момент как раньше
        print(f"  эстетическая оценка: не загрузилась ({str(e)[:120]})", flush=True)
    return _M["aes"]


def aesthetic(frames: list) -> list[float] | None:
    """Кадры BGR (numpy) → эстетическая оценка LAION (≈ 1–10); None — движок недоступен."""
    head = _aes_head()
    if head is None:
        return None
    if not frames:
        return []
    import torch
    from PIL import Image
    model, pre, _, _ = _M["model"]
    out: list[float] = []
    for i in range(0, len(frames), 32):
        x = torch.stack([pre(Image.fromarray(f[..., ::-1].copy())) for f in frames[i:i + 32]])
        with torch.no_grad():
            f = model.encode_image(x)
            f = f / f.norm(dim=-1, keepdim=True)
            out += [float(v) for v in head(f.float()).squeeze(-1)]
    return out
