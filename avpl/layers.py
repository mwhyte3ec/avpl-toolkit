"""Layer plans (LAYERS, SPLIT) and asset provenance (PROVENANCE).

Added in 0.1.0.dev5 from the A9 proposals 14 to 17 (see docs/REFERENCES.md,
entries R12, R15 and R16):

* 14: a still can carry a named layer stack plus a local-motion plan, so a
  lyric-video idle is animated locally instead of asking a video model to
  invent depth.
* 15: a coarse split can be split again, part by part (``SPLIT``).
* 16: ``order`` is part of the spec. AVPL fixes it as BACK-TO-FRONT (the
  first name is painted first, so it is the farthest back; the last name
  sits in front). The credited sources list parts front-to-back; AVPL
  states its own direction once so the two are never mixed.
* 17: ``PROVENANCE`` keeps the recipe (generator, prompt reference, settings,
  license) with the asset it made.

Everything here is pure and offline: functions take parsed statements and
return new immutable values. Nothing is compiled into a model prompt; the
plan is data for a local compositor, and the build/explain results carry it
under their own optional keys. No code, text or data from the credited
sources is copied; only the ideas are used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .model import ATTR_NAMES, Statement

ORDER_DIRECTION = "back-to-front"
# "About a dozen" coarse parts is where a nested split starts to pay (A9 / item 15).
COARSE_LAYER_LIMIT = 12

ATTRIBUTION = (
    "Layer-plan ideas credit: Ming-Image-0.2-Design-Layer by inclusionAI (MIT) and the "
    "Ming FineQuant ComfyUI pack by StudioYebisu (MIT); asset-provenance idea credit: "
    "Scenario 3D Collection by Scenario (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). "
    "Ideas only: no code, weights, data or images from those projects are included. "
    "See docs/REFERENCES.md."
)
NOT_COMPILED = (
    "LAYERS, SPLIT and PROVENANCE are not compiled into a model prompt; the layer plan and "
    "the provenance records are returned as data for a local compositor and for the asset log."
)

LAYER_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_SPLIT_RE = re.compile(r"[,;]")
_PAIR_RE = re.compile(r"^\s*([A-Za-z][\w -]*?)\s*=\s*([A-Za-z0-9_-]+)\s*$")
_KV_RE = re.compile(r"([A-Za-z_][\w-]*)=(\S+)")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
_UNC_PREFIX = chr(92) * 2  # two backslashes: a UNC path (\\server\share)
_ROOT_PREFIX = chr(92)  # a single leading backslash is a Windows drive-root path
PROVENANCE_KEYS = ("generator", "version", "prompt_ref", "input", "settings", "license")


# --------------------------------------------------------------------- values
@dataclass(frozen=True)
class Issue:
    """A problem found while reading a statement. ``kind`` maps to a lint code in lint.py."""

    kind: str
    message: str
    hint: str
    stmt: Statement


@dataclass(frozen=True)
class SplitSpec:
    parent: str
    order: tuple[str, ...]
    motion: tuple[tuple[str, str], ...]
    stmt: Statement


@dataclass(frozen=True)
class LayerSpec:
    file: str | None
    order: tuple[str, ...]
    motion: tuple[tuple[str, str], ...]
    stmt: Statement


@dataclass(frozen=True)
class Analysis:
    """Everything read from one clip: the stack, its splits, and any issues."""

    layers: LayerSpec | None
    splits: tuple[SplitSpec, ...]
    issues: tuple[Issue, ...]
    applied: tuple[SplitSpec, ...] = ()  # the splits that were valid, in document order


@dataclass(frozen=True)
class Provenance:
    file: str
    generator: str | None
    version: str | None
    prompt_ref: str | None
    input: str | None
    settings: tuple[tuple[str, str], ...]
    license: str | None
    stmt: Statement


# ------------------------------------------------------------------- helpers
def norm_id(text: str) -> str:
    """Normalise a layer name: lower case, spaces and hyphens become underscores."""
    return re.sub(r"[\s\-]+", "_", text.strip().lower())


def _labelled(stmt: Statement, label: str) -> str | None:
    """Value of the first field written ``label: value``, or None."""
    prefix = label.lower() + ":"
    for fld in stmt.fields:
        if fld.lower.lstrip().startswith(prefix):
            return fld.text.strip()[len(prefix):].strip()
    return None


def _ids(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    return tuple(norm_id(p) for p in _SPLIT_RE.split(raw) if p.strip())


def _motion(raw: str | None) -> tuple[tuple[tuple[str, str], ...], tuple[str, ...]]:
    """(layer, motion) pairs from ``a=sway, b=blink``, plus any malformed pieces."""
    pairs: list[tuple[str, str]] = []
    bad: list[str] = []
    for piece in _SPLIT_RE.split(raw or ""):
        if not piece.strip():
            continue
        m = _PAIR_RE.match(piece)
        if m:
            pairs.append((norm_id(m.group(1)), m.group(2).lower().replace("-", "_")))
        else:
            bad.append(piece.strip())
    return tuple(pairs), tuple(bad)


def _first_attr(stmt: Statement, name: str) -> str | None:
    value = stmt.attrs().get(name)
    return value or None


def _id_issues(ids: Sequence[str], stmt: Statement, where: str) -> list[Issue]:
    """Bad characters, reserved attribute names, and duplicates inside one order list."""
    out: list[Issue] = []
    seen: set[str] = set()
    reserved = ", ".join(ATTR_NAMES)
    for ident in ids:
        if ident in ATTR_NAMES:
            out.append(Issue(
                "order",
                f"{where} names {ident!r}, which is reserved because it is also an attribute name.",
                f"Choose a different id (for example face_base, not file). Reserved words are {reserved}.",
                stmt))
        elif not LAYER_ID_RE.match(ident):
            out.append(Issue(
                "order",
                f"{where} names {ident!r}, which is not a valid layer id.",
                "Use lower_snake_case starting with a letter (back_hair, front_hair).",
                stmt))
        elif ident in seen:
            out.append(Issue(
                "order", f"{where} lists {ident!r} more than once.",
                "Each layer appears once. Order is back-to-front, so a name cannot be in two places.", stmt))
        seen.add(ident)
    return out


# --------------------------------------------------------------------- reading
def read_layers(stmt: Statement) -> tuple[LayerSpec, list[Issue]]:
    order = _ids(_labelled(stmt, "order"))
    motion, bad = _motion(_labelled(stmt, "motion"))
    issues = _id_issues(order, stmt, "LAYERS order")
    if not order:
        issues.append(Issue(
            "order", "LAYERS has no order: field.",
            "Write LAYERS: file=<still> | order: background, body, face, front_hair "
            f"(listed {ORDER_DIRECTION}: first is farthest back).", stmt))
    for piece in bad:
        issues.append(Issue("motion", f"LAYERS motion entry {piece!r} is not layer=motion.",
                            "Write motion: front_hair=sway, eyes=blink.", stmt))
    return LayerSpec(_first_attr(stmt, "file"), order, motion, stmt), issues


def read_split(stmt: Statement) -> tuple[SplitSpec, list[Issue]]:
    parent = norm_id(stmt.fields[0].without_attrs()) if stmt.fields else ""
    if ":" in parent:  # the first field was a label, so no parent was given
        parent = ""
    order = _ids(_labelled(stmt, "order"))
    motion, bad = _motion(_labelled(stmt, "motion"))
    issues = _id_issues(order, stmt, "SPLIT order")
    if not parent:
        issues.append(Issue("split", "SPLIT does not name the layer it splits.",
                            "Write SPLIT: eyes | order: sclera, iris, lashes.", stmt))
    if not order:
        issues.append(Issue("split", "SPLIT has no order: field.",
                            "List the child layers back-to-front after the parent.", stmt))
    for piece in bad:
        issues.append(Issue("motion", f"SPLIT motion entry {piece!r} is not layer=motion.",
                            "Write motion: iris=drift.", stmt))
    return SplitSpec(parent, order, motion, stmt), issues


def analyze(statements: Iterable[Statement]) -> Analysis:
    """Read a clip's LAYERS and SPLIT lines and check how they fit together."""
    stmts = list(statements)
    layer_stmts = [s for s in stmts if s.key == "LAYERS"]
    split_stmts = [s for s in stmts if s.key == "SPLIT"]
    issues: list[Issue] = []
    layers: LayerSpec | None = None
    if layer_stmts:
        layers, found = read_layers(layer_stmts[-1])
        issues += found
        issues += [Issue("order", "A clip has more than one LAYERS line; only the last is used.",
                         "Keep one LAYERS line per clip and use SPLIT for finer parts.", s)
                   for s in layer_stmts[:-1]]
    splits: list[SplitSpec] = []
    for stmt in split_stmts:
        spec, found = read_split(stmt)
        splits.append(spec)
        issues += found
    if split_stmts and layers is None:
        issues.append(Issue("split", "SPLIT needs a LAYERS line in the same clip.",
                            "Add LAYERS first, then split one of its parts.", split_stmts[0]))
        return Analysis(None, tuple(splits), tuple(issues))
    if layers is None:
        return Analysis(None, tuple(splits), tuple(issues))

    # Walk the splits in document order, each replacing one current leaf by its children.
    stack: tuple[str, ...] = layers.order
    known: set[str] = set(layers.order)
    applied: list[SplitSpec] = []
    for spec in splits:
        if not spec.parent or not spec.order:
            continue  # read_split already reported the missing parent or order
        if spec.parent not in stack:
            reason = ("was already split" if spec.parent in known else "is not a layer in this clip")
            issues.append(Issue("split", f"SPLIT {spec.parent!r} {reason}.",
                                "Split a part that is currently in the stack, in document order.", spec.stmt))
            continue
        clash = [c for c in spec.order if c in known]
        if clash:
            issues.append(Issue("split", f"SPLIT {spec.parent!r} reuses layer ids {', '.join(clash)}.",
                                "Children need new ids, for example eyes -> eye_white, iris, lashes.", spec.stmt))
            continue
        if not spec.order:
            continue
        stack = _replace(stack, spec.parent, spec.order)
        known |= set(spec.order)
        applied.append(spec)
    # If order is missing, AVPL-L148 already explains the real problem;
    # do not also fire AVPL-L150 for every motion name.
    if layers.order:
        issues += _unknown_motion(layers, splits, known)
    return Analysis(layers, tuple(splits), tuple(issues), tuple(applied))


