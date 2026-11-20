# Contributing to avpl-toolkit

Thank you for contributing to AVPL. This repository is designed so that most
additions are data files, not code. Please read `docs/SPEC.md` and this guide
before opening a change.

## Developer Certificate of Origin

This project requires a [Developer Certificate of Origin](https://developercertificate.org/)
(DCO) sign-off on every commit. The sign-off certifies the statement below.
Add this line to each commit message, using your real name and email:

```
Signed-off-by: Jane Contributor <jane@example.com>
```

`git commit -s` adds the line for you.

### Developer Certificate of Origin, Version 1.1

```
Developer's Certificate of Origin 1.1

By making a contribution to this project, I certify that:

(a) The contribution was created in whole or in part by me and I
    have the right to submit it under the open source license
    indicated in the file; or

(b) The contribution is based upon previous work that, to the best
    of my knowledge, is covered under an appropriate open source
    license and I have the right under that license to submit that
    work with modifications, whether created in whole or in part
    by me, under the same open source license (unless I am
    permitted to submit under a different license), as indicated
    in the file; or

(c) The contribution was provided directly to me by some other
    person who certified (a), (b) or (c) and I have not modified
    it.

(d) I understand and agree that this project and the contribution
    are public and that a record of the contribution (including all
    personal information I submit with it, including my sign-off)
    is maintained indefinitely and may be redistributed consistent
    with this project or the open source license(s) involved.
```

## How to add data (no code change)

Anyone can add a model, a vocabulary term, a language phrase, a
prompt-limit family, or a project sheet by dropping a TOML file in the
right directory. Validate before you commit:

```bash
python tools/validate_data.py
python -m unittest discover -s tests -v
```

### Model profiles (`profiles/*.toml`)

Copy an existing profile, give it a new `id` (lowercase, digits, dots, and
hyphens), set `kind` to `still`, `video`, or `audio`, and fill `frames`,
`prompt`, `avoid`, and `limits`. Mark every limit `published`, `tested`, or
`unverified`. If a cap is not in an official document, it is `unverified` and
must say so in `note`. List official URLs in `sources`. Stub profiles (like
`suno`) use `status = "stub"` until those fields are confirmed.

### Prompt character caps (`data/prompt-limits.toml`)

Add a `[[families]]` table with `id`, `display_name`, `max_chars`,
`verified`, and `source`. Optional informational fields are
`effective_chars`, `recommended_chars`, `range_low_chars`, `warn_ratio`,
and `notes`. For a range, `max_chars` is the top of the range. Keep
`verified = false` until an official vendor cap is recorded. A profile
that uses the family sets `[prompt].limit_ref` to that `id` and
`[prompt].max_chars` to the same cap, plus `warn_ratio = 0.6` unless a
different fraction is justified. Config may lower a cap, never raise it.

### Vocabulary (`vocab/*.toml`)

Add a `[[terms]]` table with `id`, `definition`, and `en`. `ja`, `zh`,
`aliases`, and `source` are optional but encouraged. `source` is a short id
that must be explained in `docs/SOURCES.md`. Do not invent numeric lens or
camera values. If you add a Japanese or Chinese rendering, treat it as starter
wording until a native review lands.

### Language tables (`lang/*.toml`)

Phrase tables map connective templates and vocab ids. Keep
`status = "starter"` and `needs_native_review = true` until a native speaker
has reviewed the file. Template placeholders use `{curly}` names. Do not claim
that a shorter ja/zh rendering will beat English; that is unverified and must
be judged on clips.

### Project sheets (`examples/projects/` or a local `projects/` directory)

A sheet may list `[[characters]]` (`id`, `name`, `look`, `never`), `[[sets]]`
(`id`, `look`, `constants`), and `[canon].rules`. Public examples in this
repo must stay generic. Keep private canon in a local `projects/` directory
that is not committed (the repo `.gitignore` should list `/projects/` for
repo-root private sheets only, so `examples/projects/` stays tracked).

## Public-repo rules

- No personal machine paths (home directories, drive letters, user folders).
- No secrets, tokens, or API keys. Keys belong only in environment variables
  and must never be written by the toolkit. A local `.env`, if used, stays
  untracked.
- No verbatim copies of published prompts. Paraphrase patterns into generic
  examples and record the influence in `docs/SOURCES.md` with a URL and the
  note "paraphrased, not copied".
- Generic examples only in the published tree. Do not add private story,
  album, or game canon.

## Code changes (later phases)

When parser, lint, or compile code is added:

- Python 3.12 compatible, standard library only, unless a later proposal
  agrees otherwise.
- Public API lives in `avpl.api` and stays JSON-serializable.
- Error codes are stable IDs from `docs/error-codes.json`. Do not reuse a
  code for a different meaning.
- The CLI (`avpl`) is a non-interactive wrapper: JSON on non-TTY stdout,
  documented exit codes, no prompts.
- Golden tests for CLI JSON and for `examples/lint-fail/*.expected.json`
  must be updated in the same change as any intentional output shift.
- Use `pathlib` / `os.path` only; the tree must work on Windows and Linux.

## Documentation

Update `docs/SPEC.md` when you change grammar or lint rules. Update
`docs/SOURCES.md` when a vocab term or profile limit is drawn from a new
source. Keep `docs/AGENTS.md` and `llms.txt` in sync with CLI and API shapes.
