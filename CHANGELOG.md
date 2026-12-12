# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `examples/lint-fail/bad-l136-effective-chars.avpl`: a still whose compiled
  prompt exceeds the informational `effective_chars` figure while staying
  under `warn_at`.
- Wheel builds copy `schemas/`, `profiles/`, `vocab/`, `lang/`, `data/`, and
  `docs/error-codes.json` into `avpl/toolkit` so an installed package can
  load data without a source checkout.
- `docs/case-studies/podmas.md`: a case study of a daily lyric-video series,
  from the song and project sheet to the start still, the chained clips,
  `build` and `explain`, and what changed after the first days.
- `examples/case-study-podmas/`: the day 1 start still and three day 1 clips,
  with their project sheet at `examples/projects/podmas.toml`. All four
  compile with no diagnostics and find the sheet without `--project`.
- `docs/USAGE-TIPS.md`: practical tips for planning, start frames, motion,
  camera, AVPL documents, and review.

### Changed

- `AVPL-L138` is an error by default on high negation-sensitivity targets
  (built-in Grok Imagine video). `build` withholds the prompt until the
  hidden thing or never item without a rewrite is rewritten. `--hidden-word-check
  warn` and `never_rewrite_check = "warn"` keep the finding a warning.
- `AVPL-L136` also warns when compiled length exceeds family
  `effective_chars`, even if the prompt is still below `warn_at`.
- `PROJECT` and `USE project=` ids must match the project-sheet id pattern
  before any file lookup. A path or `..` is `AVPL-U001`.
- `--approval-ref` must match a loaded project-sheet `[[approvals]]` id of
  kind `cost_cap`. A free-form ref is `AVPL-U001` and does not override a
  cost-cap stop.
- `explain` nulls `clips[].prompt` when lint has errors, matching `build`.
- `docs/AGENTS.md` now describes the built-in best-guess rates and the
  recorded-approval rule.
- Dropped the Discord message ID from the MCRF credit. The credit now names only
  Cmdr. Gloval, the Prompting-general channel, and "The Pod" Discord server.
  The MCRF text itself is unchanged. The compiled and explain goldens for
  `13-still-mcrf-crew` were regenerated.

## [0.1.0] - 2026-12-09

First release: the Phase 1 MVP. AVPL is a line-oriented language for still
and motion prompts. The Python 3.12+ stdlib-only package `avpl` parses,
lints, and compiles documents into model prompts, entirely offline (no
network, no model calls, no billing). This section summarizes the
development builds `0.1.0.dev1` to `0.1.0.dev8`, which are listed in full
below.

### Highlights by build

- **dev1** The parser, linter, compiler, cost estimate, public API
  (`avpl.api`), and the `avpl` JSON CLI; byte-exact goldens and the test
  suite.
- **dev2** Owner review round: ENTER and EXIT, the built-in Grok Imagine
  video profile with a best-guess price, project `never` checks, combat and
  aid vocabulary, the pinned `avpl.api` result keys, and MCRF
  multi-character fidelity.
- **dev3** Seedance-derived camera, angle, and lens vocabulary.
- **dev4** Prompt-ledger refinement: first-last loops, identity lock, face
  hold, small-push cap, the `grok-imagine-video-builtin-flf` profile, and
  `AVPL-L147`.
- **dev5** Layer plans (`LAYERS`, `SPLIT`, back-to-front order) and asset
  provenance (`PROVENANCE`), lint `AVPL-L148` to `AVPL-L153`, credited
  sources, and habit-only notes for proposals 18 to 25.
- **dev6** Coverage and clearer lint messages for layer plans and
  provenance.
- **dev7** `motion_specificity` (`loose`, `guided`, `choreographed`) with
  lint `AVPL-L154` and `AVPL-L155`.
- **dev8** A generic still and clip QA checklist with a verdict catalog, and
  the pose and garment-length vocabulary (term names only, credited).

### Added in the release pass (since dev8)

