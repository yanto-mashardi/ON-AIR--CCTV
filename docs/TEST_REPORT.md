# Catatan pengujian VPS — 14 Desember 2026

Sumber: keluaran terminal yang disampaikan operator; tidak ada akses SSH langsung dari asisten.

| Tahap | Hasil | Bukti |
|---|---|---|
| Audit | Lulus | 1 vCPU, RAM 1.9 GiB, disk 13 GB tersedia |
| MediaMTX terisolasi | Lulus | v1.15.0, port 1936 loopback, RAM 3.4 MB idle, layanan produksi aktif |
| AV lokal | Lulus | H264/AAC, 15.023 s, 879785 byte; CPU 2.270/24.980 s = 9.1%; RAM peak 51.4 MB; swap 0 |
| Liquidsoap | Gagal | v2.2.4; timeout pada validasi 90 s; CPU 18.088 s, RAM 200 MB, swap 213.2 MB |
| FFmpeg Audio Lite | Lulus | AAC 44100 Hz stereo, 20 s, 324650 byte, decode berhasil, CPU 3.740/27.551 s = 13.6%, swap 0 |
| Scheduler | Lulus VPS | 25.000 s AAC 44100 Hz stereo, 405676 byte, 5 program, CPU 5.346/34.588 s = 15.46%, swap 0 |
| CCTV asli / YouTube / OBS | Belum diuji | Tidak dialihkan |

RAM peak Audio Lite dilaporkan 1.4 MB; angka tidak dianggap representatif sebelum verifikasi ulang. Pesan broken pipe pada pengujian AV muncul ketika proses uji ditutup setelah output valid. PID dan timestamp tujuh service BIMA2/pendukung tidak berubah saat instalasi dan tes Liquidsoap; pemeriksaan setelah Audio Lite belum dilaporkan.

Tes simulasi bukan jaminan beban produksi 24 jam. Uji fungsional BIMA2, latency, network, audio continuity, autentikasi dan rollback diperlukan sebelum migrasi.

## Stage scheduler development
CI checks tersedia pada tab Actions; hasil tidak dianggap lulus sebelum run pada SHA yang diperiksa selesai sukses. Uji VPS scheduler lulus pada commit 7d79977594fdf63600610e9da49665fe86bebbc6; seluruh file runtime MATCH, diff PID/status/timestamp BIMA2 kosong, RAM tersedia 1.3 GiB. RAM peak 1.4 MB tidak dianggap representatif. CI main run 49233932221 sukses. Jangan menyamakan CI runner dengan batas sumber daya produksi.

## Dashboard stage
API tests ditambahkan, hasil CI harus diverifikasi pada head aktual. Preview VPS belum diuji. Status uninstall Liquidsoap belum dilaporkan.

## Stage Rumahku
Dashboard preview VPS dilaporkan active: 11.7 MiB RAM, 226 ms CPU saat idle awal, port loopback. Uji browser belum dilaporkan; SSH tunnel dijalankan dari VPS dan konflik port. CI main dashboard sebelumnya 49234960514 sukses. Kontrol dan domain baru perlu CI serta pengujian VPS/HTTPS.

## Browser access report
SSH tunnel reached dashboard HTTP backend; root with utm_source query returned 401 because handler compared raw URL. Workaround: open plain root. Regression fix checks parsed path; CI and VPS update must be verified separately.

## Upload feedback report
Browser dashboard authentication and audio-test running status observed. Screenshot shows library empty with 0.0 MiB and selected file; no upload success confirmed. Added local status/progress and authenticated byte-for-byte preview regression tests; actual browser progress/playback and VPS load still need operator verification.

## Finish Current Track stage
New tests inspect decoded frequencies on both sides of schedule changes, and verify a long MP3 skips a fully expired program. CI result must be verified for current SHA; VPS deployment and on-air timing remain untested.

## Drive integration stage
Folder structure created and verified in Drive. Upload duration error observed; exact MP3 not inspected. CI mock cache and existing tests only; real credential setup and YouTube test pending.

## Live disconnect and recovery stage
Operator logs show multiple publisher unexpected EOFs and reader termination. At snapshot FFmpeg still alive with YouTube TCP established, no local reader socket, RAM headroom and no observed OOM. Add frame watchdog and bounded retry (unit tests with simulated monotonic time, actual preview lifecycle). Actual reconnect on live camera requires VPS verification; camera network root cause unknown.

## Audio format support
Drive folder listing showed AAC files. Add MP3/AAC/M4A listing, cache quota and actual FFmpeg decoding tests with generated audio; user files and VPS authentication still require verification. No user filenames or credentials committed.

## False watchdog restarts
VPS observed 254 retries, local reader closed at ~40-second intervals, progress bitrate 2140.7 kbit/s speed 1.01x and zero frame. Identified FFmpeg 6.1 streamcopy progress defect. Regression uses real streamcopy with AAC and per-packet stats, plus no-frame mock. Live VPS validation required.

First CI: 22/23 passed; real streamcopy mux statistics test failed (counter absent). Replace with output byte/media time heartbeat and ffprobe verification of actual test video. No deployment until CI success.
