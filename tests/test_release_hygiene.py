"""Release hygiene: no personal data or images in the repo, the compiled-goldens folder name, community files."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Local, untracked working folders are not part of the repository.
SKIP_DIRS = {".git", "_archive", "__pycache__"}
SKIP_FILES = {"HANDOFF.md"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
# The tests folder holds the patterns themselves, so it is not scanned for them.
PERSONAL = re.compile(
    r"[A-Za-z]:\\Us" r"ers|/ho" r"me/[a-z]|/work" r"space/|\bOd" r"in\b|\bLu" r"gh\b|Story " r"Engine|"
    r"(?-i:Mich" r"ael|Why" r"te)|mwh" r"yt(?!e3ec)",
    re.I)


def repo_files() -> list[Path]:
    return [p for p in sorted(ROOT.rglob("*"))
            if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS) and p.name not in SKIP_FILES]


class ReleaseHygieneTests(unittest.TestCase):
    def test_no_images_in_the_repo(self) -> None:
        self.assertEqual([p.relative_to(ROOT).as_posix() for p in repo_files() if p.suffix.lower() in IMAGE_EXT], [])

    def test_no_personal_paths_or_names_outside_tests(self) -> None:
        bad = []
        for path in repo_files():
            rel = path.relative_to(ROOT)
            if rel.parts[0] == "tests" and rel.suffix == ".py":
                continue
            if path.suffix.lower() in {".pyc"}:
                continue
            match = PERSONAL.search(path.read_text(encoding="utf-8", errors="replace"))
            if match:
                bad.append(f"{rel.as_posix()}: {match.group(0)!r}")
        self.assertEqual(bad, [])

    def test_compiled_goldens_folder_replaced_build(self) -> None:
        self.assertTrue((ROOT / "tests" / "goldens" / "compiled").is_dir())
        self.assertFalse((ROOT / "tests" / "goldens" / "build").exists())

    def test_community_files_exist(self) -> None:
        for rel in ("GOVERNANCE.md", ".github/CODEOWNERS", ".github/pull_request_template.md", "CONTRIBUTING.md"):
            with self.subTest(file=rel):
                self.assertTrue((ROOT / rel).is_file())
        self.assertIn("mwhyte3ec", (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8"))
        self.assertIn("started by Malchome", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_seiza_alias_is_kept(self) -> None:
        text = (ROOT / "vocab" / "poses.toml").read_text(encoding="utf-8")
        self.assertIn("'seiza'", text)


    def test_no_discord_snowflake_ids_in_tracked_text(self) -> None:
        """No 17-20 digit Discord-style ID (message, channel, server, or user) in tracked text.

        X post ids have the same length, but they sit inside an x.com /status/ link or in a
        chart file name built from that link, so those are allowed. The pattern is split so
        the test does not match its own source.
        """
        # 17 to 20 digits that are not part of a longer number.
        digits = re.compile(r"(?<![0-" r"9])[0-9]{1" r"7,2" r"0}(?![0-" r"9])")
        found = []
        for path in repo_files():
            if path.suffix.lower() in IMAGE_EXT:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for m in digits.finditer(text):
                before = text[max(0, m.start() - 12):m.start()]
                after = text[m.end():m.end() + 4]
                if before.endswith("/sta" "tus/") or (before.endswith("-") and after.startswith(".jpg")):
                    continue  # an X post id, not a Discord id
                found.append(f"{path.relative_to(ROOT).as_posix()}:{text.count(chr(10), 0, m.start()) + 1}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
