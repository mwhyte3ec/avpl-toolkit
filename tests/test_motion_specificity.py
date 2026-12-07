"""Motion-specificity levels: resolve, compile trim, and AVPL-L154/L155."""

from __future__ import annotations

import unittest

from avpl import api
from avpl.motion_specificity import (
    DEFAULT_LIMITS,
    direction_for_level,
    limits_for,
    measure_prose,
    normalize_level,
    parse_level_text,
)
from avpl.parser import parse_text

LITE = "openrouter-grok-imagine-video-1.5-lite"
KLING = "kling-v3.0-pro-reference"
STILL = "grok-imagine-still"
BUILTIN = "grok-imagine-video-builtin"


def video(*lines: str, target: str = LITE, extra_header: tuple[str, ...] = ()) -> str:
    head = ["KIND: video", f"TARGET: {target}", "DURATION: 4s", *extra_header]
    return "\n".join(head + list(lines)) + "\n"


BASE = [
    "FRAME: camera POV",
    "START: file=yard-start.jpg | a guard at the fence, screen-left",
    "END: stopping pose | the guard stopped at the gate, still facing screen-right",
    "MOVER 1: the guard | walk | screen-left -> screen-right | four paces | 0.0-3.0s steady | end: stops, still facing screen-right",
    "CAMERA: static | locked wide, does not move or zoom | none | hold",
    "HOLD: last 1.0s | the guard still",
    "KEEP: the fence line stays straight",
    "AVOID: extra people => only the guard in frame",
]

# Step-by-step direction (beats and time cues in prose, not only the timing field).
CHOREO_MOVER = (
    "MOVER 1: the monk | cast | a gold-white beam surges from open palms across the dark plain, "
    "then slams into the line of four shields, then the shields crack in bursts of light, "
    "then the four figures stay in their line and are pushed slightly back, they do not advance, "
    "then dawn glow brightens along the beam | across the plain | 0.0-3.5s | "
    "end: beam held, dawn at the far end"
)


def codes(text: str, **kw) -> list[str]:  # noqa: ANN003
    kw.setdefault("config", {})
    return [d["code"] for d in api.lint(text, **kw).diagnostics]


def prompt(text: str, **kw) -> str:
    kw.setdefault("config", {})
    result = api.build(text, **kw)
    assert result.data.get("ok"), result.data.get("diagnostics")
    return result.data["prompt"]


def level_of(text: str, **kw) -> str | None:
    kw.setdefault("config", {})
    return api.build(text, **kw).data["clips"][0].get("motion_specificity")


class NormalizeTests(unittest.TestCase):
    def test_aliases(self) -> None:
        self.assertEqual(normalize_level("LOOSE"), "loose")
        self.assertEqual(normalize_level("keywords"), "loose")
        self.assertEqual(normalize_level("guided"), "guided")
        self.assertEqual(normalize_level("full"), "choreographed")
        self.assertEqual(normalize_level("step-by-step"), "choreographed")
        self.assertIsNone(normalize_level("  "))
        with self.assertRaises(ValueError):
            normalize_level("rave")

    def test_parse_level_text(self) -> None:
        self.assertEqual(parse_level_text("level=loose"), ("loose", None))
        self.assertEqual(parse_level_text("wild"), (None, "wild"))


class MeasureTests(unittest.TestCase):
    def test_plain_path_is_one_beat(self) -> None:
        meas = measure_prose("walk, screen-left -> screen-right")
        self.assertEqual(meas["beats"], 1)
        self.assertEqual(meas["time_spans"], 0)

    def test_then_chain(self) -> None:
        meas = measure_prose("raises fists then steps in then fires a beam")
        self.assertEqual(meas["beats"], 3)

    def test_direction_for_level(self) -> None:
        text = (
            "screen-left -> screen-right along the wharf, two steps then a short settle"
        )
        self.assertEqual(
            direction_for_level(text, "loose"),
            "screen-left -> screen-right along the wharf",
        )
        self.assertEqual(direction_for_level(text, "choreographed"), text)
        chain = "raises fists then steps in then fires a beam"
        self.assertEqual(direction_for_level(chain, "loose"), "raises fists")
        self.assertEqual(
            direction_for_level(chain, "guided"),
            "raises fists, then fires a beam",
        )

    def test_default_limits_contain_all_levels(self) -> None:
        for name in ("loose", "guided", "choreographed"):
            caps = limits_for(name)
            self.assertEqual(caps, DEFAULT_LIMITS[name])
            self.assertTrue({"max_beats", "max_time_spans", "max_clauses", "max_motion_words"} <= caps.keys())


class DefaultLevelTests(unittest.TestCase):
    def test_lite_and_builtin_default_loose(self) -> None:
        self.assertEqual(level_of(video(*BASE, target=LITE)), "loose")
        self.assertEqual(level_of(video(*BASE, target=BUILTIN)), "loose")

    def test_still_is_n_a(self) -> None:
        text = (
            "KIND: still\nTARGET: grok-imagine-still\n"
            "SUBJECT: a copper lantern on a wet stone wall\n"
            "SETTING: night harbor\n"
        )
        result = api.build(text, config={})
        self.assertTrue(result.data["ok"])
        self.assertIsNone(result.data["clips"][0]["motion_specificity"])

    def test_clip_overrides_profile(self) -> None:
        lines = list(BASE) + ["MOTION_SPECIFICITY: choreographed"]
        self.assertEqual(level_of(video(*lines)), "choreographed")

    def test_config_overrides_profile(self) -> None:
        self.assertEqual(
            level_of(video(*BASE), config={"schema_version": 1, "motion_specificity": "guided"}),
            "guided",
        )

    def test_header_overrides_config(self) -> None:
        text = video(*BASE, extra_header=("MOTION_SPECIFICITY: choreographed",))
        self.assertEqual(
            level_of(text, config={"schema_version": 1, "motion_specificity": "loose"}),
            "choreographed",
        )


