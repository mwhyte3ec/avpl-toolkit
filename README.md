# AVPL (Audio Visual Prompting Language)

## Status

> **Status: `0.1.0`, the first release (Phase 1 MVP).**

Current version: `0.1.0` (`pyproject.toml`, `avpl/__init__.py`).
AVPL was started by Malchome and is meant to be maintained by its
community; see `GOVERNANCE.md`.

The parser, linter, compiler, `explain`, and the JSON CLI work for the
MVP compile targets listed below. The scope and the `v0.1.0` release checklist are in
`docs/MVP.md`; changes are in `CHANGELOG.md`; judgment calls are in
`docs/DECISIONS.md`.

Public examples live in `examples/` and `examples/projects/` and are
tracked. A local `/projects/` directory and `.env` stay untracked so canon
and secrets stay out of git. Text files are committed as LF
(`.gitattributes`: `* text=auto eol=lf`). Licensed under Apache-2.0.

AVPL is a line-oriented language for still and motion prompts. The Python
package `avpl` (Python 3.12+, standard library only) parses a document,
lints it against a model profile, and compiles it into a target prompt.
MVP compile targets:

- `grok-imagine-still`
- `grok-imagine-video-builtin` (built-in Grok Imagine video, start frame only)
- `grok-imagine-video-builtin-flf` (built-in Grok Imagine video, first and last frame, for `LOOP: first-last`)
- `openrouter-grok-imagine-video-1.5-lite` (start frame only)

Other profiles (Suno, Kling, `grok-imagine-video-1.5`) are data-only:
`avpl lint` checks them and `avpl build` refuses them (`AVPL-U005`).
Everything is offline: no network, no model calls, no billing. Cost
figures are estimates from local profile data.

