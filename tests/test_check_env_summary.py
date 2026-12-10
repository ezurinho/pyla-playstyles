"""The report must total how often the playstyle stood still."""

import contextlib
import io
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import check_env  # noqa: E402


class MovementSummary(unittest.TestCase):
    def run_check(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "probe.pyla")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("metadata\n")
                fh.write(body)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_env.main([path])
        return code, out.getvalue()

    def test_a_playstyle_that_never_moves_is_reported_as_still(self):
        _code, out = self.run_check("movement = (0.0, 0.0)\n")
        line = [row for row in out.splitlines() if row.startswith("MOVEMENT:")][0]
        still, total, failed = (int(n) for n in re.findall(r"\d+", line))
        self.assertEqual(still, total, line)
        self.assertEqual(failed, 0, line)

    def test_the_bundled_playstyle_moves(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check_env.main([])
        line = [row for row in out.getvalue().splitlines() if row.startswith("MOVEMENT:")][0]
        still, total, failed = (int(n) for n in re.findall(r"\d+", line))
        self.assertLess(still, total, line)
        self.assertEqual(failed, 0, line)

    def test_a_playstyle_that_raises_is_not_counted_as_movement(self):
        _code, out = self.run_check("x = 1 / 0\n")
        line = [row for row in out.splitlines() if row.startswith("MOVEMENT:")][0]
        still, total, failed = (int(n) for n in re.findall(r"\d+", line))
        self.assertEqual(failed, total, line)
        self.assertEqual(still, 0, line)

    def test_a_playstyle_that_never_moves_fails_a_rule_scenario(self):
        code, out = self.run_check("movement = (0.0, 0.0)\n")
        self.assertEqual(code, 1, out.splitlines()[-1])
        self.assertIn("never moved", out)


if __name__ == "__main__":
    unittest.main()

