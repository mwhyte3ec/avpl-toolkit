"""Motion-specificity levels for compile and lint (0.1.0.dev7).

Grok Imagine resolves motion logic more reliably from loose keyword-style
motion prompts than from beat-by-beat choreography. Levels:

- loose: subject, action, mood keywords, and camera only; no beat-by-beat.
- guided: loose plus one start beat and one end beat.
- choreographed: full step-by-step motion, including timing spans.

The resolved level is (most specific first): the clip's MOTION_SPECIFICITY
line, a scene-scoped MOTION_SPECIFICITY, a document-header line, the project
sheet, config, then the profile default. Stills and audio have no level
(N/A). A video profile with no default compiles at choreographed, so older
or third-party profiles keep their previous wording.
"""

from __future__ import annotations

import re
from typing import Any

from .analysis import SPAN_RE, parse_mover
from .model import Clip, Document, Statement

LEVELS = ("loose", "guided", "choreographed")

# Default lint caps. Structured MOVER timing / contact: / end: fields are not
# counted (the compiler maps those fields to the level). Prose inside
# action, direction, and extra fields is counted. Override per profile
# ([lint.motion_specificity]), or in config ([motion_specificity_limits.<level>]).
DEFAULT_LIMITS: dict[str, dict[str, int]] = {
    "loose": {
        "max_beats": 2,
        "max_time_spans": 0,
        "max_clauses": 8,
        "max_motion_words": 60,
    },
    "guided": {
        "max_beats": 3,
        "max_time_spans": 1,
        "max_clauses": 12,
        "max_motion_words": 100,
    },
    "choreographed": {
        "max_beats": 16,
        "max_time_spans": 16,
        "max_clauses": 32,
        "max_motion_words": 250,
    },
}

# Step markers in free-prose motion. Bare "next" is omitted (too often
# "next to the door"). Structured "0.0-3.5s" lives in the timing field.
BEAT_MARK_RE = re.compile(
    r"\b(?:and then|after that|after which|afterwards|then)\b",
    re.I,
)
TIME_CUE_RE = re.compile(
    r"\b(?:at|from|between)\s+\d+(?:\.\d+)?\s*(?:s|sec|seconds?)?\b"
    r"|\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?\s*s\b"
    r"|\bcontact at\b",
    re.I,
)
CLAUSE_SPLIT_RE = re.compile(r"\s*[;,]\s*")
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")


def normalize_level(value: str | None) -> str | None:
    """Return a canonical level, or None if value is empty. Raise ValueError if invalid."""
    if value is None:
        return None
    text = str(value).strip().lower().replace("_", "-")
    if not text:
        return None
    aliases = {
        "loose": "loose",
        "keyword": "loose",
        "keywords": "loose",
        "guided": "guided",
        "guide": "guided",
        "choreographed": "choreographed",
        "choreograph": "choreographed",
        "full": "choreographed",
        "step-by-step": "choreographed",
        "stepbystep": "choreographed",
    }
    if text not in aliases:
        raise ValueError(text)
    return aliases[text]


def parse_level_text(text: str) -> tuple[str | None, str | None]:
    """Parse a MOTION_SPECIFICITY value. Returns (level, invalid_token)."""
    raw = text.strip()
    if not raw:
        return None, None
    # Allow "loose" or "level=loose" / "motion=loose".
    if "=" in raw.split()[0] or raw.lower().startswith("level=") or raw.lower().startswith("motion="):
        _, _, raw = raw.partition("=")
        raw = raw.strip()
    try:
        return normalize_level(raw), None
    except ValueError:
        return None, raw.strip()


def profile_default(profile: dict[str, Any] | None) -> str | None:
    """The profile's default level, or None when the kind is not video / field omitted."""
    if not profile or profile.get("kind") != "video":
        return None
    raw = profile.get("motion_specificity")
    if raw is None:
        raw = (profile.get("compile") or {}).get("motion_specificity")
    if raw is None:
        return None
    try:
        return normalize_level(str(raw))
    except ValueError:
        return None


def implicit_video_default(profile: dict[str, Any] | None) -> str | None:
    """Level used when a video profile omits the field: choreographed (legacy wording)."""
    if not profile or profile.get("kind") != "video":
        return None
    stated = profile_default(profile)
    return stated if stated is not None else "choreographed"


def _statement_level(stmt: Statement | None) -> tuple[str | None, Statement | None, str | None]:
    if stmt is None:
        return None, None, None
    level, invalid = parse_level_text(stmt.value)
    return level, stmt, invalid


