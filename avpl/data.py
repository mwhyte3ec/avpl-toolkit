"""Load profiles, vocab, language tables, prompt limits, projects, and config.

Every file is read with the standard library (`tomllib`, `json`) and checked
against its JSON Schema in `schemas/`. Nothing here touches the network.
"""

from __future__ import annotations

import json
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import DataError, UsageError
from .validate import validate

ENV_ROOT = "AVPL_ROOT"
ENV_CONFIG = "AVPL_CONFIG"
CONFIG_NAME = "avpl.config.toml"
PROJECT_ID_RE = re.compile(r"^[a-z0-9]+([.-][a-z0-9]+)*$")
BUNDLED_ROOT_NAME = "toolkit"


def _is_root(path: Path) -> bool:
    return (path / "schemas" / "profile.schema.json").is_file() and (path / "profiles").is_dir()


def find_root(explicit: str | Path | None = None) -> Path:
    """Find the toolkit data root (a directory with schemas/ and profiles/).

    Order: explicit argument, $AVPL_ROOT, the checkout this package lives in,
    then the current directory and its parents.
    """
    if explicit is not None:
        root = Path(explicit).resolve()
        if not _is_root(root):
            raise UsageError(
                "--root does not contain schemas/ and profiles/.", code="AVPL-U001"
            )
        return root
    env = os.environ.get(ENV_ROOT)
    if env:
        root = Path(env).resolve()
        if _is_root(root):
            return root
        raise DataError(f"${ENV_ROOT} does not contain schemas/ and profiles/.", code="AVPL-D002")
    here = Path(__file__).resolve().parent
    cwd = Path.cwd().resolve()
    bundled = here / BUNDLED_ROOT_NAME
    for cand in [here.parent, bundled, *here.parents, cwd, *cwd.parents]:
        if _is_root(cand):
            return cand
    raise DataError(
        "Could not find the AVPL data root (a directory with schemas/ and profiles/). "
        f"Run from a checkout, pass --root, or set ${ENV_ROOT}.",
        code="AVPL-D002",
    )


def rel_name(path: Path, root: Path) -> str:
    """A display name that never exposes a personal absolute path."""
    path = Path(path).resolve()
    for base in (Path.cwd().resolve(), root):
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            continue
    return path.name


def read_toml(path: Path, root: Path) -> dict[str, Any]:
    try:
        with Path(path).open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError as exc:
        raise DataError(f"File not found: {rel_name(path, root)}.", code="AVPL-D002") from exc
    except OSError as exc:
        raise DataError(f"Cannot read {rel_name(path, root)}: {exc.strerror}.", code="AVPL-D002") from exc
    except tomllib.TOMLDecodeError as exc:
        raise DataError(f"Invalid TOML in {rel_name(path, root)}: {exc}.", code="AVPL-D003") from exc