- Lint `AVPL-L156` ReferenceTermUnknown (info): a gentle hint when a pose or
  garment-length term the author marked on purpose (`pose: ...`,
  `hem: ...`, `skirt length: ...`) is not in `vocab/poses.toml` or
  `vocab/garment_lengths.toml`. It never fails a run. New module
  `avpl/reference_terms.py`, one lint-fail fixture, and tests.
- `GOVERNANCE.md`, an expanded `CONTRIBUTING.md` (fork or branch pull
  requests into `main`, DCO, small focused changes, lighter review for data
  and vocabulary), `.github/CODEOWNERS`, a pull request template, and a test
  workflow (`.github/workflows/tests.yml`, not yet run on GitHub).
- README "Known limits / open items" and a founder credit line.
- A note in `NOTICE` and `docs/third-party/` that the MCRF text is
  redistributed with its author's permission and will be removed on request.

### Changed in the release pass

- Version `0.1.0.dev8` to `0.1.0`.
- `tests/goldens/build/` is renamed `tests/goldens/compiled/` (a folder named
  `build` is wiped by some tooling). The goldens' combined digest changes
  because it includes the path; the golden contents do not.
- `docs/HABIT-NOTES.md` is approved: the "flagged for review" framing is
  gone, the source links are regular credits in `docs/REFERENCES.md` (section
  "Habit-only credits"), items 19 and 20 are labeled planned, and item 21 is
  on hold.
- The motion-specificity work (dev7) is part of this release; there is no
  separate branch for it.
- `docs/DECISIONS.md` gains the release decisions.

### Development history (folded into 0.1.0)


Version `0.1.0.dev8`: generic still and clip QA checklist, plus pose and
garment-length controlled vocabulary. Local branch `phase1-a9-proposals`
(includes `0.1.0.dev7` motion_specificity). Not tagged, not pushed.
Offline only. Data and docs; no language change.

### Added

- `docs/QA-IMAGE-CLIP.md`, a canon-free still and clip review checklist
  that a person or any bot or other tool can apply. Verdicts are
  `PASS`, `FIX-LOCAL`, `REGENERATE`, and `ASK`, also listed in
  `data/qa-verdicts.toml` (schema `schemas/qa-verdicts.schema.json`).
  The toolkit does not open images, apply a verdict, or call a model.
- Vocab group `poses` (`vocab/poses.toml`): 18 term names from two
  public @sodababyx front-view pose charts (R17). Definitions are AVPL's
  own words. No chart images are in the repo.
- Vocab group `garment_lengths` (`vocab/garment_lengths.toml`): hem
  lengths from @sodaladyx dress and skirt charts (R18). Overlapping
  names are merged (`knee-length` / `on-knee`, `tea-length` / `tea`,
  `floor-length` / `full`), and dress-only or skirt-only terms are
  noted. No chart images are in the repo.
- Source credits in `docs/REFERENCES.md` and `docs/SOURCES.md`, marked
  **no license, terms only, not images**.

### Changed

- Version `0.1.0.dev7` to `0.1.0.dev8`. `feat/motion-specificity` had
  already used `0.1.0.dev7` on top of this branch, so this release does
  not reuse that number.


Version `0.1.0.dev7`: configurable `motion_specificity` for how detailed
compiled motion text is (loose / guided / choreographed). Local branch
`feat/motion-specificity`, based on `phase1-a9-proposals` (`0.1.0.dev6`).
Not tagged, not pushed. Offline only. Additive for `avpl.api` consumers.

### Added

- Profile field `motion_specificity` (`loose`, `guided`, `choreographed`).
  Grok Imagine video profiles (`grok-imagine-video-1.5`,
  `openrouter-grok-imagine-video-1.5-lite`, `grok-imagine-video-builtin`,
  `grok-imagine-video-builtin-flf`) default to `loose`. Kling v3.0 Pro
  reference defaults to `choreographed`. Still and audio profiles omit the
  field (N/A). A video profile that omits the field compiles at
  `choreographed`, so older wording is unchanged.
