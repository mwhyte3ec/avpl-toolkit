"""Shared definitions of the golden cases (used by tests and tools/regen_goldens.py).

Every golden is the exact UTF-8 bytes of json.dumps(result, indent=2,
ensure_ascii=False) + "\\n", produced from the repository root with source names
relative to it, so the files are byte-identical (same sha256) on Windows and
Linux. No network, no model calls, no billing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
LINT_FAIL = EXAMPLES / "lint-fail"
GOLDENS = ROOT / "tests" / "goldens"


def dumps(data: dict[str, Any]) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def golden_args() -> dict[str, dict[str, Any]]:
    data = json.loads((LINT_FAIL / "golden-args.json").read_text(encoding="utf-8"))
    return data["files"]


def _kwargs(args: dict[str, Any]) -> dict[str, Any]:
    kw = dict(args)
    if "config" in kw:
        kw["config"] = ROOT / kw["config"]
    else:
        kw["config"] = {}  # hermetic: ignore $AVPL_CONFIG and ./avpl.config.toml
    return kw


def lint_cases() -> Iterator[tuple[Path, Path, dict[str, Any]]]:
    """(source, golden, kwargs) for every lint-fail fixture."""
    args = golden_args()
    for src in sorted(LINT_FAIL.glob("*.avpl")):
        yield src, src.with_name(src.name + ".expected.json"), _kwargs(args.get(src.name, {}))


def example_sources() -> list[Path]:
    return sorted(EXAMPLES.glob("[0-9][0-9]-*.avpl"))


def build_cases() -> Iterator[tuple[Path, Path, dict[str, Any]]]:
    for src in example_sources():
        yield src, GOLDENS / "compiled" / (src.stem + ".json"), _kwargs({})


def explain_cases() -> Iterator[tuple[Path, Path, dict[str, Any]]]:
    for src in example_sources():
        yield src, GOLDENS / "explain" / (src.stem + ".json"), _kwargs({})


def source_name(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def produce(kind: str, src: Path, kwargs: dict[str, Any]) -> bytes:
    from avpl import api

    fn = {"lint": api.lint, "build": api.build, "explain": api.explain}[kind]
    if kind == "explain":
        kwargs = {k: v for k, v in kwargs.items() if k in {"config", "target", "project", "language",
                                                           "warn_ratio", "prompt_max_chars", "hidden_word_check"}}
    result = fn(src, source=source_name(src), root=ROOT, **kwargs)
    return dumps(result.to_dict())


def all_cases() -> Iterator[tuple[str, Path, Path, dict[str, Any]]]:
    for src, golden, kw in lint_cases():
        yield "lint", src, golden, kw
    for src, golden, kw in build_cases():
        yield "build", src, golden, kw
    for src, golden, kw in explain_cases():
        yield "explain", src, golden, kw
