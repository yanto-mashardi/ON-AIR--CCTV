# Runbook VPS

## Ketentuan
Jangan restart BIMA2, relay produksi, MariaDB atau Nginx. Jangan gunakan apt upgrade/autoremove atau reboot. Jangan mengubah RTMP kamera. Repo publik: dilarang menyimpan stream key atau data operasional asli. Runtime /opt/cctv-broadcast; checkout /opt/on-air-cctv-src.

## Sinkronisasi
```bash
git clone https://github.com/yanto-mashardi/ON-AIR--CCTV.git /opt/on-air-cctv-src
cd /opt/on-air-cctv-src
bash scripts/sync-runtime.sh --check
```
Jika sudah ada checkout, gunakan git status dan git pull --ff-only setelah memastikan bersih. Tinjau semua DIFF sebelum menjalankan bash scripts/sync-runtime.sh --apply sebagai root. Skrip mencadangkan file yang diganti, tidak menghapus audio/log/binary, tidak menyalakan service, dan menulis .deployed-commit. Jalankan --check lagi untuk MATCH. Backup bisa dipulihkan manual hanya untuk file yang tercatat; jangan gunakan penghapusan rekursif. File Liquidsoap lama tetap di runtime sebagai artefak uji nonaktif; arsip di repo tidak disalin.

## Uninstall Liquidsoap
```bash
bash scripts/check-bima2.sh > /opt/cctv-broadcast/logs/services-before-cleanup.txt
apt-get -s purge liquidsoap
```
Pastikan hanya liquidsoap yang akan dihapus dan tidak ada paket lain di-upgrade. Jika sesuai:
```bash
NEEDRESTART_MODE=l apt-get purge liquidsoap
bash scripts/check-bima2.sh > /opt/cctv-broadcast/logs/services-after-cleanup.txt
diff -u /opt/cctv-broadcast/logs/services-before-cleanup.txt /opt/cctv-broadcast/logs/services-after-cleanup.txt
```
Jangan gunakan autoremove otomatis; ada paket orphan sebelum instalasi Liquidsoap. Dependensi hanya boleh dipangkas setelah simulasi terpisah dan audit. Mask service lama boleh dipertahankan.

## Tes scheduler berikutnya
```bash
cd /opt/on-air-cctv-src
for f in scripts/*.sh; do bash -n "$f" || exit 1; done
python3 -m py_compile app/audio_scheduler.py
systemd-run --wait --pipe --collect \
 --unit=broadcast-scheduler-test \
 --property=DynamicUser=yes \
 --property=RuntimeDirectory=broadcast-scheduler-test \
 --property=CPUQuota=25% \
 --property=MemoryMax=192M \
 --property=MemorySwapMax=0 \
 --property=Nice=15 \
 --property=RuntimeMaxSec=90 \
 /bin/bash /opt/cctv-broadcast/scripts/test-scheduler.sh
```
Target 25 detik AAC, lima kategori program, decode berhasil, swap 0. Bandingkan status BIMA2 sebelum dan sesudah serta uji dashboard Dishub. Test tidak menggunakan YouTube/CCTV/OBS.

## Tes sebelumnya
AV: pastikan port 1936 kosong, lalu systemd-run --wait --pipe --collect --unit=broadcast-av-test --property=CPUQuota=25% --property=MemoryMax=250M --property=Nice=15 --property=RuntimeMaxSec=90 /bin/bash /opt/cctv-broadcast/scripts/test-av.sh.
Audio Lite: systemd-run --wait --pipe --collect --unit=broadcast-audio-lite --property=DynamicUser=yes --property=RuntimeDirectory=broadcast-audio-lite --property=CPUQuota=20% --property=MemoryMax=192M --property=MemorySwapMax=0 --property=Nice=15 --property=RuntimeMaxSec=75 /bin/bash /opt/cctv-broadcast/scripts/test-audio-lite.sh.

Belum ada service permanen. Setiap perubahan selanjutnya: branch pengembangan, commit, review/test, lalu sinkronisasi versi terpilih ke VPS.

## CI gate
Sebelum merge, periksa ON-AIR CI pada SHA development/PR yang tepat. Sesudah merge, periksa CI main dan jalankan git pull --ff-only origin main hanya dari checkout main yang bersih. Config contoh tidak menyimpan rahasia. Jadwal opsional via --config, dimuat saat startup. Jangan menyalakan layanan produksi broadcast dari tahap scheduler.

## Dashboard preview
Ikuti [DASHBOARD.md](DASHBOARD.md) setelah CI main sukses dan sinkronisasi runtime. Tidak ada perubahan Nginx/firewall. Stop broadcast-web sebelum sync berikutnya.

## Rumahku domain
See [DOMAIN.md](DOMAIN.md). Stop only broadcast-web before synchronizing. Confirm CI main success. Domain and Nginx changes require operator preflight; do not auto-deploy.

## Scheduler transition update
The demo uses 3-second tones crossing 5-second simulated slots to exercise delayed switching. Run the same bounded scheduler test; output remains 25 seconds. CI adds an 8-second overrun case to verify expired slots are skipped. Existing VPS evidence is for prior commit; repeat after deployment.
