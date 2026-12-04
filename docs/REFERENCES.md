# References

A short bibliography for ideas that AVPL adopted from published work. It is
separate from `docs/SOURCES.md`, which stays the short-id table that vocab
terms point at (`source = "..."`). A reference is added here **before** any
wording from it reaches vocab, examples or compiled prompts.

Rules for this file:

- Every idea is written in AVPL's own words. No code, weights, data, images,
  prompts or long quotes were copied from any entry below.
- Only entries whose license permits citing with credit appear here. Material
  that is unlicensed, "all rights reserved" or non-commercial (CC BY-NC) is
  **not** listed here; it is kept as a flagged habit-only note in
  `docs/HABIT-NOTES.md`, to be reviewed before any public release.
- Dates are in America/Chicago. "Accessed" is the day the page was read.
  The license line was re-checked on the public page on 2026-12-04.

| Id | Short source id | Used for |
| --- | --- | --- |
| R12 | `ming-design-layer` | Layer plan, occlusion order (proposals 14, 16) |
| R15 | `studioyebisu-fquant` | Layer plan parts, coarse-then-split (proposals 14, 15, 16) |
| R16 | `scenario-3d-collection` | Asset provenance (proposal 17) |

(The ids R12, R15 and R16 continue the numbering of the toolkit's research
notes, so a later batch can be cross-referenced without renumbering.)

## R12. inclusionAI, Ming-Image-0.2-Design-Layer

- **Author:** inclusionAI, model card on Hugging Face.
- **Title:** Ming-Image-0.2-Design-Layer.
- **URL:** https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer
- **Announced:** 2 December 2026 (social post by the authors).
- **Accessed:** 3 December 2026; license re-checked 4 December 2026.
- **License:** MIT.
- **What AVPL took:** the idea that a character can be separated into
  semantic parts kept in a **front-to-back occlusion order**, ready for 2D
  animation (proposals 14 and 16). Nothing was copied; AVPL fixes its own
  direction (back-to-front) and says so in `docs/SPEC.md` §4.8.
- **Not used:** the model, its weights, its inference code, its prompts.

## R15. StudioYebisu, Ming-Image-0.2-Design-Layer FineQuant ComfyUI pack

- **Author:** StudioYebisu (@studio_yebisu).
- **Title:** Ming-Image-0.2-Design-Layer, Stock ComfyUI and FineQuant Suite.
- **URL:** https://huggingface.co/StudioYebisu-ship-it/Ming-Image-0.2-Design-Layer-FineQuant-ComfyUI/
- **Posted:** 3 December 2026.
- **Accessed:** 3 December 2026; license re-checked 4 December 2026.
- **License:** MIT (the card states it ships the unmodified upstream MIT license).
- **What AVPL took:** the observation that a character split into about a
  dozen named parts (hair front and back, eyes, brows, mouth, head base,
  upper and lower clothing, arms, legs, background) is a common rigging
  layout (proposals 14 and 16), and the author's stated plan to split
  coarsely first and split a part again only where needed (proposal 15; the
  author's plan, not a verified workflow).
- **Not used:** workflows, quantized weights, the PNG-to-PSD script, the
  showcase files. The script's license would allow reuse with its notice;
  nothing was vendored.

## R16. Scenario, Scenario 3D Collection

- **Author:** Scenario (scenario-labs), dataset card on Hugging Face.
- **Title:** Scenario 3D Collection.
- **URL:** https://huggingface.co/datasets/scenario-labs/3d-collection
- **Posted:** 2 December 2026.
- **Accessed:** 3 December 2026; license re-checked 4 December 2026.
- **License:** CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
  Credit: "Scenario". Changes: AVPL adapts only the idea; it contains no
  data from the dataset.
- **What AVPL took:** the practice of keeping, next to every generated asset,
  its input, prompt, model and exact settings (proposal 17). Every row of the
  dataset carries those fields; AVPL's `PROVENANCE` key records the same kind
  of recipe in its own field names.
- **Not used:** any asset, row, preview or file from the dataset. Examples in
  other datasets from the same publisher have their own licenses.
