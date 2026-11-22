"""Error types and the diagnostic record shared by parse, lint, build, and explain.

Exit codes (stable): 0 ok, 1 lint or parse errors, 2 usage, 3 data or schema
error, 4 internal error.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

EXIT_OK = 0
EXIT_LINT = 1
EXIT_USAGE = 2
EXIT_DATA = 3
EXIT_INTERNAL = 4

SEVERITIES = ("error", "warning", "info")


@dataclass
class Diagnostic:
    """One finding. Serialises to the `diagnostic` shape in the result schemas."""

    code: str
    severity: str
    message: str
    hint: str | None = None
    line: int | None = None
    column: int | None = None
    path: str | None = None
    clip: int | None = None
    confidence: str | None = None
    overridden: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"code": self.code, "severity": self.severity}
        if self.line is not None:
            out["line"] = self.line
        if self.column is not None:
            out["column"] = self.column
        if self.path is not None:
            out["path"] = self.path
        if self.clip is not None:
            out["clip"] = self.clip
        out["message"] = self.message
        if self.hint:
            out["hint"] = self.hint
        if self.confidence is not None:
            out["confidence"] = self.confidence
        if self.overridden is not None:
            out["overridden"] = self.overridden
        return out

    def sort_key(self) -> tuple[Any, ...]:
        line = self.line if self.line is not None else 10**9
        column = self.column if self.column is not None else 10**6
        return (line, column, self.code, self.clip or 0, self.message)


def count(diagnostics: list[Diagnostic]) -> dict[str, int]:
    counts = {"error": 0, "warning": 0, "info": 0}
    for diag in diagnostics:
        counts[diag.severity] = counts.get(diag.severity, 0) + 1
    return counts


class AvplError(Exception):
    """Base class for toolkit failures that are not lint findings."""

    exit_code = EXIT_INTERNAL
    default_code = "AVPL-I001"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        hint: str | None = None,
        line: int | None = None,
        column: int | None = None,
        path: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.hint = hint
        self.line = line
        self.column = column
        self.path = path

    def to_diagnostic(self) -> Diagnostic:
        return Diagnostic(
            code=self.code,
            severity="error",
            message=self.message,
            hint=self.hint,
            line=self.line,
            column=self.column,
            path=self.path,
        )


class UsageError(AvplError):
    """Bad arguments, unknown target or language, a cap raise (exit 2)."""

    exit_code = EXIT_USAGE
    default_code = "AVPL-U001"


class DataError(AvplError):
    """A profile, vocab, language, project, config, or schema problem (exit 3)."""

    exit_code = EXIT_DATA
    default_code = "AVPL-D001"


class InternalError(AvplError):
    exit_code = EXIT_INTERNAL
    default_code = "AVPL-I001"


class ParseError(AvplError):
    """The document could not be parsed. Carries every parse diagnostic (exit 1)."""

    exit_code = EXIT_LINT
    default_code = "AVPL-P001"

    def __init__(self, diagnostics: list[Diagnostic], source: str = "") -> None:
        first = diagnostics[0] if diagnostics else None
        super().__init__(
            first.message if first else "the document could not be parsed",
            code=first.code if first else "AVPL-P001",
            line=first.line if first else None,
            column=first.column if first else None,
        )
        self.diagnostics = diagnostics
        self.source = source
