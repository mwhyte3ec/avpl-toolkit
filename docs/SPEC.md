# AVPL specification (Phase 0 draft)

Status: **draft** (Phase 0 revision: TIME/CUE/TEXT, clip lists, CUT, heuristic
rules, cost/asset rules, performance vocab). This document defines the
language, the data files, and the lint catalog. A parser, linter, and
renderer are not part of Phase 0. Schema validation of the data files is.
The library and CLI specified here are strictly **offline**: they never bill,
never call a model, and never touch the network.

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
- Stay offline. Cost figures are estimates from profile pricing only.

## 2. Document model

An AVPL document is UTF-8 text, one statement per line.

```
KEY: field | field
```

Blank lines are ignored. A `#` starts a comment to the end of the line, either
as a whole-line comment or after a statement.

A file may be a single clip or a whole film. If no `CLIP`, `SCENE`, or film
header (`USE`, `STYLE`, `SET`, `CHARACTERS`, `RULES`) is present, the file is
an **implicit single clip** (all current one-clip examples stay valid). A film
file has an optional header block, optional `SCENE` groups, and numbered
`CLIP 1`, `CLIP 2`, ... blocks. Joins between clips use an explicit `CUT`
line, not a comment.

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
              | ident, ws, integer ;               (* MOVER 1, CLIP 2, SCENE 1 *)
ident         = letter, { letter | digit | "_" } ;
integer       = digit, { digit } ;

value         = field, { "|", field } ;
field         = { field-char } ;
field-char    = char - "|" - newline ;

(* Inside a field, attributes use token "=" token, for example: *)
(*   file=mira-wharf-start.jpg                                  *)
(*   source=camera-rig.json                                     *)
(*   at=3.5s                                                    *)
(*   project=harbor-short   bar=8   beat=1                      *)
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
- Any numeric camera **distance** (`10 m`, `25 ft`) or **lens** number
  (`38mm`, `50mm`) MUST carry a `source=` attribute on the same field or
  statement (`AVPL-L114`). Qualitative forms such as `50mm-feel` or "a small
  push-in" do not need `source=`.
- `CUT: hard | dissolve | match | flash` is an assembly note, not a camera
  move, and is not compiled into the model prompt.

## 4. Field catalog

Fields below are grouped by use. Unknown keys are linted (`AVPL-L128`).

### 4.1 Document and clip headers

| Key | Fields | Notes |
| --- | --- | --- |
| `KIND` | `still` \| `video` \| `audio` | Required. Must match the target profile's `kind` (`AVPL-L125`). May live in the film header. |
| `TARGET` | profile `id` | Required for lint/build. Must name a loaded profile. A clip may override the header target. |
| `PROJECT` | project `id` | Optional. Loads that spec sheet. Prefer `USE: project=id` in a film header; both forms are equivalent. |
| `USE` | `project=id` and optional further selectors | Film-header form of project load. Example: `USE: project=harbor-short`. |
| `STYLE` | free text or a project style id | Header or clip look notes. On image-to-video, this is reference only and is not compiled into the motion prompt (`AVPL-L103`). |
| `SET` | set id or `@set-id` | Default set pulled from the project sheet. A clip may override it. |
| `CHARACTERS` | `@ids`, or `none` | Who may appear. A clip may override the header list (`none` means no people). |
| `RULES` | free text or a list | Document- or clip-level rules that add to the project sheet's `[canon].rules`. |
| `DURATION` | seconds (`5s`, `8 s`, `5`) | Clip length. Checked against official profile max and the working action/atmosphere convention. Also the basis of `EST_COST`. |
| `SCENE` | optional number and/or title | Groups following clips until the next `SCENE`. A grouping label only; it does not change the compile target. |
| `CLIP` | integer ≥ 1 | Starts a new clip. Later statements apply to that clip until the next `CLIP`, `SCENE`, or `---`. |
| `LAYERED` | `true` / `yes` / `false` | Per-clip flag. On a first+last-frame target, a large camera move is allowed without a `MID` key if `LAYERED: true` (a layered camera pass). See `AVPL-L130`. |
| `NOTES` | free text | Human/agent notes. Not compiled into the model prompt. |

### 4.2 Shared motion fields (video)

