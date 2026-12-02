#!/usr/bin/env python3
"""Tests for ci/video_preflight.py. Media fixtures are generated synthetically
with ffmpeg (testsrc + sine tone: no private content). Title lint tests need no media."""
import json, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_preflight as vp

HAVE_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


class TestTitleLint(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(vp.DEFAULTS)

    def test_good_title(self):
        self.assertEqual(vp.lint_title("كيف تحمي حساباتك في 5 خطوات", self.cfg), [])

    def test_too_short(self):
        w = vp.lint_title("abc", self.cfg)
        self.assertTrue(any("length" in x for x in w))

    def test_all_caps(self):
        w = vp.lint_title("THIS CHANGES EVERYTHING NOW", self.cfg)
        self.assertTrue(any("ALL CAPS" in x for x in w))

    def test_hashtags(self):
        w = vp.lint_title("عنوان عادي #a #b #c #d", self.cfg)
        self.assertTrue(any("hashtags" in x for x in w))

    def test_banned(self):
        self.cfg["banned_words"] = ["مجاني تماما"]
        w = vp.lint_title("الكورس مجاني تماما لفترة", self.cfg)
        self.assertTrue(any("banned" in x for x in w))

    def test_empty(self):
        w = vp.lint_title("", self.cfg)
        self.assertTrue(any("length" in x for x in w))


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not available")
class TestMediaChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.good = os.path.join(cls.tmp, "good.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", "testsrc=duration=6:size=1280x720:rate=25",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
                        "-shortest", cls.good], check=True)
        cls.small = os.path.join(cls.tmp, "small.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", "testsrc=duration=2:size=320x240:rate=10",
                        cls.small], check=True)
        cls.cover = os.path.join(cls.tmp, "cover.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                        "-i", "testsrc=duration=1:size=1920x1080:rate=1",
                        "-frames:v", "1", cls.cover], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_good_video(self):
        info, warns = vp.check_video(self.good, dict(vp.DEFAULTS))
        self.assertIsNotNone(info)
        self.assertEqual(info["resolution"], "1280x720")
        self.assertTrue(info["has_audio"])
        self.assertEqual(warns, [])

    def test_small_and_silent(self):
        info, warns = vp.check_video(self.small, dict(vp.DEFAULTS))
        self.assertIsNotNone(info)
        self.assertTrue(any("resolution" in w for w in warns))
        self.assertTrue(any("no audio" in w for w in warns))
        self.assertTrue(any("duration" in w for w in warns))  # 2s < 5s min

    def test_missing_file(self):
        info, errs = vp.check_video(os.path.join(self.tmp, "nope.mp4"), dict(vp.DEFAULTS))
        self.assertIsNone(info)
        self.assertTrue(errs)

    def test_cover(self):
        info, warns = vp.check_cover(self.cover, dict(vp.DEFAULTS))
        self.assertIsNotNone(info)
        self.assertEqual(info["resolution"], "1920x1080")
        self.assertEqual(warns, [])

    def test_full_run_exit_shape(self):
        rep = vp.run(self.good, "عنوان مناسب للفيديو", self.cover, dict(vp.DEFAULTS))
        self.assertEqual(rep["hard_errors"], [])
        self.assertIn("video_info", rep)


if __name__ == "__main__":
    unittest.main()
