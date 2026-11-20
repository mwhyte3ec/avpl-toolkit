"""Minimal tests: run the Phase 0 schema validator on the repository data."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import validate_data  # noqa: E402


class ValidateRepoDataTests(unittest.TestCase):
    def test_repo_root_detected_from_this_tree(self) -> None:
        root = validate_data.find_repo_root(ROOT)
        self.assertEqual(root, ROOT.resolve())
        self.assertTrue((root / "schemas" / "profile.schema.json").is_file())

    def test_validator_accepts_repo_data(self) -> None:
        result = validate_data.run(ROOT)
        if not result["ok"]:
            self.fail(validate_data.format_text(result))
        self.assertGreaterEqual(result["checked"], 1)

    def test_main_exits_zero_on_repo_data(self) -> None:
        from io import StringIO
        from unittest.mock import patch

        buf = StringIO()
        with patch("sys.stdout", buf):
            code = validate_data.main(["--root", str(ROOT)])
        self.assertEqual(code, 0)
        self.assertIn("ok: all data files match their schemas", buf.getvalue())

    def test_lint_goldens_are_json_objects(self) -> None:
        goldens = list((ROOT / "examples" / "lint-fail").glob("*.expected.json"))
        self.assertGreaterEqual(len(goldens), 1)
        for path in goldens:
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data.get("schema_version"), 1)
                self.assertIn("diagnostics", data)
                self.assertIn("counts", data)

    def test_invalid_instance_is_rejected(self) -> None:
        schema = {
            "type": "object",
            "required": ["schema_version", "id"],
            "additionalProperties": False,
            "properties": {
                "schema_version": {"type": "integer", "const": 1},
                "id": {"type": "string", "minLength": 1},
            },
        }
        errors = validate_data.validate({"schema_version": 2, "extra": True}, schema)
        self.assertTrue(errors)


    def test_spec_lint_ids_match_catalog(self) -> None:
        import re

        spec = (ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")
        catalog = json.loads((ROOT / "docs" / "error-codes.json").read_text(encoding="utf-8"))
        spec_ids = set(re.findall(r"AVPL-L[0-9]{3}", spec))
        catalog_ids = {c["code"] for c in catalog["codes"] if c.get("series") == "lint"}
        missing_in_catalog = sorted(spec_ids - catalog_ids)
        missing_in_spec = sorted(catalog_ids - spec_ids)
        self.assertFalse(
            missing_in_catalog,
            f"SPEC lint IDs missing from error-codes.json: {missing_in_catalog}",
        )
        self.assertFalse(
            missing_in_spec,
            f"error-codes.json lint IDs missing from SPEC: {missing_in_spec}",
        )
        self.assertGreaterEqual(len(catalog_ids), 1)

    def test_lint_fail_goldens_reference_existing_rules(self) -> None:
        catalog = json.loads((ROOT / "docs" / "error-codes.json").read_text(encoding="utf-8"))
        known = {c["code"] for c in catalog["codes"]}
        goldens = list((ROOT / "examples" / "lint-fail").glob("*.expected.json"))
        self.assertGreaterEqual(len(goldens), 1)
        for path in goldens:
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                diags = data.get("diagnostics") or []
                self.assertTrue(diags, f"{path.name} has no diagnostics")
                for diag in diags:
                    code = diag.get("code")
                    self.assertIn(code, known, f"{path.name} references unknown code {code}")


if __name__ == "__main__":
    unittest.main()