| Key | Fields (in order when piped) | Notes |
| --- | --- | --- |
| `FRAME` | `camera POV` or `character POV` | Required when direction words are used (`screen-left`, `screen-right`, `toward`, and similar). One choice for the whole clip. |
| `START` | optional `file=...`, then a description of the first still | For image-to-video, `file=` names the first-frame still. The description should identify what is already in that still, not restyle it. |
| `END` | optional `file=...`, optional `stopping pose`, then a description | A **description** of the stopping pose is allowed on first-frame-only targets and is recommended. `file=` pins a last frame and is an error on profiles that do not support `last` (`AVPL-L117`). |
| `MID` | optional `file=...`, optional `at=...`, justification | Mid keyframes are for a turn, impact, reveal, or a state change the model misses (`AVPL-L111`). Also used with `LAYERED` to cover a large first-to-last camera move (`AVPL-L130`). Error if the profile does not support `mid` (`AVPL-L117`). |
| `MOVER n` | subject \| action \| direction \| amount \| timing/easing \| end state | One action beat per mover (`AVPL-L101`). End with `end: <pose>` when a hold matters. Numbering starts at 1. |
| `STAGGER` | timing relationships among movers | Required when a crowd or several groups move (`AVPL-L108`). Recommended when two or more movers travel (`AVPL-L119`). |
| `CAMERA` | one move \| direction \| amount \| timing/easing \| lens | At most one camera move per clip (`AVPL-L102`). `static` / `locked` is a valid zero-move choice and must not also name a move (`AVPL-L123`). |
| `TRANSFORM` | subject \| from state \| to state \| type \| direction of spread \| duration | `type` should be a `transforms` vocab id. Large changes must be split into CLIP 1 / CLIP 2 with an explicit CUT (`AVPL-L107`). |
| `HOLD` | duration or "last Ns", then what stays frozen | Required, together with a stopping pose, on start-frame-only profiles (`AVPL-L105`). |
| `KEEP` | one or more constants, piped or on repeated lines | Always compiled as positive holds. Recommended on motion clips (`AVPL-L118`). Header and clip `KEEP` accumulate; see §4.6. |
| `AVOID` | `item` or `item => positive rewrite` | Repeatable. See §6. Separate from `KEEP`. Header and clip `AVOID` accumulate; see §4.6. |
| `TIME` | span in the final cut, `0:42.0-0:47.0` (optional hours: `1:02:03.0-1:02:08.0`) | Optional. Timeline placement of this clip in the assembled film, not the model duration. |
| `CUE` | free text, plus optional `bar=` / `beat=` / `lyric=` | Optional. The lyric line or music beat the clip lands on. |
| `TEXT` | `text \| position \| timing` | Optional on-screen text card, for example `TEXT: HARBOR SHORT \| lower-third \| 0.0-2.0s`. |
| `CUT` | `hard` \| `dissolve` \| `match` \| `flash` | Assembly join after this clip, before the next `CLIP`. Vocab ids: `hard-cut`, `dissolve-cut`, `match-cut`, `flash-cut`. Not compiled into the model prompt. Use this instead of a comment for transform splits (`AVPL-L107`). |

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

`FRAME`, `MOVER`, `STAGGER`, `HOLD`, `TRANSFORM`, `TIME`, `CUE`, and `CUT` are not used on stills.
`CAMERA` on a still, if present, is framing and lens only, not a move.
`TEXT` may appear on a still if the picture itself contains a card; prefer leaving text out of the image unless the card is planned.

### 4.4 Film files (header + clip list)

A whole film may live in one file:

```
KIND: video
TARGET: openrouter-grok-imagine-video-1.5-lite
USE: project=harbor-short
STYLE: ...
SET: wharf
CHARACTERS: @mira
RULES: no readable text except a TEXT card
KEEP: <film-wide holds only>
AVOID: extra people => only the people already in the start frame

SCENE: 1 | Night arrival
CLIP: 1
TIME: 0:00.0-0:05.0
CUE: instrumental intro | bar=1 beat=1
TEXT: HARBOR SHORT | lower-third | 0.0-2.0s
...
CUT: dissolve

CLIP: 2
...
```

`examples/09-multi-clip-film.avpl` is the generic sample. `examples/03-transformation-before-after.avpl` shows a two-clip transform with `CUT: flash`.

### 4.5 Scoping and overrides

