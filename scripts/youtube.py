"""YouTube Shorts через Make.com (бесплатный тариф): вызывается из scripts/publish.py по кнопке «Опубликовать».

Бесплатный Make пропускает файлы только до 5 МБ, а ролики дня весят 20–30 МБ (14 Мбит/с). Поэтому:
1. `squeeze` пережимает ролик в H.264 1080×1920 до ~4,7 МБ (двухпроходно, битрейт по длине ролика);
2. копия кладётся на Диск в `_youtube/queue/<id>.mp4`;
3. `publish` зовёт вебхук сценария Make (секрет MAKE_YOUTUBE_WEBHOOK) с ID файла и подписью;
   Make скачивает файл, грузит в YouTube и отвечает JSON {"video_id": "..."};
4. копия удаляется с Диска.

Сценарий Make: Webhooks → Custom webhook · Google Drive → Download a File ({{1.file_id}}) ·
YouTube → Upload a Video (title {{1.title}}, description {{1.description}}, privacy {{1.privacy}}) ·
Webhooks → Webhook response (200, {"video_id": "{{3.id}}"}). ≈ 4 кредита на ролик.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import subprocess
from pathlib import Path

REMOTE = "gdrive:"
QUEUE = "_youtube/queue"
LIMIT = 4_700_000                 # байт; запас до 5 МБ Make (5 242 880)
AUDIO_K = 96                      # кбит/с AAC
NET = ["--timeout", "60s", "--contimeout", "20s", "--low-level-retries", "10", "--retries", "3"]


def rclone(*args: str, timeout: int = 900) -> str:
    res = subprocess.run(["rclone", *args, *NET], capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"rclone {args[0]}: {res.stderr.strip()[-500:]}")
    return res.stdout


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


def title_of(caption: str) -> str:
    """Первая строка подписи без хэштегов, до 95 символов (лимит YouTube 100)."""
    first = next((ln.strip() for ln in caption.splitlines() if ln.strip()), "") or "Plaire"
    words = [w for w in first.split() if not w.startswith("#")]
    t = " ".join(words) or first
    return t if len(t) <= 95 else t[:94].rsplit(" ", 1)[0] + "…"


def publish(video: Path, caption: str, jid: str, work: Path, voice: bool = False) -> dict:
    """voice — в ролике голос ИИ: Make получает поле contains_synthetic_media (в YouTube — status.containsSyntheticMedia). Сценарий
    Make, где это поле не подключено, его не заметит."""
    hook = (os.environ.get("MAKE_YOUTUBE_WEBHOOK") or "").strip()
    if not hook.startswith("https://"):
        return {"ok": False, "error": "YouTube не подключён: нет секрета MAKE_YOUTUBE_WEBHOOK (адрес вебхука Make)"}
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::add-mask::{hook}", flush=True)
    small = work / f"{jid}_yt.mp4"
    size = squeeze(video, small, work)
    remote = f"{REMOTE}{QUEUE}/{jid}.mp4"
    rclone("copyto", str(small), remote, timeout=1800)
    small.unlink(missing_ok=True)
    try:
        info = json.loads(rclone("lsjson", remote, "--files-only") or "[]")
        if not info:
            raise RuntimeError("копия не появилась на Диске")
        payload = {"file_id": info[0]["ID"], "file_name": f"{jid}.mp4", "title": title_of(caption),
                   "description": caption.strip(), "privacy": os.environ.get("YOUTUBE_PRIVACY") or "public",
                   **({"contains_synthetic_media": True} if voice else {})}
        req = urllib.request.Request(hook, data=json.dumps(payload, ensure_ascii=False).encode(), method="POST",
                                     headers={"Content-Type": "application/json; charset=UTF-8"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                raw = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": f"Make: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}"}
        try:
            vid = (json.loads(raw) or {}).get("video_id") or ""
        except ValueError:
            vid = ""
        if raw.strip().lower() == "accepted" or not vid:
            return {"ok": True, "note": f"Make принял ролик ({size / 1e6:.1f} МБ); ссылка появится в YouTube Studio",
                    "url": "https://studio.youtube.com/"}
        return {"ok": True, "video_id": vid, "url": f"https://youtube.com/shorts/{vid}"}
    finally:
        try:
            rclone("deletefile", remote)
        except RuntimeError:
            pass
