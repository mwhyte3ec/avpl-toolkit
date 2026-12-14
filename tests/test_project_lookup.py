"""PROJECT ids are checked before any filesystem lookup."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from avpl import api
from avpl.data import find_project, load_repo
from avpl.errors import UsageError

ROOT = Path(__file__).resolve().parents[1]


class ProjectLookupTests(unittest.TestCase):
    def test_parent_path_id_is_rejected_before_lookup(self) -> None:
        repo = load_repo(ROOT)
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            (tmp / "leaked.toml").write_text(
                'schema_version = 1\nid = "leaked"\ntitle = "Leaked sheet"\n',
                encoding="utf-8",
            )
            docs = tmp / "docs"
            docs.mkdir()
            (docs / "projects").mkdir()
            with self.assertRaises(UsageError) as ctx:
                find_project("../leaked", docs, repo)
            self.assertEqual(ctx.exception.code, "AVPL-U001")

    def test_lint_rejects_parent_path_project_id(self) -> None:
        text = "KIND: still\nTARGET: grok-imagine-still\nPROJECT: ../leaked\nSUBJECT: a lantern\n"
        with self.assertRaises(UsageError) as ctx:
            api.lint(text, config={}, root=ROOT)
        self.assertEqual(ctx.exception.code, "AVPL-U001")

    def test_valid_project_id_still_loads(self) -> None:
        result = api.lint(
            "KIND: video\nTARGET: grok-imagine-video-builtin\nDURATION: 4s\nPROJECT: drill-yard\n"
            "START: file=guard-patrol-start.jpg | @guard at the fence\n",
            config={},
            root=ROOT,
        )
        self.assertNotEqual(result.data.get("diagnostics", [{}])[0].get("code"), "AVPL-U001")


class ExplainPromptTests(unittest.TestCase):
    def test_failed_lint_nulls_explain_prompt(self) -> None:
        explained = api.explain(
            ROOT / "examples" / "lint-fail" / "bad-l137-prompt-over-max.avpl",
            config=ROOT / "examples" / "lint-fail" / "configs" / "prompt-cap-300.toml",
            root=ROOT,
        )
        self.assertFalse(explained.ok)
        self.assertIsNone(explained.data["clips"][0]["prompt"])


if __name__ == "__main__":
    unittest.main()
