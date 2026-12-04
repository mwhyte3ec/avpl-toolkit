"""Compile-wording and LOOP checks from the 2026-11-30 prompt-ledger retrospective.

Offline only. No network, no model calls, no billing.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api

ROOT = Path(__file__).resolve().parents[1]

IDLE = """\
KIND: video
TARGET: {target}
DURATION: 4s
PROJECT: drill-yard
CHARACTERS: @guard
FRAME: camera POV
START: file=guard-gate-start.jpg | @guard stands at the fence gate, 3/4-back, facing screen-right, face hidden by the helmet
END: file={end} | @guard in the starting pose, facing screen-right
{loop}MOVER 1: @guard | breathe | in place | slight | 0.0-4.0s slow | end: stands still at the gate, facing screen-right
CAMERA: static | locked medium-wide, does not move or zoom | none | hold
HOLD: last 1.0s | @guard still, facing screen-right
KEEP: the gate stays closed | subjects stay the same size in frame
AVOID: extra people => only the guard in frame
"""

PUSH = """\
KIND: video
TARGET: grok-imagine-video-builtin
DURATION: 5s
PROJECT: drill-yard
FRAME: camera POV
START: file=guard-gate-start.jpg | @guard at the gate, facing screen-right
END: stopping pose | @guard still at the gate, facing screen-right
MOVER 1: @guard | breathe | in place | slight | 0.0-5.0s slow | end: stands still at the gate, facing screen-right
CAMERA: push-in | toward @guard | small | hold
HOLD: last 1.0s | @guard still, facing screen-right
KEEP: the gate stays closed | subjects stay the same size in frame
AVOID: extra people => only the guard in frame
"""


class LoopTests(unittest.TestCase):
    def test_lite_refuses_first_last_loop(self) -> None:
        src = IDLE.format(target="openrouter-grok-imagine-video-1.5-lite", end="guard-gate-start.jpg", loop="LOOP: first-last\n")
        result = api.build(src, source="loop-lite.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertFalse(result.ok)
        codes = [d["code"] for d in result.diagnostics]
        self.assertIn("AVPL-L147", codes)
        self.assertIsNone(result.prompts[0])

    def test_builtin_start_frame_refuses_loop(self) -> None:
        src = IDLE.format(target="grok-imagine-video-builtin", end="guard-gate-start.jpg", loop="LOOP: first-last\n")
        result = api.build(src, source="loop-builtin.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertFalse(result.ok)
        self.assertIn("AVPL-L147", [d["code"] for d in result.diagnostics])
        prompt = result.prompts[0]
        # compile may still run for lint; it must not claim a last-frame pin
        if prompt:
            self.assertNotIn("use the same image as the first frame and the last frame", prompt.lower())

    def test_flf_compiles_loop_and_skips_l113(self) -> None:
        src = IDLE.format(target="grok-imagine-video-builtin-flf", end="guard-gate-start.jpg", loop="LOOP: first-last\n")
        result = api.build(src, source="loop-flf.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = result.prompts[0] or ""
        self.assertIn("seamless loop", prompt.lower())
        self.assertIn("same image as the first frame and the last frame", prompt.lower())
        self.assertNotIn("AVPL-L113", [d["code"] for d in result.diagnostics])
        self.assertNotIn("AVPL-L147", [d["code"] for d in result.diagnostics])


class WordingTests(unittest.TestCase):
    def test_identity_lock_and_face_hold_and_secondary(self) -> None:
        src = IDLE.format(target="grok-imagine-video-builtin", end="(none)", loop="")
        src = src.replace("END: file=(none)", "END: stopping pose")
        result = api.build(src, source="idle-wording.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = result.prompts[0] or ""
        self.assertIn("exactly 1 figure in frame, no new people", prompt.lower())
        self.assertIn("same wardrobe, garment length, and scale", prompt)
        self.assertIn("no new face reveal", prompt.lower())
        self.assertIn("hair, cloth, and breath", prompt.lower())
        self.assertIn("does not move or zoom", prompt.lower())

    def test_small_push_cap(self) -> None:
        result = api.build(PUSH, source="small-push.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = result.prompts[0] or ""
        self.assertIn("keep the push slight", prompt.lower())
        self.assertIn("nearly the same size", prompt.lower())

    def test_signature_compiles_when_present(self) -> None:
        # Temporary project text: reuse drill-yard via API after we only check look/lock.
        src = IDLE.format(target="grok-imagine-still", end="(none)", loop="")
        # still target with a portrait-like clip is KIND still — write a still instead
        still = """\
KIND: still
TARGET: grok-imagine-still
PROJECT: drill-yard
CHARACTERS: @guard
SUBJECT: @guard at the fence gate, body 3/4-back, face hidden by the helmet
DETAILS: long mail and a blue surcoat to mid-calf, no knee-length tunic
SETTING: a timber fence under overcast light
COMPOSITION: medium shot | three-quarter rear
KEEP: @guard.look
AVOID: extra people => only the guard in frame
"""
        result = api.build(still, source="still-lock.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = result.prompts[0] or ""
        self.assertIn("exactly 1 figure in frame, no new people", prompt.lower())
        self.assertIn("no new face reveal", prompt.lower())

    def test_inferred_roster_does_not_claim_exact_count(self) -> None:
        # No CHARACTERS key: @guard is inferred. Must not say "exactly 1 figure"
        # when other unnamed figures could be in the start frame.
        src = IDLE.format(target="grok-imagine-video-builtin", end="(none)", loop="")
        src = src.replace("CHARACTERS: @guard\n", "")
        src = src.replace("END: file=(none)", "END: stopping pose")
        result = api.build(src, source="idle-inferred.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = (result.prompts[0] or "").lower()
        self.assertNotIn("exactly 1 figure", prompt)
        self.assertIn("no new people", prompt)
        self.assertIn("same wardrobe, garment length, and scale", prompt)

    def test_wardrobe_word_hair_does_not_suppress_secondary_motion(self) -> None:
        src = IDLE.format(target="grok-imagine-video-builtin", end="(none)", loop="")
        src = src.replace("END: file=(none)", "END: stopping pose")
        result = api.build(src, source="idle-hair-word.avpl", root=ROOT, project=ROOT / "examples/projects/drill-yard.toml")
        self.assertTrue(result.ok, result.to_json())
        prompt = result.prompts[0] or ""
        # The project look may mention hair; the hold still needs micro-motion.
        self.assertIn("hair, cloth, and breath", prompt.lower())


if __name__ == "__main__":
    unittest.main()
