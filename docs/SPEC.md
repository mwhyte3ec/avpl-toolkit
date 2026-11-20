# AVPL specification (Phase 0 draft)

Status: **draft**. This document defines the language, the data files, and the
lint catalog. A parser, linter, and renderer are not part of Phase 0. Schema
validation of the data files is.

Package and command name: `avpl`. Repository name: `avpl-toolkit`.

## 1. Goals

- Give still and motion prompts a stable, line-oriented form that a library
  can parse, lint, and compile to a model-specific prompt.
- Keep model knowledge, vocabulary, and language renderings in data files so
  a new profile or term needs no code change.
- Compile first to Grok Imagine stills and to OpenRouter
  `x-ai/grok-imagine-video-1.5-lite` (start-frame / first-frame only). Suno is
  a stub profile only.
- Stay usable by agents: JSON results, stable error codes, no interactive
  prompts, documented exit codes.

## 2. Document model

An AVPL document is UTF-8 text, one statement per line.

```
KEY: field | field
```

Blank lines are ignored. A `#` starts a comment to the end of the line, either
as a whole-line comment or after a statement. Documents may contain one or
more clips. If `CLIP:` is absent, the file is a single clip.

Example (abbreviated):

```
KIND: video
TARGET: openrouter-grok-imagine-video-1.5-lite
FRAME: camera POV
START: file=mira-wharf-start.jpg | @mira stands at the edge of the wharf
END: stopping pose | @mira still, lantern at hip height
MOVER 1: @mira | walk | screen-left -> screen-right along the wharf | two paces | 0.0-3.5s ease-out | end: stands still
CAMERA: push-in | toward @mira | small | 0.0-4.0s slow ease in/out | lens: 50mm-feel
HOLD: last 1.0s | @mira frozen in the stopping pose, camera nearly still
KEEP: @mira.look | closed dark coat | one lantern
AVOID: extra people => only @mira in frame
```

## 3. Grammar (EBNF-ish)

```
document      = { line } ;

line          = comment-line | blank | statement | separator ;

comment-line  = [ ws ], "#", { char - newline }, newline ;
blank         = [ ws ], newline ;
separator     = [ ws ], "---", [ ws ], newline ;   (* optional clip divider *)

statement     = [ ws ], key, ":", [ ws ], value, [ trailing-comment ], newline ;
trailing-comment = ws, "#", { char - newline } ;

key           = ident
              | ident, ws, integer ;               (* MOVER 1, CLIP 2 *)
ident         = letter, { letter | digit | "_" } ;
integer       = digit, { digit } ;

value         = field, { "|", field } ;
field         = { field-char } ;
field-char    = char - "|" - newline ;

(* Inside a field, attributes use token "=" token, for example: *)
(*   file=mira-wharf-start.jpg                                  *)
(*   source=camera-rig.json                                     *)
(*   at=3.5s                                                    *)
```

Notes:

- Keys are case-insensitive when parsed; documents should use the uppercase
  forms in this spec (`MOVER`, `CAMERA`, `KEEP`).
- `|` is the field separator. A literal `|` in prose is not supported in
  Phase 0; rephrase instead.
- `->` inside a field is ordinary text (a direction), not a grammar token.
- `=>` inside an `AVOID` value splits the banned item from its positive
  rewrite. It may appear at most once per `AVOID` line.
- `@ident` is a reference to a character or set id on a loaded project sheet.
  `@ident.look` refers to that entry's `look` (or a named keep).
- Numeric camera or lens values (`10 m`, `38mm`, `50mm`) MUST carry a
  `source=` attribute on the same field or statement. Qualitative forms such
  as `50mm-feel` do not need `source=`.

## 4. Field catalog

Fields below are grouped by use. Unknown keys are linted (`AVPL-L128`).

### 4.1 Document and clip headers

| Key | Fields | Notes |
| --- | --- | --- |
| `KIND` | `still` \| `video` \| `audio` | Required. Must match the target profile's `kind` (`AVPL-L125`). |
| `TARGET` | profile `id` | Required for lint/build. Must name a loaded profile. |
| `PROJECT` | project `id` | Optional. Loads that spec sheet for `@` refs and canon rules. |
| `DURATION` | seconds (`5s`, `8 s`, `5`) | Clip length. Checked against official profile max and the working action/atmosphere convention. |
| `CLIP` | integer ≥ 1 | Starts a new clip. Later statements apply to that clip until the next `CLIP` or `---`. |
| `NOTES` | free text | Human/agent notes. Not compiled into the model prompt. |

### 4.2 Shared motion fields (video)

