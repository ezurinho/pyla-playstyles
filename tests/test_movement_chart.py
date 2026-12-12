"""The chart widths follow the counts, and a missing row is a gap."""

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

    def test_zero_frames_show_a_gap_not_a_zero_bar(self):
        self.assertIsNone(movement_chart.geometry(0, 0, 0))
        html = movement_chart.render([("nothing", 0, 0, 0)])
        self.assertIn("no frames", html)
        self.assertIn('class="track gap"', html)
        self.assertNotIn("0 of 0 frames held", html)

    def test_a_missing_movement_row_is_a_gap(self):
        report = (
            "MOVEMENT ball_free: 1 held (0 allowed, 1 refused) of 8 frames.\n"
            "MOVEMENT enemy_close: 0 held (0 allowed, 0 refused) of 8 frames.\n"
        )
        scenarios = ["ball_free", "enemy_close", "holding_ball"]
        rows = movement_chart.parse_movement_rows(report, scenarios)
        self.assertEqual(rows[0], ("ball_free", 8, 1, 0))
        self.assertEqual(rows[1], ("enemy_close", 8, 0, 0))
        self.assertEqual(rows[2], ("holding_ball", None, None, None))

        html = movement_chart.render(rows)
        self.assertIn('<div class="name">holding_ball</div>', html)
        self.assertIn("no MOVEMENT row", html)
        self.assertIn('class="track gap"', html)
        self.assertNotIn("0 of 0 frames held", html)
        self.assertEqual(html.count('class="row missing"'), 1)

    def test_a_line_for_an_unknown_scenario_gets_no_slot(self):
        report = "MOVEMENT ghost: 0 held (0 allowed, 0 refused) of 8 frames.\n"
        rows = movement_chart.parse_movement_rows(report, ["ball_free"])
        self.assertEqual(rows, [("ball_free", None, None, None)])

    def test_a_held_frame_beyond_the_count_is_clamped(self):
        bar = movement_chart.geometry(4, 9, 9, track=600)
        self.assertEqual(bar["moved"], 0)
        self.assertEqual(bar["allowed"] + bar["refused"], 600)

    def test_the_page_is_flat(self):
        html = movement_chart.render([("a", 8, 4, 2)])
        for style in ("linear-gradient", "box-shadow", "border-radius"):
            self.assertNotIn(style, html)

    def test_the_summary_counts_frames_and_names_the_worst_stall(self):
        rows = [("idle", 8, 8, 2), ("gap", None, None, None),
                ("run", 4, 0, 0)]
        data = movement_chart.summary(rows)
        self.assertEqual(data["scenarios"], 3)
        self.assertEqual(data["missing"], 1)
        self.assertEqual(data["frames"], 12)
        self.assertEqual(data["moved"], 4)
        self.assertEqual(data["allowed"], 2)
        self.assertEqual(data["refused"], 6)
        self.assertEqual(data["worst"], ("idle", 6))

        html = movement_chart.render(rows)
        self.assertIn("worst refused hold", html)
        self.assertIn("idle (6)", html)
        self.assertIn("missing rows", html)
        self.assertLess(html.index('class="summary"'), html.index('class="legend"'))
        self.assertNotIn(">#1f6f43<", html)
        self.assertNotIn('"&gt;held', html)

    def test_a_missing_row_does_not_add_zero_frames(self):
        data = movement_chart.summary([("gap", None, None, None)])
        self.assertEqual(data["frames"], 0)
        self.assertEqual(data["missing"], 1)
        self.assertIsNone(data["worst"])

    def test_an_allowed_hold_is_not_a_stall(self):
        data = movement_chart.summary([("wait", 6, 6, 6)])
        self.assertEqual(data["refused"], 0)
        self.assertIsNone(data["worst"])

    def test_a_chart_path_that_cannot_be_written_names_the_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check_env.main(["--chart", tmp])
        self.assertEqual(code, 2)
        self.assertIn("cannot write chart " + tmp, err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())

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
