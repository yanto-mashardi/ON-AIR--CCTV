#!/bin/bash
set -e

BASE=/opt/cctv-broadcast
URL=rtmp://127.0.0.1:1936/broadcast-test

cleanup() {
    jobs -pr | xargs -r kill 2>/dev/null || true
}
trap cleanup EXIT

echo "=== START MEDIAMTX TEST ==="
"$BASE/bin/mediamtx" \
"$BASE/config/mediamtx.yml" &
sleep 2

echo "=== SIMULASI VIDEO CCTV ==="
ffmpeg -hide_banner -loglevel warning \
-re -f lavfi -i testsrc2=size=320x180:rate=10 \
-t 45 -an \
-c:v libx264 -preset ultrafast \
-tune zerolatency -threads 1 \
-pix_fmt yuv420p -g 20 \
-f flv "$URL" &
sleep 4

echo "=== GABUNGKAN VIDEO DAN AUDIO ==="
timeout 35 ffmpeg -hide_banner \
-loglevel warning -y \
-i "$URL" \
-f lavfi -i sine=frequency=440:sample_rate=44100 \
-map 0:v:0 -map 1:a:0 \
-c:v copy \
-c:a aac -b:a 128k -ac 2 \
-t 15 -f flv \
"$BASE/logs/test-av.flv"

echo "=== VERIFIKASI OUTPUT ==="
ffprobe -v error \
-show_entries stream=codec_name,codec_type \
-show_entries format=duration,size \
-of json "$BASE/logs/test-av.flv"