- **Clip fields override header fields** for that clip: `TARGET`, `FRAME`, `DURATION`, `STYLE`, `SET`, `CHARACTERS`, `RULES`, `START`, `CAMERA`, and any other restated key.
- **`KEEP` accumulates.** Header `KEEP` items apply to every subsequent clip, and clip `KEEP` adds more. A clip cannot drop a header `KEEP` in this version. Put only film-wide constants in the header (for example "no printed logos"); put character- or set-specific holds on the clip.
- **`AVOID` accumulates** the same way. Header rewrites apply to every clip; clip `AVOID` lines add more.
- **`RULES` accumulate** with the project sheet's `[canon].rules`. A clip `RULES` line adds clip-specific rules.
- **`SCENE`** only groups clips for the reader and for assembly notes. It does not reset `KEEP` / `AVOID`.
- **`CUT`** belongs to the join after the clip it follows. A converter may emit assembly notes from `CUT` plus each clip's `TIME`.
- A file with no `CLIP` / `SCENE` / film header is implicit `CLIP 1`.

## 5. Data files

All configurable knowledge lives in TOML, read with the standard library
(`tomllib`). Each kind has a JSON Schema in `schemas/`.

| Directory | Schema | Purpose |
| --- | --- | --- |
| `profiles/` | `profile.schema.json` | Model capabilities, limits, AVOID strategy, frame support |
| `data/prompt-limits.toml` | `prompt-limits.schema.json` | Model-family prompt character caps (`max_chars`, optional effective/recommended/range-low, `warn_ratio`) |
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
max_chars = 4096              # hard cap; Unicode code points per clip
warn_ratio = 0.6              # AVPL-L136 at ceil(warn_ratio * cap)
limit_ref = "grok-imagine-video"  # data/prompt-limits.toml family id

[avoid]
strategy = "positive_rewrite" # or negative_prompt, or unsupported

[limits.max_chars.en]
value = 800
status = "unverified"         # published | tested | unverified
note = "Working budget only. Not a published cap."

[pricing]
currency = "USD"
source = "OpenRouter pricing listing and observed jobs"
checked = "2026-11-19"        # ISO date the rates were checked
# status on a resolution or fee: verified | unverified | observed
# EST_COST per clip = (seconds x per-second rate) + first-frame fee
# if the clip uses a start still. Resolution must be a verified tier
# (for lite, 720p); otherwise the estimate is marked unverified.
# Do not invent rates for missing tiers.

[pricing.first_frame]
amount = 0.01
status = "verified"

[pricing.resolutions.720p]
amount = 0.03
unit = "second"
status = "verified"
checked = "2026-11-19"

[lint.large_camera_move]
push_meters = 3
arc_degrees = 30
lens_change_mm = 15
status = "unverified"
note = "Working thresholds for AVPL-L130. Not a vendor cap."
```

`[prompt].max_chars` is the model-family hard cap, taken from
`data/prompt-limits.toml` via `limit_ref`. All chart caps currently have
`verified = false` (source: "the owner's prompt-limit chart, 2026-11-20,
unverified"). For a published range, `max_chars` is the **top** of the
range; `effective_chars`, `recommended_chars`, and `range_low_chars` are
informational. A later lint step warns at `ceil(warn_ratio * max_chars)`
(`AVPL-L136`, default ratio 0.6) and errors when the compiled length is
greater than `max_chars` (`AVPL-L137`, no override; the model would
truncate). Config `[prompt].max_chars` and `--prompt-max-chars` may only
**lower** that cap. Config `[prompt].warn_ratio` and `--warn-ratio` may
change the warning fraction (0 through 1). Count is Unicode code points
of the final compiled prompt per clip; ja/zh use the same numeric cap.

`[limits.max_chars.<lang>]` values (800 English / 300 Japanese / 300
Chinese) remain unverified **working budgets**, not the hard stop.
`AVPL-L115` still describes those language budgets, but it **does not
fire** when the target profile sets `[prompt].max_chars`; L136 and L137
apply instead. Do not describe an unverified chart number as official.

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

[[assets]]
id = "mira-wharf-start"
file = "mira-wharf-start.jpg"
status = "approved"           # approved | draft | rejected | unreviewed

[canon]
rules = ["..."]

[[approvals]]
id = "cap-demo-2026-11-19"
kind = "cost_cap"             # recorded override for a --cap stop
cap = 0.05
recorded = "2026-11-19"
```

