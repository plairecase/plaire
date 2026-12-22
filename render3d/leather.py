"""Тон 3D-чехла — как у настоящего чехла в соседнем кадре (владелец 22.12: «Мне нужно соединять их вместе с настоящими»).

Один и тот же коньячный чехол в дублях владельца разный: в студии темнее, на солнце рыжее, в клубе почти оранжевый — и 3D
одного тона рядом смотрелся вклеенным. Перед монтажом кожа НАШЕГО рендера сдвигается к тону соседних планов. Съёмка не
меняется никогда («никаких фильтров, LUT и цветокоррекции»), стена, фольга и магниты рендера — тоже.

Замеры — `qc/leather.json`: медиана Lab кожи чехла по имени дубля, сделаны глазами по кадру (рамка на коже, без рук и бликов).
Дубля нет в таблице или тон и так близок — клип идёт как есть. Чёрный чехол не трогаем: он одинаково чёрный везде.
"""
from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

TABLE = Path(__file__).resolve().parents[1] / "qc" / "leather.json"
SKIN = (8.0, 12.0)                                                  # a* кожи: у стен и песка меньше 8, у коньяка — больше 14
LIMIT = ((0.75, 1.12), (-6.0, 9.0), (-4.0, 14.0))                   # светлота (доля), a*, b*: дальше рендер теряет объём
NEAR = 4.0                                                         # ΔE: ближе — глаз разницы не видит


@lru_cache(maxsize=1)
def table() -> dict:
    try:
        return json.loads(TABLE.read_text(encoding="utf-8"))["takes"]
    except FileNotFoundError:
        return {}


def near(names, color: str = "cognac") -> tuple | None:
    """Средний тон кожи соседних планов; None — чехла этого цвета там нет или дубль не замерен."""
    got = [table()[n][color] for n in names if color in (table().get(n) or {})]
    return tuple(float(x) for x in np.mean(got, axis=0)) if got else None


def _lab(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img[..., :3].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)


def _step(v: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def own(frames) -> tuple | None:
    """Тон освещённой кожи самого рендера по кадрам RGB или RGBA (полоска и фольга внутри — не кожа): замеры съёмки —
    тоже по свету, а тень на боку чехла тянула бы медиану вниз, и рендер выходил пересвеченным."""
    got = []
    for f in frames:
        lab = _lab(f).reshape(-1, 3)
        keep = (lab[:, 1] > SKIN[1]) & (lab[:, 2] < 38) & (lab[:, 0] > 12)
        if f.shape[2] == 4:
            keep &= f[..., 3].reshape(-1) > 250
        if keep.sum() > 0.004 * len(lab):
            got.append(lab[keep][::7])
    if not got:
        return None
    lab = np.vstack(got)
    lo, hi = np.percentile(lab[:, 0], (50, 95))
    return tuple(float(x) for x in np.median(lab[(lab[:, 0] >= lo) & (lab[:, 0] <= hi)], axis=0))


def by(have: tuple | None, want: tuple | None) -> tuple | None:
    """Сдвиг (доля светлоты, a*, b*, светлота рендера); None — менять нечего."""
    if not have or not want or float(np.linalg.norm(np.subtract(want, have))) < NEAR:
        return None
    raw = want[0] / have[0], want[1] - have[1], want[2] - have[2]
    return (*(float(np.clip(x, *lim)) for x, lim in zip(raw, LIMIT)), float(have[0]))


def paint(img: np.ndarray, shift: tuple | None, wall: bool = False) -> np.ndarray:
    """Кадр рендера RGB(A) → он же с кожей в нужном тоне. wall — и тёплую стену сделать нейтральнее, как фон студийных
    дублей (только на стыке, где кадры сравнивают в упор)."""
    if shift is None and not wall:
        return img
    lab = _lab(img)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    w = _step(a, *SKIN)
    kl, da, db, base = shift or (1.0, 0.0, 0.0, 50.0)
    s = w * np.clip(L / base, 0, 1)                                # в тени цвета меньше, чем на свету
    bg = (1 - w) * (1 - _step(b, 18.0, 28.0)) if wall else 0.0
    out = np.dstack([L * (1 - (1 - kl) * w), a + da * s - 0.5 * a * bg, b + db * s - 0.42 * b * bg])
    rgb = np.clip(cv2.cvtColor(out.astype(np.float32), cv2.COLOR_LAB2RGB) * 255 + 0.5, 0, 255).astype(np.uint8)
    return np.dstack([rgb, img[..., 3]]) if img.shape[2] == 4 else rgb


# ------------------------------------------------------------------ клип целиком (ролик дня)
def read(path: Path):
    """Кадры клипа: RGB, у .webm — RGBA (чехол без фона)."""
    alpha = path.suffix == ".webm"
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate", "-of",
                        "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip().split(",")
    w, h, c = int(p[0]), int(p[1]), 4 if alpha else 3
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", *(["-c:v", "libvpx-vp9"] if alpha else []), "-i", str(path), "-f", "rawvideo",
                           "-pix_fmt", "rgba" if alpha else "rgb24", "-"], stdout=subprocess.PIPE)
    out = []
    while len(b := pr.stdout.read(w * h * c)) == w * h * c:
        out.append(np.frombuffer(b, np.uint8).reshape(h, w, c))
    pr.wait()
    return out, p[2]


