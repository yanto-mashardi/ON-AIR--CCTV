# ON-AIR CCTV

Sistem siaran CCTV 24 jam dengan audio otomatis (Al-Ma'tsurat, ceramah, murottal), dan opsi OBS lokal pada tahap berikutnya.

## Status 14 Desember 2026
Baseline eksperimen; belum siap produksi. MediaMTX terisolasi, penggabungan H.264/AAC dan FFmpeg Audio Lite telah diuji di VPS. Python Scheduler dilengkapi validasi jadwal, fallback, cooldown file rusak, dan CI; uji VPS lulus 25 detik. Liquidsoap gagal memenuhi batas sumber daya dan ditinggalkan. CCTV masih RTMP langsung ke YouTube; OBS ditunda.

## Arsitektur
CCTV → MediaMTX Broadcast → FFmpeg (video copy + audio AAC) → YouTube. Python Scheduler memasok PCM dari MP3. Dashboard web preview tersedia melalui SSH tunnel; integrasi stream dan OBS belum diimplementasikan.

## Pengelolaan
GitHub adalah sumber kode; runtime di /opt/cctv-broadcast. Jangan mengubah BIMA2 Dishub, konfigurasi relay produksi, Nginx, database, firewall atau zona waktu sistem pada tahap pengujian. Port uji 1936 hanya loopback. Jangan commit audio, stream key, log asli, IP privat, binary, atau kredensial.

- [Prosedur sinkronisasi VPS](docs/DEPLOYMENT.md)
- [Arsitektur dan batasan](docs/ARCHITECTURE.md)
- [Hasil pengujian](docs/TEST_REPORT.md)
- [Catatan perubahan](CHANGELOG.md)

[Rancangan scheduler](docs/SCHEDULER.md). Validasi sintaks: bash -n untuk setiap file scripts/*.sh dan python3 -m py_compile app/audio_scheduler.py. Tes runtime menggunakan systemd-run sesuai dokumentasi. Tidak ada auto-deploy.

- [Dashboard preview](docs/DASHBOARD.md)

- [Domain Rumahku dan kontrol Start/Stop/Reset](docs/DOMAIN.md)

- [Google Drive audio source](docs/DRIVE_AUDIO.md)

- [Direct CCTV live cutover](docs/LIVE_CCTV.md)

## Multi-source input (development)

Independent relay only: CCTV keeps `broadcast-test`; mobile publishers use `live/mobile-01`, `live/mobile-02`, OBS `live/obs-01`. Each gets its own restricted credentials. Stop output YouTube via the dashboard before changing source/audio; the publisher itself remains connected. Choose scheduled audio (existing scheduler and Drive) or source audio (requires an audio track, transcoded to AAC). Preview is a single JPEG on request; relay status checks a loopback-only MediaMTX API. Unknown status means the API could not be read, not proof of offline.

### VPS migration (maintenance window, only after approval and CI)
1. Stop YouTube output in dashboard. Confirm port 9998 is free: `ss -ltnp | grep ':9998 '`. Verify the deployed MediaMTX supports v3 paths list and apiAddress. Do not change BIMA2 or the existing CCTV credentials.
2. From approved checkout run `sudo python3 scripts/enable-multisource.py` (dry run), then `sudo python3 scripts/enable-multisource.py --apply` (private backup path printed). Review privately. Restart only `broadcast-relay`: brief source interruption expected. Check service status and logs; restore backup and restart relay if validation fails.
3. Deploy approved runtime using the existing sync-runtime procedure and restart only broadcast-web. No other service. Verify dashboard input readiness; credentials can be read privately via `sudo python3 scripts/enable-multisource.py --show-credentials`. Do not share credentials. Mobile server is `rtmp://VPS-IP:1936`; path and credentials entered separately. The RTMP connection is unencrypted; use an appropriately secured network.
4. Start Mobile with HP 1/2 path while CCTV continues its own path. In dashboard verify ready, preview, select source, select source audio or scheduler, apply, then Start output. Confirm actual reception in YouTube Studio before going public.
