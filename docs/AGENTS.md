# Agent guide (Phase 1 MVP)

This note is for agents (and for humans who want the same contract). It
describes the shipped library and CLI in package `0.1.0`.

Repository: `avpl-toolkit`. Package and command: `avpl`. Version:
`avpl.__version__` (also in `pyproject.toml`). Scope, checklist, and the
`v0.1.0` release gate are in `docs/MVP.md`; changes in `CHANGELOG.md`;
judgment calls in `docs/DECISIONS.md`. Status: first release `0.1.0` (tagging is a maintainer step).

## Loop

1. Read `llms.txt`, `docs/MVP.md`, and this file. Work from the repo root
   (or pass `--root PATH` / set `AVPL_ROOT`), so profiles, vocab, language
   tables, `data/prompt-limits.toml`, `data/qa-verdicts.toml`, and schemas load
   from the checkout or from the installed package's bundled `avpl/toolkit` copy.
2. `avpl lint FILE` (`api.lint`). The document's `PROJECT` / `USE:
   project=` sheet is found in `projects/` or `examples/projects/` next to
   the file, its parents, or the repo root; `--project PATH` overrides.
3. If `ok` is false (exit 1), stop and return the lint result. Do not
   compile, and do not call a paid model.
4. `avpl build FILE` (`api.build`) for language `en`. Each clip's prompt is
   counted in Unicode code points. Warn at `ceil(warn_ratio × max_chars)`
   (`AVPL-L136`, default 0.6), and also warn when the compiled length exceeds
   the family's informational `effective_chars` figure. Hard-stop with
   `AVPL-L137` (error, exit 1, no override) only when the length is greater
   than `[prompt].max_chars` (after a lowering-only config or `--prompt-max-chars`).
   On high negation-sensitivity targets, `AVPL-L138` is an error by default,
   so `build` withholds the prompt until the hidden thing is rewritten.
5. Optionally `avpl explain FILE` to show where each prompt sentence came
   from, AVOID and hidden-thing rewrites, vocab used, omitted fields, CUT
   and TIME assembly notes, and the cost estimate (`EST_COST`).
6. Do not call a model, open a network socket, or bill from this toolkit.
   `avpl` is strictly offline. If some other tool later submits a compiled
   prompt, that is outside this library, and it needs the operator's explicit
   approval in the current task (`AVPL-L129`). A lint pass or an under-cap
   estimate is not permission to spend.

## Commands

```
avpl lint PATH    [--target ID] [--project PATH] [--config PATH] [--root PATH]
                  [--language en] [--cap AMOUNT] [--cost-cap-mode stop|warn]
                  [--allow-over-cap] [--approval-ref ID] [--warn-ratio R]
                  [--prompt-max-chars N] [--hidden-word-check warn|error]
                  [--source-name NAME] [--json | --text]
