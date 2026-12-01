#!/usr/bin/env bash
# ffmpeg + rclone для GitHub Actions. Сначала apt (быстро, если зеркала Ubuntu живы); если apt завис или упал —
# готовые сборки: ffmpeg static (johnvansickle.com, с vidstab и zimg) и rclone с downloads.rclone.org.
set -u
have() { command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1 && command -v rclone >/dev/null 2>&1; }
for i in 1 2; do
  sudo timeout 150 apt-get update -qq -o Acquire::Retries=2 -o Acquire::http::Timeout=20 \
    && sudo timeout 240 apt-get install -y -qq -o Acquire::Retries=2 ffmpeg rclone && break
  echo "apt завис или упал, попытка $i"
  sleep 5
done
if ! have; then
  echo "apt не справился — ставлю готовые сборки"
  tmp=$(mktemp -d)
  if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
    curl -fsSL --retry 3 --max-time 300 https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
      | tar -xJ -C "$tmp"
    sudo cp "$tmp"/ffmpeg-*-static/ffmpeg "$tmp"/ffmpeg-*-static/ffprobe /usr/local/bin/
  fi
  if ! command -v rclone >/dev/null 2>&1; then
    curl -fsSL --retry 3 --max-time 180 -o "$tmp/rclone.zip" https://downloads.rclone.org/rclone-current-linux-amd64.zip
    unzip -q "$tmp/rclone.zip" -d "$tmp"
    sudo cp "$tmp"/rclone-*-linux-amd64/rclone /usr/local/bin/
  fi
fi
ffmpeg -version | head -1 && rclone version | head -1
ffmpeg -hide_banner -filters 2>/dev/null | grep -q vidstab && echo "vidstab: есть" || echo "⚠️ vidstab нет — стабилизация через deshake"
