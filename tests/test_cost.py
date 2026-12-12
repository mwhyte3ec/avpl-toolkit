"""EST_COST confidence: verified (lite 720p) vs best_guess (built-in). Estimates only."""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api
from avpl.errors import UsageError

ROOT = Path(__file__).resolve().parent.parent


class CostConfidenceTests(unittest.TestCase):
    def test_builtin_best_guess(self) -> None:
        text = (ROOT / "examples" / "lint-fail" / "bad-l132-builtin-best-guess.avpl").read_text(encoding="utf-8")
        result = api.build(text, config={})
        est = result.data["cost_estimate"]
        self.assertEqual(est["confidence"], "best_guess")
        self.assertEqual(est["per_second"], 0.015)
        self.assertEqual(est["first_frame_fee"], 0.005)
        self.assertAlmostEqual(est["total"], 0.08)
        self.assertIn("50%", est["basis"])
        self.assertTrue(est["note"].startswith("Best guess"))

    def test_builtin_cap_fires(self) -> None:
        text = (ROOT / "examples" / "lint-fail" / "bad-l132-builtin-best-guess.avpl").read_text(encoding="utf-8")
        result = api.lint(text, config={}, cap=0.05, cost_cap_mode="stop")
        l132 = [d for d in result.diagnostics if d["code"] == "AVPL-L132"]
        self.assertEqual(len(l132), 1)
        self.assertIn("best guess", l132[0]["message"])
        self.assertEqual(result.data["cost_estimate"]["confidence"], "best_guess")

    def test_freeform_approval_is_rejected(self) -> None:
        text = (ROOT / "examples" / "lint-fail" / "bad-l132-over-cap.avpl").read_text(encoding="utf-8")
        with self.assertRaises(UsageError) as ctx:
            api.lint(text, config={}, cap=0.05, cost_cap_mode="stop", approval_ref="anything")
        self.assertEqual(ctx.exception.code, "AVPL-U001")

    def test_lite_verified(self) -> None:
        text = (ROOT / "examples" / "lint-fail" / "bad-l132-over-cap.avpl").read_text(encoding="utf-8")
        est = api.build(text, config={}).data["cost_estimate"]
        self.assertEqual(est["confidence"], "verified")
        self.assertNotIn("basis", est)


if __name__ == "__main__":
    unittest.main()
