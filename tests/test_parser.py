"""Parser: statements, fields, attributes, film structure, error positions, BOM/CRLF."""

from __future__ import annotations

import unittest

from avpl import api
from avpl.errors import ParseError


def parse_error(text: str) -> tuple[str, int | None, int | None]:
    with unittest.TestCase().assertRaises(ParseError) as ctx:
        api.parse(text)
    d = ctx.exception.diagnostics[0]
    return d.code, d.line, d.column


class ParserTests(unittest.TestCase):
    def test_fields_columns_and_numbers(self) -> None:
        doc = api.parse("KIND: video\nMOVER 1: @a | walk | screen-left -> screen-right | x | 0-2s | end: stop\n")
        mover = doc.statements[1]
        self.assertEqual((mover.key, mover.number, mover.line, mover.value_column), ("MOVER", 1, 2, 10))
        self.assertEqual([f.text for f in mover.fields],
                         ["@a", "walk", "screen-left -> screen-right", "x", "0-2s", "end: stop"])
        self.assertEqual(mover.fields[1].column, 15)

    def test_keys_case_insensitive_and_comments(self) -> None:
        doc = api.parse("# header comment\nkind: video  # trailing\nKeep: a | b # note\n")
        self.assertEqual([s.key for s in doc.statements], ["KIND", "KEEP"])
        self.assertEqual(doc.statements[0].value, "video")
        self.assertEqual([f.text for f in doc.statements[1].fields], ["a", "b"])

    def test_hash_inside_word_is_not_a_comment(self) -> None:
        doc = api.parse("KIND: still\nSUBJECT: lantern#2 on the bench\n")
        self.assertEqual(doc.statements[1].value, "lantern#2 on the bench")

    def test_attributes(self) -> None:
        doc = api.parse("KIND: video\nSTART: file=a.jpg | a still\nCAMERA: dolly-in | x | 10 m source=rig.md | 0-4s\n")
        self.assertEqual(doc.statements[1].attrs()["file"], "a.jpg")
        self.assertEqual(doc.statements[2].attrs()["source"], "rig.md")

    def test_bom_and_crlf(self) -> None:
        lf = api.parse("KIND: video\nKEEP: one => two\n")
        crlf = api.parse("\ufeffKIND: video\r\nKEEP: one => two\r\n")
        self.assertEqual([(s.key, s.value, s.line, s.column) for s in lf.statements],
                         [(s.key, s.value, s.line, s.column) for s in crlf.statements])

    def test_film_mode_header_and_clips(self) -> None:
        doc = api.parse("KIND: video\nKEEP: a\nCLIP: 1\nKEEP: b\nDURATION: 4s\nCUT: hard\nCLIP: 2\nDURATION: 5s\n")
        self.assertTrue(doc.is_film)
        self.assertEqual(len(doc.clips), 2)
        clip1 = doc.clips[0]
        self.assertEqual([s.value for s in clip1.all("KEEP")], ["a", "b"])
        self.assertEqual(doc.clips[1].get("DURATION").value, "5s")

    def test_single_clip_divider_is_noop(self) -> None:
        doc = api.parse("KIND: video\n---\nKEEP: a\n")
        self.assertFalse(doc.is_film)
        self.assertEqual(len(doc.clips), 1)

    def test_errors_have_positions(self) -> None:
        cases = {
            "KIND video\n": ("AVPL-P001", 1, 1),
            "KIND: video\nKEEP: a => b => c\n": ("AVPL-P001", 2, 14),
            "KIND: video\nAVOID: a => b => c\n": ("AVPL-P001", 2, None),
            "KIND: video\nSTART: file= | x\n": ("AVPL-P003", 2, 8),
            "# only a comment\n\n": ("AVPL-P004", 1, 1),
            "KIND: video\nMOVER: a | walk\n": ("AVPL-P002", 2, 1),
            "KIND: video\n9X: y\n": ("AVPL-P002", 2, 1),
            "KIND: video\nDURATION: soon\n": ("AVPL-P001", 2, 11),
            "KIND: video\nCLIP: 1\nKEEP: a\n---\nKEEP: b\nCLIP: 2\n": ("AVPL-P001", 5, 1),
        }
        for text, (code, line, column) in cases.items():
            with self.subTest(text=text):
                got = parse_error(text)
                self.assertEqual(got[0], code)
                self.assertEqual(got[1], line)
                if column is not None:
                    self.assertEqual(got[2], column)

    def test_parse_error_is_a_lint_result_not_an_exception(self) -> None:
        result = api.lint("KIND video\n")
        self.assertFalse(result.ok)
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.diagnostics[0]["code"], "AVPL-P001")


if __name__ == "__main__":
    unittest.main()
