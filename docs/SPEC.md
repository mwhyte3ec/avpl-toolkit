# AVPL specification (Phase 1 MVP draft)

Status: **draft**, implemented by package `0.1.0.dev1` (later dev builds add the keys noted in §4) (Phase 1 MVP: parser,
linter, compiler for three targets, `explain`, and a JSON CLI). Phase 0 added
TIME/CUE/TEXT, clip lists, CUT, heuristic rules, cost/asset rules, and
performance vocab. Phase 1 adds the 2026-11-20 field-test rules
(`AVPL-L133`–`AVPL-L135`, `AVPL-L138`, `AVPL-L139`), the `[compile]` profile
table, `OFFSCREEN`, `RESOLUTION`, `contact:` on movers, `=>` on `KEEP` and
`HOLD` items, and character `label` / `handedness`. This document defines
the language, the data files, and the lint catalog.
The library and CLI specified here are strictly **offline**: they never bill,
never call a model, and never touch the network.

Package and command name: `avpl`. Repository name: `avpl-toolkit`.

## 1. Goals

- Give still and motion prompts a stable, line-oriented form that a library
  can parse, lint, and compile to a model-specific prompt.
- Keep model knowledge, vocabulary, and language renderings in data files so
  a new profile or term needs no code change.
- Compile first to Grok Imagine stills, built-in Grok Imagine video
  (`grok-imagine-video-builtin`), and OpenRouter
  `x-ai/grok-imagine-video-1.5-lite` (start-frame / first-frame only). Other
  profiles are data-only: `lint` checks them, `build` refuses them
  (`AVPL-U005`). Suno is a stub profile only.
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
  rewrite. It may appear at most once per `AVOID` line. Since Phase 1 a
  `KEEP` or `HOLD` **item** (one `|` field) may also carry one `=>`: the
  left side records intent ("the sun stays hidden"), and only the right side
  is compiled ("an even overcast sky with no bright patch"). This is the
  hidden-thing rewrite for `AVPL-L138`. A second `=>` in the same line
  (AVOID) or field (KEEP/HOLD) is `AVPL-P001`.
- On a `MOVER` line, a field `contact: 0.6s` (or an `at=0.6s` attribute)
  gives the contact time of an impact (`AVPL-L139`). A field `end: <pose>`
  gives the mover's end state.
- `---` is an optional divider. In a film file it closes the current clip;
  any statement after it (or after a `SCENE` line) and before the next
  `CLIP` is a parse error (`AVPL-P001`). In a single-clip file it is a no-op.
- Parse errors carry a 1-based line and column: `AVPL-P001` (missing `:`,
  more than one `=>`, a bad `DURATION` or `CLIP` number, a statement
  outside a clip in a film), `AVPL-P002` (malformed key, `MOVER` without a
  number), `AVPL-P003` (empty attribute value such as `file=`), `AVPL-P004`
  (no statements). A UTF-8 BOM and CRLF line endings are accepted.
- `@ident` is a reference to a character or set id on a loaded project sheet.
  `@ident.look` refers to that entry's `look` (or a named keep).
- Any numeric camera **distance** (`10 m`, `25 ft`) or **lens** number
  (`38mm`, `50mm`) MUST carry a `source=` attribute on the same field or
  statement (`AVPL-L114`). Qualitative forms such as `50mm-feel` or "a small
  push-in" do not need `source=`.
- `CUT: hard | dissolve | match | flash` is an assembly note, not a camera
  move, and is not compiled into the model prompt.
- `ENTER` and `EXIT` (since 0.1.0.dev2) take the subject first, then
  `from=` (ENTER) or `to=` (EXIT), `via=`, `at=`, free effect detail, and
  `end: <end state>`, in any order after the subject. Sides and methods may
  also be written as plain fields (`ENTER: @guard | enter stage-right from
  off screen`). See §4.6.

## 4. Field catalog

Fields below are grouped by use. Unknown keys are linted (`AVPL-L128`).

### 4.1 Document and clip headers

