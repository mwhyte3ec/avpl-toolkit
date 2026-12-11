# Case study: the Podmas lyric-video series

This case study follows how AVPL was used on a real series of short daily
lyric videos, called **Podmas**. Each day is a 15 to 30 second cozy anime
Christmas scene with one song, a few sung lines, and a small cast. The first
few days are the worked example; later days are used where they taught a
lesson. The example files are in
[`examples/case-study-podmas/`](../../examples/case-study-podmas/).

It is written for someone who has not used AVPL before. If you want the full
list of fields and rules, see [`docs/SPEC.md`](../SPEC.md). The practical
advice collected from the series is in
[`docs/USAGE-TIPS.md`](../USAGE-TIPS.md).

No images, video or audio are included here. Results are described in words.

## 1. What the series needed

Every day had the same shape:

- **A theme** for the day (day 1 was snow, day 2 decorations, day 3 a
  reindeer, day 4 a scarf, and so on).
- **A short song** of about 28 seconds: four sung lines plus the last line
  repeated as an outro.
- **The same characters and place** every day, so the series looks like one
  series: Holly (a girl in a long green fur coat and red scarf), Pudding
  (her black cat in a small Santa hat), and the lantern lane (a snowy
  village lane at dusk with strings of warm paper lanterns).
- **Picture and song cut together**, with no readable text inside the
  generated pictures. Day numbers and titles were added afterwards.

The main problem a lyric video has is **consistency**. If each clip is
generated on its own, the coat color, the hat, the lane or the light can
drift from shot to shot. AVPL helps by keeping the shared facts in one
project sheet and by turning a short, structured description of each shot
into a prompt that repeats those facts every time.

## 2. From the song to a shot plan

The song comes first, because it decides how long each shot can be.

1. **Write or pick the song.** Short lyrics worked best: four lines, with
   the last line repeated as an outro, gave a natural ending of about 28
   seconds.
2. **Analyse the audio** to find the downbeats (the first beat of each bar).
3. **Split the song into shot slots** at downbeats. With five shots, each
   slot was roughly 5 to 6 seconds long. Each slot lines up with a lyric
   line: the opener covers line 1, clips 1 to 3 cover lines 2 to 4, and the
   last clip covers the repeated outro line.
4. **Give each shot one beat** of the story, with one subject action and at
   most one camera move.

Day 1 was the pilot and tried three ways of making a day. See section 6.

## 3. The project sheet

The project sheet is a TOML file that holds everything that stays the same
across days. The case-study copy is
[`examples/case-study-podmas/podmas.toml`](../../examples/case-study-podmas/podmas.toml).
A character looks like this:

```toml
[[characters]]
id = "pudding"
name = "Pudding"
label = "the black cat in the Santa hat"
look = "A small glossy black cat wearing a little red Santa hat with a white pom-pom, bright green eyes."
never = [
  "the hat falling off => the red Santa hat stays on the cat's head",
  "a second cat => only the one black cat",
]
```

Why each part matters:

- **`id`** is how a document refers to the character: `@pudding`.
- **`label`** is what the compiler writes into the prompt instead of the
  name. Video models do not know who "Pudding" is, but "the black cat in the
  Santa hat" describes what should be on screen.
- **`look`** is the full description. `KEEP: @pudding.look` in a document
  asks the compiler to repeat it after "Keep:".
