# AVPL MVP plan

> **Status: pre-release, Phase 0 data/spec; Phase 1 MVP planned.**

Current package version: `0.1.0.dev0` (`pyproject.toml` and
`avpl/__init__.py`). This note is the approved scope for the first
implementation milestone, tagged `v0.1.0` when the release gate below
is met. It does not authorize a billed batch, a push, or a tag.

The library and CLI stay **strictly offline**: they never bill, call a
model, or touch the network. Cost output is an estimate only. A lint
pass is not permission to spend.

## In scope

- A Python 3.12 standard-library library (`avpl.api`) and a thin
  non-interactive CLI with `avpl lint`, `avpl build`, and `avpl
  explain`. JSON output (default when stdout is not a TTY, and with
  `--json`). Exit codes: `0` ok, `1` lint errors, `2` usage, `3`
  data/schema error, `4` internal.
- Compile targets:
  - `grok-imagine-still`
  - Grok Imagine video, start frame only: the built-in profile drafted
    in `docs/FINDINGS-2026-11-20.md` (`grok-imagine-video-builtin`)
    and `openrouter-grok-imagine-video-1.5-lite`
- Single-clip files and multi-clip film files, with header inheritance
  and `KEEP` / `AVOID` accumulation, as specified in `docs/SPEC.md`.
- Lint: the Phase 0 rule catalog, plus the field-test proposals
  `AVPL-L133`–`AVPL-L135` in the findings doc, plus prompt-cap rules
  `AVPL-L136` (warn at 60% of the cap) and `AVPL-L137` (hard stop when
  the compiled prompt exceeds the cap; no override).
- English only for the MVP compiler.

## Out of scope

- Suno, Kling, and the other families in `data/prompt-limits.toml`
  stay data-only. They are not MVP compile targets. Practice notes
  for a future Suno profile live in
  `docs/SUNO-FIELD-NOTES-2026-11-20.md` and stay unverified.
- Per-character video reference clips (findings F13,
  `AVPL-L140`) are a Phase 2 candidate, not an MVP compile feature.
- No GUI.
- No C# port.
- Japanese and Chinese phrase tables remain draft (`status =
  "starter"`, `needs_native_review = true`). The compiler may still
  count ja/zh prompts in Unicode code points against the same numeric
  cap; it does not ship a reviewed ja/zh compile path in the MVP.
- The toolkit does not submit prompts, open a network socket, or bill.
  `EST_COST` stays an estimate from local profile data.

## Release gate for v0.1.0

All of the following must be true before the first tag:

- Tests pass on Windows and on Linux.
- A working example exists per in-scope feature.
- The README has a usable quick start for the implemented CLI and
  library (not only the Phase 0 validator).
- The agent guide (`docs/AGENTS.md` and `llms.txt`) matches the
  shipped commands and JSON shapes.

Then tag `v0.1.0`. Tagging and pushing are the owner's steps. Repo
visibility and collaborators are decided by the owner after that tag.

See `CONTRIBUTING.md` for the version bump and changelog steps.

## Versioning

The project follows [Semantic Versioning](https://semver.org/) and
[Keep a Changelog](https://keepachangelog.com/). The living history is
`CHANGELOG.md`. Data files and result objects also carry
`schema_version` (currently `1`); that is independent of the package
version.

`0.0.1` in the changelog is the Phase 0 specification and data drop
(PR #1). `0.1.0.dev0` is the development version on the way to the
MVP tag. A tagged release drops the `.dev0` suffix.

### Console script (declared later)

`pyproject.toml` does **not** yet declare

```toml
[project.scripts]
avpl = "avpl.cli:main"
```

`avpl.cli` does not exist in Phase 0. Adding that entry point now
would let an editable or wheel install register an `avpl` command
that immediately fails on import. The line should be added when the
Phase 1 CLI module lands, in the same change that implements
`avpl.cli:main`.
