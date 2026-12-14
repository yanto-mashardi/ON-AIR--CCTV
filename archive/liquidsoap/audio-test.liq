radio = playlist(
    mode="normal",
    "/run/cctv-broadcast-audio-test/playlist.m3u"
)

radio = fallback(
    track_sensitive=false,
    [radio, blank()]
)

output.file(
    %mp3(bitrate=128),
    "/run/cctv-broadcast-audio-test/output.mp3",
    radio
)
