"""Lint rules on small inline documents (no project unless stated). Offline; no billing."""

from __future__ import annotations

import math
import unittest

from avpl import api
from avpl.errors import UsageError

BUILTIN = "grok-imagine-video-builtin"
LITE = "openrouter-grok-imagine-video-1.5-lite"


def clip(*lines: str, target: str = BUILTIN, project: str | None = "drill-yard", duration: str = "4s") -> str:
    head = ["KIND: video", f"TARGET: {target}", f"DURATION: {duration}"]
    if project:
        head.append(f"PROJECT: {project}")
    return "\n".join(head + list(lines)) + "\n"


GOOD = [
    "FRAME: camera POV",
    "START: file=guard-patrol-start.jpg | @guard at the fence, screen-left",
    "END: stopping pose | @guard stopped at the gate, still facing screen-right",
    "MOVER 1: @guard | walk | screen-left -> screen-right | four paces | 0.0-3.0s steady | end: stops, still facing screen-right",
    "CAMERA: static | locked wide, does not move or zoom | none | hold",
    "HOLD: last 1.0s | @guard still",
    "KEEP: the fence line stays straight",
    "AVOID: extra people => only the guard in frame",
]


def codes(text: str, **kw) -> list[str]:  # noqa: ANN003
    kw.setdefault("config", {})
    return [d["code"] for d in api.lint(text, **kw).diagnostics]


def replace(lines: list[str], prefix: str, new: str | None) -> list[str]:
    out = []
    for line in lines:
        if line.startswith(prefix):
            if new is not None:
                out.append(new)
        else:
            out.append(line)
    return out


class CleanBaselineTests(unittest.TestCase):
    def test_good_clip_is_clean(self) -> None:
        self.assertEqual(codes(clip(*GOOD)), [])


