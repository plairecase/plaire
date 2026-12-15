#!/usr/bin/env bash
# ffmpeg + rclone для GitHub Actions. Сначала apt (быстро, если зеркала Ubuntu живы); если apt завис или упал —
# готовые сборки: ffmpeg static (johnvansickle.com, с vidstab и zimg) и rclone с downloads.rclone.org.
set -u
# движки качества (этап A): статическая сборка ffmpeg BtbN (GPL) — в ней vid.stab, libvmaf, zimg; кэш —
# ~/.cache/ffmpeg-btbn (actions/cache в workflow). Не скачалась — ffmpeg из apt, как раньше (без VMAF: SSIM).
FFDIR="$HOME/.cache/ffmpeg-btbn"
if [ ! -x "$FFDIR/bin/ffmpeg" ]; then
  mkdir -p "$FFDIR/bin"
  t=$(mktemp -d)
  for n in ffmpeg-n8.1-latest-linux64-gpl-8.1 ffmpeg-n8.2-latest-linux64-gpl-8.2 ffmpeg-master-latest-linux64-gpl; do
    if curl -fsSL --retry 3 --max-time 300 -o "$t/ff.tar.xz" \
        "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/$n.tar.xz" \
        && tar -xJf "$t/ff.tar.xz" -C "$t" && cp "$t/$n/bin/ffmpeg" "$t/$n/bin/ffprobe" "$FFDIR/bin/"; then
      echo "ffmpeg BtbN: $n" > "$FFDIR/VERSION"
      break
    fi
  done
  rm -rf "$t"
fi
if [ -x "$FFDIR/bin/ffmpeg" ]; then
  sudo ln -sf "$FFDIR/bin/ffmpeg" /usr/local/bin/ffmpeg
  sudo ln -sf "$FFDIR/bin/ffprobe" /usr/local/bin/ffprobe
  cat "$FFDIR/VERSION" 2>/dev/null
fi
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
ffmpeg -hide_banner -filters 2>/dev/null | grep -q libvmaf && echo "libvmaf: есть" || echo "⚠️ libvmaf нет — проверка экспорта по SSIM"
