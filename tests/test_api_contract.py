"""Pin the avpl.api result .data keys: a stable contract for 0.1.x (additive only).

Consumers read result.data as a dict. If this test fails, the change must be
additive (new optional keys only) and recorded in CHANGELOG.md and
docs/AGENTS.md; removing or renaming a key needs a new minor version.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "examples" / "10-builtin-staggered-strike.avpl").read_text(encoding="utf-8")

COMMON = ["schema_version", "ok", "source", "target", "language", "exit_hint"]
TAIL = ["diagnostics", "counts"]
LINT_CHARS = ["char_count", "char_cap", "warn_ratio", "warn_at", "char_percent", "limit_ref",
              "char_cap_source", "effective_chars", "effective_exceeded"]
CAP_KEYS = ["cap", "cost_cap_mode", "allow_over_cap", "override_available", "overridden", "cost_estimate"]

PINS = {
    "lint": COMMON + LINT_CHARS + TAIL,
    "lint_cap": COMMON + CAP_KEYS + LINT_CHARS + TAIL,
    "build": COMMON + ["prompt", "negative_prompt", "char_count", "char_budget", "frames",
                       "duration_seconds", "clips", "notes", "cost_estimate"] + TAIL,
    "explain": COMMON + ["avoid_strategy", "clips", "rewrites", "vocab_used", "profile",
                         "cost_estimate", "notes"] + TAIL,
}
BUILD_CLIP = ["clip", "target", "kind", "prompt", "negative_prompt", "char_count", "frames",
              "duration_seconds", "notes", "motion_specificity"]
DIAG_REQUIRED = {"code", "severity", "message"}
DIAG_ALLOWED = DIAG_REQUIRED | {"hint", "line", "column", "path", "clip", "confidence", "overridden"}
COST = {"currency", "total", "status", "resolution", "per_second", "formula", "note", "per_clip"}


class ApiContractTests(unittest.TestCase):
    def test_top_level_keys(self) -> None:
        results = {
            "lint": api.lint(DOC, config={}),
            "lint_cap": api.lint(DOC, config={}, cap=1.0),
            "build": api.build(DOC, config={}),
            "explain": api.explain(DOC, config={}),
        }
        for name, result in results.items():
            with self.subTest(name=name):
                self.assertIsInstance(result.data, dict)
                self.assertEqual(list(result.data), PINS[name])
                self.assertEqual(result.data["schema_version"], 1)

    def test_build_clip_keys(self) -> None:
        clip = api.build(DOC, config={}).data["clips"][0]
        self.assertEqual(list(clip), BUILD_CLIP)

    def test_cost_and_diagnostic_keys(self) -> None:
        data = api.build(DOC, config={}).data
        self.assertTrue(COST <= set(data["cost_estimate"]))
        lint = api.lint(DOC.replace("contact: 0.6s | ", ""), config={})
        self.assertTrue(lint.diagnostics)
        for diag in lint.data["diagnostics"]:
            self.assertTrue(DIAG_REQUIRED <= set(diag), diag)
            self.assertTrue(set(diag) <= DIAG_ALLOWED, diag)


if __name__ == "__main__":
    unittest.main()
