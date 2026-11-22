"""ENTER and EXIT parsing (DECISIONS A2). Shared by the compiler and the linter.

Sides are viewer-relative (screen-left = the viewer's left). Theatre stage
directions are actor-relative and are mapped: stage-right -> screen-left,
stage-left -> screen-right (AVPL-L143 suggests the screen-* form).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import Statement
from .parser import parse_seconds

EFFECT_VIAS = frozenset({"portal", "teleport", "beam", "materialize"})
VIAS = ("walk", "run", "fly", "drop", "rise", "portal", "teleport", "beam", "fade", "materialize", "shadow")

# canonical side -> (from phrase, at phrase, to phrase)
SIDE_PHRASES = {
    "screen-left": ("from frame left", "at frame left", "on the left"),
    "screen-right": ("from frame right", "at frame right", "on the right"),
    "top": ("from the top of the frame", "at the top of the frame", "at the top"),
    "bottom": ("from the bottom of the frame", "at the bottom of the frame", "at the bottom"),
    "behind-camera": ("from behind the camera", "close to the camera", "past the camera"),
    "background": ("from the background", "in the background", "into the background"),
    "foreground": ("from the foreground", "in the foreground", "past the camera"),
}

_SIDE_RES = [
    (re.compile(r"\bstage[- ]right\b", re.I), "screen-left", "stage-right"),
    (re.compile(r"\bstage[- ]left\b", re.I), "screen-right", "stage-left"),
    (re.compile(r"\b(?:screen|frame|camera|off)[- ]left\b|^\s*(?:from\s+(?:the\s+)?)?left\s*$", re.I), "screen-left", None),
    (re.compile(r"\b(?:screen|frame|camera|off)[- ]right\b|^\s*(?:from\s+(?:the\s+)?)?right\s*$", re.I), "screen-right", None),
    (re.compile(r"\bbehind[- ](?:the[- ])?camera\b", re.I), "behind-camera", None),
    (re.compile(r"\b(?:top|above|overhead)\b", re.I), "top", None),
    (re.compile(r"\b(?:bottom|below)\b", re.I), "bottom", None),
    (re.compile(r"\bbackground\b", re.I), "background", None),
    (re.compile(r"\bforeground\b", re.I), "foreground", None),
]
_OFFSCREEN_ONLY = re.compile(r"^\s*(?:enters?\s+)?(?:from\s+)?off[- ]?screen\s*$", re.I)


def normalize_side(text: str | None) -> tuple[str | None, str | None]:
    """Return (canonical side, stage-direction form used or None)."""
    if not text:
        return None, None
    for rx, side, stage in _SIDE_RES:
        if rx.search(text):
            return side, stage
    return None, None


@dataclass
class Entrance:
    stmt: Statement
    kind: str  # "ENTER" or "EXIT"
    subject: str = ""
    side: str | None = None
    side_raw: str | None = None
    stage_form: str | None = None
    via: str = "walk"
    via_raw: str | None = None
    via_known: bool = True
    at: float | None = None
    at_raw: str | None = None
    end: str | None = None
    details: list[str] = field(default_factory=list)

    @property
    def is_effect(self) -> bool:
        return self.via in EFFECT_VIAS


def parse_entrance(stmt: Statement, vocab) -> Entrance:
    ent = Entrance(stmt=stmt, kind=stmt.key)
    attrs = stmt.attrs()
    fields = list(stmt.fields)
    if fields:
        ent.subject = fields[0].without_attrs()
        fields = fields[1:]
    via_text = attrs.get("via")
    side_text = attrs.get("from") if stmt.key == "ENTER" else (attrs.get("to") or attrs.get("from"))
    if "at" in attrs:
        ent.at_raw = attrs["at"]
        ent.at = parse_seconds(attrs["at"])
    for f in fields:
        text = f.without_attrs()
        if not text:
            continue
        low = text.lower()
        if low.startswith("end:"):
            ent.end = text[4:].strip()
            continue
        if _OFFSCREEN_ONLY.match(text):
            continue
        if side_text is None:
            side, _ = normalize_side(text)
            if side is not None and len(text.split()) <= 6:
                side_text = text
                continue
        if via_text is None and _lookup_via(text, vocab, stmt.key) is not None:
            via_text = text
            continue
        ent.details.append(text)
    if side_text:
        ent.side_raw = side_text
        ent.side, ent.stage_form = normalize_side(side_text)
    if via_text:
        ent.via_raw = via_text
        via = _lookup_via(via_text, vocab, stmt.key)
        if via is None:
            ent.via_known = False
        else:
            ent.via = via
    return ent


def _lookup_via(text: str, vocab, key: str) -> str | None:
    low = re.sub(r"[\s_]+", " ", text.strip().lower())
    if low in VIAS:
        return low
    term = vocab.lookup(text, ["entrances"])
    if term is None:
        return None
    # An exit alias on an ENTER line (or the reverse) still names the method.
    return term["id"].partition("-")[2]


def term_id(ent: Entrance) -> str:
    return f"{'enter' if ent.kind == 'ENTER' else 'exit'}-{ent.via}"


_NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
              "eleven", "twelve", "thirteen", "fourteen", "fifteen"]


def moment_words(seconds: float | None) -> str:
    """'at about one second', 'at about half a second', 'at about 2.3 seconds'."""
    if seconds is None:
        return ""
    if seconds == 0:
        return "at the very start"
    if seconds == 0.5:
        return "at about half a second"
    whole = int(seconds)
    frac = seconds - whole
    if frac == 0 and whole < len(_NUM_WORDS):
        return f"at about {_NUM_WORDS[whole]} second{'s' if whole != 1 else ''}"
    if frac == 0.5 and whole < len(_NUM_WORDS):
        return f"at about {_NUM_WORDS[whole]} and a half seconds"
    text = f"{seconds:.2f}".rstrip("0").rstrip(".")
    return f"at about {text} seconds"


def subject_key(text: str) -> str:
    """Comparable key for a subject: '@cadet' -> 'cadet'; 'The drill sergeant' -> 'drill sergeant'."""
    text = (text or "").strip()
    m = re.match(r"^@([A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)(?:\.look)?$", text)
    if m:
        return m.group(1).lower()
    text = re.sub(r"\s+", " ", text.lower())
    return re.sub(r"^(?:the|a|an)\s+", "", text)
