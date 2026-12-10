"""Layer plans (LAYERS, SPLIT), asset provenance (PROVENANCE), and the A9a credit and habit-note files.

Offline only. No network, no model calls, no billing. Pure-function tests use the
parser directly; document-level tests go through the public ``avpl.api``.
"""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

from avpl import api, layers
from avpl.data import load_repo
from avpl.parser import parse_text

ROOT = Path(__file__).resolve().parent.parent

STILL = """\
KIND: still
TARGET: grok-imagine-still
PROJECT: harbor-short
SUBJECT: @mira, a woman in her thirties, seated by a window at dusk, facing the viewer
DETAILS: closed charcoal wool coat. One person only, framed from the waist up.
SETTING: a quiet room with a tall window and a plain wall behind her
COMPOSITION: medium shot | eye-level | front view | 50mm-feel | @mira sharp
LIGHT: soft dusk light from the window, gentle shadows
COLOR: charcoal coat, cool blue-grey wall
KEEP: @mira.look | closed coat
AVOID: extra people => only @mira in frame
"""


def lint_codes(extra: str, base: str = STILL) -> list[str]:
    result = api.lint(base + extra, config={}, root=ROOT)
    return [d["code"] for d in result.data["diagnostics"]]


def stmts(text: str):
    doc, _ = parse_text(text, "t.avpl"), None
    return list(doc[0].statements) if isinstance(doc, tuple) else list(doc.statements)


def analysis(text: str) -> layers.Analysis:
    return layers.analyze(stmts(text))


class LayerReadingTests(unittest.TestCase):
    def test_order_is_back_to_front_and_ids_are_normalised(self) -> None:
        a = analysis("LAYERS: file=a.png | order: Background, Back Hair, front-hair\n")
        self.assertEqual(a.layers.order, ("background", "back_hair", "front_hair"))
        self.assertEqual(a.layers.file, "a.png")
        self.assertEqual(layers.ORDER_DIRECTION, "back-to-front")
        self.assertEqual(layers.flat_stack(a), ("background", "back_hair", "front_hair"))

    def test_problems_in_order(self) -> None:
        for text, fragment in [
            ("LAYERS: file=a.png | motion: x=sway\n", "no order"),
            ("LAYERS: file=a.png | order: a, b, a\n", "more than once"),
            ("LAYERS: file=a.png | order: a, 9bad\n", "not a valid layer id"),
            ("LAYERS: file=a.png | order: a, file\n", "reserved because it is also an attribute name"),
        ]:
            with self.subTest(text=text):
                a = analysis(text)
                self.assertTrue(any(i.kind == "order" and fragment in i.message for i in a.issues), a.issues)

    def test_two_layers_lines_report_the_earlier_one(self) -> None:
        a = analysis("LAYERS: order: a, b\nLAYERS: order: c, d\n")
        self.assertEqual(a.layers.order, ("c", "d"))
        self.assertTrue(any("more than one LAYERS" in i.message for i in a.issues))

    def test_split_replaces_the_part_in_place_and_can_nest(self) -> None:
        a = analysis("LAYERS: order: bg, eyes, hair\nSPLIT: eyes | order: white, iris\nSPLIT: iris | order: ring, pupil\n")
        self.assertEqual(a.issues, ())
        self.assertEqual(layers.flat_stack(a), ("bg", "white", "ring", "pupil", "hair"))
        self.assertEqual([s.parent for s in a.applied], ["eyes", "iris"])

    def test_split_problems(self) -> None:
        cases = [
            ("LAYERS: order: a, b\nSPLIT: c | order: x, y\n", "is not a layer in this clip"),
            ("LAYERS: order: a, b\nSPLIT: a | order: x, y\nSPLIT: a | order: p, q\n", "was already split"),
            ("LAYERS: order: a, b\nSPLIT: a | order: b, y\n", "reuses layer ids"),
            ("LAYERS: order: a, b\nSPLIT: a\n", "no order"),
            ("LAYERS: order: a, b\nSPLIT: order: x, y\n", "does not name"),
            ("SPLIT: a | order: x, y\n", "needs a LAYERS line"),
        ]
        for text, fragment in cases:
            with self.subTest(fragment=fragment):
                a = analysis(text)
                self.assertTrue(any(i.kind == "split" and fragment in i.message for i in a.issues), a.issues)
                if fragment not in ("needs a LAYERS line", "was already split"):
                    self.assertEqual(layers.flat_stack(a), ("a", "b"))  # a bad split never changes the stack
        # the first valid split stays applied when a later one is rejected
        again = analysis("LAYERS: order: a, b\nSPLIT: a | order: x, y\nSPLIT: a | order: p, q\n")
        self.assertEqual(layers.flat_stack(again), ("x", "y", "b"))

    def test_motion_must_name_a_known_layer_and_use_layer_equals_motion(self) -> None:
        a = analysis("LAYERS: order: a, b | motion: a=sway, zzz=blink, oops\n")
        kinds = [i.message for i in a.issues if i.kind == "motion"]
        self.assertEqual(len(kinds), 2, kinds)
        self.assertTrue(any("'zzz'" in m for m in kinds))
        self.assertTrue(any("oops" in m for m in kinds))
        # a child created by SPLIT is a known layer
        b = analysis("LAYERS: order: a, eyes\nSPLIT: eyes | order: white, iris | motion: iris=drift\n")
        self.assertEqual(b.issues, ())


