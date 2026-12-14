#!/bin/bash
set -e

DIR=/run/cctv-broadcast-audio-test
CONFIG=/opt/cctv-broadcast/config/audio-test.liq

echo "=== MEMBUAT AUDIO SIMULASI ==="

for FREQ in 440 660; do
    ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i "sine=frequency=$FREQ:sample_rate=44100" \
    -t 5 -ac 2 -c:a libmp3lame -b:a 128k \
    "$DIR/audio-$FREQ.mp3"
done

printf '%s\n' \
"$DIR/audio-440.mp3" \
"$DIR/audio-660.mp3" \
> "$DIR/playlist.m3u"

echo "=== VALIDASI KONFIGURASI ==="
liquidsoap --check "$CONFIG"

echo "=== PENGUJIAN PLAYLIST ==="
RC=0
timeout -k 5s 25s liquidsoap "$CONFIG" || RC=$?

if [ "$RC" -ne 0 ] && [ "$RC" -ne 124 ]; then
    echo "Liquidsoap gagal: $RC"
    exit "$RC"
fi

echo "=== VERIFIKASI OUTPUT ==="
ffprobe -v error \
-show_entries stream=codec_name,sample_rate,channels \
-show_entries format=duration,size \
-of json "$DIR/output.mp3"

echo "=== VERIFIKASI LEVEL AUDIO ==="
ffmpeg -hide_banner -i "$DIR/output.mp3" \
-af volumedetect -f null - 2>&1 |
grep -E 'mean_volume|max_volume'