def write(frames: list, rate: str, out: Path) -> None:
    h, w, c = frames[0].shape
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    how = ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "12",
           "-b:v", "0", "-auto-alt-ref", "0", "-deadline", "good", "-cpu-used", "5", "-row-mt", "1"] if c == 4 else \
        ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "8", "-movflags",
         "+faststart"]
    out.parent.mkdir(parents=True, exist_ok=True)
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba" if c == 4 else "rgb24", "-s", f"{w}x{h}",
                           "-r", rate, "-i", "-", *how, *tags, "-an", str(out)], stdin=subprocess.PIPE)
    for f in frames:
        pr.stdin.write(f.tobytes())
    pr.stdin.close()
    if pr.wait():
        raise RuntimeError(f"{out.name}: клип в новом тоне не собрался")


def adapt(src: Path, out: Path, names, color: str = "cognac") -> tuple | None:
    """Клип рендера → out в тоне соседних планов. None — менять нечего, берётся src."""
    want = near(names, color)
    if want is None:
        return None
    frames, rate = read(src)
    shift = by(own(frames[:: max(1, len(frames) // 6)]), want)
    if shift is None:
        return None
    write([paint(f, shift) for f in frames], rate, out)
    return shift


def montage(props: dict, segments: list, public: Path, color: str, name_of=lambda n: n, memo: dict | None = None, log=print) -> list[str]:
    """Ролик дня: 3D-планы (sc_mo_*) и 3D-переходы — в тоне настоящих планов рядом. Меняет только src наших клипов; memo —
    {новый файл: исходный клип}: вторая сборка того же ролика красит исходный клип, а не уже покрашенный. → что подогнано."""
    memo = {} if memo is None else memo
    clips, done = props.get("clips") or [], []
    real = [None if str(sg.name).startswith("lib3d/") else name_of(sg.name) for sg in segments]

    def fit(it: dict, names: list) -> None:
        names = [n for n in names if n]
        src = memo.get(it["src"], it["src"])
        want = near(names, color)
        if want is None:
            return
        out = src.rsplit(".", 1)[0] + "_t{:02.0f}{:02.0f}{:02.0f}".format(*want) + "." + src.rsplit(".", 1)[1]
        try:
            shift = adapt(public / src, public / out, names, color)
        except Exception as e:                                     # noqa: BLE001 — ролик выходит и с клипом как есть
            log(f"  тон 3D-чехла: {Path(src).name} — как есть ({str(e)[:120]})")
            return
        if shift:
            memo[out], it["src"] = src, out
            done.append(", ".join(dict.fromkeys(names)))
            log(f"  тон 3D-чехла: {Path(src).name} — как в {done[-1]} (светлота ×{shift[0]:.2f}, a {shift[1]:+.0f}, b {shift[2]:+.0f})")
    for k, c in enumerate(clips[:len(real)]):
        if str(c.get("lib3d") or "").startswith("sc_mo_"):
            fit(c, [real[j] for j in (k - 1, k + 1) if 0 <= j < len(real)])
    for x in props.get("sweeps") or []:
        k = next((i for i, c in enumerate(clips[:len(real)]) if c["from"] == x["at"]), None)
        if k:
            fit(x, [real[k - 1], real[k]])
    return done
