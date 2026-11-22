"""MCRF support (Multi-Character Reference Fidelity Protocol v1.0, Community Edition).

Credit: Cmdr. Gloval (The Pod Discord, Prompting-general, message 1554167223810261214).
MCRF helps but does not guarantee consistency; these tests pin AVPL's behavior only.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from avpl import api, mcrf
from avpl.errors import UsageError

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = (ROOT / "examples" / "13-still-mcrf-crew.avpl").read_text(encoding="utf-8")

VIDEO = """KIND: video
TARGET: grok-imagine-video-builtin
DURATION: 5s
PROJECT: drill-yard
FRAME: camera POV
CHARACTERS: @cadet @guard
FIDELITY: {mode}
START: file=yard-drill-start.jpg | @cadet faces the post at screen-right, @guard behind at screen-left
END: stopping pose | @cadet and @guard still, facing screen-right
CAMERA: static | locked wide, does not move or zoom | none | hold
HOLD: last 2s | @cadet and @guard still
KEEP: the practice post stays upright
"""


def codes(result) -> list[str]:
    return [d["code"] for d in result.diagnostics]


class CompactTests(unittest.TestCase):
    def test_compact_length_and_wording(self) -> None:
        for kind in ("still", "video"):
            text = mcrf.compact_directive(kind)
            self.assertTrue(400 <= len(text) <= 600, len(text))
            self.assertNotRegex(text.lower(), r"\b(do not|don't|never|no)\b")

    def test_roster_lock_and_output(self) -> None:
        r = api.build(EXAMPLE, config={})
        self.assertTrue(r.ok)
        prompt = r.data["prompt"]
        self.assertIn("Roster lock: this image shows exactly four characters, each once and as themselves. "
                      "(1) the tall captain in the navy jacket: navy jacket with red trim", prompt)
        self.assertIn("size: tallest of the crew", prompt)
        self.assertIn(mcrf.compact_directive("still"), prompt)
        out = r.data["mcrf"]
        self.assertEqual(out["mode"], "compact")
        self.assertEqual(out["clips"][0]["count"], 4)
        self.assertEqual([c["id"] for c in out["clips"][0]["roster"]], ["captain", "engineer", "medic", "drone"])
        self.assertGreaterEqual(len(out["clips"][0]["checklist"]), 8)
        self.assertIn("Cmdr. Gloval", out["attribution"])
        self.assertIn("does not guarantee", out["disclaimer"])

    def test_explain_has_checklist_and_rules(self) -> None:
        r = api.explain(EXAMPLE, config={})
        self.assertIn("mcrf", r.data)
        rules = {rule for line in r.data["clips"][0]["lines"] for rule in line["rules"]}
        self.assertTrue({"MCRF.roster-lock", "MCRF.compact"} <= rules)

    def test_off_by_default(self) -> None:
        text = EXAMPLE.replace("FIDELITY: mcrf | count: 4\n", "")
        r = api.build(text, config={})
        self.assertNotIn("mcrf", r.data)
        self.assertNotIn("Roster lock", r.data["prompt"])

    def test_unknown_mode(self) -> None:
        self.assertIn("AVPL-L120", codes(api.lint(EXAMPLE.replace("FIDELITY: mcrf", "FIDELITY: mcfr"), config={})))


class FullAndCapTests(unittest.TestCase):
    def test_full_text_is_section_two(self) -> None:
        text = mcrf.full_text(ROOT)
        self.assertTrue(text.startswith("MULTI-CHARACTER REFERENCE FIDELITY PROTOCOL (MCRF):"))
        self.assertIn("CHARACTER ROSTER LOCK", text)
        self.assertTrue(text.endswith("Do not sacrifice individual identity for collective visual convenience."))
        self.assertNotIn("Stage One", text)

    def test_full_on_video_hits_the_hard_cap(self) -> None:
        r = api.build(VIDEO.format(mode="mcrf-full"), config={})
        self.assertIn("AVPL-L137", codes(r))
        self.assertFalse(r.ok)

    def test_compact_on_video_fits(self) -> None:
        r = api.build(VIDEO.format(mode="mcrf"), config={})
        self.assertNotIn("AVPL-L137", codes(r))
        self.assertIn("Roster lock: this shot shows exactly two characters", r.data["prompt"])

    def test_full_on_still_fits_under_8000(self) -> None:
        r = api.build(EXAMPLE.replace("FIDELITY: mcrf |", "FIDELITY: mcrf-full |"), config={})
        self.assertNotIn("AVPL-L137", codes(r))
        self.assertIn("CHARACTER ROSTER LOCK", r.data["prompt"])
        self.assertEqual(r.data["mcrf"]["mode"], "full")


class StageTests(unittest.TestCase):
    def test_stages(self) -> None:
        comp = api.build(EXAMPLE, config={}, mcrf_stage="composition")
        refine = api.build(EXAMPLE, config={}, mcrf_stage="refine")
        self.assertIn(mcrf.stage_directive("composition"), comp.data["prompt"])
        self.assertIn(mcrf.stage_directive("refine"), refine.data["prompt"])
        self.assertEqual(refine.data["mcrf"]["stage"], "refine")

    def test_stage_output_matches_schemas(self) -> None:
        from avpl.validate import validate

        for fn, name in ((api.build, "build"), (api.explain, "explain")):
            data = fn(EXAMPLE, config={}, mcrf_stage="refine").to_dict()
            schema = json.loads((ROOT / "schemas" / f"{name}-result.schema.json").read_text(encoding="utf-8"))
            self.assertEqual(validate(data, schema), [], name)

    def test_stage_turns_mcrf_on(self) -> None:
        text = EXAMPLE.replace("FIDELITY: mcrf | count: 4\n", "")
        r = api.build(text, config={}, mcrf_stage="composition")
        self.assertIn("Roster lock", r.data["prompt"])

    def test_stage_rejected_on_video_and_bad_value(self) -> None:
        with self.assertRaises(UsageError) as ctx:
            api.build(VIDEO.format(mode="mcrf"), config={}, mcrf_stage="refine")
        self.assertEqual(ctx.exception.code, "AVPL-U008")
        with self.assertRaises(UsageError):
            api.build(EXAMPLE, config={}, mcrf_stage="polish")

    def test_cli_flag(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "avpl", "build", "examples/13-still-mcrf-crew.avpl", "--json",
             "--mcrf-stage", "composition", "--root", str(ROOT)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["mcrf"]["stage"], "composition")


class LintTests(unittest.TestCase):
    def test_fixtures(self) -> None:
        for name, code in (("bad-l144-mcrf-no-signature", "AVPL-L144"),
                           ("bad-l145-mcrf-lookalike", "AVPL-L145"),
                           ("bad-l146-mcrf-count", "AVPL-L146")):
            with self.subTest(name=name):
                text = (ROOT / "examples" / "lint-fail" / f"{name}.avpl").read_text(encoding="utf-8")
                self.assertEqual(codes(api.lint(text, config={})), [code])

    def test_referenced_but_not_listed(self) -> None:
        text = EXAMPLE.replace("CHARACTERS: @captain @engineer @medic @drone", "CHARACTERS: @captain @engineer @medic")
        text = text.replace("FIDELITY: mcrf | count: 4", "FIDELITY: mcrf")
        self.assertIn("AVPL-L146", codes(api.lint(text, config={})))

    def test_rules_quiet_without_mcrf(self) -> None:
        text = (ROOT / "examples" / "lint-fail" / "bad-l145-mcrf-lookalike.avpl").read_text(encoding="utf-8")
        self.assertEqual(codes(api.lint(text.replace("FIDELITY: mcrf\n", ""), config={})), [])

    def test_stated_count(self) -> None:
        self.assertEqual(mcrf.stated_count("a portrait of four crew members"), 4)
        self.assertEqual(mcrf.stated_count("3 adventurers at a campfire"), 3)
        self.assertIsNone(mcrf.stated_count("a lantern on a table"))


if __name__ == "__main__":
    unittest.main()