class PlanTests(unittest.TestCase):
    def test_local_plan_rows_depth_and_inheritance(self) -> None:
        a = analysis("LAYERS: file=a.png | order: bg, eyes, hair | motion: eyes=blink, hair=sway, bg=parallax-slow\n"
                     "SPLIT: eyes | order: white, iris | motion: iris=drift\n")
        lookup = load_repo(ROOT).vocab
        plan = layers.build_plan(a, 2, lambda t: lookup.lookup(t, ["layers"]))
        self.assertEqual(plan["clip"], 2)
        self.assertEqual(plan["stack"], ["bg", "white", "iris", "hair"])
        self.assertEqual(plan["layer_count"], 4)
        rows = {r["layer"]: r for r in plan["local_plan"]}
        self.assertEqual([r["depth"] for r in plan["local_plan"]], [0, 1, 2, 3])
        self.assertEqual(rows["white"]["motion"], "blink")
        self.assertEqual(rows["white"]["motion_from"], "eyes")
        self.assertEqual(rows["white"]["parent"], "eyes")
        self.assertEqual(rows["iris"]["motion"], "drift")
        self.assertNotIn("motion_from", rows["iris"])
        self.assertEqual(rows["bg"]["term"], "layer-motion-parallax-slow")
        self.assertEqual(rows["hair"]["term"], "layer-motion-sway")

    def test_unknown_motion_word_is_kept_verbatim_without_a_term(self) -> None:
        a = analysis("LAYERS: order: a | motion: a=wobble\n")
        row = layers.build_plan(a, 1, lambda t: None)["local_plan"][0]
        self.assertEqual(row["motion"], "wobble")
        self.assertNotIn("term", row)

    def test_no_layers_means_no_plan(self) -> None:
        self.assertIsNone(layers.build_plan(analysis("KIND: still\n"), 1))
        self.assertIsNone(layers.layers_result([]))

    def test_inputs_are_not_mutated(self) -> None:
        a = analysis("LAYERS: order: a, b\nSPLIT: a | order: x, y\n")
        before = (a.layers.order, tuple(s.order for s in a.splits))
        layers.flat_stack(a)
        layers.build_plan(a, 1)
        self.assertEqual(before, (a.layers.order, tuple(s.order for s in a.splits)))


