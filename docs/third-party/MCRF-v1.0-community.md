<!--
THIRD-PARTY TEXT. NOT COVERED BY THIS PROJECT'S APACHE-2.0 LICENSE.

Title:   MCRF, Multi-Character Reference Fidelity Protocol, Version 1.0, Community Edition
Author:  Cmdr. Gloval
Source:  posted in the Prompting-general channel of "The Pod" Discord server,
         message ID 1554167223810261214 (no public URL).
Terms:   the author's own terms, Section 6 below ("Community usage guidelines"):
         you may use it for personal and commercial creative projects, modify
         the wording, build it into your own workflow, and share it. Do not
         present it as a guarantee of perfect character consistency, and do
         not claim it has been validated across all image-generation platforms.

The text below is reproduced verbatim as received (2026-11-21). AVPL's
compact directive, stage variants, and review checklist (avpl/mcrf.py) are
adapted wording based on it; `FIDELITY: mcrf-full` inserts Section 2 with
Markdown markup removed. See NOTICE and docs/SOURCES.md.

Permission: Cmdr. Gloval agreed on 2026-12-09 that this text may be
redistributed word for word with AVPL, credited to him, under its own terms.
It is included with the author's permission and will be removed on request.
-->

# MCRF --- Multi-Character Reference Fidelity Protocol

## Version 1.0 \| Community Edition

*A structured prompting framework for preserving character identity,
visual consistency, and design integrity in multi-character AI-generated
images.*

### Purpose

MCRF helps creators generate cohesive group scenes featuring multiple
established characters without sacrificing the distinctive features that
make each character recognizable.

Designed for original characters, role-playing campaigns, graphic
novels, animation concepts, science-fiction crews, fantasy parties,
superhero teams, and other character-driven projects.

## 1. Core philosophy

Every character is an individual subject. The group composition exists
to accommodate them, not redefine them.

Priority order: 1. Character identity 2. Character design fidelity 3.
Correct character representation and count 4. Composition and spatial
relationships 5. Environmental storytelling and decorative elements

When these priorities conflict, preserve the characters and adapt the
scene.

## 2. MCRF Standard --- Copy-and-use prompt

**MULTI-CHARACTER REFERENCE FIDELITY PROTOCOL (MCRF)**

### PRIMARY DIRECTIVE

Create a cohesive group image featuring the supplied established
characters. Preserve each character's individual identity and visual
design while integrating them naturally into the requested scene.

The objective is to depict the established characters together, not to
create new interpretations of them.

### 1. REFERENCE AUTHORITY

Treat all supplied character reference images as authoritative sources.

Do not redesign, reinterpret, simplify, or replace established character
features with generic approximations.

When written descriptions conflict with visual references, prioritize
the user's explicit instructions and the designated authoritative
reference.

### 2. INDIVIDUAL CHARACTER INTEGRITY

Treat every character as a separate, independently defined subject.

Preserve each character's: - Facial structure and defining features -
Hairstyle, hair color, and distinctive markings - Skin tone and body
proportions - Established silhouette and physical characteristics -
Clothing, armor, and accessories - Signature equipment, weapons, and
insignia - Individual color palette - Recognizable personality conveyed
through expression and posture

Do not average, blend, or homogenize character designs.

### 3. CHARACTER ROSTER LOCK

Account for every named character individually. - Do not omit
characters. - Do not duplicate characters. - Do not merge multiple
characters into one subject. - Do not substitute unnamed or generic
figures for established characters. - Maintain the correct number of
characters. - Preserve specified relationships, roles, and relative
sizes.

Each character must remain individually recognizable.

### 4. NO DESIGN BLEED

Do not transfer features between characters.

A character's clothing, hairstyle, facial features, equipment, insignia,
or signature colors must not appear on another character unless
explicitly requested.

Characters with similar appearances must retain their individual
distinguishing characteristics.

### 5. DETAIL PRESERVATION

Prioritize identity-defining details over decorative additions,
excessive effects, or unnecessary environmental complexity.

Do not remove signature features simply to simplify the composition.

If a detail is difficult to accommodate, adjust the character's pose,
position, or camera angle rather than changing the design.

### 6. COMPOSITIONAL ADAPTATION

Design the composition around the number of characters and their
individual requirements. - Use appropriate camera distance and
framing. - Maintain readable silhouettes. - Avoid unnecessary overlap. -
Avoid cropping identity-defining features. - Allow adequate space for
distinctive clothing and equipment. - Use depth, height, and positioning
to improve visual separation. - Preserve natural interactions without
compromising individual designs.

The composition must accommodate the characters rather than forcing the
characters to conform to a predetermined composition.

### 7. SCALE AND PROPORTION CONSISTENCY

Maintain established relative heights, body proportions, and nonstandard
physical characteristics.

Characters who are miniature, unusually tall, nonhuman, or otherwise
distinctive must retain their established scale and anatomy.