| Key | Fields | Notes |
| --- | --- | --- |
| `KIND` | `still` \| `video` \| `audio` | Required. Must match the target profile's `kind` (`AVPL-L125`). May live in the film header. |
| `TARGET` | profile `id` | Required for lint/build. Must name a loaded profile. A clip may override the header target. |
| `PROJECT` | project `id` | Optional. Loads that spec sheet. The id must match the project-sheet id pattern (`harbor-short`); a path or `..` is `AVPL-U001` and is not looked up. Prefer `USE: project=id` in a film header; both forms are equivalent. |
| `USE` | `project=id` and optional further selectors | Film-header form of project load. Example: `USE: project=harbor-short`. |
| `STYLE` | free text or a project style id | Header or clip look notes. On image-to-video, this is reference only and is not compiled into the motion prompt (`AVPL-L103`). |
| `SET` | set id or `@set-id` | Default set pulled from the project sheet. A clip may override it. |
| `CHARACTERS` | `@ids`, or `none` | Who may appear. A clip may override the header list (`none` means no people). With MCRF on, this list (in order) is the roster lock. |
| `FIDELITY` | `mcrf` \| `mcrf-full` \| `off`, optional `count: N` | Optional (0.1.0.dev2), opt-in. Multi-character reference fidelity (MCRF); see §4.7. Stills and video. |
| `RULES` | free text or a list | Document- or clip-level rules that add to the project sheet's `[canon].rules`. |
| `DURATION` | seconds (`5s`, `8 s`, `5`) | Clip length. Checked against official profile max and the working action/atmosphere convention. Also the basis of `EST_COST`. |
| `SCENE` | optional number and/or title | Groups following clips until the next `SCENE`. A grouping label only; it does not change the compile target. A `MOTION_SPECIFICITY` line immediately after `SCENE` and before the next `CLIP` applies to those clips. |
| `CLIP` | integer ≥ 1 | Starts a new clip. Later statements apply to that clip until the next `CLIP`, `SCENE`, or `---`. |
| `LAYERED` | `true` / `yes` / `false` | Per-clip flag. On a first+last-frame target, a large camera move is allowed without a `MID` key if `LAYERED: true` (a layered camera pass). See `AVPL-L130`. |
| `NOTES` | free text | Human/agent notes. Not compiled into the model prompt. |
| `MOTION_SPECIFICITY` | `loose` \| `guided` \| `choreographed` | Optional (0.1.0.dev7). How detailed compiled motion text is. `loose`: subject, action, mood keywords, and camera only. `guided`: also one start beat and one end beat. `choreographed`: full step-by-step motion, including timing spans. Overrides the project, config, and profile default for this clip. In a film, a line after `SCENE` and before `CLIP` applies to the following clips until the next `SCENE` or a clip-level line. Invalid values are `AVPL-L155`. Authored motion prose that exceeds the level is `AVPL-L154`. Stills omit this field. |
| `RESOLUTION` | `480p` \| `720p` \| `1080p` | Optional (Phase 1). Selects the pricing tier for the cost estimate. When omitted, the profile's verified native tier is used. Not compiled. |

### 4.2 Shared motion fields (video)

| Key | Fields (in order when piped) | Notes |
| --- | --- | --- |
| `FRAME` | `camera POV` or `character POV` | Required when direction words are used (`screen-left`, `screen-right`, `toward`, and similar). One choice for the whole clip. |
| `START` | optional `file=...`, then a description of the first still | For image-to-video, `file=` names the first-frame still. The description should identify what is already in that still, not restyle it. |
| `END` | optional `file=...`, optional `stopping pose`, then a description | A **description** of the stopping pose is allowed on first-frame-only targets and is recommended. `file=` pins a last frame and is an error on profiles that do not support `last` (`AVPL-L117`). |
| `MID` | optional `file=...`, optional `at=...`, justification | Mid keyframes are for a turn, impact, reveal, or a state change the model misses (`AVPL-L111`). Also used with `LAYERED` to cover a large first-to-last camera move (`AVPL-L130`). Error if the profile does not support `mid` (`AVPL-L117`). |
| `MOVER n` | subject \| action \| direction \| amount \| timing/easing \| optional `contact: Ns` \| end state | One action beat per mover (`AVPL-L101`). End with `end: <pose>` when a hold matters; restate facing for a directional mover (`AVPL-L134`). Impact verbs need `contact:` or `at=` (`AVPL-L139`). Numbering starts at 1. |
| `STAGGER` | timing relationships among movers | Required when a crowd or several groups move (`AVPL-L108`). Recommended when two or more movers travel (`AVPL-L119`). |
| `CAMERA` | one move \| direction \| amount \| timing/easing \| lens | At most one camera move per clip (`AVPL-L102`). A combined term with a `components` list (for example `arc-rise`) counts as that one named move. `static` / `locked` is a valid zero-move choice and must not also name a move (`AVPL-L123`). |
| `TRANSFORM` | subject \| from state \| to state \| type \| direction of spread \| duration | `type` should be a `transforms` vocab id. Large changes must be split into CLIP 1 / CLIP 2 with an explicit CUT (`AVPL-L107`). |
| `HOLD` | duration or "last Ns", then what holds as a pose | Required, together with a stopping pose, on start-frame-only profiles (`AVPL-L105`). A hold is a frozen *pose*, not a frozen frame: hair, cloth, and breath may still move. An item may use `=>` like `KEEP`. |
| `LOOP` | `first-last` (aliases: `first=last`, `seamless`) | Optional (0.1.0.dev4). Asks for a seamless loop that pins the same image as first and last frame. Allowed only on a profile whose `frames.supports` includes `last` (for built-in Grok Imagine, `grok-imagine-video-builtin-flf`). On start-frame-only targets this is an error (`AVPL-L147`); describe a return to the start pose in `END` text instead, and do not claim a last-frame pin. When `LOOP: first-last` uses the same `file=` on `START` and `END`, `AVPL-L113` does not require the end still to be described as an edit. |
| `KEEP` | one or more constants, piped or on repeated lines; an item may be `intent => visible rewrite` | Always compiled as positive holds. Recommended on motion clips (`AVPL-L118`). Do not name a hidden thing without a `=>` rewrite (`AVPL-L138`). Header and clip `KEEP` accumulate; see §4.5. |
| `AVOID` | `item` or `item => positive rewrite` | Repeatable. See §6. Separate from `KEEP`. Header and clip `AVOID` accumulate; see §4.5. |
| `OFFSCREEN` | subject \| side (`left`, `right`, `above`, `behind camera`, ...) | Optional (Phase 1). Something the clip reacts to that stays out of frame. Compiled with the staging vocab wording, for example "The drill sergeant stays off-screen right." Exempt from `AVPL-L138` (findings F8). |
| `ENTER` | subject \| `from=<side>` \| `via=<method>` \| `at=<time>` \| effect detail \| `end: <end state>` | Optional (0.1.0.dev2). The subject comes into frame during the clip. See §4.6. |
| `EXIT` | subject \| `to=<side>` \| `via=<method>` \| `at=<time>` \| effect detail \| `end: <end state>` | Optional (0.1.0.dev2). The subject leaves frame during the clip; it counts as off screen afterwards (`AVPL-L141`). See §4.6. |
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
- **`SCENE`** only groups clips for the reader and for assembly notes. It does not reset `KEEP` / `AVOID`. A `MOTION_SPECIFICITY` line after `SCENE` and before the next `CLIP` is scene-scoped and is overridden by a clip-level line.
- **`MOTION_SPECIFICITY`** (0.1.0.dev7) is resolved most-specific first: clip line, scene-scoped line, film header, project sheet, config, profile default. Grok Imagine video profiles default to `loose`; the Kling reference profile defaults to `choreographed`. A video profile that omits the field compiles at `choreographed`. Stills have no level.
- **`CUT`** belongs to the join after the clip it follows. A converter may emit assembly notes from `CUT` plus each clip's `TIME`.
- A file with no `CLIP` / `SCENE` / film header is implicit `CLIP 1`.

