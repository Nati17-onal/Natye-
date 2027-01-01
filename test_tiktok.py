"""Run with: python -m unittest"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tiktok

SCRIPT = Path(tiktok.__file__)


def sample(path, video_seconds, audio_seconds):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"testsrc2=s=320x180:r=30:d={video_seconds}", "-f", "lavfi", "-i",
                    f"sine=d={audio_seconds}", "-pix_fmt", "yuv420p", str(path)], check=True)


class TikTokTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "out.mp4"

    def run_script(self, source, *options):
        return subprocess.run([sys.executable, str(SCRIPT), str(source), "-o", str(self.output),
                               *options], capture_output=True, encoding="utf-8")

    def test_makes_a_clip_in_the_shop_format(self):
        source = self.folder / "in.mp4"
        sample(source, 14, 14)
        result = self.run_script(source, "--start", "1", "--end", "0:13.5",
                                 "--text", "አዲስ የሌዘር ስራ", "--end-card", "ሱቅ\\nአድራሻ")
        self.assertEqual(result.returncode, 0, result.stderr)
        seconds, video, has_audio = tiktok.probe(self.output)
        self.assertEqual((video["width"], video["height"]), (1080, 1920))
        self.assertAlmostEqual(seconds, 15.5, delta=0.1)
        self.assertTrue(has_audio)

    def test_refuses_sound_that_outlasts_the_picture(self):
        # MKV does not give the picture's own length, so only the final check catches it.
        for name, message in (("in.mp4", "5.0 ሰከንድ ብቻ ነው"), ("in.mkv", "ደረጃውን አያሟላም")):
            with self.subTest(name):
                source = self.folder / name
                sample(source, 5, 14)
                result = self.run_script(source, "--start", "0", "--end", "13", "--end-card", "ሱቅ")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.output.exists())

    def test_refuses_a_start_after_the_video_ends(self):
        source = self.folder / "in.mp4"
        sample(source, 1, 1)
        result = self.run_script(source, "--start", "1.1", "--end", "1.2",
                                 "--end-seconds", "15", "--end-card", "ሱቅ")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("1.0 ሰከንድ ብቻ ነው", result.stderr)

    def test_refuses_a_wrong_length_and_an_empty_end_card(self):
        source = self.folder / "in.mp4"
        sample(source, 1, 1)
        shop = self.folder / "shop.json"
        shop.write_text('{"name": "ሱቅ", "address": "አድራሻ"}', encoding="utf-8")
        for end, options, message in (("11", ["--end-card", "ሱቅ"], "ርዝመቱ 14"),
                                      ("28", ["--end-card", "ሱቅ"], "ርዝመቱ 31"),
                                      ("13", ["--end-card", "", "--shop", str(shop)], "ባዶ ነው")):
            with self.subTest(end):
                result = self.run_script(source, "--start", "0", "--end", end, *options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
