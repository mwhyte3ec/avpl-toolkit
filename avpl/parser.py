"""Line-oriented AVPL parser.

Grammar summary (docs/SPEC.md section 3): one `KEY: field | field` statement
per line, `#` comments (whole line, or after whitespace), blank lines
ignored, `---` as an optional clip divider. Keys are case-insensitive.
CRLF, CR, and a UTF-8 BOM are tolerated. Every diagnostic carries a 1-based
line and column.
"""

from __future__ import annotations

import re
from pathlib import Path

from .errors import Diagnostic, ParseError
from .model import ATTR_NAMES, Clip, Document, Field, Statement

KEY_RE = re.compile(r"([A-Za-z][A-Za-z0-9_]*)(?:[ \t]+([0-9]+))?")
NUMBERED_REQUIRED = frozenset({"MOVER"})
NUMBERED_OPTIONAL = frozenset({"CLIP", "SCENE"})
# Fields in these keys may carry one `=>` rewrite (AVOID per line; KEEP and
# HOLD per field, for hidden-thing rewrites, findings F11).
REWRITE_PER_LINE = frozenset({"AVOID"})
REWRITE_PER_FIELD = frozenset({"KEEP", "HOLD"})
FILM_HEADER_KEYS = frozenset({"USE", "STYLE", "SET", "CHARACTERS", "RULES"})
_BAD_ATTR_RE = re.compile(
    r"(?<![A-Za-z0-9_])(" + "|".join(ATTR_NAMES) + r")=(?=\s|$|\|)"
)


def _strip_comment(raw: str) -> str:
    """Remove a `#` comment: whole-line, or a `#` that follows whitespace."""
    stripped = raw.lstrip(" \t")
    if stripped.startswith("#"):
        return ""
    for i, ch in enumerate(raw):
        if ch == "#" and i > 0 and raw[i - 1] in " \t":
            return raw[:i]
    return raw


def normalize_text(text: str) -> str:
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _diag(code: str, message: str, line: int, column: int, hint: str | None = None,
          path: str | None = None) -> Diagnostic:
    return Diagnostic(code=code, severity="error", message=message, hint=hint,
                      line=line, column=column, path=path)


def _split_fields(value: str, start_col: int) -> list[Field]:
    """Split on `|`. `start_col` is the 1-based column of value[0]."""
    fields: list[Field] = []
    offset = 0
    for part in value.split("|"):
        lead = len(part) - len(part.lstrip(" \t"))
        fields.append(Field(text=part.strip(" \t"), column=start_col + offset + lead))
        offset += len(part) + 1
    return fields


