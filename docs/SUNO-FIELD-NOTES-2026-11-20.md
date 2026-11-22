# Suno field notes (2026-11-20)

> **Proposed input for a future Suno profile.** This note does not change
> the Phase 0 `profiles/suno.toml` stub, the schemas, or lint IDs. It
> records the working conventions a lyric-writing workflow has used across
> many Suno Custom-mode songs. These conventions come from practice, not
> official docs. Any limits or tag behavior here are **unverified** and
> must be checked against official Suno docs before the profile goes active.

Public text only. The examples are generic stand-ins, with no song titles,
lyrics, personal paths, or canon names copied from private work.

## 1. Two-field shape (Custom mode)

Every song is handed off as two separate pieces of text:

1. **Style box:** one line of comma-separated sound descriptors.
2. **Lyrics box:** sectioned lyrics with bracketed meta tags.

A credit line is kept with the source file but is **not pasted** into
Suno. Neither is the title, which goes in Suno's own title field.

Proposed profile shape: `form = "style+lyrics"` (two outputs) instead of
the current single `form = "lyrics"`.

## 2. Style box conventions

Order that has worked well, from most to least important:

1. Genre and era (e.g. `80s arena rock`, `symphonic metal`, `early-90s rave techno`)
2. Fusion or flavor (e.g. `fused with folk metal`, `baroque pipe organ undertones`)
3. Key instruments, named plainly, with a short gloss for unusual ones
   (e.g. `horsehead fiddle (morin khuur)`)
4. Voices: range, timbre, gender, and role (e.g. `clean deep baritone verses`,
   `soaring tenor chorus`, `clear female alto on the bridge`)
5. Key and tempo (e.g. `D minor, 126 BPM`)
6. Mood words last (e.g. `determined, rising, triumphant`)

Rules followed:

- **No artist, band, or song names in the style box.** Describe the sound
  instead. A reference song may be recorded privately, but it never goes
  into the prompt. Proposed lint: warn when the style text matches a
  known-artist list (needs a data file; not defined here).
- **No lyric text in the style box,** and no style text in the lyrics box
  except inside bracketed tags.
- Use plain descriptive words, not production jargon the model may ignore.
- Length cap: unverified. Keep it to one line in practice.

## 3. Lyrics box conventions

Section tags, one per block, in square brackets:

```
[Intro: short sound description]
[Verse 1: Baritone]
[Pre-Chorus: Baritone, building]
[Chorus: Tenor + gang]
[Bridge]
[Breakdown: what drops out]
[Guitar Solo: short description]
[Final Chorus: voices, key up]
[Outro: short sound description]
[End]
```

Performance tags that have been used inside sections:

| Tag | Use |
| --- | --- |
| `[Verse 1: Baritone]` | Voice label after a colon assigns the singer for that block |
| `[Spoken: Bass, calm]` | A spoken line, with voice and delivery |
| `[Chant: ...]` / `[Call-Outs]` | Gang chants or announcer-style call-outs |
| `[Scream]` | A short screamed line |
| `[Silence]` | A deliberate gap before a hit |
| `[Key Change]` | A key lift, usually before the last chorus |
| `(Hey!)` | Parentheses inline mark backing or answer vocals |

Practice notes (single-workflow observations, unverified):

- Duets and multi-voice songs work best when **every block** names its
  voice, and the style box also lists all voices.
- Spoken lines are more reliable with their own tag than inline.
- Non-English lines can be mixed in; a separate romanization guide is
  kept in the source file, not pasted into Suno.
- Lyrics length cap: unverified.

## 4. Credit line (kept with the file, not pasted)

Pattern: `Written with AI assistance by <artist>.` followed by a
plain-words source note, such as "inspired by the energy of <a described
style>", and any fan-tribute or non-affiliation disclaimer. The credit
names no artist in the style box. It may say "inspired by the energy of"
a described sound.

## 5. Suggested future profile fields

- `form = "style+lyrics"` with two outputs: `style` and `lyrics`.
- `[style]`: descriptor order (section 2), `forbid_artist_names = true`.
- `[lyrics]`: known section tags and performance tags (section 3),
  `voice_label_syntax = "[Section: Voice]"`.
- `[limits]`: separate style and lyrics caps, both `status = "unverified"`
  until confirmed from official docs.
- `[credit]`: template kept outside the prompt output.
- A possible bridge for later phases: AVPL `CUE lyric=` lines could be
  matched against `[Section]` blocks so video clips land on lyric lines.

## 6. Open questions to confirm from official docs

- Exact character caps for style and lyrics fields.
- Which bracketed tags Suno officially documents, and which are
  community convention.
- Whether an exclude or negative style field exists in the current version.