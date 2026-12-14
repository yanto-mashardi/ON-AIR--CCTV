# Stage scheduler — development

Python standard library + FFmpeg, no additional runtime packages. The scheduler outputs stereo s16le PCM at 44.1 kHz in 100 ms chunks; downstream FFmpeg must consume in real time (e.g. -re). Config optional via --config; default covers WIB 24 hours. Volume 0–1 applies at decoder start. Config loaded at startup only; dashboard and live updates deferred. Schedule changes currently interrupt the playing track; review policy for religious recitation before production.

Fallback: category → murottal → silence. Bad or stalled decoder is stopped; file cooldown 30 s; bounded read deadline 2 s. Normal end loops playlist. CI asserts schedule boundaries, example validation, invalid schedule rejection, silence, fallback, damaged file cooldown, exact 25 s PCM and frequency identity per program, AAC encoding and decoding. CI runs on isolated runner, not VPS. No auto deploy, no production credentials.

VPS test after merge: use docs/DEPLOYMENT.md, including resource limits and BIMA2 comparison. CI does not establish CPU/RAM on the VPS, camera connectivity, long-run stability or YouTube readiness.
