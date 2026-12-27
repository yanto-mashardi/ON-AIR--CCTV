"""Own only the child processes created by this dashboard. No systemctl or shell."""
import json
import os
import re
import signal
import subprocess
import sys
import time
import tempfile
from urllib.request import urlopen
from pathlib import Path
from urllib.parse import urlsplit

SOURCE_PATHS = {"cctv": "broadcast-test", "mobile-01": "live/mobile-01",
                "mobile-02": "live/mobile-02", "obs-01": "live/obs-01"}
SOURCE_LABELS = {"cctv": "CCTV", "mobile-01": "HP 1", "mobile-02": "HP 2", "obs-01": "OBS"}
AUDIO_MODES = ("scheduler", "source")

def source_url(source):
    if source not in SOURCE_PATHS:
        raise ValueError("Invalid source")
    return "rtmp://127.0.0.1:1936/" + SOURCE_PATHS[source]

class Broadcast:
    def __init__(self, library, config_path=None, drive_settings=None, drive_account=None):
        self.library = library
        self.config_path = config_path
        self.drive_settings=drive_settings
        self.drive_account=drive_account
        self.drive_status=library.root/"drive-status.json"
        self.playback_status=library.root/"playback-status.json"
        self.player = self.encoder = None
        self.state = "stopped"
        self.mode = "audio-test"
        self.wanted = False
        self.retries = 0
        self.retry_at = 0.0
        self.last_frame = 0
        self.last_video = None
        self.started_at = 0.0
        self.progress_buf = b""
        self.error_buf = b""
        self.reason = ""
        self.error_hint = ""
        self.metrics = {}
        self.last_output = None
        self.output_bytes = 0
        self.output_time_us = 0
        self.last_media_time = None
        self.selection_path = library.root/"source-settings.json"
        self.source, self.audio_mode = "cctv", "scheduler"
        self.last_source_check = -100.0
        self.source_cache = {}
        try:
            saved = json.loads(self.selection_path.read_text())
            if saved["source"] in SOURCE_PATHS and saved["audio_mode"] in AUDIO_MODES:
                self.source, self.audio_mode = saved["source"], saved["audio_mode"]
        except (OSError, ValueError, TypeError, KeyError):
            pass

    def select(self, source, audio_mode):
        if self.wanted:
            raise ValueError("Stop output before selecting source")
        if source not in SOURCE_PATHS or audio_mode not in AUDIO_MODES:
            raise ValueError("Invalid source or audio mode")
        if audio_mode == "source" and not self.config_path:
            raise ValueError("YouTube configuration required")
        with tempfile.NamedTemporaryFile(mode="w", dir=self.library.root, delete=False) as f:
            temp = Path(f.name)
            try:
                json.dump({"source": source, "audio_mode": audio_mode}, f)
                f.flush()
                os.fsync(f.fileno())
                os.replace(temp, self.selection_path)
            finally:
                temp.unlink(missing_ok=True)
        self.source, self.audio_mode = source, audio_mode
        return self.status()

    def sources(self):
        now = time.monotonic()
        if now - self.last_source_check >= 3:
            self.last_source_check = now
            # API only on loopback; absent API means unknown, never offline.
            try:
                with urlopen("http://127.0.0.1:9998/v3/paths/list?itemsPerPage=100", timeout=0.6) as response:
                    data = json.loads(response.read(262144))
                items = {x["name"]: x for x in data["items"]}
                self.source_cache = {}
                for source, path in SOURCE_PATHS.items():
                    x = items.get(path, {})
                    self.source_cache[source] = {
                        "status": "ready" if x.get("ready") else "offline",
                        "tracks": [str(t)[:40] for t in x.get("tracks", [])][:8],
                        "bytes_received": max(0, int(x.get("bytesReceived", 0)))}
            except (OSError, ValueError, KeyError, TypeError):
                self.source_cache = {}
        return [{"id": key, "label": SOURCE_LABELS[key], "path": path,
                 **self.source_cache.get(key, {"status": "unknown", "tracks": [], "bytes_received": 0})}
                for key, path in SOURCE_PATHS.items()]

    def preview(self, source):
        # Explicit single frame, never a continuous preview encoder.
        result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-rw_timeout", "3000000",
                                 "-i", source_url(source), "-an", "-frames:v", "1",
                                 "-vf", "scale=640:-2", "-threads", "1", "-f", "image2pipe",
                                 "-vcodec", "mjpeg", "pipe:1"], capture_output=True, timeout=6, check=True)
        if not result.stdout.startswith(b"\xff\xd8") or len(result.stdout) > 1048576:
            raise ValueError("Preview not available")
        return result.stdout

    def config(self):
        if self.config_path is None:
            return None
        cfg = json.loads(Path(self.config_path).read_text())
        # Only the independent relay may be read. No BIMA2 paths or arbitrary input.
        if cfg.get("input") != "rtmp://127.0.0.1:1936/broadcast-test":
            raise ValueError("Invalid independent relay input")
        target = urlsplit(cfg["output"])
        if (target.scheme != "rtmps" or target.hostname not in
                ("a.rtmps.youtube.com", "b.rtmps.youtube.com") or
                target.username or target.password or target.query or target.fragment or
                target.port not in (None, 443) or not target.path.startswith("/live2/") or
                not target.path.removeprefix("/live2/")):
            raise ValueError("Invalid YouTube destination")
        return {**cfg, "input": source_url(self.source)}

    @staticmethod
    def drain(pipe):
        if pipe is None:
            return b""
        try:
            return os.read(pipe.fileno(), 65536)
        except (BlockingIOError, OSError, ValueError):
            return b""

    def observe(self, now):
        if self.encoder is None:
            return
        self.progress_buf += self.drain(self.encoder.stdout)
        lines = self.progress_buf.split(b"\n")
        self.progress_buf = lines.pop()[-4096:]
        for line in lines:
            k, _, v = line.partition(b"=")
            if k in (b"fps", b"bitrate", b"speed"):
                value=v.strip().decode("ascii","ignore")
                if re.fullmatch(r"[0-9.]+(?:kbits/s|x)?|N/A",value):
                    self.metrics[k.decode()]=value
            if k == b"total_size":
                try:
                    size = int(v)
                except ValueError:
                    continue
                if size > self.output_bytes:
                    self.output_bytes = size
                    self.last_output = now
            if k == b"out_time_us":
                try:
                    media_time = int(v)
                except ValueError:
                    continue
                if media_time > self.output_time_us:
                    self.output_time_us = media_time
                    self.last_media_time = now
            if k == b"frame":
                try:
                    frame = int(v)
                except ValueError:
                    continue
                if frame > self.last_frame:
                    self.last_frame = frame
                    self.last_video = now
        # Never store or publish raw stderr: it may contain the YouTube key.
        self.error_buf += self.drain(self.encoder.stderr)
        lines = self.error_buf.split(b"\n")
        self.error_buf = lines.pop()[-4096:]
        for line in lines:
            lower = line.lower()
            if any(x in lower for x in (b"broken pipe", b"connection reset", b"timed out", b"connection refused", b"input/output error", b"end of file")):
                self.error_hint = "Koneksi input/output terputus atau timeout"
            elif any(x in lower for x in (b"server error", b"publish", b"authentication", b"403")):
                self.error_hint = "Server menolak koneksi atau publikasi"
            elif b"timestamp" in lower or b"non-monoton" in lower:
                self.error_hint = "Timestamp media bermasalah"
            elif line.strip():
                self.error_hint = "FFmpeg melaporkan error (detail sensitif tidak ditampilkan)"

    def failed(self, reason, now):
        self.reason = reason + (": " + self.error_hint if self.error_hint else "")
        if self.wanted and self.mode == "youtube" and self.player is not None and self.player.poll() is None:
            self.cleanup_encoder()
        else:
            self.cleanup()
        if self.wanted and self.mode == "youtube":
            self.retries += 1
            self.retry_at = now + min(30, 5 * 2 ** min(self.retries-1, 3))
            self.state = "reconnecting"
        else:
            self.wanted = False
            self.state = "error"

    def tick(self):
        now = time.monotonic()
        if self.encoder is not None:
            self.observe(now)
            if self.encoder.poll() is not None or (self.audio_mode == "scheduler" and (self.player is None or self.player.poll() is not None)):
                self.failed("Proses encoder atau scheduler berhenti", now)
            elif self.mode == "youtube":
                # FFmpeg 6.1 suppresses video frame metrics in streamcopy.
                # Only local output progress is guaranteed; neither signal
                # confirms remote playback or video presence independently.
                if (self.last_media_time is None or self.last_output is None) and now-self.started_at > 40:
                    self.failed("Output belum mulai dalam 40 detik", now)
                elif self.last_output is not None and now-self.last_output > 20:
                    self.failed("Byte output tidak bertambah selama 20 detik", now)
                elif self.last_media_time is not None and now-self.last_media_time > 20:
                    self.failed("Waktu media tidak bertambah selama 20 detik", now)
                elif self.last_output is not None and self.last_media_time is not None and now-self.started_at > 60:
                    self.retries = 0
        if self.wanted and self.state == "reconnecting" and now >= self.retry_at:
            try:
                self.launch()
            except (OSError, ValueError, KeyError, TypeError):
                self.failed("Gagal memulai ulang encoder", time.monotonic())

    def status(self):
        self.tick()
        drive={"enabled":bool(self.drive_settings),"message":"Drive belum dikonfigurasi"}
        if self.drive_settings:
            drive["message"]="Tekan Start untuk membaca Drive"
            if self.wanted and self.player is not None:
                try:
                    drive.update(json.loads(self.drive_status.read_text()))
                    transfer=drive.get("transfer")
                    if transfer:
                        part=transfer.pop("part","")
                        size=transfer["size"]
                        done=0
                        if re.fullmatch(r"[0-9a-f]{64}\.part",part):
                            try:
                                done=(self.library.root/"drive-cache"/part).stat().st_size
                            except OSError:
                                pass
                        transfer["bytes"]=min(size,done)
                        transfer["percent"]=round(100*min(size,done)/size,1) if size else 0
                        transfer["phase"]="validating" if done>=size else "downloading"
                except (OSError,ValueError):
                    pass
        playback={}
        if self.wanted and self.player is not None:
            try:
                playback=json.loads(self.playback_status.read_text())
                playback["stale"]=time.time()-playback["updated"]>5
            except (OSError,ValueError,KeyError,TypeError):
                playback={}
        return {"state": self.state, "mode": self.mode,
                "configured": self.config_path is not None,"drive":drive,
                "source":self.source,"audio_mode":self.audio_mode,"sources":self.sources(),
                "wanted":self.wanted,"frames":self.last_frame,"metrics":self.metrics,"playback":playback,
                "output_flowing":self.mode=="youtube" and self.state=="running" and self.last_media_time is not None and self.last_output is not None and time.monotonic()-min(self.last_media_time,self.last_output)<10,
                "video_flowing":self.mode=="youtube" and self.state=="running" and self.last_video is not None and time.monotonic()-self.last_video<10,
                "output_bytes":self.output_bytes,"output_time_us":self.output_time_us,
                "retries":self.retries,"reason":self.reason,
                "retry_in":max(0,round(self.retry_at-time.monotonic())) if self.state=="reconnecting" else 0}

    @staticmethod
    def terminate(proc):
        if proc is None:
            return
        # Scheduler and its MP3 decoder share a dedicated process group.
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()

    def cleanup_encoder(self):
        self.terminate(self.encoder)
        if self.encoder is not None:
            for pipe in (self.encoder.stdout,self.encoder.stderr):
                if pipe is not None:
                    pipe.close()
        self.encoder = None

    def cleanup(self):
        self.cleanup_encoder()
        self.terminate(self.player)
        if self.player is not None and self.player.stdout is not None:
            self.player.stdout.close()
        self.player = None

    def stop(self):
        self.wanted = False
        self.cleanup()
        self.state = "stopped"
        self.retries = 0
        self.reason = ""
        self.last_video = None
        self.last_frame = 0
        self.last_output = None
        self.output_bytes = 0
        self.output_time_us = 0
        self.last_media_time = None

    def start(self, source=None, audio_mode=None):
        if source is not None or audio_mode is not None:
            if source is None or audio_mode is None:
                raise ValueError("Source and audio mode must be supplied together")
            if self.wanted:
                raise ValueError("Stop output before selecting source")
            if (source, audio_mode) != (self.source, self.audio_mode):
                self.select(source, audio_mode)
        if self.wanted:
            return self.status()
        self.config()  # reject invalid configuration before requesting retries
        self.retries = 0
        self.reason = ""
        self.wanted = True
        try:
            self.launch()
        except (OSError, ValueError, KeyError, TypeError):
            self.failed("Gagal memulai encoder", time.monotonic())
            if self.mode != "youtube":
                raise
        return self.status()

    def launch(self):
        config = self.config()
        self.mode = "youtube" if config else "audio-test"
        use_scheduler = not config or self.audio_mode == "scheduler"
        if use_scheduler:
            self.library.config()  # fail early on invalid JSON
        command = [sys.executable, "-u", str(Path(__file__).parent/"audio_scheduler.py"),
                   "--audio-dir", str(self.library.audio), "--playback-status", str(self.playback_status)]
        if self.library.schedule.exists():
            command += ["--config", str(self.library.schedule)]
        if self.drive_settings:
            command += ["--drive-settings",str(self.drive_settings),"--drive-account",
                        str(self.drive_account),"--drive-status",str(self.drive_status)]
        encoder = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-nostats", "-stats_period", "2", "-progress", "pipe:1"]
        if config:
            encoder += ["-rw_timeout", "15000000", "-thread_queue_size", "128", "-i", config["input"]]
        if use_scheduler:
            encoder += ["-re", "-thread_queue_size", "128", "-f", "s16le", "-ar", "44100",
                        "-ac", "2", "-i", "pipe:0"]
        if config:
            encoder += ["-map", "0:v:0", "-map", "1:a:0" if use_scheduler else "0:a:0", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "128k", "-shortest", "-rw_timeout", "15000000", "-f", "flv", "-flvflags", "no_duration_filesize", config["output"]]
        else:
            encoder += ["-c:a", "aac", "-b:a", "128k", "-f", "null", "-"]
        try:
            if use_scheduler and (self.player is None or self.player.poll() is not None):
                self.cleanup()
                self.drive_status.unlink(missing_ok=True)
                self.playback_status.unlink(missing_ok=True)
                self.player = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                stderr=subprocess.DEVNULL, start_new_session=True)
            # Retain the PCM pipe across encoder reconnects. When the pipe fills,
            # the scheduler pauses audio, but its independent Drive worker continues.
            self.encoder = subprocess.Popen(encoder, stdin=self.player.stdout if use_scheduler else subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            os.set_blocking(self.encoder.stdout.fileno(),False)
            os.set_blocking(self.encoder.stderr.fileno(),False)
        except (OSError, ValueError):
            self.cleanup_encoder()
            raise
        self.last_frame = 0
        self.metrics = {}
        self.last_video = None
        self.last_output = None
        self.output_bytes = 0
        self.output_time_us = 0
        self.last_media_time = None
        self.started_at = time.monotonic()
        self.progress_buf = self.error_buf = b""
        self.error_hint = ""
        self.state = "running"

    def action(self, action):
        if action == "start":
            return self.start()
        if action == "stop":
            self.stop()
            return self.status()
        if action == "reset":
            self.stop()
            return self.start()
        raise ValueError("Invalid action")
