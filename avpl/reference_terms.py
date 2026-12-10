"""Gentle check for pose and garment-length terms (AVPL-L156).

The vocabulary groups ``poses`` (vocab/poses.toml) and ``garment_lengths``
(vocab/garment_lengths.toml) are reference data. AVPL has no POSE or HEM key,
and free prose cannot be checked for "a pose that is not in the list" without
guessing, so this module only looks at text the author marked on purpose:

* ``pose: heel sit``                     a pose term
* ``hem: midi``, ``skirt length: maxi``  a garment-length term
  (also ``hemline:``, ``dress length:``, ``gown length:``, ``garment length:``)

A marked term that is not an id or alias in the matching group is reported
once as an ``info`` hint with the closest known terms. Unmarked prose is never
inspected, so a sentence like "a red dress" can never raise the hint. The check
never changes a compiled prompt and never fails a run: AVPL-L156 is ``info``
severity, which does not count as an error.

Everything here is pure and offline: functions take text and the loaded
``Vocab`` and return new immutable values.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from typing import Iterable

from .vocab import Vocab, norm

POSES = "poses"
LENGTHS = "garment_lengths"

# "stopping pose" is an existing AVPL phrase (END / HOLD), not a pose term.
_STOPPING_POSE_RE = re.compile(r"stopping[\s-]+pose", re.I)

_MARKERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (POSES, re.compile(r"(?<![A-Za-z0-9])pose\s*:\s*([^,;.|\n]+)", re.I)),
    (LENGTHS, re.compile(
        r"(?<![A-Za-z0-9])(?:hem(?:line)?|(?:dress|skirt|gown|garment)\s+length)\s*:\s*([^,;.|\n]+)", re.I)),
)

# A marked phrase ends at the first of these words, so "pose: heel sit while
# facing left" is read as "heel sit". At most three words are kept.
_STOP_WORDS = frozenset({
    "and", "with", "while", "then", "on", "at", "in", "facing", "looking", "toward", "towards", "as", "but", "or",
})
MAX_WORDS = 3


@dataclass(frozen=True)
class RefTerm:
    """One marked term found in text."""

    group: str       # "poses" or "garment_lengths"
    raw: str         # the words as written, trimmed
    known: bool      # True when it matches an id or alias of the group
    suggestions: tuple[str, ...]  # closest known ids (empty when known)


def _names(vocab: Vocab, group: str) -> dict[str, str]:
    """Map every normalized id and alias of ``group`` to its term id."""
    out: dict[str, str] = {}
    for term in vocab.groups.get(group, []):
        for surface in (term["id"], *term.get("aliases", [])):
            # "lying (knees up)" -> "lying knees up": drop the parentheses.
            cleaned = norm(re.sub(r"[()]", " ", surface))
            if cleaned:
                out.setdefault(cleaned, term["id"])
    return out


def _phrase(captured: str) -> str:
    """Cut a captured span at the first stop word and keep at most MAX_WORDS words."""
    words: list[str] = []
    for word in captured.split():
        if word.lower() in _STOP_WORDS and words:
            break
        words.append(word)
        if len(words) == MAX_WORDS:
            break
    return " ".join(words)


def _classify(phrase: str, names: dict[str, str]) -> RefTerm | None:
    """Known when the phrase, or a leading run of its words, is a name in the group."""
    words = norm(re.sub(r"[()]", " ", phrase)).split()
    # Longest leading run first: "wide kneel" is checked before "wide".
    for size in range(len(words), 0, -1):
        if " ".join(words[:size]) in names:
            return RefTerm("", phrase, True, ())
    close = difflib.get_close_matches(" ".join(words), list(names), n=3, cutoff=0.6)
    seen: list[str] = []
    for name in close:
        ident = names[name]
        if ident not in seen:
            seen.append(ident)
    return RefTerm("", phrase, False, tuple(seen))


def find_unknown(text: str, vocab: Vocab) -> list[RefTerm]:
    """Return one ``RefTerm`` for every marked pose or length term in ``text`` that is unknown."""
    cleaned = _STOPPING_POSE_RE.sub(" ", text)
    found: list[RefTerm] = []
    for group, pattern in _MARKERS:
        names = _names(vocab, group)
        if not names:
            continue  # the vocabulary file is not loaded; stay silent
        for match in pattern.finditer(cleaned):
            phrase = _phrase(match.group(1).strip())
            if not phrase:
                continue
            term = _classify(phrase, names)
            if term is not None and not term.known:
                found.append(RefTerm(group, term.raw, False, term.suggestions))
    return found


def describe(group: str) -> str:
    """Human name of a group for messages."""
    return "pose" if group == POSES else "garment-length"


def known_ids(vocab: Vocab, group: str) -> Iterable[str]:
    """Ids of the group, in file order."""
    return [t["id"] for t in vocab.groups.get(group, [])]
