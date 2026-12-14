"""Validate AVPL data files and result goldens against the repo JSON Schemas.

Standard library only. Compatible with Python 3.12+ (also runs on 3.13).
This module holds the stdlib JSON Schema subset validator used by the
library (`avpl.data`) and by `avpl validate-data`. `tools/validate_data.py`
is a thin wrapper kept for Phase 0 compatibility.

Exit codes: 0 = all files valid, 3 = data or schema error, 2 = usage.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

# Keywords the subset validator understands. Others are ignored if they are
# annotation-only; unknown applied keywords are reported.
_ANNOTATION_KEYS = {
    "$schema",
    "$id",
    "$defs",
    "definitions",
    "title",
    "description",
    "default",
    "examples",
}
_APPLIED_KEYS = {
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "const",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "minItems",
    "maxItems",
    "uniqueItems",
    "pattern",
    "$ref",
    "oneOf",
    "anyOf",
    "allOf",
}

KindMap = {
    "profiles": "profile.schema.json",
    "vocab": "vocab.schema.json",
    "lang": "lang.schema.json",
}


class SchemaError(Exception):
    """A schema file itself is unusable."""


def find_repo_root(explicit: Path | None = None) -> Path:
    """Locate the avpl-toolkit root (a directory that has schemas/ and profiles/)."""
    if explicit is not None:
        root = explicit.resolve()
        if not (root / "schemas").is_dir() or not (root / "profiles").is_dir():
            raise SystemExit(
                f"error: --root {root} does not contain schemas/ and profiles/"
            )
        return root
    here = Path(__file__).resolve().parent
    bundled = here / "toolkit"
    candidates = [here, bundled, *here.parents, Path.cwd(), *Path.cwd().resolve().parents]
    seen: set[Path] = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        if (cand / "schemas").is_dir() and (cand / "profiles").is_dir():
            return cand
    raise SystemExit(
        "error: could not find the avpl-toolkit root "
        "(expected a directory containing schemas/ and profiles/)"
    )


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SchemaError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SchemaError(f"invalid JSON in {path}: {exc}") from exc


def load_toml(path: Path) -> Any:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"invalid TOML in {path}: {exc}") from exc


def resolve_ref(root_schema: dict[str, Any], ref: str) -> dict[str, Any]:
    if not ref.startswith("#/"):
        raise SchemaError(f"unsupported $ref (only in-document #/ refs): {ref}")
    node: Any = root_schema
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise SchemaError(f"unresolved $ref: {ref}")
        node = node[part]
    if not isinstance(node, dict):
        raise SchemaError(f"$ref {ref} did not resolve to an object schema")
    return node


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return _is_integer(value)
    if expected == "number":
        return _is_number(value)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    raise SchemaError(f"unsupported type name in schema: {expected}")


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def validate(
    instance: Any,
    schema: dict[str, Any],
    root_schema: dict[str, Any] | None = None,
    path: str = "$",
) -> list[str]:
    """Return a list of error strings for a JSON-Schema subset."""
    if root_schema is None:
        root_schema = schema
    errors: list[str] = []

    unknown = set(schema) - _ANNOTATION_KEYS - _APPLIED_KEYS
    if unknown:
        # Do not fail data files because the schema used a keyword we skipped;
        # report it so a schema author can see the gap.
        errors.append(
            f"{path}: schema uses unsupported keyword(s): {', '.join(sorted(unknown))}"
        )

    if "$ref" in schema:
        try:
            target = resolve_ref(root_schema, schema["$ref"])
        except SchemaError as exc:
            return [f"{path}: {exc}"]
        # Sibling keywords beside $ref are ignored in this subset (draft-04 style
        # would combine them; our schemas put constraints on the target).
        return validate(instance, target, root_schema, path)

    if "allOf" in schema:
        for i, sub in enumerate(schema["allOf"]):
            errors.extend(validate(instance, sub, root_schema, f"{path}.allOf[{i}]"))
    if "anyOf" in schema:
        if not any(not validate(instance, sub, root_schema, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: value does not match any of the anyOf schemas")
    if "oneOf" in schema:
        matches = [
            sub
            for sub in schema["oneOf"]
            if not validate(instance, sub, root_schema, path)
        ]
        if len(matches) != 1:
            errors.append(
                f"{path}: value matches {len(matches)} oneOf schemas (expected 1)"
            )

    if "type" in schema:
        expected = schema["type"]
        type_list = expected if isinstance(expected, list) else [expected]
        if not any(_type_ok(instance, name) for name in type_list):
            errors.append(
                f"{path}: expected type {expected!r}, got {type(instance).__name__}"
            )
            return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not in enum {schema['enum']}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(
                f"{path}: string shorter than minLength {schema['minLength']}"
            )
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(
                f"{path}: string longer than maxLength {schema['maxLength']}"
            )
        if "pattern" in schema:
            try:
                matched = re.search(schema["pattern"], instance)
            except re.error as exc:
                errors.append(f"{path}: invalid pattern in schema: {exc}")
                matched = None
            if not matched:
                errors.append(
                    f"{path}: {instance!r} does not match pattern {schema['pattern']!r}"
                )

    if _is_number(instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} is below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} is above maximum {schema['maximum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(
                f"{path}: array shorter than minItems {schema['minItems']}"
            )
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(
                f"{path}: array longer than maxItems {schema['maxItems']}"
            )
        if schema.get("uniqueItems"):
            canon = [_canonical(item) for item in instance]
            if len(canon) != len(set(canon)):
                errors.append(f"{path}: array items are not unique")
        if "items" in schema and isinstance(schema["items"], dict):
            for i, item in enumerate(instance):
                errors.extend(
                    validate(item, schema["items"], root_schema, f"{path}[{i}]")
                )

    if isinstance(instance, dict):
        required = schema.get("required") or []
        for key in required:
            if key not in instance:
                errors.append(f"{path}: missing required property {key!r}")
        props = schema.get("properties") or {}
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            child = f"{path}.{key}"
            if key in props:
                errors.extend(validate(value, props[key], root_schema, child))
            elif additional is False:
                errors.append(f"{path}: additional property not allowed: {key!r}")
            elif isinstance(additional, dict):
                errors.extend(validate(value, additional, root_schema, child))

    return errors


def iter_data_targets(root: Path) -> list[tuple[Path, Path, str]]:
    """Return (data_path, schema_path, rel) triples."""
    schemas = root / "schemas"
    targets: list[tuple[Path, Path, str]] = []

    mapping = [
        (root / "profiles", "profile.schema.json", "*.toml"),
        (root / "vocab", "vocab.schema.json", "*.toml"),
        (root / "lang", "lang.schema.json", "*.toml"),
        (root / "examples" / "projects", "project.schema.json", "*.toml"),
        (root / "examples" / "lint-fail", "lint-result.schema.json", "*.expected.json"),
        (root / "tests" / "goldens" / "compiled", "build-result.schema.json", "*.json"),
        (root / "tests" / "goldens" / "explain", "explain-result.schema.json", "*.json"),
    ]
    for directory, schema_name, glob in mapping:
        schema_path = schemas / schema_name
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob(glob)):
            rel = path.relative_to(root).as_posix()
            targets.append((path, schema_path, rel))
    extras = [
        (root / "examples" / "avpl.config.example.toml", schemas / "config.schema.json"),
        (root / "data" / "prompt-limits.toml", schemas / "prompt-limits.schema.json"),
        (root / "data" / "qa-verdicts.toml", schemas / "qa-verdicts.schema.json"),
    ]
    for path, schema_path in extras:
        if path.is_file():
            targets.append((path, schema_path, path.relative_to(root).as_posix()))
    return targets


def check_duplicate_ids(root: Path) -> list[str]:
    errors: list[str] = []

    def collect(directory: Path, pattern: str, key: str) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        if not directory.is_dir():
            return found
        for path in sorted(directory.glob(pattern)):
            try:
                data = load_toml(path) if path.suffix == ".toml" else load_json(path)
            except (ValueError, SchemaError):
                continue
            if not isinstance(data, dict) or key not in data:
                continue
            ident = data[key]
            found.setdefault(str(ident), []).append(
                path.relative_to(root).as_posix()
            )
        return found

    groups = [
        (root / "profiles", "*.toml", "id", "profile id"),
        (root / "examples" / "projects", "*.toml", "id", "project id"),
        (root / "lang", "*.toml", "lang", "language code"),
    ]
    for directory, pattern, key, label in groups:
        found = collect(directory, pattern, key)
        for ident, files in found.items():
            if len(files) > 1:
                errors.append(
                    f"duplicate {label} {ident!r} in {', '.join(files)}"
                )

    # Vocab term ids must be unique across all vocab files.
    term_files: dict[str, list[str]] = {}
    vocab_dir = root / "vocab"
    if vocab_dir.is_dir():
        for path in sorted(vocab_dir.glob("*.toml")):
            rel = path.relative_to(root).as_posix()
            try:
                data = load_toml(path)
            except ValueError:
                continue
            for term in data.get("terms") or []:
                if isinstance(term, dict) and "id" in term:
                    term_files.setdefault(term["id"], []).append(rel)
        for ident, files in term_files.items():
            if len(files) > 1:
                errors.append(
                    f"duplicate vocab term id {ident!r} in {', '.join(files)}"
                )
    return errors



def check_vocab_refs(root: Path) -> list[str]:
    """components must be camera_moves ids; related must name an existing term."""
    errors: list[str] = []
    vocab_dir = root / "vocab"
    if not vocab_dir.is_dir():
        return errors
    files: list[tuple[str, dict]] = []
    known: dict[str, str] = {}
    for path in sorted(vocab_dir.glob("*.toml")):
        rel = path.relative_to(root).as_posix()
        try:
            data = load_toml(path)
        except ValueError as exc:
            errors.append(f"{rel}: {exc}")
            continue
        group = data.get("group")
        files.append((rel, data))
        for term in data.get("terms") or []:
            if isinstance(term, dict) and term.get("id"):
                known[term["id"]] = str(group)
    for rel, data in files:
        group = data.get("group")
        for term in data.get("terms") or []:
            if not isinstance(term, dict) or not term.get("id"):
                continue
            ident = term["id"]
            for comp in term.get("components") or []:
                if comp == ident:
                    errors.append(f"{rel}: {ident} lists itself in components")
                elif comp not in known:
                    errors.append(f"{rel}: {ident} components id {comp!r} is not a vocab term")
                elif known[comp] != "camera_moves":
                    errors.append(
                        f"{rel}: {ident} component {comp!r} must be a camera_moves id "
                        f"(it is in {known[comp]})"
                    )
            if term.get("components") and group != "camera_moves":
                errors.append(f"{rel}: components is only for camera_moves terms ({ident})")
            for rel_id in term.get("related") or []:
                if rel_id == ident:
                    errors.append(f"{rel}: {ident} lists itself in related")
                elif rel_id not in known:
                    errors.append(f"{rel}: {ident} related id {rel_id!r} is not a vocab term")
    return errors


def load_prompt_limit_families(root: Path) -> dict[str, dict[str, Any]]:
    """Return family id -> family table from data/prompt-limits.toml, or {}."""
    path = root / "data" / "prompt-limits.toml"
    if not path.is_file():
        return {}
    data = load_toml(path)
    families: dict[str, dict[str, Any]] = {}
    for family in data.get("families") or []:
        if isinstance(family, dict) and family.get("id"):
            families[str(family["id"])] = family
    return families


def check_prompt_limits(root: Path) -> list[str]:
    """Unique family ids, informational fields <= max_chars, profile limit_ref."""
    errors: list[str] = []
    path = root / "data" / "prompt-limits.toml"
    rel = "data/prompt-limits.toml"
    if not path.is_file():
        return errors
    try:
        data = load_toml(path)
    except ValueError as exc:
        errors.append(f"{rel}: {exc}")
        return errors
    seen: dict[str, int] = {}
    for i, family in enumerate(data.get("families") or [], start=1):
        if not isinstance(family, dict):
            continue
        ident = family.get("id")
        loc = f"{rel} families[{i}]"
        if ident:
            ident = str(ident)
            if ident in seen:
                errors.append(
                    f"duplicate prompt-limit family id {ident!r} in {rel}"
                )
            seen[ident] = i
        max_chars = family.get("max_chars")
        if isinstance(max_chars, int):
            for field in ("effective_chars", "recommended_chars", "range_low_chars"):
                value = family.get(field)
                if isinstance(value, int) and value > max_chars:
                    errors.append(
                        f"{loc}: {field} ({value}) must be <= max_chars ({max_chars})"
                    )

    try:
        families = load_prompt_limit_families(root)
    except ValueError as exc:
        errors.append(str(exc))
        return errors

    profiles_dir = root / "profiles"
    if not profiles_dir.is_dir():
        return errors
    for path in sorted(profiles_dir.glob("*.toml")):
        rel = path.relative_to(root).as_posix()
        try:
            profile = load_toml(path)
        except ValueError:
            continue
        prompt = profile.get("prompt") or {}
        if not isinstance(prompt, dict):
            continue
        limit_ref = prompt.get("limit_ref")
        max_chars = prompt.get("max_chars")
        if limit_ref:
            if limit_ref not in families:
                errors.append(
                    f"{rel}: prompt.limit_ref {limit_ref!r} is not in data/prompt-limits.toml"
                )
            elif isinstance(max_chars, int):
                catalog_max = families[limit_ref].get("max_chars")
                if catalog_max != max_chars:
                    errors.append(
                        f"{rel}: prompt.max_chars ({max_chars}) must equal "
                        f"data/prompt-limits.toml family {limit_ref!r} "
                        f"max_chars ({catalog_max})"
                    )
        elif isinstance(max_chars, int) and not limit_ref:
            # A bare max_chars without a catalog ref is allowed (custom
            # profiles) but current shipped profiles should use limit_ref
            # when a family exists. No error.
            pass
    return errors


def run(root: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "root": str(root),
        "checked": 0,
        "errors": [],
    }
    schema_cache: dict[Path, dict[str, Any]] = {}

    try:
        targets = iter_data_targets(root)
    except SchemaError as exc:
        result["ok"] = False
        result["errors"].append({"file": None, "messages": [str(exc)]})
        return result

    for data_path, schema_path, rel in targets:
        result["checked"] += 1
        try:
            if schema_path not in schema_cache:
                if not schema_path.is_file():
                    raise SchemaError(f"missing schema {schema_path.name}")
                loaded = load_json(schema_path)
                if not isinstance(loaded, dict):
                    raise SchemaError(f"{schema_path.name} is not a JSON object")
                schema_cache[schema_path] = loaded
            schema = schema_cache[schema_path]
            if data_path.suffix == ".toml":
                instance = load_toml(data_path)
            else:
                instance = load_json(data_path)
        except (SchemaError, ValueError, json.JSONDecodeError) as exc:
            result["ok"] = False
            result["errors"].append({"file": rel, "messages": [str(exc)]})
            continue
        messages = validate(instance, schema)
        if messages:
            result["ok"] = False
            result["errors"].append({"file": rel, "messages": messages})

    dupes = check_duplicate_ids(root)
    if dupes:
        result["ok"] = False
        result["errors"].append({"file": None, "messages": dupes})

    ref_errors = check_vocab_refs(root)
    if ref_errors:
        result["ok"] = False
        result["errors"].append({"file": None, "messages": ref_errors})

    limit_errors = check_prompt_limits(root)
    if limit_errors:
        result["ok"] = False
        result["errors"].append({"file": None, "messages": limit_errors})

    return result


def format_text(result: dict[str, Any]) -> str:
    lines = [
        f"avpl data validation  schema_version={result['schema_version']}",
        f"root: {result['root']}",
        f"checked: {result['checked']} file(s)",
    ]
    if result["ok"]:
        lines.append("ok: all data files match their schemas")
        return "\n".join(lines) + "\n"
    lines.append("ok: false")
    for entry in result["errors"]:
        label = entry["file"] or "(repository)"
        lines.append(f"  {label}")
        for message in entry["messages"]:
            lines.append(f"    - {message}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate AVPL TOML data files and lint goldens against JSON Schemas."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="avpl-toolkit root (directory that contains schemas/ and profiles/)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print a machine-readable summary instead of text",
    )
    args = parser.parse_args(argv)

    try:
        root = find_repo_root(args.root)
    except SystemExit as exc:
        # Usage / root-not-found.
        message = str(exc) or "usage error"
        if args.json:
            json.dump(
                {
                    "schema_version": SCHEMA_VERSION,
                    "ok": False,
                    "checked": 0,
                    "errors": [{"file": None, "messages": [message]}],
                },
                sys.stdout,
                indent=2,
            )
            sys.stdout.write("\n")
        else:
            print(message, file=sys.stderr)
        return 2

    result = run(root)
    # Do not leak machine-specific absolute paths in JSON when we can help it.
    # Keep "root" as a path string for local debugging; examples never store it.
    if args.json or (not sys.stdout.isatty() and "--json" in (argv or sys.argv)):
        # Default JSON when not a TTY, matching the future CLI convention,
        # unless the caller explicitly wants text. argparse already set --json
        # when requested. For non-TTY without --json, still print text so
        # unit tests and pipes stay readable; agents can pass --json.
        if args.json:
            # Relativize root if possible, avoid surprising personal paths in logs.
            try:
                result["root"] = Path(result["root"]).resolve().relative_to(Path.cwd().resolve()).as_posix() or "."
            except ValueError:
                result["root"] = "."
            json.dump(result, sys.stdout, indent=2)
            sys.stdout.write("\n")
        else:
            sys.stdout.write(format_text(result))
    else:
        sys.stdout.write(format_text(result))

    if not result["ok"]:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
