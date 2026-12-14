import json
import tempfile
import time
import unittest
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
