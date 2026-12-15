"""Мастер-экспорт (движки качества, этап A — docs/engines-quality.md §2.1, §2.4).

Remotion пишет промежуточный файл почти без потерь (h264 crf 10, кадры PNG, BT.709), затем один проход x264
с правильными тегами цвета. Звук добавляется потом (`audio/mix.py: mux`, `-c:v copy`), как раньше.

Цвет не меняется: промежуточный файл уже в BT.709 (Remotion `--color-space=bt709`); если пришёл файл с другой
матрицей или полным диапазоном (старый рендер) — только перевод матрицы/диапазона в BT.709 tv, без «улучшений».
VMAF финального файла против промежуточного: ниже порога — один повтор с crf на 2 меньше.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

FF = os.environ.get("PLAIRE_FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("PLAIRE_FFPROBE", "ffprobe")


def settings(cfg: dict) -> dict:
    """Блок config.json → quality с умолчаниями брифа."""
    q = dict(cfg.get("quality") or {})
    x = {"preset": "slow", "crf": 17, "maxrate": "20M", "bufsize": "40M", **(q.get("x264") or {})}
    q["x264"] = x
    q.setdefault("master_export", True)
    q.setdefault("intermediate_crf", 10)
    q.setdefault("vmaf", True)
    q.setdefault("vmaf_min", 93.0)
    return q


def remotion_args(cfg: dict) -> list[str]:
    """Аргументы `npx remotion render` для промежуточного файла. Мастер-экспорт выключен → как было до 15.12."""
    q = settings(cfg)
    if not (cfg.get("quality") or {}).get("enabled") or not q["master_export"]:
        return ["--codec=h264", f"--video-bitrate={cfg['render']['video_bitrate']}"]
    return ["--codec=h264", f"--crf={int(q['intermediate_crf'])}", "--color-space=bt709", "--image-format=png"]


def has_filter(name: str) -> bool:
    try:
        out = subprocess.run([FF, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30).stdout
    except Exception:                                    # noqa: BLE001
        return False
    return any(line.split()[1:2] == [name] for line in out.splitlines() if len(line.split()) > 1)


def probe(path: Path) -> dict:
    res = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,pix_fmt,color_space,color_primaries,color_transfer,"
                          "color_range,bit_rate:format=duration,size,bit_rate", "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=60)
    d = json.loads(res.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    f = d.get("format") or {}
    num, _, den = str(s.get("r_frame_rate", "30/1")).partition("/")
    return {"w": int(s.get("width") or 0), "h": int(s.get("height") or 0),
            "fps": round(float(num) / float(den or 1), 3) if num else 30.0,
            "pix_fmt": s.get("pix_fmt"), "matrix": s.get("color_space") or "unknown",
            "primaries": s.get("color_primaries") or "unknown", "transfer": s.get("color_transfer") or "unknown",
            "range": s.get("color_range") or "unknown", "duration": float(f.get("duration") or 0),
            "size": int(f.get("size") or 0), "bitrate": int(f.get("bit_rate") or s.get("bit_rate") or 0)}


def _to709(info: dict) -> str:
    """Фильтр перевода в BT.709 tv только для файлов не в BT.709 (старый рендер: bt470bg, полный диапазон)."""
    m, r = info["matrix"], info["range"]
    if m in ("bt709", "unknown") and r in ("tv", "unknown"):
        return ""
    im = {"bt470bg": "bt601", "smpte170m": "bt601", "bt709": "bt709"}.get(m, "bt709")
    ir = "pc" if r == "pc" else "tv"
    return f"scale=in_color_matrix={im}:in_range={ir}:out_color_matrix=bt709:out_range=tv:flags=lanczos,"


def encode(src: Path, out: Path, fps: float, crf: int, x: dict, vf: str = "") -> None:
    g = int(round(2 * fps))
    cmd = [FF, "-v", "error", "-y", "-i", str(src), "-an",
           "-vf", f"{vf}format=yuv420p,setsar=1,"
                  "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
           "-c:v", "libx264", "-preset", str(x["preset"]), "-crf", str(crf), "-profile:v", "high", "-level", "4.2",
           "-pix_fmt", "yuv420p", "-maxrate", str(x["maxrate"]), "-bufsize", str(x["bufsize"]), "-g", str(g),
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
           "-movflags", "+faststart", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if res.returncode != 0:
        raise RuntimeError(f"x264: {res.stderr[-400:]}")


def vmaf(dist: Path, ref: Path, threads: int = 4) -> tuple[float | None, str]:
    """VMAF (libvmaf, модель vmaf_v0.6.1, каждый 2-й кадр) финального файла против промежуточного.
    Нет libvmaf в сборке ffmpeg → SSIM (×100 для отчёта, метка «ssim»)."""
    lab = "[0:v]setpts=PTS-STARTPTS,format=yuv420p[d];[1:v]setpts=PTS-STARTPTS,format=yuv420p[r];[d][r]"
    if has_filter("libvmaf"):
        log = dist.with_suffix(".vmaf.json")
        res = subprocess.run([FF, "-v", "error", "-i", str(dist), "-i", str(ref), "-lavfi",
                              f"{lab}libvmaf=n_threads={threads}:n_subsample=2:log_fmt=json:log_path={log}",
                              "-f", "null", "-"], capture_output=True, text=True, timeout=600)
        if res.returncode == 0 and log.exists():
            d = json.loads(log.read_text())
            log.unlink(missing_ok=True)
            v = ((d.get("pooled_metrics") or {}).get("vmaf") or {}).get("mean")
            if v is not None:
                return round(float(v), 2), "vmaf"
    res = subprocess.run([FF, "-v", "info", "-i", str(dist), "-i", str(ref), "-lavfi", f"{lab}ssim", "-f", "null", "-"],
                         capture_output=True, text=True, timeout=600)
    for line in res.stderr.splitlines()[::-1]:
        if "SSIM" in line and "All:" in line:
            try:
                return round(float(line.split("All:")[1].split()[0]) * 100, 2), "ssim"
            except (ValueError, IndexError):
                break
    return None, "нет"


def master(intermediate: Path, out: Path, cfg: dict, check: bool = True, log=print) -> dict:
    """Промежуточный файл → финальное видео без звука. → сведения для manifest.json → quality.
    Ошибка кодирования → исключение (вызывающий берёт промежуточный файл как есть)."""
    q = settings(cfg)
    x = q["x264"]
    t0 = time.time()
    info = probe(intermediate)
    fps = info["fps"] or float(cfg["render"]["fps"])
    vf = _to709(info)
    crf = int(x["crf"])
    encode(intermediate, out, fps, crf, x, vf)
    score, metric, tries = None, "нет", 1
    if check and q["vmaf"]:
        score, metric = vmaf(out, intermediate)
        floor = float(q["vmaf_min"]) if metric == "vmaf" else 98.0
        if score is not None and score < floor:
            log(f"  мастер-экспорт: {metric} {score} < {floor} — перекодирую с crf {crf - 2}")
            crf -= 2
            encode(intermediate, out, fps, crf, x, vf)
            score, metric = vmaf(out, intermediate)
            tries = 2
    o = probe(out)
    return {"master": True, "crf": crf, "tries": tries, "metric": metric, "score": score,
            "vmaf": score if metric == "vmaf" else None,
            "bitrate_kbps": round(o["bitrate"] / 1000) if o["bitrate"] else None,
            "size_mb": round(o["size"] / 1e6, 2), "fps": fps,
            "color": f"{o['matrix']}/{o['primaries']}/{o['transfer']}/{o['range']}",
            "converted_from": f"{info['matrix']}/{info['range']}" if vf else None,
            "time_s": round(time.time() - t0, 1)}
