"""Shared field analysis used by both the compiler and the linter."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import Field, Statement

SPAN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*s\b", re.I)
REF_RE = re.compile(r"@([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)(\.look)?")
SIDE_RE = re.compile(r"screen[\s-]?(left|right)", re.I)
FACING_RE = re.compile(r"\bfac(?:e|es|ing)\b|\bturned (?:to|toward|towards)\b", re.I)
BODY_PART_RE = re.compile(
    r"'s\s+(?:\w+\s+)?(?:hand|hands|arm|arms|head|face|eyes|fingers|foot|feet|leg|legs)\b", re.I
)
PERSON_NOUNS = (
    "man", "woman", "person", "figure", "commuter", "rider", "fighter", "guard", "cadet",
    "knight", "dancer", "child", "girl", "boy", "soldier", "singer", "runner", "warrior",
    "hero", "heroine", "traveler", "traveller", "stranger", "sailor", "keeper", "drummer",
)
PERSON_RE = re.compile(r"\b(?:" + "|".join(PERSON_NOUNS) + r")\b", re.I)
CONTACT_RE = re.compile(r"^contact\s*(?::|=|at\b)\s*(.*)$", re.I)
NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")


def fmt_num(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text if text else "0"


def parse_span(text: str) -> tuple[float, float] | None:
    m = SPAN_RE.search(text)
    return (float(m.group(1)), float(m.group(2))) if m else None


@dataclass
class MoverParts:
    stmt: Statement
    subject: Field | None
    action: Field | None
    direction: Field | None
    amount: Field | None
    timing: Field | None
    end: str | None
    end_field: Field | None
    contact: float | None
    contact_raw: str | None
    extra: list[Field]

    @property
    def span(self) -> tuple[float, float] | None:
        return parse_span(self.timing.text) if self.timing else None


def parse_mover(stmt: Statement) -> MoverParts:
    end = None
    end_field = None
    contact = None
    contact_raw = None
    positional: list[Field] = []
    for fld in stmt.fields:
        low = fld.text.lower()
        if low.startswith("end:"):
            end = fld.text[4:].strip()
            end_field = fld
            continue
        m = CONTACT_RE.match(fld.text.strip())
        if m:
            contact_raw = fld.text
            num = NUM_RE.search(m.group(1))
            contact = float(num.group(1)) if num else None
            continue
        positional.append(fld)
    attrs = stmt.attrs()
    if contact is None and "at" in attrs:
        num = NUM_RE.search(attrs["at"])
        if num:
            contact = float(num.group(1))
            contact_raw = f"at={attrs['at']}"
    subject = positional[0] if positional else None
    action = positional[1] if len(positional) > 1 else None
    rest = positional[2:]
    timing = None
    for fld in rest:
        if SPAN_RE.search(fld.text):
            timing = fld
            break
    others = [f for f in rest if f is not timing]
    direction = others[0] if others else None
    amount = others[1] if len(others) > 1 else None
    extra = others[2:]
    return MoverParts(stmt, subject, action, direction, amount, timing, end, end_field,
                      contact, contact_raw, extra)


def side_of(text: str) -> str | None:
    m = SIDE_RE.search(text)
    return f"screen-{m.group(1).lower()}" if m else None


def opposite(side: str) -> str:
    return "screen-left" if side == "screen-right" else "screen-right"


def travel_side(text: str | None) -> str | None:
    """The screen side a mover travels toward, or None."""
    if not text:
        return None
    if "->" in text:
        src, dst = text.split("->", 1)
        dst_side = side_of(dst.split(",")[0]) or side_of(dst)
        if dst_side:
            return dst_side
        src_side = side_of(src)
        if src_side:
            return opposite(src_side)
    m = re.search(r"\btowards?\s+(?:the\s+)?screen[\s-]?(left|right)", text, re.I)
    if m:
        return f"screen-{m.group(1).lower()}"
    return None


def is_character_subject(text: str | None) -> bool:
    if not text:
        return False
    if BODY_PART_RE.search(text):
        return False
    if re.search(r"\b(?:crowd|group|pair|couple|mass|everyone|people)\b", text, re.I):
        return False
    return bool(REF_RE.search(text) or PERSON_RE.search(text))


def rewrite_parts(text: str) -> tuple[str, str | None]:
    """Split `item => rewrite`. Returns (left, right-or-None)."""
    if "=>" not in text:
        return text.strip(), None
    left, right = text.split("=>", 1)
    return left.strip(), right.strip()


def has_file(stmt: Statement | None) -> bool:
    return bool(stmt and stmt.attrs().get("file"))


def description_fields(stmt: Statement) -> list[Field]:
    """Fields of START / END / MID that describe the frame (no file=, no marker)."""
    out = []
    for fld in stmt.fields:
        txt = fld.without_attrs()
        if not txt or txt.lower() in {"stopping pose", "stopping-pose"}:
            continue
        if txt.lower().startswith("stopping pose"):
            txt = txt[len("stopping pose"):].strip(" :,")
            if not txt:
                continue
        out.append(Field(text=txt, column=fld.column))
    return out


ANTI_PUSH_RE = re.compile(
    r"does(?: not|n't) (?:move|zoom|push)|\bno zoom\b|without (?:moving|pushing) closer|same size in frame|"
    r"\bno push|not (?:move|push) closer|never (?:moves|zooms)", re.I)
