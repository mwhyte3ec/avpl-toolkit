"""Vocabulary lookups: find controlled terms (ids, `en` renderings, aliases) in text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

_SEP = r"[\s\-_]+"


def norm(text: str) -> str:
    return re.sub(r"[\s\-_]+", " ", text.lower()).strip()


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    id: str
    group: str
    surface: str


class Vocab:
    def __init__(self, files: dict[str, dict[str, Any]]) -> None:
        self.groups: dict[str, list[dict[str, Any]]] = {}
        self.terms: dict[str, dict[str, Any]] = {}
        self.group_of: dict[str, str] = {}
        self._phrases: dict[str, list[tuple[str, str, re.Pattern[str]]]] = {}
        for group, data in files.items():
            terms = data.get("terms", [])
            self.groups[group] = terms
            phrases: list[tuple[str, str, re.Pattern[str]]] = []
            for term in terms:
                self.terms[term["id"]] = term
                self.group_of[term["id"]] = group
                surfaces = {term["id"], term["en"], *term.get("aliases", [])}
                for surface in surfaces:
                    if "{" in surface:
                        continue
                    n = norm(surface)
                    if not n:
                        continue
                    phrases.append((n, term["id"], self._compile(n)))
            phrases.sort(key=lambda item: (-len(item[0]), item[0]))
            self._phrases[group] = phrases

    @staticmethod
    def _compile(phrase: str) -> re.Pattern[str]:
        words = phrase.split(" ")
        body = _SEP.join(re.escape(w) for w in words)
        if len(words) == 1 and phrase.isalpha() and len(phrase) > 2:
            inflect = ["s", "es", "ed", "d", "ing"]
            if phrase.endswith("e"):
                body = f"(?:{body}|{re.escape(phrase[:-1])}ing)"
            body = f"{body}(?:{'|'.join(inflect)})?"
        return re.compile(rf"(?<![a-z0-9]){body}(?![a-z0-9])")

    def find(self, text: str, groups: Iterable[str] | None = None) -> list[Match]:
        """Longest-first, non-overlapping matches, in text order."""
        lowered = text.lower()
        if len(lowered) != len(text):  # pragma: no cover - exotic case folding
            lowered = "".join(ch.lower() if len(ch.lower()) == 1 else ch for ch in text)
        wanted = list(groups) if groups is not None else list(self._phrases)
        candidates: list[tuple[int, int, str, str, str]] = []
        for group in wanted:
            for phrase, ident, pattern in self._phrases.get(group, []):
                for m in pattern.finditer(lowered):
                    candidates.append((m.start(), m.end(), ident, group, text[m.start():m.end()]))
        candidates.sort(key=lambda c: (-(c[1] - c[0]), c[0]))
        taken: list[tuple[int, int]] = []
        out: list[Match] = []
        for start, end, ident, group, surface in candidates:
            if any(start < e and s < end for s, e in taken):
                continue
            taken.append((start, end))
            out.append(Match(start, end, ident, group, surface))
        out.sort(key=lambda m: m.start)
        return out

    def lookup(self, text: str, groups: Iterable[str] | None = None) -> dict[str, Any] | None:
        """Exact (normalised) match of the whole text: ids first, then en, then aliases."""
        n = norm(text)
        wanted = list(groups) if groups is not None else list(self.groups)
        for attr in ("id", "en", "aliases"):
            for group in wanted:
                for term in self.groups.get(group, []):
                    values = term.get(attr, []) if attr == "aliases" else [term[attr]]
                    if any(norm(v) == n for v in values):
                        return term
        return None


    def effective_move_ids(self, move_ids: list[str]) -> list[str]:
        """Collapse a find() result to the named moves that count for L102.

        A term with a non-empty ``components`` list is one combined move
        (for example ``arc-rise`` lists ``arc`` and ``pedestal-up``). If
        find() also matched a component inside that compound name, drop
        the component so L102 does not treat the compound as two moves.
        Any other named move that is not merely a listed component still
        counts, so ``arc-rise`` plus ``whip-pan`` remains two moves.
        """
        unique = list(dict.fromkeys(move_ids))
        component_ids: set[str] = set()
        compounds: set[str] = set()
        for ident in unique:
            comps = list((self.terms.get(ident) or {}).get("components") or [])
            if comps:
                compounds.add(ident)
                component_ids.update(comps)
        if not compounds:
            return unique
        return [ident for ident in unique if ident in compounds or ident not in component_ids]

    def en(self, ident: str) -> str:
        return self.terms[ident]["en"]
