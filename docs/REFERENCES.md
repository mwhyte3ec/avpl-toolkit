# References

A short bibliography for ideas that AVPL adopted from published work. It is
separate from `docs/SOURCES.md`, which stays the short-id table that vocab
terms point at (`source = "..."`). A reference is added here **before** any
wording from it reaches vocab, examples or compiled prompts.

Rules for this file:

- Every idea is written in AVPL's own words. No code, weights, data, images,
  prompts or long quotes were copied from any entry below.
- Every idea is credited here with its link. Licensed sources (R12 to R16)
  are cited under their license. Public charts and posts with no license (R17,
  R18) are credited for **term names only**. Sources with no license, a
  non-commercial license, or a paid product's terms (H18 to H25) are credited
  as **habit-only**: the habit is written in AVPL's own words in
  `docs/HABIT-NOTES.md`, and no code, text, image, palette, name or catalog
  entry was copied.
- Entries marked **no license, terms only, not images** list only term names
  and a credit link. The drawings are not in this repository and must not be
  added.
- Dates are in America/Chicago. "Accessed" is the day the page was read.
  The license line was re-checked on the public page on 2026-12-04.

| Id | Short source id | Used for |
| --- | --- | --- |
| R12 | `ming-design-layer` | Layer plan, occlusion order (proposals 14, 16) |
| R15 | `studioyebisu-fquant` | Layer plan parts, coarse-then-split (proposals 14, 15, 16) |
| R16 | `scenario-3d-collection` | Asset provenance (proposal 17) |
| R17 | `sodababyx-pose-charts` | Pose term names only (not images) |
| R18 | `sodaladyx-garment-lengths` | Dress and skirt length term names only (not images) |

(The ids R12, R15 and R16 continue the numbering of the toolkit's research
notes, so a later batch can be cross-referenced without renumbering. R17
and R18 are term-name credits, not licensed adoptions.)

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

## R17. @sodababyx, front-view pose reference charts

- **Author:** @sodababyx on X.
- **Title:** Front View Pose Reference; Front View Pose Reference — Pt 2.
- **URLs:**
  https://x.com/sodababyx/status/2128630421609177305 (chart 1, body poses);
  https://x.com/sodababyx/status/2129632171463758070 (chart 2, arm and torso variations).
- **Accessed:** 7 December 2026.
- **License:** **no license, terms only, not images.** The charts are
  unlicensed public posts. AVPL records only the term names and this
  credit. The drawings are not in this repository and must not be added.
- **What AVPL took:** the nine body-pose names on chart 1 (side sit,
  forearm kneel, seated twist, lying knees up, wide kneel, prone rest,
  wide sit, on all fours, heel sit) and the nine arm and torso names on
  chart 2 (arms up, cross arms, one arm up, lean forward, hands together,
  arms behind, leg up, torso twist, lean down). Each term has a short
  definition in AVPL's own words in `vocab/poses.toml`.
- **Not used:** the chart images, any tracing or description of the
  figure drawings, and any pose not named on the charts.

## R18. @sodaladyx, dress-length and skirt-length charts

- **Author:** @sodaladyx on X.
- **Title:** Dress Lengths; Skirt Lengths.
- **URLs:**
  https://x.com/sodaladyx/status/2129633218861367306 (dress lengths);
  https://x.com/sodaladyx/status/2127897000968704280 (skirt lengths).
- **Accessed:** 7 December 2026.
- **License:** **no license, terms only, not images.** The charts are
  unlicensed public posts. AVPL records only the term names and this
  credit. The drawings are not in this repository and must not be added.
- **What AVPL took:** the dress-length names (mini, above knee, knee
  length, midi, tea length, maxi, floor length, high-low, train) and the
  skirt-length names (micro, above knee, on knee, below knee, midi, tea,
  maxi, full). Overlapping names are merged in `vocab/garment_lengths.toml`
  with differences noted in that file: dress "knee length" and skirt "on
  knee" are the same hem; dress "tea length" and skirt "tea" are the same
  step; dress "floor length (full length)" and skirt "full" are the same
  floor-level hem (a length, not a fullness cut). Micro and below-knee are
  skirt-only; mini, high-low, and train are dress-only.
- **Not used:** the chart images, any tracing or description of the
  figure drawings, and any length not named on the charts.

## Habit-only credits (H18 to H25)

Each entry is a link to the public post or page that gave AVPL the idea. All
were accessed on 3 December 2026. **Habit-only, own words, no content
copied.** Licenses are as stated by the sources; "none stated" means the page
gives no license. See `docs/HABIT-NOTES.md` for the habits themselves.

| Id | Credit and link | Terms | Habit |
| --- | --- | --- | --- |
| H18 | @dextune post; GladosAI "female-appearance-atlas" repository: https://x.com/dextune/status/2128519640657895821 ; https://github.com/GladosAI/female-appearance-atlas | Code MIT; catalog, prompts and images CC BY-NC 4.0 | Character look saved as one card (pattern only) |
| H19 | Lumitrix post (@Lumitri_x): https://x.com/Lumitri_x/status/2128526945134473329 | None stated | Reference sheet built in steps (planned; needs batch 1 item 1) |
| H20 | Same Lumitrix post | None stated | Two-pass review of a new sheet (planned; needs batch 1 item 2) |
| H21 | PixelLab paperdolls post (@PixelLabAI): https://x.com/PixelLabAI/status/2128489440708632803 | Paid product; its terms bar training other models on its output | Bare base plus gear slots (on hold) |
| H22 | Scenario Motion Loops page, via a post by @yuzzy_ai: https://x.com/yuzzy_ai/status/2128527567795769471 | None stated | Seamless loop from one clock (method only) |
| H23 | InkArtlab illustration post: https://x.com/InkArtlab/status/2128182908049412570 | None stated | Soft, filled things move volume when pressed |
| H24 | Smoke-palette poster set by @ercankeskinx: https://x.com/ercankeskinx/status/2128377442435744044 | None stated | Grade carried on a soft drifting texture |
| H25 | Cosmic-palette poster set by @Breajklo: https://x.com/Breajklo/status/2128468731324256663 | None stated | Grade per story beat, chained |

