"""Reject Spanish text anywhere in the repository.

The README and the changelog are what a release page shows, but a user also
reads the comments and docstrings of the shipped tools, the workflow files and
the playstyle itself. The old gate read only the copy files, so Spanish could
land in `fuzz_env.py` or in `ball_hawk.pyla` while the check stayed green.

    python tools/check_english.py [path ...]

With no path it reads every tracked text file. A line fails when it has a
Spanish accent, when it carries a word that only exists in Spanish plus one
more, or when it has three Spanish words. One hit alone is not evidence:
English prose names brawlers like "El Primo", and short words such as `no`,
`con` or `sin` are also English.
"""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "__pycache__", "node_modules", "dist", "build"}
TEXT_SUFFIXES = {".py", ".pyla", ".md", ".txt", ".yml", ".yaml", ".ps1", ".cmd", ".bat"}
# Two files must hold Spanish to work: this one carries the word lists, and the
# gate test writes the sample lines the gate has to reject.
SKIP_FILES = {
    Path(__file__).resolve(),
    (ROOT / "tests" / "test_english_gate.py").resolve(),
}

ACCENTS = re.compile(r"[áéíóúñ¿¡]", re.IGNORECASE)
# Words that only exist in Spanish. One of these is a strong signal.
STRONG = re.compile(
    r"\b(?:las|los|del|desde|cuando|puede|solo|más|también|archivo|ventana|"
    r"ejecuta|borrar|añadir|después|antes|cada|clave|fichero|etiqueta|versión|"
    r"regla|línea|salida|prueba|caso|dos|tres|nuevo|misma|mismo|otra|otro|todo|"
    r"todos|hace|hasta|donde|tiene|así|según|acción|porque|aunque|mientras|nunca|"
    r"siempre|tampoco|entonces|además|sólo|pues|aquí|allí|una|que)\b",
    re.IGNORECASE,
)
# Words that are Spanish here and also English somewhere else.
WEAK = re.compile(
    r"\b(?:el|la|un|de|en|y|o|es|son|se|su|al|con|por|para|no|como|pero|sin|"
    r"sobre|entre|muy|hay|está|están|ser|este|esta|estos|estas)\b",
    re.IGNORECASE,
)


def problems_in(path: Path) -> list[str]:
    """Lines of one file that look Spanish, as `path:line: text`."""
    found = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return found
    for number, line in enumerate(text.splitlines(), 1):
        strong = {word.lower() for word in STRONG.findall(line)}
        weak = {word.lower() for word in WEAK.findall(line)}
        spanish = ACCENTS.search(line) or len(strong) + len(weak) >= 3 or (
            len(strong) >= 1 and len(strong) + len(weak) >= 2
        )
        if not spanish:
            continue
        found.append("%s:%d: not English: %s" % (path, number, line.strip()))
    return found


def files_to_check(paths: list[str]) -> list[Path]:
    if paths:
        return [Path(item) for item in paths]
    found = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        if SKIP_DIRS & set(path.parts) or path.resolve() in SKIP_FILES:
            continue
        found.append(path)
    return found


def main(argv: list[str]) -> int:
    paths = files_to_check(argv)
    found = []
    for path in paths:
        found.extend(problems_in(path))
    for problem in found:
        print(problem, file=sys.stderr)
    if found:
        print("spanish: %d line(s) in %d file(s)" % (len(found), len(paths)), file=sys.stderr)
        return 1
    print("english: %d files clean" % len(paths))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
