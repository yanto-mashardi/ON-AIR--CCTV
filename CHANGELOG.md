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

## 2026-12-14 — Dashboard preview
- Catat scheduler VPS lulus dan sinkronisasi commit 7d79977.
- Tambah dashboard loopback, token, jadwal JSON, upload/delete MP3, kuota dan uji API.
- Preview memakai StateDirectory tersendiri; tidak mengendalikan siaran atau layanan BIMA2.

## 2026-12-14 — Rumahku domain and controls
- Add actual owned process Start/Stop/Reset, audio-test mode and gated YouTube config.
- Add independent persistent dashboard unit, Nginx HTTP/HTTPS templates and domain runbook.
- No changes to live CCTV, BIMA2, DNS or VPS from GitHub.

## 2026-12-14 — Root URL query fix
- Serve dashboard HTML for root path even when tracking query parameters are present. API authentication unchanged; add regression tests.

## 2026-12-14 — Upload feedback and MP3 preview
- Add upload transfer progress, server validation status, inline result/errors, duplicate-click protection and library-only refresh.
- Add authenticated MP3 preview with browser audio controls; no live audio claim.
- Add byte-for-byte retrieval/authentication tests and JavaScript syntax CI check.

## 2026-12-14 — Finish Current Track
- Wait for active MP3 EOF before automatic schedule switch; skip expired slots; preserve manual stop/reset.
- Update demo fixtures and signal/overrun tests.
- Document proposed read-only Google Drive cache; no Drive connection or VPS package changes.

## 2026-12-14 — Drive read-only integration and YouTube synthetic test
- Add bounded asynchronous Drive cache and credential-gated dashboard source, preserve local fallback.
- Add mock cache test and isolated 90-second YouTube RTMPS test script.
- Drive authentication, VPS resource load and actual stream remain unverified.

- Add authenticated independent RTMP receiver and local live credential generator; direct CCTV cutover runbook. No actual VPS or camera change from GitHub.

## 2026-12-14 — Video frame watchdog
- Recover after camera EOF or stale video frame even if audio and FFmpeg process remain alive; retry with capped backoff and manual Stop cancellation.
- Dashboard exposes local frame flow, retry and sanitized error category, no stream key.
- Keep CPU/RAM limits; actual live reconnect needs verification.

## 2026-12-14 — Drive AAC/M4A support
- Accept MP3, AAC, M4A with source extension preserved, all counted against cache quota; require nonempty decoded sample.
- Test remote listing, transfer and real decoding for each format; original Drive files unchanged.

## 2026-12-14 — Drive transfer and local media telemetry
- Actual partial-byte progress, validation status, Drive catalog, local PCM track/elapsed/peak and encoder FPS/bitrate.
- Keep scheduler and background download alive during encoder-only reconnect; manual stop still terminates all owned children.

## 2026-12-14 — FFmpeg 6.1 streamcopy watchdog fix
- Use per-video-packet mux statistics and output bytes rather than missing frame metric; keep stall recovery and audio cache across reconnect. No FFmpeg upgrade or transcoding.
