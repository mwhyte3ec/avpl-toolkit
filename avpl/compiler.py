"""Compile a parsed clip into a model prompt (English only in the MVP).

Every output line records the source statements, findings rules, and vocab
ids that produced it, which is what `explain` reports.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .analysis import (
    ANTI_PUSH_RE,
    FACING_RE,
    REF_RE,
    description_fields,
    fmt_num,
    has_file,
    is_character_subject,
    parse_mover,
    parse_span,
    rewrite_parts,
    travel_side,
)
from .data import Project, Repo
from . import motion_specificity as motion_spec
from .errors import DataError
from .model import Clip, Document, Field, Statement
from . import layers, mcrf
from .staging import SIDE_PHRASES, moment_words, parse_entrance, subject_key, term_id

CAMERA_VERBS = {
    "push-in": "pushes in", "dolly-in": "dollies in", "dolly-out": "dollies out",
    "pull-back": "pulls back", "pan-left": "pans left", "pan-right": "pans right",
    "tilt-up": "tilts up", "tilt-down": "tilts down", "pedestal-up": "rises on a pedestal",
    "pedestal-down": "lowers on a pedestal", "tracking": "tracks", "orbit": "orbits",
    "arc": "arcs", "arc-left": "arcs left", "arc-right": "arcs right",
    "crane-up": "cranes up", "crane-down": "cranes down", "zoom-in": "zooms in",
    "zoom-out": "zooms out", "dolly-zoom": "does a dolly zoom",
    "aerial": "moves as an aerial shot", "handheld": "is handheld",
    "whip-pan": "whip-pans", "rack-focus": "racks focus", "roll": "rolls",
    "push-in-lens-drift": "pushes in with a slight lens drift",
    "tilt-up-reveal": "tilts up to reveal", "parallax-slide": "slides with parallax",
    "crash-zoom": "crash-zooms", "whip-tilt": "whip-tilts",
    "barrel-roll": "barrel-rolls", "pan-reveal": "pans to reveal",
    "arc-rise": "arcs and rises", "dutch-push": "pushes in on a dutch angle",
    "snorricam": "is body-mounted, snorricam-style",
    "bullet-time-orbit": "orbits in bullet time",
    "fall-drop": "drops with the fall", "fpv": "flies FPV",
    "drone-dive": "dives from the air", "drone-rise": "rises from the air",
    "through-doorway": "travels through the doorway",
    "fly-through": "flies through", "wipe-reveal": "wipes to reveal",
    "top-down-spiral": "spirals from above", "glambot": "drops in on a glambot path",
    "pov-walk": "walks as a point of view",
    "ground-level-walk": "tracks at ground level",
}
IN_MOVES = frozenset({"push-in", "dolly-in", "zoom-in", "push-in-lens-drift", "dutch-push", "crash-zoom", "glambot"})
OUT_MOVES = frozenset({"pull-back", "dolly-out", "zoom-out"})
TRUCK_MOVES = {"truck-left": "left", "truck-right": "right"}

FACE_HIDE_RE = re.compile(
    r"\b(from behind|rear[- ]facing|3/4[- ]back|three[- ]quarter(?:s)?[- ](?:rear|back)|"
    r"back[- ]view|viewed from the back|back to (?:the )?camera|"
    r"silhouette|faces?\s+(?:stay |are |stays )?(?:hidden|unreadable|covered)|"
    r"head turned away|away from (?:the )?camera|hair (?:covers|covering|hides))\b",
    re.I,
)
# Require a motion verb near cloth/hair words so a wardrobe "dark hair" lock
# does not suppress the micro-motion line.
SECONDARY_RE = re.compile(
    r"\b(?:hair|cloth|cloak|robe|dress|hem|linen).{0,40}\b(?:mov(?:e|es|ing)|drift|flutter|settle|sway|breeze|wind)\b"
    r"|\b(?:breath(?:e|ing)?|breeze|wind)\b",
    re.I,
)
SIZE_WORDS = (
    (re.compile(r"\b(?:small|slight|gentle|subtle|short|little)\b(?:\s+(?:approach|push(?:-in)?|move))?", re.I), 20),
    (re.compile(r"\b(?:modest|moderate|medium)\b(?:\s+(?:approach|push(?:-in)?|move))?", re.I), 40),
    (re.compile(r"\b(?:large|big|long|dramatic)\b(?:\s+(?:approach|push(?:-in)?|move))?", re.I), 100),
)
PREPOSITIONS = frozenset({
    "from", "toward", "towards", "to", "along", "across", "into", "onto", "through",
    "over", "under", "past", "around", "away", "up", "down", "back", "forward", "out",
    "in", "low", "high", "behind", "beside", "off", "out",
})
MOTION_GROUPS = ("motion_verbs", "performance", "prop_contact", "impact", "combat", "transforms",
                 "speed_ease", "light_states")


@dataclass
class Source:
    key: str
    line: int | None = None
    origin: str = "document"

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"origin": self.origin, "key": self.key}
        if self.line is not None:
            out["line"] = self.line
        return out


@dataclass
class Segment:
    text: str
    sources: list[Source]
    rules: list[str] = field(default_factory=list)
    vocab: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "sources": [s.to_dict() for s in self.sources],
            "rules": list(self.rules),
            "vocab": list(self.vocab),
        }


@dataclass
class ClipBuild:
    clip: int
    target: str
    kind: str
    segments: list[Segment] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    negative: list[str] = field(default_factory=list)
    rewrites: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[tuple[str, int]] = field(default_factory=list)
    frames: dict[str, Any] = field(default_factory=dict)
    duration: float | None = None
    scene: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def prompt(self) -> str:
        return " ".join(s.text for s in self.segments)

    @property
    def negative_prompt(self) -> str | None:
        return "; ".join(self.negative) if self.negative else None


def sentence(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip().rstrip(" ,;:")
    if not text:
        return ""
    if text[0].islower():
        text = text[0].upper() + text[1:]
    if text[-1] not in ".!?":
        text += "."
    return text


def third_person(verb: str, *, authored: bool = False) -> str:
    """Third-person singular of a verb; keeps trailing punctuation.

    authored=True means the word comes from the author's text, which may
    already be conjugated ("walks", "swings"); those are left alone.
    """
    m = re.match(r"^(.*?)([,.;:!?]*)$", verb)
    word, punct = (m.group(1), m.group(2)) if m else (verb, "")
    low = word.lower()
    if not low:
        return verb
    if authored and re.search(r"[^su]s$", low) and not low.endswith("ss"):
        return verb
    if low in {"be", "is"}:
        return "is" + punct
    if low == "have":
        return "has" + punct
    if re.search(r"[^aeiou]y$", low):
        return word[:-1] + "ies" + punct
    if re.search(r"(s|sh|ch|x|z|o)$", low):
        return word + "es" + punct
    return word + "s" + punct


def strip_parens(text: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", text).strip()


class Compiler:
    def __init__(self, repo: Repo, doc: Document, project: Project | None,
                 config: dict[str, Any] | None = None) -> None:
        self.repo = repo
        self.vocab = repo.vocab
        self.doc = doc
        self.project = project
        self.config = config or {}
        self.mcrf_stage: str | None = None  # build --mcrf-stage composition|refine (stills)
        self._motion_level: str | None = None

    # ------------------------------------------------------------------ refs
    def label(self, char: dict[str, Any]) -> str:
        if char.get("label"):
            return char["label"]
        look = char.get("look")
        if look:
            first = re.split(r"[,.;]", look, maxsplit=1)[0].strip()
            first = re.sub(r"^(?:A|An)\s+", "the ", first)
            if first:
                return first[0].lower() + first[1:]
        return char.get("name") or char["id"]

    def expand(self, text: str, cb: ClipBuild, line: int | None, *, still: bool = False) -> str:
        def repl(m: re.Match[str]) -> str:
            ident = m.group(1).lower()
            look = bool(m.group(2))
            if self.project is not None:
                char = self.project.character(ident)
                if char is not None:
                    if look and still and char.get("look"):
                        return char["look"].rstrip(".")
                    return self.label(char)
                item = self.project.set(ident)
                if item is not None:
                    name = item.get("name") or ident
                    return "the " + name[0].lower() + name[1:]
                raise DataError(
                    f"@{ident} (line {line}) is not a character or set on project sheet "
                    f"{self.project.id!r}.",
                    code="AVPL-D006", line=line,
                )
            cb.unresolved.append((ident, line or 0))
            return ident

        text = REF_RE.sub(repl, text)
        return re.sub(r"\s{2,}", " ", text).strip()

    def characters_in_clip(self, clip: Clip) -> list[tuple[dict[str, Any], Statement]]:
        if self.project is None:
            return []
        chars_stmt = clip.get("CHARACTERS")
        found: list[tuple[dict[str, Any], Statement]] = []
        seen: set[str] = set()
        if chars_stmt is not None:
            if chars_stmt.value.strip().lower() == "none":
                return []
            stmts = [chars_stmt]
        else:
            stmts = [s for s in clip.effective() if s.key in {
                "START", "MOVER", "END", "HOLD", "KEEP", "AVOID", "SUBJECT", "DETAILS",
                "STAGGER", "OFFSCREEN", "TRANSFORM", "ENTER", "EXIT"}]
        for stmt in stmts:
            for m in REF_RE.finditer(stmt.value):
                ident = m.group(1).lower()
                char = self.project.character(ident)
                if char is not None and ident not in seen:
                    seen.add(ident)
                    found.append((char, stmt))
        return found

    # ------------------------------------------------------------------ main
    def compile_clip(self, clip: Clip, profile: dict[str, Any]) -> ClipBuild:
        kind_stmt = clip.get("KIND")
        kind = (kind_stmt.value.strip().lower() if kind_stmt else profile.get("kind", "video"))
        cb = ClipBuild(clip=clip.index, target=profile["id"], kind=kind, scene=clip.scene)
        self._profile_for_avoid = profile
        resolved = motion_spec.resolve(clip, profile, project=self.project,
                                       config=self.config, doc=self.doc)
        cb.meta["motion_specificity"] = {
            "level": resolved["level"],
            "source": resolved["source"],
            "invalid": resolved["invalid"],
        }
        self._motion_level = resolved["level"]
        dur = clip.get("DURATION")
        if dur is not None:
            from .parser import parse_seconds

            cb.duration = parse_seconds(dur.value)
        start = clip.get("START")
        end = clip.get("END")
        cb.frames = {
            "first": start.attrs().get("file") if start else None,
            "last": end.attrs().get("file") if end else None,
            "mid": [
                {k: v for k, v in (("file", m.attrs().get("file")), ("at", m.attrs().get("at"))) if v}
                for m in clip.all("MID")
            ],
        }
        if kind == "still":
            self._compile_still(clip, profile, cb)
        else:
            self._compile_video(clip, profile, cb)
        self._assembly_notes(clip, profile, cb)
        return cb

    # ------------------------------------------------------------------ video
    def _compile_video(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        comp = profile.get("compile") or {}
        motion_only = bool((profile.get("lint") or {}).get("motion_only", True))
        start = clip.get("START")
        image_to_video = has_file(start)
        segs = cb.segments

        if not image_to_video:
            if start is not None:
                desc = ", ".join(f.text for f in description_fields(start))
                if desc:
                    segs.append(Segment(sentence(self.expand(desc, cb, start.line)),
                                        [Source("START", start.line)], ["compile.text-to-video-setup"]))
            style = clip.get("STYLE")
            if style is not None and style.value:
                segs.append(Segment(sentence(self.expand(style.value, cb, style.line)),
                                    [Source("STYLE", style.line)], ["compile.text-to-video-setup"]))

        movers = [parse_mover(s) for s in clip.movers()]
        stagger = clip.get("STAGGER")
        order_words = comp.get("stagger") == "order_words" and len(movers) > 1
        prefixes: dict[int, str] = {}
        if order_words:
            timed = sorted(
                range(len(movers)),
                key=lambda i: ((movers[i].span or (0.0, 0.0))[0], movers[i].stmt.number or 0),
            )
            prev_start: float | None = None
            for rank, i in enumerate(timed):
                st = (movers[i].span or (0.0, 0.0))[0]
                if rank == 0:
                    word = "first"
                elif prev_start is not None and st == prev_start:
                    word = "at the same time"
                elif rank == len(timed) - 1 and len(timed) >= 3:
                    word = "last"
                else:
                    word = "a beat later"
                prefixes[i] = word
                prev_start = st
            order = timed
        else:
            order = list(range(len(movers)))

        for stmt in clip.all("ENTER"):
            segs.append(self._entrance_segment(clip, stmt, cb))

        first_side: str | None = None
        for i in order:
            mp = movers[i]
            seg = self._mover_segment(mp, comp, cb, prefixes.get(i), order_words)
            if seg is not None:
                if order_words and stagger is not None:
                    seg.sources.append(Source("STAGGER", stagger.line))
                segs.append(seg)
            side = travel_side(mp.direction.text if mp.direction else None)
            if side and first_side is None and is_character_subject(mp.subject.text if mp.subject else None):
                first_side = side

        if stagger is not None:
            self._stagger_segments(stagger, order_words, cb)

        for stmt in clip.all("EXIT"):
            segs.append(self._entrance_segment(clip, stmt, cb))

        transform = clip.get("TRANSFORM")
        if transform is not None:
            segs.append(self._transform_segment(transform, cb))

        camera = clip.get("CAMERA")
        if camera is not None:
            seg = self._camera_segment(camera, comp, motion_only, cb)
            if seg is not None:
                segs.append(seg)

        if end_stmt := clip.get("END"):
            desc = ", ".join(f.text for f in description_fields(end_stmt))
            if desc:
                segs.append(Segment(
                    sentence("end on a held stopping pose: " + self.expand(desc, cb, end_stmt.line)),
                    [Source("END", end_stmt.line)], ["compile.stopping-pose"]))

        for hold in clip.all("HOLD"):
            seg = self._hold_segment(hold, cb)
            if seg is not None:
                segs.append(seg)

        self._mcrf(clip, cb, "video")
        self._holds(clip, cb, still=False, first_side=first_side)
        self._identity_lock(clip, profile, cb)
        self._face_hold(clip, profile, cb)
        self._loop_wording(clip, profile, cb)
        self._secondary_motion(clip, profile, cb)

    # ------------------------------------------------------------------ MCRF
    def mcrf_roster(self, clip: Clip) -> list[tuple[dict[str, Any], Statement]]:
        """Characters for the MCRF roster: the CHARACTERS list in order, else every @id in the clip."""
        chars_stmt = clip.get("CHARACTERS")
        if self.project is None:
            return []
        if chars_stmt is not None:
            out: list[tuple[dict[str, Any], Statement]] = []
            seen: set[str] = set()
            for m in REF_RE.finditer(chars_stmt.value):
                ident = m.group(1).lower()
                char = self.project.character(ident)
                if char is not None and ident not in seen:
                    seen.add(ident)
                    out.append((char, chars_stmt))
            return out
        return self.characters_in_clip(clip)

    def mcrf_mode(self, clip: Clip) -> tuple[str | None, int | None, Statement | None]:
        fid = clip.get("FIDELITY")
        if fid is None:
            return ("compact" if self.mcrf_stage else None), None, None
        mode, count, _ = mcrf.parse_fidelity(fid)
        if mode == "off":
            mode = None
        return mode, count, fid

    def _mcrf(self, clip: Clip, cb: ClipBuild, kind: str) -> None:
        mode, stated, fid = self.mcrf_mode(clip)
        if mode is None:
            return
        line = fid.line if fid is not None else None
        fid_src = [Source("FIDELITY", line)] if fid is not None else [Source("--mcrf-stage", None, "option")]
        roster = []
        entries = []
        sources = list(fid_src)
        for char, _stmt in self.mcrf_roster(clip):
            label = self.label(char)
            roster.append({"id": char["id"], "label": label, "signature": mcrf.signature_list(char),
                           "scale": char.get("scale")})
            entries.append(mcrf.roster_entry(char, label))
            for key in ("signature", "scale"):
                if char.get(key):
                    sources.append(Source(f"characters.{char['id']}.{key}", None, "project"))
        count = len(roster) if roster else stated
        if count:
            if entries:
                text = mcrf.roster_sentence(entries, kind)
            else:
                what = "image" if kind == "still" else "shot"
                text = (f"Roster lock: this {what} shows exactly {mcrf.number_word(count)} "
                        f"character{'s' if count != 1 else ''}, each once and as themselves.")
            cb.segments.append(Segment(text, sources, ["MCRF.roster-lock"]))
        if mode == "full":
            cb.segments.append(Segment(mcrf.full_text(self.repo.root), list(fid_src), ["MCRF.full"]))
        else:
            cb.segments.append(Segment(mcrf.compact_directive(kind), list(fid_src), ["MCRF.compact"]))
        stage = self.mcrf_stage if kind == "still" else None
        if stage:
            cb.segments.append(Segment(mcrf.stage_directive(stage), [Source("--mcrf-stage", None, "option")],
                                       [f"MCRF.stage-{stage}"]))
        cb.meta["mcrf"] = {
            "clip": clip.index, "mode": mode, "stage": stage, "count": count, "stated_count": stated,
            "roster": roster, "checklist": mcrf.checklist(roster, count or 0),
        }

    def offscreen_side(self, clip: Clip, subject: str) -> str | None:
        """Side from the latest OFFSCREEN line for this subject, in this clip or an earlier one."""
        key = subject_key(subject)
        side: str | None = None
        for other in self.doc.clips:
            if other.index > clip.index:
                break
            for off in other.all("OFFSCREEN"):
                fields = [f.without_attrs() for f in off.fields]
                if fields and subject_key(fields[0]) == key and len(fields) > 1:
                    m = re.search(r"(left|right)", fields[1], re.I)
                    if m:
                        side = "screen-" + m.group(1).lower()
        return side

    def _entrance_segment(self, clip: Clip, stmt: Statement, cb: ClipBuild) -> Segment:
        ent = parse_entrance(stmt, self.vocab)
        line = stmt.line
        subject = self.expand(ent.subject, cb, line) if ent.subject else "the subject"
        rules = ["A2.enter" if ent.kind == "ENTER" else "A2.exit"]
        side = ent.side
        if side is None and ent.kind == "ENTER" and ent.subject:
            side = self.offscreen_side(clip, ent.subject)
            if side is not None:
                rules.append("A2.enter-from-offscreen")
        if ent.stage_form:
            rules.append("A2.stage-direction-mapped")
        tid = term_id(ent)
        template = self.vocab.terms.get(tid, {}).get("en") or "{subject} " + (
            "enters frame {from_side}" if ent.kind == "ENTER" else "leaves frame {to_side}")
        from_p, at_p, to_p = SIDE_PHRASES.get(side or "", ("", "", ""))
        body = (template.replace("{subject}", subject).replace("{from_side}", from_p)
                .replace("{at_side}", at_p).replace("{to_side}", to_p))
        body = re.sub(r"\s{2,}", " ", body).strip().replace(" ,", ",")
        moment = moment_words(ent.at)
        text = f"{moment} {body}" if moment else body
        level = self._motion_level
        for detail in ent.details:
            detail_text = self.expand(detail, cb, line)
            if level in {"loose", "guided"}:
                detail_text = motion_spec.direction_for_level(detail_text, level)
                if not detail_text:
                    continue
            text += ", " + detail_text
        # ENTER/EXIT end: is a single completion state (and L142 requires it
        # for portal-like methods), not mover choreography. Keep it at every
        # level; trim only if the end wording itself is a then-chain.
        if ent.end:
            end_text = self.expand(ent.end, cb, line)
            if level in {"loose", "guided"}:
                end_text = motion_spec.direction_for_level(end_text, level)
            text += ", then " + end_text
        if level:
            rules.append(f"compile.motion-specificity-{level}")
        return Segment(sentence(text), [Source(stmt.path, line)], rules,
                       [tid] if tid in self.vocab.terms else [])

    def _render_action(self, text: str) -> tuple[str, list[str]]:
        term = self.vocab.lookup(text, MOTION_GROUPS)
        vocab_ids: list[str] = []
        if term is not None:
            vocab_ids.append(term["id"])
            use_en = norm_eq(text, term["en"]) or norm_eq(text, term["id"])
            base = term["en"] if use_en else text
            words = base.split(" ", 1)
            words[0] = third_person(words[0], authored=not use_en)
            return " ".join(words), vocab_ids
        first, _, rest = text.partition(" ")
        if self.vocab.lookup(first, MOTION_GROUPS) is not None and norm_eq(
            first, self.vocab.lookup(first, MOTION_GROUPS)["en"].split(" ")[0]
        ):
            vocab_ids.append(self.vocab.lookup(first, MOTION_GROUPS)["id"])
            return (third_person(first) + (" " + rest if rest else "")), vocab_ids
        for m in self.vocab.find(text, MOTION_GROUPS):
            vocab_ids.append(m.id)
        return text, vocab_ids

    def _pace(self, text: str) -> str:
        from .analysis import SPAN_RE

        rest = SPAN_RE.sub("", text)
        pieces = []
        for piece in re.split(r",", rest):
            piece = piece.strip()
            if not piece:
                continue
            term = self.vocab.lookup(piece, ["speed_ease"])
            pieces.append(term["en"] if term is not None and "-" in piece else piece)
        return ", ".join(pieces)

    def _span_words(self, span: tuple[float, float] | None, order_words: bool) -> str:
        if span is None:
            return ""
        a, b = span
        if a == 0:
            return f"over the first {fmt_num(b)} s"
        if order_words:
            return f"finishing by {fmt_num(b)} s"
        return f"from {fmt_num(a)} s to {fmt_num(b)} s"

    def _join_direction(self, base: str, direction: str) -> str:
        if not direction:
            return base
        first = direction.split(" ", 1)[0].lower()
        return f"{base} {direction}" if first in PREPOSITIONS else f"{base}, {direction}"

    def _mover_segment(self, mp, comp: dict[str, Any], cb: ClipBuild, prefix: str | None,
                       order_words: bool) -> Segment | None:
        line = mp.stmt.line
        rules = ["compile.mover"]
        subject = self.expand(mp.subject.without_attrs(), cb, line) if mp.subject else "the subject"
        if mp.subject and REF_RE.search(mp.subject.text):
            rules.append("F9.ref-expansion")
        action_text, vocab_ids = self._render_action(mp.action.without_attrs()) if mp.action else ("moves", [])
        text = f"{subject} {action_text}"
        level = self._motion_level
        direction = ""
        if mp.direction:
            direction = self.expand(arrows(mp.direction.without_attrs()), cb, line)
            if level in {"loose", "guided"}:
                direction = motion_spec.direction_for_level(direction, level)
        text = self._join_direction(text, direction)
        if mp.amount:
            text += ", " + self.expand(mp.amount.without_attrs(), cb, line)
        for extra in mp.extra:
            extra_text = self.expand(extra.without_attrs(), cb, line)
            if level in {"loose", "guided"} and motion_spec.clause_has_steps(extra_text):
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": mp.stmt.path, "field": "extra",
                     "reason": f"step-by-step extra dropped at motion_specificity={level}"})
                continue
            text += ", " + extra_text
        if mp.timing:
            pace = self._pace(mp.timing.without_attrs())
            span_words = self._span_words(mp.span, order_words)
            parts = [pace]
            if level == "choreographed" or level is None:
                parts.append(span_words)
            elif span_words:
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": mp.stmt.path, "field": "timing",
                     "reason": f"time span dropped at motion_specificity={level}"})
            for part in parts:
                if part:
                    text += ", " + part
        if mp.contact is not None:
            if level == "choreographed" or level is None:
                text += f", contact at {fmt_num(mp.contact)} s"
                rules.append("F12.contact-time")
            else:
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": mp.stmt.path, "field": "contact",
                     "reason": f"contact time dropped at motion_specificity={level}"})
        side = travel_side(mp.direction.text if mp.direction else None)
        directional_char = bool(side) and is_character_subject(mp.subject.text if mp.subject else None)
        facing_needed = bool(comp.get("facing") and directional_char)
        if mp.end:
            end_text = self.expand(mp.end, cb, line)
            if facing_needed and not FACING_RE.search(mp.end):
                end_text += f", still facing {side}"
                rules.append("F4.facing")
            if level != "loose":
                text += ", then " + end_text
            else:
                if facing_needed:
                    if "F4.facing" not in rules:
                        rules.append("F4.facing")
                    if not FACING_RE.search(text):
                        text += f", still facing {side}"
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": mp.stmt.path, "field": "end",
                     "reason": "end beat dropped at motion_specificity=loose (END/HOLD carry the stop)"})
        elif facing_needed:
            text += f", ending still facing {side}"
            rules.append("F4.facing")
        if prefix:
            text = f"{prefix}, {text}"
            rules.append("F9.stagger-order-words")
        if level:
            rules.append(f"compile.motion-specificity-{level}")
        return Segment(sentence(text), [Source(mp.stmt.path, line)], rules, vocab_ids)

    def _stagger_segments(self, stagger: Statement, order_words: bool, cb: ClipBuild) -> None:
        if order_words:
            for clause in stagger.value.split(";"):
                clause = clause.strip()
                if clause and not re.search(r"\d", clause):
                    cb.segments.append(Segment(
                        sentence(self.expand(clause, cb, stagger.line)),
                        [Source("STAGGER", stagger.line)], ["F9.stagger-order-words"]))
        else:
            cb.segments.append(Segment(
                sentence("stagger: " + self.expand(stagger.value, cb, stagger.line)),
                [Source("STAGGER", stagger.line)], ["compile.stagger-offsets"]))

    def _transform_segment(self, stmt: Statement, cb: ClipBuild) -> Segment:
        f = [x.without_attrs() for x in stmt.fields] + [""] * 6
        subject, frm, to, typ, spread, dur = (self.expand(x, cb, stmt.line) for x in f[:6])
        vocab_ids = []
        text = f"{subject} changes from {frm} to {to}"
        term = self.vocab.lookup(typ, ["transforms"]) if typ else None
        if term is not None:
            vocab_ids.append(term["id"])
            text += f" ({term['en']})"
        elif typ:
            text += f" ({typ})"
        if spread:
            text += f", {spread}"
        dur = strip_parens(dur)
        if dur:
            secs = re.fullmatch(r"([\d.]+)\s*s", dur)
            text += f", over {fmt_num(float(secs.group(1)))} s" if secs else f", {dur}"
        return Segment(sentence(text), [Source("TRANSFORM", stmt.line)], ["compile.transform"], vocab_ids)

    def _camera_segment(self, stmt: Statement, comp: dict[str, Any], motion_only: bool,
                        cb: ClipBuild) -> Segment | None:
        line = stmt.line
        fields = [f for f in stmt.fields]
        lens = None
        rest: list[Field] = []
        for fld in fields:
            if fld.text.lower().startswith("lens:"):
                lens = fld.without_attrs()[5:].strip()
            else:
                rest.append(fld)
        move_field = rest[0].without_attrs() if rest else ""
        direction = rest[1].without_attrs() if len(rest) > 1 else ""
        amount = rest[2].without_attrs() if len(rest) > 2 else ""
        timing = rest[3].without_attrs() if len(rest) > 3 else ""
        moves = self.vocab.find(move_field, ["camera_moves"])
        # Prefer a combined term (arc-rise) over a component (arc) that
        # might also match inside the same field; see Vocab.effective_move_ids.
        effective = self.vocab.effective_move_ids([m.id for m in moves])
        chosen = None
        for match in sorted(moves, key=lambda m: (-(m.end - m.start), m.start)):
            if match.id in effective:
                chosen = match
                break
        move = chosen.id if chosen else (effective[0] if effective else None)
        vocab_ids = [move] if move else []
        rules = ["compile.camera"]
        if chosen is not None:
            leftover = (move_field[: chosen.start] + move_field[chosen.end:]).strip(" ,")
            if leftover:
                direction = (leftover + (", " + direction if direction else "")).strip()
        if move == "static":
            phrase = comp.get("anti_push") or "the camera stays static"
            if comp.get("anti_push"):
                rules.append("F2.anti-push")
            return Segment(sentence(phrase), [Source("CAMERA", line)], rules, vocab_ids)
        if move in TRUCK_MOVES:
            template = comp.get("truck")
            side = TRUCK_MOVES[move]
            if template:
                text = template.replace("{side}", side)
                rules.append("F2.truck-wording")
            else:
                text = f"the camera trucks {side}"
            if direction and template:
                # the template already carries the anti-push wording; drop the author's duplicate clause
                direction = ", ".join(p.strip() for p in direction.split(",")
                                      if p.strip() and not ANTI_PUSH_RE.search(p))
            if direction:
                text += ", " + self.expand(direction, cb, line)
        else:
            verb = CAMERA_VERBS.get(move or "", None)
            text = f"the camera {verb}" if verb else f"the camera moves: {move_field}"
            if verb and direction:
                text = self._join_direction(text, self.expand(direction, cb, line))
        if amount and amount.lower() not in {"none", "hold", "-"}:
            framed = None
            if comp.get("framing_amounts") and move in IN_MOVES | OUT_MOVES:
                framed, amount = framing_change(amount, move, self.vocab)
                if framed:
                    rules.append("F3.framing-change")
            if framed:
                text += ", " + framed
            if amount:
                text += ", " + self.expand(amount, cb, line)
        if timing and timing.lower() not in {"hold", "none"}:
            pace = self._pace(timing)
            span_words = self._span_words(parse_span(timing), False)
            level = self._motion_level
            parts = [pace]
            if level == "choreographed" or level is None:
                parts.append(span_words)
            elif span_words:
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": "CAMERA", "field": "timing",
                     "reason": f"time span dropped at motion_specificity={level}"})
            for part in parts:
                if part:
                    text += ", " + part
            if level:
                rules.append(f"compile.motion-specificity-{level}")
        if lens:
            changes = bool(re.search(r"\bto\b|->", lens))
            if changes or not motion_only:
                term = self.vocab.lookup(lens, ["lens"])
                text += f", {term['en'] if term else lens} lens"
                if term:
                    vocab_ids.append(term["id"])
            else:
                cb.meta.setdefault("omitted", []).append(
                    {"line": line, "key": "CAMERA", "field": "lens",
                     "reason": "constant lens feel is carried by the start still (motion-only)"})
        cap = comp.get("small_push_cap")
        if cap and move in IN_MOVES:
            amount_l = (amount or "").lower()
            small = bool(re.search(r"\b(small|slight|gentle|subtle)\b", amount_l)) or "20%" in text
            if small and not re.search(r"stay nearly the same size|does not move or zoom", text, re.I):
                text += ", " + cap
                rules.append("compile.small-push-cap")
        return Segment(sentence(text), [Source("CAMERA", line)], rules, vocab_ids)

    def _hold_segment(self, stmt: Statement, cb: ClipBuild) -> Segment | None:
        fields = list(stmt.fields)
        prefix = ""
        rules = ["compile.hold"]
        if fields:
            first = fields[0].text.strip()
            m = re.fullmatch(r"last\s+([\d.]+)\s*s", first, re.I)
            secs = re.fullmatch(r"([\d.]+)\s*s", first, re.I)
            if m:
                prefix = f"in the last {fmt_num(float(m.group(1)))} s"
                fields = fields[1:]
            elif secs:
                prefix = f"for {fmt_num(float(secs.group(1)))} s"
                fields = fields[1:]
        items = []
        for fld in fields:
            item, hidden = self._rewrite_item(fld.text, stmt, cb)
            if hidden:
                rules.append("F11.hidden-rewrite")
            if item:
                items.append(item)
        if not items:
            return None
        body = ", ".join(items)
        text = f"{prefix}, {body}" if prefix else body
        return Segment(sentence(text), [Source("HOLD", stmt.line)], rules)

    def _rewrite_item(self, text: str, stmt: Statement, cb: ClipBuild) -> tuple[str, bool]:
        left, right = rewrite_parts(text)
        if right is not None:
            cb.rewrites.append({"from": left, "to": right, "strategy": "hidden_rewrite",
                                "line": stmt.line, "key": stmt.key})
            return self.expand(right, cb, stmt.line), True
        return self.expand(Field(left, 0).without_attrs(), cb, stmt.line), False

    # ------------------------------------------------------------------ holds
    def _holds(self, clip: Clip, cb: ClipBuild, *, still: bool, first_side: str | None) -> None:
        items: list[str] = []
        rules = ["compile.keep"]
        sources: list[Source] = []
        for keep in clip.all("KEEP"):
            sources.append(Source("KEEP", keep.line))
            for fld in keep.fields:
                raw = fld.text.strip()
                m = re.fullmatch(r"@([A-Za-z0-9-]+)\.look", raw)
                if m and self.project is not None and self.project.character(m.group(1).lower()):
                    char = self.project.character(m.group(1).lower())
                    if still and char.get("look"):
                        items.append(char["look"].rstrip("."))
                    else:
                        items.append(f"{self.label(char)} keeps the same look as in the start frame")
                    rules.append("F9.ref-expansion")
                    continue
                item, hidden = self._rewrite_item(raw, keep, cb)
                if hidden:
                    rules.append("F11.hidden-rewrite")
                if REF_RE.search(raw):
                    rules.append("F9.ref-expansion")
                if item and not any(norm_eq(item, seen) for seen in items):
                    items.append(item)
        if items:
            cb.segments.append(Segment(sentence("keep: " + "; ".join(items)), sources, dedupe(rules)))

        set_stmt = clip.get("SET")
        if set_stmt is not None and self.project is not None:
            ident = set_stmt.value.strip().lstrip("@").lower()
            item = self.project.set(ident)
            if item is not None and item.get("constants"):
                cb.segments.append(Segment(
                    sentence("keep the set constant: " + "; ".join(item["constants"])),
                    [Source("SET", set_stmt.line), Source(f"sets.{ident}.constants", None, "project")],
                    ["project.set-constants"]))

        for char, stmt in self.characters_in_clip(clip):
            label = self.label(char)
            if char.get("handedness"):
                cb.segments.append(Segment(
                    sentence(f"{label}: {char['handedness']}"),
                    [Source(stmt.key, stmt.line), Source(f"characters.{char['id']}.handedness", None, "project")],
                    ["F6.handedness"]))
            for item in char.get("never", []):
                left, right = rewrite_parts(item)
                if right is not None:
                    text = self.expand(right, cb, stmt.line)
                else:
                    text = f"{label}: never {left}"
                    cb.meta.setdefault("never_without_rewrite", []).append(char["id"])
                cb.segments.append(Segment(
                    sentence(text),
                    [Source(stmt.key, stmt.line), Source(f"characters.{char['id']}.never", None, "project")],
                    ["F7.never-hold"]))

        entered = {subject_key(parse_entrance(s, self.vocab).subject) for s in clip.all("ENTER")}
        for off in clip.all("OFFSCREEN"):
            fields = [f.without_attrs() for f in off.fields]
            subject = self.expand(fields[0], cb, off.line) if fields else "the target"
            side_text = fields[1] if len(fields) > 1 else ""
            side = None
            m = re.search(r"(left|right)", side_text, re.I)
            if m:
                side = m.group(1).lower()
            elif first_side:
                side = first_side.split("-")[1]
            template = self.vocab.terms.get("off-screen-target", {}).get("en", "{subject} stays off-screen {side}")
            if fields and subject_key(fields[0]) in entered:
                # The subject enters later in this clip: it starts off-screen, it does not stay there.
                template = template.replace("stays off-screen", "starts off-screen")
            text = template.replace("{subject}", subject).replace("{side}", side or "").strip()
            cb.segments.append(Segment(sentence(text), [Source("OFFSCREEN", off.line)],
                                       ["F8.off-screen-target"], ["off-screen-target"]))

        strategy = ((self._profile_for_avoid or {}).get("avoid") or {}).get("strategy", "positive_rewrite")
        for avoid in clip.all("AVOID"):
            left, right = rewrite_parts(avoid.value)
            if strategy == "negative_prompt":
                cb.negative.append(self.expand(left, cb, avoid.line))
            if right:
                cb.rewrites.append({"from": left, "to": right, "strategy": "positive_rewrite",
                                    "line": avoid.line, "key": "AVOID"})
                if strategy != "unsupported":
                    cb.segments.append(Segment(sentence(self.expand(right, cb, avoid.line)),
                                               [Source("AVOID", avoid.line)], ["avoid.positive_rewrite"]))

    _profile_for_avoid: dict[str, Any] | None = None

    # ------------------------------------------------------------------ still
    def _compile_still(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        segs = cb.segments
        for key, prefix in (("SUBJECT", ""), ("DETAILS", ""), ("SETTING", ""), ("STYLE", ""),
                            ("LIGHT", "lighting: "), ("COLOR", "colors: ")):
            stmt = clip.get(key)
            if stmt is None or not stmt.value:
                continue
            text = ", ".join(self.expand(f.without_attrs(), cb, stmt.line, still=True) for f in stmt.fields if f.text)
            rules = [f"compile.still.{key.lower()}"]
            if REF_RE.search(stmt.value):
                rules.append("F9.ref-expansion")
            segs.append(Segment(sentence(prefix + text), [Source(key, stmt.line)], rules))
        for key in ("COMPOSITION", "CAMERA"):
            stmt = clip.get(key)
            if stmt is None or not stmt.value:
                continue
            parts = []
            vocab_ids = []
            for fld in stmt.fields:
                txt = fld.without_attrs()
                if txt.lower().startswith("lens:"):
                    txt = txt[5:].strip()
                term = self.vocab.lookup(txt, ["shot_sizes", "angles", "lens", "camera_moves"])
                if term is not None:
                    vocab_ids.append(term["id"])
                    parts.append(term["en"])
                elif txt:
                    parts.append(self.expand(txt, cb, stmt.line, still=True))
            segs.append(Segment(sentence("composition: " + ", ".join(parts)),
                                [Source(key, stmt.line)], [f"compile.still.{key.lower()}"], vocab_ids))
        self._mcrf(clip, cb, "still")
        self._holds(clip, cb, still=True, first_side=None)
        self._identity_lock(clip, profile, cb)
        self._face_hold(clip, profile, cb)
        for text_stmt in clip.all("TEXT"):
            fields = [f.text for f in text_stmt.fields]
            card = fields[0] if fields else ""
            where = f" ({fields[1]})" if len(fields) > 1 and fields[1] else ""
            segs.append(Segment(f'The image contains the text "{card}"{where}.',
                                [Source("TEXT", text_stmt.line)], ["compile.still.text-card"]))


    # ------------------------------------------------------------------ ledger-refine wording
    def _loop_mode(self, clip: Clip) -> str | None:
        stmt = clip.get("LOOP")
        if stmt is None or not stmt.value:
            return None
        raw = stmt.value.strip().lower().replace("_", "-").replace(" ", "-")
        raw = raw.replace("first=last", "first-last")
        if raw in {"first-last", "firstlast", "seamless", "flf", "loop"}:
            return "first-last"
        return raw

    def _identity_lock(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        comp = profile.get("compile") or {}
        if not comp.get("identity_lock"):
            return
        chars_stmt = clip.get("CHARACTERS")
        roster = self.mcrf_roster(clip) or self.characters_in_clip(clip)
        existing = " ".join(seg.text for seg in cb.segments)
        # An exact head-count is only safe when CHARACTERS (or MCRF) states a closed roster.
        # Inferred @ids miss unnamed extras (a mid-ground pair, a platform crowd).
        closed = chars_stmt is not None or (self.mcrf_mode(clip)[0] is not None and bool(roster))
        if chars_stmt is not None and chars_stmt.value.strip().lower() == "none":
            text = "no people in frame"
            if "no people" not in existing.lower():
                cb.segments.append(Segment(sentence(text), [Source("CHARACTERS", chars_stmt.line)], ["compile.identity-lock"]))
                existing += " " + text
        elif closed and roster:
            n = len(roster)
            word = "figure" if n == 1 else "figures"
            text = f"exactly {n} {word} in frame, no new people"
            if not re.search(r"\bexactly \d+ figures?\b", existing, re.I):
                srcs = [Source("CHARACTERS", chars_stmt.line)] if chars_stmt is not None else [Source(roster[0][1].key, roster[0][1].line)]
                cb.segments.append(Segment(sentence(text), srcs, ["compile.identity-lock"]))
                existing += " " + text
        elif roster or any(s.key in {"START", "SUBJECT", "END"} for s in clip.statements):
            text = "no new people; only the people already in the start frame"
            if "no new people" not in existing.lower() and "only the people already" not in existing.lower():
                srcs = [Source(roster[0][1].key, roster[0][1].line)] if roster else [Source("START", None)]
                cb.segments.append(Segment(sentence(text), srcs, ["compile.identity-lock"]))
                existing += " " + text
        for char, stmt in roster:
            label = self.label(char)
            sig = char.get("signature")
            if isinstance(sig, list):
                sig = "; ".join(sig)
            if sig:
                text = (
                    f"{label} keeps this wardrobe and identity: {sig}. "
                    "Do not change garment length or type."
                )
            else:
                text = (
                    f"{label} keeps the same wardrobe, garment length, and scale as in the start frame"
                )
            if any(norm_eq(text, seg.text.rstrip(".")) or sig and sig.lower() in seg.text.lower()
                   for seg in cb.segments):
                continue
            cb.segments.append(Segment(
                sentence(text),
                [Source(stmt.key, stmt.line), Source(f"characters.{char['id']}.signature", None, "project")],
                ["compile.identity-lock"]))

    def _face_hold(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        comp = profile.get("compile") or {}
        if not comp.get("face_hold"):
            return
        blob = " ".join(s.value for s in clip.statements)
        if not FACE_HIDE_RE.search(blob):
            return
        text = "keep the existing facing; do not turn toward the camera; no new face reveal"
        if any(norm_eq(text, seg.text.rstrip(".")) or "no new face reveal" in seg.text.lower()
               for seg in cb.segments):
            return
        srcs = []
        for key in ("START", "KEEP", "HOLD", "END", "COMPOSITION", "SUBJECT"):
            stmt = clip.get(key)
            if stmt is not None and FACE_HIDE_RE.search(stmt.value):
                srcs.append(Source(key, stmt.line))
        if not srcs:
            srcs.append(Source(clip.statements[0].key, clip.statements[0].line))
        cb.segments.append(Segment(sentence(text), srcs, ["compile.face-hold"]))

    def _loop_wording(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        mode = self._loop_mode(clip)
        if mode != "first-last":
            return
        cb.meta["loop"] = "first-last"
        supports = (profile.get("frames") or {}).get("supports") or []
        stmt = clip.get("LOOP")
        srcs = [Source("LOOP", stmt.line)] if stmt is not None else []
        if "last" in supports:
            text = (
                "This is a seamless loop: use the same image as the first frame and the last frame. "
                "End exactly on the starting pose"
            )
            cb.segments.append(Segment(sentence(text), srcs, ["compile.loop-first-last"]))
        # start-frame-only: do not claim a last-frame pin; L147 will error.

    def _secondary_motion(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        comp = profile.get("compile") or {}
        if not comp.get("secondary_motion"):
            return
        if cb.kind == "still":
            return
        existing = " ".join(seg.text for seg in cb.segments)
        if SECONDARY_RE.search(existing):
            return
        text = (
            "the ending pose holds still; hair, cloth, and breath keep a little motion "
            "so the frame is not frozen"
        )
        srcs = []
        for key in ("HOLD", "END", "LOOP"):
            stmt = clip.get(key)
            if stmt is not None:
                srcs.append(Source(key, stmt.line))
        if not srcs:
            return
        cb.segments.append(Segment(sentence(text), srcs, ["compile.secondary-motion"]))

    # ------------------------------------------------------------------ layers
    def _layer_plan(self, clip: Clip, cb: ClipBuild) -> None:
        """Record the clip's LAYERS / SPLIT plan in meta. Nothing is added to the prompt."""
        analysis = layers.analyze(clip.statements)
        lookup = lambda text: self.vocab.lookup(text, ["layers"])  # noqa: E731 - bound to the layers group
        plan = layers.build_plan(analysis, clip.index, lookup)
        if plan is None:
            return
        cb.meta["layers"] = plan
        cb.notes.append(
            f"LAYERS (line {analysis.layers.stmt.line}): {plan['layer_count']} layer(s), {plan['order_direction']}: "
            f"{', '.join(plan['stack'])}. Not compiled into the prompt; see the layers result for the local-motion plan.")

    # ------------------------------------------------------------------ notes
    def _assembly_notes(self, clip: Clip, profile: dict[str, Any], cb: ClipBuild) -> None:
        comp = profile.get("compile") or {}
        if cb.kind != "still":
            for note in comp.get("assembly_notes", []):
                cb.notes.append(note)
            margin = comp.get("camera_creep_margin")
            if margin is not None:
                pct = round(margin * 100)
                cb.notes.append(
                    f"camera_creep_margin {margin} ({comp.get('camera_creep_status', 'unverified')}): "
                    f"the camera may still creep in about {pct}% even with the anti-push line. "
                    f"Frame the start still about {pct}% wider than the intended crop and crop in post."
                )
        for key in ("TIME", "CUE"):
            stmt = clip.get(key)
            if stmt is not None and stmt in clip.statements:
                cb.notes.append(f"{key} {stmt.value} (line {stmt.line}): assembly note, not compiled.")
        if cb.kind != "still":
            for text_stmt in clip.all("TEXT"):
                cb.notes.append(
                    f"TEXT {text_stmt.value} (line {text_stmt.line}): add the card in assembly; "
                    "not compiled into a video prompt.")
        cut = None
        for stmt in clip.statements:
            if stmt.key == "CUT":
                cut = stmt
        if cut is not None:
            term = self.vocab.lookup(cut.value, ["transitions"])
            label = term["id"] if term else cut.value
            cb.notes.append(f"CUT after clip {clip.index}: {label} (line {cut.line}); assembly note, not compiled.")
            cb.meta["cut"] = label
        self._layer_plan(clip, cb)
        if cb.meta.get("loop") == "first-last":
            if "last" in (profile.get("frames") or {}).get("supports", []):
                cb.notes.append(
                    "LOOP first-last: pass the same image as the first frame and the last frame. "
                    "Do not ping-pong a walk or a one-direction action."
                )
            else:
                cb.notes.append(
                    "LOOP first-last was requested, but this target is start-frame only and cannot pin last=first."
                )
        if cb.meta.get("never_without_rewrite"):
            ids = ", ".join(sorted(set(cb.meta["never_without_rewrite"])))
            cb.notes.append(
                f"Project 'never' items without a => rewrite were compiled as 'never ...' holds for: {ids}. "
                "Add 'item => positive hold' on the project sheet to control the wording.")