class LintTests(unittest.TestCase):
    def test_clean_plan_is_lint_clean(self) -> None:
        extra = ("LAYERS: file=a.png | order: background, body, face, eyes, front_hair | motion: eyes=blink\n"
                 "SPLIT: eyes | order: sclera, iris\n")
        self.assertEqual(lint_codes(extra), [])

    def test_codes(self) -> None:
        self.assertEqual(lint_codes("LAYERS: file=a.png | order: a, b, a\n"), ["AVPL-L148"])
        self.assertEqual(lint_codes("LAYERS: file=a.png | order: a, b\nSPLIT: z | order: x, y\n"), ["AVPL-L149"])
        self.assertEqual(lint_codes("LAYERS: file=a.png | order: a, b | motion: z=sway\n"), ["AVPL-L150"])

    def test_severities(self) -> None:
        r = api.lint(STILL + "LAYERS: file=a.png | order: a, b, a\n", config={}, root=ROOT)
        self.assertFalse(r.ok)
        r = api.lint(STILL + "LAYERS: file=a.png | order: a, b | motion: z=sway\n", config={}, root=ROOT)
        self.assertTrue(r.ok)  # a warning does not fail the lint

    def test_layer_count_threshold_is_about_a_dozen(self) -> None:
        twelve = ", ".join(f"p{i:02d}" for i in range(12))
        thirteen = twelve + ", p12"
        self.assertEqual(lint_codes(f"LAYERS: file=a.png | order: {twelve}\n"), [])
        self.assertEqual(lint_codes(f"LAYERS: file=a.png | order: {thirteen}\n"), ["AVPL-L151"])
        # splitting a part does not raise the top-level count
        self.assertEqual(lint_codes(f"LAYERS: file=a.png | order: {twelve}\nSPLIT: p00 | order: x1, x2, x3\n"), [])

    def test_header_layers_line_in_a_film_has_no_effect(self) -> None:
        film = ("LAYERS: file=a.png | order: a, b\n\nCLIP: 1\n" + STILL)
        self.assertIn("AVPL-L148", lint_codes("", film))

    def test_a_film_reports_a_clip_problem_once_with_its_clip_number(self) -> None:
        film = "CLIP: 1\n" + STILL + "LAYERS: file=a.png | order: a, a\n\nCLIP: 2\n" + STILL
        result = api.lint(film, config={}, root=ROOT)
        diags = [d for d in result.data["diagnostics"] if d["code"] == "AVPL-L148"]
        self.assertEqual([d.get("clip") for d in diags], [1])


class ProvenanceTests(unittest.TestCase):
    PROV = "PROVENANCE: file=a.png | generator: grok-imagine | prompt_ref: prompts/a.txt | settings: seed=1 size=1024x1024 | license: own\n"

    def test_record_fields(self) -> None:
        records, issues = layers.provenance_records(stmts(self.PROV))
        self.assertEqual(issues, [])
        rec = records[0]
        self.assertEqual((rec.file, rec.generator, rec.prompt_ref, rec.license), ("a.png", "grok-imagine", "prompts/a.txt", "own"))
        self.assertEqual(dict(rec.settings), {"seed": "1", "size": "1024x1024"})

    def test_incomplete_records(self) -> None:
        for text, fragment in [
            ("PROVENANCE: generator: x | prompt_ref: p.txt\n", "no file="),
            ("PROVENANCE: file=a.png | prompt_ref: p.txt\n", "no generator"),
            ("PROVENANCE: file=a.png | generator: x\n", "neither prompt_ref"),
            (self.PROV + self.PROV, "appears twice"),
        ]:
            with self.subTest(fragment=fragment):
                _records, issues = layers.provenance_records(stmts(text))
                self.assertTrue(any(fragment in i.message for i in issues), issues)

    def test_path_problem_is_pure_text_and_identical_on_every_os(self) -> None:
        cases = [
            ("C:\\work\\p.txt", "Windows drive path"),
            ("c:/work/p.txt", "Windows drive path"),
            ("\\\\server\\share\\p.txt", "network (UNC) path"),
            ("\\relative\\p.txt", "absolute path"),
            ("/etc/p.txt", "absolute path"),
            ("~/p.txt", "home-relative path"),
            ("prompts\\p.txt", "uses backslashes"),
            ("../p.txt", "climbs out"),
            ("a/../../p.txt", "climbs out"),
        ]
        for path, fragment in cases:
            with self.subTest(path=path):
                got = layers.path_problem(path)
                self.assertIsNotNone(got)
                self.assertIn(fragment, got)
                self.assertTrue(got.startswith('"'), got)
                # No Python-repr doubling: a single backslash in the path
                # must not appear as four backslashes in the message.
                self.assertNotIn(chr(92) * 4, got)
        for path in ["prompts/p.txt", "p.txt", "a/b/c.txt", "my..file.txt", None, ""]:
            with self.subTest(path=path):
                self.assertIsNone(layers.path_problem(path))

    def test_opt_in_missing_records(self) -> None:
        refs = "START: file=a.png | x\nEND: file=b.png | y\n"
        self.assertEqual(layers.missing_provenance(stmts(refs), []), [])  # no PROVENANCE line: opted out
        records, _ = layers.provenance_records(stmts(self.PROV))
        missing = layers.missing_provenance(stmts(refs + self.PROV), records)
        self.assertEqual([name for name, _ in missing], ["b.png"])

    def test_lint_codes(self) -> None:
        self.assertEqual(lint_codes(self.PROV), [])
        self.assertEqual(lint_codes(self.PROV.replace("prompts/a.txt", "C:\\work\\a.txt")), ["AVPL-L152"])
        self.assertEqual(lint_codes("LAYERS: file=b.png | order: a, b\n" + self.PROV), ["AVPL-L153"])


