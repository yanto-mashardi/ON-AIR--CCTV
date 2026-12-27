#!/usr/bin/env python3
"""Plan/apply a root-only, additive MediaMTX config migration. No restart."""
import argparse
import copy
import json
import os
import secrets
import tempfile
import time
from pathlib import Path

NEW = {"mobile-01": "live/mobile-01", "mobile-02": "live/mobile-02", "obs-01": "live/obs-01"}
LOOPBACK = {"127.0.0.1", "::1"}

def migrate(config, password_factory=lambda: secrets.token_hex(24)):
    cfg = copy.deepcopy(config)
    if cfg.get("authMethod") != "internal" or cfg.get("rtmpAddress") != "0.0.0.0:1936" or not cfg.get("rtmp"):
        raise ValueError("Unexpected relay configuration")
    if cfg.get("api") and cfg.get("apiAddress") != "127.0.0.1:9998":
        raise ValueError("Existing API address conflicts")
    users = cfg["authInternalUsers"]
    paths = cfg["paths"]
    if "broadcast-test" not in paths or not isinstance(users, list):
        raise ValueError("Missing legacy path/users")
    readers = [u for u in users if u.get("user") == "any" and set(u.get("ips", [])) == LOOPBACK]
    if len(readers) != 1:
        raise ValueError("Expected exactly one loopback reader")
    reader = readers[0]
    for u in users:
        # Existing permissions remain, but refuse broad publish access or non-local read/API.
        for perm in u.get("permissions", []):
            if perm["action"] == "publish" and perm.get("path") not in ["broadcast-test", *NEW.values()]:
                raise ValueError("Unexpected broad publisher permission")
            if perm["action"] in ("read", "api") and u is not reader:
                raise ValueError("Unexpected read/API permission")
    for user, path in NEW.items():
        expected = {"source": "publisher", "overridePublisher": False}
        if path in paths and paths[path] != expected:
            raise ValueError("Conflicting path: " + path)
        paths[path] = expected
        matched = [u for u in users if u.get("user") == user]
        # Reject a different publisher already authorized on this path.
        for u in users:
            if u.get("user") != user and {"action":"publish","path":path} in u.get("permissions", []):
                raise ValueError("Publisher conflict: " + path)
        permissions = [{"action":"publish","path":path}]
        if matched:
            if len(matched) != 1 or matched[0].get("permissions") != permissions or not matched[0].get("pass"):
                raise ValueError("Conflicting user: " + user)
        else:
            users.append({"user":user,"pass":password_factory(),"ips":[],"permissions":permissions})
        perm = {"action":"read","path":path}
        if perm not in reader["permissions"]:
            reader["permissions"].append(perm)
    if {"action":"api"} not in reader["permissions"]:
        reader["permissions"].append({"action":"api"})
    cfg["api"] = True
    cfg["apiAddress"] = "127.0.0.1:9998"
    return cfg

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Write config and private backup; does not restart")
    parser.add_argument("--show-credentials", action="store_true", help="Print new publisher credentials on your private terminal")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Run as root")
    os.umask(0o077)
    target = Path("/opt/cctv-broadcast/secrets/relay-config.json")
    if target.is_symlink() or target.stat().st_mode & 0o077:
        parser.error("Relay config must be a private regular file")
    config = json.loads(target.read_text())
    updated = migrate(config)
    if args.show_credentials:
        if config != updated:
            parser.error("Apply migration first")
        for u in config["authInternalUsers"]:
            if u["user"] in NEW:
                print("Path:", NEW[u["user"]], "Username:", u["user"], "Password:", u["pass"])
        return
    if not args.apply:
        print("Dry-run OK. CCTV broadcast-test preserved; new inputs:", ", ".join(NEW.values()), "; API loopback only.")
        return
    if updated == config:
        print("Already configured; no changes.")
        return
    backup = target.with_name(target.name + ".bak-" + str(time.time_ns()))
    with backup.open("x") as f:
        json.dump(config, f, indent=2)
    with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(updated, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    print("Config saved. Backup:", backup, "; no service restarted.")

if __name__ == "__main__":
    main()