def parse_text(text: str, source: str = "<string>") -> Document:
    """Parse AVPL source text. Raises ParseError with every parse diagnostic."""
    text = normalize_text(text)
    diags: list[Diagnostic] = []
    statements: list[Statement] = []
    separators: list[int] = []

    for lineno, raw in enumerate(text.split("\n"), start=1):
        content = _strip_comment(raw).rstrip(" \t")
        if not content.strip(" \t"):
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        col = indent + 1
        body = content[indent:]
        if body == "---":
            separators.append(lineno)
            continue
        colon = body.find(":")
        if colon < 0:
            diags.append(_diag(
                "AVPL-P001",
                f"Expected 'KEY: value' but found no ':' in {body[:40]!r}.",
                lineno, col,
                hint="Write one statement per line as KEY: field | field. Start comments with #.",
            ))
            continue
        keypart = body[:colon].rstrip(" \t")
        match = KEY_RE.fullmatch(keypart)
        if not match:
            diags.append(_diag(
                "AVPL-P002",
                f"Malformed statement key {keypart!r}.",
                lineno, col,
                hint="A key is a word (letters, digits, _) optionally followed by a number, as in MOVER 1.",
            ))
            continue
        key = match.group(1).upper()
        number = int(match.group(2)) if match.group(2) else None
        if key in NUMBERED_REQUIRED and number is None:
            diags.append(_diag(
                "AVPL-P002", f"{key} needs a number, as in {key} 1.", lineno, col,
                hint="Number movers from 1: MOVER 1, MOVER 2.",
            ))
            continue
        if number is not None and key not in NUMBERED_REQUIRED | NUMBERED_OPTIONAL and key in _KNOWN_UNNUMBERED:
            diags.append(_diag(
                "AVPL-P002", f"{key} does not take a number.", lineno, col,
                hint=f"Write {key}: ... without a number.",
            ))
            continue
        if number is not None and number < 1:
            diags.append(_diag("AVPL-P002", f"{key} numbers start at 1.", lineno, col))
            continue
        value_index = indent + colon + 1
        value_raw = content[value_index:]
        lead = len(value_raw) - len(value_raw.lstrip(" \t"))
        value_col = value_index + lead + 1
        value = value_raw.strip(" \t")
        fields = _split_fields(value, value_col) if value else []
        stmt = Statement(key=key, number=number, fields=fields, value=value,
                         line=lineno, column=col, value_column=value_col)

        # `=>` placement.
        if key in REWRITE_PER_LINE:
            hits = [m.start() for m in re.finditer("=>", value)]
            if len(hits) > 1:
                diags.append(_diag(
                    "AVPL-P001",
                    f"{key} has more than one '=>'; use at most one per line.",
                    lineno, value_col + hits[1],
                    hint="Write one item => one positive rewrite per AVOID line.",
                    path=stmt.path,
                ))
                continue
        elif key in REWRITE_PER_FIELD:
            bad = False
            for fld in fields:
                hits = [m.start() for m in re.finditer("=>", fld.text)]
                if len(hits) > 1:
                    diags.append(_diag(
                        "AVPL-P001",
                        f"A {key} field has more than one '=>'.",
                        lineno, fld.column + hits[1], path=stmt.path,
                    ))
                    bad = True
            if bad:
                continue

        # Attribute syntax.
        attr_bad = False
        for fld in fields:
            for m in _BAD_ATTR_RE.finditer(fld.text):
                diags.append(_diag(
                    "AVPL-P003",
                    f"Attribute {m.group(1)}= has no value.",
                    lineno, fld.column + m.start(), path=stmt.path,
                    hint=f"Write {m.group(1)}=VALUE with no space after '='.",
                ))
                attr_bad = True
        if attr_bad:
            continue

        if key == "DURATION" and value and parse_seconds(value) is None:
            diags.append(_diag(
                "AVPL-P001",
                f"DURATION {value!r} is not a number of seconds (use 5s, 8 s, or 5).",
                lineno, value_col, path="DURATION",
            ))
            continue
        statements.append(stmt)

    if not statements and not diags:
        diags.append(_diag(
            "AVPL-P004", "The document has no statements.", 1, 1,
            hint="Add at least KIND and TARGET, plus the fields for a still or a clip.",
        ))

    doc: Document | None = None
    if not diags:
        doc, structure_diags = _structure(statements, separators, text, source)
        diags.extend(structure_diags)
    if diags:
        diags.sort(key=lambda d: d.sort_key())
        raise ParseError(diags, source)
    assert doc is not None
    return doc


# MOTION_SPECIFICITY may also appear after SCENE and before CLIP (scene-scoped).
_KNOWN_UNNUMBERED = frozenset({
    "KIND", "TARGET", "PROJECT", "USE", "STYLE", "SET", "CHARACTERS", "RULES",
    "DURATION", "LAYERED", "NOTES", "FRAME", "START", "END", "MID", "STAGGER",
    "CAMERA", "TRANSFORM", "HOLD", "KEEP", "AVOID", "TIME", "CUE", "TEXT", "CUT",
    "SUBJECT", "DETAILS", "SETTING", "COMPOSITION", "LIGHT", "COLOR",
    "RESOLUTION", "OFFSCREEN", "ENTER", "EXIT", "FIDELITY", "LOOP",
    "MOTION_SPECIFICITY",
})
SCENE_SCOPED_KEYS = frozenset({"MOTION_SPECIFICITY"})