- Overrides, most specific first: clip `MOTION_SPECIFICITY` line, a
  scene-scoped line (after `SCENE` and before `CLIP`), a film-header line,
  the project sheet, config `motion_specificity`, then the profile default.
- The compiler honors the level: `loose` keeps subject, action, path
  keywords, amount, pace, and camera, and drops time spans, contact times,
  intermediate "then" steps, and the mover `end:` beat (END/HOLD still
  carry the stopping pose). `guided` adds one start beat and one end beat.
  `choreographed` is the previous full wording.
- Lint `AVPL-L154` MotionSpecificityExceeded (warning) when authored
  motion *prose* (MOVER action/direction/extra, ENTER/EXIT detail, CAMERA
  direction) exceeds the level. Structured timing, `contact:`, and `end:`
  fields are not counted — the compiler maps those. Caps are configurable
  in profile `[lint.motion_specificity]` and config
  `[motion_specificity_limits.<level>]`. Defaults: loose 2 beats / 0 prose
  time spans / 8 clauses / 60 words; guided 3 / 1 / 12 / 100;
  choreographed 16 / 16 / 32 / 250.
- Lint `AVPL-L155` MotionSpecificityInvalid (error) for an unknown level.
- Build and explain clip objects include `motion_specificity` (null on
  stills). Schemas, `examples/avpl.config.example.toml`, and two lint-fail
  fixtures.

### Changed

- Version `0.1.0.dev6` to `0.1.0.dev7`.
- Grok Imagine video compile goldens now use `loose` wording: mover and
  camera time spans, mover `end:` beats, and "then" step clauses in a
  direction field are dropped. Still goldens are unchanged. Lint-fail
  fixtures that compile a prompt (L135–L137 and others) may show a
  shorter `char_count`. Intended: Grok Imagine follows motion more
  reliably from loose keyword-style prompts than from beat-by-beat
  choreography.


Version `0.1.0.dev6`: coverage, docs, and clearer lint messages for layer
plans and provenance (no language change). Local branch `phase1-a9-proposals`.
Not tagged, not pushed. Offline only.

### Added

- Tests for every L148–L153 case (reserved ids, missing order, film-header
  `SPLIT`, malformed `motion:`, every non-portable path shape, incomplete
  and duplicate `PROVENANCE`), plus deeper checks on
  `examples/14-still-layer-plan.avpl` (explain, prompt left unchanged,
  back-to-front stack, video clips).

### Changed

- Version `0.1.0.dev5` to `0.1.0.dev6`.
- Stale version strings in `llms.txt` (still said 0.1.0.dev2) and the
  README ("three MVP targets") now match the code. README mentions
  `LAYERS`, `SPLIT`, and `PROVENANCE`.
- Provenance path lint messages name the kind of path (drive, UNC, home,
  absolute, backslash, `..`) and quote it without Python-repr doubling.
  Reserved layer ids and invalid ids have separate messages. A missing
  `order:` no longer also reports `AVPL-L150` for every motion name.


Version `0.1.0.dev5`: layer plans, split-again, occlusion order, and asset
provenance (owner decision A9a, 2026-12-04; proposals 14 to 17). Local branch
`phase1-a9-proposals`, based on `phase1-ledger-refine` (`0.1.0.dev4`). Not
tagged, not pushed. Offline only; the toolkit still never bills or calls a model.
Additive for `avpl.api` consumers.

### Added

- `LAYERS` (a clip's named layer stack, **back-to-front**, with a local-motion
  plan) and `SPLIT` (split one part again, after a coarse first pass). They are
  data for a local compositor and are never compiled into a model prompt
  (SPEC §4.8; proposals 14, 15, 16).
- `PROVENANCE` (keep an asset's generator, prompt reference, settings and
  license with the asset; proposal 17). Opt-in: a document with no
  `PROVENANCE` line is not checked.
- Optional top-level `layers` and `provenance` objects on `build` and `explain`
  results (schemas updated; present only when the document uses the keys).