| Key | Fields (in order when piped) | Notes |
| --- | --- | --- |
| `FRAME` | `camera POV` or `character POV` | Required when direction words are used (`screen-left`, `screen-right`, `toward`, and similar). One choice for the whole clip. |
| `START` | optional `file=...`, then a description of the first still | For image-to-video, `file=` names the first-frame still. The description should identify what is already in that still, not restyle it. |
| `END` | optional `file=...`, optional `stopping pose`, then a description | A **description** of the stopping pose is allowed on first-frame-only targets and is recommended. `file=` pins a last frame and is an error on profiles that do not support `last` (`AVPL-L117`). |
| `MID` | optional `file=...`, optional `at=...`, justification | Mid keyframes are for a turn, impact, reveal, or a state change the model misses (`AVPL-L111`). Error if the profile does not support `mid`. |
| `MOVER n` | subject \| action \| direction \| amount \| timing/easing \| end state | One action beat per mover (`AVPL-L101`). End with `end: <pose>` when a hold matters. Numbering starts at 1. |
| `STAGGER` | timing relationships among movers | Required when a crowd or several groups move (`AVPL-L108`). Recommended when two or more movers travel (`AVPL-L119`). |
| `CAMERA` | one move \| direction \| amount \| timing/easing \| lens | At most one camera move per clip (`AVPL-L102`). `static` / `locked` is a valid zero-move choice and must not also name a move (`AVPL-L123`). |
| `TRANSFORM` | subject \| from state \| to state \| type \| direction of spread \| duration | `type` should be a `transforms` vocab id. Large changes must be split (`AVPL-L107`). |
| `HOLD` | duration or "last Ns", then what stays frozen | Required, together with a stopping pose, on start-frame-only profiles (`AVPL-L105`). |
| `KEEP` | one or more constants, piped or on repeated lines | Always compiled as positive holds. Recommended on motion clips (`AVPL-L118`). |
| `AVOID` | `item` or `item => positive rewrite` | Repeatable. See §6. Separate from `KEEP`. |

### 4.3 Stills fields (`KIND: still`)

These describe one photograph. They are compiled for still targets and must
not be used to restyle an image-to-video motion prompt.

| Key | Role |
| --- | --- |
| `SUBJECT` | Who or what, the state or form, what holds it, the setting lead-in |
| `DETAILS` | Materials, counts, recognizable features |
| `SETTING` | Place and time |
| `COMPOSITION` | Shot size, angle, crop, qualitative lens feel |
| `LIGHT` | Source, direction, hardness, exposure |
| `COLOR` | Subject colors and background colors as separate fields |
| `KEEP` / `AVOID` | Counts, identity, and other constraints, with `=>` rewrites as required |

`FRAME`, `MOVER`, `STAGGER`, `HOLD`, and `TRANSFORM` are not used on stills.
`CAMERA` on a still, if present, is framing and lens only, not a move.

## 5. Data files

All configurable knowledge lives in TOML, read with the standard library
(`tomllib`). Each kind has a JSON Schema in `schemas/`.

| Directory | Schema | Purpose |
| --- | --- | --- |
| `profiles/` | `profile.schema.json` | Model capabilities, limits, AVOID strategy, frame support |
| `vocab/` | `vocab.schema.json` | Controlled terms (`id`, `definition`, `en`, optional `ja`/`zh`/`aliases`/`source`) |
| `lang/` | `lang.schema.json` | Phrase tables and term renderings for a language |
| project sheets | `project.schema.json` | Optional characters, sets, and canon rules |

Result shapes for the future API and CLI are also schema-backed:
`lint-result.schema.json`, `build-result.schema.json`,
`explain-result.schema.json`. Every result object includes `schema_version`.

### 5.1 Profile sketch

```toml
schema_version = 1
id = "openrouter-grok-imagine-video-1.5-lite"
kind = "video"

[frames]
supports = ["first"]          # first | last | mid | reference

[prompt]
negative = false
style_in_prompt = false       # false = motion-only for image-to-video

[avoid]
strategy = "positive_rewrite" # or negative_prompt, or unsupported

[limits.max_chars.en]
value = 800
status = "unverified"         # published | tested | unverified
note = "Working budget only. Not a published cap."
```

`status` on a limit decides lint severity when the compiled text is over
budget (`AVPL-L115`): `published` or `tested` → error; `unverified` → warning
only. Do not describe an unverified number as official.

### 5.2 Project sheet sketch

```toml
[[characters]]
id = "mira"
name = "Mira"
look = "..."
never = ["..."]

[[sets]]
id = "wharf"
constants = ["..."]

[canon]
rules = ["..."]
```

