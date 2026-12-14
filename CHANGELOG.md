# Changelog

## 2026-12-14 — Baseline eksperimen
- Rekonstruksi konfigurasi dan skrip dari percakapan untuk version control.
- MediaMTX terisolasi dan FFmpeg AV test lulus.
- Liquidsoap timeout dan dipensiunkan; konfigurasi lama disimpan sebagai arsip saja.
- FFmpeg Audio Lite lulus; scheduler Python disiapkan untuk pengujian.
- Tambah pemeriksaan BIMA2 dan sinkronisasi runtime dengan backup.
- Tidak ada deployment otomatis; dashboard dan OBS belum dikerjakan.

## 2026-12-14 — Scheduler validation
- Jadwal JSON opsional, validasi coverage WIB, volume, timeout decoder, cooldown file rusak dan fallback.
- Unit test dan integrasi FFmpeg dengan pemeriksaan frekuensi serta durasi.
- Tambah GitHub Actions CI tanpa akses VPS dan tanpa deployment otomatis.
