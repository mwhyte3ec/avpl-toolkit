"""CLI: JSON on stdout, exit codes 0-4, `python -m avpl` and avpl.cli.main."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def run_module(*args: str) -> tuple[int, dict]:
    env = {k: v for k, v in os.environ.items() if k not in {"AVPL_CONFIG", "AVPL_ROOT"}}
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run([sys.executable, "-m", "avpl", *args], cwd=ROOT, env=env,
                          capture_output=True, timeout=120)
    out = proc.stdout.decode("utf-8")
    return proc.returncode, json.loads(out)


def run_main(*args: str) -> tuple[int, dict]:
    from avpl import cli

    buf = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\n")
    with redirect_stdout(buf), mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("AVPL_CONFIG", None)
        code = cli.main(list(args))
        buf.flush()
        text = buf.buffer.getvalue().decode("utf-8")
    return code, json.loads(text)


class CliSubprocessTests(unittest.TestCase):
    def test_lint_ok_exit_0(self) -> None:
        code, data = run_module("lint", "examples/01-single-mover.avpl")
        self.assertEqual(code, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["source"], "examples/01-single-mover.avpl")

    def test_lint_error_exit_1(self) -> None:
        code, data = run_module("lint", "examples/lint-fail/bad-l101-two-actions.avpl")
        self.assertEqual(code, 1)
        self.assertEqual(data["exit_hint"], 1)

    def test_build_film_json(self) -> None:
        code, data = run_module("build", "examples/09-multi-clip-film.avpl")
        self.assertEqual(code, 0)
        self.assertEqual(len(data["clips"]), 3)
        self.assertIsNone(data["prompt"])

    def test_version(self) -> None:
        import avpl

        code, data = run_module("version")
        self.assertEqual((code, data["version"]), (0, avpl.__version__))


class CliExitCodeTests(unittest.TestCase):
    def test_usage_errors_exit_2(self) -> None:
        cases = [
            (("frob",), "AVPL-U002"),
            (("lint",), "AVPL-U001"),
            (("lint", "no-such-file.avpl"), "AVPL-U001"),
            (("build", "examples/01-single-mover.avpl", "--target", "suno"), "AVPL-U005"),
            (("build", "examples/01-single-mover.avpl", "--target", "nope"), "AVPL-U003"),
            (("build", "examples/01-single-mover.avpl", "--language", "zh"), "AVPL-U006"),
            (("lint", "examples/01-single-mover.avpl", "--prompt-max-chars", "999999"), "AVPL-U007"),
        ]
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            for args, code_id in cases:
                with self.subTest(args=args):
                    code, data = run_main(*args)
                    self.assertEqual(code, 2)
                    self.assertFalse(data["ok"])
                    self.assertEqual(data["diagnostics"][0]["code"], code_id)
        finally:
            os.chdir(cwd)

    def test_data_error_exit_3(self) -> None:
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            code, data = run_main("lint", "examples/01-single-mover.avpl", "--project", "no-such-sheet")
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 3)
        self.assertEqual(data["diagnostics"][0]["code"][:6], "AVPL-D")
        self.assertNotIn(str(ROOT), json.dumps(data), "no absolute paths in output")

    def test_internal_error_exit_4(self) -> None:
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            with mock.patch("avpl.api.lint", side_effect=RuntimeError("boom")), \
                    redirect_stderr_null():
                code, data = run_main("lint", "examples/01-single-mover.avpl")
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 4)
        self.assertEqual(data["diagnostics"][0]["code"], "AVPL-I001")

    def test_flags_reach_the_linter(self) -> None:
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            code, data = run_main("lint", "examples/lint-fail/bad-l132-over-cap.avpl", "--cap", "0.05",
                                  "--cost-cap-mode", "stop")
            self.assertEqual(code, 1)
            code, data = run_main("lint", "examples/lint-fail/bad-l132-over-cap.avpl", "--cap", "0.05",
                                  "--allow-over-cap")
            self.assertEqual(code, 0)
            self.assertTrue(data["overridden"])
            code, data = run_main("lint", "examples/lint-fail/bad-l132-over-cap.avpl", "--cap", "0.05",
                                  "--approval-ref", "cap-demo-2026-11-19")
            self.assertEqual(code, 0)
            code, data = run_main("lint", "examples/lint-fail/bad-l132-over-cap.avpl", "--cap", "0.05",
                                  "--approval-ref", "anything")
            self.assertEqual(code, 2)
            self.assertEqual(data["diagnostics"][0]["code"], "AVPL-U001")
            code, data = run_main("lint", "examples/lint-fail/bad-l138-hidden-named.avpl")
            self.assertEqual(code, 1)
            code, data = run_main("lint", "examples/lint-fail/bad-l138-hidden-named.avpl",
                                  "--hidden-word-check", "warn")
            self.assertEqual(code, 0)
            code, data = run_main("lint", "examples/lint-fail/bad-l138-hidden-named.avpl",
                                  "--hidden-word-check", "error")
            self.assertEqual(code, 1)
            code, data = run_main("lint", "examples/lint-fail/bad-l136-prompt-warn.avpl",
                                  "--config", "examples/lint-fail/configs/prompt-cap-600.toml")
            self.assertEqual((code, data["char_cap"], data["warn_at"]), (0, 600, 360))
            code, data = run_main("lint", "examples/lint-fail/bad-l136-prompt-warn.avpl",
                                  "--prompt-max-chars", "300")
            self.assertEqual(code, 1)
        finally:
            os.chdir(cwd)


class redirect_stderr_null:  # noqa: N801 - tiny context manager
    def __enter__(self) -> None:
        self._old = sys.stderr
        sys.stderr = io.StringIO()

    def __exit__(self, *exc: object) -> None:
        sys.stderr = self._old


if __name__ == "__main__":
    unittest.main()
