"""Help and usage errors for the local Pyla harness scripts."""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pyla_harness import VERSION  # noqa: E402


def run(script, *args):
    return subprocess.run(
        [sys.executable, script] + list(args),
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class ReplayDefaultDirTest(unittest.TestCase):
    def test_the_default_log_folder_is_not_a_windows_path_here(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp)
            env.pop("PYLA_MATCH_LOGS", None)
            result = subprocess.run(
                [sys.executable, "replay_logs.py"], cwd=ROOT,
                capture_output=True, text=True, check=False, env=env,
            )
        self.assertEqual(result.returncode, 1)
        if os.name == "nt":
            self.assertIn("C:/Games", result.stderr)
        else:
            self.assertNotIn("C:/Games", result.stderr)
            self.assertIn(tmp, result.stderr)


class FuzzCliTest(unittest.TestCase):
    def test_a_negative_iteration_count_exits_two(self):
        result = run("fuzz_env.py", "-1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("at least 1", result.stderr)


class CheckEnvCliTest(unittest.TestCase):
    def test_help_exits_zero(self):
        result = run("check_env.py", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)
        self.assertIn("playstyle", result.stdout)

    def test_a_missing_playstyle_exits_two_without_a_traceback(self):
        result = run("check_env.py", "does-not-exist.pyla")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_playstyle_with_a_syntax_error_exits_two_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "broken.pyla")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# metadata\nmovement = (\n")
            result = run("check_env.py", path)
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class ReplayCliTest(unittest.TestCase):
    def test_a_non_positive_count_exits_two(self):
        for count in ("0", "-2"):
            with self.subTest(count=count):
                result = run("replay_logs.py", count)
                self.assertEqual(result.returncode, 2)
                self.assertIn("at least 1", result.stderr)
                self.assertNotIn("Traceback", result.stderr)


class FuzzEnvCliTest(unittest.TestCase):
    def test_help_exits_zero_without_running_the_fuzzer(self):
        result = run("fuzz_env.py", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)
        self.assertNotIn("iterations:", result.stdout)

    def test_a_seed_without_a_value_exits_two(self):
        result = run("fuzz_env.py", "--seed")
        self.assertEqual(result.returncode, 2)
        self.assertIn("expected one argument", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class HarnessCliTest(unittest.TestCase):
    def test_an_empty_list_is_not_the_default_folder(self):
        result = run("pyla_harness.py", "replay", "--list", "")
        self.assertEqual(result.returncode, 2)
        self.assertIn("at least one", result.stderr)
        self.assertNotIn("PYLA_MATCH_LOGS", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_help_lists_the_three_commands(self):
        result = run("pyla_harness.py", "--help")
        self.assertEqual(result.returncode, 0)
        for command in ("check", "fuzz", "replay"):
            self.assertIn(command, result.stdout)

    def test_version_exits_zero(self):
        result = run("pyla_harness.py", "--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn(f"pyla-harness {VERSION}", result.stdout)


class ReplayListCountTest(unittest.TestCase):
    def test_count_is_ignored_when_a_list_is_given(self):
        result = run("replay_logs.py", "0", "--list", "missing.jsonl.gz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing log: missing.jsonl.gz", result.stderr)
        self.assertNotIn("count must be at least 1", result.stderr)


class ReplayListFolderTest(unittest.TestCase):
    def test_a_folder_says_it_is_not_a_file(self):
        # A user reads "missing" as a typo in the path, but the folder exists:
        # --list takes the .jsonl.gz files, not the folder that holds them.
        with tempfile.TemporaryDirectory() as tmp:
            result = run("replay_logs.py", "1", "--list", tmp)
        self.assertEqual(result.returncode, 2)
        self.assertIn("not a file", result.stderr)
        self.assertIn("folder", result.stderr)
        self.assertNotIn("missing log", result.stderr)


class ReplayListSpacingTest(unittest.TestCase):
    def test_spaces_after_the_commas_are_not_part_of_the_path(self):
        result = run("replay_logs.py", "--list", "first.jsonl.gz, second.jsonl.gz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing log: first.jsonl.gz", result.stderr)
        self.assertIn("missing log: second.jsonl.gz", result.stderr)
        self.assertNotIn("missing log:  second", result.stderr)

if __name__ == "__main__":
    unittest.main()
