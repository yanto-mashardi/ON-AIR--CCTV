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