- Lint `AVPL-L148` LayerOrderInvalid, `AVPL-L149` LayerSplitInvalid,
  `AVPL-L150` LayerMotionUnknownLayer, `AVPL-L151` LayerCountHigh,
  `AVPL-L152` ProvenanceIncomplete (also flags absolute, home-relative,
  backslash and `..` paths), `AVPL-L153` ProvenanceMissing.
- Vocab group `layers` (`vocab/layers.toml`): common part and local-motion names.
- `docs/REFERENCES.md` (bibliography with licenses; R12, R15, R16), source ids
  `ming-design-layer`, `studioyebisu-fquant` and `scenario-3d-collection` in
  `docs/SOURCES.md`, and credits in `NOTICE` (MIT for the first two, CC BY 4.0
  credit "Scenario" for the third). Only ideas are used; nothing was copied.
- `docs/HABIT-NOTES.md`: proposals 18 to 25 as flagged habit-only notes (no
  code, no copied text; sources are unlicensed, non-commercial, or paid).
  Items 19 and 20 depend on batch 1 items 1 and 2, which are not merged.
- Example `examples/14-still-layer-plan.avpl`, six lint-fail fixtures, goldens,
  and `tests/test_layers.py`.

### Changed

- Version `0.1.0.dev4` to `0.1.0.dev5`.
- Owner approved back-to-front layer order on 2026-12-04 (`docs/DECISIONS.md` item 46).

Version `0.1.0.dev4`: prompt-ledger refinement (local branch `phase1-ledger-refine`).
Not tagged. Offline only; the toolkit still never bills or calls a model.

### Added

- `LOOP: first-last` (aliases `first=last`, `seamless`) for seamless loops that
  pin the same image as first and last frame. Lint `AVPL-L147` is an error on
  start-frame-only profiles (`grok-imagine-video-builtin`,
  `openrouter-grok-imagine-video-1.5-lite`).
- Compile target `grok-imagine-video-builtin-flf` (built-in Grok Imagine,
  first+last frame) for those loops.
- Profile `[compile]` flags `identity_lock`, `secondary_motion`, `face_hold`,
  `small_push_cap`, and `loop_first_last`, used by the Grok Imagine still and
  video compile targets.

### Changed

- Locked/static and truck wording already emitted an anti-push line; a *small*
  push-in now also gets a cap line so the model is not asked for a 1.6–2× push.
- When a project sheet is loaded, video and still compiles add a wardrobe/identity
  KEEP (signature when present, otherwise "same wardrobe, garment length, and scale").
  "Exactly N figures, no new people" is emitted only when `CHARACTERS` or MCRF
  states a closed roster; inferred @ids get "no new people; only the people
  already in the start frame" so unnamed extras are not erased.
- When the source already hides the face (back, 3/4-rear, silhouette), the
  compiler adds "do not turn toward the camera; no new face reveal".
- Holds compile a hair/cloth/breath micro-motion line when the prompt has none,
  so a hold is a pose, not a frozen frame. A wardrobe lock that only names
  "hair" or "cloak" no longer suppresses that line.
- `@id` references in a project `never` rewrite are expanded to the character
  label, same as in KEEP / AVOID.


Version `0.1.0.dev3`: Seedance-derived camera, angle, and lens vocabulary
(owner answers 2026-11-26). Branch `phase1-mvp`, not tagged. Additive for
`avpl.api` consumers.

### Added

- 19 camera-move terms in `vocab/camera_moves.toml` (including hyphenated
  combined moves `arc-rise`, `dutch-push`, `top-down-spiral`,
  `bullet-time-orbit`, `crash-zoom`, and `push-in-lens-drift` now carrying
  a `components` list). Combined terms count as one named move for
  `AVPL-L102`.
- New vocab group `angles` (`vocab/angles.toml`): profile, dutch,
  height terms, peephole, trunk-shot, and other framing/composition
  terms. True shot sizes stay in `shot_sizes`.
