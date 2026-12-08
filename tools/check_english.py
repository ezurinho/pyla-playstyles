"""Reject Spanish copy in the README, changelog and docs.

The playstyle code and its comments are not user-facing copy. This gate covers
what a release page and the repository front page show.
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "README.md", ROOT / "CHANGELOG.md"]
FILES += sorted((ROOT / "docs").glob("*.md")) if (ROOT / "docs").is_dir() else []
WORDS = re.compile(
    r"\b(?:el|los|las|una|que|para|con|por|desde|cuando|puede|solo|más|también|"
    r"archivo|ventana|ejecuta|borrar|añadir|usar|después|antes|sin|sobre|entre|"
    r"este|esta|estos|estas|como|pero|muy|hay|ser|está|son)\b",
    re.IGNORECASE,
)

failed = False
for path in FILES:
    if not path.is_file():
        continue
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not WORDS.search(line):
            continue
        failed = True
        print(f"{path.relative_to(ROOT)}:{number}: non-English word in user-facing copy: {line.strip()}", file=sys.stderr)
if failed:
    raise SystemExit(1)
print(f"english copy: {len(FILES)} files clean")
