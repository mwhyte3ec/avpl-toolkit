# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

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