def resolve(
    clip: Clip,
    profile: dict[str, Any] | None,
    *,
    project: Any | None = None,
    config: dict[str, Any] | None = None,
    doc: Document | None = None,
) -> dict[str, Any]:
    """Resolve the effective level for a clip.

    Returns keys: level (str|None), source (str), statement (Statement|None),
    invalid (str|None) when a provided value is not a known level.
    """
    if profile is not None and profile.get("kind") != "video":
        return {"level": None, "source": "n/a", "statement": None, "invalid": None}

    stmt = clip.get("MOTION_SPECIFICITY") if clip is not None else None
    if stmt is not None:
        level, _, invalid = _statement_level(stmt)
        film_header = list(doc.header) if doc is not None else []
        if stmt in (clip.statements if clip is not None else []):
            source = "clip"
        elif stmt in film_header:
            source = "header"
        else:
            source = "scene"
        return {"level": level, "source": source, "statement": stmt, "invalid": invalid}

    project_data = getattr(project, "data", None) if project is not None else None
    if isinstance(project_data, dict) and project_data.get("motion_specificity"):
        raw = project_data.get("motion_specificity")
        try:
            return {"level": normalize_level(str(raw)), "source": "project",
                    "statement": None, "invalid": None}
        except ValueError:
            return {"level": None, "source": "project", "statement": None, "invalid": str(raw)}

    cfg = config or {}
    if cfg.get("motion_specificity"):
        raw = cfg.get("motion_specificity")
        try:
            return {"level": normalize_level(str(raw)), "source": "config",
                    "statement": None, "invalid": None}
        except ValueError:
            return {"level": None, "source": "config", "statement": None, "invalid": str(raw)}

    stated = profile_default(profile)
    if stated is not None:
        return {"level": stated, "source": "profile", "statement": None, "invalid": None}
    implicit = implicit_video_default(profile)
    if implicit is not None:
        return {"level": implicit, "source": "implicit", "statement": None, "invalid": None}
    return {"level": None, "source": "n/a", "statement": None, "invalid": None}


def limits_for(level: str, profile: dict[str, Any] | None = None,
               config: dict[str, Any] | None = None) -> dict[str, int]:
    """Merge default caps with optional profile and config overrides."""
    base = dict(DEFAULT_LIMITS[level])
    cfg = (config or {}).get("motion_specificity_limits") or {}
    table = cfg.get(level) if isinstance(cfg, dict) else None
    if isinstance(table, dict):
        _apply_limit_overrides(base, table)
    lint_cfg = ((profile or {}).get("lint") or {}).get("motion_specificity") or {}
    if isinstance(lint_cfg, dict):
        _apply_limit_overrides(base, lint_cfg)
    return base


def _apply_limit_overrides(base: dict[str, int], table: dict[str, Any]) -> None:
    for key in ("max_beats", "max_time_spans", "max_clauses", "max_motion_words"):
        if key in table and table[key] is not None:
            base[key] = int(table[key])


def split_beats(text: str) -> list[str]:
    """Split prose on then/after-that markers."""
    if not text or not text.strip():
        return []
    parts = [p.strip(" ,;") for p in BEAT_MARK_RE.split(text) if p and p.strip(" ,;")]
    return parts or [text.strip()]


def first_beat(text: str) -> str:
    beats = split_beats(text)
    return beats[0] if beats else text


def first_and_last_beats(text: str) -> str:
    beats = split_beats(text)
    if len(beats) <= 1:
        return text.strip()
    return f"{beats[0]}, then {beats[-1]}"


def _clauses(text: str) -> list[str]:
    return [p.strip() for p in CLAUSE_SPLIT_RE.split(text) if p.strip()]


def clause_has_steps(text: str) -> bool:
    return bool(BEAT_MARK_RE.search(text) or TIME_CUE_RE.search(text))


def _leading_path(text: str) -> str:
    """Keep leading comma-clauses until the first step-by-step clause.

    Mid-action asides such as "they do not advance" after a "then" clause
    are dropped. If the first clause is itself a then-chain, return the
    first beat of the whole text.
    """
    parts = _clauses(text)
    if not parts:
        return text
    leading: list[str] = []
    for part in parts:
        if clause_has_steps(part):
            break
        leading.append(part)
    if leading:
        return ", ".join(leading)
    return first_beat(text)


