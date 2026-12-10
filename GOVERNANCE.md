# Governance

AVPL was started by Malchome. It is meant to be **community-maintained**: one
shared repository that many people improve. The founder is the initial
maintainer, with no special role beyond that, and can step back as
co-maintainers take over.

## Maintainers

- **Initial maintainer:** Malchome, as the repository owner.
- The maintainer list lives in `.github/CODEOWNERS`. A change to that file is
  a pull request like any other and needs maintainer approval.

## How a change is merged

- Changes come in as fork or branch pull requests into `main`. Nobody pushes
  to `main` directly.
- A pull request into `main` needs **one maintainer approval**, plus passing
  tests and `validate_data`, and DCO sign-off on every commit
  (see `CONTRIBUTING.md`).
- Once there are **two or more maintainers**, a maintainer's own pull request
  needs approval from a different maintainer.
- Data-only and vocabulary changes get a lighter review than changes to the
  lint, compile, or schema code.

## Becoming a co-maintainer

1. Send several good pull requests that are merged: small, tested, credited,
   and in line with the design rules in the README.
2. Take part in reviews and issues in a helpful, careful way.
3. A current maintainer invites you, with the agreement of the other
   maintainers if there are any. Accepting adds you to `.github/CODEOWNERS`
   and gives you review and merge rights.

A maintainer who wants to step back can say so in an issue and is removed from
the list. Co-maintainers can then carry on without the founder.

## Decisions

Design and policy decisions are recorded in `docs/DECISIONS.md` with the date
and the reason, so they can be found later and revisited by pull request.
Substantial changes start as an issue.

## Credit, licensing, and removal

Contributions are under the Apache License 2.0 with DCO sign-off. Third-party
material is credited in `docs/REFERENCES.md` and `NOTICE`. If the author of
credited material asks for it to be removed, a maintainer removes it.
