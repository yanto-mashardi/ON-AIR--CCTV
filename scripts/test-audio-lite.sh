#!/bin/bash
set -euo pipefail

DIR=/run/broadcast-audio-lite

echo "=== MEMBUAT AUDIO SIMULASI ==="

for FREQ in 440 660; do
    ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i "sine=frequency=$FREQ:sample_rate=44100" \
    -t 5 -ac 2 -c:a libmp3lame -b:a 128k \
    "$DIR/$FREQ.mp3"
done

echo "=== PENGUJIAN PERGANTIAN AUDIO ==="

(
    for FREQ in 440 660 440 660; do
        echo "Memutar audio $FREQ" >&2

        ffmpeg -hide_banner -loglevel error \
        -i "$DIR/$FREQ.mp3" \
        -vn -ar 44100 -ac 2 \
        -f s16le pipe:1
    done
) | ffmpeg -hide_banner -loglevel error -y \
-re -f s16le -ar 44100 -ac 2 -i pipe:0 \
-c:a aac -b:a 128k \
"$DIR/output.m4a"

echo "=== VERIFIKASI OUTPUT ==="

ffprobe -v error \
-show_entries stream=codec_name,sample_rate,channels \
-show_entries format=duration,size \
-of json "$DIR/output.m4a"

echo "=== VERIFIKASI DECODE ==="

ffmpeg -v error -xerror \
-i "$DIR/output.m4a" -f null -

echo "=== PENGUJIAN SELESAI ==="
