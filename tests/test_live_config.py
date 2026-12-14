import importlib.util
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("prepare_live",Path(__file__).resolve().parents[1]/"scripts/prepare-live.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
class LiveConfigTests(unittest.TestCase):
    def test_relay_isolation(self):
        cfg=mod.relay_config("test-secret")
        self.assertEqual(cfg["rtmpAddress"],"0.0.0.0:1936")
        self.assertFalse(cfg["rtsp"])
        self.assertFalse(cfg["api"])
        self.assertEqual(cfg["authInternalUsers"][0]["permissions"],[{"action":"publish","path":"broadcast-test"}])
        self.assertEqual(cfg["authInternalUsers"][1]["ips"],["127.0.0.1","::1"])
        self.assertEqual(cfg["authInternalUsers"][1]["permissions"],[{"action":"read","path":"broadcast-test"}])
        self.assertFalse(cfg["paths"]["broadcast-test"]["overridePublisher"])
    def test_stream(self):
        self.assertEqual(mod.stream_config("abcd-efgh")["input"],"rtmp://127.0.0.1:1936/broadcast-test")
        with self.assertRaises(ValueError):
            mod.stream_config("invalid/?")
