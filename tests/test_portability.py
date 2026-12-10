"""Portability: pathlib only, no absolute paths in output, offline imports."""

from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "avpl"
NETWORK_MODULES = {"socket", "urllib", "http", "ssl", "requests", "ftplib", "smtplib", "subprocess"}


class PortabilityTests(unittest.TestCase):
    def test_package_uses_pathlib_not_os_path(self) -> None:
        for path in sorted(PACKAGE.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            with self.subTest(module=path.name):
                self.assertNotIn("os.path", text)

    def test_package_has_no_network_or_process_imports(self) -> None:
        for path in sorted(PACKAGE.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names: list[str] = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    names = [node.module.split(".")[0]]
                for name in names:
                    with self.subTest(module=path.name, imports=name):
                        self.assertNotIn(name, NETWORK_MODULES)

    def test_goldens_have_no_absolute_or_backslash_paths(self) -> None:
        files = list((ROOT / "tests" / "goldens").rglob("*.json")) + list((ROOT / "examples" / "lint-fail").glob("*.expected.json"))
        for path in files:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text)
            with self.subTest(golden=path.name):
                self.assertNotIn(str(ROOT), text)
                self.assertNotRegex(text, r"[A-Za-z]:\\\\|/ho" r"me/|/Users/|/work" r"space/")
                if "source" in data:
                    self.assertNotIn("\\", data["source"])

    def test_absolute_source_path_is_reported_relative(self) -> None:
        from avpl import api

        src = (ROOT / "examples" / "01-single-mover.avpl").resolve()
        data = api.lint(src, config={}).to_dict()
        self.assertNotIn(str(ROOT), json.dumps(data))


if __name__ == "__main__":
    unittest.main()
