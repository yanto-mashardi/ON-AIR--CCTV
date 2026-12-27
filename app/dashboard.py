#!/usr/bin/env python3
"""Loopback-only audio management preview; no control of production services."""
import argparse
import hmac
import json
import os
import re
import shutil
import subprocess
import tempfile
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from audio_scheduler import CATEGORIES, DEFAULT, validate
from broadcast_control import Broadcast

MAX_UPLOAD = 64 * 1024 * 1024
QUOTA = 3 * 1024**3
MAX_JSON = 65536
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,119}\.mp3", re.I)

def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(value, f, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

class Library:
    def __init__(self, root):
        self.root = Path(root)
        self.audio = self.root / "audio"
        self.schedule = self.root / "schedule.json"
        self.root.mkdir(parents=True, exist_ok=True)
        for cat in CATEGORIES:
            (self.audio / cat).mkdir(parents=True, exist_ok=True)

    def config(self):
        return json.loads(self.schedule.read_text()) if self.schedule.exists() else DEFAULT

    def listing(self):
        return {cat: [{"name": p.name, "size": p.stat().st_size}
                      for p in sorted((self.audio/cat).iterdir())
                      if p.is_file() and not p.is_symlink() and NAME.fullmatch(p.name)]
                for cat in CATEGORIES}

    def target(self, category, name):
        if category not in CATEGORIES or not NAME.fullmatch(name):
            raise ValueError("Kategori atau nama MP3 tidak valid")
        path = self.audio / category / name
        if path.is_symlink():
            raise ValueError("Symlink tidak diizinkan")
        return path

    def upload(self, category, name, stream, size):
        target = self.target(category, name)
        if target.exists():
            raise FileExistsError("Nama file sudah digunakan")
        if not 0 < size <= MAX_UPLOAD:
            raise ValueError("Ukuran file maksimum 64 MiB")
        used = sum(x["size"] for items in self.listing().values() for x in items)
        if used + size > QUOTA or shutil.disk_usage(self.root).free < size + 1024**3:
            raise ValueError("Kuota audio atau ruang disk tidak mencukupi")
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as f:
            tmp = Path(f.name)
            try:
                remaining = size
                while remaining:
                    data = stream.read(min(65536, remaining))
                    if not data:
                        raise ValueError("Upload terputus")
                    f.write(data)
                    remaining -= len(data)
                f.flush()
                check = subprocess.run(["ffprobe", "-v", "error", "-f", "mp3",
                    "-show_entries", "stream=codec_name,codec_type:format=duration",
                    "-of", "json", str(tmp)], capture_output=True, timeout=20, check=True)
                info = json.loads(check.stdout)
                if not any(s.get("codec_name") == "mp3" and s.get("codec_type") == "audio" for s in info.get("streams", [])):
                    raise ValueError("File bukan MP3")
                if float(info.get("format", {}).get("duration", 0)) <= 0:
                    raise ValueError("Durasi MP3 tidak valid")
                os.replace(tmp, target)
            finally:
                tmp.unlink(missing_ok=True)

class Server(HTTPServer):
    def __init__(self, address, root, token, stream_config=None, drive_settings=None, drive_account=None):
        if address[0] != "127.0.0.1" or len(token) < 32 or not token.isascii():
            raise ValueError("Loopback dan token ASCII minimal 32 karakter diperlukan")
        self.library = Library(root)
        self.token = token
        self.broadcast = Broadcast(self.library, stream_config, drive_settings, drive_account)
        super().__init__(address, Handler)

    def service_actions(self):
        self.broadcast.status()

    def server_close(self):
        self.broadcast.stop()
        super().server_close()

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(20)
        return sock, addr

class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; media-src blob:; img-src blob:; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_audio(self, path):
        # Open before sending headers; stream bounded chunks rather than loading MP3 into RAM.
        with path.open("rb") as source:
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(os.fstat(source.fileno()).st_size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                shutil.copyfileobj(source, self.wfile, length=65536)
            except OSError:
                # Browser cancelled or disconnected; never append JSON to audio body.
                self.close_connection = True

    def authenticated(self):
        provided = self.headers.get("X-On-Air-Token", "")
        return provided.isascii() and hmac.compare_digest(provided, self.server.token)

    def length(self, limit):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Transfer-Encoding tidak didukung")
        n = int(self.headers.get("Content-Length", "-1"))
        if not 0 <= n <= limit:
            raise ValueError("Content-Length tidak valid")
        return n

    def handle_api(self, method):
        url = urlsplit(self.path)
        lib = self.server.library
        if not self.authenticated():
            return self.send(401, {"error": "Token tidak valid"})
        try:
            if method == "GET" and url.path == "/api/source-preview":
                source = parse_qs(url.query)["source"][0]
                try:
                    return self.send(200, self.server.broadcast.preview(source), "image/jpeg")
                except (ValueError, OSError, subprocess.SubprocessError):
                    return self.send(409, {"error": "Preview tidak tersedia; periksa publisher dan coba lagi."})
            if method == "GET" and url.path == "/api/broadcast":
                return self.send(200, self.server.broadcast.status())
            if method == "POST" and url.path == "/api/broadcast":
                body = json.loads(self.rfile.read(self.length(1024)))
                if body["action"] == "select":
                    if self.server.broadcast.wanted:
                        return self.send(409, {"error":"Stop output YouTube sebelum mengganti sumber."})
                    return self.send(200, self.server.broadcast.select(body["source"], body["audio_mode"]))
                if body["action"] == "start" and ("source" in body or "audio_mode" in body):
                    return self.send(200, self.server.broadcast.start(body.get("source"), body.get("audio_mode")))
                return self.send(200, self.server.broadcast.action(body["action"]))
            if method == "GET" and url.path == "/api/state":
                return self.send(200, {"schedule": lib.config(), "audio": lib.listing(), "mode": "preview", "quota": QUOTA, "broadcast": self.server.broadcast.status()})
            if method == "POST" and url.path == "/api/schedule":
                body = json.loads(self.rfile.read(self.length(MAX_JSON)))
                validate(body)
                atomic_json(lib.schedule, body)
                return self.send(200, {"ok": True})
            if method == "GET" and url.path == "/api/audio":
                q = parse_qs(url.query)
                return self.send_audio(lib.target(q["category"][0], q["name"][0]))
            if method in ("POST", "DELETE") and url.path == "/api/audio":
                q = parse_qs(url.query)
                cat, name = q["category"][0], q["name"][0]
                if method == "POST":
                    try:
                        lib.upload(cat, name, self.rfile, self.length(MAX_UPLOAD))
                    except FileExistsError:
                        raise
                    except ValueError as e:
                        return self.send(400, {"error": str(e)})
                    except subprocess.TimeoutExpired:
                        return self.send(400, {"error": "Validasi MP3 melebihi batas waktu. Coba hentikan proses uji audio dan unggah kembali."})
                    except subprocess.CalledProcessError:
                        return self.send(400, {"error": "File tidak dapat dibaca sebagai MP3."})
                    except OSError:
                        return self.send(400, {"error": "Upload gagal: koneksi atau penyimpanan bermasalah."})
                else:
                    lib.target(cat, name).unlink()
                return self.send(200, {"ok": True})
            return self.send(404, {"error": "Endpoint tidak tersedia"})
        except FileExistsError as e:
            return self.send(409, {"error": str(e)})
        except FileNotFoundError:
            return self.send(404, {"error": "File tidak ditemukan"})
        except (ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError, OSError):
            return self.send(400, {"error": "Input, file, atau operasi tidak valid"})

    def do_GET(self):
        if urlsplit(self.path).path == "/":
            return self.send(200, (Path(__file__).parent/"dashboard.html").read_bytes(), "text/html; charset=utf-8")
        return self.handle_api("GET")
    def do_POST(self):
        return self.handle_api("POST")
    def do_DELETE(self):
        return self.handle_api("DELETE")

    def log_message(self, fmt, *args):
        # Never log query strings, tokens, or uploaded filenames.
        return

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--token-file", type=Path)
    args = parser.parse_args()
    token_file = args.token_file or Path(os.environ["CREDENTIALS_DIRECTORY"])/"dashboard-token"
    credential_dir = os.environ.get("CREDENTIALS_DIRECTORY")
    stream_config = Path(credential_dir)/"stream-config" if credential_dir else None
    if stream_config is not None and not stream_config.is_file():
        stream_config = None
    drive_settings=Path(credential_dir)/"drive-settings" if credential_dir else None
    drive_account=Path(credential_dir)/"drive-account" if credential_dir else None
    if not (drive_settings and drive_account and drive_settings.is_file() and drive_account.is_file()):
        drive_settings=drive_account=None
    with Server(("127.0.0.1", args.port), args.data_dir, token_file.read_text().strip(), stream_config, drive_settings, drive_account) as server:
        print("ON-AIR preview listening on loopback", flush=True)
        server.serve_forever()

if __name__ == "__main__":
    main()