class ResultTests(unittest.TestCase):
    PLAN = ("LAYERS: file=a.png | order: background, body, eyes | motion: eyes=blink\n"
            "SPLIT: eyes | order: white, iris\n"
            "PROVENANCE: file=a.png | generator: grok-imagine | prompt_ref: prompts/a.txt | settings: seed=7\n")

    def test_build_and_explain_carry_the_plan_but_the_prompt_is_unchanged(self) -> None:
        plain = api.build(STILL, config={}, root=ROOT)
        planned = api.build(STILL + self.PLAN, config={}, root=ROOT)
        self.assertEqual(plain.data["prompt"], planned.data["prompt"])
        self.assertEqual(plain.data["char_count"], planned.data["char_count"])
        self.assertNotIn("layers", plain.data)
        self.assertNotIn("provenance", plain.data)
        lay = planned.data["layers"]
        self.assertEqual(lay["order_direction"], "back-to-front")
        self.assertEqual(lay["clips"][0]["stack"], ["background", "body", "white", "iris"])
        self.assertIn("Ming-Image-0.2-Design-Layer", lay["attribution"])
        self.assertEqual(planned.data["provenance"]["records"][0]["settings"], {"seed": "7"})
        self.assertTrue(any("not compiled into the prompt" in n.lower() for n in planned.data["notes"]))
        explained = api.explain(STILL + self.PLAN, config={}, root=ROOT)
        self.assertEqual(explained.data["layers"], lay)

    def test_results_validate_against_the_schemas(self) -> None:
        from avpl.validate import load_json, validate

        for fn, schema in ((api.build, "build-result.schema.json"), (api.explain, "explain-result.schema.json")):
            data = fn(STILL + self.PLAN, config={}, root=ROOT).to_dict()
            self.assertEqual(validate(data, load_json(ROOT / "schemas" / schema)), [])

    def test_crlf_and_bom_give_identical_output(self) -> None:
        text = STILL + self.PLAN
        a = api.build(text, config={}, root=ROOT).data
        b = api.build("\ufeff" + text.replace("\n", "\r\n"), config={}, root=ROOT).data
        self.assertEqual(a["layers"], b["layers"])
        self.assertEqual(a["provenance"], b["provenance"])

    def test_the_layer_example_builds_and_lints_clean(self) -> None:
        src = ROOT / "examples" / "14-still-layer-plan.avpl"
        self.assertTrue(api.lint(src, source="examples/14-still-layer-plan.avpl", root=ROOT, config={}).ok)
        data = api.build(src, source="examples/14-still-layer-plan.avpl", root=ROOT, config={}).data
        self.assertEqual(data["layers"]["clips"][0]["layer_count"], 10)
        self.assertEqual(data["counts"], {"error": 0, "warning": 0, "info": 0})


