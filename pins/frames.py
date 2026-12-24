"""Этап «frames»: видео владельца → лучшие стоп-кадры. Только алгоритмы; пиксели не меняются (кроме HDR → SDR)."""
from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HDR = {"arib-std-b67", "smpte2084"}
HABLE = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
         "zscale=t=bt709:p=bt709:m=gbr:r=pc,format=gbrp,format=rgb24")


def probe(src: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,color_transfer,color_space:format=duration", "-of", "json", str(src)],
                       capture_output=True, text=True, timeout=120, check=True)
    d = json.loads(r.stdout)
    s = d["streams"][0]
    return {"duration": float(d["format"]["duration"]), "hdr": s.get("color_transfer") in HDR,
            "matrix": s.get("color_space") or "unknown"}


def grab(src: Path, t: float, info: dict):
    """Кадр в исходном разрешении, повёрнутый по метаданным (ffmpeg делает это сам), BGR. None — кадра нет."""
    import cv2
    import numpy as np
    # матрица не указана — ffmpeg взял бы BT.601 и сдвинул цвет; съёмка HD — это BT.709
    matrix = "bt709" if info["matrix"] in ("unknown", "unspecified") else "auto"
    vf = HABLE if info["hdr"] else f"scale=in_color_matrix={matrix}:flags=accurate_rnd+full_chroma_int,format=rgb24"
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-vf", vf,
                        "-f", "image2pipe", "-c:v", "png", "-compression_level", "1", "-"],
                       capture_output=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None


def ssim(a, b) -> float:
    """SSIM двух серых кадров одного размера (окно Гаусса 11×11)."""
    import cv2
    import numpy as np
    a, b = a.astype(np.float64), b.astype(np.float64)
    g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)                                                      # noqa: E731
    ma, mb = g(a), g(b)
    va, vb, ab = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float((((2 * ma * mb + c1) * (2 * ab + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))).mean())


def measure(fr) -> dict:
    """Резкость (при ширине 1080), доля клиппинга, медиана яркости, pHash и маленькая серая копия для SSIM."""
    import cv2
    import numpy as np
    from agents.similarity import phash
    h, w = fr.shape[:2]
    gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(gray, (1080, round(h * 1080 / w)), interpolation=cv2.INTER_AREA) if w > 1080 else gray
    return {"sharp": float(cv2.Laplacian(g, cv2.CV_64F).var()),
            "clip": float(((fr == 0) | (fr == 255)).any(axis=2).mean()),
            "luma": float(np.median(gray)), "phash": phash(gray),
            "_small": cv2.resize(gray, (270, round(h * 270 / w)), interpolation=cv2.INTER_AREA)}


def verdict(ms: list[dict], i: int, s: dict, sharp_cut: float) -> str | None:
    """Почему кадр i не подходит; None — подходит."""
    m = ms[i]
    if m["sharp"] < max(sharp_cut, s["sharp_min"]):
        return "резкость"
    if m["clip"] >= s["clip_max"] or not s["luma"][0] <= m["luma"] <= s["luma"][1]:
        return "экспозиция"
    if s["ssim_min"] and any(ssim(m["_small"], ms[j]["_small"]) < s["ssim_min"] for j in (i - 1, i + 1) if 0 <= j < len(ms)):
        return "смаз"
    return None


def unique(cands: list[dict], limit: int, taken: list[str] = ()) -> list[dict]:
    """Из похожих (pHash ≤ limit) остаётся самый резкий; taken — кадры прошлых запусков."""
    from agents.similarity import hamming
    out = []
    for c in sorted(cands, key=lambda c: -c["sharp"]):
        if all(hamming(c["phash"], p) > limit for p in [*taken, *(o["phash"] for o in out)]):
            out.append(c)
    return out


def state(name: str, t: float) -> str | None:
    """Что в кадре по разметке глазами (qc/seen.json): n — чехла нет, c/o/i/e — есть, None — не размечено."""
    from qc import seen
    for a, b, k in (seen.takes().get(name) or {}).get("spans") or []:
        if a <= t < b:
            return k
    return None


def find_case(fr) -> dict | None:
    """Рамка чехла по цвету (доли кадра) — для кропа и сортировки. None — цветом не нашёлся."""
    import numpy as np
    from planner.visible import blob
    best = None
    for color in ("cognac", "black"):
        m = blob(fr, color)
        if m is None:
            continue
        ys, xs = np.nonzero(m)
        h, w = m.shape[:2]
        box = [xs.min() / w, ys.min() / h, (xs.max() + 1) / w, (ys.max() + 1) / h]
        if best is None or m.mean() > best["area"]:
            best = {"color": color, "area": round(float(m.mean()), 4), "bbox": [round(float(x), 4) for x in box]}
    return best


