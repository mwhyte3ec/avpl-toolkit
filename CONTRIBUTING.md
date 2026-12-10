# Contributing to avpl-toolkit

Thank you for contributing to AVPL. This repository is designed so that most
additions are data files, not code. Please read `docs/SPEC.md` and this guide
before opening a change.

AVPL is meant to be **one shared repository that many people improve**, not
something forked a hundred times. If you find a gap or a bug, please fix it
here so everyone gets the fix. Upstreaming improvements is preferred over
long-lived forks.

## How a change gets in

1. **Open an issue first for anything big.** A new key, a lint or compile
   rule, a schema change, or a rewrite of existing wording should be
   discussed in an issue before you spend time on it. Small fixes and data
   additions do not need one.
2. **Work on a fork or a branch**, and open a pull request into `main`.
   Nobody pushes to `main` directly, including maintainers.
3. **Keep the pull request small and focused**: one idea per PR.
4. **Tests and `validate_data` must pass** (see the commands below), and every
   commit needs a DCO sign-off (`git commit -s`).
5. **Update the docs and `CHANGELOG.md`** for any visible change, and fill in
   the pull request checklist (`.github/pull_request_template.md`).
6. **A maintainer reviews it.** A pull request into `main` needs one
   maintainer approval (see `GOVERNANCE.md`).

### How strict is review

Early in the project reviews are fairly strict, within reason, so the data and
the language stay consistent.

- **Lighter review:** data-only and vocabulary changes (`vocab/*.toml`,
  `lang/*.toml`, `profiles/*.toml`, `data/*.toml`, examples, and docs). They
  still need valid data, a credit for any outside source, and passing tests.
- **Closer review:** changes to the lint, compile, parser, or schema code
  (`avpl/`, `schemas/`), and anything that changes a golden. A golden change
  is a behavior change, so explain it in the pull request.

### What must stay out

No canon (private story or character material), no personal paths, names,
emails, or secrets, and nothing copied from a source without a license that
allows it. Credit ideas in `docs/REFERENCES.md`; write them in your own words.
Generic public examples only.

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
python -m avpl validate-data            # or: python tools/validate_data.py
python -m unittest discover -s tests -v
python tools/regen_goldens.py --check   # goldens match the implementation
```

If a change alters lint, build, or explain output on purpose, run
`python tools/regen_goldens.py`, review every changed golden, and commit
the goldens with the change. Build-result goldens live in
`tests/goldens/compiled/` (compile output of each example), next to
`tests/goldens/explain/` and `examples/lint-fail/*.expected.json`.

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
Update `docs/MVP.md` if the approved implementation scope or release gate
changes. Record user-visible work in `CHANGELOG.md` under `[Unreleased]`.

## Versioning and release

This project follows [Semantic Versioning](https://semver.org/) and
[Keep a Changelog](https://keepachangelog.com/) (`CHANGELOG.md`). The
package version lives in two places and must match:

- `pyproject.toml` — `[project].version`
- `avpl/__init__.py` — `__version__`

The first release is `0.1.0`. Later work between releases uses a `.devN`
suffix. A tagged release uses a `vX.Y.Z` tag and a matching version with no
`.dev` suffix.

To cut a release (for example `v0.1.0`):

1. Confirm the release gate in `docs/MVP.md` is met (tests pass on
   Windows and Linux, a working example per feature, README quick
   start, agent guide).
2. Set the version in both `pyproject.toml` and `avpl/__init__.py` to
   the same `X.Y.Z`.
3. Move the `[Unreleased]` items in `CHANGELOG.md` into a new
   `[X.Y.Z] - YYYY-MM-DD` section, and leave an empty `[Unreleased]`
   heading for later work.
4. Commit with `git commit -s`.
5. Tag `vX.Y.Z` and push the commit and the tag. **Maintainers do
   tagging and publishing.** Contributors do not tag or push to `main`.

Repository visibility, branch protection, and collaborators are set by the
repository owner (see `GOVERNANCE.md`).
