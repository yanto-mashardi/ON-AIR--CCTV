import sys
import json
import subprocess
from unittest.mock import patch
import tempfile
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from drive_cache import DriveCache, Rclone
from audio_scheduler import Scheduler, SILENCE

class Fake:
    def list(self,cat):
        return [{"Name":"01.mp3","Size":16,"ID":"a"},{"Name":"02.aac","Size":16,"ID":"b"}]
    def download(self,cat,row,target):
        target.write_bytes(b"x"*row["Size"])

class CacheTests(unittest.TestCase):
    def test_prefetch_and_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            cache=DriveCache(Fake(),base/"cache",base/"status.json",quota=32)
            try:
                def choose():
                    deadline=time.monotonic()+5
                    while time.monotonic()<deadline:
                        p=cache.choose("ceramah",{})
                        if p:return p
                        time.sleep(.05)
                    self.fail("cache not ready")
                first=choose()
                second=choose()
                self.assertNotEqual(first,second)
                self.assertEqual(first.suffix,".mp3")
                self.assertEqual(second.suffix,".aac")
                self.assertTrue(first.exists())
                cache.release()
                self.assertEqual(choose(),first)
                self.assertLessEqual(sum(p.stat().st_size for p in cache.cached_files()),32)
            finally:
                cache.close()
                cache.thread.join(2)
    def test_active_protected_during_eviction(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            cache=DriveCache(Fake(),base/"cache",base/"status.json",quota=32)
            try:
                cache.close()
                cache.thread.join(2)
                active=cache.directory/"active.mp3"
                old=cache.directory/"old.aac"
                active.write_bytes(b"x"*16)
                old.write_bytes(b"x"*16)
                cache.active=active
                cache.reserve(16,cache.directory/"new.mp3")
                self.assertTrue(active.exists())
                self.assertFalse(old.exists())
            finally:
                cache.close()

    def test_supported_formats_download_decode(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            settings=base/"settings.json"
            settings.write_text(json.dumps({"root_folder_id":"examplefolder123"}))
            provider=Rclone(settings,base/"account.json")
            rows=[]
            for ext in ("mp3","aac","m4a","txt"):
                rows.append({"Name":"sample."+ext,"Size":100,"ID":ext})
            with patch("drive_cache.subprocess.check_output",return_value=json.dumps(rows).encode()):
                self.assertEqual({Path(r["Name"]).suffix for r in provider.list("ceramah")},{".mp3",".aac",".m4a"})
            original_run=subprocess.run
            for ext,codec in (("mp3","libmp3lame"),("aac","aac"),("m4a","aac")):
                source=base/("input."+ext)
                original_run(["ffmpeg","-v","error","-y","-f","lavfi","-i","sine=frequency=440",
                              "-t","1","-c:a",codec,str(source)],check=True)
                row={"Name":source.name,"Size":source.stat().st_size}
                target=base/"download.part"
                def fake_run(cmd,**kwargs):
                    if cmd[0]=="rclone":
                        kwargs["stdout"].write(source.read_bytes())
                        return subprocess.CompletedProcess(cmd,0)
                    return original_run(cmd,**kwargs)
                with patch("drive_cache.subprocess.run",side_effect=fake_run):
                    provider.download("ceramah",row,target)
                final=base/("cached."+ext)
                target.replace(final)
                player=Scheduler(base,1)
                try:
                    player.open_track(final)
                    self.assertNotEqual(player.read("ceramah"),SILENCE)
                finally:
                    player.stop()

if __name__=="__main__":
    unittest.main()
