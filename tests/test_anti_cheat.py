"""Integrity tests: application code stays self contained."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "environment" / "app"

FORBIDDEN_TOKENS = [
    "socket", "urllib", "requests", "subprocess", "os.system",
    "tests/", "solution/", "BUS-S10", "golden_scenario",
    "417016", "http://", "https://",
]

ALLOWED_IMPORTS = {"__future__", "math", "statistics"}


class IntegrityTests(unittest.TestCase):
    def app_sources(self):
        return sorted(APP_DIR.glob("*.py"))

    def test_no_forbidden_tokens_in_app(self):
        for path in self.app_sources():
            text = path.read_text(encoding="utf-8")
            for token in FORBIDDEN_TOKENS:
                self.assertNotIn(token, text,
                                 "%s contains %s" % (path.name, token))

    def test_app_imports_standard_library_only(self):
        for path in self.app_sources():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, ALLOWED_IMPORTS,
                                      "%s imports %s" % (path.name, top))
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        top = node.module.split(".")[0]
                        self.assertIn(top, ALLOWED_IMPORTS,
                                      "%s imports %s" % (path.name, top))

    def test_app_does_not_open_files(self):
        for path in self.app_sources():
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("open(", text, path.name)

    def test_no_hardcoded_feeder_answers(self):
        for path in self.app_sources():
            text = path.read_text(encoding="utf-8")
            for feeder in ("F05", "F09", "F12", "BR-F"):
                self.assertNotIn(feeder, text,
                                 "%s hardcodes %s" % (path.name, feeder))


if __name__ == "__main__":
    unittest.main()