def read_json(path: Path, root: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DataError(f"Missing schema {rel_name(path, root)}.", code="AVPL-D005") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError(f"Cannot read {rel_name(path, root)}: {exc}.", code="AVPL-D002") from exc


@dataclass
class Repo:
    root: Path
    schemas: dict[str, dict[str, Any]]
    profiles: dict[str, dict[str, Any]]
    vocab_files: dict[str, dict[str, Any]]
    lang: dict[str, dict[str, Any]]
    limits: dict[str, Any]
    families: dict[str, dict[str, Any]]
    error_codes: dict[str, dict[str, Any]]
    _vocab: Any = field(default=None, repr=False)

    def schema(self, name: str) -> dict[str, Any]:
        if name not in self.schemas:
            self.schemas[name] = read_json(self.root / "schemas" / f"{name}.schema.json", self.root)
        return self.schemas[name]

    def check(self, instance: Any, schema_name: str, path: Path) -> None:
        errors = validate(instance, self.schema(schema_name))
        if errors:
            shown = "; ".join(errors[:5])
            raise DataError(
                f"{rel_name(path, self.root)} does not match {schema_name}.schema.json: {shown}",
                code="AVPL-D001",
            )

    @property
    def vocab(self):  # noqa: ANN201 - avoid import cycle in the annotation
        if self._vocab is None:
            from .vocab import Vocab

            self._vocab = Vocab(self.vocab_files)
        return self._vocab

    def profile(self, ident: str) -> dict[str, Any]:
        if ident not in self.profiles:
            known = ", ".join(sorted(self.profiles))
            raise UsageError(
                f"Unknown target {ident!r}. Loaded profiles: {known}.", code="AVPL-U003"
            )
        return self.profiles[ident]


_CACHE: dict[Path, Repo] = {}


def load_repo(root: str | Path | None = None) -> Repo:
    base = find_root(root)
    if base in _CACHE:
        return _CACHE[base]
    repo = Repo(root=base, schemas={}, profiles={}, vocab_files={}, lang={}, limits={},
                families={}, error_codes={})
    for path in sorted((base / "profiles").glob("*.toml")):
        data = read_toml(path, base)
        repo.check(data, "profile", path)
        ident = data["id"]
        if ident in repo.profiles:
            raise DataError(f"Duplicate profile id {ident!r}.", code="AVPL-D004")
        repo.profiles[ident] = data
    seen_terms: dict[str, str] = {}
    for path in sorted((base / "vocab").glob("*.toml")):
        data = read_toml(path, base)
        repo.check(data, "vocab", path)
        for term in data["terms"]:
            if term["id"] in seen_terms:
                raise DataError(f"Duplicate vocab term id {term['id']!r}.", code="AVPL-D004")
            seen_terms[term["id"]] = data["group"]
        repo.vocab_files[data["group"]] = data
    lang_dir = base / "lang"
    if lang_dir.is_dir():
        for path in sorted(lang_dir.glob("*.toml")):
            data = read_toml(path, base)
            repo.check(data, "lang", path)
            repo.lang[data.get("lang", path.stem)] = data
    limits_path = base / "data" / "prompt-limits.toml"
    if limits_path.is_file():
        repo.limits = read_toml(limits_path, base)
        repo.check(repo.limits, "prompt-limits", limits_path)
        repo.families = {f["id"]: f for f in repo.limits.get("families", [])}
    codes_path = base / "docs" / "error-codes.json"
    if codes_path.is_file():
        codes = read_json(codes_path, base)
        repo.error_codes = {c["code"]: c for c in codes.get("codes", [])}
    _CACHE[base] = repo
    return repo


def is_compile_target(profile: dict[str, Any]) -> bool:
    return bool((profile.get("compile") or {}).get("target"))


# --------------------------------------------------------------------------
# Projects


@dataclass
class Project:
    id: str
    data: dict[str, Any]
    name: str  # display name for results (never an absolute path)

    def character(self, ident: str) -> dict[str, Any] | None:
        for char in self.data.get("characters", []):
            if char.get("id") == ident:
                return char
        return None

    def set(self, ident: str) -> dict[str, Any] | None:
        for item in self.data.get("sets", []):
            if item.get("id") == ident:
                return item
        return None

    def asset_by_file(self, file: str) -> dict[str, Any] | None:
        for asset in self.data.get("assets", []):
            if asset.get("file") == file or asset.get("id") == file:
                return asset
        return None

    def approval(self, ident: str) -> dict[str, Any] | None:
        for item in self.data.get("approvals", []):
            if item.get("id") == ident:
                return item
        return None

    def character_names(self) -> list[tuple[str, str]]:
        out = []
        for char in self.data.get("characters", []):
            if char.get("name"):
                out.append((char["id"], char["name"]))
        return out


def load_project(path: str | Path, repo: Repo | None = None) -> Project:
    """Load and schema-check a project sheet (TOML)."""
    repo = repo or load_repo()
    p = Path(path)
    data = read_toml(p, repo.root)
    repo.check(data, "project", p)
    return Project(id=data["id"], data=data, name=rel_name(p, repo.root))


def find_project(ident: str, doc_dir: Path | None, repo: Repo) -> Path:
    """Search for `<id>.toml` in projects/ folders near the document, then the repo."""
    ident = ident.strip()
    if not PROJECT_ID_RE.fullmatch(ident):
        raise UsageError(
            f"Project id {ident!r} is not valid. Use a lowercase id such as harbor-short "
            "(letters, digits, dots, and hyphens only).",
            code="AVPL-U001",
        )
    candidates: list[Path] = []
    dirs: list[Path] = []
    if doc_dir is not None:
        d = doc_dir.resolve()
        dirs.extend([d, *d.parents])
    dirs.append(repo.root)
    seen: set[Path] = set()
    for d in dirs:
        for sub in ("projects", Path("examples") / "projects"):
            cand = d / sub / f"{ident}.toml"
            if cand in seen:
                continue
            seen.add(cand)
            candidates.append(cand)
            if cand.is_file():
                return cand
        if d == repo.root:
            break
    raise DataError(
        f"Project sheet {ident!r} was not found. Looked for projects/{ident}.toml and "
        f"examples/projects/{ident}.toml next to the document, in its parent folders, "
        "and in the toolkit root. Pass --project PATH to name it directly.",
        code="AVPL-D006",
    )


# --------------------------------------------------------------------------
# Config


def load_config(path: str | Path | None, repo: Repo) -> dict[str, Any]:
    """Load a config file. None means: $AVPL_CONFIG, else ./avpl.config.toml, else {}."""
    if path is None:
        env = os.environ.get(ENV_CONFIG)
        if env:
            path = env
        elif (Path.cwd() / CONFIG_NAME).is_file():
            path = Path.cwd() / CONFIG_NAME
        else:
            return {}
    p = Path(path)
    if not p.is_file():
        raise UsageError(f"Config file not found: {rel_name(p, repo.root)}.", code="AVPL-U001")
    data = read_toml(p, repo.root)
    repo.check(data, "config", p)
    return data
