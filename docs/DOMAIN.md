# Rumahku — domain and stream controls

Domain: rumahku.gudang-apps.my.id. A record to VPS public IPv4; no conflicting AAAA record unless IPv6 configured. Never expose port 8767 publicly. HTTPS Nginx reverse proxy isolated server blocks, with HTTP Basic Auth (admin password) plus existing dashboard token. Existing Nginx files must not be modified. Verify DNS, existing virtual host, includes, Certbot availability and BIMA2 baseline before any Nginx change. If existing vhost matches this domain, stop and review instead of adding a duplicate.

## Preflight (read-only)
```bash
getent ahosts rumahku.gudang-apps.my.id
nginx -t
nginx -T 2>/dev/null | grep -nE 'server_name.*rumahku|include.*sites-enabled|include.*conf.d'
command -v certbot
command -v openssl
ss -ltn | grep -E ':(80|443|8767)\b'
```

## Dashboard service (after CI main succeeds)
Stop only broadcast-web transient service, sync runtime from verified main, preserve StateDirectory and token. Install new unit after confirming no existing persistent broadcast-web unit needs preservation. No changes to BIMA2. 
```bash
systemctl stop broadcast-web
cd /opt/on-air-cctv-src
git pull --ff-only origin main
bash scripts/sync-runtime.sh --check
bash scripts/sync-runtime.sh --apply
test -s /opt/cctv-broadcast/secrets/dashboard-token
test ! -e /etc/systemd/system/broadcast-web.service
install -m 644 deploy/broadcast-web.service /etc/systemd/system/broadcast-web.service
systemctl daemon-reload
systemctl enable --now broadcast-web
systemctl status broadcast-web --no-pager
```
Run each command only if previous succeeded. If existing unit is present, compare and review instead of overwrite. Dashboard stays up after reboot, stream stays stopped until explicit Start. CPU cap combined 25%, memory 256 MiB, no swap; production test necessary.

## Domain deployment (only after preflight)
If sites-enabled is included and no vhost exists, prepare /var/www/on-air-cctv-acme and copy deploy/nginx/rumahku.http.conf to a NEW /etc/nginx/sites-available/on-air-rumahku.conf; link to sites-enabled. Check nginx -t before graceful reload; rollback newly added symlink if syntax check fails. Never restart Nginx. Request certificate with certbot certonly --webroot -w /var/www/on-air-cctv-acme -d rumahku.gudang-apps.my.id --cert-name rumahku.gudang-apps.my.id (existing certbot only; do not install blindly). Create /etc/nginx/on-air-cctv.htpasswd with admin and a strong password hashed via openssl passwd -6 (interactive); root:www-data mode 0640. Replace only the new vhost with deploy/nginx/rumahku.https.conf after certificate exists. Backup HTTP config first. nginx -t && systemctl reload nginx; revert new vhost if validation or functional checks fail. Verify HTTPS, basic auth, token auth and actual BIMA2/AIS dashboard. Nginx graceful reload may change worker PIDs but should preserve master PID; functional check required. Certificate renewal must be tested and reload hook reviewed without touching other certs. If Certbot absent, DNS mismatch, config include differs or conflicting vhost exists, halt and resolve separately.

## Controls
Start launches real scheduler and encoder. Without optional root-provisioned stream-config credential, output is discarded (audio test, no YouTube connection). Stop terminates only owned child process groups. Reset stops and starts using saved schedule. Reset can interrupt audio/YouTube and never resets database or MP3. Running means child processes alive, not proof YouTube receives video. No auto-reconnect; errors shown when child exits, service remains available. Upload/schedule changes are picked up by file selection or on reset; no live volume. No start on boot. Controller never invokes systemctl or shell.

Actual YouTube mode is gated until independent relay, authenticated CCTV ingest and test stream are configured. No production stream migration in this stage. Root-only JSON credential later: input must be rtmp://127.0.0.1:1936/broadcast-test; output RTMPS YouTube a/b.rtmps.youtube.com on 443 with live2 stream key. Use systemd LoadCredential in a separate drop-in and restart only broadcast-web. Secret never in Git, UI or logs; FFmpeg target may be visible to local process inspection, so restrict trusted VPS access. Do not provision until camera migration and unlisted YouTube test approved.

CI exercises process lifecycle in audio-test mode and destination restrictions, not public domain, TLS, or YouTube. 

## Direct live cutover
Operator approved direct camera migration. See [LIVE_CCTV.md](LIVE_CCTV.md). Domain/HTTPS not required for RTMP or YouTube.
