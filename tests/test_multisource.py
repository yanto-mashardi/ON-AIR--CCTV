import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"app"))
from broadcast_control import Broadcast, source_url
from dashboard import Library

def load_script(name):
    path=Path(__file__).resolve().parents[1]/"scripts"/name
    spec=importlib.util.spec_from_file_location(name, path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class MultisourceTests(unittest.TestCase):
    def test_migration_preserves_legacy_permissions_and_idempotent(self):
        original=load_script("prepare-live.py").relay_config("existing")
        original["readTimeout"]="30s"
        m=load_script("enable-multisource.py")
        new=m.migrate(original, lambda:"new-secret")
        self.assertEqual(new["authInternalUsers"][0], original["authInternalUsers"][0])
        self.assertEqual(new["paths"]["broadcast-test"], original["paths"]["broadcast-test"])
        self.assertEqual(new["readTimeout"],"30s")
        self.assertEqual(new["apiAddress"],"127.0.0.1:9998")
        self.assertEqual(new,m.migrate(new))
        for user,path in m.NEW.items():
            u=next(x for x in new["authInternalUsers"] if x["user"]==user)
            self.assertEqual(u["permissions"],[{"action":"publish","path":path}])
        self.assertFalse(original["api"])

    def test_selection_persists_and_rejects_arbitrary_paths(self):
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/"stream.json"
            config.write_text(json.dumps({"input":source_url("cctv"),"output":"rtmps://a.rtmps.youtube.com/live2/example"}))
            c=Broadcast(Library(d),config)
            with patch.object(c,"sources",return_value=[]):
                c.select("mobile-01","source")
                self.assertEqual(c.config()["input"],source_url("mobile-01"))
                self.assertEqual(Broadcast(Library(d),config).audio_mode,"source")
                with self.assertRaises(ValueError): c.select("rtmp://elsewhere","source")
                c.wanted=True
                with self.assertRaises(ValueError): c.select("cctv","scheduler")

    def test_api_unavailable_is_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            c=Broadcast(Library(d))
            with patch("broadcast_control.urlopen",side_effect=OSError):
                self.assertTrue(all(x["status"]=="unknown" for x in c.sources()))

    def test_source_audio_ffmpeg_does_not_spawn_scheduler(self):
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/"stream.json"
            config.write_text(json.dumps({"input":source_url("cctv"),"output":"rtmps://a.rtmps.youtube.com/live2/example"}))
            c=Broadcast(Library(d),config)
            c.audio_mode="source"
            proc=Mock()
            proc.poll.return_value=None
            with patch("broadcast_control.subprocess.Popen",return_value=proc) as popen, patch("broadcast_control.os.set_blocking"):
                c.launch()
                popen.assert_called_once()
                command=popen.call_args.args[0]
                self.assertIn("0:a:0",command)
                self.assertNotIn("pipe:0",command)
                self.assertIsNone(c.player)
                with patch.object(c,"observe"):
                    c.tick()
                    self.assertEqual(c.state,"running")

    def test_start_persists_selection_and_prevents_live_switch(self):
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/"stream.json"
            config.write_text(json.dumps({"input":source_url("cctv"),"output":"rtmps://a.rtmps.youtube.com/live2/example"}))
            c=Broadcast(Library(d),config)
            with patch.object(c,"sources",return_value=[]), patch.object(c,"launch") as launch:
                c.start("mobile-01","source")
                launch.assert_called_once()
                self.assertTrue(c.wanted)
                self.assertEqual(c.config()["input"],source_url("mobile-01"))
                self.assertEqual(Broadcast(Library(d),config).audio_mode,"source")
                with self.assertRaises(ValueError): c.start("cctv","scheduler")
                self.assertEqual(c.source,"mobile-01")