def _replace(stack: tuple[str, ...], parent: str, children: tuple[str, ...]) -> tuple[str, ...]:
    """New stack with `parent` swapped, in place, for its back-to-front `children`."""
    out: list[str] = []
    for ident in stack:
        out.extend(children if ident == parent else (ident,))
    return tuple(out)


def _unknown_motion(layers: LayerSpec, splits: Sequence[SplitSpec], known: set[str]) -> list[Issue]:
    entries = [(layers.stmt, name) for name, _ in layers.motion]
    entries += [(s.stmt, name) for s in splits for name, _ in s.motion]
    return [Issue("motion", f"motion names {name!r}, which is not a layer in this plan.",
                  "Name only layers listed in LAYERS order or created by a SPLIT.", stmt)
            for stmt, name in entries if name not in known]


# ------------------------------------------------------------------ the plan
def flat_stack(analysis: Analysis) -> tuple[str, ...]:
    """Final back-to-front leaf stack, with every valid SPLIT applied."""
    if analysis.layers is None:
        return ()
    return _fold(analysis.layers.order, analysis.applied)


def _fold(stack: tuple[str, ...], splits: Sequence[SplitSpec]) -> tuple[str, ...]:
    """Apply already-validated splits, in order, to a stack (a left fold; no mutation)."""
    for spec in splits:
        stack = _replace(stack, spec.parent, spec.order)
    return stack


