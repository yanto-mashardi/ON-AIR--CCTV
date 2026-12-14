#!/bin/bash
# Run from a trusted, clean repository checkout. Dry-run by default.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST=/opt/cctv-broadcast
FILES=(config/mediamtx.yml config/schedule.example.json scripts/test-av.sh scripts/test-audio-lite.sh app/audio_scheduler.py app/dashboard.py app/dashboard.html app/broadcast_control.py app/drive_cache.py scripts/test-youtube.sh scripts/test-scheduler.sh scripts/check-bima2.sh)
MODE="${1:---check}"
case "$MODE" in --check|--apply|--app-only) ;; *) echo "Usage: $0 [--check|--apply|--app-only]" >&2; exit 2;; esac
git -C "$SRC" diff --quiet HEAD -- || { echo "Checkout modified; abort"; exit 1; }
for f in "${FILES[@]}"; do
    test -f "$SRC/$f"
    if [[ -e "$DST/$f" ]]; then
        if cmp -s "$SRC/$f" "$DST/$f"; then
            echo "MATCH $f"
        else
            echo "DIFF $f"
            diff -u "$DST/$f" "$SRC/$f" || true
        fi
    else
        echo "MISSING $f"
    fi
done
if [[ "$MODE" == --check ]]; then exit 0; fi
if [[ $EUID -ne 0 ]]; then echo "Root required for runtime sync"; exit 1; fi
if [[ "$MODE" == --app-only ]]; then
    # Relay can stay active only when all non-app runtime files already match.
    for f in "${FILES[@]}"; do
        [[ "$f" == app/* ]] || cmp -s "$SRC/$f" "$DST/$f" || { echo "Non-app mismatch: $f; full sync required"; exit 1; }
    done
    FILES=(app/audio_scheduler.py app/dashboard.py app/dashboard.html app/broadcast_control.py app/drive_cache.py)
fi
for svc in cctv-broadcast-test broadcast-av-test broadcast-audio-test broadcast-audio-lite broadcast-relay-test broadcast-scheduler-test broadcast-web broadcast-audio broadcast-stream broadcast-youtube-test broadcast-relay; do
    if [[ "$MODE" == --app-only && "$svc" == broadcast-relay ]]; then continue; fi
    if systemctl is-active --quiet "$svc"; then echo "Active broadcast service: $svc; abort"; exit 1; fi
done
if [[ "$MODE" != --app-only ]] && ss -H -ltn 'sport = :1936' | grep -q .; then echo "Port 1936 active; abort"; exit 1; fi
BACKUP="$DST/backups/sync-$(date -u +%Y%m%dT%H%M%SZ)-$$"
install -d -m 700 "$BACKUP"
for f in "${FILES[@]}"; do
    if [[ -e "$DST/$f" ]]; then
        install -d "$BACKUP/$(dirname "$f")"
        cp -a "$DST/$f" "$BACKUP/$f"
    fi
done
for f in "${FILES[@]}"; do
    install -d "$DST/$(dirname "$f")"
    mode=755
    [[ "$f" != config/* ]] || mode=644
    [[ "$f" != scripts/test-av.sh ]] || mode=700
    install -m "$mode" "$SRC/$f" "$DST/$f"
    cmp "$SRC/$f" "$DST/$f"
done
git -C "$SRC" rev-parse HEAD > "$DST/.deployed-commit"
echo "Backup: $BACKUP"
echo "Synced commit: $(cat "$DST/.deployed-commit")"