def parse_seconds(text: str) -> float | None:
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*(?:s|sec|secs|seconds?)?\s*", text)
    return float(m.group(1)) if m else None


def _structure(statements: list[Statement], separators: list[int], text: str,
               source: str) -> tuple[Document, list[Diagnostic]]:
    diags: list[Diagnostic] = []
    is_film = any(s.key == "CLIP" for s in statements)
    header: list[Statement] = []
    clips: list[Clip] = []

    if not is_film:
        clip = Clip(index=1, line=statements[0].line, explicit=False)
        for stmt in statements:
            if stmt.key == "SCENE":
                clip.scene = clip.scene or _scene_label(stmt)
            clip.statements.append(stmt)
        clips.append(clip)
        return Document(source=source, text=text, statements=statements,
                        header=header, clips=clips, is_film=False), diags

    current: Clip | None = None
    scene: str | None = None
    scene_header: list[Statement] = []
    seen_numbers: dict[int, int] = {}
    sep_iter = sorted(separators)
    closed = False
    for stmt in statements:
        # Did a --- divider occur between the previous statement and this one?
        while sep_iter and sep_iter[0] < stmt.line:
            sep_iter.pop(0)
            if current is not None:
                closed = True
        if stmt.key == "SCENE":
            scene = _scene_label(stmt)
            current = None
            closed = False
            scene_header = []
            continue
        if stmt.key == "CLIP":
            number = stmt.number
            if number is None:
                first = stmt.fields[0].text if stmt.fields else ""
                if not re.fullmatch(r"[0-9]+", first or ""):
                    diags.append(_diag(
                        "AVPL-P001", "CLIP needs a positive integer, as in CLIP: 1.",
                        stmt.line, stmt.value_column if first else stmt.column,
                        path="CLIP",
                    ))
                    continue
                number = int(first)
            if number < 1:
                diags.append(_diag("AVPL-P001", "CLIP numbers start at 1.",
                                   stmt.line, stmt.value_column, path="CLIP"))
                continue
            if number in seen_numbers:
                diags.append(_diag(
                    "AVPL-P001",
                    f"CLIP {number} is defined twice (first on line {seen_numbers[number]}).",
                    stmt.line, stmt.column, path="CLIP",
                ))
                continue
            seen_numbers[number] = stmt.line
            current = Clip(index=number, line=stmt.line, explicit=True, scene=scene,
                           header=list(header) + list(scene_header))
            clips.append(current)
            closed = False
            continue
        if current is None:
            if stmt.key in SCENE_SCOPED_KEYS and scene is not None and not closed:
                scene_header.append(stmt)
                continue
            if clips or closed:
                diags.append(_diag(
                    "AVPL-P001",
                    f"{stmt.path} appears after a SCENE or --- and before the next CLIP.",
                    stmt.line, stmt.column, path=stmt.path,
                    hint="Start the next clip with CLIP: N, or move film-wide fields above the first SCENE/CLIP.",
                ))
                continue
            header.append(stmt)
            continue
        if closed:
            diags.append(_diag(
                "AVPL-P001",
                f"{stmt.path} appears after --- and before the next CLIP.",
                stmt.line, stmt.column, path=stmt.path,
                hint="A --- divider ends the clip. Start the next one with CLIP: N.",
            ))
            continue
        current.statements.append(stmt)

    return Document(source=source, text=text, statements=statements, header=header,
                    clips=clips, is_film=True), diags


def _scene_label(stmt: Statement) -> str:
    parts = [f.text for f in stmt.fields if f.text]
    if stmt.number is not None:
        parts.insert(0, str(stmt.number))
    return " | ".join(parts) if parts else ""


def parse_path(path: str | Path, source: str | None = None) -> Document:
    p = Path(path)
    data = p.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ParseError([_diag(
            "AVPL-P001", f"The document is not valid UTF-8 ({exc.reason}).", 1, 1,
        )], source or p.name) from exc
    return parse_text(text, source or p.name)
