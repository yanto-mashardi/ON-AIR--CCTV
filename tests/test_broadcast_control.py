import json
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"app"))
from dashboard import Library
from broadcast_control import Broadcast

class ControlTests(unittest.TestCase):
    def test_preview_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            control = Broadcast(Library(d))
            try:
                self.assertEqual(control.status()["state"], "stopped")
                self.assertEqual(control.start()["state"], "running")
                first = control.encoder.pid
                time.sleep(0.4)
                self.assertEqual(control.status()["state"], "running")
                self.assertEqual(control.start()["state"], "running")
                self.assertEqual(control.encoder.pid, first)
                self.assertEqual(control.action("reset")["state"], "running")
                self.assertNotEqual(control.encoder.pid, first)
                self.assertEqual(control.action("stop")["state"], "stopped")
                self.assertEqual(control.action("stop")["state"], "stopped")
            finally:
                control.stop()
    def test_stalled_video_retries_and_manual_stop(self):
        with tempfile.TemporaryDirectory() as d:
            control=Broadcast(Library(d))
            control.mode="youtube"
            control.wanted=True
            control.state="running"
            control.encoder=Mock()
            control.player=Mock()
            control.encoder.poll.return_value=None
            control.player.poll.return_value=None
            control.last_video=50
            control.started_at=40
            with patch.object(control,"observe"), patch.object(control,"cleanup_encoder",side_effect=lambda: setattr(control,"encoder",None)), patch.object(control,"cleanup",side_effect=lambda: (setattr(control,"encoder",None),setattr(control,"player",None))), patch.object(control,"launch") as launch, patch("broadcast_control.time.monotonic",return_value=71) as clock:
                control.tick()
                self.assertEqual(control.state,"reconnecting")
                self.assertIn("Frame video",control.reason)
                self.assertEqual(control.retry_at,76)
                self.assertIsNotNone(control.player)
                self.assertIsNone(control.encoder)
                clock.return_value=75
                control.tick()
                launch.assert_not_called()
                clock.return_value=76
                control.tick()
                launch.assert_called_once()
                control.stop()
                clock.return_value=120
                control.tick()
                self.assertEqual(launch.call_count,1)
                self.assertEqual(control.state,"stopped")

    def test_heartbeat_uses_video_frames_not_audio(self):
        with tempfile.TemporaryDirectory() as d:
            control=Broadcast(Library(d))
            control.encoder=Mock()
            with patch.object(control,"drain",side_effect=[b"frame=5\nout_time_us=100000\n",b"",b"frame=5\nout_time_us=200000\n",b"",b"frame=6\n",b""]):
                control.observe(10)
                self.assertEqual(control.last_video,10)
                control.observe(15)
                self.assertEqual(control.last_video,10)
                control.observe(20)
                self.assertEqual(control.last_video,20)

    def test_transfer_progress_reads_partial_file(self):
        with tempfile.TemporaryDirectory() as d:
            control=Broadcast(Library(d),drive_settings=Path(d)/"settings.json")
            control.wanted=True
            control.player=Mock()
            cache=Path(d)/"drive-cache"
            cache.mkdir()
            part="a"*64+".part"
            (cache/part).write_bytes(b"x"*25)
            control.drive_status.write_text(json.dumps({"transfer":{"name":"sample.aac","size":100,"part":part}}))
            progress=control.status()["drive"]["transfer"]
            self.assertEqual(progress["percent"],25)
            self.assertEqual(progress["bytes"],25)
            self.assertNotIn("part",progress)

    def test_reject_other_relay_and_destination(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"stream.json"
            control=Broadcast(Library(d), f)
            for inp,out in [("rtmp://127.0.0.1:1935/live/bengkalis","rtmps://a.rtmps.youtube.com:443/live2/example"),
                            ("rtmp://127.0.0.1:1936/broadcast-test","rtmps://example.org/live2/example")]:
                f.write_text(json.dumps({"input":inp,"output":out}))
                with self.assertRaises(ValueError):
                    control.start()
                self.assertIsNone(control.player)
    def test_config_without_connecting(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"stream.json"
            cfg={"input":"rtmp://127.0.0.1:1936/broadcast-test","output":"rtmps://a.rtmps.youtube.com:443/live2/example"}
            f.write_text(json.dumps(cfg))
            self.assertEqual(Broadcast(Library(d),f).config(),cfg)

if __name__=="__main__":
    unittest.main()
