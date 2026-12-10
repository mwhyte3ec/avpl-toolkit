"""AVPL-L156: a gentle hint for marked pose and garment-length terms that are not in the vocabulary."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from avpl import api, reference_terms
from avpl.data import load_repo

ROOT = Path(__file__).resolve().parents[1]

STILL = (
    "KIND: still\nTARGET: grok-imagine-still\nPROJECT: harbor-short\n"
    "SUBJECT: @mira, a woman in her thirties with dark hair tied back, seated by a window at dusk, facing the viewer\n"
    "DETAILS: {details}\n"
    "SETTING: a quiet room with a tall window and a plain wall behind her\n"
    "COMPOSITION: medium shot | eye-level | front view | 50mm-feel | @mira sharp\n"
    "LIGHT: soft dusk light from the window, gentle shadows\n"
    "COLOR: charcoal coat, dull-green scarf, cool blue-grey wall\n"
    "KEEP: @mira.look | closed coat\nAVOID: extra people => only @mira in frame\n"
)


def l156(details: str):
    result = api.lint(STILL.format(details=details), config={}, root=ROOT)
    return result, [d for d in result.diagnostics if d["code"] == "AVPL-L156"]


class FindUnknownTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vocab = load_repo(None).vocab

    def test_every_known_id_and_alias_is_accepted(self) -> None:
        for group, marker in (("poses", "pose"), ("garment_lengths", "hem")):
            for term in self.vocab.groups[group]:
                for name in (term["id"], *term.get("aliases", [])):
                    with self.subTest(group=group, name=name):
                        self.assertEqual(reference_terms.find_unknown(f"{marker}: {name}", self.vocab), [])

    def test_spacing_case_and_hyphen_do_not_matter(self) -> None:
        for text in ("Pose: HEEL  sit", "pose: heel-sit", "pose: heel_sit", "pose: lying (knees up)"):
            with self.subTest(text=text):
                self.assertEqual(reference_terms.find_unknown(text, self.vocab), [])

    def test_unknown_term_is_reported_with_suggestions(self) -> None:
        (hit,) = reference_terms.find_unknown("pose: heel sat", self.vocab)
        self.assertEqual(hit.group, "poses")
        self.assertFalse(hit.known)
        self.assertIn("heel-sit", hit.suggestions)

    def test_unknown_length_names_the_group(self) -> None:
        (hit,) = reference_terms.find_unknown("skirt length: ultra short", self.vocab)
        self.assertEqual(hit.group, "garment_lengths")

    def test_phrase_stops_at_a_stop_word_and_a_comma(self) -> None:
        self.assertEqual(reference_terms.find_unknown("pose: heel sit while facing left", self.vocab), [])
        (hit,) = reference_terms.find_unknown("pose: cross legged on the floor, calm", self.vocab)
        self.assertEqual(hit.raw, "cross legged")

    def test_unmarked_prose_and_stopping_pose_are_never_checked(self) -> None:
        for text in ("a red dress, a loose skirt, a odd pose", "stopping pose: still", "END: stopping pose | @a still"):
            with self.subTest(text=text):
                self.assertEqual(reference_terms.find_unknown(text, self.vocab), [])

    def test_missing_vocab_files_stay_silent(self) -> None:
        from avpl.vocab import Vocab

        self.assertEqual(reference_terms.find_unknown("pose: anything", Vocab({})), [])


class LintTests(unittest.TestCase):
    def test_unknown_pose_is_an_info_hint_that_does_not_fail(self) -> None:
        result, hits = l156("closed coat; pose: cross legged. One person only")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "info")
        self.assertEqual(hits[0]["confidence"], "heuristic")
        self.assertTrue(result.ok)
        self.assertEqual(result.data["counts"]["error"], 0)

    def test_known_terms_and_plain_prose_raise_nothing(self) -> None:
        for details in ("closed coat; pose: heel sit", "closed coat; hem: tea", "a red dress and a midi skirt"):
            with self.subTest(details=details):
                self.assertEqual(l156(details)[1], [])

    def test_unknown_length_hint(self) -> None:
        _, hits = l156("closed coat; hem: ankle brushing")
        self.assertEqual(len(hits), 1)
        self.assertIn("garment_lengths", hits[0]["message"])

    def test_hint_does_not_change_the_compiled_prompt(self) -> None:
        plain = api.build(STILL.format(details="closed coat"), config={}, root=ROOT)
        marked = api.build(STILL.format(details="closed coat; pose: cross legged"), config={}, root=ROOT)
        self.assertEqual(plain.exit_code, marked.exit_code)
        self.assertEqual(len(plain.prompts), len(marked.prompts))
        self.assertIn("AVPL-L156", [d["code"] for d in marked.diagnostics])
        self.assertNotIn("AVPL-L156", [d["code"] for d in plain.diagnostics])
        self.assertEqual(marked.exit_code, 0)

    def test_cli_exit_code_stays_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "avpl", "lint", "examples/lint-fail/bad-l156-unknown-pose-term.avpl", "--json"],
            cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual([d["code"] for d in data["diagnostics"]], ["AVPL-L156"])

    def test_catalog_documents_the_code(self) -> None:
        catalog = json.loads((ROOT / "docs" / "error-codes.json").read_text(encoding="utf-8"))
        entry = next(c for c in catalog["codes"] if c["code"] == "AVPL-L156")
        self.assertEqual(entry["severity"], "info")
        self.assertIn("AVPL-L156", (ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