- Lens term `fisheye`.
- Optional term fields `components` (part-of, camera moves only) and
  `related` (see-also, any group), used consistently on the new terms
  and on reciprocal links (`tracking` ↔ `pov-walk` /
  `ground-level-walk`; `pov` → `pov-walk`).
- Source id `seedance-2-5-berati` in `docs/SOURCES.md`. Japanese and
  Chinese on the new terms are blank (TODO: native review).

### Changed

- Version `0.1.0.dev2` to `0.1.0.dev3`.
- `AVPL-L102` treats a `components` term as one move and says so in the
  hint, SPEC, and error catalog. Naming the components as separate
  moves on the same CAMERA line still fails.
- Still compilation looks up `angles` on `COMPOSITION` / `CAMERA`.
- Explain golden for `examples/06-still-portrait.avpl` now lists the new `three-quarter` angles term.

## 0.1.0.dev2 (owner review round, not tagged)

Version `0.1.0.dev2`: owner review round (DECISIONS items 38-43). Branch
`phase1-mvp`, not tagged. All changes are additive for `avpl.api`
consumers.

### Added

- `ENTER` and `EXIT` keys (A2) with `from=`, `to=`, `via=`, `at=`, effect
  detail, and `end:`; viewer-relative sides; theatre stage directions
  mapped (stage-right -> screen-left); `via` defaults to walk. New vocab
  group `entrances` (walk, run, fly, drop, rise, portal, teleport, beam,
  fade, materialize, shadow). Lint `AVPL-L141` OffscreenWithoutEnter,
  `AVPL-L142` EntranceEffectNoEndState, `AVPL-L143` StageDirectionMapped
  (info). Example `12-builtin-enter-exit`. Untested wordings; heuristic.
- `AVPL-L138` also checks project `never` items without a `=>` rewrite
  (A4). Profile `[lint].negation_sensitivity` and config
  `never_rewrite_check` set the severity.
- Best-guess price for `grok-imagine-video-builtin` (A5): 0.015 USD/s at
  720p plus 0.005 USD per first frame (50% of the verified OpenRouter lite
  rates). Profile pricing fields `estimate_basis` and `basis`;
  `cost_estimate.confidence` and `basis` in results. EST_COST and
  `AVPL-L132` now work on the built-in target.
- Combat vocab: impact `throw`, `shove`, `grapple`; new `combat` group
  `flinch`, `collapse`, `cast`, `kneel`, `bandage`, `bind`, `miss`.
- `docs/AGENTS.md` stability contract for `result.data` (0.1.x, additive
  only) and `tests/test_api_contract.py`.
- Lint-fail fixtures for L132 (built-in best guess), L138 (never item),
  L141, L142, and L143.
- MCRF support: the Multi-Character Reference Fidelity Protocol v1.0,
  Community Edition, by Cmdr. Gloval (The Pod Discord, Prompting-general). Opt-in header key `FIDELITY: mcrf`
  (compact directive, about 550 characters, the default) or `mcrf-full`
  (the full Standard text; still subject to L136/L137). Roster lock with
  the exact count from `CHARACTERS` and new project character fields
  `signature` and `scale`. Two-stage stills workflow `--mcrf-stage
  composition|refine` (library `mcrf_stage=`; `AVPL-U008` on video).
  Optional `mcrf` object in build and explain results with a review
  checklist adapted from MCRF Section 10. Lint `AVPL-L144`
  McrfNoSignature, `AVPL-L145` McrfLookAlike, `AVPL-L146`
  McrfRosterCountMismatch. Example `13-still-mcrf-crew` with a generic
  `relay-crew` sheet; three lint-fail fixtures. The original text is in
  `docs/third-party/MCRF-v1.0-community.md` under its author's terms (not
  Apache-2.0); attribution in `NOTICE` and `docs/SOURCES.md`. MCRF helps
  keep characters distinct; it does not guarantee consistency and is not
  validated on every platform.

### Changed