**Multi-character scenes (MCRF).** `FIDELITY: mcrf` adds a roster lock
(exact count, each character's signature details and relative size) and a
short fidelity directive adapted from the community **Multi-Character
Reference Fidelity Protocol (MCRF) v1.0** by Cmdr. Gloval, plus a review
checklist in the output and a two-stage stills workflow
(`--mcrf-stage composition|refine`). MCRF helps; it does **not** guarantee
character consistency and has not been validated on every platform. See
`docs/SPEC.md` §4.7 and `docs/third-party/MCRF-v1.0-community.md` (the
original text, under its author's own terms, not Apache-2.0).

**Layer plans and provenance.** `LAYERS` and `SPLIT` describe a still as a
back-to-front stack of parts for local motion (lyric-video idles).
`PROVENANCE` keeps the recipe (generator, prompt file, settings) with an
asset. None of these keys is compiled into a model prompt; they appear as
optional `layers` and `provenance` objects on `build` and `explain`. See
`docs/SPEC.md` §4.8.

**Motion specificity.** Video profiles set how detailed compiled motion
text is (`loose`, `guided`, or `choreographed`). Grok Imagine defaults to
`loose`; Kling reference defaults to `choreographed`. Override with
`MOTION_SPECIFICITY`, the project sheet, or config. See `docs/SPEC.md`
§4.1 and §7.1.

This project is meant to be used by humans and by agents. See
`docs/AGENTS.md` and `llms.txt`.

## Quick start

Requires Python 3.12 or newer. No dependencies. Run from the repo root
(Windows: use `py` or `python` instead of `python3`).

```bash
python3 -m avpl lint examples/01-single-mover.avpl       # JSON lint result
python3 -m avpl build examples/10-builtin-staggered-strike.avpl
python3 -m avpl explain examples/11-builtin-truck-then-push.avpl --text
python3 -m avpl validate-data                             # data files vs schemas
python3 -m unittest discover -s tests -v                  # the test suite
```

Optional: `pip install -e .` registers the same CLI as `avpl`. The data
(`schemas/`, `profiles/`, `vocab/`, `lang/`, `data/`) is read from this
checkout, from the bundled `avpl/toolkit` copy after `pip install`, or by
passing `--root PATH` / setting `AVPL_ROOT`.

Example (`avpl lint`, trimmed):

```bash
python3 -m avpl lint examples/lint-fail/bad-l139-impact-no-contact.avpl
```

```json
{
  "ok": true,
  "source": "examples/lint-fail/bad-l139-impact-no-contact.avpl",
  "target": "grok-imagine-video-builtin",
  "exit_hint": 0,
  "char_count": 669,
  "char_cap": 4096,
  "warn_at": 2458,
  "diagnostics": [
    {
      "code": "AVPL-L139",
      "severity": "warning",
      "line": 13,
      "column": 1,
      "path": "MOVER 1",
      "message": "Mover 1 is an impact (strike) with no explicit contact time.",
      "hint": "Add contact: 0.6s (or at=0.6s) to the MOVER line ..."
    }
  ],
  "counts": { "error": 0, "warning": 1, "info": 0 }
}
```

Library:

```python
from avpl import api

result = api.build("examples/10-builtin-staggered-strike.avpl")
print(result.ok, result.exit_code)
print(result.data["clips"][0]["prompt"])
```

Commands: `lint`, `build`, `explain`, `validate-data` (alias `validate`), `list-profiles`,
`list-vocab`, `version`. Common flags: `--target`, `--project`, `--config`,
`--root`, `--cap`, `--cost-cap-mode stop|warn`, `--allow-over-cap`,
`--approval-ref`, `--warn-ratio`, `--prompt-max-chars` (lower only),
`--hidden-word-check warn|error`, `--json` / `--text`. JSON is printed when
stdout is not a terminal. Exit codes: `0` ok (warnings allowed), `1` lint
or parse errors, `2` usage, `3` data or schema error, `4` internal.

To explore the language, start with:

- `docs/SPEC.md` — grammar, fields, lint rules, compile rules, AVOID handling
- `docs/QA-IMAGE-CLIP.md` — generic still and clip review checklist (person or any bot)
- `examples/01-single-mover.avpl` — one action, one camera move, stopping pose
- `examples/09-multi-clip-film.avpl` — a three-clip film with TIME, CUE, TEXT, and CUT
- `examples/10-builtin-staggered-strike.avpl` — the 2026-11-20 field-test compile rules
- `examples/lint-fail/` — one deliberately bad file per rule, with
  `*.expected.json` goldens (per-file flags in `golden-args.json`)
- `profiles/` — model targets (data files; add a model with no code change)
- `examples/projects/` — generic project spec sheets
- `docs/case-studies/podmas.md` — a lyric-video series worked end to end, and `docs/USAGE-TIPS.md` — practical tips from it

## What ships

| Path | Role |
| --- | --- |
| `avpl/` | Library: `api` (load_project, parse, lint, build, explain), parser, linter, compiler, cost estimate, CLI (`avpl.cli:main`, `python -m avpl`), schema validator |
| `docs/MVP.md` | Phase 1 MVP scope, checklist, and `v0.1.0` release gate |
| `docs/DECISIONS.md` | Choices made where the spec was ambiguous |
| `CHANGELOG.md` | Keep a Changelog history (SemVer) |
| `docs/SPEC.md` | Grammar (EBNF-ish), field catalog, lint rule IDs, compile rules |
| `docs/AGENTS.md` / `llms.txt` | Agent loop, commands, and JSON output shapes |
| `docs/error-codes.json` | Stable machine-readable codes |
| `docs/FINDINGS-2026-11-20.md` | Field-test findings behind L133–L135, L138, L139 and the built-in profile |
| `docs/SOURCES.md` | Research attribution (paraphrased, not copied) and leads |
| `docs/REFERENCES.md` | Bibliography with licenses (and term-only credits marked "no license, terms only, not images") |
| `docs/QA-IMAGE-CLIP.md` | Generic still and clip review checklist (person or any bot); verdicts in `data/qa-verdicts.toml` |
| `schemas/` | JSON Schemas for profiles, vocab, language tables, projects, results, config, and prompt-limit catalogs |
| `data/prompt-limits.toml` | Model-family prompt character caps (all `verified = false` as of the 2026-11-20 chart) |
| `data/qa-verdicts.toml` | Image and clip QA verdicts (`PASS`, `FIX-LOCAL`, `REGENERATE`, `ASK`) |
| `profiles/` | Compile targets: `grok-imagine-still` (cap 8000), `grok-imagine-video-builtin` (cap 4096; pricing unverified), `grok-imagine-video-builtin-flf` (same path with last-frame pin for loops), `openrouter-grok-imagine-video-1.5-lite` (cap 4096; 720p pricing verified 2026-11-19). Data-only: `grok-imagine-video-1.5`, `kling-v3.0-pro-reference`, `suno` (stub) |
| `vocab/` | Camera moves, shot sizes, angles, lens terms, motion verbs, impact verbs, staging, speed/ease, lighting, transforms, poses, garment lengths |
| `lang/` | Starter Japanese and Chinese phrase tables (`needs_native_review = true`; not compiled in the MVP) |
| `examples/` | Generic still and start-frame video samples, plus lint-fail goldens |
| `examples/avpl.config.example.toml` | Example config (`cost_cap_mode = "stop"`) |
| `tools/validate_data.py` | Thin wrapper over `avpl.validate` (kept for Phase 0 scripts) |
| `tools/regen_goldens.py` | Regenerate (or `--check`) the lint, compiled (build-result), and explain goldens |
| `tests/` | unittest suite: parser, rules, goldens (byte-exact), CLI exit codes, schema conformance, portability |

## Design rules

- **Library first.** The CLI is a thin wrapper over `avpl.api`.
- **Data, not code.** A new model, vocab term, language table, prompt-limit
  family, or project sheet is a TOML file plus (if needed) a schema tweak.
  No code change for a new profile, term, or catalog family.
- **KEEP and AVOID are separate fields.** Profiles decide how AVOID is sent: as
  `negative_prompt` when the model has one, or as positive `=>` rewrites in the
  prompt when it does not. Lite and Grok Imagine stills use positive rewrites.
- **Offline.** The library and CLI never bill, call a model, or
  touch the network. `EST_COST` and `--cap` are local estimates.
  Over-cap behavior is configurable (`cost_cap_mode = "stop"` is this
  project's default; see `examples/avpl.config.example.toml`). A stop can
  be overridden only with `--allow-over-cap` or a recorded approval.
- **Prompt caps.** Model-family hard caps live in `data/prompt-limits.toml`
  and `[prompt].max_chars` (chart figures, `verified = false`). Lint warns
  at about 60% of the cap (`AVPL-L136`) and also warns when the compiled
  prompt exceeds the family's informational `effective_chars` figure.
  Lint errors, with no override, when the compiled prompt (Unicode code
  points, per clip) is longer than the cap (`AVPL-L137`); the model would
  truncate. Config may lower the cap or change `warn_ratio`, never raise
  the cap. The older 800 (en) / 300 (ja, zh) figures are unverified
  working budgets, not the hard stop.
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

## Known limits / open items

- **Prompt length caps are unverified.** Every cap in
  `data/prompt-limits.toml` is `verified = false` until a vendor publishes
  one. The linter warns early and stops only above the recorded cap.
- **Cost figures are estimates.** The built-in Grok Imagine video estimate
  (about $0.08 per 5 s clip with a start still) is a labeled best guess
  (`cost_estimate.confidence = "best_guess"`), not a price. Only the
  OpenRouter lite 720p rate is verified. The toolkit never bills.
- **Not yet in AVPL (planned):** reference-clip guidance (lint `AVPL-L140`),
  a Suno target (a stub profile exists), aspect-ratio handling, audio and
  fades, and habit-note items 19 and 20 (they depend on proposals not yet
  merged). Item 21 (game-art gear slots) is on hold. See `docs/MVP.md` and
  `docs/HABIT-NOTES.md`.
- **Pose and garment-length vocabulary is a hint, not a rule.** `AVPL-L156`
  is an info hint for marked terms only; it never fails a run.

## License and contributing

Licensed under the Apache License, Version 2.0 (see `LICENSE`). AVPL is one
shared repository that many people improve, so please send improvements
upstream instead of keeping a long-lived fork.

- Changes come in as fork or branch pull requests into `main`; nobody pushes
  to `main` directly. Every commit needs a DCO sign-off (`git commit -s`).
- Keep pull requests small and focused. Tests and `validate_data` must pass.
- Data-only and vocabulary changes get a lighter review than changes to the
  lint, compile, or schema code. Open an issue first for a big change.
- See `CONTRIBUTING.md` for the full guide and `GOVERNANCE.md` for how
  maintainers are chosen.
