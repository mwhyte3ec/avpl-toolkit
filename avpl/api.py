"""Public, stable API for AVPL.

    from avpl import api
    doc = api.parse(Path("examples/01-single-mover.avpl"))
    result = api.lint(doc)             # LintResult
    result = api.build(doc)            # BuildResult
    result = api.explain(doc)          # ExplainResult
    result.ok, result.exit_code, result.to_dict(), result.to_json()

All functions are offline: no network, no model calls, no billing. Cost is
an estimate from local profile data. Results are JSON-serialisable and match
schemas/lint-result, build-result, and explain-result.

Errors that are not lint findings raise `avpl.errors.UsageError` (exit 2),
`DataError` (exit 3), or `ParseError` (exit 1) from `parse`; `lint`, `build`
and `explain` turn a ParseError into a result with `ok: false`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .compiler import ClipBuild, Compiler
from .data import Project, Repo, find_project, is_compile_target, load_config, load_repo
from .data import load_project as _load_project
from .errors import EXIT_LINT, EXIT_OK, ParseError, UsageError, count
from .lint import Linter, LintOptions, LintOutcome
from .model import Document
from .parser import parse_path, parse_text

__all__ = [
    "BuildResult", "Document", "ExplainResult", "LintResult", "Project", "Result",
    "build", "explain", "lint", "load_project", "parse",
]

SCHEMA_VERSION = 1


@dataclass
class Result:
    """A JSON-serialisable result. `data` follows the matching result schema."""

    data: dict[str, Any]

    @property
    def ok(self) -> bool:
        return bool(self.data.get("ok"))

    @property
    def exit_code(self) -> int:
        return int(self.data.get("exit_hint", EXIT_OK if self.ok else EXIT_LINT))

    @property
    def diagnostics(self) -> list[dict[str, Any]]:
        return list(self.data.get("diagnostics", []))

    def to_dict(self) -> dict[str, Any]:
        return self.data

    def to_json(self) -> str:
        return json.dumps(self.data, indent=2, ensure_ascii=False) + "\n"


class LintResult(Result):
    """schemas/lint-result.schema.json"""


class BuildResult(Result):
    """schemas/build-result.schema.json"""

    @property
    def prompts(self) -> list[str | None]:
        return [c.get("prompt") for c in self.data.get("clips", [])]


class ExplainResult(Result):
    """schemas/explain-result.schema.json"""


# ---------------------------------------------------------------------------


def load_project(path: str | Path, *, root: str | Path | None = None) -> Project:
    """Load and schema-check a project sheet."""
    return _load_project(path, load_repo(root))


def parse(text_or_path: str | Path, *, source: str | None = None) -> Document:
    """Parse AVPL. A `Path` (or a str naming an existing file) is read as UTF-8."""
    if isinstance(text_or_path, Path):
        return parse_path(text_or_path, source or text_or_path.name)
    if "\n" not in text_or_path and ":" not in text_or_path and Path(text_or_path).is_file():
        return parse_path(text_or_path, source or Path(text_or_path).name)
    return parse_text(text_or_path, source or "<string>")


def _doc(document: Document | str | Path, source: str | None) -> tuple[Document | None, ParseError | None, Path | None]:
    base: Path | None = None
    if isinstance(document, Document):
        return document, None, None
    if isinstance(document, Path) or ("\n" not in document and ":" not in document and Path(document).is_file()):
        base = Path(document).resolve().parent
    try:
        return parse(document, source=source), None, base
    except ParseError as exc:
        return None, exc, base


def _project(doc: Document, project: Project | str | Path | None, base_dir: Path | None, repo: Repo) -> Project | None:
    if isinstance(project, Project):
        return project
    if project is not None:
        return _load_project(project, repo)
    ident, _ = doc.project_id()
    if not ident:
        return None
    return _load_project(find_project(ident, base_dir, repo), repo)


def _config(config: dict[str, Any] | str | Path | None, repo: Repo) -> dict[str, Any]:
    if isinstance(config, dict):
        return config
    return load_config(config, repo)


def _check_language(language: str, repo: Repo) -> None:
    if language == "en":
        return
    if language not in repo.lang:
        raise UsageError(f"Unknown language {language!r}. Loaded: en, {', '.join(sorted(repo.lang))}.",
                         code="AVPL-U004")
    raise UsageError(
        f"Language {language!r} has a draft phrase table (needs_native_review) but no compile path in the "
        "MVP. Use --language en. Prompt caps count ja/zh in Unicode code points against the same numbers.",
        code="AVPL-U006")


def _source_name(doc: Document | None, source: str | None, exc: ParseError | None) -> str:
    if source:
        return source
    if doc is not None:
        return doc.source
    return exc.source if exc is not None and exc.source else "<string>"


def _parse_failure(kind: str, exc: ParseError, source: str, target: str | None, language: str) -> dict[str, Any]:
    diags = [d.to_dict() for d in exc.diagnostics]
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": False, "source": source}
    if target:
        data["target"] = target
    elif kind == "build":
        data["target"] = ""
    data["language"] = language
    data["exit_hint"] = EXIT_LINT
    data["diagnostics"] = diags
    data["counts"] = count(exc.diagnostics)
    return data


def _run_lint(document, *, target, project, cap, cost_cap_mode, allow_over_cap, approval_ref,
              warn_ratio, prompt_max_chars, hidden_word_check, config, language, root, source,
              mcrf_stage=None):
    repo = load_repo(root)
    _check_language(language, repo)
    if target is not None:
        repo.profile(target)
    doc, exc, base = _doc(document, source)
    if exc is not None:
        return repo, None, None, exc, _source_name(None, source, exc)
    assert doc is not None
    proj = _project(doc, project, base, repo)
    cfg = _config(config, repo)
    opts = LintOptions(target=target, cap=cap, cost_cap_mode=cost_cap_mode, allow_over_cap=allow_over_cap,
                       approval_ref=approval_ref, warn_ratio=warn_ratio, prompt_max_chars=prompt_max_chars,
                       hidden_word_check=hidden_word_check, language=language, config=cfg,
                       mcrf_stage=mcrf_stage)
    if mcrf_stage is not None and mcrf_stage not in ("composition", "refine"):
        raise UsageError("--mcrf-stage must be composition or refine.", code="AVPL-U001")
    if warn_ratio is not None and not 0 <= warn_ratio <= 1:
        raise UsageError("--warn-ratio must be between 0 and 1.", code="AVPL-U001")
    if prompt_max_chars is not None and prompt_max_chars < 1:
        raise UsageError("--prompt-max-chars must be at least 1.", code="AVPL-U001")
    if cost_cap_mode not in (None, "stop", "warn"):
        raise UsageError("cost_cap_mode must be stop or warn.", code="AVPL-U001")
    if approval_ref:
        rec = proj.approval(approval_ref) if proj is not None else None
        if rec is None or rec.get("kind") != "cost_cap":
            raise UsageError(
                "--approval-ref must match a loaded project-sheet [[approvals]] id of kind cost_cap. "
                "Use --allow-over-cap for an explicit override.",
                code="AVPL-U001",
            )
    outcome = Linter(repo, doc, proj, opts).run()
    return repo, doc, outcome, None, _source_name(doc, source, None)


def lint(
    document: Document | str | Path,
    *,
    target: str | None = None,
    project: Project | str | Path | None = None,
    cap: float | None = None,
    cost_cap_mode: str | None = None,
    allow_over_cap: bool = False,
    approval_ref: str | None = None,
    warn_ratio: float | None = None,
    prompt_max_chars: int | None = None,
    hidden_word_check: str | None = None,
    mcrf_stage: str | None = None,
    config: dict[str, Any] | str | Path | None = None,
    language: str = "en",
    root: str | Path | None = None,
    source: str | None = None,
) -> LintResult:
    """Lint a document against its TARGET profile (or `target`, which overrides it)."""
    repo, doc, outcome, exc, src = _run_lint(
        document, target=target, project=project, cap=cap, cost_cap_mode=cost_cap_mode,
        allow_over_cap=allow_over_cap, approval_ref=approval_ref, warn_ratio=warn_ratio,
        prompt_max_chars=prompt_max_chars, hidden_word_check=hidden_word_check, config=config,
        language=language, root=root, source=source, mcrf_stage=mcrf_stage)
    if exc is not None:
        return LintResult(_parse_failure("lint", exc, src, target, language))
    return LintResult(_lint_dict(outcome, src, language))


def _lint_dict(outcome: LintOutcome, source: str, language: str) -> dict[str, Any]:
    ok = outcome.ok
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": ok, "source": source}
    if outcome.target:
        data["target"] = outcome.target
    data["language"] = language
    data["exit_hint"] = EXIT_OK if ok else EXIT_LINT
    fields = dict(outcome.fields)
    cost = fields.pop("__cost__", None)
    if cost:
        data.update(cost)
    data.update(fields)
    data["diagnostics"] = [d.to_dict() for d in outcome.diagnostics]
    data["counts"] = outcome.counts
    if outcome.approval is not None and cost and cost.get("overridden"):
        data["approval"] = outcome.approval
    return data


def _ensure_compilable(outcome: LintOutcome) -> None:
    for ctx in outcome.contexts:
        if ctx.profile is None:
            continue
        if not is_compile_target(ctx.profile):
            raise UsageError(
                f"Target {ctx.profile['id']!r} is a data-only profile ({ctx.profile.get('status', 'active')}, "
                f"kind {ctx.profile.get('kind')}); the MVP compiles only grok-imagine-still, "
                "grok-imagine-video-builtin, and openrouter-grok-imagine-video-1.5-lite. "
                "`avpl lint` still checks it.",
                code="AVPL-U005")


def build(
    document: Document | str | Path,
    *,
    target: str | None = None,
    language: str = "en",
    project: Project | str | Path | None = None,
    cap: float | None = None,
    cost_cap_mode: str | None = None,
    allow_over_cap: bool = False,
    approval_ref: str | None = None,
    warn_ratio: float | None = None,
    prompt_max_chars: int | None = None,
    hidden_word_check: str | None = None,
    mcrf_stage: str | None = None,
    config: dict[str, Any] | str | Path | None = None,
    root: str | Path | None = None,
    source: str | None = None,
) -> BuildResult:
    """Lint, then compile every clip. Prompts are null when lint has errors."""
    repo, doc, outcome, exc, src = _run_lint(
        document, target=target, project=project, cap=cap, cost_cap_mode=cost_cap_mode,
        allow_over_cap=allow_over_cap, approval_ref=approval_ref, warn_ratio=warn_ratio,
        prompt_max_chars=prompt_max_chars, hidden_word_check=hidden_word_check, config=config,
        language=language, root=root, source=source, mcrf_stage=mcrf_stage)
    if exc is not None:
        return BuildResult(_parse_failure("build", exc, src, target, language))
    _ensure_compilable(outcome)
    ok = outcome.ok
    lint_data = _lint_dict(outcome, src, language)
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": ok, "source": src,
                            "target": outcome.target or "", "language": language,
                            "exit_hint": EXIT_OK if ok else EXIT_LINT}
    clips_out = []
    notes: list[str] = []
    for ctx in outcome.contexts:
        cb = outcome.builds.get(ctx.clip.index)
        if cb is None:
            continue
        clips_out.append(_clip_out(cb, ok, outcome))
        for note in cb.notes:
            if note not in notes:
                notes.append(note)
    single = clips_out[0] if len(clips_out) == 1 and not doc.is_film else None
    data["prompt"] = single["prompt"] if single else None
    data["negative_prompt"] = single.get("negative_prompt") if single else None
    if single:
        data["char_count"] = single["char_count"]
    budget = _budget(outcome, language)
    if budget:
        data["char_budget"] = budget
    if single:
        data["frames"] = single["frames"]
        data["duration_seconds"] = single["duration_seconds"]
    data["clips"] = clips_out
    data["notes"] = notes
    cost = _cost_for_build(outcome, lint_data)
    if cost is not None:
        data["cost_estimate"] = cost
    mcrf_out = _mcrf_for(outcome)
    if mcrf_out is not None:
        data["mcrf"] = mcrf_out
    layers_out = _layers_for(outcome)
    if layers_out is not None:
        data["layers"] = layers_out
    provenance_out = _provenance_for(outcome)
    if provenance_out is not None:
        data["provenance"] = provenance_out
    data["diagnostics"] = lint_data["diagnostics"]
    data["counts"] = lint_data["counts"]
    return BuildResult(data)


def _mcrf_for(outcome: LintOutcome) -> dict[str, Any] | None:
    """MCRF summary (roster, count, review checklist) when any clip opts in; else None."""
    from . import mcrf

    clips = [cb.meta["mcrf"] for cb in outcome.builds.values() if cb.meta.get("mcrf")]
    if not clips:
        return None
    clips.sort(key=lambda c: c["clip"])
    return {"protocol": "MCRF v1.0, Community Edition", "mode": clips[0]["mode"],
            "stage": clips[0]["stage"], "clips": clips, "attribution": mcrf.ATTRIBUTION,
            "disclaimer": mcrf.DISCLAIMER}


def _layers_for(outcome: LintOutcome) -> dict[str, Any] | None:
    """Layer plans (LAYERS / SPLIT) for the clips that have one; else None. Added in 0.1.0.dev5."""
    from . import layers

    return layers.layers_result([cb.meta["layers"] for cb in outcome.builds.values() if cb.meta.get("layers")])


def _provenance_for(outcome: LintOutcome) -> dict[str, Any] | None:
    """PROVENANCE records of the document, or None when it has none. Added in 0.1.0.dev5."""
    from . import layers

    if outcome.doc is None:
        return None
    records, _issues = layers.provenance_records(outcome.doc.statements)
    return layers.provenance_result(records)


def _clip_out(cb: ClipBuild, ok: bool, outcome: LintOutcome) -> dict[str, Any]:
    out: dict[str, Any] = {"clip": cb.clip, "target": cb.target, "kind": cb.kind}
    if cb.scene:
        out["scene"] = cb.scene
    out["prompt"] = cb.prompt if ok else None
    out["negative_prompt"] = cb.negative_prompt if ok else None
    out["char_count"] = len(cb.prompt)
    out["frames"] = {"first": cb.frames.get("first"), "last": cb.frames.get("last"),
                     "mid": cb.frames.get("mid", [])}
    dur = cb.duration
    out["duration_seconds"] = (int(dur) if dur is not None and float(dur).is_integer() else dur)
    if cb.meta.get("cut"):
        out["cut"] = cb.meta["cut"]
    out["notes"] = list(cb.notes)
    level = (cb.meta.get("motion_specificity") or {}).get("level")
    out["motion_specificity"] = level
    return out


def _budget(outcome: LintOutcome, language: str) -> dict[str, Any] | None:
    f = outcome.fields
    if "char_cap" not in f:
        return None
    out: dict[str, Any] = {"language": language, "max_chars": f["char_cap"], "warn_ratio": f["warn_ratio"],
                           "warn_at": f["warn_at"]}
    if f.get("limit_ref"):
        out["limit_ref"] = f["limit_ref"]
    return out


def _cost_for_build(outcome: LintOutcome, lint_data: dict[str, Any]) -> dict[str, Any] | None:
    if "cost_estimate" in lint_data:
        return lint_data["cost_estimate"]
    from .cost import estimate

    profiles = {c.clip.index: c.profile for c in outcome.contexts if c.profile is not None and c.kind == "video"}
    return estimate([c.clip for c in outcome.contexts], profiles)


def explain(
    document: Document | str | Path,
    *,
    target: str | None = None,
    project: Project | str | Path | None = None,
    language: str = "en",
    config: dict[str, Any] | str | Path | None = None,
    warn_ratio: float | None = None,
    prompt_max_chars: int | None = None,
    hidden_word_check: str | None = None,
    mcrf_stage: str | None = None,
    root: str | Path | None = None,
    source: str | None = None,
) -> ExplainResult:
    """Show, per compiled line, which source statements, rules, and vocab produced it."""
    repo, doc, outcome, exc, src = _run_lint(
        document, target=target, project=project, cap=None, cost_cap_mode=None,
        allow_over_cap=False, approval_ref=None, warn_ratio=warn_ratio,
        prompt_max_chars=prompt_max_chars, hidden_word_check=hidden_word_check, config=config,
        language=language, root=root, source=source, mcrf_stage=mcrf_stage)
    if exc is not None:
        return ExplainResult(_parse_failure("explain", exc, src, target, language))
    ok = outcome.ok
    first_profile = next((c.profile for c in outcome.contexts if c.profile is not None), None)
    data: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "ok": ok, "source": src}
    if outcome.target:
        data["target"] = outcome.target
    data["language"] = language
    data["exit_hint"] = EXIT_OK if ok else EXIT_LINT
    if first_profile is not None:
        data["avoid_strategy"] = (first_profile.get("avoid") or {}).get("strategy", "positive_rewrite")
    clips = []
    rewrites: list[dict[str, Any]] = []
    vocab_used: list[str] = []
    notes: list[str] = []
    for ctx in outcome.contexts:
        cb = outcome.builds.get(ctx.clip.index)
        entry: dict[str, Any] = {"index": ctx.clip.index, "kind": ctx.kind,
                                 "target": ctx.profile["id"] if ctx.profile else None}
        if ctx.clip.scene:
            entry["scene"] = ctx.clip.scene
        entry["fields"] = _fields(ctx.clip)
        entry["compiled"] = cb is not None
        if cb is not None:
            entry["motion_specificity"] = (cb.meta.get("motion_specificity") or {}).get("level")
            entry["lines"] = [s.to_dict() for s in cb.segments]
            entry["prompt"] = cb.prompt if ok else None
            entry["char_count"] = len(cb.prompt)
            entry["omitted"] = cb.meta.get("omitted", [])
            entry["notes"] = list(cb.notes)
            for r in cb.rewrites:
                item = dict(r)
                item["clip"] = cb.clip
                rewrites.append(item)
            for seg in cb.segments:
                for v in seg.vocab:
                    if v not in vocab_used:
                        vocab_used.append(v)
            for note in cb.notes:
                if note not in notes:
                    notes.append(note)
        else:
            reason = "language is not en" if language != "en" else (
                "no target profile" if ctx.profile is None else
                f"{ctx.profile['id']} is a data-only profile (not an MVP compile target)"
                if not is_compile_target(ctx.profile) else "KIND does not match the target")
            entry["not_compiled_reason"] = reason
        clips.append(entry)
    data["clips"] = clips
    data["rewrites"] = rewrites
    data["vocab_used"] = vocab_used
    if first_profile is not None:
        data["profile"] = _profile_summary(first_profile)
    cost = _cost_for_build(outcome, {})
    if cost is not None:
        data["cost_estimate"] = cost
    mcrf_out = _mcrf_for(outcome)
    if mcrf_out is not None:
        data["mcrf"] = mcrf_out
    layers_out = _layers_for(outcome)
    if layers_out is not None:
        data["layers"] = layers_out
    provenance_out = _provenance_for(outcome)
    if provenance_out is not None:
        data["provenance"] = provenance_out
    data["notes"] = notes
    data["diagnostics"] = [d.to_dict() for d in outcome.diagnostics]
    data["counts"] = outcome.counts
    return ExplainResult(data)


def _fields(clip) -> dict[str, Any]:  # noqa: ANN001
    out: dict[str, Any] = {}
    for stmt in clip.effective():
        item = {"line": stmt.line, "value": stmt.value,
                "from_header": stmt in clip.header}
        out.setdefault(stmt.path, []).append(item)
    return out


def _profile_summary(profile: dict[str, Any]) -> dict[str, Any]:
    prompt = profile.get("prompt") or {}
    comp = profile.get("compile") or {}
    out = {
        "id": profile["id"], "kind": profile.get("kind"), "status": profile.get("status"),
        "compile_target": is_compile_target(profile),
        "frames": (profile.get("frames") or {}).get("supports", []),
        "max_chars": prompt.get("max_chars"), "warn_ratio": prompt.get("warn_ratio"),
        "limit_ref": prompt.get("limit_ref"),
    }
    for key in ("stagger", "camera_creep_margin", "supports_video_reference"):
        if key in comp:
            out[key] = comp[key]
    level = profile.get("motion_specificity") or comp.get("motion_specificity")
    if level:
        out["motion_specificity"] = level
    return out
