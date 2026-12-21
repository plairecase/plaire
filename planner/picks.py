"""Кадры, выбранные владельцем (`config.owner_picks`).

Владелец 21.12 («какие мои кадры ты не используешь» → «7027, тут хороший момент доставания из кармана»;
«-2347671001860605263.MP4: сделай reverse и будет самое то»): фильтр качества индекса (резкость, «чехол ≥ 55 %
плана», фокус) отсеивал эти дубли целиком, а нужный момент в них есть. Здесь — планы ровно на тот кусок, который
назвал владелец, с его разметкой поверх разметки зрения; фильтр качества их не режет.

Задом наперёд (`reverse`): кусок исходника заранее переворачивается в отдельный файл (`prepare`) — «виртуальный
дубль» `<имя>~revN.mp4`. Дальше нарезка, проверка «чехол в кадре», луп и журнал работают с ним как с обычным
дублем в прямом времени (луп и разбег перед кадром 0 не путают направление).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REV = "~rev"
EDGE = 0.15                       # край дубля, который подбор кадров не берёт (agents.caster.EDGE)
VIRTUAL: dict[str, dict] = {}     # имя виртуального дубля → {"of": имя исходника, "lo", "hi", "hdr"}


def _base_shot(f: dict, a: float, b: float) -> dict:
    """План индекса, больше всего перекрывающий кусок [a, b] (метрики и разметка зрения — от него)."""
    shots = f.get("shots") or []
    if not shots:
        return {}
    return max(shots, key=lambda s: min(b, s["end"]) - max(a, s["start"]))


def shots(index: dict, cfg: dict) -> list[dict]:
    """→ планы владельца в формате load_shots: [{"shot", "file"}]. Удалённые и исключённые дубли — нет."""
    picks = {k: x for k, x in (cfg.get("owner_picks") or {}).items() if not k.startswith("_")}
    excl = set(cfg.get("exclude_sources", {}))
    out = []
    for f in index.get("files", {}).values():
        if f.get("deleted") or f["name"] in excl or f["name"] not in picks:
            continue
        D = float((f.get("probe") or {}).get("duration") or 0)
        for k, p in enumerate(picks[f["name"]]):
            a, b = max(0.0, float(p["start"])), min(D, float(p["end"])) if D else float(p["end"])
            if b - a < 1.0:
                continue
            base = _base_shot(f, a, b)
            vis = {**(base.get("vision") or {}), "focus_ok": True, **(p.get("vision") or {})}
            met = dict(base.get("metrics") or {})
            extra = {"owner_pick": True, "anchor": p.get("anchor"), "frame": p.get("frame"),
                     "no_hook": bool(p.get("no_hook"))}
            if p.get("reverse"):
                lo, hi = max(0.0, a - EDGE), (min(D, b + EDGE) if D else b + EDGE)
                name = f"{f['name']}{REV}{k}.mp4"
                W = round(hi - lo, 3)
                VIRTUAL[name] = {"of": f["name"], "lo": round(lo, 3), "hi": round(hi, 3),
                                 "hdr": bool((f.get("probe") or {}).get("hdr"))}
                vf = {"id": f"{f['id']}{REV}{k}", "name": name, "size": None, "path": None,
                      "probe": {**(f.get("probe") or {}), "duration": W, "rotation": 0},   # ffmpeg уже повернул
                      "reverse_of": f["name"]}
                # в «перевёрнутом» времени кусок [a, b] исходника = [hi − b, hi − a]
                s0, s1 = round(hi - b, 3), round(hi - a, 3)
                shot = {"id": f"{vf['id']}#{s0:.2f}-{s1:.2f}", "start": s0, "end": s1, "dur": round(s1 - s0, 3),
                        "metrics": met, "vision": vis, **extra}
                out.append({"shot": shot, "file": vf})
            else:
                shot = {"id": f"{f['id']}#{a:.2f}-{b:.2f}", "start": round(a, 3), "end": round(b, 3),
                        "dur": round(b - a, 3), "metrics": met, "vision": vis, **extra}
                out.append({"shot": shot, "file": f})
    return out


def is_virtual(name: str) -> bool:
    return name in VIRTUAL


def prepare(name: str, src: Path, out: Path) -> Path:
    """Виртуальный дубль: кусок [lo, hi] исходника задом наперёд (видео и звук), цвет не трогаем.
    Кусок короткий (несколько секунд) — фильтр reverse держит его в памяти целиком."""
    vd = VIRTUAL[name]
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    venc = (["-c:v", "libx265", "-crf", "10", "-preset", "fast", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"]
            if vd["hdr"] else ["-c:v", "libx264", "-crf", "8", "-preset", "fast", "-pix_fmt", "yuv420p"])
    has_a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                            "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip()
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{vd['lo']:.3f}", "-t", f"{vd['hi'] - vd['lo']:.3f}",
           "-i", str(src), "-vf", "reverse", *venc]
    cmd += ["-af", "areverse", "-c:a", "aac", "-b:a", "256k"] if has_a else ["-an"]
    cmd += ["-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f"кадр владельца задом наперёд ({vd['of']}): {(r.stderr or '')[-400:]}")
    return out
