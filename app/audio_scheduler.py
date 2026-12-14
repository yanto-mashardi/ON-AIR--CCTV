#!/usr/bin/env python3

import argparse
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

parser = argparse.ArgumentParser()
parser.add_argument(
    "--audio-dir",
    default="/opt/cctv-broadcast/audio"
)
parser.add_argument("--demo", action="store_true")
args = parser.parse_args()

BASE = Path(args.audio_dir)
WIB = ZoneInfo("Asia/Jakarta")

RATE = 44100
CHUNK = 17640
SILENCE = bytes(CHUNK)

positions = {}
process = None
current = None
counter = 0

def log(message):
    print(message, file=sys.stderr, flush=True)

def category(hour):
    if 5 <= hour < 6:
        return "almatsurat-pagi"
    if 12 <= hour < 16:
        return "ceramah"
    if 16 <= hour < 17:
        return "almatsurat-sore"
    return "murottal"

def files(folder):
    return sorted(
        p for p in (BASE / folder).glob("*")
        if p.is_file() and p.suffix.lower() == ".mp3"
    )

def stop_audio():
    global process

    if process is not None:
        process.stdout.close()

        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        process = None

def start_audio(folder):
    global process

    available = files(folder)

    if not available:
        folder = "murottal"
        available = files(folder)

    if not available:
        return

    index = positions.get(folder, 0)
    selected = available[index % len(available)]
    positions[folder] = index + 1

    log("PLAY: " + str(selected))

    process = subprocess.Popen([
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel", "error",
        "-threads", "1",
        "-i", str(selected),
        "-vn",
        "-ar", str(RATE),
        "-ac", "2",
        "-f", "s16le",
        "pipe:1"
    ], stdout=subprocess.PIPE)

try:
    while True:

        if args.demo:
            if counter >= 250:
                break
            hour = [0, 5, 12, 16, 17][counter // 50]
        else:
            hour = datetime.now(WIB).hour

        selected_category = category(hour)

        if selected_category != current:
            stop_audio()
            current = selected_category
            log("PROGRAM: " + current)

        if process is None:
            start_audio(current)

        data = SILENCE

        if process is not None:
            data = process.stdout.read(CHUNK)

            if len(data) < CHUNK:
                data = data.ljust(CHUNK, b"\x00")
                stop_audio()

        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()

        counter += 1

except BrokenPipeError:
    pass

finally:
    stop_audio()
