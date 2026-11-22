"""MCRF support: the Multi-Character Reference Fidelity Protocol v1.0, Community Edition.

MCRF was written by Cmdr. Gloval (posted in the Prompting-general channel of
"The Pod" Discord server, message 1554167223810261214). The verbatim text is
in docs/third-party/MCRF-v1.0-community.md and is not covered by this
project's Apache-2.0 license. The compact directive, stage variants, and
review checklist here are adapted wording (the MCRF terms allow changes).

MCRF helps keep several characters distinct. It does not guarantee
consistency and has not been validated on every platform.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .errors import DataError

THIRD_PARTY_FILE = Path("docs") / "third-party" / "MCRF-v1.0-community.md"
ATTRIBUTION = ("MCRF (Multi-Character Reference Fidelity Protocol) v1.0, Community Edition, by Cmdr. Gloval; "
               "posted in the Prompting-general channel of 'The Pod' Discord server (message 1554167223810261214). "
               "Adapted wording; see docs/third-party/MCRF-v1.0-community.md.")
DISCLAIMER = ("MCRF helps keep several characters distinct, but it does not guarantee consistency and it has not "
              "been validated on every platform. Check every result against the references.")

MODES = {"mcrf": "compact", "mcrf-compact": "compact", "mcrf-standard": "compact", "mcrf-full": "full",
         "off": "off", "none": "off"}
STAGES = ("composition", "refine")

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "a pair of": 2, "a trio of": 3}
_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
          "eleven", "twelve"]
_GROUP_NOUN = (r"(?:characters?|people|persons|figures|members|crew(?:\s+members)?|heroes|adventurers|"
               r"companions|friends|party\s+members|soldiers|knights|explorers|officers|kids|children|"
               r"travell?ers|warriors|agents)")
COUNT_RE = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a pair of|a trio of)"
                      r"\s+(?:[A-Za-z-]+\s+){0,2}?" + _GROUP_NOUN + r"\b", re.I)


def parse_fidelity(stmt) -> tuple[str | None, int | None, str]:
    """FIDELITY: mcrf | count: 4  ->  (mode or None if unknown, stated count, raw mode text)."""
    fields = [f.without_attrs() for f in stmt.fields]
    raw = fields[0].strip().lower() if fields else ""
    mode = MODES.get(raw)
    count: int | None = None
    for f in fields[1:]:
        m = re.match(r"^\s*count\s*:\s*(\d+)\s*$", f, re.I)
        if m:
            count = int(m.group(1))
    return mode, count, raw


def stated_count(text: str) -> int | None:
    m = COUNT_RE.search(text or "")
    if not m:
        return None
    word = m.group(1).lower()
    return int(word) if word.isdigit() else _NUM.get(word)


def number_word(n: int) -> str:
    return _WORDS[n] if 0 <= n < len(_WORDS) else str(n)


def signature_list(char: dict[str, Any]) -> list[str]:
    sig = char.get("signature")
    if isinstance(sig, str):
        return [sig] if sig.strip() else []
    return [s for s in (sig or []) if s.strip()]


def roster_entry(char: dict[str, Any], label: str) -> str:
    text = label
    sig = signature_list(char)
    if sig:
        text += ": " + ", ".join(sig)
    if char.get("scale"):
        text += f"; size: {char['scale']}"
    return text


def roster_sentence(entries: list[str], kind: str) -> str:
    n = len(entries)
    what = "image" if kind == "still" else "shot"
    head = (f"Roster lock: this {what} shows exactly {number_word(n)} character{'s' if n != 1 else ''}, "
            f"each once and as themselves.")
    return head + " " + " ".join(f"({i}) {e}." for i, e in enumerate(entries, 1))


def compact_directive(kind: str) -> str:
    """Adapted from MCRF Section 5 plus the roster-lock and no-design-bleed sections. Positive wording."""
    what = "image" if kind == "still" else "clip"
    return (f"Character fidelity first: treat each character as a separate subject and keep their face, hair, "
            f"proportions, colors, clothing, accessories, and signature items exactly as in their reference. "
            f"Each character keeps their own clothing, colors, gear, and insignia; similar-looking characters "
            f"stay easy to tell apart. Keep the listed relative sizes. Build the composition around the "
            f"characters, with readable silhouettes, space for each design, and every identity-defining detail "
            f"in frame. Character fidelity comes before scene decoration throughout the {what}.")


def stage_directive(stage: str) -> str:
    """Adapted from MCRF Section 3 (two-stage workflow)."""
    if stage == "composition":
        return ("Stage one, composition: place every listed character in the scene at the right count, "
                "positions, and relative sizes; set the camera angle, framing, environment, and lighting; keep "
                "each silhouette readable with clear space between characters. Fine detail comes in stage two.")
    return ("Stage two, fidelity refinement: keep this composition, camera, and lighting as they are, and refine "
            "each character to match their reference: restore signature details, outfit colors, faces, hair, "
            "proportions, and relative scale, and keep every feature on its own character.")


def full_text(root: Path) -> str:
    """MCRF Section 2 (the Standard prompt), verbatim words, Markdown markup removed."""
    path = root / THIRD_PARTY_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DataError(f"MCRF text not found at {THIRD_PARTY_FILE.as_posix()}.", code="AVPL-D002") from exc
    m = re.search(r"^## 2\..*?$(.*?)^## 3\.", text, re.S | re.M)
    if not m:
        raise DataError(f"MCRF Section 2 not found in {THIRD_PARTY_FILE.as_posix()}.", code="AVPL-D001")
    parts: list[str] = []
    for para in re.split(r"\n\s*\n", m.group(1)):
        para = re.sub(r"\s+", " ", para).strip()
        if not para:
            continue
        heading = para.startswith("#") or (para.startswith("**") and para.endswith("**"))
        para = re.sub(r"^#+\s*", "", para).replace("**", "").replace("\\|", "|").strip()
        if heading and not para.endswith((":", ".")):
            para += ":"
        parts.append(para)
    return " ".join(parts)


def checklist(roster: list[dict[str, Any]], count: int) -> list[str]:
    """Review questions adapted from MCRF Section 10 (final validation)."""
    items = [
        f"Is every listed character present ({count} in total)?",
        f"Is the count exactly {count}, with nobody duplicated, merged, or replaced by a generic figure?",
        "Does each character keep their identity: face, hair, skin tone, and proportions as in their reference?",
    ]
    sigs = [f"{r['label']}: {'; '.join(r['signature'])}" for r in roster if r.get("signature")]
    items.append("Are the signature outfits, accessories, and equipment present"
                 + (" (" + " | ".join(sigs) + ")?" if sigs else "?"))
    items += [
        "Has any feature (clothing, color, gear, insignia, hairstyle) moved from one character to another?",
        "Are similar-looking characters still easy to tell apart?",
    ]
    scales = [f"{r['label']}: {r['scale']}" for r in roster if r.get("scale")]
    items.append("Are the relative sizes right" + (" (" + " | ".join(scales) + ")?" if scales else "?"))
    items += [
        "Is the composition readable, with no identity-defining feature cropped or hidden by overlap?",
        "Was any defining detail lost to simplification? If so, change the composition, not the character.",
    ]
    return items
