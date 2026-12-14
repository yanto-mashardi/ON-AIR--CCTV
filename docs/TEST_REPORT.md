# Catatan pengujian VPS — 14 Desember 2026

Sumber: keluaran terminal yang disampaikan operator; tidak ada akses SSH langsung dari asisten.

| Tahap | Hasil | Bukti |
|---|---|---|
| Audit | Lulus | 1 vCPU, RAM 1.9 GiB, disk 13 GB tersedia |
| MediaMTX terisolasi | Lulus | v1.15.0, port 1936 loopback, RAM 3.4 MB idle, layanan produksi aktif |
| AV lokal | Lulus | H264/AAC, 15.023 s, 879785 byte; CPU 2.270/24.980 s = 9.1%; RAM peak 51.4 MB; swap 0 |
| Liquidsoap | Gagal | v2.2.4; timeout pada validasi 90 s; CPU 18.088 s, RAM 200 MB, swap 213.2 MB |
| FFmpeg Audio Lite | Lulus | AAC 44100 Hz stereo, 20 s, 324650 byte, decode berhasil, CPU 3.740/27.551 s = 13.6%, swap 0 |
| Scheduler | Belum diuji | Kode demo 25 s tersedia; belum ada log eksekusi |
| CCTV asli / YouTube / OBS | Belum diuji | Tidak dialihkan |

RAM peak Audio Lite dilaporkan 1.4 MB; angka tidak dianggap representatif sebelum verifikasi ulang. Pesan broken pipe pada pengujian AV muncul ketika proses uji ditutup setelah output valid. PID dan timestamp tujuh service BIMA2/pendukung tidak berubah saat instalasi dan tes Liquidsoap; pemeriksaan setelah Audio Lite belum dilaporkan.

Tes simulasi bukan jaminan beban produksi 24 jam. Uji fungsional BIMA2, latency, network, audio continuity, autentikasi dan rollback diperlukan sebelum migrasi.

## Stage scheduler development
CI checks tersedia pada tab Actions; hasil tidak dianggap lulus sebelum run pada SHA yang diperiksa selesai sukses. Uji VPS masih pending. Jangan menyamakan CI runner dengan batas sumber daya produksi.
