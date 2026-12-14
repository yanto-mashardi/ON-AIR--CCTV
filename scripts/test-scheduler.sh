#!/bin/bash
set -euo pipefail

DIR=/run/broadcast-scheduler-test

echo "=== MEMBUAT AUDIO SIMULASI ==="

FREQ=300

for CAT in murottal almatsurat-pagi ceramah almatsurat-sore; do

    mkdir -p "$DIR/$CAT"

    ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i "sine=frequency=$FREQ:sample_rate=44100" \
    -t 8 -ac 2 -c:a libmp3lame -b:a 128k \
    "$DIR/$CAT/test.mp3"

    FREQ=$((FREQ+100))

done

echo "=== PENGUJIAN SCHEDULER ==="

python3 -u \
/opt/cctv-broadcast/app/audio_scheduler.py \
--audio-dir "$DIR" --demo |
ffmpeg -hide_banner -loglevel error -y \
-re -f s16le -ar 44100 -ac 2 \
-i pipe:0 \
-c:a aac -b:a 128k \
"$DIR/output.m4a"

echo "=== VERIFIKASI OUTPUT ==="

ffprobe -v error \
-show_entries stream=codec_name,sample_rate,channels \
-show_entries format=duration,size \
-of json "$DIR/output.m4a"

ffmpeg -v error -xerror \
-i "$DIR/output.m4a" -f null -

echo "=== SELESAI ==="
