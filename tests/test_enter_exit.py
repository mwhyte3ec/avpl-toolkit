"""ENTER / EXIT (DECISIONS A2): parsing, sides, compile wording, and AVPL-L141..L143."""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api
from avpl.staging import moment_words, normalize_side

ROOT = Path(__file__).resolve().parent.parent

BASE = """KIND: video
TARGET: grok-imagine-video-builtin
DURATION: 5s
PROJECT: drill-yard
FRAME: camera POV
START: file=yard-drill-start.jpg | @cadet faces the post at screen-right
END: stopping pose | @cadet and @guard still, facing screen-right
CAMERA: static | locked wide, does not move or zoom | none | hold
HOLD: last 1.5s | @cadet still
KEEP: the practice post stays upright
{extra}
"""


def build(extra: str):
    return api.build(BASE.format(extra=extra), config={})


def codes(result) -> list[str]:
    return [d["code"] for d in result.diagnostics]


class SideTests(unittest.TestCase):
    def test_viewer_relative_mapping(self) -> None:
        self.assertEqual(normalize_side("screen-left"), ("screen-left", None))
        self.assertEqual(normalize_side("off-right"), ("screen-right", None))
        self.assertEqual(normalize_side("stage-right"), ("screen-left", "stage-right"))
        self.assertEqual(normalize_side("enter stage-left from off screen"), ("screen-right", "stage-left"))
        self.assertEqual(normalize_side("behind the camera"), ("behind-camera", None))
        self.assertEqual(normalize_side("sideways"), (None, None))

    def test_moment_words(self) -> None:
        self.assertEqual(moment_words(1.0), "at about one second")
        self.assertEqual(moment_words(2.5), "at about two and a half seconds")
        self.assertEqual(moment_words(0.5), "at about half a second")
        self.assertEqual(moment_words(1.2), "at about 1.2 seconds")


class CompileTests(unittest.TestCase):
    def test_portal_wording(self) -> None:
        r = build("ENTER: @guard | from=screen-left | via=portal | at=1.0s | end: the ring closes and is gone")
        prompt = r.data["clips"][0]["prompt"]
        self.assertIn("At about one second a ring of light opens at frame left and the tall guard in the "
                      "blue surcoat steps through, then the ring closes and is gone.", prompt)
        self.assertNotIn("AVPL-L142", codes(r))

    def test_default_walk_and_stage_direction(self) -> None:
        r = build("ENTER: @guard | enter stage-right from off screen")
        self.assertIn("The tall guard in the blue surcoat walks into frame from frame left.", r.data["clips"][0]["prompt"])
        diag = [d for d in r.diagnostics if d["code"] == "AVPL-L143"]
        self.assertEqual(len(diag), 1)
        self.assertEqual(diag[0]["severity"], "info")

    def test_exit(self) -> None:
        r = build("EXIT: @guard | to=screen-right | via=teleport | at=3s | end: the flash fades at once")
        self.assertIn("At about three seconds the tall guard in the blue surcoat vanishes at frame right in a "
                      "brief flash of light, then the flash fades at once.", r.data["clips"][0]["prompt"])

    def test_offscreen_side_and_starts_offscreen(self) -> None:
        r = build("OFFSCREEN: @guard | left\nENTER: @guard | via=walk | at=1s")
        prompt = r.data["clips"][0]["prompt"]
        self.assertIn("walks into frame from frame left", prompt)
        self.assertIn("starts off-screen left", prompt)
        self.assertNotIn("stays off-screen", prompt)

    def test_explain_rules(self) -> None:
        r = api.explain(BASE.format(extra="ENTER: @guard | from=stage-left | via=beam-in shimmer | end: the shimmer fades out"), config={})
        rules = {rule for seg in r.data["clips"][0]["lines"] for rule in seg["rules"]}
        self.assertTrue({"A2.enter", "A2.stage-direction-mapped"} <= rules)


class LintTests(unittest.TestCase):
    def test_effect_without_end(self) -> None:
        self.assertIn("AVPL-L142", codes(build("ENTER: @guard | from=screen-left | via=teleport")))
        self.assertNotIn("AVPL-L142", codes(build("ENTER: @guard | from=screen-left | via=run")))

    def test_unknown_via(self) -> None:
        self.assertIn("AVPL-L120", codes(build("ENTER: @guard | via=catapult")))

    def test_offscreen_mover_same_clip(self) -> None:
        mover = "MOVER 1: @guard | walk | screen-left -> the post | two paces | 0-2s | end: stands still, facing screen-right"
        self.assertIn("AVPL-L141", codes(build("OFFSCREEN: @guard | left\n" + mover)))
        self.assertNotIn("AVPL-L141", codes(build("OFFSCREEN: @guard | left\nENTER: @guard | at=0.5s\n" + mover)))

    def test_fixtures_and_example(self) -> None:
        for name, code in (("bad-l141-offscreen-no-enter", "AVPL-L141"),
                           ("bad-l142-portal-no-end", "AVPL-L142"),
                           ("bad-l143-stage-direction", "AVPL-L143")):
            text = (ROOT / "examples" / "lint-fail" / f"{name}.avpl").read_text(encoding="utf-8")
            self.assertEqual(codes(api.lint(text, config={})), [code])
        text = (ROOT / "examples" / "12-builtin-enter-exit.avpl").read_text(encoding="utf-8")
        self.assertEqual(codes(api.lint(text, config={})), [])


if __name__ == "__main__":
    unittest.main()
