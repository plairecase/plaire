#!/usr/bin/env python3
"""Студийный 3D-ролик (уровень образцов из Reference): только модель чехла, тёмная студия, проезды камеры,
склейки в долю музыки, в конце вордмарк. Без Claude (ничего не стоит).

    python scripts/make_studio.py                 # оба цвета → Done/TEST_STUDIO_<дата_время>/
    python scripts/make_studio.py --colors black

Пишет только в Done (исходники, 3D, SFX, Music — только читает).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analyze import drive                      # noqa: E402
from audio import mix                          # noqa: E402
from audio import music as music_mod           # noqa: E402

WORK = ROOT / "work" / "studio"
REMOTION = ROOT / "remotion"
# длины планов, с (появление, макро тиснения, торец, прострочка, два цвета, финал) — подгоняются к долям
TARGET = [2.4, 1.5, 1.5, 1.5, 2.1, 3.0]


def snap_cuts(beats: list[float], fps: int) -> tuple[list[int], int]:
    """Склейки — на ближайшие доли к целевым моментам; длина ролика — до доли после финала."""
    cuts, t, prev = [], 0.0, 0.0
    for d in TARGET[:-1]:
        t += d
        cand = [b for b in beats if b > prev + 1.0] or [t]
        b = min(cand, key=lambda x: abs(x - t))
        cuts.append(b)
        prev, t = b, b
    end_t = cuts[-1] + TARGET[-1]
    tail = [b for b in beats if b >= end_t - 0.25]
    end = tail[0] if tail else end_t
    return [round(c * fps) for c in cuts], round(end * fps)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--colors", default="black,cognac")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--hook", default="")
    a = ap.parse_args(argv)
    from scripts.make_videos import render         # тяжёлый импорт (cv2) — только при запуске
    cfg = json.loads((ROOT / "config.json").read_text())
    dcfg = cfg["drive"]
    fps = cfg["render"]["fps"]
    seed = a.seed or random.randrange(1, 99999)
    rng = random.Random(seed)
    WORK.mkdir(parents=True, exist_ok=True)
    (REMOTION / "public" / "models").mkdir(parents=True, exist_ok=True)

    # модели (только чтение из Plaire／3D)
    for f in drive.list_files(dcfg["models3d"]):
        n = f["Name"].lower()
        col = "cognac" if "cognac" in n else ("black" if "black" in n else None)
        if n.endswith(".glb") and col:
            drive.download(dcfg["models3d"], f["Name"], REMOTION / "public" / "models" / f"{col}.glb", f.get("Size"),
                           f.get("ID"))
    tunes = cfg.get("3d", {}).get("material", {})
    texts = json.loads((ROOT / "texts.json").read_text())
    items = texts.get("items", []) if isinstance(texts, dict) else texts
    tagline = next((t["screens"][0] for t in items if t.get("screens") and "redesigned" in t["screens"][0]),
                   "The condom case, redesigned.")

    # музыка (только чтение из Music)
    mlisting = drive.list_files(dcfg["music"])
    mids = {f["Name"]: f.get("ID") for f in mlisting}
    pool = music_mod.candidates(mlisting)
    rng.shuffle(pool)
    # SFX: «вжух» на склейках (тихо, не чаще 1 на 1.5 с)
    sfx_dir = WORK / "sfx"
    sfx_listing = drive.list_files(dcfg["sfx"])
    sfx_ids = {f["Name"]: f.get("ID") for f in sfx_listing}
    lib = mix.library(sfx_listing)

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d_%H%M")
    remote = f"{dcfg['done']}/TEST_STUDIO_{stamp}"
    out_root = WORK / "out"
    shutil.rmtree(out_root, ignore_errors=True)
    report = [f"# Студийный 3D-ролик (TEST_STUDIO_{stamp})", "", f"seed: `{seed}`", ""]
    for i, col in enumerate([c.strip() for c in a.colors.split(",") if c.strip()], 1):
        track = path = None
        while pool and track is None:
            name = pool.pop()
            try:
                path = drive.download(dcfg["music"], name, WORK / "music" / name, file_id=mids.get(name))
                track = music_mod.analyze(path, 14.0, rng)
            except Exception as e:                        # noqa: BLE001 — битый трек пропускаем
                print(f"  трек {name}: {e}", flush=True)
        beats = track.beats if track and track.beats else [k * 0.5 for k in range(40)]
        cuts, total = snap_cuts(beats, fps)
        other = "cognac" if col == "black" else "black"
        props = {"fps": fps, "durationInFrames": total, "color": col, "model": f"models/{col}.glb",
                 "model2": f"models/{other}.glb", "tune": tunes.get(col), "tune2": tunes.get(other),
                 "cuts": cuts, "tagline": tagline, "hook": a.hook or None}
        name = f"{i:02d}_studio_{col}"
        d = out_root / name
        d.mkdir(parents=True, exist_ok=True)
        silent = d / "silent.mp4"
        print(f"{name}: {total / fps:.1f} с, склейки {[round(c / fps, 2) for c in cuts]}, "
              f"музыка {track.title if track else '—'}", flush=True)
        render(props, "studio-film", silent, cfg)
        cues = [{"t": round(c / fps - 0.12, 2), "kind": "whoosh", "gain_db": -10} for c in cuts]
        sfx = mix.pick(lib, cues, rng)
        for c in sfx:
            drive.download(dcfg["sfx"], c["file"], sfx_dir / c["file"], file_id=sfx_ids.get(c["file"]))
        audio = d / "audio.wav"
        info = music_mod.render(track, path, sfx, sfx_dir, total / fps, audio)
        mix.mux(silent, audio, d / "video_music.mp4")
        silent.unlink(missing_ok=True)
        audio.unlink(missing_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(cuts[-1] + 45) / fps:.2f}", "-i",
                        str(d / "video_music.mp4"), "-frames:v", "1", "-q:v", "2", str(d / "cover.jpg")], check=True)
        sb = WORK / "sb"
        sb.mkdir(exist_ok=True)
        subprocess.run([sys.executable, "-m", "qc.storyboard", str(d / "video_music.mp4"), str(sb / f"sb_{name}.jpg")],
                       cwd=ROOT, check=True)
        shutil.copy2(d / "cover.jpg", sb / f"cover_{name}.jpg")
        (d / "caption_tiktok.txt").write_text(f"{tagline}\n\n#plaire\n")
        report += [f"## {name}", f"- цвет {col}, {total / fps:.1f} с, склейки на долях: "
                   f"{', '.join(f'{c / fps:.2f}' for c in cuts)} с",
                   f"- музыка: {track.title if track else '—'} ({track.bpm if track else '—'} BPM, с {track.start_s if track else 0} с); "
                   f"{info.get('lufs')} LUFS, пик {info.get('true_peak')} dBTP",
                   f"- SFX: {', '.join(c['file'] for c in sfx) or '—'}", ""]
    drive.upload_dir(out_root, remote)
    report += [f"Диск: `{remote}`"]
    (WORK / "sb" / "report.md").write_text("\n".join(report))
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