### 4.6 Entrances and exits (`ENTER`, `EXIT`)

Owner decision A2 (2026-11-22). The wordings are **untested** on video
models and the lint rules are heuristic.

```
ENTER: @guard | from=screen-left | via=portal | at=1.0s | the ring is pale blue | end: the ring closes and is gone
EXIT:  @runner | to=screen-right | via=walk | at=2.5s
ENTER: @guard | enter stage-right from off screen
```

- **Sides are viewer-relative.** Canonical values: `screen-left`,
  `screen-right`, `top`, `bottom`, `behind-camera`, `background`,
  `foreground`. Accepted spellings: `off-left` / `frame-left` /
  `camera-left` / `left` (and the `right` forms), `above`, `below`,
  `behind the camera`.
- **Stage directions are mapped, not rejected.** Theatre directions are
  actor-relative: `stage-right` is the actor's right, which is the
  viewer's left, so `stage-right` -> `screen-left` and `stage-left` ->
  `screen-right`. `AVPL-L143` (info) suggests the `screen-*` form.
- **Side from OFFSCREEN.** An `ENTER` without a side uses the side of the
  latest `OFFSCREEN` line for the same subject (this clip or an earlier
  one). With no side at all, the compiled text names no side.
- **Methods** (`via=`, vocab group `entrances`): `walk` (the default),
  `run`, `fly`, `drop`, `rise`, `portal`, `teleport`, `beam`, `fade`,
  `materialize`, `shadow` (steps out of shadow), plus aliases such as
  `beam-in shimmer`, `teleport flash`, `vanishes`. Unknown values are
  `AVPL-L120`. Effect methods (`portal`, `teleport`, `beam`, `materialize`)
  need an `end:` that says how the effect finishes (`AVPL-L142`).
