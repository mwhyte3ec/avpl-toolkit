"""Generic QA checklist, verdict catalog, and pose / garment-length vocab."""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

from avpl.data import load_repo

ROOT = Path(__file__).resolve().parents[1]

POSE_IDS = [
    "side-sit",
    "forearm-kneel",
    "seated-twist",
    "lying-knees-up",
    "wide-kneel",
    "prone-rest",
    "wide-sit",
    "on-all-fours",
    "heel-sit",
    "arms-up",
    "cross-arms",
    "one-arm-up",
    "lean-forward",
    "hands-together",
    "arms-behind",
    "leg-up",
    "torso-twist",
    "lean-down",
]

LENGTH_IDS = [
    "micro",
    "mini",
    "above-knee",
    "knee-length",
    "below-knee",
    "midi",
    "tea-length",
    "maxi",
    "floor-length",
    "high-low",
    "train",
]

VERDICT_LABELS = ["PASS", "FIX-LOCAL", "REGENERATE", "ASK"]
VERDICT_IDS = ["pass", "fix-local", "regenerate", "ask"]

# House and machine paths, personal names, and bot role names must stay out
# of the shipped tree. Chart images also stay out (terms only).
HOUSE = re.compile(
    r"C:\\Us" r"ers|/ho" r"me/mwh" r"yt|/work" r"space/spicy-refs|/work" r"space/avpl|"
    r"\bOd" r"in\b|\bLu" r"gh\b|G:" r"\\|mwh" r"yt|Story " r"Engine|Spice " r"Desk|"
    r"Art-" r"QA-Checklist|Admin\\" r"QA|Grok " r"Bot",
    re.I,
)

CREDITED = [
    "https://x.com/sodababyx/status/2128630421609177305",
    "https://x.com/sodababyx/status/2129632171463758070",
    "https://x.com/sodaladyx/status/2129633218861367306",
    "https://x.com/sodaladyx/status/2127897000968704280",
]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class QaVerdictTests(unittest.TestCase):
    def test_verdict_catalog_has_the_four_ids(self) -> None:
        data = tomllib.loads(_read("data/qa-verdicts.toml"))
        self.assertEqual(data["id"], "qa-verdicts")
        labels = [row["label"] for row in data["verdicts"]]
        ids = [row["id"] for row in data["verdicts"]]
        self.assertEqual(labels, VERDICT_LABELS)
        self.assertEqual(ids, VERDICT_IDS)
        for row in data["verdicts"]:
            self.assertTrue(row["definition"].strip())

    def test_checklist_names_the_verdicts_and_is_reviewer_neutral(self) -> None:
        text = _read("docs/QA-IMAGE-CLIP.md")
        for label in VERDICT_LABELS:
            self.assertIn(label, text)
        lower = text.lower()
        self.assertIn("a person", lower)
        self.assertIn("any bot", lower)
        self.assertNotIn("art-" "qa-checklist", lower)


class RefVocabTests(unittest.TestCase):
    def test_pose_and_length_groups_load(self) -> None:
        groups = load_repo(None).vocab.groups
        self.assertEqual([t["id"] for t in groups["poses"]], POSE_IDS)
        self.assertEqual([t["id"] for t in groups["garment_lengths"]], LENGTH_IDS)
        for term in groups["poses"] + groups["garment_lengths"]:
            self.assertTrue(term["definition"].strip())
            self.assertTrue(term["en"].strip())
            self.assertTrue(term.get("source"))

    def test_merged_length_aliases(self) -> None:
        terms = {t["id"]: t for t in load_repo(None).vocab.groups["garment_lengths"]}
        knee = {a.lower() for a in terms["knee-length"].get("aliases", [])}
        tea = {a.lower() for a in terms["tea-length"].get("aliases", [])}
        floor = {a.lower() for a in terms["floor-length"].get("aliases", [])}
        self.assertIn("on knee", knee)
        self.assertIn("tea", tea)
        self.assertIn("full", floor)
        notes = (ROOT / "vocab" / "garment_lengths.toml").read_text(encoding="utf-8").lower()
        self.assertIn("skirt chart only", notes)
        self.assertIn("dress chart only", notes)

    def test_sources_and_references_mark_terms_only(self) -> None:
        refs = _read("docs/REFERENCES.md")
        sources = _read("docs/SOURCES.md")
        for text in (refs, sources):
            self.assertIn("no license, terms only, not images", text.lower())
            self.assertIn("sodababyx-pose-charts", text)
            self.assertIn("sodaladyx-garment-lengths", text)
            for url in CREDITED:
                self.assertIn(url, text)

    def test_no_chart_images_in_the_repo(self) -> None:
        banned_names = {
            "front-2128630421609177305.jpg",
            "pose-2129632171463758070.jpg",
            "dress-lengths.jpg",
            "skirt-lengths.jpg",
        }
        found = [
            path.relative_to(ROOT).as_posix()
            for path in ROOT.rglob("*")
            if path.is_file() and path.name in banned_names
            and ".git" not in path.parts
            and "_archive" not in path.parts
        ]
        self.assertEqual(found, [])
        # The vocab and credit files must not embed or link a local image path.
        for rel in (
            "vocab/poses.toml",
            "vocab/garment_lengths.toml",
            "docs/REFERENCES.md",
            "docs/SOURCES.md",
            "docs/QA-IMAGE-CLIP.md",
            "data/qa-verdicts.toml",
        ):
            text = _read(rel)
            self.assertNotRegex(text, r"\.(jpg|jpeg|png|webp|gif)\b", msg=rel)

    def test_no_personal_paths_or_house_names(self) -> None:
        files = [
            "docs/QA-IMAGE-CLIP.md",
            "docs/REFERENCES.md",
            "docs/SOURCES.md",
            "vocab/poses.toml",
            "vocab/garment_lengths.toml",
            "data/qa-verdicts.toml",
            "schemas/qa-verdicts.schema.json",
        ]
        for rel in files:
            with self.subTest(file=rel):
                self.assertIsNone(HOUSE.search(_read(rel)), rel)


if __name__ == "__main__":
    unittest.main()
