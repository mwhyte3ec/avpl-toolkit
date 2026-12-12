"""AVPL-L138 for project 'never' items without a => rewrite (DECISIONS A4)."""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = (ROOT / "examples" / "lint-fail" / "bad-l138-never-no-rewrite.avpl").read_text(encoding="utf-8")


def _l138(result) -> list[dict]:
    return [d for d in result.diagnostics if d["code"] == "AVPL-L138"]


class NeverRewriteTests(unittest.TestCase):
    def test_high_sensitivity_is_error(self) -> None:
        result = api.lint(FIXTURE, config={})
        diags = _l138(result)
        self.assertEqual(len(diags), 1)
        self.assertEqual(diags[0]["severity"], "error")
        self.assertEqual(diags[0]["confidence"], "heuristic")
        self.assertIn("a weapon", diags[0]["message"])
        self.assertFalse(result.ok)

    def test_config_override(self) -> None:
        for mode, expected in (("off", None), ("info", "info"), ("warn", "warning"), ("error", "error")):
            with self.subTest(mode=mode):
                diags = _l138(api.lint(FIXTURE, config={"never_rewrite_check": mode}))
                if expected is None:
                    self.assertEqual(diags, [])
                else:
                    self.assertEqual([d["severity"] for d in diags], [expected])

    def test_other_profiles_default_to_info(self) -> None:
        text = FIXTURE.replace("TARGET: grok-imagine-video-builtin", "TARGET: grok-imagine-video-1.5")
        diags = _l138(api.lint(text, config={}))
        self.assertEqual([d["severity"] for d in diags], ["info"])

    def test_rewritten_items_are_quiet(self) -> None:
        text = FIXTURE.replace("@scout", "@cadet").replace("guard-gate-start.jpg", "yard-drill-start.jpg")
        self.assertEqual(_l138(api.lint(text, config={})), [])


if __name__ == "__main__":
    unittest.main()
