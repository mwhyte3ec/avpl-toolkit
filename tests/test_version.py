"""Package version in avpl/__init__.py matches pyproject.toml."""

from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    def test_dunder_version_and_pyproject_match(self) -> None:
        import avpl

        data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(avpl.__version__, "0.1.0.dev0")
        self.assertEqual(data["project"]["version"], avpl.__version__)
        self.assertEqual(data["project"]["name"], "avpl")
        self.assertNotIn(
            "scripts",
            data["project"],
            "Do not declare avpl = avpl.cli:main until avpl.cli exists",
        )
        self.assertEqual(data["project"].get("dependencies", []), [])
