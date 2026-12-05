"""Lint-code catalog and example depth for LAYERS / SPLIT / PROVENANCE (L148–L153).

Offline only. No network, no model calls, no billing.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from avpl import api

ROOT = Path(__file__).resolve().parent.parent

STILL = """\
KIND: still
TARGET: grok-imagine-still
PROJECT: harbor-short
SUBJECT: @mira, a woman in her thirties, seated by a window at dusk, facing the viewer
DETAILS: closed charcoal wool coat. One person only, framed from the waist up.
SETTING: a quiet room with a tall window and a plain wall behind her
COMPOSITION: medium shot | eye-level | front view | 50mm-feel | @mira sharp
LIGHT: soft dusk light from the window, gentle shadows
COLOR: charcoal coat, cool blue-grey wall
KEEP: @mira.look | closed coat
AVOID: extra people => only @mira in frame
"""

VIDEO = """\
KIND: video
TARGET: grok-imagine-video-builtin
DURATION: 4s
PROJECT: harbor-short
FRAME: camera POV
START: file=mira-wharf-start.jpg | @mira sits by a window at dusk, facing the viewer
END: stopping pose | @mira still, facing the viewer
MOVER 1: @mira | breathe | in place | slight | 0.0-4.0s slow | end: sits still, facing the viewer
CAMERA: static | locked medium shot, does not move or zoom | none | hold
HOLD: last 1.0s | @mira still, facing the viewer
KEEP: @mira.look | closed coat | subjects stay the same size in frame
AVOID: extra people => only @mira in frame
"""


def _lint(extra: str, base: str = STILL):
    return api.lint(base + extra, config={}, root=ROOT)


def _codes(extra: str, base: str = STILL) -> list[str]:
    return [d["code"] for d in _lint(extra, base).data["diagnostics"]]


def _messages(extra: str, base: str = STILL) -> list[str]:
    return [d["message"] for d in _lint(extra, base).data["diagnostics"]]


class LintCatalogTests(unittest.TestCase):
    def test_l148_every_order_problem(self) -> None:
        cases = [
            ("LAYERS: file=a.png | motion: x=sway\n", "no order"),
            ("LAYERS: file=a.png | order: a, b, a\n", "more than once"),
            ("LAYERS: file=a.png | order: a, 9bad\n", "not a valid layer id"),
            ("LAYERS: file=a.png | order: a, file\n", "reserved"),
            ("LAYERS: order: a, b\nLAYERS: order: c, d\n", "more than one LAYERS"),
        ]
        for extra, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assertEqual(_codes(extra), ["AVPL-L148"], extra)
                self.assertTrue(any(fragment in m for m in _messages(extra)), _messages(extra))
        self.assertNotIn("AVPL-L150", _codes("LAYERS: file=a.png | motion: x=sway\n"))

    def test_l148_film_header_layers_and_split(self) -> None:
        film = "LAYERS: file=a.png | order: a, b\nSPLIT: a | order: x, y\n\nCLIP: 1\n" + STILL
        codes = [d["code"] for d in api.lint(film, config={}, root=ROOT).data["diagnostics"]]
        self.assertEqual(codes.count("AVPL-L148"), 2)

    def test_l149_every_split_problem(self) -> None:
        cases = [
            ("LAYERS: file=a.png | order: a, b\nSPLIT: z | order: x, y\n", "is not a layer in this clip"),
            ("LAYERS: file=a.png | order: a, b\nSPLIT: a | order: x, y\nSPLIT: a | order: p, q\n", "was already split"),
            ("LAYERS: file=a.png | order: a, b\nSPLIT: a | order: b, y\n", "reuses layer ids"),
            ("LAYERS: file=a.png | order: a, b\nSPLIT: a\n", "no order"),
            ("LAYERS: file=a.png | order: a, b\nSPLIT: order: x, y\n", "does not name"),
            ("SPLIT: a | order: x, y\n", "needs a LAYERS line"),
        ]
        for extra, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assertEqual(_codes(extra), ["AVPL-L149"], extra)
                self.assertTrue(any(fragment in m for m in _messages(extra)), _messages(extra))

    def test_l150_malformed_and_unknown_motion(self) -> None:
        self.assertEqual(_codes("LAYERS: file=a.png | order: a, b | motion: z=sway\n"), ["AVPL-L150"])
        self.assertTrue(any("not a layer" in m for m in _messages(
            "LAYERS: file=a.png | order: a, b | motion: z=sway\n")))
        self.assertEqual(_codes("LAYERS: file=a.png | order: a, b | motion: oops\n"), ["AVPL-L150"])
        self.assertTrue(any("not layer=motion" in m for m in _messages(
            "LAYERS: file=a.png | order: a, b | motion: oops\n")))
        self.assertEqual(_codes(
            "LAYERS: file=a.png | order: a, b\nSPLIT: a | order: x, y | motion: zzz=drift\n"),
            ["AVPL-L150"])

    def test_l152_incomplete_records(self) -> None:
        cases = [
            ("PROVENANCE: generator: x | prompt_ref: p.txt\n", "no file="),
            ("PROVENANCE: file=a.png | prompt_ref: p.txt\n", "no generator"),
            ("PROVENANCE: file=a.png | generator: x\n", "neither prompt_ref"),
            (
                "PROVENANCE: file=a.png | generator: x | prompt_ref: p.txt\n"
                "PROVENANCE: file=a.png | generator: x | prompt_ref: q.txt\n",
                "appears twice",
            ),
        ]
        for extra, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assertEqual(_codes(extra), ["AVPL-L152"], extra)
                self.assertTrue(any(fragment in m for m in _messages(extra)), _messages(extra))

    def test_l152_every_nonportable_path_shape(self) -> None:
        cases = [
            ("~/p.txt", "home-relative path"),
            ("/tmp/p.txt", "absolute path"),
            (r"C:\work\p.txt", "Windows drive path"),
            (r"\\server\share\p.txt", "network (UNC) path"),
            (r"prompts\p.txt", "uses backslashes"),
            ("../p.txt", "climbs out"),
        ]
        for path, fragment in cases:
            extra = f"PROVENANCE: file=a.png | generator: x | prompt_ref: {path}\n"
            with self.subTest(path=path):
                self.assertEqual(_codes(extra), ["AVPL-L152"], extra)
                msgs = _messages(extra)
                self.assertTrue(any(fragment in m for m in msgs), msgs)
                # Messages quote the path; they must not use Python-repr doubling.
                self.assertFalse(any((chr(92) * 4) in m for m in msgs), msgs)


class LayerExampleTests(unittest.TestCase):
    SRC = ROOT / "examples" / "14-still-layer-plan.avpl"

    def test_example_lints_clean_and_explain_matches_build(self) -> None:
        linted = api.lint(self.SRC, source="examples/14-still-layer-plan.avpl", root=ROOT, config={})
        self.assertTrue(linted.ok)
        self.assertEqual(linted.data["counts"], {"error": 0, "warning": 0, "info": 0})
        built = api.build(self.SRC, source="examples/14-still-layer-plan.avpl", root=ROOT, config={})
        explained = api.explain(self.SRC, source="examples/14-still-layer-plan.avpl", root=ROOT, config={})
        self.assertEqual(built.data["layers"], explained.data["layers"])
        self.assertEqual(built.data["provenance"], explained.data["provenance"])

    def test_example_stack_is_back_to_front_and_prompt_is_plain(self) -> None:
        plain = api.build(STILL, config={}, root=ROOT)
        planned = api.build(self.SRC, source="examples/14-still-layer-plan.avpl", root=ROOT, config={})
        plan = planned.data["layers"]["clips"][0]
        self.assertEqual(plan["order_direction"], "back-to-front")
        self.assertEqual(plan["order"][0], "background")
        self.assertEqual(plan["order"][-1], "front_hair")
        self.assertEqual(plan["stack"][-1], "front_hair")
        self.assertIn("eyes", plan["order"])
        self.assertNotIn("eyes", plan["stack"])  # split in place into sclera, iris, lashes
        self.assertEqual(plan["stack"][plan["stack"].index("mouth") + 1: plan["stack"].index("front_hair")],
                         ["sclera", "iris", "lashes"])
        prompt = planned.data["prompt"]
        for banned in ("back-to-front", "LAYERS", "SPLIT", "PROVENANCE", "local compositor",
                       "parallax_slow", "front_hair"):
            self.assertNotIn(banned, prompt)
        rec = planned.data["provenance"]["records"][0]
        self.assertEqual(rec["file"], "verse2-idle.png")
        self.assertEqual(rec["generator"], "grok-imagine")
        self.assertIn("Ming-Image", planned.data["layers"]["attribution"])
        self.assertIn("Scenario", planned.data["provenance"]["attribution"])

    def test_layers_on_a_video_clip_do_not_change_the_prompt(self) -> None:
        extra = (
            "LAYERS: file=mira-wharf-start.jpg | order: background, body, front_hair "
            "| motion: front_hair=sway, background=parallax-slow\n"
            "PROVENANCE: file=mira-wharf-start.jpg | generator: grok-imagine | prompt_ref: prompts/mira.txt\n"
        )
        plain = api.build(VIDEO, config={}, root=ROOT)
        planned = api.build(VIDEO + extra, config={}, root=ROOT)
        self.assertTrue(planned.ok)
        self.assertEqual(plain.data["prompt"], planned.data["prompt"])
        self.assertEqual(planned.data["layers"]["clips"][0]["stack"],
                         ["background", "body", "front_hair"])
        self.assertEqual(planned.data["layers"]["order_direction"], "back-to-front")
        self.assertTrue(any("Not compiled into the prompt" in n for n in planned.data["notes"]))


if __name__ == "__main__":
    unittest.main()
