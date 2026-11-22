"""Every API result (ok, failing, and error-shaped) conforms to its result schema."""

from __future__ import annotations

import json
import unittest

from avpl import api
from avpl.validate import load_json, validate
from golden_support import ROOT, example_sources, lint_cases, source_name

SCHEMAS = ROOT / "schemas"


def check(test: unittest.TestCase, data: dict, schema_name: str) -> None:
    schema = load_json(SCHEMAS / schema_name)
    errors = validate(data, schema)
    test.assertFalse(errors, f"{schema_name}: {errors[:5]}")


class ResultSchemaTests(unittest.TestCase):
    def test_lint_build_explain_for_all_sources(self) -> None:
        sources = list(example_sources()) + [src for src, _g, _k in lint_cases()]
        for src in sources:
            name = source_name(src)
            with self.subTest(source=name):
                check(self, api.lint(src, source=name, config={}).to_dict(), "lint-result.schema.json")
                try:
                    built = api.build(src, source=name, config={})
                except api.UsageError:
                    continue  # data-only target; covered by the CLI tests
                check(self, built.to_dict(), "build-result.schema.json")
                check(self, api.explain(src, source=name, config={}).to_dict(), "explain-result.schema.json")

    def test_parse_failure_results(self) -> None:
        check(self, api.lint("KIND video\n").to_dict(), "lint-result.schema.json")
        check(self, api.build("KIND video\n").to_dict(), "build-result.schema.json")
        check(self, api.explain("KIND video\n").to_dict(), "explain-result.schema.json")

    def test_cli_error_shape(self) -> None:
        from avpl.cli import _error_result
        from avpl.errors import UsageError

        data = _error_result("build", UsageError("x", code="AVPL-U005"), "a.avpl")
        check(self, data, "build-result.schema.json")
        check(self, json.loads(json.dumps(data)), "lint-result.schema.json")


if __name__ == "__main__":
    unittest.main()
