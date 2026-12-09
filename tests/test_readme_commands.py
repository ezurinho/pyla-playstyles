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


def command_problems(text: str) -> list[str]:
    """Flags after a script name must belong to that script, not to any script."""
    problems = []
    for line in text.splitlines():
        match = re.match(r"python ([a-z_]+\.py)(.*)", line)
        if not match:
            continue
        script, rest = match.group(1), match.group(2)
        accepted = set(FLAG.findall(help_text(script)))
        for flag in sorted(set(FLAG.findall(rest)) - accepted):
            problems.append("%s: %s" % (script, flag))
    return problems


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

    def test_a_flag_belongs_to_the_script_on_its_line(self):
        # `--seed` is a fuzz flag, so it must not be accepted after check_env.
        self.assertEqual(command_problems("python check_env.py --seed 7"),
                         ["check_env.py: --seed"])
        self.assertEqual(command_problems("python fuzz_env.py 200 --seed 7"), [])
        self.assertEqual(command_problems(readme()), [])

    def test_the_log_folder_variable_named_in_the_readme_is_read(self):
        with open(os.path.join(ROOT, "replay_logs.py"), encoding="utf-8") as handle:
            self.assertIn("PYLA_MATCH_LOGS", handle.read())


if __name__ == "__main__":
    unittest.main()