avpl build PATH   (same options as lint)
avpl explain PATH (same options, without the cost flags)
avpl validate-data [--root PATH]          (alias: avpl validate)
avpl list-profiles [--root PATH]
avpl list-vocab [--group GROUP] [--root PATH]
avpl version
```

`python -m avpl ...` is the same CLI without an install. `--target`
overrides the document `TARGET`. `build` and `explain` compile only
`grok-imagine-still`, `grok-imagine-video-builtin`, `grok-imagine-video-builtin-flf`, and
`openrouter-grok-imagine-video-1.5-lite`; any other profile is
`AVPL-U005` (exit 2). `lint` checks every profile.

`--warn-ratio`, `--prompt-max-chars`, and `--hidden-word-check` are lint
inputs (not document fields). `--prompt-max-chars` and config
`[prompt].max_chars` may only lower the profile cap; a higher value is
`AVPL-U007` (exit 2). There is no override that continues past
`AVPL-L137`. Config is read from `--config`, else `$AVPL_CONFIG`, else
`./avpl.config.toml` when present.

`--cap` is a lint input (not a document field). Per clip, `EST_COST` =
(seconds × per-second rate) + first-frame fee when a start still is used,
then sum the clips. The lite 720p rate is verified (0.03 USD/s + 0.01
first-frame, checked 2026-11-19). The built-in Grok Imagine video profiles
use a documented best-guess rate (0.015 USD/s + 0.005 first-frame) and mark
`cost_estimate.confidence = "best_guess"`. `--cap` can fire `AVPL-L132` on
those estimates. If a profile has no usable rate at all, `cost_estimate` is
omitted and `--cap` cannot fire `AVPL-L132`.

`cost_cap_mode` defaults to `stop` for this project (see
`examples/avpl.config.example.toml`). In stop mode, an over-cap estimate is
`AVPL-L132` as an error (exit 1) with `override_available: true`. Pass
`--allow-over-cap` (`allow_over_cap=True`) or `--approval-ref` matching a
loaded project-sheet `[[approvals]]` id of `kind = "cost_cap"` to downgrade
it to a logged warning with `overridden: true` and the approval source on
the lint result. A free-form `--approval-ref` that does not match is
`AVPL-U001` (exit 2). In warn mode, over-cap is a warning only. It is never
a live quote, the toolkit never bills, and an override is not permission to
spend.

Non-interactive: no prompts, no pagers. JSON on stdout when stdout is not a
TTY, and with `--json`. `--text` (or a TTY) prints a short summary. Usage,
data, and internal failures still print a JSON object with `ok: false`,
`exit_hint`, and one diagnostic.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | Success. Lint warnings and info findings still exit 0. |
| 1 | Lint or parse errors (`ok: false` because at least one `error` diagnostic). |
| 2 | Usage: bad arguments, missing file, unknown target or language, data-only target for build (`AVPL-U001`–`AVPL-U007`). |
| 3 | Data or schema error: profile, vocab, project sheet not found or invalid, unknown `@id` on a loaded sheet (`AVPL-D001`–`AVPL-D006`). |
| 4 | Internal error (`AVPL-I001`). |

## Library

```python
from avpl import api

