"""Compare the README with the real pyla-harness CLI.

Run the shipped harness with --help, parse its commands and flags, and fail
when the README names something that is not there or leaves out an option.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
HARNESS = ROOT / "pyla_harness.py"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
FLAG = re.compile(r"--[a-z][a-z0-9-]*")
COMMANDS = re.compile(r"\{([a-z,]+)\}")
EXTERNAL_LINE = re.compile(r"^\s*(?:python|pip|git|npm|node)\b")


def run(*args: str) -> str:
    result = subprocess.run(
        [sys.executable, str(HARNESS), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(
            "readme-cli: pyla-harness %s exited %d\n%s"
            % (" ".join(args), result.returncode, result.stderr)
        )
    return ANSI.sub("", result.stdout)


def flags(text: str) -> set[str]:
    found = set(FLAG.findall(text))
    found.discard("--help")
    return found


def main() -> int:
    readme = README.read_text(encoding="utf-8")
    root = run("--help")
    match = COMMANDS.search(root)
    if match is None:
        raise SystemExit("readme-cli: cannot find the command list in --help")
    accepted_commands = set(match.group(1).split(","))
    documented_commands = set(re.findall(r"pyla-harness(?:\.exe)? ([a-z-]+)", readme))
    documented_commands.discard("--version")

    accepted_flags = flags(root)
    for name in sorted(documented_commands & accepted_commands):
        accepted_flags |= flags(run(name, "--help"))

    named_flags: set[str] = set()
    for line in readme.splitlines():
        if EXTERNAL_LINE.match(line):
            continue
        named_flags |= flags(line)

    problems: list[str] = []
    missing_commands = sorted(accepted_commands - documented_commands)
    extra_commands = sorted(documented_commands - accepted_commands)
    if missing_commands:
        problems.append("README misses commands: " + ", ".join(missing_commands))
    if extra_commands:
        problems.append("README names unknown commands: " + ", ".join(extra_commands))
    missing_flags = sorted(accepted_flags - named_flags)
    extra_flags = sorted(named_flags - accepted_flags)
    if missing_flags:
        problems.append("README misses flags: " + ", ".join(missing_flags))
    if extra_flags:
        problems.append("README names unknown flags: " + ", ".join(extra_flags))

    real_version = run("--version").strip()
    version = re.search(r"Release \[?(\d+\.\d+\.\d+)", readme)
    if version is None:
        problems.append("README has no release version")
    elif real_version != "pyla-harness " + version.group(1):
        problems.append(
            "README version %s does not match %s"
            % (version.group(1), real_version)
        )

    if problems:
        for problem in problems:
            print("readme-cli: " + problem)
        return 1
    print(
        "readme-cli: %d commands, %d flags and %s match"
        % (len(accepted_commands), len(accepted_flags), real_version)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
