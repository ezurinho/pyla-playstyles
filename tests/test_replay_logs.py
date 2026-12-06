"""Exit codes for a replay that cannot produce a measurement."""

import contextlib
import gzip
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import replay_logs  # noqa: E402


class ReplayExitTest(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = replay_logs.main(["replay_logs.py"] + argv)
        return code, out.getvalue(), err.getvalue()

    def test_a_missing_list_path_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "missing.jsonl.gz")
            code, _out, err = self.run_main(["--list", missing])
        self.assertEqual(code, 2)
        self.assertIn("missing log", err)

    def test_an_unreadable_log_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "corrupt.jsonl.gz")
            with open(path, "wb") as handle:
                handle.write(b"not a gzip stream")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("cannot read", err)

    def test_a_log_with_no_match_frames_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "empty-state.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write("{}\n")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("no match frames", err)


if __name__ == "__main__":
    unittest.main()
