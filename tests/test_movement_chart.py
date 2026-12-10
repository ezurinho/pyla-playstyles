"""The chart widths follow the counts, and zero frames draw nothing."""

import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import check_env  # noqa: E402
import movement_chart  # noqa: E402


class ChartGeometry(unittest.TestCase):
    def test_widths_follow_the_counts(self):
        bar = movement_chart.geometry(8, 4, 2, track=600)
        self.assertEqual(bar["moved"], 300)
        self.assertEqual(bar["allowed"], 150)
        self.assertEqual(bar["refused"], 150)
        self.assertEqual(
            bar["moved"] + bar["allowed"] + bar["refused"], bar["track"])

    def test_zero_frames_draw_no_bar(self):
        bar = movement_chart.geometry(0, 0, 0)
        self.assertEqual(bar, {"track": 0, "moved": 0, "allowed": 0, "refused": 0})
        html = movement_chart.render([("nothing", 0, 0, 0)])
        self.assertIn("0 of 0 frames held", html)
        self.assertNotIn('class="seg moved"', html)

    def test_a_held_frame_beyond_the_count_is_clamped(self):
        bar = movement_chart.geometry(4, 9, 9, track=600)
        self.assertEqual(bar["moved"], 0)
        self.assertEqual(bar["allowed"] + bar["refused"], 600)

    def test_the_page_is_flat(self):
        html = movement_chart.render([("a", 8, 4, 2)])
        for style in ("linear-gradient", "box-shadow", "border-radius"):
            self.assertNotIn(style, html)

    def test_the_check_writes_the_chart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "movement.html")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_env.main(["--chart", path])
            self.assertEqual(code, 0, out.getvalue().splitlines()[-1])
            self.assertIn("CHART: " + path, out.getvalue())
            with open(path, encoding="utf-8") as fh:
                html = fh.read()
            self.assertIn("Movement by scenario", html)
            self.assertIn("ball_free", html)
            self.assertIn("of 8 frames held", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
