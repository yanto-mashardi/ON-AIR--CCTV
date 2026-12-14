import sys
import tempfile
import time
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from drive_cache import DriveCache

class Fake:
    def list(self,cat):
        return [{"Name":"01.mp3","Size":16,"ID":"a"},{"Name":"02.mp3","Size":16,"ID":"b"}]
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
                self.assertTrue(first.exists())
                cache.release()
                self.assertEqual(choose(),first)
                self.assertLessEqual(sum(p.stat().st_size for p in (base/"cache").glob("*.mp3")),32)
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
                old=cache.directory/"old.mp3"
                active.write_bytes(b"x"*16)
                old.write_bytes(b"x"*16)
                cache.active=active
                cache.reserve(16,cache.directory/"new.mp3")
                self.assertTrue(active.exists())
                self.assertFalse(old.exists())
            finally:
                cache.close()

if __name__=="__main__":
    unittest.main()
