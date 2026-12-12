# AVPL MVP plan

> **Status: Phase 1 MVP implemented and released as `0.1.0` (tagging and
> publishing are maintainer steps).**

Current package version: `0.1.0` (`pyproject.toml` and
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
- Lint: the Phase 0 rule catalog, plus the field-test rules
  `AVPL-L133`–`AVPL-L135`, `AVPL-L138` (with `hidden_word_check`
  warn|error), and `AVPL-L139` from the findings doc, plus prompt-cap
  rules `AVPL-L136` (warn at `ceil(warn_ratio × max_chars)`) and
  `AVPL-L137` (hard stop when the compiled prompt exceeds the cap; no
  override; config may only lower the cap).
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
  `EST_COST` stays an estimate from local profile data. An installed
  package loads bundled toolkit data from `avpl/toolkit`.

## Phase 1 checklist

Implemented on `phase1-mvp` (see `CHANGELOG.md` [Unreleased]):

- [x] `avpl.api`: `load_project`, `parse`, `lint`, `build`, `explain`;
      results with `ok`, `exit_code`, `to_dict()`, `to_json()`
- [x] Parser: every per-clip field, film files (header, `SCENE`, `CLIP`,
      `CUT`, `---`), attributes, `=>` on AVOID/KEEP/HOLD, BOM and CRLF,
      parse errors `AVPL-P001`–`AVPL-P004` with line and column
- [x] Linter: `AVPL-L101`–`AVPL-L139` (L129 is policy and never emitted);
      `AVPL-L140` stays a Phase 2 proposal
- [x] Compiler: `grok-imagine-still`, `grok-imagine-video-builtin`,
      `openrouter-grok-imagine-video-1.5-lite`, with the findings compile
      wording (profile `[compile]` tables); other profiles refuse with
      `AVPL-U005`
- [x] `explain`: each output sentence mapped to its source lines and rules
- [x] CLI `avpl` (`python -m avpl`, console script `avpl.cli:main`):
      `lint`, `build`, `explain`, `validate-data` / `validate`,
      `list-profiles`, `list-vocab`, `version`; JSON on stdout; exit codes
      0–4
- [x] Cost: estimate only (`EST_COST`, `--cap`, stop/warn, override with
      `--allow-over-cap` or `--approval-ref`)
- [x] Tests (unittest): parser, rules, byte-exact goldens (lint-fail, compiled,
      explain), CLI exit codes, schema conformance, pathlib-only, CRLF input
- [x] A working example per feature: `examples/01`–`11`, plus one lint-fail
      file per rule in `examples/lint-fail/`
- [x] Docs: README quick start, `docs/AGENTS.md`, `llms.txt`, SPEC,
      error codes, `docs/DECISIONS.md`
- [x] Owner review of `docs/DECISIONS.md` and the compiled wording (rounds recorded in `docs/DECISIONS.md`)
- [x] Tests confirmed on Windows and Linux (Python 3.12 and 3.13)
- [ ] Merge, then tag `v0.1.0` (a maintainer step)

## Release gate for v0.1.0

All of the following must be true before the first tag:

- Tests pass on Windows and on Linux.
- A working example exists per in-scope feature.
- The README has a usable quick start for the implemented CLI and
  library (not only the Phase 0 validator).
- The agent guide (`docs/AGENTS.md` and `llms.txt`) matches the
  shipped commands and JSON shapes.

Then tag `v0.1.0`. Tagging and publishing are maintainer steps. Repo
visibility and branch protection are set by the repository owner after that tag.

See `CONTRIBUTING.md` for the version bump and changelog steps.

## Versioning

The project follows [Semantic Versioning](https://semver.org/) and
[Keep a Changelog](https://keepachangelog.com/). The living history is
`CHANGELOG.md`. Data files and result objects also carry
`schema_version` (currently `1`); that is independent of the package
version.

`0.0.1` in the changelog is the Phase 0 specification and data drop
(PR #1). `0.1.0.dev0` was the Phase 0 development version; `0.1.0.dev1`
is the first working MVP build. A tagged release drops the `.devN`
suffix.

### Console script

`pyproject.toml` declares

```toml
[project.scripts]
avpl = "avpl.cli:main"
```

`python -m avpl` runs the same CLI without an install. A wheel copies the
data files into `avpl/toolkit`. You can still run from a checkout, or pass
`--root` / set `AVPL_ROOT` (see `docs/DECISIONS.md`).