- **`never`** lists things that must not happen, each with a positive
  rewrite after `=>`. The compiler adds the positive half ("the red Santa
  hat stays on the cat's head") to every prompt that lists the character.
  Positive wording works better than "do not" for these models.

The sheet also holds the set (`lantern-lane`) with its **constants** (warm
lantern glow, no readable signs, the same lantern strings), series rules in
`[canon]`, and an **`[[assets]]`** list of approved start frames. When a clip
says `START: file=...`, AVPL warns (`AVPL-L131`) if that file is not listed
as approved, which is a useful check that you are starting from a frame you
have actually reviewed.

## 4. The start still

The first file for a day is a **still**: the master start frame. Its job is
to settle the look, light, composition and characters once, at final
quality. Later motion prompts then only describe movement and never restyle
the picture.

[`examples/case-study-podmas/d01-still.avpl`](../../examples/case-study-podmas/d01-still.avpl):

```text
KIND: still
TARGET: grok-imagine-still
PROJECT: podmas
SUBJECT: @holly stands on a snowy cobbled lane holding one cream-gloved hand out, with @pudding sitting beside her boots
DETAILS: cozy soft anime illustration, warm rosy cheeks, gentle smile; large soft snowflakes drift down at three depths, ...
SETTING: a snowy village lane at dusk with strings of warm paper lanterns overhead, ...
COMPOSITION: wide shot | eye-level | front view | 35mm-feel | ...
LIGHT: warm lantern glow against cool blue dusk, soft rim light on the fur coat and the snow
COLOR: forest green coat, red scarf and hat, gold lantern light, deep blue sky, white snow
KEEP: @holly.look | @pudding.look | no printed text or signs in the frame
AVOID: extra people => only @holly and @pudding in frame
```

Things to notice:

- `KIND: still` and `TARGET: grok-imagine-still` say this is a picture, not a
  clip.
- `SUBJECT`, `DETAILS`, `SETTING`, `COMPOSITION`, `LIGHT` and `COLOR` split
  the picture into parts that are easy to change one at a time.
- `@holly` and `@pudding` are replaced by their labels and looks from the
  sheet, so the look is written once and reused every day.

Build it from the repository root:

```text
python3 -m avpl build examples/case-study-podmas/d01-still.avpl --project examples/case-study-podmas/podmas.toml --text
```

The `--project` flag is needed because the sheet sits in the case-study
folder, not in `examples/projects/`. The result is one paragraph of about
1,700 characters that ends with the "Keep:" lines and the positive rewrites
from the sheet. The still compiled with no warnings.

The approved still then became the basis for the day's start frames. A local
parallax push-in (a slow 2.5D zoom made with ordinary image tools, not a
model) was used as a cheap opening shot, and its last frame became the start
frame of clip 1.

## 5. The clips

Each clip is a short video document. Day 1's assembled version used three
clips: clip 1 (a snowflake lands on Holly's glove), clip 2 (Pudding bats at
a flake) and clip 3 (the camera pulls back to the wide lane).

[`examples/case-study-podmas/d01-c1.avpl`](../../examples/case-study-podmas/d01-c1.avpl):

```text
KIND: video
TARGET: grok-imagine-video-builtin
DURATION: 4s
PROJECT: podmas
SET: lantern-lane
CHARACTERS: @holly, @pudding
FRAME: camera POV
START: file=d01-par-end.png | @holly in her green fur coat holds one gloved hand out under the snowfall, @pudding sits beside her boots, lantern lane at dusk
END: stopping pose | @holly looking down at a snowflake resting on her glove, soft smile, still facing the camera
MOVER 1: @holly | look-down | she lowers her gaze to her open palm as a flake lands on it | small head tilt | 0.0-2.5s soft, ease-out | end: head tilted down at the glove, smiling, still facing the camera
CAMERA: static | locked medium shot, does not move or zoom | none | hold
HOLD: last 1.0s | @holly still, snow keeps falling softly
KEEP: @holly.look | @pudding.look | constant warm lantern glow
AVOID: extra people => only @holly and @pudding in frame
```

Reading it line by line:

- **`DURATION`**: how long the clip is. Short clips are easier to control.
- **`SET` and `CHARACTERS`**: which set and which characters from the sheet
  are in this clip. List **every** figure that is visible, because the
  compiler's figure count ("Exactly 2 figures in frame") follows this line.
- **`START`**: the start frame file and a short description of it. Here it
  is the last frame of the parallax opener.
- **`END`**: the stopping pose the clip should finish on. A clear ending
  gives the next clip a stable frame to start from.
- **`MOVER 1`**: the one action, written in parts separated by `|`: who
  moves, a verb from the vocabulary, what happens, how much, when, and how it
  ends.
- **`CAMERA`**: one camera move, or `static` for a locked shot.
- **`HOLD`**: the last second, kept nearly still.
- **`KEEP` and `AVOID`**: what must stay the same, and what must not appear.
  `AVOID` is written with a positive rewrite after `=>`, as in the sheet.

**Chaining.** Clip 2 starts from `d01-c1-end.png`, the last frame of clip 1,
and clip 3 starts from the last frame of clip 2. Starting each clip from the
end of the one before kept the coat, hat and lane stable across the day.
It is not perfect: each re-render softens the picture a little, and a pose
can drift (in clip 2 the cat ended standing with a paw on Holly's coat
instead of sitting again).

## 6. Build and explain

Build a clip the same way as the still:

```text
python3 -m avpl build examples/case-study-podmas/d01-c1.avpl --project examples/case-study-podmas/podmas.toml --text
```

The compiled prompt for clip 1 begins:

```text
The girl in the green fur coat looks down, she lowers her gaze to her open palm as a flake lands on it, small head tilt, soft, ease out. The camera does not move or zoom; subjects stay the same size in frame. End on a held stopping pose: ...
```

and continues with the "Keep:" lines, the set constants, the never-rule
rewrites, "Exactly 2 figures in frame, no new people." and the identity
lines. All four example files compile with **0 errors and 0 warnings**.

To see **why** each sentence is there, use `explain`:

```text
python3 -m avpl explain examples/case-study-podmas/d01-c1.avpl --project examples/case-study-podmas/podmas.toml --text
```

```text
  The camera does not move or zoom; subjects stay the same size in frame.
      <- CAMERA@14; rules: compile.camera, F2.anti-push
  Keep the set constant: warm lantern glow, constant brightness; no readable signs or text; the same lantern strings, same positions.
      <- SET@8, sets.lantern-lane.constants; rules: project.set-constants
  The red Santa hat stays on the cat's head.
      <- CHARACTERS@9, characters.pudding.never; rules: F7.never-hold
  Only the girl in the green fur coat and the black cat in the Santa hat in frame.
      <- AVOID@17; rules: avoid.positive_rewrite
```

Each compiled sentence is followed by the document line (for example
`CAMERA@14`, line 14) or the sheet entry it came from, and the compile rule
that produced it. This is the quickest way to learn what AVPL adds on its
own, and to find where an unwanted sentence comes from.

`lint` checks a document without compiling it:

```text
python3 -m avpl lint examples/case-study-podmas/d01-c1.avpl --project examples/case-study-podmas/podmas.toml
```

## 7. What came back on day 1, and what changed

Day 1 compared three approaches:

| | A: assembled | B: all-in-one | C: song, then beat-cut |
|---|---|---|---|
| How | Parallax opener plus three chained clips, joined with crossfades, captions on screen | One 15 s clip from the start still, with the lyrics written into the prompt | A separate song, audio analysis for downbeats, clips cut to the bars |
| Sung vocal | No (captions only) | Yes, but the last line was mis-sung | Yes, from the song |
| Continuity | Good, with some drift between chained clips | Best: one shot, no seams | Good, with chaining |
| Shot variety | Several shots | One shot and one camera move | Several shots |

What the comparison taught:

- **A** gave the most control over each shot, and a bad shot could be
  redone on its own. But the clips had only faint ambient sound, the ambient
  sound changed at each cut, and there was no sung vocal.
- **B** sang the lyrics and had the best continuity, but timing was loose
  (the actions and the pull-back happened earlier than the time windows in
  the document), the first frame was reframed closer than the start still,
  and a mis-sung line meant redoing the whole clip.
- **C** kept the control of A and added a proper song. The picture is cut to
  the song's bars, so the clips do not need to carry audio. From day 2 on,
  the series used C.

Other changes after day 1:

- Clip 1's action (a snowflake landing on a glove) was too subtle to read in
  4 seconds. Later clips used clearer, single actions.
- One redundant sentence in clip 2's prompt, produced from its `AVOID` line,
  said "only the black cat", which contradicted the two-figure frame. It was
  removed by hand before sending.

## 8. Later days

- **Days 2, 4 and 7** settled into the plain routine: one final still, a
  parallax opener, four 6-second clips chained by last frame, cut to the
  song. Day 2 had one failure: the final wide shot invented a different
  street with red awnings.
- **Days 3, 4 and 6** used a picture-book look: the scene sits inside a
  decorative border of frosted silver filigree, holly, red ribbon, berries
  and icicles. A style reference image was used **for style only**, never as
  a start frame, and the border stayed stable through most clips.
- **Day 6** (snow angel) failed in version 1: the flat snow imprint grew
  raised 3D wings, and a soft halo of light became a floating ring. The
  remake described the imprint as flat and asked only for shimmer or glow,
  which fixed both.
- **Day 9** (snowman) is the cleanest full day in the C pipeline. It shows
  chaining clearly, and a story beat where Holly lifts Pudding's Santa hat
  and puts it on the snowman. That beat conflicts with the sheet's
  never-rule "the red Santa hat stays on the cat's head", so the rule's
  sentence had to be removed by hand from the clips after the transfer. A
  per-clip way to waive a rule would help here.
- **Day 9, clip 4** asked for the subjects to stay "at least 45% of the frame
  height". The model ignored that size floor; the fix was to ask for a small
  numeric zoom change instead (about 10% smaller).
- **Day 10**: the song ended loudly, cut off, even though its length looked
  normal. Checking the loudness of the last two seconds catches this.
- **Day 11**: on a picture-book day, a dolly-in pushed the border out of
  frame and made Holly very large. Redone with a locked camera and "the
  border stays fully visible", the border held.

## 9. Known compiler quirks seen in the series

These are worth knowing when you read a compiled prompt:

- **Stills get video wording.** The still prompt ends with "No new people;
  only the people already in the start frame" and "keeps the same wardrobe,
  garment length, and scale as in the start frame", which only make sense
  for a clip that has a start frame.
- **"Garment length" on animals.** The identity line says "garment length"
  even for the cat.
- **Roster wording from `AVOID`.** An `AVOID ... => only @id` line can
  produce a sentence naming one character in a frame that has two, as in
  day 1 clip 2.
- **`MOVER` text is split on commas.** In day 9 clip 2 the action "she
  presses on two coal eyes and a carrot nose, then unwinds her red scarf
  ..." lost everything after the comma, and the verb `wrap` is not in the
  vocabulary (`AVPL-L120`). Write one clause without commas, and prefer a
  vocabulary verb.
- **Names in free text.** Writing a character's name (instead of `@id`) in
  free text such as `DETAILS` triggers `AVPL-L135`.
- **No audio field yet.** The day 1 all-in-one document used an `AUDIO:`
  line for the sung lyrics. AVPL 0.1.0 does not know that key
  (`AVPL-L128`) and does not compile it, so the audio sentence was added to
  the prompt by hand.

## 10. Try it yourself

From the repository root:

```text
python3 -m avpl lint    examples/case-study-podmas/d01-still.avpl --project examples/case-study-podmas/podmas.toml
python3 -m avpl build   examples/case-study-podmas/d01-c1.avpl    --project examples/case-study-podmas/podmas.toml --text
python3 -m avpl explain examples/case-study-podmas/d01-c3.avpl    --project examples/case-study-podmas/podmas.toml --text
```

Then change one thing at a time, for example the `CAMERA` line or one
`KEEP` item, and run `explain` again to see which sentence changed.

See [`docs/USAGE-TIPS.md`](../USAGE-TIPS.md) for the practical tips.
