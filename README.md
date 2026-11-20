# AVPL (Audio Visual Prompting Language)

## Status

> **Status: pre-release, Phase 0 data/spec; Phase 1 MVP planned.**

Current version: `0.1.0.dev0` (`pyproject.toml`, `avpl/__init__.py`).
This tree is a specification and data drop, not a working compiler.
There is no parser, linter, or renderer yet. The only executable code
is `tools/validate_data.py`. The approved first-implementation scope,
including compile targets and the `v0.1.0` release gate, is in
`docs/MVP.md`. Changes are listed in `CHANGELOG.md`.

Public examples live in `examples/projects/` and are tracked. A local
`/projects/` directory and `.env` stay untracked so canon and secrets
stay out of git. Text files are committed as LF (`.gitattributes`:
`* text=auto eol=lf`). Licensed under Apache-2.0.

AVPL is a line-oriented language for still and motion prompts. A later
library (Python package `avpl`, Python 3.12, standard library only)
will parse a document, lint it against a model profile, and compile it
into a target prompt. The Phase 1 MVP compile targets are Grok Imagine
stills and Grok Imagine video (start frame only: built-in profile and
OpenRouter lite). Suno and other chart models stay data-only. A thin
non-interactive CLI will wrap the same API.

This project is meant to be used by humans and by agents. See
`docs/AGENTS.md` and `llms.txt`.

## Quickstart (Phase 0)

Requires Python 3.12 or newer (the box and this draft also run on 3.13).
Standard library only; no package install is required for validation.

```bash
# from the avpl-toolkit repo root (python3 or python, 3.12+)
python3 tools/validate_data.py
python3 -m unittest discover -s tests -v
```

Exit codes for the validator: `0` if every data file matches its schema, `3`
if a data or schema error is found. (The future `avpl` CLI uses a wider set of
exit codes; see below.)

To explore the language, start with:

- `docs/SPEC.md` — grammar, fields, lint rules, AVOID handling
- `examples/01-single-mover.avpl` — one action, one camera move, stopping pose
- `examples/09-multi-clip-film.avpl` — a three-clip film with TIME, CUE, TEXT, and CUT
- `examples/lint-fail/` — deliberately invalid files, one major rule each, with
  `*.expected.json` goldens for a later linter
- `profiles/` — model targets (data files; add a model with no code change)
- `examples/projects/harbor-short.toml` — a generic project spec sheet

## What ships in Phase 0

| Path | Role |
| --- | --- |
| `docs/MVP.md` | Approved Phase 1 MVP scope and `v0.1.0` release gate |
| `CHANGELOG.md` | Keep a Changelog history (SemVer) |
| `pyproject.toml` / `avpl/__init__.py` | Package name `avpl`, version `0.1.0.dev0` (no CLI entry point yet) |
| `docs/SPEC.md` | Grammar (EBNF-ish), field catalog, lint rule IDs, compile notes |
| `docs/AGENTS.md` | Intended agent loop and JSON output shapes (draft) |
| `docs/error-codes.json` | Stable machine-readable codes |
| `docs/SOURCES.md` | Research attribution (paraphrased, not copied) and a leads section |
| `schemas/` | JSON Schemas for profiles, vocab, language tables, projects, results, config, and prompt-limit catalogs |
| `data/prompt-limits.toml` | Model-family prompt character caps (all `verified = false` as of the 2026-11-20 chart) |
| `profiles/` | `grok-imagine-still` (cap 8000), `openrouter-grok-imagine-video-1.5-lite` (cap 4096; 720p pricing verified 2026-11-19), `grok-imagine-video-1.5` (first+last reference / lint, cap 4096), `kling-v3.0-pro-reference` (first+last, negative_prompt; cap 5000; observed 5 s price only), `suno` (stub, no family cap) |
| `vocab/` | Camera moves, shot sizes, lens terms, motion verbs, speed/ease, lighting, transforms |
| `lang/` | Starter Japanese and Chinese phrase tables (`needs_native_review = true`) |
| `examples/` | Generic still and start-frame video samples, plus lint-fail goldens |
| `examples/projects/` | One generic project sheet (includes a sample `[[approvals]]` entry) |
| `examples/avpl.config.example.toml` | Example config (`cost_cap_mode = "stop"`) |
| `tools/validate_data.py` | Schema-subset validator for the data files |
| `tests/` | Minimal unittest that runs the validator on this tree |

## What is not built yet

The public library API and the CLI are specified, not implemented:

- `avpl.api`: `load_project`, `parse`, `lint`, `build`, `explain`
- Results are JSON-serializable, carry `schema_version`, and use codes from
  `docs/error-codes.json`
- CLI: `avpl lint | build | explain | validate-data | list-profiles | list-vocab`
- JSON output by default when stdout is not a TTY
- Exit codes: `0` ok, `1` lint errors, `2` usage, `3` data/schema error, `4` internal

Do not call those commands yet; they are not in this draft.

## Design rules

- **Library first.** The CLI is a thin wrapper over `avpl.api`.
- **Data, not code.** A new model, vocab term, language table, prompt-limit
  family, or project sheet is a TOML file plus (if needed) a schema tweak.
  No code change for a new profile, term, or catalog family.
- **KEEP and AVOID are separate fields.** Profiles decide how AVOID is sent: as
  `negative_prompt` when the model has one, or as positive `=>` rewrites in the
  prompt when it does not. Lite and Grok Imagine stills use positive rewrites.
- **Offline.** The specified library and CLI never bill, call a model, or
  touch the network. `EST_COST` and `--cap` are local estimates.
  Over-cap behavior is configurable (`cost_cap_mode = "stop"` is this
  project's default; see `examples/avpl.config.example.toml`). A stop can
  be overridden only with `--allow-over-cap` or a recorded approval.
- **Prompt caps.** Model-family hard caps live in `data/prompt-limits.toml`
  and `[prompt].max_chars` (chart figures, `verified = false`). Lint warns
  at about 60% of the cap (`AVPL-L136`) and errors, with no override, when
  the compiled prompt (Unicode code points, per clip) is longer than the
  cap (`AVPL-L137`); the model would truncate. Config may lower the cap or
  change `warn_ratio`, never raise the cap. The older 800 (en) / 300 (ja,
  zh) figures are unverified working budgets, not the hard stop.
- **Unverified limits** in other families (durations, language working
  budgets without a model cap) only warn when exceeded; `published` or
  `tested` limits error. Do not describe an unverified chart number as
  official.
- **No secrets in the repo.** API keys come only from environment variables
  (for example `OPENROUTER_API_KEY` or `XAI_API_KEY`) and are never written to
  disk by this toolkit, never interpolated into compiled output, and never
  committed. A local `.env` file, if you use one, stays untracked.
- **Generic public examples only.** Private canon belongs in a local
  `projects/` sheet that is not published.

## License and contributing

Licensed under the Apache License, Version 2.0 (see `LICENSE` in the
`avpl-toolkit` repo). Contributions use a Developer Certificate of Origin
sign-off; see `CONTRIBUTING.md`.
