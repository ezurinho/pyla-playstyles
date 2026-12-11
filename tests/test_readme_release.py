"""The README release line must name the archive the build publishes."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name: str) -> str:
    with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
        return handle.read()


class ReadmeReleaseTest(unittest.TestCase):
    def test_the_readme_names_the_current_tag_and_zip(self):
        version = re.search(r'^VERSION = "([0-9.]+)"$',
                            read("pyla_harness.py"), re.MULTILINE).group(1)
        readme = read("README.md")
        self.assertIn("Release [%s]" % version, readme)
        self.assertIn("releases/tag/v%s" % version, readme)
        self.assertIn("pyla-harness-%s-windows-x64.zip" % version, readme)


if __name__ == "__main__":
    unittest.main()
