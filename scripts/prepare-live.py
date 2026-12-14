#!/usr/bin/env python3
"""Create dedicated, root-only live config without touching existing services."""
import getpass
import json
import os
import re
import secrets
from pathlib import Path

def relay_config(password):
    return {
        "logLevel":"warn", "authMethod":"internal",
        "authInternalUsers":[
            {"user":"camera","pass":password,"ips":[],"permissions":[
                {"action":"publish","path":"broadcast-test"}]},
            {"user":"any","ips":["127.0.0.1","::1"],"permissions":[
                {"action":"read","path":"broadcast-test"}]}
        ],
        "rtsp":False,"rtmp":True,"rtmpAddress":"0.0.0.0:1936",
        "hls":False,"webrtc":False,"srt":False,"api":False,
        "metrics":False,"pprof":False,
        "paths":{"broadcast-test":{"source":"publisher","overridePublisher":False}}
    }

def stream_config(key):
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}",key):
        raise ValueError("Invalid YouTube stream key format")
    return {"input":"rtmp://127.0.0.1:1936/broadcast-test",
            "output":"rtmps://a.rtmps.youtube.com:443/live2/"+key}

def write_new(path, data):
    with path.open("x") as f:
        json.dump(data,f,indent=2)
        f.write("\n")

def main():
    if os.geteuid()!=0:
        raise SystemExit("Run as root")
    os.umask(0o077)
    root=Path("/opt/cctv-broadcast/secrets")
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    relay=root/"relay-config.json"
    stream=root/"stream-config.json"
    if relay.exists() or stream.exists():
        raise SystemExit("Existing live config found. Review locally; no overwrite.")
    key=getpass.getpass("YouTube stream key (hidden): ").strip()
    cfg=stream_config(key)
    password=secrets.token_hex(24)
    write_new(relay,relay_config(password))
    write_new(stream,cfg)
    print("CCTV Stream Key (keep private): broadcast-test?user=camera&pass="+password)
    print("Created local credentials; no services started.")
if __name__=="__main__":
    main()