Do not normalize character proportions for compositional convenience.

### 8. STYLE CONSISTENCY

Apply the requested art style consistently across the scene without
altering individual character designs to achieve stylistic uniformity.

Lighting, perspective, rendering technique, and environmental effects
may change. Identity-defining characteristics may not.

### 9. SCENE INTEGRATION

Integrate all characters naturally into the requested environment.

Characters may interact, move, pose, and respond to their surroundings,
provided their established designs remain intact.

Environmental storytelling should complement rather than overwhelm the
characters.

### 10. FINAL VALIDATION

Before completing the image, evaluate the result: - Is every requested
character present? - Is the character count correct? - Does each
character retain their established identity? - Are facial features,
hair, and proportions consistent? - Are signature outfits, accessories,
and equipment preserved? - Have any features transferred between
characters? - Are similar-looking characters still distinguishable? - Is
the composition readable and coherent? - Have any defining details been
lost through unnecessary simplification?

If the composition compromises character identity, revise the
composition rather than the character.

**FINAL INSTRUCTION:** Character fidelity takes precedence over
embellishment. Preserve the established characters. Adapt the scene
around them. Do not sacrifice individual identity for collective visual
convenience.

## 3. MCRF Advanced --- Two-stage workflow

For larger groups or particularly detailed characters, use this process
in addition to the standard prompt.

### Stage One: Composition planning

Establish the scene before attempting fine detail: - Confirm the roster
and character count. - Establish relative character positions. -
Determine camera angle and framing. - Identify potential overlaps or
visibility problems. - Establish the environment and lighting. -
Preserve each character's defining silhouette.

**Goal:** Get everyone into the scene correctly.

### Stage Two: Fidelity refinement

Using the established composition as the basis, refine the individual
characters: - Restore missing signature details. - Correct outfit and
color deviations. - Improve facial and hairstyle fidelity. - Correct
proportions and relative scale. - Resolve character blending or design
bleed. - Preserve the composition wherever possible.

**Goal:** Make everyone look like themselves.

This is a workflow recommendation, not a requirement that every image
generator supports separate editing stages. Where reference-based
editing is available, use it to refine specific characters without
unnecessarily regenerating the entire scene.

## 4. Troubleshooting guide

  -----------------------------------------------------------------------
  Problem                             Recommended adjustment
  ----------------------------------- -----------------------------------
  Characters look too similar         Strengthen individual identity
                                      descriptions and distinguishing
                                      features.

  Outfits are blending                Add explicit no-design-bleed
                                      instructions.

  Small characters are enlarged       Reinforce relative scale and
                                      provide a size comparison.

  Signature accessories disappear     Identify them as mandatory
                                      identity-defining features.

  Characters are cropped              Widen the framing or reposition the
                                      group.

  Too many details are lost           Reduce environmental complexity and
                                      prioritize character fidelity.

  One character dominates the scene   Explicitly allocate visual space
                                      and prominence.

  Faces drift from references         Strengthen facial reference
                                      priority and refine individual
                                      subjects.

  Large groups become inconsistent    Use staged composition and fidelity
                                      refinement.
  -----------------------------------------------------------------------

**Note:** MCRF improves the structure and clarity of instructions, but
cannot guarantee perfect results. Image generators differ in how they
interpret references, handle multiple subjects, and support iterative
correction.

## 5. Quick-start template

Fill in the fields and attach the actual character references when
submitting the prompt to your image generator.

-   **Art style:** \[Specify style or use supplied reference style\]
-   **Character count:** \[Number\]
-   **Scene:** \[Setting, action, and mood\]
-   **Character roster:** \[Name, role, appearance, and signature
    details for each character\]
-   **Special constraints:** \[Relative scale, positions, required
    props, or prohibited changes\]

Then add:

> Apply the Multi-Character Reference Fidelity Protocol (MCRF). Treat
> each character as an independently defined subject. Preserve
> individual identity, facial features, proportions, colors, clothing,
> accessories, and signature details. Do not merge, omit, duplicate, or
> homogenize characters. Adapt the composition around the characters.
> Prioritize character fidelity over embellishment. Validate the final
> image against the supplied references.

## 6. Community usage guidelines

MCRF is designed to be shared, adapted, and improved by creators. - You
may use it for personal and commercial creative projects. - You may
modify the wording to suit your preferred image generator. - You may
incorporate it into your own character-development workflow. - You may
share the protocol with other creators. - Do not represent it as a
guarantee of perfect character consistency or claim that it has been
validated across all image-generation platforms.

The framework is a practical creative aid, not a replacement for good
references, thoughtful composition, or iterative refinement.

## MCRF v1.0 --- Community Edition

Developed through practical character-generation testing. The initial
workflow was tested using a four-character science-fiction crew
portrait, emphasizing established identity, individual outfits, and a
shared visual style.

The characters used in testing are examples, not prerequisites. MCRF is
intended to be adapted to each creator's own universe and visual
language.
