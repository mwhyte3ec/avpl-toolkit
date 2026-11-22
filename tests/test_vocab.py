"""Vocab groups used by consumers (combat text generators) and their lint/compile behavior."""

from __future__ import annotations

import unittest

from avpl import api
from avpl.data import load_repo

COMBAT = ["flinch", "collapse", "cast", "kneel", "bandage", "bind", "miss"]
IMPACT_NEW = ["throw", "shove", "grapple"]

BASE = (
    "KIND: video\nTARGET: grok-imagine-video-builtin\nDURATION: 4s\nPROJECT: drill-yard\n"
    "FRAME: camera POV\nSTART: file=yard-drill-start.jpg | @cadet at the post\n"
    "END: stopping pose | @cadet still\nCAMERA: static | locked, does not move or zoom | none | hold\n"
    "HOLD: last 1s | @cadet still\nKEEP: one post\n"
    "MOVER 1: @cadet | {action} | toward the post | once | 0-1.5s | end: still\n"
)


class VocabTests(unittest.TestCase):
    def test_groups_and_ids(self) -> None:
        groups = load_repo(None).vocab.groups
        self.assertEqual({t["id"] for t in groups["combat"]}, set(COMBAT))
        impact = {t["id"] for t in groups["impact"]}
        self.assertTrue(set(IMPACT_NEW) <= impact)
        self.assertIn("bash", impact)

    def test_combat_terms_are_known_actions_without_contact_rule(self) -> None:
        for action in COMBAT:
            with self.subTest(action=action):
                codes = [d["code"] for d in api.lint(BASE.format(action=action), config={}).diagnostics]
                self.assertNotIn("AVPL-L120", codes)
                self.assertNotIn("AVPL-L139", codes)
                self.assertNotIn("AVPL-L101", codes)

    def test_new_impact_terms_need_contact(self) -> None:
        for action in IMPACT_NEW:
            with self.subTest(action=action):
                codes = [d["code"] for d in api.lint(BASE.format(action=action), config={}).diagnostics]
                self.assertIn("AVPL-L139", codes)

    def test_rendering_conjugates_once(self) -> None:
        cases = {"grapple": "grapples, closing in", "swings and misses": "swings and misses",
                 "collapse": "collapses to the ground", "kneel": "kneels to steady an ally"}
        for action, expected in cases.items():
            with self.subTest(action=action):
                prompt = api.build(BASE.format(action=action), config={}).data["clips"][0]["prompt"]
                self.assertIn(expected, prompt)


if __name__ == "__main__":
    unittest.main()