def direction_for_level(text: str, level: str) -> str:
    """Filter a direction/path field down to the wording the level allows."""
    if not text or level == "choreographed":
        return text
    if not clause_has_steps(text) and not TIME_CUE_RE.search(text):
        return text
    start = _leading_path(text)
    if level == "loose":
        return start
    beats = split_beats(text)
    last = beats[-1] if beats else ""
    if last and last.strip().lower() not in start.strip().lower() and last.strip() != start.strip():
        return f"{start}, then {last}"
    return start


def measure_prose(text: str) -> dict[str, int]:
    """Beat, time-span, clause, and word counts for authored motion prose."""
    text = (text or "").strip()
    if not text:
        return {"beats": 0, "time_spans": 0, "clauses": 0, "motion_words": 0}
    markers = len(BEAT_MARK_RE.findall(text))
    beats = markers + 1 if markers else 1
    time_spans = len(SPAN_RE.findall(text)) + len(
        [m for m in TIME_CUE_RE.finditer(text) if not SPAN_RE.search(m.group(0) or "")]
    )
    # Count span matches once (SPAN_RE is also a time cue).
    time_spans = len(SPAN_RE.findall(text))
    time_spans += sum(1 for m in TIME_CUE_RE.finditer(text) if not SPAN_RE.search(m.group(0)))
    clauses = max(1, len(_clauses(text)))
    words = len(WORD_RE.findall(text))
    return {"beats": beats, "time_spans": time_spans, "clauses": clauses, "motion_words": words}


def _add_measures(total: dict[str, int], part: dict[str, int]) -> None:
    for key in total:
        total[key] += part[key]


def authored_motion_prose(stmt: Statement) -> tuple[str, Statement]:
    """The free-prose motion portion of a MOVER, ENTER, EXIT, or CAMERA line."""
    if stmt.key == "MOVER":
        mp = parse_mover(stmt)
        bits = []
        if mp.action:
            bits.append(mp.action.without_attrs())
        if mp.direction:
            bits.append(mp.direction.without_attrs())
        for extra in mp.extra:
            bits.append(extra.without_attrs())
        return ", ".join(b for b in bits if b), stmt
    if stmt.key in {"ENTER", "EXIT"}:
        # Subject, from=/to=/via=/at= attributes, and end: are structured.
        # Remaining fields are free-prose effect detail (linted for step lists).
        bits = []
        fields = [f.without_attrs() for f in stmt.fields]
        for i, text in enumerate(fields):
            if i == 0:
                continue
            low = text.lower()
            if low.startswith("end:"):
                continue
            if re.match(r"(from|to|via|at)\s*=", low):
                continue
            if text:
                bits.append(text)
        return ", ".join(bits), stmt
    if stmt.key == "CAMERA":
        fields = [f.without_attrs() for f in stmt.fields]
        # move | direction | amount | timing | lens — count direction only
        # (timing is structured). amount is qualitative, not choreography.
        direction = fields[1] if len(fields) > 1 else ""
        return direction, stmt
    return stmt.value, stmt


def clip_motion_sources(clip: Clip) -> list[tuple[str, Statement]]:
    """Authored motion prose per statement, for lint."""
    out: list[tuple[str, Statement]] = []
    for key in ("MOVER", "ENTER", "EXIT", "CAMERA"):
        for stmt in clip.all(key):
            prose, src = authored_motion_prose(stmt)
            if prose.strip():
                out.append((prose, src))
    return out


def exceeds(prose: str, level: str, caps: dict[str, int]) -> list[tuple[str, int, int]]:
    """List (cap_name, observed, limit) for each cap the prose is over."""
    meas = measure_prose(prose)
    key_map = {
        "beats": "max_beats",
        "time_spans": "max_time_spans",
        "clauses": "max_clauses",
        "motion_words": "max_motion_words",
    }
    over = []
    for obs_key, cap_key in key_map.items():
        limit = caps[cap_key]
        observed = meas[obs_key]
        if observed > limit:
            over.append((cap_key, observed, limit))
    return over


def describe_over(over: list[tuple[str, int, int]]) -> str:
    labels = {
        "max_beats": "beats",
        "max_time_spans": "time spans",
        "max_clauses": "clauses",
        "max_motion_words": "motion words",
    }
    return ", ".join(f"{n} {labels[k]} (limit {lim})" for k, n, lim in over)


__all__ = [
    "LEVELS",
    "DEFAULT_LIMITS",
    "normalize_level",
    "parse_level_text",
    "profile_default",
    "implicit_video_default",
    "resolve",
    "limits_for",
    "split_beats",
    "first_beat",
    "first_and_last_beats",
    "direction_for_level",
    "measure_prose",
    "clip_motion_sources",
    "exceeds",
    "describe_over",
    "clause_has_steps",
]
