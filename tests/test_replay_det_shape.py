"""A non-object det field is malformed input, not a traceback."""

import contextlib
import gzip
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import replay_logs  # noqa: E402


class DetShapeTest(unittest.TestCase):
    def test_a_list_det_field_is_malformed_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "list-det.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write(json.dumps({"det": ["not an object"],
                                         "state": "match"}) + "\n")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = replay_logs.main(["replay_logs.py", "--list", path])
        self.assertEqual(code, 1)
        self.assertIn("malformed", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main()
