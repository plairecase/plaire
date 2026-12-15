"""Лёгкие копии роликов для YouTube Shorts (через Make.com на бесплатном тарифе).

Бесплатный Make пропускает файлы только до 5 МБ, а ролики дня весят 20–30 МБ (14 Мбит/с).
Скрипт берёт новые ролики из `Done/<дата>/<номер>/`, пережимает в H.264 1080×1920 до ~4,7 МБ
(двухпроходно, битрейт по длине ролика) и кладёт в плоскую папку на Диске:

  _youtube/queue/<дата>_<номер>.txt   — подпись (caption_tiktok.txt, байт-в-байт), кладётся первой
  _youtube/queue/<дата>_<номер>.mp4   — видео, кладётся второй (Make следит за .mp4)

Make забирает .mp4, грузит в YouTube как приватный Shorts с подписью из .txt и переносит оба
файла в `_youtube/done/`. Код монтажа не трогает; в Done только читает.

  python -m scripts.youtube_copy            — сегодня и вчера
  python -m scripts.youtube_copy --days 3   — за последние 3 дня
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

REMOTE = "gdrive:"
DONE = "Done"
QUEUE = "_youtube/queue"
SENT = "_youtube/done"
LIMIT = 4_700_000                 # байт; запас до 5 МБ Make (5 242 880)
AUDIO_K = 96                      # кбит/с AAC
NET = ["--timeout", "60s", "--contimeout", "20s", "--low-level-retries", "10", "--retries", "3"]


def rclone(*args: str, timeout: int = 900) -> str:
    res = subprocess.run(["rclone", *args, *NET], capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"rclone {args[0]}: {res.stderr.strip()[-500:]}")
    return res.stdout


def names(folder: str) -> set[str]:
    try:
        return {f["Name"] for f in json.loads(rclone("lsjson", REMOTE + folder, "--files-only") or "[]")}
    except RuntimeError:
        return set()


def subdirs(folder: str) -> list[str]:
    try:
        return [d["Name"] for d in json.loads(rclone("lsjson", REMOTE + folder, "--dirs-only") or "[]")]
    except RuntimeError:
        return []


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def squeeze(src: Path, dst: Path, work: Path) -> int:
    """Двухпроходный H.264 под LIMIT. Возвращает размер в байтах."""
    dur = max(duration(src), 1.0)
    budget = LIMIT * 8 / 1000 / dur - AUDIO_K               # кбит/с на видео
    for factor in (0.95, 0.85, 0.72):
        v = int(min(max(budget * factor, 500), 8000))
        common = ["-c:v", "libx264", "-preset", "slow", "-b:v", f"{v}k", "-maxrate", f"{int(v * 1.5)}k",
                  "-bufsize", f"{v * 2}k", "-pix_fmt", "yuv420p", "-r", "30",
                  "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
                  "-passlogfile", str(work / "pass")]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), *common, "-pass", "1", "-an", "-f", "mp4",
                        "/dev/null"], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), *common, "-pass", "2",
                        "-c:a", "aac", "-b:a", f"{AUDIO_K}k", "-movflags", "+faststart", str(dst)], check=True)
        size = dst.stat().st_size
        if size <= LIMIT:
            return size
        print(f"  {dst.name}: {size / 1e6:.2f} МБ > лимита, жму сильнее", flush=True)
    raise RuntimeError(f"{dst.name}: не уложился в {LIMIT / 1e6:.1f} МБ")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=2)
    args = ap.parse_args()

    today = datetime.now(timezone(timedelta(hours=2))).date()    # Таллин зимой; на сутки назад всё равно смотрим
    dates = [(today - timedelta(days=i)).isoformat() for i in range(args.days)]
    have = names(QUEUE) | names(SENT)
    made = errors = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for d in dates:
            for n in sorted(subdirs(f"{DONE}/{d}"), key=lambda s: (len(s), s)):
                jid = f"{d}_{n}"
                if f"{jid}.mp4" in have:
                    continue
                files = names(f"{DONE}/{d}/{n}")
                video = next((v for v in ("video_music.mp4", "video_clean.mp4", "video.mp4") if v in files), None)
                if not video or "caption_tiktok.txt" not in files:
                    continue
                try:
                    src = work / f"{jid}_src.mp4"
                    rclone("copyto", f"{REMOTE}{DONE}/{d}/{n}/{video}", str(src), timeout=1800)
                    out = work / f"{jid}.mp4"
                    size = squeeze(src, out, work)
                    rclone("copyto", f"{REMOTE}{DONE}/{d}/{n}/caption_tiktok.txt", f"{REMOTE}{QUEUE}/{jid}.txt")
                    rclone("copyto", str(out), f"{REMOTE}{QUEUE}/{jid}.mp4", timeout=1800)
                    print(f"  {jid}: {video} → {QUEUE}/{jid}.mp4 ({size / 1e6:.2f} МБ)", flush=True)
                    made += 1
                    src.unlink(missing_ok=True)
                except (RuntimeError, subprocess.CalledProcessError) as e:
                    print(f"  {jid}: ошибка — {e}", flush=True)
                    errors += 1
    print(f"Готово: новых копий {made}, ошибок {errors}", flush=True)
    return 1 if errors and not made else 0


if __name__ == "__main__":
    sys.exit(main())