def faces(fr) -> int:
    """Лица (YuNet) в настоящих пропорциях кадра."""
    import cv2
    from covers.select_frame import FACE_MODEL
    if not FACE_MODEL.exists():
        raise RuntimeError("нет модели поиска лиц")          # молча считать «лиц нет» нельзя
    h, w = fr.shape[:2]
    k = 640 / max(h, w)
    small = cv2.resize(fr, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    d = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (small.shape[1], small.shape[0]), 0.7, 0.3, 50)
    _, found = d.detect(small)
    return 0 if found is None else len(found)


def from_video(src: Path, name: str, banned: list, s: dict, tmp: Path) -> tuple[list[dict], dict]:
    """→ (подходящие кадры с путём PNG, счётчик причин отказа)."""
    import cv2
    import numpy as np
    info = probe(src)
    step = 1 / s["fps"]
    times = [round(i * step, 3) for i in range(int(max(0.0, info["duration"] - 0.05) / step) + 1)]
    tmp.mkdir(parents=True, exist_ok=True)

    # только секунды, где чехол в кадре и нет чужой марки (запас 0,1 с: марка могла появиться чуть раньше отметки)
    use = lambda t: state(name, t) != "n" and not any(a - 0.1 <= t <= b + 0.1 for a, b in banned)          # noqa: E731

    def one(t):
        fr = grab(src, t, info) if use(t) else None
        if fr is None:
            return None
        f = tmp / f"{src.stem}_{t:.1f}.png"
        cv2.imwrite(str(f), fr, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        return {**measure(fr), "t": t, "file": f, "size": [fr.shape[1], fr.shape[0]]}

    with ThreadPoolExecutor(3) as ex:
        ms = [m for m in ex.map(one, times) if m]
    if not ms:
        raise RuntimeError("кадры не извлеклись")
    cut = float(np.quantile([m["sharp"] for m in ms], 1 - s["sharp_top"]))
    why = {"кадров": len(ms), "hdr": info["hdr"], "резкость_медиана": round(float(np.median([m["sharp"] for m in ms])), 1),
           "резкость_порог_видео": round(cut, 1)}
    good = []
    for i, m in enumerate(ms):
        no = verdict(ms, i, s, cut)
        if no:
            why[no] = why.get(no, 0) + 1
        else:
            good.append(m)
    keep = unique(good, s["phash_max"])
    why["похожие"] = len(good) - len(keep)
    for m in keep:
        fr = cv2.imread(str(m["file"]))
        m.update(source=name, state=state(name, m["t"]), case=find_case(fr), has_face=faces(fr) > 0)
    kept = {m["file"] for m in keep}
    for m in ms:
        m.pop("_small", None)
        if m["file"] not in kept:
            m["file"].unlink(missing_ok=True)
    return keep, why


def rank(cands: list[dict], n: int, per_video: int) -> list[dict]:
    """До n кадров по кругу между видео; раньше — те, где чехол точно есть, без лиц и резче относительно порога."""
    def key(c):
        shown = {"n": 2, None: 1}.get(c["state"], 0)
        return (c["has_face"], shown, c["case"] is None, -c["sharp"])
    by: dict[str, list] = {}
    for c in sorted(cands, key=key):
        by.setdefault(c["source"], []).append(c)
    out = []
    for i in range(per_video):
        out += sorted((v[i] for v in by.values() if len(v) > i), key=key)
    return out[:n]


def sheets(items: list[dict], out: Path, stamp: str) -> list[Path]:
    """Листы-превью 4×5: номер, имя видео, таймкод."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    from pins.layout import FONT
    cw, ch, cap, gap = 400, 520, 64, 16
    big, small = ImageFont.truetype(str(FONT), 30), ImageFont.truetype(str(FONT), 18)
    res = []
    for p in range(0, len(items), 20):
        part = items[p:p + 20]
        rows = -(-len(part) // 4)
        im = Image.new("RGB", (gap + 4 * (cw + gap), gap + rows * (ch + cap + gap)), "white")
        d = ImageDraw.Draw(im)
        for i, c in enumerate(part):
            x, y = gap + i % 4 * (cw + gap), gap + i // 4 * (ch + cap + gap)
            with Image.open(c["file"]) as src:
                t = ImageOps.contain(src.convert("RGB"), (cw, ch), Image.LANCZOS)
            im.paste(t, (x + (cw - t.width) // 2, y + (ch - t.height) // 2))
            num = f"№{c['n']}"
            d.text((x, y + ch + 4), num + ("  ЛИЦО" if c["has_face"] else ""), "#D30909" if c["has_face"] else "#121212", big)
            d.text((x, y + ch + 40), f"{c['source'][:28]}  {c['t']:.1f} с", "#5C5853", small)
        f = out / f"contact_{stamp}_{p // 20 + 1}.jpg"
        im.save(f, quality=88)
        res.append(f)
    return res