class CompileTrimTests(unittest.TestCase):
    def test_loose_drops_span_and_end_and_then_clause(self) -> None:
        text = video(*BASE)
        out = prompt(text)
        self.assertIn("walks from screen-left to screen-right", out)
        self.assertIn("four paces", out)
        self.assertIn("steady", out)
        self.assertNotIn("over the first 3", out)
        self.assertNotIn("then stops", out)
        # Stopping pose still comes from END / HOLD.
        self.assertIn("End on a held stopping pose", out)
        self.assertIn("still facing screen-right", out)

    def test_guided_keeps_end_drops_span(self) -> None:
        text = video(*BASE, extra_header=("MOTION_SPECIFICITY: guided",))
        out = prompt(text)
        self.assertIn("then stops, still facing screen-right", out)
        self.assertNotIn("over the first 3", out)

    def test_choreographed_keeps_span_and_end(self) -> None:
        text = video(*BASE, extra_header=("MOTION_SPECIFICITY: choreographed",))
        out = prompt(text)
        self.assertIn("over the first 3", out)
        self.assertIn("then stops, still facing screen-right", out)

    def test_three_levels_differ_on_step_chain(self) -> None:
        def at(level: str) -> str:
            lines = [ln if not ln.startswith("MOVER") else CHOREO_MOVER for ln in BASE]
            lines.append(f"MOTION_SPECIFICITY: {level}")
            return prompt(video(*lines, target=BUILTIN))

        loose, guided, full = at("loose"), at("guided"), at("choreographed")
        self.assertIn("beam surges from open palms", loose)
        self.assertNotIn("then slams", loose)
        self.assertNotIn("then dawn glow", loose)
        self.assertNotIn("over the first", loose)
        self.assertIn("then dawn glow brightens along the beam", guided)
        self.assertNotIn("then slams", guided)
        self.assertIn("then slams into the line", full)
        self.assertIn("then the shields crack", full)
        self.assertIn("over the first 3.5", full)
        self.assertLess(len(loose), len(guided))
        self.assertLess(len(guided), len(full))


class LintTests(unittest.TestCase):
    def test_simple_clip_does_not_warn_at_loose(self) -> None:
        self.assertNotIn("AVPL-L154", codes(video(*BASE)))
        self.assertEqual(codes(video(*BASE)), [])

    def test_step_chain_warns_at_loose(self) -> None:
        lines = [ln if not ln.startswith("MOVER") else CHOREO_MOVER for ln in BASE]
        diags = api.lint(video(*lines), config={}).diagnostics
        hit = [d for d in diags if d["code"] == "AVPL-L154"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["severity"], "warning")
        self.assertIn("loose", hit[0]["message"])

    def test_step_chain_clean_at_choreographed(self) -> None:
        lines = [ln if not ln.startswith("MOVER") else CHOREO_MOVER for ln in BASE]
        lines.append("MOTION_SPECIFICITY: choreographed")
        self.assertNotIn("AVPL-L154", codes(video(*lines)))

    def test_invalid_level_is_l155(self) -> None:
        lines = list(BASE) + ["MOTION_SPECIFICITY: rave"]
        result = api.lint(video(*lines), config={})
        hit = [d for d in result.diagnostics if d["code"] == "AVPL-L155"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["severity"], "error")
        self.assertFalse(result.data["ok"])

    def test_config_caps_can_tighten(self) -> None:
        cfg = {
            "schema_version": 1,
            "motion_specificity_limits": {"loose": {"max_motion_words": 3}},
        }
        # BASE direction + action is more than 3 words.
        self.assertIn("AVPL-L154", codes(video(*BASE), config=cfg))

    def test_scene_scoped_line_applies_to_following_clips(self) -> None:
        text = """KIND: video
TARGET: openrouter-grok-imagine-video-1.5-lite
DURATION: 4s
FRAME: camera POV

SCENE: 1 | Dawn
MOTION_SPECIFICITY: choreographed
CLIP: 1
START: file=a.jpg | a figure on a dark plain
END: stopping pose | the figure still
MOVER 1: the figure | stand | in place | none | 0.0-3.0s | end: still
CAMERA: static | locked wide, does not move or zoom | none | hold
HOLD: last 1.0s | still
KEEP: the ground stays dark
AVOID: extra people => only the figure in frame
"""
        result = api.build(text, config={})
        self.assertTrue(result.data["ok"], result.data.get("diagnostics"))
        self.assertEqual(result.data["clips"][0]["motion_specificity"], "choreographed")
        self.assertIn("over the first 3", result.data["clips"][0]["prompt"])
        doc = parse_text(text, "scene.avpl")
        self.assertTrue(doc.is_film)
        stmt = doc.clips[0].get("MOTION_SPECIFICITY")
        self.assertIsNotNone(stmt)
        self.assertIn(stmt, doc.clips[0].header)
        self.assertNotIn(stmt, doc.header)


if __name__ == "__main__":
    unittest.main()