def norm_eq(a: str, b: str) -> bool:
    return re.sub(r"[\s\-_]+", " ", a.lower()).strip() == re.sub(r"[\s\-_]+", " ", b.lower()).strip()


def arrows(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        left = m.group(1)
        lead = left[: len(left) - len(left.lstrip())]
        return f"{lead}from {left.strip()} to {m.group(2).strip()}"

    return re.sub(r"([^,;>]*?\S)\s*->\s*([^,;]+)", repl, text)


def dedupe(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def framing_change(amount: str, move: str | None, vocab) -> tuple[str | None, str]:  # noqa: ANN001
    """Turn a qualitative push/pull amount into a framing change (findings F3)."""
    sizes = vocab.find(amount, ["shot_sizes"])
    m = re.search(r"(.+?)\s+(?:to|->)\s+(.+)", amount)
    if m and len(sizes) >= 2:
        frm, to = sizes[0], sizes[1]
        rest = (amount[: frm.start] + amount[to.end:]).replace("->", "").strip(" ,")
        rest = re.sub(r"^\s*to\s*", "", rest)
        return f"framing goes from {vocab.en(frm.id)} to {vocab.en(to.id)}", rest
    for pattern, pct in SIZE_WORDS:
        hit = pattern.search(amount)
        if hit:
            rest = (amount[: hit.start()] + amount[hit.end():]).strip(" ,")
            rest = re.sub(r"\s*,\s*,", ",", rest)
            if move in OUT_MOVES:
                phrase = "subjects end about half their starting size in frame" if pct >= 100 else f"subjects end about {pct}% smaller in frame"
            else:
                phrase = "subjects end about twice their starting size in frame" if pct >= 100 else f"subjects end about {pct}% larger in frame"
            return phrase, rest
    return None, amount