Public sheets in this repository stay generic. Private canon belongs in a
local, untracked `projects/` directory. `AVPL-L131` warns when a loaded
project sheet is present and a `START file=` is missing from `[[assets]]` or
is not `status = "approved"`. If no project is loaded, `AVPL-L131` is skipped.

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
- `grok-imagine-video-1.5` and `kling-v3.0-pro-reference` — reference / lint
  profiles only, not Phase 0 compile targets. Kling supports first+last frames
  and `negative_prompt` passthrough. Its price is an observed 5 s first+last
  data point only (about 0.56 USD, 2026-11-19), not a published rate.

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
  one long morph; it is split into `CLIP 1` (before) and `CLIP 2` (after)
  with an explicit `CUT` line (`AVPL-L107`).

Prompt length is counted on the compiled prompt per clip (Unicode code
points; Python 3 `len(text)`), not on the AVPL source. The same numeric
cap applies to ja/zh: one CJK character is one code point, even though
it may carry more meaning than one English letter. Model-family hard
caps live in `data/prompt-limits.toml` and `[prompt].max_chars` (Grok
Imagine stills 8000, Grok Imagine video 4096, Kling video 5000, all
`verified = false`). Warn at 60% of that cap (`AVPL-L136`); hard-stop
only when the count is greater than the cap (`AVPL-L137`). The older
800 / 300 / 300 per-language figures are working budgets only and do
not hard-stop a profile that has `[prompt].max_chars`. A 2026-11-20
built-in Grok Imagine video field test followed 568–666 English
characters with no sign of truncation; that was not a limit test, and
those lengths sit well under the 2458-character warning threshold.

## 8. Lint rule catalog

IDs are stable. Severity is the default; a profile may raise or lower a rule
only when the spec is updated to say so. `examples/lint-fail/` holds one
deliberately bad document for each major rule, with `*.expected.json` goldens.

