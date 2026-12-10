"""Byte-exact goldens for lint (examples/lint-fail), build and explain (examples/NN-*).

Goldens are LF, UTF-8, json.dumps(indent=2, ensure_ascii=False) + newline, so the
sha256 of every file is the same on Windows and Linux. Regenerate with
`python tools/regen_goldens.py` and review the diff.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from golden_support import ROOT, all_cases, dumps, example_sources, lint_cases, produce, source_name


class GoldenTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("AVPL_CONFIG", None)
        os.environ.pop("AVPL_ROOT", None)

    def test_every_case_matches_its_golden_bytes(self) -> None:
        count = 0
        for kind, src, golden, kwargs in all_cases():
            with self.subTest(kind=kind, source=source_name(src)):
                self.assertTrue(golden.is_file(), f"missing golden {golden.relative_to(ROOT).as_posix()}")
                expected = golden.read_bytes()
                self.assertNotIn(b"\r\n", expected, "goldens must be LF")
                self.assertEqual(produce(kind, src, kwargs).decode("utf-8"), expected.decode("utf-8"))
                count += 1
        self.assertGreaterEqual(count, 49)

    def test_each_lint_fail_fixture_fires_its_own_rule(self) -> None:
        for src, golden, _kw in lint_cases():
            rule = "AVPL-" + src.name.split("-")[1].upper()
            data = json.loads(golden.read_text(encoding="utf-8"))
            with self.subTest(source=src.name):
                self.assertIn(rule, [d["code"] for d in data["diagnostics"]])
                self.assertEqual(data["exit_hint"], 0 if data["ok"] else 1)

    def test_showcase_examples_lint_clean(self) -> None:
        for src in example_sources():
            with self.subTest(source=src.name):
                golden = ROOT / "tests" / "goldens" / "compiled" / (src.stem + ".json")
                data = json.loads(golden.read_text(encoding="utf-8"))
                self.assertTrue(data["ok"])
                self.assertEqual(data["counts"], {"error": 0, "warning": 0, "info": 0})
                self.assertTrue(all(c["prompt"] for c in data["clips"]))

    def test_crlf_and_bom_input_gives_identical_output(self) -> None:
        for kind, src, golden, kwargs in all_cases():
            if kind != "build" and not src.name.startswith("bad-l13"):
                continue
            with self.subTest(kind=kind, source=src.name), tempfile.TemporaryDirectory() as tmp:
                # same folder depth so project lookup resolves the same sheet
                rel = src.relative_to(ROOT)
                copy_root = Path(tmp) / "repo"
                shutil.copytree(ROOT / "examples" / "projects", copy_root / "examples" / "projects")
                target = copy_root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                raw = src.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                target.write_bytes(b"\xef\xbb\xbf" + raw)
                from avpl import api

                fn = {"lint": api.lint, "build": api.build, "explain": api.explain}[kind]
                result = fn(target, source=source_name(src), root=ROOT, **kwargs)
                self.assertEqual(dumps(result.to_dict()), golden.read_bytes())


if __name__ == "__main__":
    unittest.main()
