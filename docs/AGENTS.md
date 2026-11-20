# Agent guide (Phase 0 draft)

This note is for agents (and for humans who want the same contract). The
library and CLI described here are **specified, not implemented**, except for
`python tools/validate_data.py`.

Repository: `avpl-toolkit`. Package and command: `avpl`.

## Intended loop

1. Read `llms.txt` and this file. Load profiles, vocab, and language tables
   from the repo (and an optional project sheet).
2. `load_project` if the document names a `PROJECT`.
3. `parse` the `.avpl` source.
4. `lint` against the `TARGET` profile. If `ok` is false, stop and return the
   lint result. Do not compile, and do not call a paid model.
5. `build` for the requested language. Honor `char_budget.status`. An
   `unverified` over-budget finding is a warning, not a hard failure, unless
   the operator asked for a hard cap.
6. Optionally `explain` to show AVOID rewrites, vocab used, frame pins, CUT
   assembly notes, and the cost estimate (`EST_COST`).
7. Do not call a model, open a network socket, or bill from this toolkit.
   `avpl` is strictly offline. If some other tool later submits a compiled
   prompt, that is outside this library, and it needs the operator's explicit
   approval in the current task (`AVPL-L129`). A lint pass or an under-cap
   estimate is not permission to spend.

Phase 0 stops after step 1 plus schema validation of the data files.

## Commands (future CLI)

```
avpl lint PATH [--target ID] [--project PATH] [--language LANG] [--cap AMOUNT]
           [--cost-cap-mode stop|warn] [--allow-over-cap] [--approval-ref ID]
avpl build PATH [--target ID] [--project PATH] [--language LANG]
avpl explain PATH [--target ID] [--project PATH]
avpl validate-data [--root PATH]
avpl list-profiles
avpl list-vocab [--group GROUP]
```

`--cap` is a lint input (not a document field). Per clip, `EST_COST` =
(seconds × per-second rate) + first-frame fee when a start still is used,
then sum the clips. The rate must be a verified resolution tier (lite 720p:
0.03 USD/s + 0.01 first-frame, checked 2026-11-19). If the resolution has no
verified rate, mark the estimate unverified and do not invent a number.

`cost_cap_mode` defaults to `stop` for this project (see
`examples/avpl.config.example.toml`). In stop mode, an over-cap estimate is
`AVPL-L132` as an error (exit 1) with `override_available: true`. Pass
`--allow-over-cap` (`allow_over_cap=True`) or `--approval-ref` (matching a
project-sheet `[[approvals]]` entry, or a free-form string) to downgrade it
to a logged warning with `overridden: true` and the approval source on the
lint result. In warn mode, over-cap is a warning only. It is never a live
quote, the toolkit never bills, and an override is not permission to spend.

Non-interactive: no prompts, no pagers. JSON on stdout when stdout is not a
TTY, and when `--json` is passed. Human text is allowed on a TTY without
`--json`.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | Success. Lint warnings and info findings still exit 0. |
| 1 | Lint errors (`ok: false` because at least one `error` diagnostic). |
| 2 | Usage: bad arguments, missing path, unknown flag. |
| 3 | Data or schema error (profile, vocab, language table, project sheet, or a broken schema). |
| 4 | Internal error. |

`tools/validate_data.py` in Phase 0 uses only `0` and `3`.

## JSON output shapes

Every result includes `"schema_version": 1`. Formal schemas live in
`schemas/lint-result.schema.json`, `schemas/build-result.schema.json`, and
`schemas/explain-result.schema.json`.

### lint

```json
{
  "schema_version": 1,
  "ok": false,
  "source": "examples/lint-fail/bad-l102-two-camera-moves.avpl",
  "target": "openrouter-grok-imagine-video-1.5-lite",
  "language": "en",
  "exit_hint": 1,
  "diagnostics": [
    {
      "code": "AVPL-L102",
      "severity": "error",
      "line": 8,
      "column": 1,
      "path": "CAMERA",
      "message": "This clip names more than one camera move (pan-right and push-in).",
      "hint": "Keep at most one camera move per clip."
    }
  ],
  "counts": { "error": 1, "warning": 0, "info": 0 }
}
```

`ok` is true only when `counts.error` is 0. Goldens in
`examples/lint-fail/*.expected.json` follow this shape and will be used as
CLI golden tests when the linter ships. Heuristic rules (`AVPL-L103`,
`AVPL-L106`, `AVPL-L122`) include `"confidence": "heuristic"` and default to
warning, so they do not fail the run. An optional `cap` and `cost_estimate`
appear when `--cap` is used or when profile pricing is present.

### build

```json
{
  "schema_version": 1,
  "ok": true,
  "source": "examples/01-single-mover.avpl",
  "target": "openrouter-grok-imagine-video-1.5-lite",
  "language": "en",
  "prompt": "compiled motion-only prose...",
  "negative_prompt": null,
  "char_count": 412,
  "char_budget": { "value": 800, "status": "unverified", "language": "en" },
  "frames": { "first": "mira-wharf-start.jpg", "last": null, "mid": [] },
  "duration_seconds": 5,
  "warnings": [],
  "diagnostics": [],
  "notes": []
}
```

On `positive_rewrite` profiles, `negative_prompt` is always `null` and the
rewrites are already folded into `prompt`.

### explain

```json
{
  "schema_version": 1,
  "ok": true,
  "source": "examples/01-single-mover.avpl",
  "target": "openrouter-grok-imagine-video-1.5-lite",
  "avoid_strategy": "positive_rewrite",
  "document": {},
  "clips": [],
  "rewrites": [
    { "from": "extra people", "to": "only @mira in frame", "strategy": "positive_rewrite" }
  ],
  "vocab_used": ["walk", "push-in", "ease-out", "50mm-feel"],
  "profile": { "id": "openrouter-grok-imagine-video-1.5-lite", "kind": "video" },
  "notes": [],
  "diagnostics": []
}
```

The parsed `document` / `clips` object shape will be locked when the parser
ships; do not depend on an unofficial parse tree before then.

### validate-data (Phase 0)

`python tools/validate_data.py` prints a text report by default. Pass `--json`
for a small machine-readable summary:

```json
{
  "schema_version": 1,
  "ok": true,
  "checked": 12,
  "errors": []
}
```

## Limits and keys

- Never upgrade an `unverified` limit to a published cap in prose or in a
  profile without an official source.
- Never invent millimeter, foot, or meter values. Use `source=` or a
  qualitative `*-feel` term (`AVPL-L114` covers distance and lens numbers).
- The library and CLI are strictly offline. Do not call a model, do not
  touch the network, do not bill, do not read API keys, and do not write
  `.env` files. Cost output is an estimate from local profile data only.
- `list-profiles` and `list-vocab` should read the data files as they are, not
  a compiled-in list.

## Adding models or terms

Drop a TOML file in `profiles/`, `vocab/`, or `lang/`, or add a project sheet,
then run `python tools/validate_data.py`. See `CONTRIBUTING.md`. No code
change is required for a new profile or term that already fits the schema.