Public sheets in this repository stay generic. Private canon belongs in a
local, untracked `projects/` directory.

## 6. KEEP, AVOID, and compile strategy

`KEEP` and `AVOID` are separate fields and stay separate in the document.

The **profile** decides how `AVOID` is sent to the model:

| `avoid.strategy` | Typical `prompt.negative` | Compile behavior |
| --- | --- | --- |
| `negative_prompt` | `true` | Left-hand `AVOID` items may be sent as `negative_prompt`. A `=>` rewrite is still allowed and may also be echoed as a positive hold. |
| `positive_rewrite` | `false` | Every `AVOID` item MUST have a non-empty `=>` rewrite (`AVPL-L116`, `AVPL-L126`). Only the right-hand side is compiled into the prompt, as a positive hold. |
| `unsupported` | — | AVOID cannot be forwarded; lint should warn or error rather than invent a channel. |

First-phase targets:

- `grok-imagine-still` — `positive_rewrite`. Official stills guidance prefers
  saying what should be in the picture; a long avoid-list is easy to ignore.
  A dedicated negative-prompt parameter is unverified.
- `openrouter-grok-imagine-video-1.5-lite` — `positive_rewrite`. The published
  OpenRouter request schema has no `negative_prompt` field, and public
  prompt-guide language for Grok Imagine video says negative prompts are
  ignored.
- `suno` — `unsupported` (stub, unverified).

`KEEP` is always a positive hold, on every target.

## 7. Compression and the transform glossary

A later `build` step compresses a clip's fields into a short prose prompt.

- **Stills.** Follow the official stills order: subject, details, art
  direction, light, color, composition. Constraints from `KEEP` and rewritten
  `AVOID` items are appended as positive counts or objects.
- **Image-to-video.** Motion only. The still already carries look. The
  compiled text should say who moves, how fast, which one camera move, what
  stays still, and the positive holds. Do not re-describe wardrobe, palette,
  or film style (`AVPL-L103`).
- **Text-to-video** (no start still). The prompt may include setup, because
  there is nothing else to carry the look.
- **Vocabulary.** Term ids and their `en` / `ja` / `zh` renderings are the
  glossary. A compiler should prefer vocab wording over paraphrase when a
  field matches a term or alias.
- **Language tables.** `lang/ja.toml` and `lang/zh.toml` supply connective
  templates (`{placeholders}`) and term renderings. They are starter-level
  and flagged `needs_native_review`. Whether a shorter ja/zh prompt beats
  English is unverified; judge by the clip, not by character count alone.
- **Transforms.** The `transforms` vocab is the type glossary (`morph`,
  `dissolve`, `burst`, and so on). A large transform is not compressed into
  one long morph; it is split into before and after clips plus a cut or
  dissolve (`AVPL-L107`).

Character budgets (working, **unverified** unless a profile says otherwise):
800 characters English, 300 Japanese, 300 Chinese. Count is of the compiled
prompt, not of the AVPL source.

## 8. Lint rule catalog

IDs are stable. Severity is the default; a profile may raise or lower a rule
only when the spec is updated to say so. `examples/lint-fail/` holds one
deliberately bad document for each major rule, with `*.expected.json` goldens.

The first twelve rule groups implement shared motion discipline (one action
and one camera move, final-quality start frames, end frames as edits of the
start, motion-only prompts, clip length bands, split transformations,
staggered crowds, stopping poses on start-frame-only models, no fake reversed
loops, and no billed batch without operator approval). Those lessons are
paraphrased here as lint IDs; no private project canon is included.

