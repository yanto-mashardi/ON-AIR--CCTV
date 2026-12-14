#!/bin/bash
set -euo pipefail
for svc in bima2-next bima2-ais bima2-snapshot-yolo cctv-drive cctv-relay mariadb nginx; do
    echo "=== $svc ==="
    systemctl show "$svc" -p ActiveState -p MainPID -p ActiveEnterTimestamp
done
