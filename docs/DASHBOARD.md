# Dashboard audio — preview terisolasi

Fitur: daftar audio empat kategori, upload MP3, hapus dengan konfirmasi, jadwal WIB harian, volume awal, validasi coverage 24 jam, dan indikator program berdasarkan jadwal (bukan telemetri siaran). JSON atomik; tidak perlu SQLite. Token minimal 32 karakter; API memerlukan header token, tidak ada CORS, bind loopback saja. Batas file 64 MiB, kuota 3 GiB dan cadangan disk 1 GiB. ffprobe memeriksa format/durasi, bukan decoding penuh. Nama file Latin sederhana. Tidak ada kontrol systemd, RTMP, YouTube, OBS, live volume atau reload jadwal. Jadwal dibaca scheduler saat startup; library dan jadwal preview belum dihubungkan ke stream. HTTP server serial, hanya untuk satu operator tepercaya lewat SSH tunnel; jangan expose ke internet. Tidak mengubah Nginx, firewall, service atau data BIMA2.

## Preview VPS (setelah CI main sukses dan sync runtime)
```bash
ss -H -ltn 'sport = :8767'
# Hentikan jika port terpakai. Buat token jika belum ada:
install -d -m 700 /opt/cctv-broadcast/secrets
if [ ! -s /opt/cctv-broadcast/secrets/dashboard-token ]; then
  (umask 077; python3 -c 'import secrets; print(secrets.token_hex(32))' > /opt/cctv-broadcast/secrets/dashboard-token)
fi
systemd-run --unit=broadcast-web --property=DynamicUser=yes \
  --property=StateDirectory=on-air-cctv-preview \
  --property=LoadCredential=dashboard-token:/opt/cctv-broadcast/secrets/dashboard-token \
  --property=CPUQuota=15% --property=MemoryMax=128M \
  --property=MemorySwapMax=0 --property=Nice=15 \
  --property=RuntimeMaxSec=3600 \
  /usr/bin/python3 /opt/cctv-broadcast/app/dashboard.py --data-dir /var/lib/on-air-cctv-preview
systemctl status broadcast-web --no-pager
cat /opt/cctv-broadcast/secrets/dashboard-token
```
Token jangan dikirim ke chat/GitHub. Gunakan CMD Windows terpisah:
```
ssh -N -o ExitOnForwardFailure=yes -L 8767:127.0.0.1:8767 root@IP_VPS
```
Buka http://127.0.0.1:8767 dan masukkan token. Preview berhenti setelah 1 jam atau dengan systemctl stop broadcast-web. StateDirectory dipertahankan, terpisah dari audio lama. Untuk uji integrasi nanti scheduler dapat membaca --audio-dir /var/lib/on-air-cctv-preview/audio --config /var/lib/on-air-cctv-preview/schedule.json dengan hak akses service yang sesuai. Jangan mulai stream saat ini.

Uji fungsi: token salah ditolak, upload file kecil MP3, simpan jadwal, refresh, hapus file uji, pastikan PID BIMA2 sama dan dashboard Dishub normal. Batas resource hanya target pengujian. CI menguji API/validasi/upload/delete dengan file simulasi, bukan interaksi browser dan bukan VPS.

## Update kontrol dan domain
Lihat [DOMAIN.md](DOMAIN.md) untuk unit permanen, HTTPS dan kontrol proses. Preview tanpa credential stream menjalankan uji audio; belum mengirim ke YouTube. Panduan transient di atas adalah baseline lama.

## Upload feedback and MP3 preview
Upload shows browser transfer percentage, then indeterminate validation state, then success only after server confirms storage or a local error. Preview fetches authenticated MP3 bytes from the library, plays in browser with native controls, and does not represent live broadcast. Server streams bounded 64 KiB chunks; browser temporarily holds the file (max 64 MiB). No additional runtime packages. File listing refresh preserves unsaved schedule fields. Single operator/serial server remains a constraint; control polling paused during transfers. Test upload and playback manually after CI and VPS sync. If upload fails while audio-test running, stop audio test and retry after reviewing the error. ffprobe validation timeout 20 seconds. No claim that original upload failed for a specific reason until response is known.

## Finish Current Track
Automatic category changes wait for current healthy MP3 EOF; next category is based on current WIB. Display remains schedule-based, not actual track telemetry. Manual Stop/Reset interrupts. Google Drive adapter is available with separate credentials; local files remain fallback. Upload form is hidden when Drive is configured.
