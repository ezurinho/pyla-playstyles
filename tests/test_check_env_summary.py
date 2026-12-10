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

    def test_each_playstyle_gets_its_own_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            moving = os.path.join(tmp, "moving.pyla")
            still = os.path.join(tmp, "still.pyla")
            for name, body in (("moving", "movement = (1.0, 0.0)\n"),
                               ("still", "movement = (0.0, 0.0)\n")):
                with open(os.path.join(tmp, "%s.pyla" % name), "w", encoding="utf-8") as fh:
                    fh.write("metadata\n")
                    fh.write(body)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check_env.main([moving, still])
        lines = out.getvalue().splitlines()
        per_file = [row for row in lines if row.startswith("MOVEMENT ") and ".pyla:" in row]
        self.assertEqual(len(per_file), 2, per_file)
        self.assertIn("MOVEMENT moving.pyla: 0 of 232 frames held position, 0 frames failed.", per_file)
        self.assertIn("MOVEMENT still.pyla: 232 of 232 frames held position, 0 frames failed.", per_file)
        total = [row for row in lines if row.startswith("MOVEMENT:")][0]
        self.assertIn("232 of 464 frames held position", total)

    def test_a_playstyle_with_no_kick_still_gets_a_line(self):
        code, out = self.run_check("movement = (1.0, 0.0)\n")
        self.assertEqual(code, 1, out.splitlines()[-1])
        per_file = [row for row in out.splitlines() if row.startswith("MOVEMENT ") and ".pyla:" in row]
        self.assertEqual(len(per_file), 1, per_file)
        self.assertIn("probe.pyla: 0 of 232 frames held position, 0 frames failed", per_file[0])




class HeldSplit(unittest.TestCase):
    """A held frame is allowed in three scenarios and a stall in the rest."""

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

    def test_a_file_reports_allowed_and_refused_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "probe.pyla")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("metadata\n")
                fh.write("movement = (0.0, 0.0)\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check_env.main([path])
        lines = out.getvalue().splitlines()
        held = [row for row in lines if row.startswith("HELD probe.pyla:")][0]
        allowed, refused = (int(n) for n in re.findall(r"\d+", held))
        self.assertEqual(allowed, 8 * len(check_env.HOLD_OK), held)
        self.assertEqual(refused, 8 * (len(check_env.SCENARIOS) - len(check_env.HOLD_OK)), held)
        total = [row for row in lines if row.startswith("HELD:")][0]
        total_allowed, total_refused = (int(n) for n in re.findall(r"\d+", total))
        self.assertEqual((total_allowed, total_refused), (allowed, refused), total)

    def test_each_scenario_splits_allowed_and_refused_holds(self):
        """A held frame is allowed only where the engine answers None."""
        _code, out = self.run_check("movement = (0.0, 0.0)\n")
        allowed = [
            row for row in out.splitlines()
            if row.startswith("MOVEMENT engine_returns_none:")
        ][0]
        self.assertIn("8 held (8 allowed, 0 refused) of 8 frames", allowed)
        refused = [
            row for row in out.splitlines() if row.startswith("MOVEMENT ball_free:")
        ][0]
        self.assertIn("8 held (0 allowed, 8 refused) of 8 frames", refused)

    def test_a_scenario_with_refused_holds_still_fails(self):
        code, out = self.run_check("movement = (0.0, 0.0)\n")
        self.assertEqual(code, 1, out.splitlines()[-1])
        self.assertIn("ball_free", out)
        self.assertIn("never moved in 8 frames", out)


if __name__ == "__main__":
    unittest.main()
