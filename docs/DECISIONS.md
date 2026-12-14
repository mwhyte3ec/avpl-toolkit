# Implementation decisions (Phase 1 MVP)

Choices made while building `0.1.0.dev1` where `docs/SPEC.md`,
`docs/MVP.md`, or `docs/FINDINGS-2026-11-20.md` left room. Each entry says
what was chosen and why. Items marked **Review** are the ones most worth
the owner's attention before the `v0.1.0` tag. Changing any of them is a
golden update (`python tools/regen_goldens.py`) plus a changelog line.

## CLI and API contract

1. **Parse errors are results, not exceptions.** `lint`/`build`/`explain`
   return `ok: false`, exit 1, with `AVPL-P00x` diagnostics. `api.parse`
   alone raises `ParseError`. Reason: the agent loop treats a broken
   document like a lint failure.
2. **`--target` overrides the document `TARGET`** (SPEC said "requested
   target"; the override direction was unstated).
3. **New usage codes:** `AVPL-U005` TargetNotCompilable (build/explain on a
   data-only profile), `AVPL-U006` LanguageNotSupported (ja/zh tables exist
   but no compile path), `AVPL-U007` CapRaiseRejected (a cap above the
   profile cap). All exit 2. An unknown target is `AVPL-U003`; an unknown
   `@id` with a project sheet loaded is `AVPL-D006` (exit 3).
4. **Errors print JSON too.** Usage, data, and internal failures print a
   result-shaped object (`ok`, `exit_hint`, one diagnostic) so agents never
   have to parse stderr. `target` is omitted when it was never resolved, so
   `target` is no longer required in `build-result.schema.json`.
5. **Lint JSON omits cost fields unless `--cap` is given.** Without a cap
   there is nothing to check; `build` and `explain` still report
   `cost_estimate` when the profile has usable pricing.
6. **No usable pricing means no `cost_estimate`.** A profile with no rate
   gets no estimate (not zero). *Resolved 2026-11-22 (A5):* the built-in
   profile now has a documented best-guess rate, so it gets an estimate
   marked `confidence: "best_guess"` and `--cap` can fire `AVPL-L132`; see
   item 38.
7. **Films:** `build` returns `clips[]` for every document; the top-level
   `prompt` is set only for single-clip files (`null` for films). Lint's
   top-level `char_*` fields describe the clip with the highest percentage
   of its cap; `prompt_lengths` lists every clip.
8. **`explain` takes no cost flags** and reports the uncapped estimate.
9. **Output on a TTY** is a short text summary unless `--json`; piped
   output is always JSON. `validate-data` has the alias `validate`.
10. **Version `0.1.0.dev1`** (not `dev0`): the first build with working
    code. The console script `avpl = avpl.cli:main` is declared now.

## Data and portability

11. **Data is read from a checkout or a bundled toolkit copy.** Profiles,
    vocab, schemas, and lang tables are found via `--root`, `$AVPL_ROOT`,
    the source tree the package runs from, `avpl/toolkit` inside an
    installed wheel, or the current directory and its parents. The wheel
    copies those data directories into `avpl/toolkit` at build time.
12. **The validator moved into the package** (`avpl/validate.py`, via
    `git mv`); `tools/validate_data.py` is a thin shim so Phase 0 commands
    keep working.
13. **Config search:** `--config`, else `$AVPL_CONFIG`, else
    `./avpl.config.toml`. Library callers can pass `config={}` for a
    hermetic run (the tests do).
14. **Output never contains absolute paths.** `source` is relative to the
    current directory when possible, else the file name; data errors name
    relative paths only.
15. **Goldens** are UTF-8, LF, `json.dumps(indent=2, ensure_ascii=False)`
    plus a newline. Inputs are normalized (BOM stripped, CRLF to LF) before
    parsing, so a CRLF checkout produces byte-identical output.

## Language

16. **`=>` on `KEEP` and `HOLD` items** (one per `|` field) is the
    hidden-thing rewrite from F11. Only the right side is compiled. This
    extends the Phase 0 grammar, which allowed `=>` on `AVOID` only.
    **Review.**
17. **New keys `OFFSCREEN` and `RESOLUTION`.** `OFFSCREEN: subject | side`
    compiles with the staging vocab wording (F8). `RESOLUTION` picks the
    pricing tier and is not compiled. *Resolved 2026-11-22 (A2):* kept,
    and `ENTER` / `EXIT` were added for entrances and exits; see item 39.
18. **`contact: 0.6s`** is a mover field (like `end:`); `at=0.6s` on any
    mover field also counts for `AVPL-L139`.
19. **`---` in a single-clip file is a no-op.** In a film it closes the clip;
    statements after it, before the next `CLIP`, are `AVPL-P001`.
20. **Character `label` and `handedness`** are new optional project fields.
    `@id` compiles to `label`, else the first clause of `look`; with no
    project sheet the bare id is kept and `AVPL-L135` fires.
    `@id.look` on a still expands the full `look`; on video it compiles to
    "<label> keeps the same look as in the start frame" (motion only).

## Lint

21. **Phase 0 lint goldens were regenerated** from the implementation. The
    hand-written versions had off-by-one line numbers (L101, L102, L103,
    L104) and predated L133–L135. The fixtures were edited so each one fires
    only its own rule: static cameras say "does not move or zoom", directional
    movers restate facing, `@mira` files load `harbor-short`, and
    `bad-l101` uses an approved start still. The primary rule, severity,
    and `ok` of every Phase 0 golden are unchanged. *Approved 2026-11-22
    (A1).*
22. **L136/L137 fixtures** compile to 371 characters (the Phase 0 comment
    estimated 205). They now use fixture configs
    `examples/lint-fail/configs/prompt-cap-600.toml` (warn at 360) and
    `prompt-cap-300.toml`. Per-file flags live in
    `examples/lint-fail/golden-args.json`.
23. **`bad-l103`** says `85mm-feel` instead of `85mm` so it does not also
    trip `AVPL-L114`.
24. **Compile-dependent rules** (`AVPL-L115`, `L135`, `L136`, `L137`) run
    only on compile targets in English, because they inspect the compiled
    prompt. Data-only targets get every other rule.
25. **L109 action vs atmosphere:** a clip with no action verb in its movers
    is atmosphere (3–10 s accepted); otherwise action (3–5 s). The
    convention stays unverified, so L109 is a warning.
26. **L112** (draft-looking start still, info) fires only when no project
    sheet is loaded; with one, `AVPL-L131` checks the asset status instead.
27. **L133 applies to every video target**, not only the built-in one,
    because lite is assumed to be the same model family. The compiler adds
    the anti-push sentence either way.
28. **L134** checks person and `@ref` movers only (not body parts, groups,
    crowds, or atmosphere), and is skipped when there is no stopping pose at
    all (L105/L121 already report that).
29. **L138** exempts off-screen placement (F8 endorsed it) and does not
    treat "only X in frame" or "no X in frame" as hiding. Default severity
    is error on high negation-sensitivity targets and warning elsewhere.
    `hidden_word_check = "warn"` or `"error"` overrides that default.
30. **L129** is policy and is never emitted.

## Compile wording

31. **Lite gets the findings wording too** (anti-push, truck template,
    order-word stagger, facing, framing amounts), on the assumption that it
    is the same Grok Imagine video family. Its `supports_video_reference`
    is `unknown`. *Approved 2026-11-22 (A3);* the field test ran on the
    built-in path only, so lite stays marked as assumed.
32. **`TEXT` on video is an assembly note**, not compiled (the model would
    try to render letters). On stills a `TEXT` card is compiled.
33. **One "Keep:" sentence per clip.** Header and clip `KEEP` items are
    merged (duplicates dropped) with all source lines recorded for
    `explain`.
34. **Truck wording:** when the profile truck template already says "without
    moving closer", a matching clause in the author's CAMERA direction is
    dropped to avoid saying it twice.
35. **`never` items** compile from the right side of `=>` when present.
    Without a rewrite they compile as "<label>: never <item>", which still
    names the thing; the sample sheets now give every `never` item a
    rewrite. *Resolved 2026-11-22 (A4):* `AVPL-L138` now checks them, with
    a severity that depends on the model; see item 40.
36. **Constant lens feel** on a motion-only target is omitted (the start
    still carries it) and listed under `omitted` in `explain`.
37. **`camera_creep_margin`** (0.15, observed once) is reported as an
    assembly note on the built-in profile only; nothing is cropped or
    rescaled by the toolkit.

## Owner review, 2026-11-22 (`0.1.0.dev2`)

The owner's answers: A1 (item 21) and A3 (item 31) approved. A2, A4, and A5
are resolved below; item 44 adds MCRF support. Everything here is heuristic or a best guess; none of
the new wordings has been field-tested.

38. **Built-in price is a best guess (A5).** Rule from the owner: 50% of
    the cheapest per-second cost recorded for any other Grok Imagine video
    channel, labelled a best guess. The only Grok video rate in the repo is
    OpenRouter `grok-imagine-video-1.5-lite` at 720p: 0.03 USD/s plus 0.01
    USD per first frame (verified 2026-11-19). `grok-imagine-video-1.5`
    records no rate, and Kling is not Grok. So the built-in profile has
    0.015 USD/s at 720p plus 0.005 USD per first frame (the 50% applied to
    both parts), `status = "unverified"`, `estimate_basis = "best_guess"`,
    and a `basis` with the formula and source. A 5 s clip with a start
    still estimates 0.08 USD. Output adds `cost_estimate.confidence`
    (`verified` | `observed` | `unverified` | `best_guess`, the weakest
    across clips) and `basis`; the note and the `AVPL-L132` message say
    "best guess". Replace the numbers when a verified rate exists.
39. **`ENTER` / `EXIT` (A2).** `ENTER: subject | from= | via= | at= |
    detail | end:`; `EXIT` uses `to=`. Sides are viewer-relative, with
    `screen-left` / `screen-right` canonical. Theatre stage directions are
    mapped, not rejected: `stage-right` is the actor's right, which is
    `screen-left`, so `stage-right` -> `screen-left` and `stage-left` ->
    `screen-right`, with `AVPL-L143` (info) suggesting the screen form.
    `via` defaults to `walk`. Methods (vocab `entrances`): walk, run, fly,
    drop, rise, portal, teleport, beam, fade, materialize, shadow. A
    missing side is taken from the subject's `OFFSCREEN` line, and an
    `OFFSCREEN` subject that enters in the same clip compiles as "starts
    off-screen". New heuristic lint: `AVPL-L141` OffscreenWithoutEnter
    (an `OFFSCREEN` or `EXIT` subject reappears with no `ENTER` and no
    `CUT`), `AVPL-L142` EntranceEffectNoEndState (portal, teleport, beam,
    or materialize without `end:`), `AVPL-L143` StageDirectionMapped.
    `from=`, `via=`, and `to=` are new attribute names.
40. **`never` items without `=>` (A4).** `AVPL-L138` also reports them,
    once per character item. The profile field `[lint].negation_sensitivity`
    (`high` | `medium` | `low` | `unknown`) sets the severity: `high` is an
    error; anything else, or a missing value, is info. Built-in video is
    `high` (F11); lite is `high` by assumption (same family, untested);
    Grok stills are `unknown` (info: stills were not tested, and a still
    has no time for an object to drift into frame). Config
    `never_rewrite_check = "auto" | "off" | "info" | "warn" | "error"`
    overrides. The `drill-yard` sheet gained a `scout` whose `never` item
    deliberately has no rewrite, for the lint-fail fixture.
41. **Combat vocab.** Impact group (so `AVPL-L139` asks for a contact time):
    `throw` (the landing is the contact), `shove` (open hands; `bash` stays
    shield or shoulder), `grapple`. New `combat` group with no contact
    moment: `flinch`, `collapse`, `cast`, `kneel`, `bandage`, `bind`,
    `miss`. Aliases avoid bare words that collide with other terms
    ("fall", "push"). Generic wording, for any setting.
42. **Verb conjugation fix.** The compiler no longer adds a second "s" to
    author text that is already third person ("swings and misses"), and it
    keeps trailing punctuation ("grapples, closing in").
43. **API contract.** `result.data` keys are stable for 0.1.x, additive
    only (`docs/AGENTS.md`, `tests/test_api_contract.py`).
44. **MCRF support (owner request, 2026-11-22).** Opt-in with a new key,
    `FIDELITY: mcrf | count: N`, rather than `RULES: mcrf-standard`:
    `RULES` is free text, while a dedicated key can be validated
    (`AVPL-L120` for unknown modes) and carries the optional count. The
    compact directive is the default and is AVPL's own positive wording
    (no "do not"), because F11 showed named negatives can backfire;
    `mcrf-full` inserts Section 2 verbatim and is left to the cap rules
    (it fails `AVPL-L137` on the 4,096 video cap and fits the 8,000
    stills cap). The roster comes from `CHARACTERS` in order, else the
    clip's `@ids`; `signature` (string or list) and `scale` are new
    optional character fields. `--mcrf-stage` is stills-only
    (`AVPL-U008` otherwise) and turns MCRF on by itself. The look-alike
    rule (`AVPL-L145`, heuristic) uses word overlap of 60% or more in
    label plus look, or a shared prop from a short list, unless the two
    signatures differ by at least two words. The stated-count rule
    (`AVPL-L146`) reads `count:` or a "four crew members" phrase in
    `SUBJECT` / `START`. The original text lives in `docs/third-party/`
    with its own terms; it is never described as a guarantee.

45. **Seedance camera vocabulary (owner request, 2026-11-26).** Merge the
    reviewed camera-move draft into the live vocab: 19 new `camera_moves`
    terms and `fisheye` in `lens`. New angle/composition terms go in a
    new `angles` group, not `shot_sizes`. Combined moves use a
    hyphenated id (`arc-rise`, `dutch-push`) and a `components` list of
    the camera-move ids they combine; `AVPL-L102` counts the compound
    as one named move and still errors if the components are named as
    separate moves. `ground-level-walk` and `pov-walk` stay their own
    terms, with a `related` see-also link to `tracking` (and the reverse
    on `tracking`). `related` is a schema field on every vocab term;
    `components` is only valid on `camera_moves`. ja/zh on the new terms
    are left blank pending native review (TODO in notes). No extra copy
    was made for a downstream tool that already uses this toolkit. The
    upstream Seedance template `STORY03-TheGap` appears to duplicate
    `STORY02-DiveToShutter` (same title and synopsis in the source
    README) and is not a vocab term; it is flagged in `docs/SOURCES.md`.

46. **Layer-plan order is back-to-front (A9a, owner approval 2026-12-04).**
    `LAYERS` and `SPLIT` list parts back-to-front: the first name is
    painted first and is the farthest back; the last name sits in front
    (`docs/SPEC.md` §4.8). The credited sources (R12, R15) list parts
    front-to-back; AVPL states its own direction once so the two are
    never mixed. The owner approved keeping back-to-front on 2026-12-04.
    No language or golden change.

47. **Motion specificity is a configuration (0.1.0.dev7).** Grok Imagine
    follows motion more reliably from loose keyword-style prompts than from
    step-by-step choreography (owner request 2026-12-06; matches what we
    saw on our own test clips, and a public note on overdirecting
    motion). Levels: `loose` (subject, action, mood, camera), `guided`
    (one start beat and one end beat), `choreographed` (full timing and
    steps). Grok Imagine video profiles default to `loose`; Kling
    reference defaults to `choreographed` (it handles directed motion and
    reference video better). Stills omit the field. Overrides: clip,
    scene, header, project, config, then profile. A video profile with no
    field still compiles at `choreographed` so third-party profiles do not
    shrink. Lint `AVPL-L154` counts only free-prose motion (not the
    structured timing / contact / end fields), so ordinary examples stay
    clean at loose. Build goldens for Grok video examples change because
    the compiler now trims to loose; still goldens do not.

## Release pass, 2026-12-09 (`0.1.0`)

48. **Unknown pose and garment-length terms get a hint, not a rule.**
    `AVPL-L156` ReferenceTermUnknown is `info` severity and reads only text
    the author marked (`pose: ...`, `hem: ...`, `skirt length: ...`), so
    ordinary prose can never raise it, and it never fails a run. There is no
    `--strict` option in AVPL, so nothing escalates it. Owner decision.

49. **`tests/goldens/build` is `tests/goldens/compiled`.** A folder named
    `build` is wiped by some tooling. Contents are unchanged; the combined
    golden digest changes because it includes the path. Owner decision.

50. **`seiza` stays as an alias of `heel-sit`.** Owner decision.

51. **The motion-specificity work (dev7) is part of the release**, with no
    separate branch. Owner decision.

52. **Habit notes are approved and credited.** `docs/HABIT-NOTES.md` is no
    longer flagged for review; the source links are regular credits in
    `docs/REFERENCES.md` (habit-only, own words, nothing copied). Items 19
    and 20 are planned (they need batch 1 items 1 and 2); item 21 is on
    hold. Owner decision.

53. **MCRF is redistributed with its author's permission.** Cmdr. Gloval
    agreed (2026-12-09) that the text may be redistributed word for word,
    credited, under its own terms; it is removed on request.

54. **AVPL is community-maintained.** Contributions come in as fork or
    branch pull requests into `main`; one maintainer approval; a path to
    co-maintainer is in `GOVERNANCE.md`. The founder is the initial
    maintainer only.

