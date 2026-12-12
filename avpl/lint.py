"""AVPL linter: the rule catalog in docs/SPEC.md section 8.

Implemented: AVPL-L101 to L128, L130 to L139, L141 to L156 (L129 is an operational
policy that is never inferred from a document; L140 is a Phase 2
proposal). Heuristic rules carry "confidence": "heuristic".
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from .analysis import (
    ANTI_PUSH_RE,
    FACING_RE,
    REF_RE,
    description_fields,
    has_file,
    is_character_subject,
    parse_mover,
    rewrite_parts,
    travel_side,
)
from .compiler import ClipBuild, Compiler
from .cost import estimate
from .data import Project, Repo, is_compile_target
from .errors import Diagnostic, UsageError
from .model import Clip, Document, Statement
from .parser import parse_seconds
from . import layers, mcrf, motion_specificity as motion_spec, reference_terms
from .staging import parse_entrance, subject_key

_PROPS = ("sword", "spear", "shield", "bow", "staff", "axe", "hammer", "dagger", "baton", "rifle", "pistol",
          "blaster", "lantern", "helmet", "cloak", "coat", "jacket", "armor", "armour", "visor", "goggles",
          "satchel", "bag", "backpack", "book", "wand", "orb", "drone", "scarf", "hat", "mask")
_SIM_STOP = frozenset({"a", "an", "the", "in", "with", "and", "of", "on", "at", "to", "his", "her", "their",
                       "its", "is", "who", "over", "under", "from"})


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in _SIM_STOP and len(w) > 2}


def _lookalike(a: dict[str, Any], b: dict[str, Any]) -> str | None:
    """Why two characters may be confused (heuristic), or None."""
    sig_a, sig_b = mcrf.signature_list(a), mcrf.signature_list(b)
    if sig_a and sig_b and len(_tokens(" ".join(sig_a)) ^ _tokens(" ".join(sig_b))) >= 2:
        return None  # each has its own distinguishing line
    ta = _tokens(f"{a.get('label', '')} {a.get('look', '')}")
    tb = _tokens(f"{b.get('label', '')} {b.get('look', '')}")
    if ta and tb and len(ta & tb) / len(ta | tb) >= 0.6:
        return "have near-identical descriptions"
    shared = sorted(p for p in _PROPS if re.search(rf"\b{p}s?\b", a.get("look", ""), re.I)
                    and re.search(rf"\b{p}s?\b", b.get("look", ""), re.I))
    if shared:
        return f"share similar props ({', '.join(shared)})"
    return None

KNOWN_KEYS = frozenset({
    "KIND", "TARGET", "PROJECT", "USE", "STYLE", "SET", "CHARACTERS", "RULES", "DURATION",
    "SCENE", "CLIP", "LAYERED", "NOTES", "FRAME", "START", "END", "MID", "MOVER", "STAGGER",
    "CAMERA", "TRANSFORM", "HOLD", "KEEP", "AVOID", "TIME", "CUE", "TEXT", "CUT",
    "SUBJECT", "DETAILS", "SETTING", "COMPOSITION", "LIGHT", "COLOR", "RESOLUTION", "OFFSCREEN",
    "ENTER", "EXIT", "FIDELITY", "LOOP", "LAYERS", "SPLIT", "PROVENANCE",
    "MOTION_SPECIFICITY",
})
# Layer-plan issue kinds (avpl/layers.py) and the lint code each one reports under.
LAYER_ISSUE_CODES = {"order": "AVPL-L148", "split": "AVPL-L149", "motion": "AVPL-L150"}
STILL_ONLY = ("SUBJECT", "DETAILS", "SETTING", "COMPOSITION", "LIGHT", "COLOR")
VIDEO_ONLY = ("FRAME", "MOVER", "STAGGER", "HOLD", "TRANSFORM", "TIME", "CUE", "CUT")
DIRECTION_RE = re.compile(
    r"\b(screen[- ]left|screen[- ]right|frame[- ]left|frame[- ]right|camera[- ]left|camera[- ]right|"
    r"towards?|left[- ]to[- ]right|right[- ]to[- ]left)\b", re.I)
STYLE_WORDS = (
    "cinematic", "anamorphic", "film grain", "grain", "color grade", "colour grade", "grading",
    "bokeh", "neon-noir", "noir", "lens flare", "photorealistic", "hyperrealistic", "film stock",
    "vhs", "watercolor", "oil painting", "palette", "art style", "aesthetic", "4k", "8k", "hdr",
    "vintage look", "teal and orange",
)
STYLE_RE = re.compile(r"(?<![\w-])(" + "|".join(re.escape(w) for w in sorted(STYLE_WORDS, key=len, reverse=True)) + r")(?![\w-])", re.I)
NUMERIC_RE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s?(mm|cm|m|ft|feet|foot|meters?|metres?|inch(?:es)?)(?![\w-])", re.I)
CROWD_RE = re.compile(r"\b(crowd|crowds|group|groups|mass|masses|everyone|people|commuters|onlookers|audience)\b", re.I)
VAGUE_DIR = frozenset({"", "around", "everywhere", "mixed", "random", "all over", "anywhere", "various"})
TRAVEL_VERBS = frozenset({"walk", "run", "stride", "drift", "pass-by", "roll-in"})
ATMOS_VERBS = frozenset({"drift", "flutter", "sway", "roll-in", "breathe", "settle", "hold", "stop",
                         "stand", "sit", "blink", "constant-dim-glow", "glow-fades-out", "pulse-once"})
OSCILLATING = frozenset({"sway", "breathe", "flutter", "nod", "blink", "sway-to-beat"})
END_STATE_VERBS = frozenset({"stop", "settle", "stand", "hold", "settle-end", "holds"})
ACTION_GROUPS = ("motion_verbs", "performance", "prop_contact", "impact", "combat")
HIDE_RE = re.compile(
    r"\b(covered|hidden|hides?|hiding|concealed|obscured|out of (?:sight|view|frame|shot)|"
    r"never (?:appears?|visible|seen|shows?)|stays? out of|invisible|not (?:visible|seen|shown))\b", re.I)
HIDE_NOUN_RES = (
    re.compile(r"\b(?:keep|keeps|the|a|an|its|their)\s+(\w+)\s+(?:stays?\s+|remains?\s+|is\s+|always\s+)?"
               r"(?:covered|hidden|concealed|obscured|out of|never|invisible|not)\b", re.I),
    re.compile(r"\b(?:hide|hides|hiding|cover|covers|covering)\s+(?:the\s+|a\s+)?(\w+)", re.I),
    re.compile(r"\b(\w+)\s+(?:never|stays? hidden|stays? covered)\b", re.I),
)
STOPWORDS = frozenset({"the", "a", "an", "it", "is", "stays", "stay", "keep", "keeps", "always", "time", "whole"})
DRAFT_RE = re.compile(r"\b(wip|draft|rough|sketch|placeholder|temp|unfinished|not been approved|unapproved)\b", re.I)
MID_JUSTIFY_RE = re.compile(r"\b(turn|turns|impact|reveal|state|change|missed|miss|contact|hit|transform|layered)\b", re.I)
EDIT_RE = re.compile(r"\b(edit of|same|unchanged|matching|matches)\b", re.I)
LARGE_WORDS_RE = re.compile(r"\b(large|long push|wide arc|big|sweeping|dramatic|half circle|full circle|360)\b", re.I)
LARGE_TRANSFORMS = frozenset({"morph", "grow", "unfold", "shatter", "melt", "burst"})


@dataclass
class LintOptions:
    target: str | None = None
    cap: float | None = None
    cost_cap_mode: str | None = None
    allow_over_cap: bool = False
    approval_ref: str | None = None
    warn_ratio: float | None = None
    prompt_max_chars: int | None = None
    hidden_word_check: str | None = None
    language: str = "en"
    mcrf_stage: str | None = None
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class ClipContext:
    clip: Clip
    profile: dict[str, Any] | None
    kind: str


@dataclass
class LintOutcome:
    diagnostics: list[Diagnostic]
    builds: dict[int, ClipBuild]
    contexts: list[ClipContext]
    fields: dict[str, Any]
    target: str | None
    approval: dict[str, Any] | None = None
    doc: Document | None = None

    @property
    def counts(self) -> dict[str, int]:
        from .errors import count

        return count(self.diagnostics)

    @property
    def ok(self) -> bool:
        return self.counts["error"] == 0


class Linter:
    def __init__(self, repo: Repo, doc: Document, project: Project | None, options: LintOptions) -> None:
        self.repo = repo
        self.vocab = repo.vocab
        self.doc = doc
        self.project = project
        self.opt = options
        self.diags: list[Diagnostic] = []
        self.compiler = Compiler(repo, doc, project, config=options.config)
        self.compiler.mcrf_stage = options.mcrf_stage
        self.hidden_word_check = options.hidden_word_check or options.config.get("hidden_word_check")
        self.never_check = str(options.config.get("never_rewrite_check") or "auto")
        self._never_seen: set[tuple[str, str]] = set()

    # ------------------------------------------------------------ helpers
    def severity(self, code: str) -> str:
        entry = self.repo.error_codes.get(code)
        return entry["severity"] if entry else "warning"

    def add(self, code: str, ctx: ClipContext | None, stmt: Statement | None, message: str,
            hint: str | None = None, *, severity: str | None = None, heuristic: bool = False,
            path: str | None = None, line: int | None = None, column: int | None = None) -> Diagnostic:
        diag = Diagnostic(
            code=code,
            severity=severity or self.severity(code),
            message=message,
            hint=hint,
            line=stmt.line if stmt is not None else line,
            column=stmt.column if stmt is not None else column,
            path=path or (stmt.path if stmt is not None else None),
            clip=ctx.clip.index if (ctx is not None and self.doc.is_film) else None,
            confidence="heuristic" if heuristic else None,
        )
        self.diags.append(diag)
        return diag

    # ------------------------------------------------------------ driver
    def run(self) -> LintOutcome:
        contexts = [self._context(clip) for clip in self.doc.clips]
        builds: dict[int, ClipBuild] = {}
        for ctx in contexts:
            self._lint_clip(ctx)
        self._lint_entrances(contexts)
        self._lint_provenance()
        if self.opt.mcrf_stage and any(ctx.kind != "still" for ctx in contexts):
            raise UsageError("--mcrf-stage applies to stills only (KIND: still); MCRF on video uses FIDELITY alone.",
                             code="AVPL-U008")
        for ctx in contexts:
            self._lint_mcrf(ctx)
        compile_ok = self.opt.language == "en"
        for ctx in contexts:
            if ctx.profile is None or not is_compile_target(ctx.profile) or not compile_ok:
                continue
            if ctx.kind != ctx.profile.get("kind"):
                continue
            build = self.compiler.compile_clip(ctx.clip, ctx.profile)
            builds[ctx.clip.index] = build
            self._lint_compiled(ctx, build)
        fields = self._prompt_fields(contexts, builds)
        approval = self._cost(contexts, fields)
        diags = _dedupe(self.diags)
        diags.sort(key=lambda d: d.sort_key())
        doc_target = self.opt.target or _doc_target(self.doc)
        return LintOutcome(diags, builds, contexts, fields, doc_target, approval, self.doc)

    def _context(self, clip: Clip) -> ClipContext:
        target = self.opt.target
        if target is None:
            stmt = clip.get("TARGET")
            target = stmt.value.strip() if stmt is not None and stmt.value else None
        profile = self.repo.profile(target) if target else None
        kind_stmt = clip.get("KIND")
        kind = kind_stmt.value.strip().lower() if kind_stmt is not None and kind_stmt.value else (
            profile.get("kind") if profile else "video")
        return ClipContext(clip, profile, kind)

    # ------------------------------------------------------------ per clip
    def _lint_clip(self, ctx: ClipContext) -> None:
        clip = ctx.clip
        stmts = clip.effective()
        profile = ctx.profile
        first_line = clip.first_line()

        # L127 required fields
        if clip.get("KIND") is None:
            self.add("AVPL-L127", ctx, None, "KIND is missing.", "Add KIND: still, video, or audio.",
                     path="KIND", line=first_line, column=1)
        if profile is None:
            self.add("AVPL-L127", ctx, None, "TARGET is missing, and no --target was given.",
                     "Add TARGET: <profile id> or pass --target.", path="TARGET", line=first_line, column=1)
        if ctx.kind == "video" and clip.get("START") is None:
            self.add("AVPL-L127", ctx, None,
                     "A video clip has no START (a start still with file=, or a subject setup for text-to-video).",
                     "Add START: file=<still> | <what is already in that still>.", path="START",
                     line=first_line, column=1)
        if ctx.kind == "still" and clip.get("SUBJECT") is None:
            self.add("AVPL-L127", ctx, None, "A still has no SUBJECT.", "Add SUBJECT: who or what, and where.",
                     path="SUBJECT", line=first_line, column=1)

        # L128 unknown keys
        for stmt in clip.statements + ([s for s in clip.header] if clip.index == self.doc.clips[0].index else []):
            if stmt.key not in KNOWN_KEYS:
                self.add("AVPL-L128", ctx, stmt, f"{stmt.key} is not a known AVPL key.",
                         "Check the spelling against the field catalog in docs/SPEC.md section 4.")

        # L125 kind / target and wrong-kind fields
        if profile is not None:
            kind_stmt = clip.get("KIND")
            if kind_stmt is not None and ctx.kind != profile.get("kind"):
                self.add("AVPL-L125", ctx, kind_stmt,
                         f"KIND {ctx.kind} does not match target {profile['id']} (kind {profile.get('kind')}).",
                         "Pick a target profile of the same kind, or change KIND.")
        wrong = STILL_ONLY if ctx.kind == "video" else VIDEO_ONLY if ctx.kind == "still" else ()
        for stmt in stmts:
            if stmt.key in wrong:
                self.add("AVPL-L125", ctx, stmt, f"{stmt.key} is not used on a {ctx.kind}.",
                         "Move the field to the right kind of document, or drop it.")

        if ctx.kind == "video":
            self._video_rules(ctx, stmts)
        self._common_rules(ctx, stmts)
        self._layer_rules(ctx)
        self._reference_term_rules(ctx)

    def _video_rules(self, ctx: ClipContext, stmts: list[Statement]) -> None:
        clip = ctx.clip
        profile = ctx.profile or {}
        self._motion_specificity_rules(ctx)
        lint_cfg = profile.get("lint") or {}
        frames = (profile.get("frames") or {}).get("supports", [])
        start_only = bool(lint_cfg.get("require_stopping_pose")) or frames == ["first"]
        start = clip.get("START")
        end = clip.get("END")
        movers = [parse_mover(s) for s in clip.movers()]
        camera_stmts = clip.all("CAMERA")
        stagger = clip.get("STAGGER")

        # L104 FRAME
        frame = clip.get("FRAME")
        frame_ok = frame is not None and frame.value.strip().lower() in {"camera pov", "character pov"}
        if not frame_ok:
            for stmt in stmts:
                if stmt.key not in {"START", "END", "MID", "MOVER", "CAMERA", "HOLD", "STAGGER", "TRANSFORM", "OFFSCREEN",
                                    "ENTER", "EXIT"}:
                    continue
                words = []
                for m in DIRECTION_RE.finditer(stmt.value):
                    w = m.group(1).lower().replace(" ", "-")
                    if w not in words:
                        words.append(w)
                if words:
                    # Anchor on an unclear FRAME line when there is one; otherwise on the first direction word.
                    anchor = frame if frame is not None else stmt
                    self.add("AVPL-L104", ctx, anchor,
                             f"Direction words ({', '.join(words)}) are used, but FRAME does not say whether they are camera POV or character POV.",
                             "Add FRAME: camera POV or FRAME: character POV for the whole clip.",
                             path="FRAME" if frame is not None else None)
                    break

        # Movers: L101, L120, L121, L110, L139, L122, L134
        for mp in movers:
            stmt = mp.stmt
            action = mp.action.text if mp.action else ""
            verbs = [m for m in self.vocab.find(action, ACTION_GROUPS)]
            beats: list[str] = []
            for m in verbs:
                if m.id not in beats and m.id not in END_STATE_VERBS:
                    beats.append(m.id)
            if len(beats) >= 2:
                self.add("AVPL-L101", ctx, stmt,
                         f"Mover {stmt.number} has more than one action beat ({', then '.join(beats)}).",
                         "Give each mover a single action. Split a second beat into another clip and cut on a still pose.")
            if action and not self.vocab.find(action):
                self.add("AVPL-L120", ctx, stmt,
                         f"Mover {stmt.number} action {action!r} is not a vocab id or alias.",
                         "Use a term from vocab/ (for example walk, drift, open) or add one to a vocab file.")
            if mp.end is None:
                self.add("AVPL-L121", ctx, stmt, f"Mover {stmt.number} is missing an end state.",
                         "End the mover line with end: <pose> so the last frame can be trimmed cleanly.")
            text = stmt.value
            if re.search(r"\b(revers\w*|backwards?|ping[- ]?pong|boomerang|rewind\w*)\b", text, re.I) and re.search(r"\bloop\w*\b", text, re.I):
                if not any(m.id in OSCILLATING for m in verbs):
                    self.add("AVPL-L110", ctx, stmt,
                             "One-direction motion is asked to reverse back to the start in order to fake a loop.",
                             "Do not reverse one-direction motion as a loop. Ping-pong only a motion that already oscillates (for example a sway). For a walk, shoot or trim a clean hold instead.")
            if any(m.group == "impact" for m in verbs) and mp.contact is None:
                impact = next(m.id for m in verbs if m.group == "impact")
                self.add("AVPL-L139", ctx, stmt,
                         f"Mover {stmt.number} is an impact ({impact}) with no explicit contact time.",
                         "Add contact: 0.6s (or at=0.6s) to the MOVER line and keep anticipation small. On the 2026-11-20 field test a strike asked for 'within the first second' landed at about 1.2 s (single run).")
            dir_text = " ".join(f.text for f in [mp.direction, mp.amount, *mp.extra] if f is not None)
            residual = re.sub(r"screen[- ]?(left|right)\s*->", " ", dir_text, flags=re.I)
            sides = {m.group(1).lower() for m in re.finditer(r"screen[- ]?(left|right)", residual, re.I)}
            toward = bool(re.search(r"toward(?:s)? (?:the )?camera", residual, re.I))
            away = bool(re.search(r"away from (?:the )?camera", residual, re.I))
            if len(sides) > 1 or (toward and away):
                found = "screen-right and screen-left" if len(sides) > 1 else "toward and away from camera"
                self.add("AVPL-L122", ctx, stmt,
                         f"Mover {stmt.number} states contradictory directions ({found} at the same time).",
                         "Give the mover one direction for the clip. This check is heuristic (keyword/field-level); promote to error once proven.",
                         heuristic=True)
            side = travel_side(mp.direction.text if mp.direction else None)
            has_pose = mp.end is not None or end is not None
            if side and has_pose and is_character_subject(mp.subject.text if mp.subject else None):
                pose_texts = [mp.end or ""]
                if end is not None:
                    pose_texts.append(" ".join(f.text for f in description_fields(end)))
                pose_texts.extend(h.value for h in clip.all("HOLD"))
                if not any(FACING_RE.search(t) for t in pose_texts):
                    self.add("AVPL-L134", ctx, stmt,
                             f"Mover {stmt.number} travels toward {side}, but the stopping pose does not restate facing.",
                             f"Add 'still facing {side}' to end:, END, or HOLD. On the 2026-11-20 field test a mover that ran screen-right ended facing the camera (single run). This check is heuristic.",
                             heuristic=True)

        # L102 / L123 / L133 camera
        if len(camera_stmts) > 1:
            self.add("AVPL-L102", ctx, camera_stmts[1],
                     f"This clip has {len(camera_stmts)} CAMERA lines; a clip may name one camera move.",
                     "Keep at most one CAMERA line per clip. A combined term such as arc-rise belongs on one line, not two.")
        camera = camera_stmts[-1] if camera_stmts else None
        move_ids: list[str] = []
        if camera is not None:
            head = camera.fields[0].text if camera.fields else ""
            moves = self.vocab.find(head, ["camera_moves"])
            move_ids = [m.id for m in moves]
            # Compound terms (components=) count as one named move; see Vocab.effective_move_ids.
            unique = self.vocab.effective_move_ids(move_ids)
            if not moves and head:
                self.add("AVPL-L120", ctx, camera, f"Camera move {head!r} is not a vocab id or alias.",
                         "Use a camera_moves term such as static, push-in, pan-left, or truck-right.")
            if "static" in unique and len(unique) > 1:
                others = [m for m in unique if m != "static"]
                self.add("AVPL-L123", ctx, camera,
                         f"CAMERA is static/locked and also names a move ({', '.join(others)}).",
                         "Choose static (no move) or one named move, not both.")
            elif len(unique) > 1:
                self.add("AVPL-L102", ctx, camera,
                         f"This clip names more than one camera move ({' and '.join(unique)}).",
                         "Keep at most one camera move per clip. A hyphenated combined term such as arc-rise counts as one named move. Naming its components separately (arc, then pedestal-up) is two moves: split the second into another clip and cut on a beat.")
            elif camera.fields and len(camera.fields) > 1 and "static" in unique:
                second = self.vocab.find(camera.fields[1].text, ["camera_moves"])
                others = [m.id for m in second if m.id != "static"]
                if others:
                    self.add("AVPL-L123", ctx, camera,
                             f"CAMERA is static/locked and also names a move ({', '.join(others)}).",
                             "Choose static (no move) or one named move, not both.")
            if unique and unique[0] in {"static", "truck-left", "truck-right"} and len(unique) == 1:
                pool = [camera.value] + [s.value for s in clip.all("KEEP")] + [s.value for s in clip.all("HOLD")]
                pool += [rewrite_parts(s.value)[1] or "" for s in clip.all("AVOID")]
                if not any(ANTI_PUSH_RE.search(t) for t in pool):
                    wording = (profile.get("compile") or {}).get("anti_push") if unique[0] == "static" else (profile.get("compile") or {}).get("truck")
                    self.add("AVPL-L133", ctx, camera,
                             f"CAMERA is {unique[0]}, but the clip has no anti-push line. On the 2026-11-20 Grok Imagine field test, locked and truck shots came out as push-ins of about 1.6-2x (single run).",
                             "Say it in the source, for example CAMERA: static | locked, does not move or zoom, or KEEP: subjects stay the same size in frame."
                             + (f" The {profile['id']} compiler emits: '{wording.replace('{side}', 'left/right')}'." if wording else ""))

        # L103 motion-only
        if lint_cfg.get("motion_only") and has_file(start):
            for stmt in stmts:
                if stmt.key not in {"MOVER", "CAMERA", "HOLD", "STAGGER", "TRANSFORM", "END"}:
                    continue
                hits: list[str] = []
                for m in STYLE_RE.finditer(stmt.value):
                    w = m.group(1).lower()
                    if w == "grain" and "film grain" in hits:
                        continue
                    if w not in hits:
                        hits.append(w)
                if hits:
                    self.add("AVPL-L103", ctx, stmt,
                             f"Motion fields re-describe style and look already carried by the start frame ({', '.join(hits)}).",
                             "On image-to-video targets, write motion only. Put look in the still, and use KEEP to hold it (KEEP may name a prop's shape and colour). This check is heuristic (keyword/field-level); promote to error once proven.",
                             heuristic=True)

        # L105 stopping pose
        has_hold = bool(clip.all("HOLD"))
        end_desc = bool(end is not None and description_fields(end))
        mover_end = any(mp.end for mp in movers)
        if not (has_hold or end_desc or mover_end):
            missing = [f"mover {mp.stmt.number}" for mp in movers]
            anchor = movers[0].stmt if movers else (camera or start)
            parts = "no HOLD, no END stopping pose"
            parts += (", and " + " and ".join(missing) + (" has" if len(missing) == 1 else " have") + " no end state") if missing else ", and no mover end state"
            self.add("AVPL-L105", ctx, anchor,
                     f"This {'start-frame-only ' if start_only else ''}target has no stopping pose: {parts}.",
                     "Add a clearly held end pose (END or mover end: plus HOLD). Generate a little extra and trim locally if needed.",
                     severity="error" if start_only else "warning")

        # L106 start/end compatibility
        if start is not None and end is not None:
            s_text = " ".join(f.text for f in description_fields(start)).lower()
            e_text = " ".join(f.text for f in description_fields(end)).lower()
            problems = []
            people = re.search(r"\b(a second person|another person|a companion|someone else|a stranger|a new person|a second figure|two people|both people)\b", e_text)
            if people and people.group(1) not in s_text:
                problems.append("a second person appears")
            for m in re.finditer(r"\bthe (\w+) (?:is gone|has gone|disappears|vanishes|has vanished|is missing)\b", e_text):
                if m.group(1) in s_text:
                    problems.append(f"the {m.group(1)} disappears")
            wardrobe = re.search(r"\b(?:now wears|wears|changes into|is now wearing|now wearing)\s+(?:an?\s+)?([\w\s-]+?)(?:,|$)", e_text)
            if wardrobe and wardrobe.group(1).strip() not in s_text:
                problems.append(f"the wardrobe changes ({wardrobe.group(1).strip()})")
            if problems:
                joined = problems[0] if len(problems) == 1 else ", ".join(problems[:-1]) + ", and " + problems[-1]
                self.add("AVPL-L106", ctx, end,
                         f"START and END are not compatible: {joined}. Only pose or small framing should differ.",
                         "Edit the end description (or the end still, when one is used) from the start. Keep identity, people, props, and wardrobe; change only the pose or a small framing shift. This check is heuristic (keyword/field-level); promote to error once proven.",
                         heuristic=True)

        # L107 transform split
        transform = clip.get("TRANSFORM")
        if transform is not None:
            f = [x.text for x in transform.fields] + [""] * 6
            typ = self.vocab.lookup(f[3], ["transforms"]) if f[3] else None
            large = (typ is not None and typ["id"] in LARGE_TRANSFORMS) or bool(re.search(r"\b(fully|becomes?|into an?|tall|grows?)\b", f[2], re.I))
            followed = any(s.key == "CUT" for s in clip.statements) and clip.index != max(c.index for c in self.doc.clips)
            if large and not followed:
                self.add("AVPL-L107", ctx, transform,
                         f"This is a large transformation ({f[0]}: {f[1]} to {f[2]}{', ' + typ['id'] if typ else ''}) packed into one clip.",
                         "Split into CLIP 1 (before) and CLIP 2 (after) with an explicit CUT: hard|dissolve|match|flash line between them. Do not rely on one long morph or a comment in place of CUT.")
            if f[3] and typ is None:
                self.add("AVPL-L120", ctx, transform, f"TRANSFORM type {f[3]!r} is not a transforms vocab id or alias.",
                         "Use a transforms term such as morph, dissolve, burst, grow, or ignite.")

        # L108 / L119 crowds and stagger
        crowd = [mp for mp in movers if mp.subject and CROWD_RE.search(mp.subject.text)]
        fired_108 = False
        if crowd:
            vague = [mp for mp in crowd if (mp.direction.text.strip().lower() if mp.direction else "") in VAGUE_DIR]
            if stagger is None or vague:
                reasons = []
                if len(movers) == 1:
                    reasons.append("A crowd is treated as a single mover")
                else:
                    reasons.append("Several groups move")
                if vague:
                    reasons.append("no per-group direction")
                if stagger is None:
                    reasons.append("no STAGGER line")
                msg = reasons[0] + " with " + " and ".join(reasons[1:]) + "." if len(reasons) > 1 else reasons[0] + "."
                self.add("AVPL-L108", ctx, crowd[0].stmt, msg,
                         "Split the crowd into groups, name each group's direction, stagger their timing, and keep a few readable figures in front.")
                fired_108 = True
        travelling = [mp for mp in movers if _travels(mp, self.vocab)]
        if len(travelling) >= 2 and stagger is None and not fired_108:
            self.add("AVPL-L119", ctx, travelling[1].stmt,
                     f"{len(travelling)} movers travel and there is no STAGGER line.",
                     "Add STAGGER with an order (who starts first, who follows a beat later).")

        # L109 / L124 duration
        dur_stmt = clip.get("DURATION")
        seconds = parse_seconds(dur_stmt.value) if dur_stmt is not None else None
        if seconds is not None:
            limits = (profile.get("limits") or {})
            official = limits.get("duration_seconds")
            if official and official.get("status") in {"published", "tested"} and not (official["min"] <= seconds <= official["max"]):
                self.add("AVPL-L124", ctx, dur_stmt,
                         f"DURATION {_fmt(seconds)}s is outside the official {official['min']}-{official['max']}s range for {profile['id']}.",
                         "Use a duration inside the profile's published range.")
            rec = limits.get("recommended_duration_seconds")
            if rec:
                action = any(
                    m.id not in ATMOS_VERBS
                    for mp in movers if mp.action
                    for m in self.vocab.find(mp.action.text, ACTION_GROUPS)
                )
                amin, amax = rec.get("action_min", 3), rec.get("action_max", 5)
                tmin, tmax = rec.get("atmosphere_min", 5), rec.get("atmosphere_max", 10)
                if action and not (amin <= seconds <= amax):
                    self.add("AVPL-L109", ctx, dur_stmt,
                             f"A {_fmt(seconds)}s action clip is outside the working {amin}-{amax}s action convention (atmosphere clips may run {tmin}-{tmax}s).",
                             f"Shorten an action clip to about {amin}-{amax}s, or recast it as a slow atmosphere shot if that is the intent. This convention is unverified, not a published cap.")
                elif not action and not (amin <= seconds <= tmax):
                    self.add("AVPL-L109", ctx, dur_stmt,
                             f"A {_fmt(seconds)}s atmosphere or camera clip is outside the working {tmin}-{tmax}s atmosphere convention.",
                             "Keep atmosphere and slow-camera clips at about 5-10s. This convention is unverified, not a published cap.")

        # L111 / L117 frames
        for mid in clip.all("MID"):
            if "mid" not in frames:
                self.add("AVPL-L117", ctx, mid,
                         f"MID is used, but {profile.get('id', 'the target')} supports {_frames_text(frames)}.",
                         "Drop the MID key on this target, or pick a profile that supports mid keyframes.")
            if not MID_JUSTIFY_RE.search(mid.value):
                self.add("AVPL-L111", ctx, mid,
                         "MID has no turn, impact, reveal, or missed state change as justification.",
                         "Say why the mid keyframe is needed (a turn, impact, reveal, or state change the model misses), or drop it.")
        if end is not None and has_file(end):
            if "last" not in frames:
                self.add("AVPL-L117", ctx, end,
                         f"END pins a last-frame file, but {profile.get('id', 'the target')} supports {_frames_text(frames)}.",
                         "Drop the END file= pin. Keep END as a stopping-pose description, and let the model arrive there from the first frame.")
            elif not _same_start_end_loop(start, end, clip) and not EDIT_RE.search(" ".join(f.text for f in description_fields(end))):
                self.add("AVPL-L113", ctx, end,
                         "The END still is not described as an edit of the start still.",
                         "Make the end still from the start (same lens, light, palette, outfit, background) and say so, for example 'an edit of the start, same light'. For a seamless loop, set LOOP: first-last and use the same file= on START and END.")

        # L147: LOOP first-last is a last-frame pin; refuse it on start-frame-only profiles.
        loop = clip.get("LOOP")
        if loop is not None:
            mode = _loop_mode(loop.value)
            if mode != "first-last":
                self.add("AVPL-L147", ctx, loop,
                         f"LOOP {loop.value!r} is not a known mode.",
                         "Use LOOP: first-last (aliases: first=last, seamless) for a loop that pins the same image as first and last frame.")
            elif "last" not in frames:
                self.add("AVPL-L147", ctx, loop,
                         f"LOOP is first-last, but {profile.get('id', 'the target')} supports {_frames_text(frames)} and cannot pin last=first.",
                         "Use grok-imagine-video-builtin-flf (or another profile whose frames.supports includes last) and pass the same file as first and last. On a start-frame-only target, describe a return to the start pose in END text; do not claim a seamless last-frame pin.")

        # L112 start still advisory (without a project sheet; with one, L131 checks the asset status)
        if self.project is None and start is not None and has_file(start) and DRAFT_RE.search(start.value):
            self.add("AVPL-L112", ctx, start,
                     "The start still looks like a draft or work in progress.",
                     "Use an approved, final-quality start still: style, light, characters, and recurring objects should already be right.")

        # L118 KEEP
        if not clip.all("KEEP"):
            self.add("AVPL-L118", ctx, None, "This motion clip has no KEEP line.",
                     "Add KEEP with the constants that must not drift (people count, props, identity).",
                     path="KEEP", line=clip.first_line(), column=1)

        # L130 large move on first+last target
        if "last" in frames and has_file(end) and camera is not None:
            layered = clip.get("LAYERED")
            is_layered = layered is not None and layered.value.strip().lower() in {"true", "yes"}
            if not clip.all("MID") and not is_layered:
                detail = self._large_move(camera, profile)
                if detail:
                    self.add("AVPL-L130", ctx, camera,
                             f"A large camera move ({detail}) is used on a first+last-frame target with no MID key and no LAYERED flag.",
                             "Add a MID still for a turn, impact, or missed state, or set LAYERED: true for a layered camera pass. Thresholds are profile-tunable and unverified.")

        # L131 start asset approval
        if self.project is not None and start is not None and has_file(start):
            file = start.attrs()["file"]
            asset = self.project.asset_by_file(file)
            if asset is None:
                self.add("AVPL-L131", ctx, start,
                         f"START file={file} is not listed in the project sheet's [[assets]].",
                         "Add the still to [[assets]] with status = \"approved\" once it is signed off. L131 applies when a project sheet is loaded.")
            elif asset.get("status") != "approved":
                self.add("AVPL-L131", ctx, start,
                         f"START file={file} is listed on the project sheet with status={asset.get('status')}, not approved.",
                         "Use an asset whose status is approved, or update the project sheet after the still is signed off. L131 applies when a project sheet is loaded.")

    def _large_move(self, camera: Statement, profile: dict[str, Any]) -> str | None:
        th = ((profile.get("lint") or {}).get("large_camera_move") or {})
        push = th.get("push_meters", 3)
        arc = th.get("arc_degrees", 30)
        lens = th.get("lens_change_mm", 15)
        status = th.get("status", "unverified")
        for m in re.finditer(r"(?:(\w+)\s+)?(\d+(?:\.\d+)?)\s?(m|meters?|metres?|ft|feet)(?![\w-])", camera.value, re.I):
            meters = float(m.group(2)) * (0.3048 if m.group(3).lower() in {"ft", "feet"} else 1.0)
            if meters >= push:
                shown = f"{m.group(1) + ' ' if m.group(1) else ''}{m.group(2)} {m.group(3)}"
                return f"{shown}, at or above the profile push_meters threshold of {_fmt(push)}, status {status}"
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:°|deg|degrees)", camera.value, re.I):
            if float(m.group(1)) >= arc:
                return f"{m.group(0)}, at or above the profile arc_degrees threshold of {_fmt(arc)}, status {status}"
        mms = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s?mm(?![\w-])", camera.value)]
        if len(mms) >= 2 and max(mms) - min(mms) >= lens:
            return f"lens change {_fmt(min(mms))}mm to {_fmt(max(mms))}mm, at or above the profile lens_change_mm threshold of {_fmt(lens)}, status {status}"
        m = LARGE_WORDS_RE.search(camera.value)
        if m:
            return f"qualitative '{m.group(1)}'"
        return None

    def _motion_specificity_rules(self, ctx: ClipContext) -> None:
        """AVPL-L154 (prose exceeds the level) and AVPL-L155 (invalid level)."""
        if ctx.kind != "video":
            return
        resolved = motion_spec.resolve(
            ctx.clip, ctx.profile, project=self.project, config=self.opt.config, doc=self.doc)
        stmt = resolved["statement"]
        if resolved["invalid"]:
            where = resolved["source"]
            self.add(
                "AVPL-L155", ctx, stmt,
                f"motion_specificity {resolved['invalid']!r} ({where}) is not a known level.",
                "Use loose, guided, or choreographed. Stills omit the field.",
                path=stmt.path if stmt is not None else "MOTION_SPECIFICITY",
                severity="error",
            )
            return
        level = resolved["level"]
        if level is None:
            return
        caps = motion_spec.limits_for(level, ctx.profile, self.opt.config)
        for prose, src in motion_spec.clip_motion_sources(ctx.clip):
            over = motion_spec.exceeds(prose, level, caps)
            if not over:
                continue
            self.add(
                "AVPL-L154", ctx, src,
                f"{src.path} motion text is more specific than motion_specificity={level} "
                f"({motion_spec.describe_over(over)}).",
                "The compiler drops step-by-step beats and time spans at loose, and keeps "
                "one start beat and one end beat at guided. Loosen the action line, raise "
                "the level (MOTION_SPECIFICITY, project, or config), or raise the caps in "
                "config [motion_specificity_limits] or profile [lint.motion_specificity].",
            )

    def _common_rules(self, ctx: ClipContext, stmts: list[Statement]) -> None:

        profile = ctx.profile or {}
        strategy = (profile.get("avoid") or {}).get("strategy")
        # L114 numeric camera values
        for stmt in stmts:
            if stmt.key not in {"CAMERA", "COMPOSITION", "MID"} or "source" in stmt.attrs():
                continue
            values = []
            for m in NUMERIC_RE.finditer(stmt.value):
                v = f"{m.group(1)} {m.group(2)}" if m.group(2).lower() not in {"mm", "cm"} else f"{m.group(1)}{m.group(2)}"
                if v not in values:
                    values.append(v)
            if values:
                self.add("AVPL-L114", ctx, stmt,
                         f"Numeric camera distance or lens values ({', '.join(values)}) have no source= attribute.",
                         "Add source= on the same field or statement, pointing at the measured camera data, or switch to a qualitative term such as 50mm-feel or a small push-in. Any camera distance (m, ft, and similar) or lens number (mm) needs source=. Do not invent the numbers.")
        # L116 / L126 AVOID
        for stmt in stmts:
            if stmt.key != "AVOID":
                continue
            left, right = rewrite_parts(stmt.value)
            if right is None and strategy == "positive_rewrite":
                self.add("AVPL-L116", ctx, stmt,
                         f"AVOID {left!r} has no => rewrite, and this target has no negative prompt.",
                         f"Write AVOID: {left} => <what should be in frame instead>, so the hold can be placed in the positive prompt.")
            elif right is not None and not right:
                self.add("AVPL-L126", ctx, stmt, f"AVOID {left!r} has => but an empty rewrite.",
                         "Write the positive hold after =>, for example => only the people already in the start frame.")
        # L120 CUT value
        for stmt in ctx.clip.statements:
            if stmt.key == "CUT" and self.vocab.lookup(stmt.value, ["transitions"]) is None:
                self.add("AVPL-L120", ctx, stmt, f"CUT {stmt.value!r} is not a transitions vocab id or alias.",
                         "Use CUT: hard, dissolve, match, or flash.")
        # L138 hidden thing named
        for stmt in stmts:
            if stmt.key not in {"KEEP", "HOLD", "AVOID"}:
                continue
            if stmt.key == "AVOID":
                right = rewrite_parts(stmt.value)[1]
                items = [right] if right else []
            else:
                fields = stmt.fields[1:] if stmt.key == "HOLD" and stmt.fields and re.match(r"^(last\s+)?[\d.]+\s*s$", stmt.fields[0].text.strip(), re.I) else stmt.fields
                items = [rewrite_parts(f.text)[1] or rewrite_parts(f.text)[0] for f in fields]
            for item in items:
                if not item or "off-screen" in item.lower() or "off screen" in item.lower():
                    continue
                m = HIDE_RE.search(item)
                if not m:
                    continue
                noun = _hidden_noun(item)
                what = f"the {noun}" if noun else "an object"
                self.add("AVPL-L138", ctx, stmt,
                         f"{stmt.key} names {what}, which is meant to stay hidden or absent ({item.strip()!r}). On the 2026-11-20 field test, naming a hidden object brought it into frame in 2 of 2 runs.",
                         f"Describe what is visible instead and do not name the hidden thing, for example {stmt.key}: {item.strip()} => <what fills that part of the frame>. Only the right-hand side is compiled. This check is heuristic; on high negation-sensitivity targets it is an error by default. Set hidden_word_check = \"warn\" to keep it a warning.",
                         severity=self._hidden_severity(ctx), heuristic=True)
                break
        self._lint_never_items(ctx)

    # ------------------------------------------------------------ ENTER / EXIT (A2)
    def _reference_term_rules(self, ctx: ClipContext) -> None:
        """AVPL-L156: a marked pose or garment-length term that is not in the vocabulary.

        Only text the author marked (``pose: ...``, ``hem: ...``, ``skirt length: ...``)
        is read, so ordinary prose never raises the hint. The result is an ``info``
        diagnostic: it never fails a run and never changes a compiled prompt.
        Film-header lines are checked once, with the first clip (as AVPL-L128 does).
        """
        skip = {"PROVENANCE", "LAYERS", "SPLIT", "NOTES"}
        stmts = list(ctx.clip.statements)
        if ctx.clip.index == self.doc.clips[0].index:
            stmts += list(ctx.clip.header)
        for stmt in stmts:
            if stmt.key in skip:
                continue
            for term in reference_terms.find_unknown(stmt.value, self.vocab):
                kind = reference_terms.describe(term.group)
                if term.suggestions:
                    hint = f"Did you mean {', '.join(term.suggestions)}? Known {kind} terms: avpl list-vocab --group {term.group}."
                else:
                    hint = (f"If it is a new {kind} term, keep it. To get it checked, add it to "
                            f"vocab/{term.group}.toml. Known terms: avpl list-vocab --group {term.group}.")
                self.add("AVPL-L156", ctx, stmt,
                         f"{kind} {term.raw!r} is not in the {term.group} vocabulary.",
                         hint, heuristic=True)

    def _layer_rules(self, ctx: ClipContext) -> None:
        """L148 to L151: the LAYERS / SPLIT plan of one clip (proposals 14 to 16).

        Only the clip's own statements are read, so a film-header line is not
        reported once per clip. Nothing here depends on the target profile: the
        plan is data for a local compositor, not a model prompt.
        """
        if ctx.clip.index == self.doc.clips[0].index:
            for stmt in ctx.clip.header:
                if stmt.key in ("LAYERS", "SPLIT"):
                    self.add("AVPL-L148", ctx, stmt, f"{stmt.key} in a film header has no effect.",
                             "Put LAYERS and SPLIT inside the CLIP they describe; each clip has its own stack.")
        analysis = layers.analyze(ctx.clip.statements)
        for issue in analysis.issues:
            self.add(LAYER_ISSUE_CODES[issue.kind], ctx, issue.stmt, issue.message, issue.hint)
        count = layers.top_level_count(analysis)
        if analysis.layers is not None and count > layers.COARSE_LAYER_LIMIT:
            self.add("AVPL-L151", ctx, analysis.layers.stmt,
                     f"LAYERS lists {count} top-level layers (more than about {layers.COARSE_LAYER_LIMIT}).",
                     "Split coarse first: list about a dozen parts, then use SPLIT: <part> | order: ... "
                     "to split one part again.")

    def _lint_provenance(self) -> None:
        """L152 and L153: PROVENANCE records (proposal 17), read once over the whole document."""
        records, issues = layers.provenance_records(self.doc.statements)
        for issue in issues:
            self.add("AVPL-L152", None, issue.stmt, issue.message, issue.hint)
        for name, stmt in layers.missing_provenance(self.doc.statements, records):
            self.add("AVPL-L153", None, stmt,
                     f"{name} is used here but has no PROVENANCE record.",
                     f"Add PROVENANCE: file={name} | generator: <tool> | prompt_ref: <saved prompt file>.")

    def _lint_entrances(self, contexts: list[ClipContext]) -> None:
        offscreen: dict[str, tuple[int, Statement]] = {}
        for ctx in contexts:
            clip = ctx.clip
            entered: set[str] = set()
            for stmt in clip.all("ENTER") + clip.all("EXIT"):
                ent = parse_entrance(stmt, self.vocab)
                if stmt.key == "ENTER":
                    entered.add(subject_key(ent.subject))
                if ent.via_raw and not ent.via_known:
                    self.add("AVPL-L120", ctx, stmt,
                             f"{stmt.key} via {ent.via_raw!r} is not an entrances vocab id or alias.",
                             "Use via=walk, run, fly, drop, rise, portal, teleport, beam, fade, materialize, or shadow (vocab/entrances.toml). The default is walk.")
                if ent.side_raw and ent.side is None:
                    self.add("AVPL-L120", ctx, stmt,
                             f"{stmt.key} side {ent.side_raw!r} is not a known side.",
                             "Use screen-left, screen-right, top, bottom, behind-camera, background, or foreground (viewer-relative).")
                if ent.stage_form:
                    self.add("AVPL-L143", ctx, stmt,
                             f"{stmt.key} uses the theatre direction {ent.stage_form} (actor-relative); it was read as {ent.side} (viewer-relative).",
                             f"Write {'from' if stmt.key == 'ENTER' else 'to'}={ent.side} to say it directly. AVPL sides are viewer-relative: screen-left is the viewer's left; theatre stage-right is the actor's right, which is screen-left.",
                             heuristic=True)
                if ent.is_effect and not ent.end:
                    self.add("AVPL-L142", ctx, stmt,
                             f"{stmt.key} via {ent.via} has no end state for the effect, so the {ent.via} effect may linger in frame.",
                             "Add an end: field that says how the effect finishes, for example 'end: the ring closes and is gone' or 'end: the shimmer fades out'. Untested wording; heuristic.",
                             heuristic=True)
            # An OFFSCREEN subject that is also a MOVER in the same clip needs an ENTER.
            movers = {subject_key(m.fields[0].without_attrs()): m for m in clip.movers() if m.fields}
            for stmt in clip.statements:
                if stmt.key == "OFFSCREEN" and stmt.fields:
                    k = subject_key(stmt.fields[0].without_attrs())
                    if k in movers and k not in entered:
                        offscreen.setdefault(k, (clip.index, stmt))
            # Present in this clip without an ENTER (or a CUT since it went off screen)?
            present = self._present_subjects(clip)
            for key, (origin, off_stmt) in list(offscreen.items()):
                if key in entered:
                    del offscreen[key]
                    continue
                if key in present:
                    where = "this clip" if origin == clip.index else f"clip {origin}"
                    self.add("AVPL-L141", ctx, present[key],
                             f"{off_stmt.value.split('|')[0].strip()} is off screen ({off_stmt.key} in {where}, line {off_stmt.line}) but appears here with no ENTER and no CUT in between.",
                             "Add ENTER: subject | from=<side> | via=walk (or portal, teleport, ...) | at=<time>, or put a CUT between the clips if this is a new shot.",
                             heuristic=True)
                    del offscreen[key]
            for key in entered:
                offscreen.pop(key, None)
            for stmt in clip.statements:
                if stmt.key in ("OFFSCREEN", "EXIT") and stmt.fields:
                    k = subject_key(stmt.fields[0].without_attrs())
                    if not k or (stmt.key == "OFFSCREEN" and k in entered):
                        continue
                    offscreen.setdefault(k, (clip.index, stmt))
            if any(s.key == "CUT" for s in clip.statements):
                offscreen.clear()

    def _present_subjects(self, clip: Clip) -> dict[str, Statement]:
        out: dict[str, Statement] = {}
        for mover in clip.movers():
            if mover.fields:
                out.setdefault(subject_key(mover.fields[0].without_attrs()), mover)
        for stmt in clip.statements:
            if stmt.key in ("START", "END", "MOVER", "HOLD"):
                for m in REF_RE.finditer(stmt.value):
                    out.setdefault(m.group(1).lower(), stmt)
        return out

    # ------------------------------------------------------------ MCRF
    def _lint_mcrf(self, ctx: ClipContext) -> None:
        clip = ctx.clip
        fid = clip.get("FIDELITY")
        if fid is not None:
            mode, _count, raw = mcrf.parse_fidelity(fid)
            if mode is None:
                self.add("AVPL-L120", ctx, fid, f"FIDELITY {raw!r} is not a known mode.",
                         "Use FIDELITY: mcrf (compact, the default), mcrf-full (the full MCRF Standard text), or off.")
                return
        mode, stated, fid = self.compiler.mcrf_mode(clip)
        if mode is None:
            return
        anchor = fid or clip.get("CHARACTERS")
        roster = self.compiler.mcrf_roster(clip)
        # L144: no signature details
        for char, _stmt in roster:
            if not mcrf.signature_list(char):
                self.add("AVPL-L144", ctx, anchor,
                         f"MCRF is on, but @{char['id']} has no signature details on the project sheet.",
                         f"Add signature = [\"...\", \"...\"] to @{char['id']} on the project sheet: the outfit, colors, gear, or markings that tell this character apart. MCRF compiles them into the roster lock and the review checklist.")
        # L145: look-alikes / shared props with no distinguishing line (F5)
        for i in range(len(roster)):
            for j in range(i + 1, len(roster)):
                a, b = roster[i][0], roster[j][0]
                reason = _lookalike(a, b)
                if reason:
                    self.add("AVPL-L145", ctx, anchor,
                             f"@{a['id']} and @{b['id']} {reason}, and nothing on the sheet tells them apart.",
                             "Give each a signature that differs (shape, color, insignia, or which hand holds what), and name the prop's shape and color in KEEP when several similar props share the frame (FINDINGS F5).",
                             heuristic=True)
        # L146: roster count vs stated count and referenced characters
        stated_text = None
        if stated is None:
            for key in ("SUBJECT", "START"):
                stmt = clip.get(key)
                if stmt is not None and mcrf.stated_count(stmt.value) is not None:
                    stated, stated_text = mcrf.stated_count(stmt.value), key
                    break
        n = len(roster)
        if stated is not None and n and stated != n:
            src = "FIDELITY count" if stated_text is None else f"{stated_text} text"
            self.add("AVPL-L146", ctx, anchor,
                     f"The {src} says {stated} characters, but the MCRF roster has {n} ({', '.join('@' + c['id'] for c, _ in roster)}).",
                     "Make the count, the CHARACTERS list, and the @ids in the frame agree; the roster lock compiles 'exactly N' from the roster.",
                     heuristic=True)
        chars_stmt = clip.get("CHARACTERS")
        if chars_stmt is not None and self.project is not None:
            listed = {c["id"] for c, _ in roster}
            extra = []
            for stmt in clip.effective():
                if stmt.key in ("CHARACTERS", "FIDELITY", "AVOID"):
                    continue
                for m in REF_RE.finditer(stmt.value):
                    ident = m.group(1).lower()
                    if self.project.character(ident) is not None and ident not in listed and ident not in extra:
                        extra.append(ident)
            if extra:
                self.add("AVPL-L146", ctx, chars_stmt,
                         f"The frame references {', '.join('@' + e for e in extra)}, which the CHARACTERS roster ({n}) does not list.",
                         "Add them to CHARACTERS or remove them from the frame; the MCRF roster lock counts only the CHARACTERS list.",
                         heuristic=True)

    def _never_severity(self, ctx: ClipContext) -> str | None:
        mode = self.never_check
        if mode == "off":
            return None
        if mode in ("info", "error"):
            return mode
        if mode == "warn":
            return "warning"
        sens = ((ctx.profile or {}).get("lint") or {}).get("negation_sensitivity")
        return "error" if sens == "high" else "info"

    def _hidden_severity(self, ctx: ClipContext) -> str:
        mode = self.hidden_word_check
        if mode == "error":
            return "error"
        if mode == "warn":
            return "warning"
        sens = ((ctx.profile or {}).get("lint") or {}).get("negation_sensitivity")
        return "error" if sens == "high" else "warning"

    def _lint_never_items(self, ctx: ClipContext) -> None:
        """L138 (A4): project 'never' items without a => rewrite compile as 'never X', naming X."""
        if self.project is None:
            return
        severity = self._never_severity(ctx)
        if severity is None:
            return
        sens = ((ctx.profile or {}).get("lint") or {}).get("negation_sensitivity") or "unknown"
        for char, stmt in self.compiler.characters_in_clip(ctx.clip):
            for item in char.get("never", []):
                left, right = rewrite_parts(item)
                if right is not None:
                    continue
                key = (str(char["id"]), item)
                if key in self._never_seen:
                    continue
                self._never_seen.add(key)
                self.add("AVPL-L138", ctx, stmt,
                         f"Project 'never' item for @{char['id']} has no => rewrite ({left.strip()!r}), so the prompt names it as 'never {left.strip()}'. Negation sensitivity for this target: {sens}. On the 2026-11-20 field test, naming a hidden object brought it into frame in 2 of 2 runs.",
                         f"On the project sheet write \"{left.strip()} => <what is visible instead>\". Only the right-hand side is compiled. Severity follows the profile negation_sensitivity (high = warning, otherwise info); set never_rewrite_check in config to off, info, warn, or error. Heuristic.",
                         severity=severity, heuristic=True)

    # ------------------------------------------------------------ compiled
    def _lint_compiled(self, ctx: ClipContext, build: ClipBuild) -> None:
        prompt = build.prompt
        seen: set[str] = set()
        for ident, line in build.unresolved:
            if ident in seen:
                continue
            seen.add(ident)
            self.add("AVPL-L135", ctx, None,
                     f"The compiled prompt contains the bare name {ident!r} (from @{ident}): no project sheet is loaded to describe it.",
                     "Load a project sheet (PROJECT: id or --project PATH) whose [[characters]] entry gives a look or label, so @ids compile to a visual description. The model does not know names.",
                     path="prompt", line=line or None, column=None)
        if self.project is not None:
            for ident, name in self.project.character_names():
                if re.search(rf"(?<![\w@]){re.escape(name)}(?!\w)", prompt):
                    src_line = None
                    for stmt in ctx.clip.effective():
                        if re.search(rf"(?<![\w@]){re.escape(name)}(?!\w)", stmt.value):
                            src_line = stmt.line
                            break
                    self.add("AVPL-L135", ctx, None,
                             f"The compiled prompt contains the character name {name!r} instead of a visual description.",
                             f"Write @{ident} so it compiles to the sheet's label or look. The model does not know names.",
                             path="prompt", line=src_line)

    def _prompt_fields(self, contexts: list[ClipContext], builds: dict[int, ClipBuild]) -> dict[str, Any]:
        stats: list[dict[str, Any]] = []
        for ctx in contexts:
            build = builds.get(ctx.clip.index)
            if build is None or ctx.profile is None:
                continue
            prompt_cfg = ctx.profile.get("prompt") or {}
            profile_cap = prompt_cfg.get("max_chars")
            count = len(build.prompt)
            if profile_cap is None:
                budget = ((ctx.profile.get("limits") or {}).get("max_chars") or {}).get(self.opt.language)
                if budget and count > budget["value"]:
                    sev = "error" if budget.get("status") in {"published", "tested"} else "warning"
                    self.add("AVPL-L115", ctx, None,
                             f"Compiled prompt is {count} characters, over the {budget['status']} {self.opt.language} working budget of {budget['value']}.",
                             "Shorten the prompt. This budget is a working figure, not a model cap.",
                             severity=sev, path="prompt")
                continue
            cap, source = self._cap(ctx.profile)
            ratio = self._ratio(ctx.profile)
            warn_at = math.ceil(Decimal(str(ratio)) * cap)
            family = self.repo.families.get(prompt_cfg.get("limit_ref", ""), {})
            effective = family.get("effective_chars")
            percent = round(100 * count / cap, 1)
            entry = {
                "clip": ctx.clip.index, "char_count": count, "char_cap": cap, "warn_ratio": ratio,
                "warn_at": warn_at, "char_percent": percent,
                "limit_ref": prompt_cfg.get("limit_ref"), "char_cap_source": source,
                "effective_chars": effective,
                "effective_exceeded": bool(effective is not None and count > effective),
            }
            stats.append(entry)
            eff_note = f" It also exceeds the informational effective length of {effective}." if entry["effective_exceeded"] else ""
            if count > cap:
                self.add("AVPL-L137", ctx, None,
                         f"Compiled prompt is {count} characters, which exceeds the cap of {cap} ({percent}%). The model would truncate. There is no override (unlike the cost cap). Count is Unicode code points of the final compiled prompt per clip.{eff_note}",
                         f"Shorten the compiled prompt to at most {cap} characters. This stop cannot be overridden; the model would truncate past the cap.",
                         path="prompt")
            elif count >= warn_at:
                self.add("AVPL-L136", ctx, None,
                         f"Compiled prompt is {count} characters, {percent}% of the cap of {cap} (warn at {warn_at}, {round(ratio * 100):g}%). Count is Unicode code points of the final compiled prompt per clip.{eff_note}",
                         f"Shorten the compiled prompt, or keep it below the warning threshold ({warn_at} characters at {ratio:g} of the effective cap). Config may lower the cap or change warn_ratio; it cannot raise the profile cap.",
                         path="prompt")
            elif entry["effective_exceeded"]:
                self.add("AVPL-L136", ctx, None,
                         f"Compiled prompt is {count} characters, which exceeds the informational effective length of {effective}. Some interfaces truncate around that length. The hard cap is {cap}. Count is Unicode code points of the final compiled prompt per clip.",
                         f"Shorten the compiled prompt to at most {effective} characters for interfaces that use the lower practical figure. The hard stop remains {cap} characters.",
                         path="prompt")
        if not stats:
            return {}
        top = max(stats, key=lambda s: (s["char_percent"], -s["clip"]))
        fields = {k: v for k, v in top.items() if k != "clip"}
        if self.doc.is_film:
            fields["prompt_lengths"] = [
                {k: s[k] for k in ("clip", "char_count", "char_cap", "warn_at", "char_percent")} for s in stats
            ]
        return fields

    def _cap(self, profile: dict[str, Any]) -> tuple[int, str]:
        base = int(profile["prompt"]["max_chars"])
        cap, source = base, "profile"
        cfg = (self.opt.config.get("prompt") or {}).get("max_chars")
        if cfg is not None:
            if cfg > base:
                raise UsageError(
                    f"Config [prompt].max_chars {cfg} is above the {profile['id']} cap of {base}; config may only lower the cap.",
                    code="AVPL-U007")
            cap, source = int(cfg), "config"
        if self.opt.prompt_max_chars is not None:
            if self.opt.prompt_max_chars > base:
                raise UsageError(
                    f"--prompt-max-chars {self.opt.prompt_max_chars} is above the {profile['id']} cap of {base}; it may only lower the cap.",
                    code="AVPL-U007")
            cap, source = int(self.opt.prompt_max_chars), "flag"
        return cap, source

    def _ratio(self, profile: dict[str, Any]) -> float:
        if self.opt.warn_ratio is not None:
            return float(self.opt.warn_ratio)
        cfg = (self.opt.config.get("prompt") or {}).get("warn_ratio")
        if cfg is not None:
            return float(cfg)
        prompt_cfg = profile.get("prompt") or {}
        if prompt_cfg.get("warn_ratio") is not None:
            return float(prompt_cfg["warn_ratio"])
        family = self.repo.families.get(prompt_cfg.get("limit_ref", ""), {})
        if family.get("warn_ratio") is not None:
            return float(family["warn_ratio"])
        return float(self.repo.limits.get("warn_ratio", 0.6))

    # ------------------------------------------------------------ cost
    def _cost(self, contexts: list[ClipContext], fields: dict[str, Any]) -> dict[str, Any] | None:
        if self.opt.cap is None:
            return None
        mode = self.opt.cost_cap_mode or self.opt.config.get("cost_cap_mode") or "stop"
        profiles = {c.clip.index: c.profile for c in contexts if c.profile is not None and c.kind == "video"}
        est = estimate([c.clip for c in contexts], profiles)
        cap = float(self.opt.cap)
        head: dict[str, Any] = {
            "cap": _num(cap), "cost_cap_mode": mode, "allow_over_cap": bool(self.opt.allow_over_cap),
            "override_available": False, "overridden": False,
        }
        approval = None
        if est is not None:
            over = est["total"] > cap
            ordered: dict[str, Any] = {}
            for key in ("currency", "total", "status", "resolution", "per_second", "first_frame_fee", "formula", "source",
                        "confidence", "basis"):
                if key in est:
                    ordered[key] = est[key]
            ordered["cap"] = _num(cap)
            ordered["over_cap"] = over
            ordered["note"] = est["note"]
            ordered["per_clip"] = est["per_clip"]
            head["cost_estimate"] = ordered
            if over:
                ctx0 = contexts[0]
                dur = next((c.clip.get("DURATION") for c in contexts if c.clip.get("DURATION") is not None), None)
                basis = self._basis(est)
                msg = f"Estimated cost {_money(est['total'])} {est['currency']} exceeds the supplied cap of {_money(cap)} {est['currency']} ({basis})."
                if mode == "warn":
                    self.add("AVPL-L132", ctx0, dur, msg,
                             "cost_cap_mode is warn, so this is a warning only. The toolkit never bills or calls a model. A warning is not permission to spend.",
                             severity="warning", path="DURATION")
                else:
                    head["override_available"] = True
                    approval = self._approval()
                    if approval is not None:
                        head["overridden"] = True
                        how = (f"recorded approval {approval.get('id') or approval.get('ref')}" if approval["source"] != "flag"
                               else "--allow-over-cap")
                        hint = ("The stop was downgraded to a logged warning because --approval-ref matched a project-sheet [[approvals]] entry."
                                if approval.get("id") else
                                "The stop was downgraded to a logged warning by an explicit override.")
                        diag = self.add("AVPL-L132", ctx0, dur, msg + f" Over-cap stop overridden by {how}.",
                                        hint + " The toolkit never bills or calls a model. An override is not permission to spend.",
                                        severity="warning", path="DURATION")
                        diag.overridden = True
                    else:
                        self.add("AVPL-L132", ctx0, dur, msg,
                                 "Stop. Continuing is allowed only with --allow-over-cap (library: allow_over_cap=True) or a recorded approval (--approval-ref or [[approvals]] on the project sheet). This is an estimate only; the toolkit never bills or calls a model. A lint pass or an override is not permission to spend.",
                                 severity="error", path="DURATION")
        fields.update({"__cost__": head})
        return approval

    def _basis(self, est: dict[str, Any]) -> str:
        if est.get("confidence") == "best_guess":
            return "best guess, not a verified price; " + self._basis_plain(est)
        return self._basis_plain(est)

    def _basis_plain(self, est: dict[str, Any]) -> str:
        if len(est["per_clip"]) == 1:
            pc = est["per_clip"][0]
            text = f"{est['status']} {est['resolution']}: {pc['duration_seconds']}s x {_money(est['per_second'])} {est['currency']}/second"
            if est.get("first_frame_fee"):
                text += f" + {_money(est['first_frame_fee'])} first-frame fee"
            return text
        return f"{est['status']} {est['resolution']}: {est['formula']}"

    def _approval(self) -> dict[str, Any] | None:
        if self.opt.approval_ref:
            ref = self.opt.approval_ref
            rec = self.project.approval(ref) if self.project is not None else None
            if rec is not None and rec.get("kind") == "cost_cap":
                return {"source": "approval_ref", "ref": ref, "id": rec["id"], "kind": rec["kind"],
                        "note": f"Recorded on the {self.project.id} project sheet. Logged only; not permission to spend or to call a model."}
            return None
        if self.opt.allow_over_cap:
            return {"source": "flag", "ref": "--allow-over-cap",
                    "note": "Explicit override flag. Logged only; not permission to spend or to call a model."}
        return None


def _travels(mp, vocab) -> bool:  # noqa: ANN001
    text = mp.direction.text if mp.direction else ""
    if "->" in text or re.search(r"\b(toward|towards|along|across)\b", text, re.I):
        return True
    if mp.action:
        return any(m.id in TRAVEL_VERBS for m in vocab.find(mp.action.text, ACTION_GROUPS))
    return False


def _hidden_noun(item: str) -> str | None:
    for pattern in HIDE_NOUN_RES:
        for m in pattern.finditer(item):
            word = m.group(1).lower()
            if word not in STOPWORDS:
                return word
    return None


def _frames_text(frames: list[str]) -> str:
    if not frames:
        return "no video frames"
    if frames == ["first"]:
        return "first frames only"
    return ", ".join(frames) + " frames"


def _fmt(value: float) -> str:
    return f"{value:g}"


def _money(value: float) -> str:
    text = f"{value:.4f}".rstrip("0")
    if text.endswith("."):
        text += "00"
    if len(text.split(".")[1]) < 2:
        text += "0"
    return text


def _num(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def _doc_target(doc: Document) -> str | None:
    for clip in doc.clips:
        stmt = clip.get("TARGET")
        if stmt is not None and stmt.value:
            return stmt.value.strip()
    return None


def _dedupe(diags: list[Diagnostic]) -> list[Diagnostic]:
    seen: set[tuple[Any, ...]] = set()
    out = []
    for d in diags:
        key = (d.code, d.line, d.column, d.path, d.message)
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return out

def _loop_mode(value: str) -> str | None:
    raw = (value or "").strip().lower().replace("_", "-").replace(" ", "-")
    raw = raw.replace("first=last", "first-last")
    if raw in {"first-last", "firstlast", "seamless", "flf", "loop"}:
        return "first-last"
    return raw or None


def _same_start_end_loop(start, end, clip) -> bool:
    """True when LOOP is first-last and START/END name the same file."""
    loop = clip.get("LOOP")
    if loop is None or _loop_mode(loop.value) != "first-last":
        return False
    if start is None or end is None:
        return False
    a = (start.attrs().get("file") or "").strip()
    b = (end.attrs().get("file") or "").strip()
    return bool(a) and a == b
