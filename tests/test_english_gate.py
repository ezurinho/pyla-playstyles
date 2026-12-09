"""The English gate reads comments and playstyle text, not only the copy.

The gate used to read the README, the changelog and `docs`, so Spanish landed in
`fuzz_env.py`, in the workflow comments and in `ball_hawk.pyla` while the check
stayed green. These tests hold the wider scope and the two false-positive
guards: a brawler name is not Spanish, and English prose about "El Primo" has to
pass.
"""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "tools", "check_english.py")


def run_gate(*paths):
    return subprocess.run(
        [sys.executable, GATE] + list(paths),
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class EnglishGateTest(unittest.TestCase):
    def test_the_repository_has_no_spanish_left(self):
        result = run_gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("files clean", result.stdout)

    def test_a_spanish_comment_in_a_script_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# El frame se pierde y la partida no arranca.\n")
            result = run_gate(path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("sample.py:1", result.stderr)
        self.assertIn("not English", result.stderr)

    def test_a_playstyle_comment_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.pyla")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# metadata\n# Cuando falla el helper, la partida se queda quieta.\n")
            result = run_gate(path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("sample.pyla:2", result.stderr)

    def test_an_english_line_with_a_brawler_name_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.pyla")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# El Primo's leap moves the ball two tiles forward.\n")
            result = run_gate(path)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