def top_level_count(analysis: Analysis) -> int:
    return len(analysis.layers.order) if analysis.layers else 0


def build_plan(analysis: Analysis, clip_index: int, term_lookup: Any = None) -> dict[str, Any] | None:
    """Plain-data plan for one clip: order, splits, and the per-layer local-motion plan.

    ``term_lookup`` is an optional ``text -> term dict | None`` (a Vocab lookup bound to
    the ``layers`` group) used to name a known motion; unknown motions are kept verbatim.
    """
    if analysis.layers is None:
        return None
    motion: dict[str, str] = dict(analysis.layers.motion)
    parent_of: dict[str, str] = {}
    for spec in analysis.applied:
        for name, text in spec.motion:
            motion[name] = text
        for child in spec.order:
            parent_of.setdefault(child, spec.parent)
    stack = flat_stack(analysis)
    plan = []
    for depth, name in enumerate(stack):
        text, inherited = motion.get(name), None
        if text is None:  # a child with no motion of its own follows its parent's
            ancestor = parent_of.get(name)
            while ancestor is not None and ancestor not in motion:
                ancestor = parent_of.get(ancestor)
            if ancestor is not None:
                text, inherited = motion[ancestor], ancestor
        term = term_lookup(f"layer motion {text}") if (text and term_lookup) else None
        row: dict[str, Any] = {"layer": name, "depth": depth, "motion": text or "none"}
        if term:
            row["term"] = term["id"]
        if name in parent_of:
            row["parent"] = parent_of[name]
        if inherited:
            row["motion_from"] = inherited
        plan.append(row)
    return {
        "clip": clip_index,
        "file": analysis.layers.file,
        "order_direction": ORDER_DIRECTION,
        "order": list(analysis.layers.order),
        "splits": [{"from": s.parent, "order": list(s.order)} for s in analysis.applied],
        "stack": list(stack),
        "layer_count": len(stack),
        "local_plan": plan,
    }