class FieldTestRuleTests(unittest.TestCase):
    def test_l133_static_without_anti_push(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: static | locked wide | none | hold")
        self.assertEqual(codes(clip(*lines)), ["AVPL-L133"])

    def test_l133_truck_without_anti_push(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: truck-right | alongside @guard | matches the walk | 0.0-3.0s")
        self.assertIn("AVPL-L133", codes(clip(*lines)))

    def test_l133_satisfied_by_keep(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: static | locked wide | none | hold")
        lines = replace(lines, "KEEP:", "KEEP: subjects stay the same size in frame")
        self.assertEqual(codes(clip(*lines)), [])

    def test_l134_needs_facing(self) -> None:
        lines = replace(GOOD, "MOVER 1:", "MOVER 1: @guard | walk | screen-left -> screen-right | four paces | 0.0-3.0s | end: stops")
        lines = replace(lines, "END:", "END: stopping pose | @guard stopped at the gate")
        result = api.lint(clip(*lines), config={})
        diag = [d for d in result.diagnostics if d["code"] == "AVPL-L134"]
        self.assertEqual(len(diag), 1)
        self.assertEqual(diag[0]["confidence"], "heuristic")
        self.assertEqual(diag[0]["severity"], "warning")

    def test_l134_skips_body_parts(self) -> None:
        lines = replace(GOOD, "MOVER 1:", "MOVER 1: @guard's right hand | wave | screen-left -> screen-right | small | 0.0-1.0s | end: hand lowered")
        self.assertNotIn("AVPL-L134", codes(clip(*lines)))

    def test_l135_bare_name_and_unexpanded_id(self) -> None:
        lines = replace(GOOD, "HOLD:", "HOLD: last 1.0s | Oren still")
        self.assertIn("AVPL-L135", codes(clip(*lines)))
        no_project = clip(*GOOD, project=None)
        self.assertIn("AVPL-L135", codes(no_project))

    def test_l135_only_on_compile_targets(self) -> None:
        text = clip(*GOOD, project=None, target="grok-imagine-video-1.5")
        self.assertNotIn("AVPL-L135", codes(text))

    def test_l138_warn_error_and_rewrite(self) -> None:
        hidden = replace(GOOD, "KEEP:", "KEEP: the sun stays hidden behind the clouds")
        res = api.lint(clip(*hidden), config={})
        self.assertFalse(res.ok)
        self.assertEqual([d["severity"] for d in res.diagnostics if d["code"] == "AVPL-L138"], ["error"])
        res = api.lint(clip(*hidden), config={}, hidden_word_check="warn")
        self.assertTrue(res.ok)
        self.assertEqual([d["severity"] for d in res.diagnostics if d["code"] == "AVPL-L138"], ["warning"])
        res = api.lint(clip(*hidden), config={}, hidden_word_check="error")
        self.assertFalse(res.ok)
        self.assertEqual(res.exit_code, 1)
        res = api.lint(clip(*hidden), config={"schema_version": 1, "hidden_word_check": "warn"})
        self.assertTrue(res.ok)
        still = (
            "KIND: still\nTARGET: grok-imagine-still\n"
            "SUBJECT: a lantern on a table\n"
            "KEEP: the sun stays hidden behind the clouds\n"
        )
        still_res = api.lint(still, config={})
        self.assertTrue(still_res.ok)
        self.assertEqual([d["severity"] for d in still_res.diagnostics if d["code"] == "AVPL-L138"], ["warning"])
        fixed = replace(GOOD, "KEEP:", "KEEP: the sun stays hidden => an even overcast sky")
        self.assertNotIn("AVPL-L138", codes(clip(*fixed)))

    def test_l138_off_screen_exempt(self) -> None:
        lines = replace(GOOD, "KEEP:", "KEEP: the drill sergeant stays off-screen, out of frame")
        self.assertNotIn("AVPL-L138", codes(clip(*lines)))

    def test_l139_impact_needs_contact(self) -> None:
        strike = "MOVER 1: @cadet | strike | toward the post | one strike | 0.0-1.5s fast | end: sword low, still facing screen-right"
        lines = replace(GOOD, "MOVER 1:", strike)
        self.assertIn("AVPL-L139", codes(clip(*lines)))
        with_contact = strike.replace("| end:", "| contact: 0.6s | end:")
        self.assertNotIn("AVPL-L139", codes(clip(*replace(GOOD, "MOVER 1:", with_contact))))
        with_at = strike.replace("one strike", "one strike at=0.6s")
        self.assertNotIn("AVPL-L139", codes(clip(*replace(GOOD, "MOVER 1:", with_at))))


class PromptCapTests(unittest.TestCase):
    def test_l136_warn_at_is_ceil(self) -> None:
        build = api.build(clip(*GOOD), config={})
        n = build.data["clips"][0]["char_count"]
        # warn_at = ceil(0.6 * cap). Need warn_at <= n < cap. Raising cap
        # also raises warn_at, so start from floor(n/0.6) and step down if needed.
        cap = math.floor(n / 0.6)
        while cap > n and math.ceil(0.6 * cap) > n:
            cap -= 1
        res = api.lint(clip(*GOOD), config={}, prompt_max_chars=cap)
        self.assertEqual(res.data["warn_at"], math.ceil(0.6 * cap))
        self.assertLessEqual(res.data["warn_at"], n)
        self.assertLess(n, cap)
        self.assertIn("AVPL-L136", [d["code"] for d in res.diagnostics])
        self.assertTrue(res.ok)

    def test_l137_over_cap_no_l136(self) -> None:
        res = api.lint(clip(*GOOD), config={}, prompt_max_chars=100)
        got = [d["code"] for d in res.diagnostics]
        self.assertIn("AVPL-L137", got)
        self.assertNotIn("AVPL-L136", got)
        self.assertFalse(res.ok)

    def test_l136_effective_chars_before_warn_at(self) -> None:
        filler = "a lantern on a wooden table with warm light and a quiet room, "
        text = "KIND: still\nTARGET: grok-imagine-still\nSUBJECT: " + (filler * 68) + "\n"
        res = api.lint(text, config={})
        self.assertTrue(res.ok)
        self.assertTrue(res.data.get("effective_exceeded"))
        self.assertLess(res.data["char_count"], res.data["warn_at"])
        self.assertIn("AVPL-L136", [d["code"] for d in res.diagnostics])

    def test_cap_may_only_be_lowered(self) -> None:
        with self.assertRaises(UsageError) as ctx:
            api.lint(clip(*GOOD), config={}, prompt_max_chars=999999)
        self.assertEqual(ctx.exception.code, "AVPL-U007")
        with self.assertRaises(UsageError):
            api.lint(clip(*GOOD), config={"schema_version": 1, "prompt": {"max_chars": 999999}})


class CoreRuleTests(unittest.TestCase):
    def test_l101_two_beats(self) -> None:
        lines = replace(GOOD, "MOVER 1:", "MOVER 1: @guard | walks, then waves | screen-left -> screen-right | x | 0-3s | end: still facing screen-right")
        self.assertIn("AVPL-L101", codes(clip(*lines)))

    def test_l102_two_camera_moves(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: pan-right, then a push-in | mixed | x | 0-4s")
        self.assertIn("AVPL-L102", codes(clip(*lines)))

    def test_l102_compound_term_is_one_move(self) -> None:
        for move in ("arc-rise", "dutch-push", "push-in-lens-drift", "top-down-spiral"):
            with self.subTest(move=move):
                lines = replace(GOOD, "CAMERA:", f"CAMERA: {move} | around the subject | small | slow ease in/out")
                self.assertNotIn("AVPL-L102", codes(clip(*lines)))
                self.assertNotIn("AVPL-L120", codes(clip(*lines)))

    def test_l102_still_fires_when_components_are_named_separately(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: arc, then pedestal-up | around the subject | small | slow")
        self.assertIn("AVPL-L102", codes(clip(*lines)))

    def test_l102_compound_plus_another_move_still_fails(self) -> None:
        lines = replace(GOOD, "CAMERA:", "CAMERA: arc-rise and a whip-pan | mixed | x | 0-4s")
        self.assertIn("AVPL-L102", codes(clip(*lines)))

    def test_l104_missing_frame(self) -> None:
        self.assertIn("AVPL-L104", codes(clip(*replace(GOOD, "FRAME:", None))))

    def test_l105_no_stopping_pose_on_start_frame_only(self) -> None:
        lines = replace(GOOD, "END:", None)
        lines = replace(lines, "HOLD:", None)
        lines = replace(lines, "MOVER 1:", "MOVER 1: @guard | walk | screen-left -> screen-right | x | 0-3s")
        res = api.lint(clip(*lines), config={})
        self.assertIn("AVPL-L105", [d["code"] for d in res.diagnostics])
        self.assertFalse(res.ok)

    def test_l116_avoid_without_rewrite(self) -> None:
        lines = replace(GOOD, "AVOID:", "AVOID: extra people")
        self.assertIn("AVPL-L116", codes(clip(*lines)))

    def test_l117_end_file_on_first_frame_only(self) -> None:
        lines = replace(GOOD, "END:", "END: file=end.jpg | stopped")
        self.assertIn("AVPL-L117", codes(clip(*lines)))

    def test_l118_keep_recommended(self) -> None:
        self.assertIn("AVPL-L118", codes(clip(*replace(GOOD, "KEEP:", None))))

    def test_l119_two_movers_without_stagger(self) -> None:
        second = "MOVER 2: @cadet | walk | screen-left -> screen-right | x | 0-3s | end: stops, still facing screen-right"
        self.assertIn("AVPL-L119", codes(clip(*GOOD, second)))

    def test_l124_duration_over_profile_max(self) -> None:
        # lite publishes 1-15 s; the built-in profile's limits are unverified, so no L124 there.
        self.assertIn("AVPL-L124", codes(clip(*GOOD, duration="60s", target=LITE)))
        self.assertNotIn("AVPL-L124", codes(clip(*GOOD, duration="60s")))

    def test_l125_kind_mismatch(self) -> None:
        self.assertIn("AVPL-L125", codes(clip(*GOOD, target="grok-imagine-still")))

    def test_l126_empty_rewrite(self) -> None:
        self.assertIn("AVPL-L126", codes(clip(*replace(GOOD, "AVOID:", "AVOID: extra people =>"))))

    def test_l127_required_field(self) -> None:
        self.assertIn("AVPL-L127", codes("TARGET: grok-imagine-still\nSUBJECT: a lantern\n"))

    def test_l128_unknown_key(self) -> None:
        self.assertIn("AVPL-L128", codes(clip(*GOOD, "WOBBLE: yes")))

    def test_l131_unknown_asset(self) -> None:
        lines = replace(GOOD, "START:", "START: file=unknown.jpg | @guard at the fence")
        self.assertIn("AVPL-L131", codes(clip(*lines)))

    def test_l129_never_emitted(self) -> None:
        self.assertNotIn("AVPL-L129", codes(clip(*GOOD), cap=0.0001))

    def test_l132_stop_warn_and_override(self) -> None:
        text = clip(*replace(GOOD, "START:", "START: file=guard-patrol-start.jpg | @guard at the fence"), target=LITE)
        stop = api.lint(text, config={}, cap=0.01, cost_cap_mode="stop")
        self.assertFalse(stop.ok)
        self.assertTrue(stop.data["override_available"])
        warn = api.lint(text, config={}, cap=0.01, cost_cap_mode="warn")
        self.assertTrue(warn.ok)
        over = api.lint(text, config={}, cap=0.01, cost_cap_mode="stop", allow_over_cap=True)
        self.assertTrue(over.ok)
        self.assertTrue(over.data["overridden"])


class BuildTests(unittest.TestCase):
    def test_refuses_data_only_target(self) -> None:
        with self.assertRaises(UsageError) as ctx:
            api.build(clip(*GOOD), config={}, target="kling-v3.0-pro-reference")
        self.assertEqual(ctx.exception.code, "AVPL-U005")
        self.assertEqual(ctx.exception.exit_code, 2)

    def test_refuses_unknown_target_and_language(self) -> None:
        with self.assertRaises(UsageError) as ctx:
            api.build(clip(*GOOD), config={}, target="no-such-profile")
        self.assertEqual(ctx.exception.code, "AVPL-U003")
        with self.assertRaises(UsageError) as ctx:
            api.build(clip(*GOOD), config={}, language="ja")
        self.assertEqual(ctx.exception.code, "AVPL-U006")
        with self.assertRaises(UsageError) as ctx:
            api.build(clip(*GOOD), config={}, language="xx")
        self.assertEqual(ctx.exception.code, "AVPL-U004")

    def test_prompt_null_when_lint_errors(self) -> None:
        res = api.build(clip(*replace(GOOD, "FRAME:", None)), config={})
        self.assertFalse(res.ok)
        self.assertIsNone(res.data["clips"][0]["prompt"])

    def test_findings_wording(self) -> None:
        prompt = api.build(clip(*GOOD), config={}).data["clips"][0]["prompt"]
        self.assertIn("does not move or zoom", prompt)
        self.assertIn("the tall guard in the blue surcoat", prompt)
        self.assertNotIn("@guard", prompt)
        self.assertNotIn("Oren", prompt)
        self.assertIn("still facing screen-right", prompt)
        self.assertIn("rectangular blue shield on the left arm", prompt)

    def test_hidden_rewrite_compiles_right_side_only(self) -> None:
        lines = replace(GOOD, "KEEP:", "KEEP: the sun stays hidden => an even overcast sky")
        prompt = api.build(clip(*lines), config={}).data["clips"][0]["prompt"]
        self.assertIn("an even overcast sky", prompt)
        self.assertNotIn("sun", prompt)

    def test_unknown_ref_with_project_is_data_error(self) -> None:
        from avpl.errors import DataError

        lines = replace(GOOD, "HOLD:", "HOLD: last 1.0s | @nobody still")
        with self.assertRaises(DataError) as ctx:
            api.build(clip(*lines), config={})
        self.assertEqual(ctx.exception.code, "AVPL-D006")
        self.assertEqual(ctx.exception.exit_code, 3)


if __name__ == "__main__":
    unittest.main()
