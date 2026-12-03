"""Звук версии clean: только SFX из папки SFX. Громкость −14 LUFS, true peak ≤ −1 dBTP (loudnorm, 2 прохода)."""
from __future__ import annotations

import json
import random
import re
import subprocess
from pathlib import Path

# классификация по имени файла (раздел 9 инструкции)
KINDS = {
    "whoosh": ("whoosh", "swoosh", "swish", "air", "wind", "swipe", "slide"),
    "click": ("click", "tap", "tick", "button"),
    "magnet": ("magnet", "snap", "clasp", "lock"),
    "rise": ("rise", "riser", "charge", "build"),
}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aiff", ".aif", ".flac", ".ogg"}


def classify(name: str) -> str | None:
    low = name.lower()
    for kind, words in KINDS.items():
        if any(w in low for w in words):
            return kind
    return None


def library(listing: list[dict]) -> dict[str, list[str]]:
    lib: dict[str, list[str]] = {}
    for f in listing:
        if Path(f["Name"]).suffix.lower() in AUDIO_EXT:
            k = classify(f["Name"])
            if k:
                lib.setdefault(k, []).append(f["Name"])
    return lib


def pick(lib: dict, cues: list[dict], rng: random.Random) -> list[dict]:
    """SFX на действия и склейки, но не чаще 1 на 1.5 с (fix-01 §8); акцент на кадре 0 остаётся."""
    out = []
    last = -10.0
    forced = [c for c in cues if c.get("force")]
    for c in sorted(cues, key=lambda c: c["t"]):
        if not c.get("force"):
            # обычные SFX — не чаще 1 на 1.5 с и не внутри звука 3D-перехода (там свой многослойный звук)
            if c["t"] > 0.3 and c["t"] - last < 0.8:      # владелец 01.12: звук почти на каждой склейке
                continue
            if any(abs(c["t"] - f["t"]) < 0.5 for f in forced):
                continue
        # нет звука магнита — тихий щелчок, а не случайный «вжух» (разбор 01.12)
        names = lib.get(c["kind"]) or (lib.get("click") if c["kind"] == "magnet" else
                                        lib.get("whoosh") if c["kind"] == "rise" else None)
        if names:
            # щелчок и звуки перехода — одиночные и короткие: без «нарастаний» и серий (charge…, x2, x3)
            names = [n for n in names if not any(w in n.lower() for w in ("charge", "riser", "build"))
                     and not re.search(r"x\s?\d", n.lower())] or names
        if names:
            pref = [n for n in names if c.get("prefer") and any(w in n.lower() for w in c["prefer"])]
            out.append({**c, "file": rng.choice(sorted(pref or names))})
            if not c.get("force"):
                last = c["t"]
    return out


def _measure(src: Path) -> dict:
    res = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                          "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def render(cues: list[dict], sfx_dir: Path, duration: float, out: Path) -> dict:
    """Собирает дорожку: SFX по времени, громкость, нормализация. Возвращает замеры."""
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_name(out.stem + "_raw.wav")
    if not cues:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "anullsrc=channel_layout=stereo:sample_rate=48000", "-t", f"{duration:.3f}", str(out)],
                       check=True)
        return {"silent": True, "lufs": None, "true_peak": None}
    cmd = ["ffmpeg", "-v", "error", "-y"]
    parts = []
    for i, c in enumerate(cues):
        cmd += ["-i", str(sfx_dir / c["file"])]
        ms = int(c["t"] * 1000)
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st=1.2:d=0.4,"
                     f"atrim=0:1.6,volume={c.get('gain_db', -6)}dB,adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(cues)))
    fc = ";".join(parts) + f";{mix}amix=inputs={len(cues)}:normalize=0,apad,atrim=0:{duration:.3f}[out]"
    subprocess.run(cmd + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", str(raw)], check=True)
    return normalize(raw, out)


def normalize(raw: Path, out: Path) -> dict:
    """−14 LUFS / −1 dBTP для редкой дорожки (SFX, живой звук): усиление по замеру + мягкий лимитер."""
    # Редкие SFX: loudnorm на таких дорожках промахивается. Ставим усиление по замеру
    # и мягкий лимитер на −1 dBTP, затем перепроверяем (до 3 итераций).
    # Живой звук исходника (щелчки) — очень большой пик-фактор: при большом усилении сначала мягкий компрессор,
    # иначе лимитер съедает громкость; до 6 итераций, лимитер с запасом под true peak −1 dBTP.
    cur = raw
    for it in range(6):
        m = _measure(cur)
        try:
            gain = -14.0 - float(m["input_i"])
        except (KeyError, ValueError):
            break
        if abs(gain) <= 0.5 and float(m.get("input_tp", 0)) <= -1.0:
            break
        comp = "acompressor=threshold=-30dB:ratio=3:attack=3:release=120:makeup=1," if gain > 6 else ""
        nxt = out.with_name(f"{out.stem}_it{it}.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cur), "-af",
                        f"{comp}volume={gain:.2f}dB,alimiter=limit=0.78:attack=0.5:release=60:level=false",
                        "-ar", "48000", str(nxt)], check=True)
        if cur != raw:
            cur.unlink(missing_ok=True)
        cur = nxt
    cur.replace(out)
    after = _measure(out)
    raw.unlink(missing_ok=True)
    return {"silent": False, "lufs": float(after.get("input_i", "nan")), "true_peak": float(after.get("input_tp", "nan"))}


def mux(video: Path, audio: Path, out: Path) -> Path:
    # длина = длина видео: короткий звук добиваем тишиной, длинный обрезаем
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True).stdout.strip()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-t", dur,
                    "-movflags", "+faststart", str(out)], check=True)
    return out
