"""Own only the child processes created by this dashboard. No systemctl or shell."""
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

class Broadcast:
    def __init__(self, library, config_path=None, drive_settings=None, drive_account=None):
        self.library = library
        self.config_path = config_path
        self.drive_settings=drive_settings
        self.drive_account=drive_account
        self.drive_status=library.root/"drive-status.json"
        self.player = self.encoder = None
        self.state = "stopped"
        self.mode = "audio-test"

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
        return cfg

    def status(self):
        if self.player is not None and (self.player.poll() is not None or
                                        self.encoder is None or self.encoder.poll() is not None):
            self.stop()
            self.state = "error"
        drive={"enabled":bool(self.drive_settings),"message":"Drive belum dikonfigurasi"}
        if self.drive_settings:
            drive["message"]="Tekan Start untuk membaca Drive"
            if self.state=="running":
                try:
                    drive.update(json.loads(self.drive_status.read_text()))
                except (OSError,ValueError):
                    pass
        return {"state": self.state, "mode": self.mode,
                "configured": self.config_path is not None,"drive":drive}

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

    def stop(self):
        self.terminate(self.encoder)
        self.terminate(self.player)
        self.encoder = self.player = None
        self.state = "stopped"

    def start(self):
        if self.status()["state"] == "running":
            return self.status()
        config = self.config()
        self.mode = "youtube" if config else "audio-test"
        self.library.config()  # fail early on invalid JSON
        command = [sys.executable, "-u", str(Path(__file__).parent/"audio_scheduler.py"),
                   "--audio-dir", str(self.library.audio)]
        if self.library.schedule.exists():
            command += ["--config", str(self.library.schedule)]
        if self.drive_settings:
            self.drive_status.unlink(missing_ok=True)
            command += ["--drive-settings",str(self.drive_settings),"--drive-account",
                        str(self.drive_account),"--drive-status",str(self.drive_status)]
        encoder = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
        if config:
            encoder += ["-thread_queue_size", "128", "-i", config["input"]]
        encoder += ["-re", "-thread_queue_size", "128", "-f", "s16le", "-ar", "44100",
                    "-ac", "2", "-i", "pipe:0"]
        if config:
            encoder += ["-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "128k", "-f", "flv", "-flvflags", "no_duration_filesize", config["output"]]
        else:
            encoder += ["-c:a", "aac", "-b:a", "128k", "-f", "null", "-"]
        try:
            self.player = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                self.encoder = subprocess.Popen(encoder, stdin=self.player.stdout,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            finally:
                self.player.stdout.close()
        except (OSError, ValueError):
            self.stop()
            self.state = "error"
            raise
        self.state = "running"
        return self.status()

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