lint = api.lint("examples/01-single-mover.avpl")          # LintResult
build = api.build("examples/09-multi-clip-film.avpl")     # BuildResult
explain = api.explain("KIND: still\nTARGET: grok-imagine-still\nSUBJECT: a lantern\n")
build.ok, build.exit_code, build.to_dict(), build.to_json()
```

`document` may be a path, a `Document` from `api.parse`, or AVPL text.
Usage and data problems raise `avpl.errors.UsageError` (exit 2) and
`DataError` (exit 3); parse errors come back as a result (`ok: false`,
exit 1). Pass `config={}` for a run that ignores `$AVPL_CONFIG` and
`./avpl.config.toml`.

### Stability contract (0.1.x)

Downstream tools (for example a prompt desk or a game-master assistant) read
`result.data`, a plain `dict`. For every 0.1.x release:

- The top-level keys of `lint`, `build`, and `explain` `.data`, and the
  per-clip keys of `build` `.data["clips"]`, keep their names, types, and
  meaning. Changes are **additive only**: new optional keys may appear (for
  example `cost_estimate.confidence` and `basis` in 0.1.0.dev2, `mcrf` when
  a document opts into MCRF, or `layers` and `provenance` (since 0.1.0.dev5) when it
  uses LAYERS, SPLIT or PROVENANCE; `clips[].motion_specificity` since 0.1.0.dev7); no key is removed or renamed.
- Optional keys stay optional: `cost_estimate` appears only when a price is
  known; the cap keys (`cap`, `cost_cap_mode`, ...) only when a cap is given.
- Diagnostic objects always have `code`, `severity`, and `message`; `hint`,
  `line`, `column`, `path`, `clip`, `confidence`, and `overridden` appear
  when they apply. New lint codes may appear; consumers should handle
  unknown codes by severity.
- `schema_version` stays 1. A breaking change would bump it and the minor
  version.

`tests/test_api_contract.py` pins these keys; a failing pin means the change
needs a CHANGELOG entry and, if it removes or renames anything, a new minor
version.

## Motion specificity (0.1.0.dev7)

How detailed compiled motion text is. Levels: `loose` (subject, action,
mood keywords, camera; no beat-by-beat), `guided` (one start beat and one
end beat), `choreographed` (full step-by-step, including timing). Grok
Imagine video profiles default to `loose`. The Kling reference profile
defaults to `choreographed`. Stills omit the field.

Override with a `MOTION_SPECIFICITY: loose|guided|choreographed` line (clip,
or after `SCENE` before `CLIP`, or in the film header), the project sheet,
or config `motion_specificity`. Caps for `AVPL-L154` are in profile
`[lint.motion_specificity]` and config `[motion_specificity_limits.<level>]`.
An unknown value is `AVPL-L155` (error). Prefer looser motion lines for Grok
Imagine; do not pack "then... then... then..." choreography into a `MOVER`
direction when the target is loose.

## Pose and garment-length terms (0.1.0)

Vocab groups `poses` and `garment_lengths` list controlled terms (`avpl
list-vocab --group poses`). To have a term checked, mark it: `pose: heel sit`,
`hem: midi`, `skirt length: maxi`. An unknown marked term gets the info hint
`AVPL-L156` with the closest known terms. It never fails a run and never
changes a compiled prompt. Unmarked prose is not checked.

## JSON output shapes

Every result includes `"schema_version": 1`, `ok`, `exit_hint`,
`diagnostics`, and `counts`. Formal schemas: `schemas/lint-result.schema.json`,
`schemas/build-result.schema.json`, `schemas/explain-result.schema.json`.
Goldens: `examples/lint-fail/*.expected.json` (lint),
`tests/goldens/compiled/*.json`, and `tests/goldens/explain/*.json`.

### lint

```json
{
  "schema_version": 1,
  "ok": false,
  "source": "examples/lint-fail/bad-l102-two-camera-moves.avpl",
  "target": "openrouter-grok-imagine-video-1.5-lite",
  "language": "en",
  "exit_hint": 1,
  "char_count": 280,
  "char_cap": 4096,
  "warn_ratio": 0.6,
  "warn_at": 2458,
  "char_percent": 6.8,
  "limit_ref": "grok-imagine-video",
  "char_cap_source": "profile",
  "diagnostics": [
    {
      "code": "AVPL-L102",
      "severity": "error",
      "line": 9,
      "column": 1,
      "path": "CAMERA",
      "message": "This clip names more than one camera move (pan-right and push-in).",
      "hint": "Keep at most one camera move per clip. ..."
    }
  ],
  "counts": { "error": 1, "warning": 0, "info": 0 }
}
```

`ok` is true only when `counts.error` is 0. Diagnostics are sorted by line,
then column, then code. `clip` is set in film files. Heuristic rules
(`AVPL-L103`, `AVPL-L106`, `AVPL-L122`, `AVPL-L134`, `AVPL-L138`) include
`"confidence": "heuristic"`. Cost fields (`cap`, `cost_cap_mode`,
`cost_estimate`, `override_available`, `overridden`, `approval`) appear only
when `--cap` is given. In a film, the top-level `char_*` fields describe the
clip closest to its cap, and `prompt_lengths` lists every clip.

### build

```json
{
  "schema_version": 1,
  "ok": true,
  "source": "examples/10-builtin-staggered-strike.avpl",
  "target": "grok-imagine-video-builtin",
  "language": "en",
  "exit_hint": 0,
  "prompt": "First, the young cadet in the gray tunic strikes, ...",
  "negative_prompt": null,
  "char_count": 1440,
  "char_budget": { "language": "en", "max_chars": 4096, "warn_ratio": 0.6, "warn_at": 2458, "limit_ref": "grok-imagine-video" },
  "frames": { "first": "yard-drill-start.jpg", "last": null, "mid": [] },
  "duration_seconds": 5,
  "clips": [
    { "clip": 1, "target": "grok-imagine-video-builtin", "kind": "video",
      "prompt": "First, ...", "negative_prompt": null, "char_count": 1440,
      "frames": { "first": "yard-drill-start.jpg", "last": null, "mid": [] },
      "duration_seconds": 5, "notes": ["Assembly: ..."] }
  ],
  "notes": ["Assembly: Grok Imagine MP4s carry a second thumbnail video stream. ..."],
  "diagnostics": [],
  "counts": { "error": 0, "warning": 0, "info": 0 }
}
```

`clips[]` always has one entry per clip; the top-level `prompt` is set only
for a single-clip document (`null` for films). When lint has errors, every
`prompt` is `null` and `ok` is false. On `positive_rewrite` profiles,
`negative_prompt` is always `null` and the rewrites are folded into
`prompt`. `notes` carries assembly notes (`CUT`, `TIME`, `CUE`, video
`TEXT`, the profile's MP4 stream note, camera creep margin); they are not
part of the prompt.

### explain

```json
{
  "schema_version": 1,
  "ok": true,
  "source": "examples/11-builtin-truck-then-push.avpl",
  "target": "grok-imagine-video-builtin",
  "avoid_strategy": "positive_rewrite",
  "clips": [
    {
      "index": 1, "kind": "video", "compiled": true,
      "fields": { "CAMERA": [ { "line": 20, "value": "truck-right | ...", "from_header": false } ] },
      "lines": [
        { "text": "The camera slides sideways to the right without moving closer, ...",
          "sources": [ { "origin": "document", "key": "CAMERA", "line": 20 } ],
          "rules": ["compile.camera", "F2.truck-wording"], "vocab": ["truck-right"] }
      ],
      "prompt": "...", "char_count": 971, "omitted": [], "notes": []
    }
  ],
  "rewrites": [ { "from": "extra people", "to": "only the guard in frame", "strategy": "positive_rewrite", "line": 12, "key": "AVOID", "clip": 1 } ],
  "vocab_used": ["walk", "truck-right", "push-in"],
  "profile": { "id": "grok-imagine-video-builtin", "kind": "video", "compile_target": true },
  "notes": [],
  "diagnostics": [],
  "counts": { "error": 0, "warning": 0, "info": 0 }
}
```

`sources[].origin` is `document`, `project` (with `id` and `field`, for
example `characters.guard.handedness`), or `profile`. Rule ids such as
`F2.anti-push`, `F3.framing-change`, `F9.ref-expansion`, and
`F11.hidden-rewrite` name the compile rule in `docs/SPEC.md` §7.1; `A2.*`
rules are ENTER / EXIT (§4.6) and `MCRF.*` rules are MCRF (§4.7). When a
document opts into MCRF, build and explain also return a top-level `mcrf`
object (roster, count, review checklist, attribution, disclaimer).

### validate-data

`avpl validate-data` (or `python tools/validate_data.py --json`) prints:

```json
{ "schema_version": 1, "ok": true, "checked": 75, "errors": [], "root": "." }
```

## Multi-character scenes (MCRF)

For two or more established characters in one frame, opt in with
`FIDELITY: mcrf` (SPEC §4.7). Credit: MCRF v1.0, Community Edition, by Cmdr.
Gloval (The Pod Discord, Prompting-general);
text and terms in `docs/third-party/MCRF-v1.0-community.md`.

1. Give every character a `label`, a `signature` list, and a `scale` on the
   project sheet (fixes `AVPL-L144`; distinct signatures fix `AVPL-L145`).
2. List the cast in order: `CHARACTERS: @a @b @c`. The roster lock compiles
   "exactly N" from it; keep any "three crew members" text and
   `FIDELITY: mcrf | count: N` in step (`AVPL-L146`).
3. Use the compact mode. `mcrf-full` (~4,700 characters) fails the 4,096
   video cap (`AVPL-L137`) and is mostly negative phrasing.
4. For a still group shot: `avpl build FILE --mcrf-stage composition`, generate,
   then `--mcrf-stage refine` (with the stage-one image as reference where the
   tool supports it).
5. Check each result against `mcrf.clips[].checklist` in the build or explain
   JSON. Never report MCRF as a guarantee; it is not validated on every
   platform.

## Layer plans and asset provenance (0.1.0.dev5)

For a lyric-video idle still that will be animated locally (not by a video
model), describe the stack with `LAYERS` and finer parts with `SPLIT`; keep
the recipe of each generated asset with `PROVENANCE` (SPEC §4.8). None of
these keys is compiled into a prompt. `build` and `explain` return the data
as optional top-level `layers` (per-clip `order`, `stack`, and a `local_plan`
with one row per layer) and `provenance` (`records`) objects.

1. List layers **back-to-front**: the first name is the farthest back.
2. Start coarse (about a dozen parts or fewer, `AVPL-L151`), then `SPLIT` a
   part that needs more: `SPLIT: eyes | order: sclera, iris, lashes`.
3. Name only layers that exist in `motion:` (`AVPL-L150`).
4. Once a document has any `PROVENANCE` line, give every `file=` it uses one
   (`AVPL-L153`). Write `prompt_ref:` and `input:` as project-relative paths
   with forward slashes (`AVPL-L152`); never an absolute or personal path.
5. Credits for the underlying ideas are in `docs/REFERENCES.md` and `NOTICE`;
   habit-only notes (proposals 18 to 25) are in `docs/HABIT-NOTES.md` (credits in
   `docs/REFERENCES.md`) and are not implemented.

## Writing documents that lint clean

- Restate facing in a directional mover's stopping pose: `end: ..., still
  facing screen-right` (`AVPL-L134`).
- Say the camera does not push on static and truck shots: `CAMERA: static |
  locked, does not move or zoom` (`AVPL-L133`).
- Use `@ids` and give characters a `label` on the project sheet; never put a
  bare name in prompt text (`AVPL-L135`).
- Never name a hidden thing; rewrite it: `KEEP: the sun stays hidden => an
  even overcast sky with no bright patch` (`AVPL-L138`).
- Give impacts a contact time: `MOVER 1: @cadet | strike | ... | contact:
  0.6s | end: ...` (`AVPL-L139`).
- Use `OFFSCREEN: the drill sergeant | right` for an off-screen target.

## Limits and keys

- Never upgrade an `unverified` limit, or a prompt-limit entry with
  `verified = false`, to a published cap in prose or in a profile without
  an official source. Chart caps in `data/prompt-limits.toml` start as
  `verified = false`. A compiled prompt that exceeds `[prompt].max_chars`
  is still `AVPL-L137` (error, no override), because the model would
  truncate; that hard stop is not an upgrade of the chart to "published".
- Count compiled prompt length as Unicode code points per clip. ja/zh use
  the same numeric cap as English. Warn at about 60% of the cap
  (`AVPL-L136`); hard-stop only above the cap (`AVPL-L137`).
- Never invent millimeter, foot, or meter values. Use `source=` or a
  qualitative `*-feel` term (`AVPL-L114` covers distance and lens numbers).
- The library and CLI are strictly offline. Do not call a model, do not
  touch the network, do not bill, do not read API keys, and do not write
  `.env` files. Cost output is an estimate from local profile data only.
- `list-profiles` and `list-vocab` read the data files as they are, not a
  compiled-in list.

## Adding models or terms

Drop a TOML file in `profiles/`, `vocab/`, or `lang/`, add a family to
`data/prompt-limits.toml`, or add a project sheet, then run
`avpl validate-data`. See `CONTRIBUTING.md`. No code change is required for
a new profile, term, or prompt-limit family that already fits the schema.
A profile becomes a compile target by adding a `[compile]` table with
`target = true` (see `docs/SPEC.md` §5.1). A profile `[prompt].limit_ref`
must match a catalog id, and `[prompt].max_chars` must equal that family's
`max_chars`. After a behavior change, run `python tools/regen_goldens.py`
and review the golden diff. Package version bumps are described in
`CONTRIBUTING.md` (keep `pyproject.toml` and `avpl/__init__.py` in sync; do
not tag or push unless a maintainer asked).
