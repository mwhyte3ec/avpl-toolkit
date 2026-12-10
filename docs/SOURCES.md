# Sources and attribution

Phase 0 vocabulary, profile capabilities, and example *patterns* were
extrapolated from official model documentation and from public prompt guides.
**Published prompts and long quotations are not copied into this repository.**
Examples in `examples/` are generic and paraphrased. Each influence below
notes what pattern was learned and is marked **paraphrased, not copied**.

If a claim about a model limit is not taken from an official document, the
matching profile field is marked `status = "unverified"`.

Source ids on vocab terms (`source = "..."`) refer to the short ids in the
tables below. A paper-style bibliography with licenses is in
`docs/REFERENCES.md`.

## Official model documentation

### xAI Grok Imagine stills

- **id:** `xai-image-prompt`
- **url:** https://docs.x.ai/developers/model-capabilities/images/prompting-guide
- **also:** https://docs.x.ai/developers/model-capabilities/images/generation
- **learned:** Lead a still prompt with the subject, then details, art
  direction, light, color, and composition. Name counts and materials. Say
  the thing you want to see; a long avoid-list is easy to ignore, so pair a
  constraint with the object that should be in the frame. Official quality
  and aspect-ratio settings for `grok-imagine-image-2.0` are taken from this
  guide. A prompt character cap was **not** published there (unverified
  budget in the stills profile). Whether a dedicated `negative_prompt`
  parameter is honored is **unverified**; the profile uses positive rewrites.
- **note:** paraphrased, not copied.

### xAI Grok Imagine video

- **id:** `xai-imagine-video-prompt`
- **url:** https://docs.x.ai/developers/model-capabilities/video/overview
- **also:** https://docs.x.ai/developers/model-capabilities/video/image-to-video
- **learned (published capabilities, as of the 2026-11-19 check):**
  `grok-imagine-video-1.5-lite` does text-to-video and image-to-video,
  duration 1–15 seconds, resolutions 480p / 720p / 1080p (1080p upscaled from
  720p on lite), first-frame image-to-video, no last-frame or mid-keyframe
  support, no reference-image pack on lite, native audio. The still becomes
  the first frame; the prompt describes what happens next. Aspect ratio for
  image-to-video follows the still.
- **note:** paraphrased, not copied. Capability table only; no long prompt
  examples from these pages were reproduced.

### OpenRouter, Grok Imagine Video 1.5 Lite

- **id:** `openrouter-lite`
- **url:** https://openrouter.ai/x-ai/grok-imagine-video-1.5-lite/llms.txt
- **also:** https://openrouter.ai/x-ai/grok-imagine-video-1.5-lite
- **learned:** The published request schema lists `frame_type` `first_frame`
  only. There is no `negative_prompt` field. Duration is an integer 1–15.
  Keys are described as an `Authorization: Bearer` header; this toolkit
  reads keys only from the environment and never writes them. Official
  example prompts on that page were **not** copied into `examples/`.
- **note:** paraphrased, not copied.

### Public Grok Imagine Video prompt guide (Replicate model card)

- **id:** `xai-imagine-video-prompt` (same family as the official video docs)
- **url:** https://replicate.com/xai/grok-imagine-video/readme
- **learned:** Structure a text-to-video prompt around subject, action,
  setting, camera, then lighting and mood, in natural sentences. For
  image-to-video, do not re-describe the still; name the motion, the camera,
  and the atmosphere, and be specific about intensity. The card states that
  negative prompts do not work and that you should describe what you want
  instead. It also lists common camera language (pan, tilt, zoom, dolly,
  tracking, orbit, aerial, handheld, slow push-in, static).
- **note:** paraphrased, not copied. Example prompts on that page were not
  pasted into this repo.

### Kling

- **id:** `kling-prompt-guide` / `kling-camera`
- **urls:**
  - https://kling.ai/quickstart/text-to-video-prompt-guide
  - https://kling.ai/blog/kling-ai-prompt-guide
  - https://kling.ai/quickstart/ai-camera-control-guide
  - https://kling.ai/document-api/api/usage-guide/kling-4-0.md
  - https://kling.ai/quickstart/kling-4-model-user-guide