- Version `0.1.0.dev1` to `0.1.0.dev2`.
- Built-in build and explain goldens now include `cost_estimate`.
- Verb conjugation keeps punctuation and leaves already-conjugated author
  text alone.
- `drill-yard` sample sheet: new `runner` and `scout` characters.

## 0.1.0.dev1 (Phase 1 MVP, not tagged)

Version `0.1.0.dev1`: Phase 1 MVP implementation (branch `phase1-mvp`,
not tagged).

### Added

- Library `avpl.api`: `load_project`, `parse`, `lint`, `build`,
  `explain`, with result objects (`ok`, `exit_code`, `to_dict`,
  `to_json`). Python 3.12 standard library only; offline; no billing.
- Parser for single-clip and film files: every per-clip field,
  attributes, `=>` on `AVOID` lines and `KEEP` / `HOLD` items, `---`,
  BOM and CRLF input, and `AVPL-P001`–`AVPL-P004` with line and column.
- Linter: `AVPL-L101`–`AVPL-L139` (L129 is policy and never emitted),
  including the field-test rules `AVPL-L133` CameraAntiPushRecommended,
  `AVPL-L134` StoppingPoseNeedsFacing, `AVPL-L135` BareNameInPrompt,
  `AVPL-L138` HiddenThingNamed (config / flag `hidden_word_check` warn or
  error), and `AVPL-L139` ImpactNoContactTime, now in
  `docs/error-codes.json` and `docs/SPEC.md`. `AVPL-L140` stays a Phase 2
  proposal.
- Compiler for `grok-imagine-still`, `grok-imagine-video-builtin` (new
  profile), and `openrouter-grok-imagine-video-1.5-lite`, driven by a new
  profile `[compile]` table: anti-push and truck wording, framing
  amounts, order-word stagger, facing, `@id` labels, handedness and
  `never` holds, `OFFSCREEN`, hidden-thing rewrites, contact times, and
  assembly notes. Other profiles refuse to build (`AVPL-U005`).
- `explain`: each prompt sentence with its source lines and compile rule
  ids, plus rewrites, vocab used, omitted fields, and notes.
- CLI `avpl` (`python -m avpl`; console script `avpl.cli:main`): `lint`,
  `build`, `explain`, `validate-data` (alias `validate`), `list-profiles`,
  `list-vocab`, `version`; JSON on stdout; exit codes 0–4; flags for
  target, project, config, root, cost cap, approvals, warn ratio, prompt
  cap (lower only), and hidden-word check.
- Usage codes `AVPL-U005` TargetNotCompilable, `AVPL-U006`
  LanguageNotSupported, `AVPL-U007` CapRaiseRejected.
- Keys `OFFSCREEN` and `RESOLUTION`; mover field `contact:`; project
  character fields `label` and `handedness`; config `hidden_word_check`.
- Vocab: `impact` group (strike, bash, slam, punch, kick, clash, collide,
  parry), `staging` group (off-screen target, anti-push), and `wave`.
- Examples `10-builtin-staggered-strike` and `11-builtin-truck-then-push`
  with a generic `drill-yard` project sheet; lint-fail files for L133,
  L134, L135, L138 (warn and error), and L139; `golden-args.json` and two
  fixture configs.
- Tests: parser, rules, byte-exact goldens (lint, build, explain),
  CLI exit codes, schema conformance, CRLF input, pathlib-only and
  no-network checks. `tools/regen_goldens.py` regenerates or checks them.
- `docs/DECISIONS.md`: choices made where the spec was ambiguous.

### Changed

- Version `0.1.0.dev0` to `0.1.0.dev1`.
- Schema validator moved into the package (`avpl/validate.py`);
  `tools/validate_data.py` is now a shim. It also validates the build
  and explain goldens.
- Result schemas match the shipped output (`clips`, `counts`,
  `exit_hint`, `prompt_lengths`, explain `lines` and sources); `target`
  is optional on build results.
