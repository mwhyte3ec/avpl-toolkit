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
6. **No usable pricing means no `cost_estimate`.** The built-in profile's
   pricing is `unverified` with no rate, so its estimate is omitted (not
   zero) and `--cap` cannot fire `AVPL-L132` on it.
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

11. **Data is read from a checkout.** The wheel ships only the `avpl`
    package; profiles, vocab, schemas, and lang tables are found via
    `--root`, `$AVPL_ROOT`, the source tree the package runs from, or the
    current directory and its parents. **Review:** bundling data as package
    resources is a possible v0.2 change.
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
    pricing tier and is not compiled. **Review.**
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
    and `ok` of every Phase 0 golden are unchanged. **Review** the diff.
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
    warning; `hidden_word_check = "error"` raises it.
30. **L129** is policy and is never emitted.

## Compile wording

31. **Lite gets the findings wording too** (anti-push, truck template,
    order-word stagger, facing, framing amounts), on the assumption that it
    is the same Grok Imagine video family. Its `supports_video_reference`
    is `unknown`. **Review:** the field test ran on the built-in path only.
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
    rewrite. **Review:** whether L138 should also check `never` items.
36. **Constant lens feel** on a motion-only target is omitted (the start
    still carries it) and listed under `omitted` in `explain`.
37. **`camera_creep_margin`** (0.15, observed once) is reported as an
    assembly note on the built-in profile only; nothing is cropped or
    rescaled by the toolkit.