- **learned:** A practical formula is subject, subject movement, scene, then
  camera language, lighting, and atmosphere. Prefer descriptive language over
  abstract mood words. Prefer saying what should be visible rather than a
  long negative list (Kling 4 also notes that "no subtitles" / "no background
  music" can be necessary because the model may add those). Timelines can be
  written as time segments. Camera language includes push-in, pull-out, pan,
  lateral moves, tracking, and orbit. This repo does not ship a Kling profile
  in Phase 0; the vocabulary still borrows that shared camera language.
- **note:** paraphrased, not copied.

### Runway

- **id:** `runway-camera-terms`
- **urls:**
  - https://help.runwayml.com/hc/en-us/articles/39789879462419-Gen-4-Video-Prompting-Guide
  - https://help.runwayml.com/hc/en-us/articles/47313504791059-Camera-Terms-Prompts-Examples
- **learned:** Start with essential motion, then add one element at a time
  (subject motion, camera motion, scene motion, style). Use positive wording.
  Camera terms distinguished here include pan, tilt, dolly, push in, pull
  back, truck, tracking, pedestal, crane/jib, orbit, arc, and zoom. A locked
  camera should be stated as motionless when the scene moves.
- **note:** paraphrased, not copied. Runway's sample prompt sentences were
  not reproduced.

### Google Veo

- **id:** `veo-best-practices` / `veo-camera-list`
- **urls:**
  - https://docs.cloud.google.com/vertex-ai/generative-ai/docs/video/best-practice
  - https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/video-gen-prompt-guide
  - https://deepmind.google/models/veo/prompt-guide/
  - https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1
- **learned:** For image-to-video, treat the source image as the first frame
  and prompt for motion only (camera, subject, environment). Do not
  re-describe the still. Camera motion alone is a reliable way to add
  dynamism. The camera-movement list used in vocab (static, pan, tilt, dolly,
  truck, pedestal, zoom, crane, aerial, handheld, whip pan, arc) follows this
  public terminology. A five-part stills-or-text formula of cinematography,
  subject, action, context, and style/ambiance informed the stills field
  order, alongside the xAI stills guide.
- **note:** paraphrased, not copied.

### Luma Dream Machine / Ray

- **id:** `luma-camera-motion`
- **urls:**
  - https://lumalabs.ai/learning-hub/how-to-use-camera-motion
  - https://lumalabs.ai/news/camera-motion-concepts
  - https://lumalabs.ai/changelog/camera-motion-concepts-launch
  - https://lumalabs.ai/learning-hub/dream-machine-how-to-generate-with-ray2
- **learned:** Camera moves can be named in natural language and, in some
  products, combined (for example pull out with tilt down). The public
  concept list includes crane, pan, orbit, push/pull, tilt, truck, roll,
  zoom, aerial, handheld, and dolly zoom. AVPL still defaults to **one**
  camera move per clip even when a target could accept a combination.
- **note:** paraphrased, not copied.

### Higgsfield camera lists

- **id:** `higgsfield-camera` / `higgsfield-cinema`
- **urls:**
  - https://higgsfield.ai/camera-controls
  - https://higgsfield.ai/blog/ai-video-camera-control
  - https://higgsfield.ai/blog/cinema-studio-4-0-complete-guide
- **learned:** A large preset list of cinematic moves (dolly, crane, pan,
  tilt, orbit, zoom, crash zoom, handheld, whip pan, and others). Several
  official Higgsfield pages advise choosing **one movement per shot** and
  also naming speed, direction, and where the move settles. Lighting preset
  names (practicals, contre-jour / backlight, and similar) informed lighting
  term aliases only.
- **note:** paraphrased, not copied. Third-party "copy this prompt" lists
  were not used as examples.

### Suno (stub profile only)

- **id:** `suno-stub`
- **urls:**
  - https://suno.com/making-a-song-101
  - https://help.suno.com/en/articles/2462273
- **learned:** Simple-mode songs are described in plain language (style,
  mood, subject, instrumentation, structure). Custom mode separates lyrics
  from a style field. Prompt-length caps and negative-style support remain
  **unverified** and must be filled from official docs before the profile is
  marked active. No Suno examples are included in Phase 0.
- **note:** paraphrased, not copied.

## Shared motion discipline

- **id:** `avpl-convention`
- **url:** (internal craft rules, not a public prompt guide)
- **learned:** One subject action and at most one camera move per clip;
  start frames at final quality; end frames made by editing the start;
  motion-only prompts when a still already carries the look; action clips
  about 3–5 s and atmosphere or slow camera about 5–10 s (working
  convention, unverified as a model cap); large transformations use before
  and after frames plus a cut or dissolve; crowds get per-group direction
  and staggered timing; start-frame-only models need a clear stopping pose;
  do not reverse one-direction motion as a fake loop; no billed batch
  without the operator's approval. These are encoded as lint IDs in
  `docs/SPEC.md`. No private story, album, or game canon was copied into
  the public examples or this note.

The Phase 0 revision added generic performance, crowd, light-state,
prop-contact, and assembly-transition terms, plus more specific camera
phrases (push-in with lens drift, arc left/right, tilt-up reveal, parallax
slide). Those terms are craft vocabulary, not excerpts from a new published
prompt guide. The first+last reference profile `grok-imagine-video-1.5` uses
the same official xAI video overview already listed above.

Lite video pricing was corrected on 2026-11-19 from the live OpenRouter
listing and observed jobs: **0.03 USD per generated second at 720p**, plus
**0.01 USD per first-frame image**, status **verified** for 720p only
(source: "OpenRouter pricing listing and observed jobs", checked 2026-11-19).
480p and 1080p rates are not verified and are not invented. The
`kling-v3.0-pro-reference` profile records one **observed** data point:
about 0.56 USD for a 5 s first+last clip (observed 2026-11-19). That is not
a published rate, and no per-second figure is claimed from it.

The built-in path (`grok-imagine-video-builtin`) has **no** official or
verified rate. On 2026-11-22 the owner set a **best guess**: 50% of the
cheapest Grok Imagine video rate recorded here, which is the lite 720p rate
above, giving 0.015 USD/s plus 0.005 USD per first frame. It is marked
`estimate_basis = "best_guess"` and `cost_estimate.confidence =
"best_guess"`; it is not a source-backed price (DECISIONS item 38).
- **note:** paraphrased, not copied.

The working character budgets (800 English / 300 Japanese / 300 Chinese) are
**unverified** and are not the hard stop. Model-family prompt caps in
`data/prompt-limits.toml` come from **the owner's prompt-limit chart,
2026-11-20, unverified**. Every family is recorded with `verified = false`.
Hard caps use the top of a chart range (Grok Imagine image 8000, Grok
Imagine video 4096, Kling video 5000, and the other families listed in
that file). A later lint step warns at 60% of the cap and hard-stops only
above it. No official OpenRouter or xAI character cap was found on the
pages listed above as of 2026-11-19; the chart figures must not be
described as published vendor limits until an official source is recorded.
A 2026-11-20 built-in Grok Imagine video field test followed 568–666
English characters with no sign of truncation (not a limit test).

## Third-party protocols

### MCRF, Multi-Character Reference Fidelity Protocol v1.0, Community Edition

- **author:** Cmdr. Gloval.
- **source:** posted in the Prompting-general channel of "The Pod" Discord
  server, message ID `1554167223810261214`. There is no public URL; cite
  the message. Received 2026-11-21.
- **terms:** the author's Section 6: use, modify, and share for personal
  and commercial projects; never present it as a guarantee of consistency
  or as validated on every platform.
- **in this repo:** the verbatim text, with a header naming author, source,
  and terms, is `docs/third-party/MCRF-v1.0-community.md` (not covered by
  Apache-2.0; see `NOTICE`). `FIDELITY: mcrf-full` inserts its Section 2.
  The compact directive, stage lines, and review checklist in
  `avpl/mcrf.py` are AVPL's own adapted wording (Sections 2, 3, 5, and 10).
- **status:** a community protocol. Not field-tested by this project on
  any target. It helps structure multi-character prompts; it does not
  guarantee consistency.

## Field tests

A single-run field test of built-in Grok Imagine video (start frame
only, 720p, 2026-11-20) is written up in `docs/FINDINGS-2026-11-20.md`.
Six AVPL clips and two plain-English controls were hand-compiled, with
a later second test set (music video tests) and an F11 wording retest.
The findings are proposed for Phase 1 (F13 is a Phase 2 candidate) and
do not change Phase 0 profiles or lint IDs. Public write-up only; no
clips, stills, or private canon are in this repository.

Working conventions for a future Suno profile (Custom mode style and
lyrics boxes, section tags, and a no-artist-names rule) are recorded
in `docs/SUNO-FIELD-NOTES-2026-11-20.md`. Those notes are practice
observations, **unverified**, and out of MVP scope (see `docs/MVP.md`).
They do not change `profiles/suno.toml`.


### Sirio Berati, AI filmmaking camera control (Seedance 2.5 templates)

- **id:** `seedance-2-5-berati`
- **url:** https://github.com/sirioberati/ai-filmmaking-camera-control-seedance-2-5
- **commit checked:** `602aa2348b0ae67589ce533fff571adced724811` (7 November 2026)
- **licence:** MIT, Copyright (c) 2026 Sirio Berati, covering the code,
  prompts, notes, and pill blockout clips. Film names in the upstream
  "famous shot" notes are trademarks of their owners. Some example
  videos show a person's likeness; that likeness is not licensed here.
- **learned:** A larger set of named cinematic camera moves, plus
  angle/height/composition terms, mapped onto AVPL's existing CAMERA
  line (one named move, qualitative lens language). Combined moves are
  written as one hyphenated term with a `components` list. Prompt
  wording was paraphrased into model-agnostic phrases; Seedance and
  Tein syntax was not copied. Pill clips and preview GIFs were not
  added to this repository (link to the upstream templates instead).
- **note:** paraphrased, not copied. The upstream template
  `STORY03-TheGap` reuses the `STORY02-DiveToShutter` title, synopsis,
  and README body (comments still say STORY02). Treat it as an
  unverified duplicate until the source repo publishes a distinct shot
  list; it is not an AVPL vocab term.

### Layer plans and asset provenance (A9a, proposals 14 to 17)

Added in 0.1.0.dev5. These three ids are the sources of the `layers` vocab
group and of the `LAYERS`, `SPLIT` and `PROVENANCE` keys (`docs/SPEC.md`
§4.8). Full bibliography entries, with licenses, are in `docs/REFERENCES.md`.
Only ideas were used, **paraphrased, not copied**: no code, weights, data,
images or prompts.

- **id:** `ming-design-layer`
- **url:** https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer
- **licence:** MIT (inclusionAI). Reference R12.
- **learned:** A character can be split into semantic parts kept in a
  front-to-back occlusion order for 2D animation. AVPL keeps the idea and
  fixes its own direction, back-to-front.

- **id:** `studioyebisu-fquant`
- **url:** https://huggingface.co/StudioYebisu-ship-it/Ming-Image-0.2-Design-Layer-FineQuant-ComfyUI/
- **licence:** MIT (carries the unmodified upstream license). Reference R15.
- **learned:** A rigging split of about a dozen named parts is common, and
  a part that needs more detail can be split again afterwards (the author's
  stated plan, not a verified workflow).

- **id:** `scenario-3d-collection`
- **url:** https://huggingface.co/datasets/scenario-labs/3d-collection
- **licence:** CC BY 4.0, credit "Scenario". Reference R16.
- **learned:** Keep an asset's input, prompt, model and exact settings with
  the asset. AVPL's `PROVENANCE` key does this in its own field names.


- **id:** `sodababyx-pose-charts`
- **urls:** https://x.com/sodababyx/status/2128630421609177305 ;
  https://x.com/sodababyx/status/2129632171463758070
- **licence:** no license, terms only, not images. Reference R17.
- **learned:** Front-view names for seated, kneeling, lying, and all-fours
  body poses, and for arm and torso variations that can combine with them.
  AVPL stores the names and its own short definitions; it does not store
  the chart images.

- **id:** `sodaladyx-garment-lengths`
- **urls:** https://x.com/sodaladyx/status/2129633218861367306 ;
  https://x.com/sodaladyx/status/2127897000968704280
- **licence:** no license, terms only, not images. Reference R18.
- **learned:** Dress and skirt hem-length names. Overlapping labels are
  merged (knee-length / on-knee, tea-length / tea, floor-length / full)
  and dress-only or skirt-only steps are kept distinct. AVPL stores the
  names and its own short definitions; it does not store the chart images.

Ideas 18 to 25 of the same batch came from unlicensed, non-commercial or
paid sources. They are credited as habit-only (own words, no content copied):
the habits are in `docs/HABIT-NOTES.md` and the links are in
`docs/REFERENCES.md`, section "Habit-only credits" (H18 to H25). Items 19 and
20 are planned (they depend on batch 1 items 1 and 2) and item 21 is on hold.

## Additional leads

This section is a placeholder for later published-prompt leads (official docs
or well-known creators' public breakdowns). New links should be added here
with: URL, what pattern was learned, and the note **paraphrased, not copied**.
Do not paste verbatim prompts into the repo. Extrapolate vocabulary and
structure into generic examples only.

| Date added | URL | Pattern learned | Note |
| --- | --- | --- | --- |
| 2026-11-21 | https://x.com/yohirakun/status/2124269603601645874 | A short neutral-light video character sheet (close-ups, side views, a top angle, and the character speaking so a voice can register) can be attached as a video reference on later shots. The post reports about 1.50 USD on Seedance 2.5 for that clip; that figure is the author's, not a verified AVPL rate. Proposed as F13 in `docs/FINDINGS-2026-11-20.md`. | paraphrased, not copied |
| _open_ |  |  | paraphrased, not copied |

When a lead changes a profile limit, set `status` to `published` only if the
page is official documentation; otherwise use `tested` (with a test note) or
`unverified`.
