import copy
import json
import subprocess
import tempfile
import unittest
from array import array
from pathlib import Path
from app.audio_scheduler import DEFAULT, CHUNK, SILENCE, Scheduler, validate, category_at

ROOT = Path(__file__).resolve().parents[1]

def tone(path, hz):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                    "-i", f"sine=frequency={hz}:sample_rate=44100",
                    "-t", "8", "-ac", "2", "-c:a", "libmp3lame", str(path)], check=True)

class SchedulerTests(unittest.TestCase):
    def test_boundaries(self):
        slots, _ = validate(DEFAULT)
        self.assertEqual([category_at(slots, n) for n in (299,300,359,360,719,720,959,960,1019,1020,1439)],
                         ["murottal","almatsurat-pagi","almatsurat-pagi","murottal","murottal","ceramah","ceramah","almatsurat-sore","almatsurat-sore","murottal","murottal"])

    def test_invalid_config(self):
        for end in ("04:59", "05:01", "25:00"):
            config = copy.deepcopy(DEFAULT)
            config["slots"][0]["end"] = end
            with self.assertRaises(ValueError):
                validate(config)
        config = copy.deepcopy(DEFAULT)
        config["volume"] = 2
        with self.assertRaises(ValueError):
            validate(config)

    def test_example(self):
        self.assertEqual(validate(DEFAULT), validate(json.loads((ROOT/"config/schedule.example.json").read_text())))

    def test_empty_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            player = Scheduler(d, 1)
            try:
                self.assertEqual(player.read("ceramah"), SILENCE)
                tone(Path(d)/"murottal"/"test.mp3", 300)
                self.assertNotEqual(player.read("ceramah"), SILENCE)
                self.assertEqual(player.path.parent.name, "murottal")
            finally:
                player.stop()

    def test_corrupt_then_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            bad = base/"ceramah"/"bad.mp3"
            bad.parent.mkdir()
            bad.write_bytes(b"invalid audio")
            tone(base/"murottal"/"ok.mp3", 300)
            player = Scheduler(base, 1)
            try:
                self.assertEqual(player.read("ceramah"), SILENCE)
                self.assertIn(bad, player.failed)
                self.assertNotEqual(player.read("ceramah"), SILENCE)
            finally:
                player.stop()

    def test_demo_signal_and_duration(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for cat, hz in (("murottal",300),("almatsurat-pagi",400),("ceramah",500),("almatsurat-sore",600)):
                tone(base/cat/"test.mp3", hz)
            result = subprocess.run(["python3", str(ROOT/"app/audio_scheduler.py"), "--audio-dir", d, "--demo"],
                                    capture_output=True, check=True, timeout=60)
            self.assertEqual(len(result.stdout), 250*CHUNK)
            self.assertEqual(result.stderr.decode().count("PROGRAM:"), 5)
            # Count positive zero crossings over a stable one-second window per slot.
            for i, expected in enumerate((300,400,500,600,300)):
                offset = (i*5+1)*44100*4
                samples = array("h", result.stdout[offset:offset+44100*4])[::2]
                if __import__("sys").byteorder != "little":
                    samples.byteswap()
                crossings = sum(a <= 0 < b for a,b in zip(samples,samples[1:]))
                self.assertLess(abs(crossings-expected), 5)
            out = base/"out.m4a"
            subprocess.run(["ffmpeg","-v","error","-f","s16le","-ar","44100","-ac","2",
                            "-i","pipe:0","-c:a","aac","-b:a","128k",str(out)],
                           input=result.stdout, check=True, timeout=30)
            metadata = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)]))
            self.assertEqual(metadata["streams"][0]["codec_name"], "aac")
            self.assertAlmostEqual(float(metadata["format"]["duration"]), 25, delta=0.1)
            subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out),"-f","null","-"],check=True)

if __name__ == "__main__":
    unittest.main()
