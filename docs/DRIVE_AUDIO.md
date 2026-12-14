# Google Drive audio source — initial integration

Four folders: almatsurat-pagi, almatsurat-sore, ceramah, murottal. Private folder ID configured locally, never committed. Dedicated Google Cloud service account with Drive API enabled, share only this folder as Viewer. Do not reuse BIMA2 account. Institutional sharing/key creation may be restricted; resolve with administrator or separate OAuth flow later. Rclone scope drive.readonly and folder root. Rclone binary must be verified/installed separately; no automatic package installation.

## Preflight
command -v rclone; rclone version; apt-get -s install --no-install-recommends rclone (only if absent). Audit no upgrade/removal before install, NEEDRESTART_MODE=l. Do not modify existing rclone config. Store dedicated service account JSON at /opt/cctv-broadcast/secrets/drive-account.json mode 600; create drive-settings.json with {"root_folder_id":"YOUR_FOLDER_ID"} mode 600. Never paste keys into chat or Git. Test rclone --config /dev/null --drive-scope drive.readonly --drive-root-folder-id FOLDER_ID --drive-service-account-file /opt/cctv-broadcast/secrets/drive-account.json lsd :drive: . Verify four folders. Share the Drive folder with service account email as Viewer. No public editor needed.

## Deploy after CI main success
Stop broadcast-web, git pull --ff-only, sync-runtime --apply. Install deploy/drive-credentials.conf as /etc/systemd/system/broadcast-web.service.d/drive-credentials.conf only if not already present; daemon-reload and start broadcast-web. Click Start; dashboard displays Drive status and cache use, hides upload form when Drive credentials loaded; existing local audio preserved for fallback. Stop/Reset only broadcast children. To revert remove only this drop-in, daemon-reload and restart broadcast-web.

## Behavior and limitations
Read-only background rclone worker; category list refresh at 120 seconds when requested, bounded single download, 512 MiB cache (128 MiB per file), 1 GiB free disk reserve, hashed cache identity, local fallback then silence. Prepares next track of active category; prefetch at schedule change. Cache eviction excludes active track; uses metadata size and a bounded download then short decode, no duration requirement. Duplicate remote names within category ignored. If a download is late, audio may fall back or be silent until next track boundary. No network call on PCM main loop. No public links or credentials committed. Catalog is in memory, so after restart an unavailable Drive may require local fallback. Failed downloads/decodes receive cooldown and the next eligible item may be tried; operator correction may still be necessary. Short decode is not a full integrity check. Rclone transfer and combined 256 MiB service memory must be measured on VPS; CI fake provider does not verify actual Drive auth/network. No automatic migration of existing YouTube/CCTV.

## YouTube test
Separate test event/key (prefer separate channel if existing live active), unlisted/private, auto-start disabled. Never reuse current CCTV key. Use scripts/test-youtube.sh in temporary systemd unit with runtime directory, LoadCredential youtube-test-key, DynamicUser, CPUQuota=25%, MemoryMax=192M, MemorySwapMax=0, RuntimeMaxSec=150. Synthetic H264 360p + AAC tone, 90 seconds; verifies endpoint/preview, not Drive content or real CCTV. Test event must be ended separately. See YOUTUBE_TEST.md.

Operator prefers actual CCTV cutover; synthetic YouTube test is optional and not required. See LIVE_CCTV.md.

## Audio formats
Drive source accepts MP3, AAC and M4A (case-insensitive); originals stay unchanged. Cache retains source suffix and all three count against 512 MiB quota. Validate actual decoded samples instead of requiring duration metadata; tests use real FFmpeg generated files and a mocked remote transfer. Local upload remains MP3-only. The current Drive credentials still need provisioning on VPS; connected ChatGPT Drive access does not authorize rclone on VPS. No actual user file decoding or YouTube listening verified by CI.

App-only update: scripts/sync-runtime.sh --app-only permits independent relay to continue if all non-app runtime files match checkout. Stop dashboard first; if mismatch abort, review and use full sync during planned interruption. No production relay changes.

## Transfer and PCM telemetry
Dashboard derives live byte count from owned .part file while the worker downloads; 100% transfer is distinct from validation and ready. List up to 200 files per category (total count shown), background scans of inactive categories when no active download requested. PCM telemetry reports track, elapsed decoded seconds and sampled peak locally, not YouTube playback. During encoder-only reconnect retain scheduler and PCM pipe; decoder pauses with backpressure while Drive worker continues. Manual Stop/Reset still terminates both. Live behavior and actual reconnect continuity require VPS confirmation.
