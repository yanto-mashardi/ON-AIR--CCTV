#!/usr/bin/env python3
"""Bounded PCM scheduler for a paced downstream FFmpeg consumer."""
import argparse
import json
import os
import select
import subprocess
import sys
import time
from array import array
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RATE = 44100
CHUNK = 17640  # 100 ms, stereo signed 16-bit PCM
SILENCE = bytes(CHUNK)
WIB = ZoneInfo("Asia/Jakarta")
CATEGORIES = ("murottal", "almatsurat-pagi", "ceramah", "almatsurat-sore")
DEFAULT = {"volume": 1.0, "slots": [
    {"start": "00:00", "end": "05:00", "category": "murottal"},
    {"start": "05:00", "end": "06:00", "category": "almatsurat-pagi"},
    {"start": "06:00", "end": "12:00", "category": "murottal"},
    {"start": "12:00", "end": "16:00", "category": "ceramah"},
    {"start": "16:00", "end": "17:00", "category": "almatsurat-sore"},
    {"start": "17:00", "end": "24:00", "category": "murottal"},
]}

def log(message):
    print(message, file=sys.stderr, flush=True)

def minute(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":" or not (value[:2]+value[3:]).isdigit():
        raise ValueError("Expected HH:MM")
    h, m = map(int, value.split(":"))
    if h > 24 or m >= 60 or (h == 24 and m != 0):
        raise ValueError("Invalid time: " + value)
    return h * 60 + m

def validate(config):
    volume = config["volume"]
    if type(volume) not in (int, float) or not 0 <= volume <= 1:
        raise ValueError("volume must be between 0 and 1")
    slots = []
    for item in config["slots"]:
        a, b = minute(item["start"]), minute(item["end"])
        category = item["category"]
        if not a < b or category not in CATEGORIES:
            raise ValueError("Invalid schedule slot")
        slots.append((a, b, category))
    slots.sort()
    cursor = 0
    for a, b, _ in slots:
        if a != cursor:
            raise ValueError("Schedule has gap or overlap")
        cursor = b
    if cursor != 1440:
        raise ValueError("Schedule must cover 24 hours")
    return slots, float(volume)

def category_at(slots, minutes):
    return next(cat for a, b, cat in slots if a <= minutes < b)

class Scheduler:
    def __init__(self, base, volume, drive=None):
        self.base = Path(base)
        self.drive = drive
        self.volume = volume
        self.positions = {}
        self.failed = {}
        self.process = None
        self.path = None
        self.had_data = False
        self.samples_bytes = 0
        self.track_name = None
        self.track_category = None
        self.track_source = None

    def files(self, folder):
        now = time.monotonic()
        return sorted(p for p in (self.base / folder).glob("*")
                      if p.is_file() and not p.is_symlink()
                      and p.suffix.lower() == ".mp3"
                      and self.failed.get(p, 0) <= now)

    def stop(self):
        proc, self.process = self.process, None
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        proc.stdout.close()
        if self.drive:
            self.drive.release()

    def start(self, category):
        if self.drive:
            self.drive.request(category,True)
            candidate=self.drive.choose(category,self.failed)
            if candidate is None and category!="murottal":
                candidate=self.drive.choose("murottal",self.failed)
            if candidate is not None:
                self.open_track(candidate)
                self.track_name=self.drive.current_name
                self.track_category=self.drive.current_category
                self.track_source="drive"
                return
        for folder in dict.fromkeys((category, "murottal")):
            available = self.files(folder)
            if available:
                i = self.positions.get(folder, 0)
                self.path = available[i % len(available)]
                self.positions[folder] = i + 1
                self.open_track(self.path)
                self.track_name=self.path.name
                self.track_category=folder
                self.track_source="local"
                return

    def open_track(self,path):
        self.path=path
        self.had_data=False
        self.samples_bytes=0
        log("PLAY: "+str(path))
        self.process=subprocess.Popen([
            "ffmpeg","-nostdin","-hide_banner","-loglevel","error","-threads","1",
            "-i",str(path),"-vn","-af",f"volume={self.volume}","-ar",str(RATE),
            "-ac","2","-f","s16le","pipe:1"
        ],stdout=subprocess.PIPE,bufsize=0)

    def read(self, category):
        if self.process is None:
            self.start(category)
        if self.process is None:
            return SILENCE
        data = bytearray()
        deadline = time.monotonic() + 2
        failed = False
        while len(data) < CHUNK:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                failed = True
                break
            part = os.read(self.process.stdout.fileno(), CHUNK - len(data))
            if not part:
                try:
                    code = self.process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    code = -1
                failed = code != 0 or not (self.had_data or data)
                break
            data.extend(part)
        self.samples_bytes += len(data)
        self.had_data |= bool(data)
        if len(data) < CHUNK:
            if failed:
                self.failed[self.path] = time.monotonic() + 30
                log("SKIP: " + str(self.path))
            self.stop()
        return bytes(data).ljust(CHUNK, b"\x00")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio-dir", default="/opt/cctv-broadcast/audio")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--drive-settings", type=Path)
    parser.add_argument("--drive-account", type=Path)
    parser.add_argument("--drive-status", type=Path)
    parser.add_argument("--playback-status", type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text()) if args.config else DEFAULT
    slots, volume = validate(config)
    drive=None
    if args.drive_settings:
        from drive_cache import DriveCache,Rclone
        if not args.drive_account or not args.drive_status:
            parser.error("Drive account and status path required")
        drive=DriveCache(Rclone(args.drive_settings,args.drive_account),
                         args.drive_status.parent/"drive-cache",args.drive_status)
    player = Scheduler(args.audio_dir, volume, drive)
    current = None
    counter = 0
    last_report = 0.0
    try:
        while not args.demo or counter < 250:
            if args.demo:
                minutes = [0, 300, 720, 960, 1020][counter // 50]
            else:
                now = datetime.now(WIB)
                minutes = now.hour * 60 + now.minute
            cat = category_at(slots, minutes)
            # Do not interrupt a healthy decoder at a schedule boundary.
            # read() drains its PCM until EOF, then clears process. On the next
            # chunk choose the schedule that is valid now, not a stale queue.
            if drive and (counter%50==0 or cat!=current):
                drive.request(cat,True)
            if player.process is None and cat != current:
                current = cat
                log("PROGRAM: " + cat)
            pcm=player.read(current)
            sys.stdout.buffer.write(pcm)
            sys.stdout.buffer.flush()
            if args.playback_status and time.monotonic()-last_report>=2:
                last_report=time.monotonic()
                playing=player.process is not None and player.had_data
                samples=array("h",pcm)
                if sys.byteorder!="little":
                    samples.byteswap()
                report={"updated":time.time(),"name":player.track_name if playing else None,
                        "category":player.track_category if playing else None,
                        "source":player.track_source if playing else "silence",
                        "seconds":round(player.samples_bytes/(RATE*4),1) if playing else 0,
                        "peak":round(max(map(abs,samples),default=0)/32768,4)}
                tmp=args.playback_status.with_suffix(".tmp")
                try:
                    tmp.write_text(json.dumps(report))
                    os.replace(tmp,args.playback_status)
                except OSError:
                    pass
            counter += 1
    except BrokenPipeError:
        pass
    finally:
        player.stop()
        if drive:
            drive.close()

if __name__ == "__main__":
    main()
