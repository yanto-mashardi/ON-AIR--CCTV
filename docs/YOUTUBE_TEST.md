# YouTube isolated test

Create a NEW encoder stream in YouTube Studio Live Control Room, preferably separate test channel if current channel cannot stream concurrently. Privacy Unlisted or Private, separate stream key, auto-start OFF. Do not alter existing camera/key. Use authorized audio only for subsequent real content tests.

Store test key on VPS without echo:
```bash
install -d -m 700 /opt/cctv-broadcast/secrets
(umask 077; read -rsp 'NEW TEST key: ' key; printf '\n'; printf '%s' "$key" > /opt/cctv-broadcast/secrets/youtube-test-key)
```
Stop audio-test via dashboard first to preserve CPU. After main CI and runtime sync:
```bash
systemd-run --wait --pipe --collect --unit=broadcast-youtube-test \
 --property=DynamicUser=yes --property=RuntimeDirectory=on-air-youtube-test \
 --property=LoadCredential=youtube-test-key:/opt/cctv-broadcast/secrets/youtube-test-key \
 --property=CPUQuota=25% --property=MemoryMax=192M --property=MemorySwapMax=0 \
 --property=Nice=15 --property=RuntimeMaxSec=150 \
 /bin/bash /opt/cctv-broadcast/scripts/test-youtube.sh
```
Watch Live Control Room preview, audio meter, health. If desired start only this test event; end afterwards. Unit stops after 90 seconds of output or runtime cap. Failure can be network/key/encoder/resource related; never paste key. Local process inspection may expose destination key during test. Stop with systemctl stop broadcast-youtube-test if needed. Remove only test key file afterwards. Verify BIMA2 PID/status and functionality. Actual camera + Drive integration remains separate.