| ID | Name | Default severity | When it fires |
| --- | --- | --- | --- |
| `AVPL-L101` | OneActionPerMover | error | A `MOVER` line contains more than one action beat. |
| `AVPL-L102` | OneCameraMove | error | A clip names more than one camera move. |
| `AVPL-L103` | MotionOnly | error | On a motion-only (image-to-video) target, motion fields re-describe style or the look of the still. |
| `AVPL-L104` | FramePOVRequired | error | Direction words are used and `FRAME` is missing or is not `camera POV` / `character POV`. |
| `AVPL-L105` | StoppingPoseRequired | error on start-frame-only profiles; warning otherwise | No `HOLD`, no `END` stopping-pose description, and no mover `end:` state. |
| `AVPL-L106` | StartEndCompatible | error | `START` and `END` disagree on people, props, wardrobe, or set; only pose or a small framing change should differ. |
| `AVPL-L107` | TransformNeedsSplit | error | A large `TRANSFORM` (identity or major state change) is asked to complete in one clip. |
| `AVPL-L108` | CrowdStagger | error | A crowd or several groups move without per-group direction and a `STAGGER` line. |
| `AVPL-L109` | ClipDuration | warning | Duration is outside the working convention: 3–5 s for action, 5–10 s for atmosphere or a slow camera. The convention is unverified. |
| `AVPL-L110` | NoFakeReverseLoop | error | One-direction motion is reversed in order to fake a loop. Ping-pong only a motion that already oscillates. |
| `AVPL-L111` | MidKeyframeJustification | warning | A `MID` key is present without a turn, impact, reveal, or missed state change as justification. Also `AVPL-L117` if the profile has no mid frames. |
| `AVPL-L112` | StartFrameFinalQuality | info | Advisory: the start still should already be approved (style, light, characters, recurring objects). |
| `AVPL-L113` | EndFrameFromStart | warning | When an end still is used, it should be an edit of the start (same lens, light, palette, outfit, background). |
| `AVPL-L114` | LensSourceRequired | error | A numeric focal length or measured camera distance has no `source=` attribute. Qualitative `*-feel` terms are exempt. |
| `AVPL-L115` | CharBudget | error if the limit is `published` or `tested`; warning if `unverified` | Compiled prompt is longer than `limits.max_chars` for the output language. |
| `AVPL-L116` | AvoidPositiveRewrite | error | `avoid.strategy` is `positive_rewrite` and an `AVOID` item has no `=>` rewrite. |
| `AVPL-L117` | UnsupportedFrame | error | `END file=` / `MID file=` (or a reference frame) is used on a profile that does not list that frame kind in `frames.supports`. |
| `AVPL-L118` | KeepRecommended | warning | A motion clip has no `KEEP` line. |
| `AVPL-L119` | MultipleMoversNeedStagger | warning | Two or more movers travel and there is no `STAGGER` line (crowds escalate to `AVPL-L108`). |
| `AVPL-L120` | UnknownVocabTerm | warning | A token is not a vocab `id` or alias. |
| `AVPL-L121` | MoverEndState | warning | A mover line has no `end:` state. |
| `AVPL-L122` | ConflictingDirections | error | The clip states contradictory directions for the same subject or camera. |
| `AVPL-L123` | StaticCameraConflict | error | `CAMERA` is `static` / `locked` and also names a move. |
| `AVPL-L124` | DurationExceedsProfile | error | `DURATION` is outside the profile's official (`published` or `tested`) min/max. |
| `AVPL-L125` | KindTargetMismatch | error | `KIND` does not match the target profile's `kind`, or stills-only / video-only fields are used on the wrong kind. |
| `AVPL-L126` | AvoidEmptyRewrite | error | `=>` is present but the right-hand side is empty. |
| `AVPL-L127` | RequiredField | error | A required header or kind-specific field is missing (`KIND`, `TARGET`, and for video a `START` still or an equivalent subject setup). |
| `AVPL-L128` | UnknownKey | warning | A statement key is not in this catalog. (May become an error in a later, versioned release.) |
| `AVPL-L129` | BilledBatchPolicy | info | Operational rule, not inferred from a document: no billed batch or paid generation without the operator's explicit approval. Tools must not treat a lint pass as permission to spend. |

Parse, usage, data, and internal failures use the `AVPL-P`, `AVPL-U`,
`AVPL-D`, and `AVPL-I` series in `docs/error-codes.json`. They are not lint
findings.

## 9. Intended library and CLI (not implemented in Phase 0)

Python 3.12, standard library only. Public API in `avpl.api`:

- `load_project(path) -> Project`
- `parse(text_or_path, *, project=None) -> Document`
- `lint(document, *, target, project=None) -> LintResult`
- `build(document, *, target, language="en", project=None) -> BuildResult`
- `explain(document, *, target, project=None) -> ExplainResult`

Results are JSON-serializable, include `schema_version`, and use the schemas
in `schemas/*-result.schema.json`.

The `avpl` CLI is a non-interactive wrapper over that API:

```
avpl lint | build | explain | validate-data | list-profiles | list-vocab
```

JSON is the default when stdout is not a TTY. Exit codes: `0` ok, `1` lint
errors (warnings alone still exit `0`), `2` usage, `3` data or schema error,
`4` internal.

API keys, when a later phase actually calls a model, are read only from the
environment and are never written.

## 10. Versioning

- `schema_version = 1` on all Phase 0 data files and result objects.
- Language changes that would break existing documents need a new
  `schema_version` and a migration note in this spec.
- Lint IDs are never reused for a different meaning.
