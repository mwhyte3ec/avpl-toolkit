"""Parsed document model: statements, fields, clips, and the document."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterator

ATTR_NAMES = ("file", "source", "at", "project", "bar", "beat", "lyric", "contact", "from", "via", "to")
ATTR_RE = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(ATTR_NAMES) + r")=(\S*)")

# Keys whose header value a clip may override, versus keys that accumulate.
ACCUMULATING_KEYS = frozenset({"KEEP", "AVOID", "RULES", "NOTES"})


@dataclass
class Field:
    """One `|`-separated field. `column` is the 1-based column of its first character."""

    text: str
    column: int

    def attrs(self) -> dict[str, str]:
        return {m.group(1): m.group(2) for m in ATTR_RE.finditer(self.text)}

    def without_attrs(self) -> str:
        return re.sub(r"\s{2,}", " ", ATTR_RE.sub("", self.text)).strip(" ,;")

    @property
    def lower(self) -> str:
        return self.text.lower()


@dataclass
class Statement:
    key: str
    number: int | None
    fields: list[Field]
    value: str
    line: int
    column: int
    value_column: int

    @property
    def path(self) -> str:
        return f"{self.key} {self.number}" if self.number is not None else self.key

    @property
    def ident(self) -> tuple[str, int | None]:
        return (self.key, self.number)

    def attrs(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for fld in self.fields:
            for name, value in fld.attrs().items():
                out.setdefault(name, value)
        return out

    def field_texts(self) -> list[str]:
        return [f.text for f in self.fields]

    def field(self, index: int) -> Field | None:
        return self.fields[index] if 0 <= index < len(self.fields) else None


@dataclass
class Clip:
    index: int
    line: int
    explicit: bool
    scene: str | None = None
    statements: list[Statement] = field(default_factory=list)
    header: list[Statement] = field(default_factory=list)

    def effective(self) -> list[Statement]:
        """Header statements this clip does not override, then the clip's own."""
        own = {s.ident for s in self.statements if s.key not in ACCUMULATING_KEYS}
        merged = [
            s for s in self.header if s.key in ACCUMULATING_KEYS or s.ident not in own
        ]
        return merged + list(self.statements)

    def all(self, key: str) -> list[Statement]:
        return [s for s in self.effective() if s.key == key]

    def get(self, key: str) -> Statement | None:
        found = self.all(key)
        return found[-1] if found else None

    def movers(self) -> list[Statement]:
        movers = self.all("MOVER")
        return sorted(movers, key=lambda s: (s.number or 0, s.line))

    def first_line(self) -> int:
        lines = [s.line for s in self.effective()]
        return min(lines) if lines else self.line


@dataclass
class Document:
    source: str
    text: str
    statements: list[Statement]
    header: list[Statement]
    clips: list[Clip]
    is_film: bool

    def header_get(self, key: str) -> Statement | None:
        for stmt in reversed(self.header):
            if stmt.key == key:
                return stmt
        return None

    def iter_statements(self) -> Iterator[Statement]:
        return iter(self.statements)

    def project_id(self) -> tuple[str | None, Statement | None]:
        """The project id named by PROJECT or USE: project=, with its statement."""
        for stmt in self.statements:
            if stmt.key == "PROJECT" and stmt.fields:
                return stmt.fields[0].text.strip(), stmt
            if stmt.key == "USE":
                value = stmt.attrs().get("project")
                if value:
                    return value, stmt
        return None, None
