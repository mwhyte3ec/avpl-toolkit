# AVPL Image and Clip QA (generic)

A short, reusable checklist for reviewing generated stills and clips
against the prompt that produced them. It is not project-specific and
does not assume a particular studio, pipeline, or reviewer.

**Status:** starter checklist in this toolkit. Verdict identifiers are
also listed in `data/qa-verdicts.toml` (data only; the toolkit does not
open images, apply a verdict, or call a model).

**Audience:** anyone reviewing a generated still or clip — a person, or
any bot or other tool that can apply this list.

**Scope:** one still or clip at a time, after it has been generated from
a shared prompt (for example a compiled AVPL prompt, a look sheet, and a
per-scene line). It does not replace a look sheet or a character bible.

**Reviewer:** whoever is checking the still or clip. This checklist never
requires the reviewer to be a bot, and it never requires the reviewer to
be a person.

---

## Part A — Common checklist (every still)

These checks apply to every still, regardless of the prompt.

### A1. Anatomy (any subject that has a body)

- Hands and feet: correct number of fingers and toes; no melted, fused, or
  extra digits; no impossible joints.
- Limbs: no extra or missing arms or legs; no broken or inverted joints;
  proportions match the intended subject.
- Face: two eyes unless the prompt says otherwise; features aligned; no
  doubled or smeared mouth, nose, or ears.
- Hair and clothing: consistent with the prompt; no extra limbs or objects
  growing out of hair, fabric, or jewellery.

### A2. Musical instruments (when the prompt calls for one)

- The instrument is present, recognizable, and held in a playable way.
- Hands and posture match the instrument (no left-hand bowing on a
  right-handed instrument unless the prompt says so; no floating or
  backwards instruments).
- Distinctive parts are present (for a bowed string instrument: bow, body,
  neck, and pegs as the prompt requires).

### A3. Weapons, armour, and props (when the prompt calls for them)

- The named prop is present and held or worn as the prompt describes.
- No extra weapons or props that the prompt did not ask for.
- Hands grip the object; it is not floating or clipped through a limb
  unless the prompt says so.

### A4. Text, logos, and symbols

- No readable text, logos, or watermarks unless the prompt asked for them.
- If the prompt asked for a specific mark (a rune, a sigil, a letter), it
  is present and correct; otherwise it is absent.

### A5. Physics, light, and duplicates

- No cloned or extra figures that the prompt did not ask for.
- No impossible shadows or light sources that contradict the prompt's
  lighting.
- Reflections and mirrors match the scene (no extra figures in a
  reflection).
- The floor and ground plane are consistent (no floating figures unless
  the prompt says so).

### A6. Framing, crop, continuity, and look

- The shot size and crop match the prompt (close-up, mid, wide, and so
  on). Subject is not cut off at an unintended edge.
- If the still will be cropped to a centre square, the subject and any
  important props stay inside that square. Hands, faces, instruments, and
  titled objects should not sit only in a side panel that a square crop
  would drop.
- Continuity with earlier stills or clips in the same scene: wardrobe,
  hair, props, and palette stay consistent unless the prompt calls for a
  change.
- The look (palette, contrast, sharpness, grain) matches the look sheet
  or prompt. No sudden style drift.

---

## Part B — Prompt-specific checks (must-be-present / must-be-absent)

Build two short lists from the shared prompt, the look sheet, and the
per-scene line, then check the still against both.

**Must be present.** Everything the prompt required: subject, wardrobe,
props, pose, lighting, and setting. If the prompt named a distinctive
detail (a scar, a colour, a specific instrument, a named location), that
detail is visible.

**Must be absent.** Everything the prompt forbade, plus anything that
would break the look (anachronistic props, a second outfit, a logo, a
style that is not on the look sheet). If the prompt or look sheet lists
"never" or "avoid" items, those are on this list.

A compact way to write the two lists is:

```text
Must be present: <item>, <item>, <item>
Must be absent:  <item>, <item>, <item>
```

Then tick each item against the still.

### Example (generic illustration, not a required subject)

A still of a musician with a horsehead fiddle, mid shot, warm practical
light, no logos. A possible pair of lists:

```text
Must be present: musician, horsehead fiddle, mid shot, warm practical light
Must be absent:  logos, extra figures, modern street clothes
```

Replace those items with whatever the actual prompt required.

---

## Clip checks (when reviewing a video clip)

Everything in Part A and Part B still applies, plus:

- Motion matches the prompt (who moves, in which direction, how far, and
  when they stop). No extra movers.
- The first and last frames match the intended start and end (including a
  last-frame pin or loop, if the prompt called for one).
- Continuity inside the clip: wardrobe, props, and identity do not pop or
  morph unless the prompt called for a change.
- No sudden crop, jump, or style break mid-clip unless the prompt called
  for a cut or a transform.
- Audio is out of scope for this checklist unless the project asked for a
  picture-and-sound review. Generated audio and extra streams can be
  stripped or ignored when the review is picture-only.

---

## Verdicts

After Part A, Part B, and (for a clip) the clip checks, give one verdict.
The identifiers below are stable (`data/qa-verdicts.toml`).

| Verdict | Meaning |
| --- | --- |
| **PASS** | The still or clip is good enough to keep. Minor notes are allowed if they do not require a remake. |
| **FIX-LOCAL** | A small, local edit will do (a crop, a spot fix, a colour grade, stripping a logo). Do not remake the whole still or clip. |
| **REGENERATE** | The still or clip is not usable. Remake it from the same prompt, or from a lightly revised prompt if a specific failure is named. |
| **ASK** | The reviewer cannot decide. The issue needs a person (or the project owner) to judge. Use this rather than guessing. |

After two failed remakes of the same still or clip, stop and ask (default
remake cap). Do not keep regenerating in a loop.

---

## Compact result form

A reviewer can record a result in this shape (plain text is enough):

```text
File: <filename or id>
Verdict: PASS | FIX-LOCAL | REGENERATE | ASK
Part A fails: <none, or short list>
Must-be-present misses: <none, or short list>
Must-be-absent leaks: <none, or short list>
Clip notes: <n/a, or short list>
Notes: <optional>
Remake count: <0, 1, or 2>
Reviewer (person or bot id, or n/a):
Contact sheet: <path or n/a>
```
