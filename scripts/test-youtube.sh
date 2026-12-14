#!/bin/bash
# Separate, bounded synthetic stream, no CCTV migration and no existing stream key.
set -euo pipefail
umask 077
dir="${RUNTIME_DIRECTORY:?}"
key="$(cat "${CREDENTIALS_DIRECTORY:?}/youtube-test-key")"
[[ "$key" =~ ^[A-Za-z0-9_-]{8,128}$ ]] || { echo "Invalid test stream key"; exit 2; }
# Create short video once; copy H264 at runtime to minimize CPU.
ffmpeg -nostdin -v error -y -f lavfi -i color=c=navy:s=640x360:r=30 \
 -t 4 -c:v libx264 -threads 1 -preset ultrafast -pix_fmt yuv420p \
 -g 60 -b:v 1000k -minrate 1000k -maxrate 1000k -bufsize 2000k \
 -x264-params nal-hrd=cbr -an "$dir/test.ts"
echo "Sending 90-second TEST signal to YouTube (no CCTV input)"
ffmpeg -nostdin -loglevel quiet -nostats -progress pipe:1 \
 -re -stream_loop -1 -i "$dir/test.ts" \
 -re -f lavfi -i sine=frequency=440:sample_rate=44100 \
 -t 90 -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -ac 2 -b:a 128k \
 -f flv -flvflags no_duration_filesize "rtmps://a.rtmps.youtube.com:443/live2/$key"