- **Compile.** One sentence per line: the moment (`at=1.0s` -> "at about
  one second"), the vocab template with the side, any effect detail, then
  ", then <end state>". Example: "At about one second a ring of light opens
  at frame left and the tall guard in the blue surcoat steps through, then
  the ring closes and is gone." ENTER sentences come before the movers,
  EXIT sentences after them. An `OFFSCREEN` subject that enters in the same
  clip compiles as "starts off-screen" instead of "stays off-screen".
- **Continuity.** A subject placed off screen (`OFFSCREEN` or `EXIT`) that
  is a mover, or is named with `@id` in `START`, `END`, or `HOLD`, in the
  same or a later clip needs an `ENTER` or a `CUT` in between
  (`AVPL-L141`).

### 4.7 Multi-character fidelity (`FIDELITY`, MCRF)

`FIDELITY: mcrf` opts a document (header) or clip into support for **MCRF,
the Multi-Character Reference Fidelity Protocol v1.0, Community Edition**, by
Cmdr. Gloval (posted in the Prompting-general channel of "The Pod" Discord
server). The original text is in
`docs/third-party/MCRF-v1.0-community.md` under its author's own terms, not
Apache-2.0. **MCRF helps keep several characters distinct; it does not
guarantee consistency and has not been validated on every platform.**
Nothing in AVPL claims otherwise, and the wordings below are untested on
the targets here.

```
CHARACTERS: @captain @engineer @medic @drone
FIDELITY: mcrf | count: 4
```

- **Modes.** `mcrf` (also `mcrf-compact`, `mcrf-standard`; the default)
  compiles a compact directive of about 550 characters, AVPL's own positive
  wording based on the MCRF quick-start paragraph (Section 5) plus its
  roster-lock and no-design-bleed sections. `mcrf-full` inserts the full
  MCRF Standard text (Section 2, about 4,700 characters, Markdown removed);
  it still goes through `AVPL-L136` / `AVPL-L137`, so on a 4,096-character
  video cap it stops the build. It also contains negative phrasing ("Do
  not ..."), which F11 suggests can backfire on video; prefer the compact
  form there. `off` (or no `FIDELITY`) disables MCRF. Unknown modes are
  `AVPL-L120`.
- **Roster lock.** "Roster lock: this image (shot) shows exactly N
  characters, each once and as themselves. (1) label: signature; size:
  scale. (2) ..." N and the order come from `CHARACTERS` (else every
  `@id` in the clip). `label`, `signature`, and `scale` come from the
  project sheet (§5.2; `signature` and `scale` are new optional character
  fields).
- **Placement.** Roster lock, then the directive (and stage line). Video:
  after the END and HOLD sentences. Stills: after the composition line.
  Both come before the merged "Keep:" sentence and the project holds.
- **Two-stage stills workflow** (MCRF Section 3). `avpl build
  --mcrf-stage composition` adds a stage-one line (count, positions,
  relative sizes, camera, lighting, readable silhouettes);
  `--mcrf-stage refine` adds a stage-two line (keep the composition,
  restore signature details, outfits, faces, proportions, and scale). The
  flag turns MCRF on (compact) when `FIDELITY` is absent. It applies to
  stills only; a non-still clip is `AVPL-U008` (exit 2). Library:
  `mcrf_stage="composition" | "refine"`.
- **Review checklist.** `build` and `explain` results gain an optional
  top-level `mcrf` object: `protocol`, `mode`, `stage`, `attribution`,
  `disclaimer`, and per clip `count`, `stated_count`, `roster` (id, label,
  signature, scale), and `checklist`: questions adapted from MCRF Section
  10 (everyone present, exact count, identity kept, signature items present,
  no feature transfer, look-alikes distinguishable, relative sizes, readable
  composition, no lost detail). It is for a human or a bot to check the
  result against; the toolkit does not look at images.
- **Lint.** `AVPL-L144` McrfNoSignature, `AVPL-L145` McrfLookAlike
  (heuristic; ties to F5), `AVPL-L146` McrfRosterCountMismatch
  (heuristic). They run only when MCRF is on.
- Compile rule ids in `explain`: `MCRF.roster-lock`, `MCRF.compact`,
  `MCRF.full`, `MCRF.stage-composition`, `MCRF.stage-refine`.

### 4.8 Layer plans and asset provenance (`LAYERS`, `SPLIT`, `PROVENANCE`)

Added in 0.1.0.dev5 (owner decision A9a, 2026-12-04; proposals 14 to 17).
These three keys carry **data for a local compositor and an asset log**.
They are never compiled into a model prompt: a build adds a note, and the
plan and records appear in the optional top-level `layers` and `provenance`
result objects. They work in still and video documents. Credits for the ideas
are in `docs/REFERENCES.md` (R12, R15, R16) and `NOTICE`.

| Key | Fields | Notes |
| --- | --- | --- |
| `LAYERS` | `file=<still>`, `order: a, b, c`, optional `motion: a=sway, b=blink` | One per clip (the last wins; an earlier one is `AVPL-L148`). Splits a finished still into transparent parts so each part can be animated locally (parallax, sway, blink) instead of asking a video model to invent depth. `file=` names the still being split. |
| `SPLIT` | the layer to split, `order: x, y, z`, optional `motion:` | Splits one current part again, after a coarse first pass. Applied in document order; a child can be split again. Child ids must be new. |
| `PROVENANCE` | `file=<asset>`, `generator:`, optional `version:`, `prompt_ref:`, `input:`, `settings: k=v k=v`, `license:` | Keeps the recipe with the asset. Document-wide (header or clip). One record per asset file. |

**Order is back-to-front.** In `order:` the first name is painted first and
is the farthest back; the last name is in front. The credited sources list
parts front-to-back; AVPL keeps its own direction. Owner approved
back-to-front on 2026-12-04 (see `docs/DECISIONS.md` item 46). A front-hair layer over the
face and a back-hair layer behind the body are different layers and both
appear. Layer ids are lower_snake_case (`back_hair`); spaces and hyphens are
normalised to underscores. The ids `file`, `source`, `at`, `project`, `bar`,
`beat`, `lyric`, `contact`, `from`, `via`, `to` are reserved. Common part and
motion names are in vocab group `layers`; other ids are allowed.

```
KIND: still
TARGET: grok-imagine-still
SUBJECT: ...
LAYERS: file=verse2-idle.png | order: background, back_hair, body, arms, face, mouth, eyes, front_hair | motion: front_hair=sway, eyes=blink, background=parallax_slow
SPLIT: eyes | order: sclera, iris, lashes | motion: iris=drift
PROVENANCE: file=verse2-idle.png | generator: grok-imagine | prompt_ref: prompts/verse2-idle.txt | settings: seed=1234 size=1024x1024 | license: own
```

- **Result.** `layers.clips[]` holds `file`, `order`, `splits`, `stack` (the
  final back-to-front leaf stack with splits applied in place),
  `layer_count`, and `local_plan[]` (per layer: `depth` 0 = farthest back,
  `motion`, the vocab `term` when known, `parent`, and `motion_from` when a
  child follows its parent's motion). `provenance.records[]` holds `file`,
  `generator`, and the optional `version`, `prompt_ref`, `input`, `settings`
  (an object), and `license`. Both carry an `attribution` string.
- **Provenance is opt-in.** A document with no `PROVENANCE` line reports
  nothing. Once it has one, any `file=` used by `START`, `END`, `MID`, or
  `LAYERS` without a record is `AVPL-L153`.
- **Portable paths.** `prompt_ref:` and `input:` are project-relative with
  forward slashes. An absolute path, a drive letter, `~`, a backslash, or a
  `..` segment is `AVPL-L152`, so records hold no personal path and read the
  same on Windows and Linux.
- **Lint.** `AVPL-L148` LayerOrderInvalid, `AVPL-L149` LayerSplitInvalid,
  `AVPL-L150` LayerMotionUnknownLayer, `AVPL-L151` LayerCountHigh (more than
  about 12 top-level layers: split coarse first), `AVPL-L152`
  ProvenanceIncomplete, `AVPL-L153` ProvenanceMissing.
- Not to be confused with `LAYERED` (§4.1), a per-clip flag for a layered
  camera pass on a first+last-frame target.

## 5. Data files

All configurable knowledge lives in TOML, read with the standard library
(`tomllib`). Each kind has a JSON Schema in `schemas/`.

| Directory | Schema | Purpose |
| --- | --- | --- |
| `profiles/` | `profile.schema.json` | Model capabilities, limits, AVOID strategy, frame support |
| `data/prompt-limits.toml` | `prompt-limits.schema.json` | Model-family prompt character caps (`max_chars`, optional effective/recommended/range-low, `warn_ratio`) |
| `vocab/` | `vocab.schema.json` | Controlled terms (`id`, `definition`, `en`, optional `ja`/`zh`/`aliases`/`source`/`components`/`related`). Groups include `camera_moves`, `shot_sizes`, `angles`, `lens`, `layers` (part and local-motion names for §4.8), `poses`, and `garment_lengths` (hem lengths; dress and skirt charts merged where names overlap). `poses` and `garment_lengths` are not compiled into prompts. Their only effect is the gentle hint `AVPL-L156`, which reads text the author marked on purpose (`pose: ...`, `hem: ...`, `skirt length: ...`). |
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
motion_specificity = "loose"  # loose | guided | choreographed; omit on stills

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
# estimate_basis = "best_guess" (0.1.0.dev2) marks documented placeholder
# rates (the built-in profile: 50% of the lite rates). Results then carry
# cost_estimate.confidence = "best_guess" and basis; never read it as a price.
# [lint].negation_sensitivity = high | medium | low | unknown sets the
# AVPL-L138 severity for project never items without => (high = error).

[pricing.first_frame]
amount = 0.01
status = "verified"

[pricing.resolutions.720p]
amount = 0.03
unit = "second"
status = "verified"
checked = "2026-11-19"

# Optional [lint.motion_specificity] overrides AVPL-L154 caps
# (max_beats, max_time_spans, max_clauses, max_motion_words).

[compile]                     # Phase 1: present = a compile target
target = true
anti_push = "The camera does not move or zoom; subjects stay the same size in frame."
truck = "The camera slides sideways to the {side} without moving closer"
stagger = "order_words"       # First, / A beat later, / At the same time, / Last,
framing_amounts = true        # push/pull amounts as shot-size changes
camera_creep_margin = 0.15    # observed; assembly note to frame wider
supports_video_reference = "unknown"

[lint.large_camera_move]
push_meters = 3
arc_degrees = 30
lens_change_mm = 15
status = "unverified"
note = "Working thresholds for AVPL-L130. Not a vendor cap."
```

`[prompt].max_chars` is the model-family hard cap, taken from
`data/prompt-limits.toml` via `limit_ref`. All chart caps currently have
`verified = false` (source: "The owner's prompt-limit chart, 2026-11-20,
unverified"). For a published range, `max_chars` is the **top** of the
range; `effective_chars`, `recommended_chars`, and `range_low_chars` are
informational, and `AVPL-L136` also warns when compiled length exceeds
`effective_chars`. A later lint step warns at `ceil(warn_ratio * max_chars)`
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
# Optional project-wide default; a document MOTION_SPECIFICITY line still wins.
# motion_specificity = "loose"

[[characters]]
id = "mira"
name = "Mira"                 # never compiled; a bare name in the prompt is AVPL-L135
label = "the woman in the charcoal coat"   # optional; what @mira compiles to
look = "..."                  # @mira.look; its first clause is the fallback label
handedness = "the lantern stays in her right hand throughout"  # optional hold
never = ["a second lantern => she carries only the one copper lantern"]  # => side is compiled
signature = ["charcoal coat", "dull-green scarf"]   # optional (MCRF): identity-defining details
scale = "about a head shorter than Kai"             # optional (MCRF): relative size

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
- `grok-imagine-video-builtin` (Phase 1) — `positive_rewrite`, start frame
  only, built from the 2026-11-20 field test (`docs/FINDINGS-2026-11-20.md`).
  Pricing is unverified, so cost estimates for it are marked unverified.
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

### 7.1 Compile rules (Phase 1)

`avpl build` compiles each clip deterministically from the document, the
project sheet, the profile `[compile]` table, and vocab. `avpl explain`
lists each output sentence with its source lines and the rule ids below.

- **Motion specificity (0.1.0.dev7):** the compiler trims mover, camera, and
  entrance wording to the effective level (`compile.motion-specificity-<level>`
  in `explain`). `loose` drops time spans, contact times, intermediate "then"
  steps, and the mover `end:` beat (END/HOLD still describe the stopping pose;
  facing is kept). `guided` keeps one start beat and one end beat and still
  drops time spans. `choreographed` is the full previous wording. Holds, KEEP,
  AVOID, identity locks, and camera move/amount/pace stay at every level.
- **Video order:** text-to-video setup (no start still only), movers, STAGGER
  clauses, TRANSFORM, CAMERA, END ("End on a held stopping pose: ..."), HOLD
  ("In the last N s, ..."), MCRF roster lock and directive when on
  (§4.7), one merged "Keep: a; b." sentence, set
  constants, character handedness and never rewrites, OFFSCREEN, AVOID
  rewrites. `STYLE`, a constant lens feel, `TIME`, `CUE`, `TEXT`, and `CUT`
  are not compiled on video; `TIME`, `CUE`, `TEXT`, `CUT`, and the profile's
  assembly notes are returned in `notes`.
- **Still order:** SUBJECT, DETAILS, SETTING, STYLE, "Lighting:", "Colors:",
  "Composition:", MCRF roster lock and directive when on (§4.7), holds,
  then a `TEXT` card if present.
- `F2.anti-push` / `F2.truck-wording`: a static camera compiles to the
  profile `anti_push` sentence; a truck uses the `truck` template.
- `F3.framing-change`: push/pull amounts become shot-size changes
  ("subjects end about 20% larger in frame"; "medium wide to medium shot").
- `F9.order-words`: on profiles with order-word stagger, numeric offsets
  become "First, / A beat later, / At the same time, / Last,".
- `F9.ref-expansion`: `@id` compiles to `label`, else the first clause of
  `look`. With no project sheet the bare id stays and `AVPL-L135` fires.
- `F6` / `F7`: `handedness` and `never` items (right side of `=>`) are
  compiled as holds for every character in the clip.
- `F8`: `OFFSCREEN` uses the staging vocab wording.
- `A2.enter` / `A2.exit`: `ENTER` / `EXIT` use the `entrances` vocab
  templates (§4.6); `A2.enter-from-offscreen` marks a side taken from an
  `OFFSCREEN` line and `A2.stage-direction-mapped` a mapped stage direction.
- `F11.hidden-rewrite`: only the right side of a `KEEP` / `HOLD` `=>` item is
  compiled.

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
| `AVPL-L102` | OneCameraMove | error | A clip names more than one camera move. A single combined term with a `components` list (for example `arc-rise`) counts as one named move; naming those components as separate moves on the same line still fails. |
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
| `AVPL-L133` | CameraAntiPushRecommended | warning | Video target. `CAMERA` is `static` / `locked` or `truck-left` / `truck-right`, and no anti-push wording ("does not move or zoom", "without moving closer", "same size in frame", ...) appears on the CAMERA line or in a KEEP, HOLD, or AVOID rewrite. The compiler still adds the profile wording; the warning asks the source to say it. Basis: 2026-11-20 field test, single run (F2). |
| `AVPL-L134` | StoppingPoseNeedsFacing | warning (heuristic) | A person or `@ref` mover travels toward a named screen side, has a stopping pose (`end:`, `END`, or `HOLD`), and none restates facing ("still facing screen-right"). Body parts and groups are skipped; no stopping pose at all is `AVPL-L105` / `AVPL-L121` instead. `confidence: heuristic` (F4). |
| `AVPL-L135` | BareNameInPrompt | warning | Compile targets only. The compiled prompt contains a character `name` from the loaded project sheet, or an `@id` left unexpanded because no project sheet is loaded. The model does not know names (F9). |
| `AVPL-L136` | PromptCharWarn | warning | Compiled prompt length (Unicode code points, per clip) is at or above `ceil(warn_ratio × max_chars)` (default `warn_ratio` 0.6) and at or below the hard cap, or the length exceeds the family `effective_chars` figure even when it is still below `warn_at`. Reports `char_count`, cap, percent, and `effective_chars` when that informational figure is also exceeded. ja/zh use the same numeric cap. Does not fire when length is greater than the cap (`AVPL-L137` applies instead), or when the profile has no `[prompt].max_chars`. Config / `--warn-ratio` may change the ratio; config / `--prompt-max-chars` may only lower the cap. |
| `AVPL-L137` | PromptCharExceeded | error (exit 1); no override | Compiled prompt length is greater than the effective `max_chars` cap. The model would truncate. Unlike `AVPL-L132`, there is no `--allow-over-cap` or approval path. Config and flags may lower the cap but must not raise it. Does not fire when the profile has no `[prompt].max_chars`. Reports `char_count`, cap, percent, and `effective_chars` when that informational figure is also exceeded. |



| `AVPL-L138` | HiddenThingNamed | error on high negation-sensitivity targets; otherwise warning (heuristic) | A `KEEP` or `HOLD` item, or the right side of an `AVOID` rewrite, names something meant to stay hidden or absent (covered, hidden, out of frame, never appears, ...). Add `=>` with what is visible instead. Off-screen placement is exempt (F8). Default severity is error when the target profile `[lint].negation_sensitivity` is `high`, otherwise warning. Config `hidden_word_check = "warn" \| "error"` or `--hidden-word-check` overrides that default. Also (A4, 0.1.0.dev2): a project-sheet `never` item, for a character in the clip, with no `=>` rewrite (it compiles as "never X", naming X). That case follows the target profile `[lint].negation_sensitivity` (`high` = error; `medium`, `low`, `unknown`, or missing = info) and config `never_rewrite_check = "auto" \| "off" \| "info" \| "warn" \| "error"`; it is reported once per character item. `confidence: heuristic` (F11). |
| `AVPL-L139` | ImpactNoContactTime | warning | A `MOVER` action is an impact verb (vocab group `impact`: strike, bash, slam, punch, kick, clash, collide, parry, throw, shove, grapple) and the line has no `contact:` field and no `at=` attribute (F12). The `combat` group (flinch, collapse, cast, kneel, bandage, bind, miss) has no contact moment and is exempt. |
| `AVPL-L141` | OffscreenWithoutEnter | warning (heuristic) | A subject placed off screen (`OFFSCREEN`, or an earlier `EXIT`) is a mover, or is named with `@id` in `START`, `END`, or `HOLD`, in the same or a later clip, with no `ENTER` for it and no `CUT` in between (A2). |
| `AVPL-L142` | EntranceEffectNoEndState | warning (heuristic) | An `ENTER` or `EXIT` with `via=portal`, `teleport`, `beam`, or `materialize` has no `end:` field, so the effect may linger (A2). |
| `AVPL-L143` | StageDirectionMapped | info (heuristic) | An `ENTER` or `EXIT` side is a theatre stage direction (actor-relative). It is read viewer-relative (`stage-right` -> `screen-left`, `stage-left` -> `screen-right`); write the `screen-*` form (A2). |
| `AVPL-L144` | McrfNoSignature | warning | MCRF is on and a roster character has no `signature` on the project sheet (§4.7). |
| `AVPL-L145` | McrfLookAlike | warning (heuristic) | MCRF is on and two roster characters have near-identical `label` / `look` text or share a similar prop (sword, shield, helmet, coat, ...), and their signatures do not tell them apart (F5). |
| `AVPL-L146` | McrfRosterCountMismatch | warning (heuristic) | MCRF is on and the stated count (`FIDELITY ... count: N`, or "four crew members" in `SUBJECT` / `START`) differs from the roster, or the frame references an `@id` the `CHARACTERS` roster does not list. |
| `AVPL-L147` | LoopPinOnStartFrameOnly | error | `LOOP` is `first-last` (or an unknown `LOOP` mode) on a profile whose `frames.supports` does not include `last`. Start-frame-only targets cannot pin last=first. Use `grok-imagine-video-builtin-flf`, or describe a return to the start pose in `END` text. |
| `AVPL-L148` | LayerOrderInvalid | error | A `LAYERS` line has no `order:`, repeats a layer id, uses an id that is not lower_snake_case or is a reserved attribute word, appears twice in a clip, or sits in a film header (§4.8). |
| `AVPL-L149` | LayerSplitInvalid | error | A `SPLIT` names no parent, has no `order:`, splits a part that is not currently in the stack (or was already split), reuses an existing layer id, or has no `LAYERS` line in its clip (§4.8). |
| `AVPL-L150` | LayerMotionUnknownLayer | warning | A `motion:` entry names a layer that is not in the plan, or is not written `layer=motion` (§4.8). |
| `AVPL-L151` | LayerCountHigh | info | `LAYERS` lists more than about 12 top-level layers. Split coarse first, then `SPLIT` the part that needs more detail (§4.8). |
| `AVPL-L152` | ProvenanceIncomplete | warning | A `PROVENANCE` line has no `file=`, no `generator:`, neither `prompt_ref:` nor `input:`, repeats a file, or records a path that is a Windows drive path, a UNC path, home-relative, absolute, uses backslashes, or contains `..` (§4.8). |
| `AVPL-L153` | ProvenanceMissing | warning | The document has at least one `PROVENANCE` line, but a `file=` used by `START`, `END`, `MID`, or `LAYERS` has no record (§4.8). |
| `AVPL-L154` | MotionSpecificityExceeded | warning | Authored motion *prose* (MOVER action/direction/extra, ENTER/EXIT detail, or CAMERA direction) is more specific than the effective `motion_specificity` level (too many beats, prose time spans, clauses, or motion words). Structured timing, `contact:`, and `end:` fields are not counted; the compiler maps those to the level. Caps are configurable (profile `[lint.motion_specificity]`, config `[motion_specificity_limits]`). Defaults: loose 2/0/8/60, guided 3/1/12/100, choreographed 16/16/32/250. |
| `AVPL-L155` | MotionSpecificityInvalid | error | A `MOTION_SPECIFICITY` line, project sheet, or config value is not `loose`, `guided`, or `choreographed`. |
| `AVPL-L156` | ReferenceTermUnknown | info | A pose or garment-length term the author marked on purpose (`pose: ...`, `hem: ...`, `hemline: ...`, `dress length: ...`, `skirt length: ...`) is not an id or alias in vocab group `poses` or `garment_lengths`. A gentle hint with the closest known terms. It never fails a run (info is not an error) and never changes a compiled prompt. Unmarked prose is never checked. |

The proposed `L140` VideoReferenceRecommended stays a Phase 2 proposal in
`docs/FINDINGS-2026-11-20.md`; it is not catalogued or emitted.
`AVPL-L129` is an operational policy and is never emitted by the linter.

Parse, usage, data, and internal failures use the `AVPL-P`, `AVPL-U`,
`AVPL-D`, and `AVPL-I` series in `docs/error-codes.json`. They are not lint
findings.

## 9. Library and CLI (Phase 1 MVP)

Python 3.12, standard library only. Public API in `avpl.api` (keyword
arguments after the first):

- `load_project(path, *, root=None) -> Project`
- `parse(text_or_path, *, source=None) -> Document` (raises `ParseError`)
- `lint(document, *, target=None, project=None, cap=None, cost_cap_mode=None, allow_over_cap=False, approval_ref=None, warn_ratio=None, prompt_max_chars=None, hidden_word_check=None, config=None, language="en", root=None, source=None) -> LintResult`
- `build(document, *, ...same keywords as lint...) -> BuildResult`
- `explain(document, *, target=None, project=None, config=None, language="en", root=None, source=None, warn_ratio=None, prompt_max_chars=None, hidden_word_check=None) -> ExplainResult`

`document` may be a `Document`, a path, or AVPL text. `target` overrides the
document `TARGET`. Results have `.ok`, `.exit_code`, `.to_dict()`, and
`.to_json()`; parse errors come back as a result with `ok: false` and exit 1.
Usage and data problems raise `UsageError` (exit 2) or `DataError` (exit 3).
`build` returns `prompt: null` for every clip when lint has errors, and
refuses data-only profiles (`AVPL-U005`). MVP output language is `en`;
`ja` / `zh` tables exist but `build` refuses them (`AVPL-U006`).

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
avpl lint | build | explain | validate-data | list-profiles | list-vocab | version
avpl lint PATH [--target ID] [--project PATH] [--config PATH] [--root PATH]
            [--language en] [--cap AMOUNT] [--cost-cap-mode stop|warn]
            [--allow-over-cap] [--approval-ref ID] [--warn-ratio R]
            [--prompt-max-chars N] [--hidden-word-check warn|error]
            [--mcrf-stage composition|refine] [--json | --text]
python -m avpl ...            (same CLI)
```

Config is read from `--config`, else `$AVPL_CONFIG`, else
`./avpl.config.toml` when present. Data (`schemas/`, `profiles/`, `vocab/`,
`lang/`, `data/`) is read from `--root`, else `$AVPL_ROOT`, else the source
checkout the package runs from, else the current directory and its parents.
A `--prompt-max-chars` or config cap above the profile cap is `AVPL-U007`
(exit 2): caps may only be lowered. `--mcrf-stage` on a document with a
non-still clip is `AVPL-U008` (exit 2).

`--cap` is a lint input, not a document field. `cost_cap_mode` comes from
config (`examples/avpl.config.example.toml`; this project's default is
`stop`), and may be overridden by `--cost-cap-mode stop|warn` or the
`cost_cap_mode=` library argument.

`lint(..., cap=None, cost_cap_mode="stop", allow_over_cap=False, approval_ref=None)`.

In stop mode, an over-cap estimate is `AVPL-L132` at severity error, exit 1,
with `override_available: true`. Continuing past the stop requires an explicit
`--allow-over-cap` (`allow_over_cap=True`) or a recorded approval
(`--approval-ref` matching a project-sheet `[[approvals]]` id of `kind =
"cost_cap"`). A free-form `--approval-ref` that does not match is
`AVPL-U001` (exit 2) and does not override the stop. A matching approval
downgrades L132 to a warning, sets `overridden: true`, and records the
approval on the lint result so it appears in the log. In warn mode, over-cap
is a warning only (`ok` stays true, exit 0). The toolkit still never bills
or goes online. An override is not permission to spend.

JSON is the default when stdout is not a TTY (`--json` forces it; `--text`
prints a short human summary). Usage, data, and internal failures are also
printed as a result-shaped JSON object with one diagnostic. Exit codes: `0`
ok, `1` lint or parse errors (warnings alone still exit `0`), `2` usage, `3`
data or schema error, `4` internal.

**Offline rule (hard).** The library and the CLI are strictly offline. They
never bill, never call a model, and never touch the network. They do not read
API keys, and they do not write `.env` files. Cost is computed from local
profile data only. A later, separate tool might submit a compiled prompt; that
tool is outside this specification, and it must not treat a lint pass or an
under-cap estimate as permission to spend (`AVPL-L129`).

## 10. Versioning

- `schema_version = 1` on all data files and result objects.
- Language changes that would break existing documents need a new
  `schema_version` and a migration note in this spec.
- Lint IDs are never reused for a different meaning.
- The Python package version (`0.1.0.dev1` in `pyproject.toml` and
  `avpl/__init__.py`) is independent of `schema_version`. Release
  process and the MVP tag gate are in `docs/MVP.md` and
  `CONTRIBUTING.md`. History is in `CHANGELOG.md`.
