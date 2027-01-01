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

import hashlib
import json
import math
import subprocess
from pathlib import Path

REV = "~rev"
EDGE = 0.15                       # край дубля, который подбор кадров не берёт (agents.caster.EDGE)
CHUNK = 1.5e9                     # байт кадров, которые reverse держит в памяти за раз
VIRTUAL: dict[str, dict] = {}     # имя виртуального дубля → {"of": имя исходника, "lo", "hi", "hdr"}


def base_shot(f: dict, a: float, b: float) -> dict:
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
            base = base_shot(f, a, b)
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


def _parts(src: Path, lo: float, hi: float) -> list[tuple[float, float]]:
    """[lo, hi] исходника — кусками с конца к началу: фильтр reverse держит свои кадры в памяти целиком, и пять секунд
    4K 10 бит 60 к/с (IMG_1393) заняли бы 7 ГБ."""
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate",
                        "-of", "json", str(src)], capture_output=True, text=True, timeout=60).stdout
    v = (json.loads(q or "{}").get("streams") or [{}])[0]
    a, b = (float(x) for x in (str(v.get("avg_frame_rate") or "30/1") + "/1").split("/")[:2])
    fps = a / b if a and b else 30.0
    n = max(1, math.ceil(v.get("width", 0) * v.get("height", 0) * 3 * fps * (hi - lo) / CHUNK))           # до 3 байт на точку
    # стык — посередине между кадрами: ни один не идёт дважды и не пропадает
    at = [lo, *((round((lo + k * (hi - lo) / n) * fps) + 0.5) / fps for k in range(1, n)), hi]
    return [(x, y - x) for x, y in reversed(list(zip(at, at[1:])))]


def place(name: str, root: Path) -> Path:
    """Где лежит файл виртуального дубля. Кусок и замедление — в имени папки: файлы живут в кэше между сборками, и дубль,
    замедленный по-другому (проба), не должен попасть в ролик дня."""
    vd = VIRTUAL[name]
    return root / hashlib.sha1(repr([vd["of"], vd["lo"], vd["hi"], vd.get("slow")]).encode()).hexdigest()[:10] / name


def prepare(name: str, src: Path, out: Path) -> Path:
    """Виртуальный дубль: кусок [lo, hi] исходника задом наперёд (видео и звук) или весь дубль с замедленным куском (slow, без
    звука), цвет не трогаем."""
    vd = VIRTUAL[name]
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    venc = (["-c:v", "libx265", "-crf", "10", "-preset", "fast", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"]
            if vd["hdr"] else ["-c:v", "libx264", "-crf", "8", "-preset", "fast", "-pix_fmt", "yuv420p"])

    def run(*cmd):
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f"дубль {name}: {(r.stderr or '')[-400:]}")

    def slower(file: Path) -> Path:
        """Кадры те же, меняется только их время: снято на 60 к/с — на половинной скорости ролику 30 к/с хватает настоящих.
        Сжатые кадры переписываем как есть и правим им время: пережимать 4K — по десять минут на дубль (проба 1.01)."""
        def at(x):
            return x + "".join(f"+{1 / v - 1:.4f}*clip({x}*TB-{a:.4f},0,{b - a:.4f})/TB" for a, b, v in vd["slow"])
        new = out.with_name(f"{out.stem}.slow.mp4")
        run("-i", str(file), "-map", "0:v:0", "-an", "-c:v", "copy", "-bsf:v", f"setts=pts='{at('PTS')}':dts='{at('DTS')}'",
            "-movflags", "+faststart", str(new))
        return new
    if vd.get("slow") and REV not in name:
        slower(src).replace(out)
        return out
    parts = []
    todo = _parts(src, vd["lo"], vd["hi"])
    if len(todo) > 1:                                          # большой исходник: файл рабочий, важнее скорость
        venc[venc.index("fast")] = "ultrafast"
    for k, (a, d) in enumerate(todo):
        parts.append(out.with_name(f"{out.stem}.part{k}.mp4"))
        # конец — по времени кадра (trim), а не «длина от первого кадра» (-t): иначе кадр на стыке кусков идёт дважды
        run("-ss", f"{a:.5f}", "-t", f"{d + 0.5:.5f}", "-i", str(src), "-vf", f"trim=end={d:.5f},reverse", "-fps_mode", "passthrough",
            "-an", *venc, str(parts[-1]))
    line = out.with_suffix(".txt")
    line.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    has_a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                            "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip()
    sound = ["-ss", f"{vd['lo']:.3f}", "-t", f"{vd['hi'] - vd['lo']:.3f}", "-i", str(src)] if has_a else []
    tmp = out.with_name(f"{out.stem}.tmp.mp4")
    run("-f", "concat", "-safe", "0", "-i", str(line), *sound, "-map", "0:v",
        *(["-map", "1:a:0", "-af", "areverse", "-c:a", "aac", "-b:a", "256k"] if has_a else []),
        "-c:v", "copy", "-movflags", "+faststart", str(tmp))
    (slower(tmp) if vd.get("slow") else tmp).replace(out)
    for p in (*parts, line, tmp):
        p.unlink(missing_ok=True)
    return out