Rules marked **heuristic** use keyword or field-level checks. Their lint
diagnostics include `"confidence": "heuristic"` and default to **warning**,
not error. Promote a heuristic rule to error only after it is proven on real
documents. Existing IDs stay stable; new rules are appended after `AVPL-L129`.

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
| `AVPL-L103` | MotionOnly | warning (heuristic) | Keyword/field-level check: motion fields appear to re-describe style or the look of the still. `confidence: heuristic`. Promote to error once proven. |
| `AVPL-L104` | FramePOVRequired | error | Direction words are used and `FRAME` is missing or is not `camera POV` / `character POV`. |
| `AVPL-L105` | StoppingPoseRequired | error on start-frame-only profiles; warning otherwise | No `HOLD`, no `END` stopping-pose description, and no mover `end:` state. |
| `AVPL-L106` | StartEndCompatible | warning (heuristic) | Keyword/field-level check: `START` and `END` appear to disagree on people, props, wardrobe, or set. `confidence: heuristic`. Promote to error once proven. |
| `AVPL-L107` | TransformNeedsSplit | error | A large `TRANSFORM` (identity or major state change) is asked to complete in one clip. Split into `CLIP 1` / `CLIP 2` with an explicit `CUT: hard\|dissolve\|match\|flash` line, not a comment. |
| `AVPL-L108` | CrowdStagger | error | A crowd or several groups move without per-group direction and a `STAGGER` line. |
| `AVPL-L109` | ClipDuration | warning | Duration is outside the working convention: 3–5 s for action, 5–10 s for atmosphere or a slow camera. The convention is unverified. |
| `AVPL-L110` | NoFakeReverseLoop | error | One-direction motion is reversed in order to fake a loop. Ping-pong only a motion that already oscillates. |
| `AVPL-L111` | MidKeyframeJustification | warning | A `MID` key is present without a turn, impact, reveal, or missed state change as justification. Also `AVPL-L117` if the profile has no mid frames. |
| `AVPL-L112` | StartFrameFinalQuality | info | Advisory: the start still should already be approved (style, light, characters, recurring objects). |
| `AVPL-L113` | EndFrameFromStart | warning | When an end still is used, it should be an edit of the start (same lens, light, palette, outfit, background). |
| `AVPL-L114` | NumericCameraSourceRequired | error | Any numeric camera distance (m, ft, or similar) or lens number (mm) has no `source=` attribute. Qualitative `*-feel` terms and non-numeric amounts such as "a small push-in" are exempt. |
| `AVPL-L115` | CharBudget | error if the limit is `published` or `tested`; warning if `unverified` | Compiled prompt is longer than the per-language `limits.max_chars` working budget. Does not fire when the target profile sets `[prompt].max_chars`; those caps use `AVPL-L136` and `AVPL-L137`. |
| `AVPL-L116` | AvoidPositiveRewrite | error | `avoid.strategy` is `positive_rewrite` and an `AVOID` item has no `=>` rewrite. |
| `AVPL-L117` | UnsupportedFrame | error | `END file=` / `MID file=` (or a reference frame) is used on a profile that does not list that frame kind in `frames.supports`. |
| `AVPL-L118` | KeepRecommended | warning | A motion clip has no `KEEP` line. |
| `AVPL-L119` | MultipleMoversNeedStagger | warning | Two or more movers travel and there is no `STAGGER` line (crowds escalate to `AVPL-L108`). |
| `AVPL-L120` | UnknownVocabTerm | warning | A token is not a vocab `id` or alias. |
| `AVPL-L121` | MoverEndState | warning | A mover line has no `end:` state. |
| `AVPL-L122` | ConflictingDirections | warning (heuristic) | Keyword/field-level check: the clip appears to state contradictory directions for the same subject or camera. `confidence: heuristic`. Promote to error once proven. |
| `AVPL-L123` | StaticCameraConflict | error | `CAMERA` is `static` / `locked` and also names a move. |
| `AVPL-L124` | DurationExceedsProfile | error | `DURATION` is outside the profile's official (`published` or `tested`) min/max. |
| `AVPL-L125` | KindTargetMismatch | error | `KIND` does not match the target profile's `kind`, or stills-only / video-only fields are used on the wrong kind. |
| `AVPL-L126` | AvoidEmptyRewrite | error | `=>` is present but the right-hand side is empty. |
| `AVPL-L127` | RequiredField | error | A required header or kind-specific field is missing (`KIND`, `TARGET`, and for video a `START` still or an equivalent subject setup). |
| `AVPL-L128` | UnknownKey | warning | A statement key is not in this catalog. (May become an error in a later, versioned release.) |
| `AVPL-L129` | BilledBatchPolicy | info | Operational rule, not inferred from a document: no billed batch or paid generation without the operator's explicit approval. The AVPL library and CLI themselves never bill. A lint pass is not permission to spend. |
| `AVPL-L130` | LargeCameraMoveNeedsMid | warning | On a first+last-frame target, a large camera move (push, arc, or lens change at or above the profile's `lint.large_camera_move` thresholds, or qualitative language such as large, long push, or wide arc) is used with no `MID` key and no `LAYERED` flag. Thresholds default to 3 m / 30 degrees / 15 mm and are **unverified** and profile-tunable. |
| `AVPL-L131` | StartAssetUnapproved | warning | A project sheet is loaded and a `START file=` is missing from `[[assets]]` or has `status` other than `approved`. Skipped when no project is loaded. |
| `AVPL-L132` | CostCapExceeded | error in `cost_cap_mode=stop` (project default); warning in `warn` mode, or when a stop is explicitly overridden | A user-supplied `--cap` is set, a usable profile `[pricing]` rate is available, and the estimated total exceeds the cap. Per clip, `EST_COST` = (seconds × per-second rate) + first-frame fee when a start still is used; then sum the clips. The rate must come from a verified resolution tier (lite: 720p at 0.03 USD/s + 0.01 first-frame, checked 2026-11-19). If the clip's resolution has no verified rate, the estimate is marked unverified. In stop mode the finding is an error (exit 1) with `override_available: true`. Continuing is allowed only with `--allow-over-cap` (`allow_over_cap=True`) or a recorded approval (`--approval-ref` or `[[approvals]]` on the project sheet), which downgrades L132 to a logged warning (`overridden: true`, approval source recorded). In warn mode it is a warning only. An override is not permission to spend. The toolkit never bills. Does not fire when no cap is supplied or when no usable pricing is available. |
| `AVPL-L136` | PromptCharWarn | warning | Compiled prompt length (Unicode code points, per clip) is at or above `ceil(warn_ratio × max_chars)` (default `warn_ratio` 0.6) and at or below the effective cap. Reports `char_count`, cap, percent, and `effective_chars` when that informational figure is also exceeded. ja/zh use the same numeric cap. Does not fire when length is greater than the cap (`AVPL-L137` applies instead), or when the profile has no `[prompt].max_chars`. Config / `--warn-ratio` may change the ratio; config / `--prompt-max-chars` may only lower the cap. |
| `AVPL-L137` | PromptCharExceeded | error (exit 1); no override | Compiled prompt length is greater than the effective `max_chars` cap. The model would truncate. Unlike `AVPL-L132`, there is no `--allow-over-cap` or approval path. Config and flags may lower the cap but must not raise it. Does not fire when the profile has no `[prompt].max_chars`. Reports `char_count`, cap, percent, and `effective_chars` when that informational figure is also exceeded. |



Parse, usage, data, and internal failures use the `AVPL-P`, `AVPL-U`,
`AVPL-D`, and `AVPL-I` series in `docs/error-codes.json`. They are not lint
findings.

## 9. Intended library and CLI (not implemented in Phase 0)

Python 3.12, standard library only. Public API in `avpl.api`:

- `load_project(path) -> Project`
- `parse(text_or_path, *, project=None) -> Document`
- `lint(document, *, target, project=None, cap=None, cost_cap_mode="stop", allow_over_cap=False, approval_ref=None) -> LintResult`
- `build(document, *, target, language="en", project=None) -> BuildResult`
- `explain(document, *, target, project=None) -> ExplainResult`

Results are JSON-serializable, include `schema_version`, and use the schemas
in `schemas/*-result.schema.json`. `lint` and `build` may include a
`cost_estimate` object derived from the profile's `[pricing]` and each clip's
`DURATION` (and start still, if any). That figure may also be surfaced as
`EST_COST` in explain output.

Per clip, `EST_COST` = (duration_seconds × per-second rate) + first-frame
fee when the clip uses a start still (`START file=` or an equivalent first
frame). Sum the clips for a film file. The per-second rate must match a
**verified** resolution tier (for `openrouter-grok-imagine-video-1.5-lite`,
that is 720p at 0.03 USD/s, plus a 0.01 USD first-frame fee, checked
2026-11-19 from the OpenRouter pricing listing and observed jobs). If the
clip's resolution is omitted, use the profile's verified native tier when
one exists (720p on lite). If the resolution has no verified rate (lite
480p and 1080p have none; do not invent numbers), the estimate is marked
`unverified`. An `observed` data point (for example a single 5 s first+last
Kling clip at about 0.56 USD) may be reported as `observed` and must not be
converted into a claimed per-second rate. All of these figures are estimates
only; the toolkit never bills.

The `avpl` CLI is a non-interactive wrapper over that API:

```
avpl lint | build | explain | validate-data | list-profiles | list-vocab
avpl lint PATH [--target ID] [--project PATH] [--language LANG] [--cap AMOUNT]
            [--cost-cap-mode stop|warn] [--allow-over-cap]
            [--approval-ref ID]
```

`--cap` is a lint input, not a document field. `cost_cap_mode` comes from
config (`examples/avpl.config.example.toml`; this project's default is
`stop`), and may be overridden by `--cost-cap-mode stop|warn` or the
`cost_cap_mode=` library argument.

`lint(..., cap=None, cost_cap_mode="stop", allow_over_cap=False, approval_ref=None)`.

In stop mode, an over-cap estimate is `AVPL-L132` at severity error, exit 1,
with `override_available: true`. Continuing past the stop requires an explicit
`--allow-over-cap` (`allow_over_cap=True`) or a recorded approval
(`--approval-ref` matching a project-sheet `[[approvals]]` id of `kind =
"cost_cap"`, or a free-form `--approval-ref` string recorded as the source).
That downgrades L132 to a warning, sets `overridden: true`, and records the
approval on the lint result so it appears in the log. In warn mode, over-cap
is a warning only (`ok` stays true, exit 0). The toolkit still never bills
or goes online. An override is not permission to spend.

JSON is the default when stdout is not a TTY. Exit codes: `0` ok, `1` lint
errors (warnings alone still exit `0`), `2` usage, `3` data or schema error,
`4` internal.

**Offline rule (hard).** The library and the CLI are strictly offline. They
never bill, never call a model, and never touch the network. They do not read
API keys, and they do not write `.env` files. Cost is computed from local
profile data only. A later, separate tool might submit a compiled prompt; that
tool is outside this specification, and it must not treat a lint pass or an
under-cap estimate as permission to spend (`AVPL-L129`).

## 10. Versioning

- `schema_version = 1` on all Phase 0 data files and result objects.
- Language changes that would break existing documents need a new
  `schema_version` and a migration note in this spec.
- Lint IDs are never reused for a different meaning.
- The Python package version (`0.1.0.dev0` in `pyproject.toml` and
  `avpl/__init__.py`) is independent of `schema_version`. Release
  process and the MVP tag gate are in `docs/MVP.md` and
  `CONTRIBUTING.md`. History is in `CHANGELOG.md`.
