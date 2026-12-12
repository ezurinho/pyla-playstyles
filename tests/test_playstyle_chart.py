"""The worst-session chart draws the same scores as the comparison table."""

import contextlib
import gzip
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import playstyle_chart  # noqa: E402
import replay_logs  # noqa: E402


class GeometryTest(unittest.TestCase):
    def test_width_follows_the_score(self):
        self.assertEqual(playstyle_chart.geometry(0)["width"], 0)
        self.assertEqual(playstyle_chart.geometry(25)["width"], 150)
        self.assertEqual(playstyle_chart.geometry(100)["width"], 600)

    def test_a_score_outside_the_range_is_clamped(self):
        self.assertEqual(playstyle_chart.geometry(-5)["width"], 0)
        self.assertEqual(playstyle_chart.geometry(150)["width"], 600)

    def test_a_missing_score_has_no_bar(self):
        self.assertIsNone(playstyle_chart.geometry(None))
        self.assertIsNone(playstyle_chart.geometry(""))


class RenderTest(unittest.TestCase):
    def test_one_bar_per_style_and_the_best_mark(self):
        html = playstyle_chart.render([
            ("move.pyla", 100.0, True),
            ("still.pyla", 0.0, False),
            ("quiet.pyla", None, False),
        ])
        self.assertIn('data-style="move.pyla"', html)
        self.assertIn('style="width:100%"', html)
        self.assertIn('style="width:0%"', html)
        self.assertIn("no scored session", html)
        self.assertIn('<span class="best">best</span>', html)
        self.assertIn("lowest worst session", html)
        self.assertIn("made by ezur", html)

    def test_a_chart_without_scores_shows_an_empty_state(self):
        html = playstyle_chart.render([("a.pyla", None, False), ("b.pyla", None, False)])
        self.assertIn("No scored session in these logs.", html)
        self.assertNotIn('data-style="a.pyla"', html)
        self.assertIn('<div class="stat"><span>scored</span><b>0</b></div>', html)

    def test_the_page_is_flat(self):
        html = playstyle_chart.render([("a.pyla", 50.0, False)])
        for style in ("linear-gradient", "box-shadow", "border-radius"):
            self.assertNotIn(style, html)


class CliTest(unittest.TestCase):
    def _log(self, folder):
        sample = os.path.join(ROOT, "tests", "fixtures", "sample-match-complete.jsonl")
        path = os.path.join(folder, "one.jsonl.gz")
        with open(sample, encoding="utf-8") as src, gzip.open(path, "wt", encoding="utf-8") as dst:
            dst.write(src.read())
        return path

    def _style(self, folder, name, movement):
        path = os.path.join(folder, name + ".pyla")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"name": "%s"}\nmovement = %s\n' % (name, movement))
        return path

    def test_the_comparison_writes_the_chart(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = self._log(tmp)
            move = self._style(tmp, "move", "(1, 0)")
            still = self._style(tmp, "still", "(0, 0)")
            chart = os.path.join(tmp, "worst.html")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = replay_logs.main([
                    "replay_logs.py", "--list", log,
                    "--playstyles", move + "," + still,
                    "--playstyles-chart", chart,
                ])
            self.assertEqual(code, 0, err.getvalue())
            self.assertIn("chart: " + chart, out.getvalue())
            with open(chart, encoding="utf-8") as handle:
                html = handle.read()
            self.assertIn("move.pyla", html)
            self.assertIn("still.pyla", html)
            self.assertIn('style="width:100%"', html)
            self.assertIn('style="width:0%"', html)

    def test_the_chart_flag_needs_a_comparison(self):
        code = replay_logs.main(["replay_logs.py", "--playstyles-chart", "x.html"])
        self.assertEqual(code, 2)

    def test_a_chart_path_that_cannot_be_written_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = self._log(tmp)
            move = self._style(tmp, "move", "(1, 0)")
            chart = os.path.join(tmp, "missing", "worst.html")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = replay_logs.main([
                    "replay_logs.py", "--list", log,
                    "--playstyles", move,
                    "--playstyles-chart", chart,
                ])
            self.assertEqual(code, 2)
            self.assertIn("cannot write " + chart, err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