class CreditAndHabitFileTests(unittest.TestCase):
    def read(self, rel: str) -> str:
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_layers_vocab_loads_and_its_sources_are_recorded(self) -> None:
        data = tomllib.loads(self.read("vocab/layers.toml"))
        self.assertEqual(data["group"], "layers")
        sources = self.read("docs/SOURCES.md")
        for term in data["terms"]:
            self.assertTrue(term["id"].startswith("layer-"), term["id"])
            self.assertIn(f"`{term['source']}`", sources, term["id"])
        used = {t["source"] for t in data["terms"]}
        self.assertTrue({"ming-design-layer", "studioyebisu-fquant"} <= used)

    def test_references_credit_the_three_sources_with_their_licenses(self) -> None:
        refs = self.read("docs/REFERENCES.md")
        for needle in ("R12", "R15", "R16", "MIT", "CC BY 4.0", "Scenario", "inclusionAI", "StudioYebisu",
                       "huggingface.co/datasets/scenario-labs/3d-collection"):
            self.assertIn(needle, refs)
        notice = self.read("NOTICE")
        for needle in ("inclusionAI", "StudioYebisu", "Scenario", "CC BY 4.0", "creativecommons.org/licenses/by/4.0"):
            self.assertIn(needle, notice)
        for sid in ("ming-design-layer", "studioyebisu-fquant", "scenario-3d-collection"):
            self.assertIn(f"`{sid}`", self.read("docs/SOURCES.md"))

    def test_nothing_unlicensed_leaks_into_references_or_vocab(self) -> None:
        # Habit-only credits (H18 to H25) are listed on purpose after this heading; the licensed
        # entries above it and the layers vocab must stay free of them.
        refs = self.read("docs/REFERENCES.md").split("## Habit-only credits")[0] + self.read("vocab/layers.toml")
        for banned in ("Lumitri", "PixelLab", "InkArtlab", "ercankeskinx", "Breajklo", "dextune", "Atlas"):
            self.assertNotIn(banned, refs)

    def test_habit_notes_cover_18_to_25_as_notes_only(self) -> None:
        text = self.read("docs/HABIT-NOTES.md")
        flat = text.lower().replace("\n", " ")
        self.assertNotIn("before any public release", flat)
        self.assertNotIn("flagged for review", flat)
        self.assertIn("habit-only", flat)
        self.assertIn("docs/references.md", flat)
        for n in range(18, 26):
            self.assertRegex(text, rf"(?m)^\| {n} \|")
        rows = {int(m.group(1)): m.group(0) for m in re.finditer(r"(?m)^\| (\d\d) \|.*$", text)}
        self.assertIn("batch 1 item 1", rows[19])
        self.assertIn("Planned", rows[19])
        self.assertIn("Planned", rows[20])
        self.assertIn("batch 1 item 2", rows[20])
        self.assertIn("On hold", rows[21])
        self.assertIn("CC BY-NC", rows[18])
        # no code, key, vocab term or lint rule exists for them
        for banned in ("squash", "carrier", "paperdoll", "appearance"):
            self.assertNotIn(banned, self.read("avpl/layers.py").lower())
            self.assertNotIn(banned, self.read("vocab/layers.toml").lower())

    def test_no_personal_paths_or_canon_in_the_new_files(self) -> None:
        files = ["avpl/layers.py", "vocab/layers.toml", "docs/REFERENCES.md", "docs/HABIT-NOTES.md",
                 "examples/14-still-layer-plan.avpl", "NOTICE"] + [
            p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "examples" / "lint-fail").glob("bad-l15[0-3]*.avpl"))]
        pattern = re.compile(
            r"C:\\Us" r"ers|/ho" r"me/|/work" r"space|Od" r"in|Lu" r"gh|G:" r"\\|mwh" r"yt|Story " r"Engine", re.I)
        for rel in files:
            with self.subTest(file=rel):
                self.assertIsNone(pattern.search(self.read(rel)))

    def test_version_and_changelog_name_the_new_dev_build(self) -> None:
        self.assertIn("0.1.0.dev6", self.read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
