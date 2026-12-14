# Arsitektur dan keputusan teknis

- VPS Ubuntu 24.04, 1 vCPU, 1.9 GiB RAM, 30 GB disk. Produksi BIMA2 diprioritaskan.
- Relay produksi memakai RTMP 1935/RTSP 8554/API 9997. Broadcast memakai instance sendiri dan port loopback 1936; tidak mengubah relay produksi.
- Salinan binary MediaMTX 1.15.0 di runtime; FFmpeg 6.1.1 tersedia. Binary tidak masuk Git.
- Python 3 + FFmpeg menggantikan Liquidsoap. PCM s16le 44.1 kHz stereo, encoder AAC 128 kbps; video stream copy jika kompatibel.
- Jadwal WIB: 05–06 pagi, 12–16 ceramah, 16–17 sore, sisanya murottal. Fallback murottal lalu hening. Jadwal default dapat diganti melalui --config JSON saat startup.
- OBS ditunda. Dashboard, pemulihan jaringan, timing 24 jam, autentikasi RTMP, YouTube unlisted, dan pengujian beban riil belum selesai.
- Jangan membuka port 1936 atau mengalihkan kamera sebelum autentikasi dan pengujian disetujui.
- Pengujian sementara diberi batas CPU/RAM, tidak menyentuh service BIMA2. Status/PID sama hanya membuktikan tidak ada restart teramati, bukan validasi fungsional menyeluruh.

- Dashboard preview menggunakan HTTPServer Python loopback 8767, token, JSON atomik, StateDirectory terpisah; tidak mengontrol layanan sistem. Lihat DASHBOARD.md.

- Automatic schedule boundary: finish current MP3, then follow current WIB category; manual Stop/Reset still interrupts. Google Drive bounded cache adapter exists; real Drive authentication and VPS tests remain pending.
