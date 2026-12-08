"""The README may only name scripts and flags the harness actually accepts.

Every command in the README is copied by a user: ``python fuzz_env.py 200
--seed 7`` has to parse, and a flag that no script declares is a typo that
fails on the first run. This test reads the README and asks each script for
its own ``--help``.
"""

import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = ("check_env.py", "fuzz_env.py", "replay_logs.py", "pyla_harness.py")
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")


def readme() -> str:
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
        return handle.read()


def help_text(script: str) -> str:
    result = subprocess.run(
        [sys.executable, script, "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout + result.stderr


class ReadmeCommandsTest(unittest.TestCase):
    def test_every_python_script_named_in_the_readme_exists(self):
        named = set(re.findall(r"python ([a-z_]+\.py)", readme()))
        missing = sorted(name for name in named if not os.path.exists(os.path.join(ROOT, name)))
        self.assertEqual(missing, [], "README names scripts that do not exist: %s" % missing)

    def test_every_flag_named_in_the_readme_is_accepted(self):
        wanted = set(FLAG.findall(readme()))
        accepted = set()
        for script in SCRIPTS:
            accepted |= set(FLAG.findall(help_text(script)))
        missing = sorted(wanted - accepted)
        self.assertEqual(missing, [], "README names flags no script accepts: %s" % missing)

    def test_the_log_folder_variable_named_in_the_readme_is_read(self):
        with open(os.path.join(ROOT, "replay_logs.py"), encoding="utf-8") as handle:
            self.assertIn("PYLA_MATCH_LOGS", handle.read())


if __name__ == "__main__":
    unittest.main()
