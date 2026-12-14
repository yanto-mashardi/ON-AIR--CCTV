"""Read-only Drive adapter with bounded disk cache; all network I/O in one worker."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

CATS = ("murottal", "almatsurat-pagi", "ceramah", "almatsurat-sore")
MIB = 1024**2
MAX_FILE = 128*MIB
QUOTA = 512*MIB
AUDIO_SUFFIXES = frozenset(('.mp3', '.aac', '.m4a'))

def audio_suffix(name):
    suffix = Path(name).suffix.lower()
    return suffix if suffix in AUDIO_SUFFIXES else None

class Rclone:
    def __init__(self, settings, account):
        root = json.loads(Path(settings).read_text())["root_folder_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", root):
            raise ValueError("Invalid Drive folder ID")
        self.args = ["rclone", "--config", "/dev/null", "--drive-scope", "drive.readonly",
                     "--drive-root-folder-id", root, "--drive-service-account-file", str(account),
                     "--drive-skip-shortcuts",
                     "--retries", "1", "--low-level-retries", "2", "--contimeout", "10s",
                     "--timeout", "20s", "--bwlimit", "512k"]
    def list(self, cat):
        raw = subprocess.check_output(self.args+["lsjson", ":drive:"+cat, "--files-only",
                    "--max-depth", "1"], timeout=45, stderr=subprocess.DEVNULL)
        rows = json.loads(raw)
        names = {}
        for row in rows:
            name = row.get("Name", "")
            names[name] = names.get(name, 0)+1
        return sorted([r for r in rows if names.get(r.get("Name")) == 1
                       and isinstance(r.get("Size"), int) and 0 < r["Size"] <= MAX_FILE
                       and audio_suffix(r.get("Name","")) is not None
                       and "/" not in r["Name"] and "\\" not in r["Name"]
                       and "\x00" not in r["Name"] and not r.get("IsDir")],
                      key=lambda r: (r["Name"].casefold(),r["Name"]))
    def download(self, cat, row, target):
        # Bound bytes even if the remote file changes during transfer.
        with target.open("wb") as f:
            subprocess.run(self.args+["cat", ":drive:"+cat+"/"+row["Name"],
                           "--count", str(row["Size"]+1)], stdout=f,
                           stderr=subprocess.DEVNULL, timeout=330, check=True)
        if target.stat().st_size != row["Size"]:
            raise ValueError("Remote size changed")
        # Decode a short sample; do not reject audio solely for missing duration metadata.
        decoded = subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(target),
                        "-map","0:a:0","-t","0.5","-ar","44100","-ac","2","-f","s16le","pipe:1"],
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True)
        if not decoded.stdout:
            raise ValueError("No decoded audio samples")

class DriveCache:
    def __init__(self, provider, directory, status_path, quota=QUOTA):
        self.provider = provider
        self.directory = Path(directory)
        self.directory.mkdir(parents=True,exist_ok=True)
        self.status_path = Path(status_path)
        self.quota = quota
        self.lock = threading.RLock()
        self.event = threading.Event()
        self.closed = False
        self.catalog = {}
        self.refreshed = {}
        self.positions = {}
        self.requests = {}
        self.retry = {}
        self.bad_until = {}
        self.active = None
        self.current_name = None
        self.current_category = None
        self.message = "Menunggu Google Drive"
        self.transfer = None
        self.last_transfer = None
        self.scan_retry = {}
        # Only owned cache .part files are cleaned; never touch local library.
        for p in self.directory.glob("*.part"):
            p.unlink(missing_ok=True)
        self.thread = threading.Thread(target=self.run,daemon=True)
        self.thread.start()

    def path(self, cat, row):
        key=json.dumps([cat,row.get("ID"),row["Name"],row["Size"],row.get("ModTime")],
                       ensure_ascii=False)
        suffix = audio_suffix(row["Name"])
        if not suffix:
            raise ValueError("Unsupported audio extension")
        return self.directory/(hashlib.sha256(key.encode()).hexdigest()+suffix)

    def cached_files(self):
        return [p for p in self.directory.iterdir() if p.is_file() and not p.is_symlink()
                and audio_suffix(p.name)]

    def publish(self):
        data={"message":self.message,"track":self.current_name,
              "cached_bytes":sum(p.stat().st_size for p in self.cached_files()),
              "quota":self.quota,
              "counts":{c:len(self.catalog.get(c,[])) for c in CATS},
              "catalog":{c:[{"name":r["Name"],"size":r["Size"],"cached":self.path(c,r).is_file()}
                             for r in rows[:200]] for c,rows in self.catalog.items()},
              "transfer":self.transfer,"last_transfer":self.last_transfer}
        tmp=self.status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp,self.status_path)

    def request(self, cat, priority=False):
        if cat not in CATS:
            return
        with self.lock:
            rows=self.catalog.get(cat,[])
            if time.monotonic()-self.refreshed.get(cat,-10000)<120:
                if not rows:
                    return
                row=rows[self.positions.get(cat,0)%len(rows)]
                path=self.path(cat,row)
                if path.is_file() and self.bad_until.get(path,0)<=time.monotonic():
                    return
            self.requests[cat] = bool(priority or self.requests.get(cat))
        self.event.set()

    def choose(self, cat, failed):
        with self.lock:
            rows=self.catalog.get(cat,[])
            if not rows:
                self.request(cat,True)
                return None
            n=len(rows)
            index=self.positions.get(cat,0)
            for step in range(n):
                i=(index+step)%n
                row=rows[i]
                path=self.path(cat,row)
                if failed.get(path,0)>time.monotonic():
                    self.bad_until[path]=max(self.bad_until.get(path,0),failed[path])
                if self.bad_until.get(path,0)>time.monotonic():
                    continue
                if path.is_file():
                    self.positions[cat]=(i+1)%n
                    self.active=path
                    self.current_name=row["Name"]
                    self.current_category=cat
                    os.utime(path,None)
                    self.request(cat,True)
                    return path
                # Preserve sequential order; wait asynchronously for the next track.
                self.positions[cat]=i
                self.request(cat,True)
                break
            return None

    def release(self):
        with self.lock:
            self.active=None
            self.current_name=None
            self.current_category=None

    def reserve(self, size, protect):
        if size>self.quota:
            raise ValueError("File exceeds cache")
        files=sorted(self.cached_files(),key=lambda p:p.stat().st_mtime)
        used=sum(p.stat().st_size for p in files)
        for p in files:
            if used+size<=self.quota and shutil.disk_usage(self.directory).free>=size+1024**3:
                break
            if p!=self.active and p!=protect:
                old=p.stat().st_size
                p.unlink()
                used-=old
        if used+size>self.quota or shutil.disk_usage(self.directory).free<size+1024**3:
            raise ValueError("Cache full")

    def prepare(self,cat):
        now=time.monotonic()
        if now-self.refreshed.get(cat,-10000)>120:
            rows=self.provider.list(cat)
            with self.lock:
                self.catalog[cat]=rows
                self.refreshed[cat]=time.monotonic()
        with self.lock:
            rows=self.catalog.get(cat,[])
            if not rows:
                self.message="Folder kosong"
                return
            index=self.positions.get(cat,0)%len(rows)
            for step in range(len(rows)):
                i=(index+step)%len(rows)
                row=rows[i]
                path=self.path(cat,row)
                if self.bad_until.get(path,0)<=time.monotonic():
                    self.positions[cat]=i
                    break
            else:
                self.message="Semua file sedang dalam cooldown"
                return
            if path.is_file():
                self.message="Audio cache siap"
                return
            self.reserve(row["Size"],path)
            tmp=path.with_suffix(".part")
            self.transfer={"name":row["Name"],"category":cat,"size":row["Size"],"part":tmp.name}
            self.message="Mengunduh audio dari Drive"
            self.publish()
        try:
            self.provider.download(cat,row,tmp)
            with self.lock:
                os.replace(tmp,path)
                self.message="Audio cache siap"
                self.last_transfer={"name":row["Name"],"size":row["Size"],"ok":True}
        except (OSError,ValueError,subprocess.SubprocessError):
            with self.lock:
                self.last_transfer={"name":row["Name"],"size":row["Size"],"ok":False}
                self.bad_until[path]=time.monotonic()+120
                if self.positions.get(cat,0)%len(rows)==i:
                    self.positions[cat]=(i+1)%len(rows)
            raise
        finally:
            tmp.unlink(missing_ok=True)
            with self.lock:
                self.transfer=None

    def scan(self,cat):
        try:
            rows=self.provider.list(cat)
            with self.lock:
                self.catalog[cat]=rows
                self.refreshed[cat]=time.monotonic()
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):
            self.scan_retry[cat]=time.monotonic()+60

    def run(self):
        last_publish=0.0
        while not self.closed:
            self.event.wait(0.5)
            self.event.clear()
            with self.lock:
                choices=[c for c in self.requests if self.retry.get(c,0)<=time.monotonic()]
                cat=max(choices,key=lambda c:self.requests[c]) if choices else None
                if cat:
                    self.requests.pop(cat,None)
            if cat:
                try:
                    self.prepare(cat)
                except (OSError,ValueError,KeyError,subprocess.SubprocessError):
                    with self.lock:
                        self.retry[cat]=time.monotonic()+30
                        self.message="Drive gagal; coba kembali otomatis"
            else:
                scan=next((c for c in CATS if time.monotonic()-self.refreshed.get(c,-10000)>120
                           and self.scan_retry.get(c,0)<=time.monotonic()),None)
                if scan:
                    self.scan(scan)
            if cat or time.monotonic()-last_publish>=2:
                try:
                    with self.lock:
                        self.publish()
                    last_publish=time.monotonic()
                except OSError:
                    pass

    def close(self):
        self.closed=True
        self.event.set()
