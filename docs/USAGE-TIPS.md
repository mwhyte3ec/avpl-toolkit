# Practical tips

These tips come from making a real series of short lyric videos with AVPL
(see the [Podmas case study](case-studies/podmas.md)). They are habits for
writing documents and reviewing results. They are not rules that AVPL
enforces, and video models change, so treat them as starting points and
check your own results.

## Planning

1. **Start from the song.** Analyse the audio for downbeats and split the
   song into shot slots at those bars. The song decides how long each shot
   is, not the clip length. A 6-second clip can land in a slot of 5 to 7
   seconds; trim it, or slow it slightly and hold the last frame.
2. **Use the official theme list first.** If the series follows an event or
   a published list of daily themes, get that list before planning any day.
   Do not invent themes; they may not match.
3. **Treat automatic picks as provisional.** A song take chosen by duration
   or by an automatic check is only a suggestion. The author picks by ear.
4. **Check how the song ends.** A normal-looking length does not prove a
   natural ending. Measure the loudness of the last two seconds; a loud tail
   means the song was cut off. Ending the lyrics with an end marker, or
   adding a short audio fade in editing, helps.
5. **When a character cannot do the day's literal action, give it a pose
   that fits the character** instead of forcing the action.

## Start frames and stills

6. **Make the start still final quality.** Decide look, light and
   composition in the still. Motion prompts should describe movement only
   and never restyle the picture.
7. **Chain clips by last frame.** Use the last frame of one clip as the
   start frame of the next. This keeps characters on model across a day.
   Expect a little softening with each re-render, and check end poses.
8. **Use style references for style only.** Say that a reference is for
   style and is not a start frame, and list the details you want changed.
9. **Avoid a separate "reference" generation option** if your tool offers
   one and it gives weaker results than a normal start frame. A reviewed
   start frame is the most reliable way to control the look.

## Writing motion

10. **Keep motion prompts light.** One subject action and at most one camera
    move per clip. Over-directing the motion tends to make it choppy.
11. **Make the action readable.** A very subtle beat (a snowflake landing on
    a glove) can be lost in a short clip. Pick a clear, single action.
12. **End on a held stopping pose.** A stable ending gives the next clip a
    clean frame to start from and makes cuts easier.
13. **Ask for shimmer or glow, not opening or sweeping,** for wings, crowds,
    flames and lights. The model tends to animate wings a lot even with
    light prompts. Say that flat things stay flat (a snow imprint stays
    flat; a halo of light stays a soft glow).
14. **Keep lantern and fire light steady.** Ask for constant brightness; if
    a flame must move, it only sways gently.
15. **Keep all subjects in the start frame.** Say "all subjects present in
    the start frame" and "no figure rising from the snow" (or similar) so
    new figures do not appear.
16. **List every visible figure in `CHARACTERS`.** The compiled figure count
    follows that line.

## Camera and framing

17. **Lock the camera on framed shots.** On a picture-book shot with a
    decorative border, a push or dolly can move the border out of frame and
    make the subject too large. Use a locked camera and say the border stays
    fully visible. If you want a push, add a very small zoom (about 3%)
    locally in editing.
18. **For a pull-back, name the same set pieces and ask for medium-wide, not
    wide.** A wide final shot can invent a different street.
19. **Ask for a small numeric zoom change, not a size floor.** "Subjects
    stay at least 45% of the frame height" was ignored; "pull back very
    small, about 10% smaller" worked better.
20. **Resolution.** Higher resolution (720p) handles an overall mood well
    but can struggle with precise single shots. Built-in video output may
    come back at a slightly different size (for example 1280x704 instead of
    1280x720); scale and crop in editing if you need an exact size.

## Writing AVPL documents

21. **Write `MOVER` actions as one clause without commas.** The compiler
    splits mover text on commas, so the part after a comma can be lost.
22. **Prefer verbs from the vocabulary.** A verb that is not in the
    vocabulary gives a warning (`AVPL-L120`) and can read awkwardly.
23. **Use `@id` references, not names, in free text.** A character's name in
    `DETAILS` or similar triggers `AVPL-L135`.
24. **Read the compiled prompt before sending it.** Use `explain` to see
    where each sentence came from, and remove sentences that contradict the
    shot (for example a roster sentence naming one character in a two-figure
    frame, or a "hat stays on" rule in a clip where the hat is moved).
25. **Expect a duration warning on 6-second action clips.** `AVPL-L109`
    warns when an action clip is outside the 3 to 5 second convention. It is
    a warning, not an error; lyric-video slots are often about 6 seconds.

## Running and reviewing

26. **Do not start a generation while the step that writes its prompt file
    is still running.** Wait until the prompt file is fully written, then
    generate. Otherwise the generation can read a missing or partial file.
27. **Review with dense frame strips.** A strip with one frame every 4 to 6
    frames catches pose changes (such as wings opening) that a strip with
    one frame per second can hide. Crop and check the edges for added
    details.
28. **Redo only the bad shot.** With assembled clips, one weak clip can be
    regenerated without touching the others.