def layers_result(plans: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    """Top-level ``layers`` object for build/explain, or None when no clip has a plan."""
    if not plans:
        return None
    return {"clips": sorted(plans, key=lambda p: p["clip"]), "order_direction": ORDER_DIRECTION,
            "attribution": ATTRIBUTION, "note": NOT_COMPILED}


# ---------------------------------------------------------------- provenance
def read_provenance(stmt: Statement) -> tuple[Provenance, list[Issue]]:
    file = _first_attr(stmt, "file") or ""
    values = {key: _labelled(stmt, key) for key in PROVENANCE_KEYS}
    settings = tuple(sorted(_KV_RE.findall(values["settings"] or "")))
    issues: list[Issue] = []
    if not file:
        issues.append(Issue("provenance", "PROVENANCE has no file= naming the asset it describes.",
                            "Write PROVENANCE: file=mira-face.jpg | generator: grok-imagine | prompt_ref: prompts/mira-face.txt.",
                            stmt))
    if not values["generator"]:
        issues.append(Issue("provenance", "PROVENANCE has no generator: field.",
                            "Name the tool or model that made the asset (and version: when known).", stmt))
    if not values["prompt_ref"] and not values["input"]:
        issues.append(Issue("provenance", "PROVENANCE has neither prompt_ref: nor input:, so the recipe cannot be repeated.",
                            "Point prompt_ref: at the saved prompt file, and input: at the source image if there was one.",
                            stmt))
    for label in ("prompt_ref", "input"):
        problem = path_problem(values[label])
        if problem:
            issues.append(Issue("provenance", f"PROVENANCE {label}: {problem}",
                                "Use a project-relative path with forward slashes (prompts/mira-face.txt), "
                                "so the record is portable and holds no personal path.", stmt))
    return Provenance(file, values["generator"], values["version"], values["prompt_ref"], values["input"],
                      settings, values["license"], stmt), issues


def show_path(path: str) -> str:
    """Quote a path for a lint message without Python-repr backslash doubling."""
    return '"' + path.replace('"', "'") + '"'


def path_problem(path: str | None) -> str | None:
    """Why a recorded path is not portable, or None. Pure text checks: no filesystem access.

    The checks are the same on Windows and Linux: a leading slash or a drive
    letter is always treated as absolute, even if the local OS would not.
    """
    if not path:
        return None
    p = path.strip()
    shown = show_path(p)
    if _WINDOWS_DRIVE_RE.match(p):
        return f"{shown} is a Windows drive path."
    if p.startswith(_UNC_PREFIX):
        return f"{shown} is a network (UNC) path."
    if p.startswith(_ROOT_PREFIX):
        return f"{shown} is an absolute path."
    if p.startswith("~"):
        return f"{shown} is a home-relative path."
    if p.startswith("/"):
        return f"{shown} is an absolute path."
    if "\\" in p:
        return f"{shown} uses backslashes."
    if ".." in p.split("/"):
        return f"{shown} climbs out of the project with '..'."
    return None


def provenance_records(statements: Iterable[Statement]) -> tuple[list[Provenance], list[Issue]]:
    records: list[Provenance] = []
    issues: list[Issue] = []
    for stmt in statements:
        if stmt.key != "PROVENANCE":
            continue
        rec, found = read_provenance(stmt)
        records.append(rec)
        issues += found
    seen: dict[str, Provenance] = {}
    for rec in records:
        if rec.file and rec.file in seen:
            issues.append(Issue("provenance", f"PROVENANCE for {rec.file!r} appears twice.",
                                "Keep one record per asset file.", rec.stmt))
        seen.setdefault(rec.file, rec)
    return records, issues


def referenced_files(statements: Iterable[Statement]) -> list[tuple[str, Statement]]:
    """Asset files the document points at (START, END, MID, LAYERS), in order, first use only."""
    out: dict[str, Statement] = {}
    for stmt in statements:
        if stmt.key in ("START", "END", "MID", "LAYERS"):
            name = _first_attr(stmt, "file")
            if name:
                out.setdefault(name, stmt)
    return list(out.items())


def missing_provenance(statements: Sequence[Statement], records: Sequence[Provenance]) -> list[tuple[str, Statement]]:
    """Referenced files with no record. Opt-in: a document with no PROVENANCE line reports nothing."""
    if not records:
        return []
    have = {r.file for r in records}
    return [(name, stmt) for name, stmt in referenced_files(statements) if name not in have]


def provenance_result(records: Sequence[Provenance]) -> dict[str, Any] | None:
    if not records:
        return None
    rows = []
    for rec in records:
        row: dict[str, Any] = {"file": rec.file, "generator": rec.generator}
        for key in ("version", "prompt_ref", "input", "license"):
            value = getattr(rec, key)
            if value:
                row[key] = value
        if rec.settings:
            row["settings"] = dict(rec.settings)
        rows.append(row)
    return {"records": rows, "attribution": ATTRIBUTION, "note": NOT_COMPILED}