- Phase 0 lint goldens regenerated from the implementation (line numbers
  corrected; fixtures trimmed so each fires only its own rule). The
  L136 and L137 fixtures use fixture configs (caps 600 and 300) because
  their compiled prompt is 371 characters.
- Showcase examples and the `harbor-short` sheet updated for the new
  rules (facing, anti-push wording, labels, `never` rewrites).
- README, `docs/AGENTS.md`, `llms.txt`, `docs/MVP.md`, and `docs/SPEC.md`
  describe the working library and CLI.

### Earlier in this cycle (Phase 0 follow-ups)

- Field-test findings for built-in Grok Imagine video (start frame
  only, 2026-11-20), proposed for Phase 1: compile wording for camera,
  framing amounts, facing, `@id` expansion, `never` / `handedness`
  holds, stagger as order words, an off-screen-target pattern, a draft
  `grok-imagine-video-builtin` profile, and proposed lint IDs
  `AVPL-L133`–`AVPL-L135`. See `docs/FINDINGS-2026-11-20.md`.
- Two further field findings from a second test set (music video
  tests): F11, do not name a hidden object in `KEEP`/`HOLD` (proposed
  `AVPL-L138` HiddenThingNamed); F12, explicit contact time on impact
  movers (proposed `AVPL-L139` ImpactNoContactTime) and a
  `camera_creep_margin` of 0.15 on the draft builtin video profile
  (observation only). `AVPL-L136` was not reused; it already names
  the prompt-cap warning. These codes stay proposals in the findings
  doc, not in the lint catalog.
- F11 wording retest (one pass, same start frame): a sky line that
  did not name the hidden object stayed clouded for 7.85 s. One-pass
  observation, not a verified fix. Optional config `hidden_word_check`
  (`warn` or `error`, default `warn`) is proposed for `AVPL-L138`.
- Suno field notes (`docs/SUNO-FIELD-NOTES-2026-11-20.md`): unverified
  practice conventions for a future Custom-mode Suno profile. Input
  only; out of MVP scope and not a change to `profiles/suno.toml`.
- F13 (Phase 2 candidate, out of MVP scope): per-character
  `reference_clip` assets and profile `supports_video_reference`,
  with proposed `AVPL-L140` VideoReferenceRecommended. Pattern
  paraphrased from a public post; see `docs/SOURCES.md`.
- Model-family prompt character caps in `data/prompt-limits.toml`
  (unverified 2026-11-20 chart). Profiles carry `[prompt].max_chars`,
  `warn_ratio = 0.6`, and `limit_ref`. Config may lower the cap, never
  raise it. Lint IDs: `AVPL-L136` (warn at 60% of the cap) and
  `AVPL-L137` (hard stop when the compiled prompt exceeds the cap; no
  override).
- Approved Phase 1 MVP plan (`docs/MVP.md`) and package versioning
  (`pyproject.toml`, `avpl/__init__.py`, version `0.1.0.dev0`).

## [0.0.1] - 2026-11-20

Phase 0 specification and data drop, merged to `main` as PR #1
(`phase0-design`, `84809c6`).

### Added

- Language specification (`docs/SPEC.md`), agent guide, error-code
  catalog, and source attribution.
- JSON Schemas for profiles, vocabulary, language tables, project
  sheets, config, and result shapes.
- Model profiles for Grok Imagine stills, OpenRouter Grok Imagine
  Video 1.5 Lite (start-frame; 720p pricing verified 2026-11-19), the
  `grok-imagine-video-1.5` first+last reference profile, the Kling
  v3.0 Pro reference profile, and a Suno stub.
- Starter vocabulary, Japanese and Chinese phrase tables (flagged
  `needs_native_review`), generic examples, lint-fail goldens, and a
  schema validator (`tools/validate_data.py`).
- Configurable cost-cap behavior (`cost_cap_mode = "stop"` or
  `"warn"`, explicit override only; the toolkit never bills).
- `/projects/` and `.env` gitignore rules, and `.gitattributes` with
  `* text=auto eol=lf`.
