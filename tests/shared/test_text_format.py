import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "shared/scripts/text_format.py"
RULES = ROOT / "shared/rules/vi-text-rules.json"
CORPUS = Path(__file__).with_name("fixtures") / "text_format"
CHECKED = date(2026, 12, 27)


def positions(findings):
    return [(item["rule"], item["line"], item["column"]) for item in findings]


def complete_summary(count):
    return (f"Đã soi đủ {count} dòng cần soi, không thấy lỗi quy cách chữ. "
            "Bạn vẫn cần tự đọc lại chính tả và nội dung, vì công cụ không kiểm hai phần này.")


def skipped_code(start, end):
    return {"start": start, "end": end, "reason": "có dấu ` chưa khép trong dòng"}


class TextFormatTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "Chưa có bộ soi quy cách chữ")
        spec = importlib.util.spec_from_file_location("text_format", SCRIPT)
        self.format = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.format)

    def findings(self, text, **kwargs):
        return self.format.check(text, today=CHECKED, **kwargs)["findings"]

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), *map(str, args)],
            capture_output=True, encoding="utf-8", cwd=ROOT, check=False,
        )

    def assert_hits(self, text, expected, *, columns=None, **kwargs):
        findings = self.findings(text, **kwargs)
        self.assertEqual([(hit["rule"], hit["line"], hit["excerpt"]) for hit in findings], expected)
        if columns is not None:
            self.assertEqual([hit["column"] for hit in findings], columns)

    def test_coverage_counts_clean_and_empty_text_including_cli(self):
        for article, count in (("Mở đầu.\r\n\r\nKết luận.\r\n", 2), ("", 0), (" \t\n\n", 0)):
            with self.subTest(article=article):
                result = self.format.check(article, today=CHECKED)
                self.assertEqual(result["findings"], [])
                self.assertEqual(result["coverage"], {"scanned": count, "total": count, "skipped": []})
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            article_path = Path(directory) / "article.md"
            for article, count in (("Mở đầu.\n\nKết luận.\n", 2), ("", 0)):
                article_path.write_text(article, encoding="utf-8")
                with self.subTest(cli=article), patch.object(self.format, "date", wraps=date) as clock:
                    clock.today.return_value = CHECKED
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        self.assertEqual(self.format.main([str(article_path)]), 0)
                    self.assertEqual(stdout.getvalue(),
                                     f"Đã soi {count} trên {count} dòng có chữ.\n{complete_summary(count)}\n")
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        self.assertEqual(self.format.main([str(article_path), "--json"]), 0)
                    self.assertEqual(json.loads(stdout.getvalue()), {
                        "findings": [], "coverage": {"scanned": count, "total": count, "skipped": []},
                        "reminders": [complete_summary(count)],
                    })

    def test_coverage_explains_every_kind_of_skipped_line(self):
        article = "\n".join((
            "---", "title: Ví dụ", "---", "",
            "Đoạn đã soi.", "", "~~~text", "Chờ !", "", "Vẫn  chờ.", "~~~", "",
            "    mã !", "", "> trích !", "", "> tiếp !", "",
            "| Tên | Số |", "| --- | --- |", "| mục | 1 |", "",
            "  “Lời  trích", "nhiều dòng !”  ", "\x60mã trong dòng !\x60", "https://example.org/path",
            "Bỏ qua", "Còn soi.",
        ))
        result = self.format.check(article, ignore=("Bỏ qua",), today=CHECKED)
        self.assertEqual(positions(result["findings"]), [
            ("double-space", 23, 7), ("space-before-punctuation", 24, 11),
        ])
        self.assertEqual(result["coverage"], {"scanned": 6, "total": 20, "skipped": [
            {"start": 1, "end": 3, "reason": "phần đầu tệp"},
            {"start": 7, "end": 11, "reason": "khối mã"},
            {"start": 13, "end": 13, "reason": "mã thụt lề"},
            {"start": 15, "end": 17, "reason": "trích dẫn"},
            {"start": 20, "end": 20, "reason": "dòng phân cách bảng"},
            {"start": 25, "end": 27, "reason": "nội dung được che trong đoạn"},
        ]})

    def test_coverage_uses_the_final_mask_instead_of_counting_paragraph_input(self):
        article = "Dòng đầu.\nDòng giữa.\nDòng cuối."
        masks = ("\0" * 9, "\0" * 10, "\0" * 5 + "cuối.")
        with patch.object(self.format.markdown, "mask_quotes", side_effect=masks):
            coverage = self.format.check(article, today=CHECKED)["coverage"]
        self.assertEqual(coverage, {"scanned": 1, "total": 3, "skipped": [
            {"start": 1, "end": 2, "reason": "nội dung được che trong đoạn"},
        ]})

    def test_mask_does_not_cross_table_rows(self):
        for opener, closer in (("“", "”"), ('"', '"'), ("`", "`")):
            with self.subTest(opener=opener):
                article = f"| Mục |\n| --- |\n| {opener}Đầu |\n| Dừng ! |\n| Cuối{closer} |"
                result = self.format.check(article, today=CHECKED)
                self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 4, 7)])
                skipped = [{"start": 2, "end": 2, "reason": "dòng phân cách bảng"}]
                if opener == "`":
                    skipped.extend((skipped_code(3, 3), skipped_code(5, 5)))
                self.assertEqual(result["coverage"], {"scanned": 5 - len(skipped), "total": 5, "skipped": skipped})
        self.assert_hits("| Mục |\n| --- |\n| “Đầu |\n| Dừng ! |\n| Cuối |",
                         [("unbalanced-pair", 3, "“"), ("space-before-punctuation", 4, " !")], columns=[3, 7])

    def test_inline_code_and_straight_quotes_do_not_cross_list_items(self):
        for delimiter in ("`", '"'):
            with self.subTest(delimiter=delimiter):
                article = f"- {delimiter}Đầu\n- Dừng !\n- Cuối{delimiter}"
                result = self.format.check(article, today=CHECKED)
                self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 2, 7)])
                skipped = [skipped_code(1, 1), skipped_code(3, 3)] if delimiter == "`" else []
                self.assertEqual(result["coverage"], {"scanned": 3 - len(skipped), "total": 3, "skipped": skipped})

    def test_mask_stops_at_a_heading_and_does_not_leave_one(self):
        for opener, closer in (("“", "”"), ('"', '"'), ("`", "`")):
            for article, column in ((f"{opener}Đầu\n# Dừng !\nCuối{closer}", 7),
                                    (f"# {opener}Đầu\nDừng !\nCuối{closer}", 5)):
                with self.subTest(article=article):
                    result = self.format.check(article, today=CHECKED)
                    self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 2, column)])
                    skipped = [skipped_code(1, 1), skipped_code(3, 3)] if opener == "`" else []
                    self.assertEqual(result["coverage"], {"scanned": 3 - len(skipped), "total": 3, "skipped": skipped})

    def test_curly_quotes_across_a_list_pair_without_hiding_lines(self):
        article = "“Gồm:\n- Chờ !\n- Vẫn  sai !\nHết”\nDừng !"
        result = self.format.check(article, today=CHECKED)
        self.assertEqual(positions(result["findings"]), [
            ("space-before-punctuation", 2, 6), ("double-space", 3, 6),
            ("space-before-punctuation", 3, 11), ("space-before-punctuation", 5, 5),
        ])
        self.assertEqual(result["coverage"], {"scanned": 5, "total": 5, "skipped": []})

    def test_masks_stop_at_soft_line_breaks_in_one_list_item(self):
        for delimiter in ("`", '"'):
            with self.subTest(delimiter=delimiter):
                article = f"- {delimiter}Chờ !\n  Còn  chờ !{delimiter}\n  Dừng !"
                result = self.format.check(article, today=CHECKED)
                expected = [
                    ("space-before-punctuation", 1, 7), ("double-space", 2, 6),
                    ("space-before-punctuation", 2, 11), ("space-before-punctuation", 3, 7),
                ]
                skipped = []
                if delimiter == "`":
                    expected = [("space-before-punctuation", 3, 7)]
                    skipped = [skipped_code(1, 2)]
                self.assertEqual(positions(result["findings"]), expected)
                self.assertEqual(result["coverage"], {"scanned": 1 if skipped else 3, "total": 3, "skipped": skipped})

    def test_parentheses_can_enclose_a_list(self):
        self.assert_hits("(gồm:\n- Chờ !\n- Chạy tiếp\n)",
                         [("space-before-punctuation", 2, " !")], columns=[6])

    def test_coverage_keeps_quote_markers_inside_an_open_list_fence(self):
        article = "- ~~~\n> ~~~\n  Chờ !\n  ~~~\nDừng !"
        result = self.format.check(article, today=CHECKED)
        self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 5, 5)])
        self.assertEqual(result["coverage"], {"scanned": 1, "total": 5, "skipped": [
            {"start": 1, "end": 4, "reason": "khối mã"},
        ]})
        self.assertEqual(result["reminders"], [])

    def test_coverage_cli_groups_ranges_by_reason_after_findings(self):
        article = "Trước.\n~~~\nMã !\n~~~\n\nGiữa !\n~~~\nMã khác !\n~~~\n> Trích."
        coverage = {"scanned": 2, "total": 9, "skipped": [
            {"start": 2, "end": 4, "reason": "khối mã"},
            {"start": 7, "end": 9, "reason": "khối mã"},
            {"start": 10, "end": 10, "reason": "trích dẫn"},
        ]}
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            article_path = Path(directory) / "article.md"
            article_path.write_text(article, encoding="utf-8")
            with patch.object(self.format, "date", wraps=date) as clock:
                clock.today.return_value = CHECKED
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(self.format.main([str(article_path)]), 1)
                first, *rest = stdout.getvalue().splitlines()
                self.assertTrue(first.startswith("6:5 "))
                self.assertEqual(rest, [
                    "Đã soi 2 trên 9 dòng có chữ.",
                    "Bỏ qua theo quy định: khối mã ở dòng 2–4, 7–9; trích dẫn ở dòng 10. "
                    "Nếu đó là văn của bạn, hãy tự đọc lại.",
                ])
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(self.format.main([str(article_path), "--json"]), 1)
                result = json.loads(stdout.getvalue())
                self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 6, 5)])
                self.assertEqual(result["coverage"], coverage)
                self.assertEqual(result["reminders"], [])

    def test_coverage_accounts_for_each_nonblank_line_in_the_locked_corpus(self):
        for path in sorted(CORPUS.rglob("*.md")):
            with self.subTest(path=path.relative_to(CORPUS)):
                article = path.read_text(encoding="utf-8")
                lines = article.removeprefix("\ufeff").splitlines()
                nonblank = {number for number, line in enumerate(lines, 1) if line.strip()}
                coverage = self.format.check(article, today=CHECKED)["coverage"]
                covered_by_skip = set()
                for span in coverage["skipped"]:
                    self.assertLessEqual(1, span["start"])
                    self.assertLessEqual(span["start"], span["end"])
                    self.assertLessEqual(span["end"], len(lines))
                    numbers = set(range(span["start"], span["end"] + 1))
                    self.assertFalse(numbers & covered_by_skip)
                    self.assertTrue(numbers & nonblank)
                    covered_by_skip.update(numbers)
                self.assertEqual(coverage["total"], len(nonblank))
                self.assertEqual(coverage["scanned"] + len(nonblank & covered_by_skip), coverage["total"])

    def test_eight_and_letters_do_not_start_emoticons_that_hide_parentheses(self):
        for phrase in ("(REPORT mục 8)", "(câu 8)", "(Điều 8)", "(mục x)", "(mục X)", "(vui quá :) )"):
            with self.subTest(phrase=phrase):
                self.assert_hits(phrase + " Dừng !", [("space-before-punctuation", 1, " !")])
        for face in (":)", ";)", ":-(", "=)"):
            with self.subTest(face=face):
                self.assert_hits(f"Vui {face} rồi dừng !", [("space-before-punctuation", 1, " !")])

    def test_space_before_colon_is_exempt_only_when_a_digit_follows(self):
        for sample in ("số liệu :63", "(nhánh :51, :134)"):
            with self.subTest(sample=sample):
                self.assertEqual(positions(self.findings(sample + ". Gồm : ba mục")),
                                 [("space-before-punctuation", 1, len(sample) + 6)])

    def test_unpaired_order_marks_require_short_tokens_at_word_or_dash_boundaries(self):
        for sample in ("làm 1)–5); xong", "người viết; 3) QA chạy", "= 0. 5) kiểm",
                       "a) mở; b) đóng", "làm 12) và -đ)", "Tại điểm a) và khoản 2)"):
            with self.subTest(sample=sample):
                self.assert_hits(sample + ". Dừng !", [("space-before-punctuation", 1, " !")])
        self.assert_hits("Năm 2026) và mã x5) có hiệu lực. Dừng !",
                         [("unbalanced-pair", 1, ")"), ("unbalanced-pair", 1, ")"),
                          ("space-before-punctuation", 1, " !")])
        self.assert_hits("2026) có hiệu lực. Dừng !",
                         [("unbalanced-pair", 1, ")"), ("space-before-punctuation", 1, " !")])

    def test_half_open_numeric_ranges_allow_semicolon_and_spaced_comma(self):
        for sample in ("(7, 61]", "[0; 5)", "[0,25; 0,5)", "[0,25–0,5)"):
            with self.subTest(sample=sample):
                self.assert_hits(sample + " rồi dừng !", [("space-before-punctuation", 1, " !")])
        for sample in ("[a, b)", "[7,61)"):
            with self.subTest(sample=sample):
                found = self.findings(sample + " rồi dừng !")
                self.assertIn(("unbalanced-pair", "["), [(hit["rule"], hit["excerpt"]) for hit in found])
                self.assertEqual((found[-1]["rule"], found[-1]["excerpt"]), ("space-before-punctuation", " !"))

    def test_list_fences_close_without_hiding_later_prose(self):
        for opener, closer in (("- ```md", "  ```"), ("  1. ~~~md", "     ~~~"),
                               ("    ```md", "    ```")):
            with self.subTest(opener=opener):
                text = f"- Mục cha.\n{opener}\n     Trong  code !\n{closer}\nDừng !\nVẫn  sai."
                self.assert_hits(text, [("space-before-punctuation", 5, " !"), ("double-space", 6, "  ")],
                                 columns=[5, 4])

    def test_multiple_list_markers_on_one_line_open_the_nested_fence(self):
        for markers, fence, indent in (("- - ", "~~~", "    "), ("1. - ", "```", "     ")):
            with self.subTest(markers=markers, fence=fence):
                article = f"{markers}{fence}md\n{indent}Chờ !\n{indent}{fence}\nDừng !\nVẫn  sai."
                self.assert_hits(article, [("space-before-punctuation", 4, " !"), ("double-space", 5, "  ")],
                                 columns=[5, 4])

    def test_horizontal_rule_with_initial_blank_does_not_hide_prose(self):
        article = "---\n\n# Báo cáo\n\nDừng !\n\nVẫn  sai.\n\n---\n\nKết."
        self.assert_hits(article, [("space-before-punctuation", 5, " !"), ("double-space", 7, "  ")],
                         columns=[5, 4])
        article = "---\n\ntitle: Chờ !\n---\nDừng !"
        self.assert_hits(article, [("space-before-punctuation", 3, " !"),
                                  ("space-before-punctuation", 5, " !")], columns=[11, 5])

    def test_front_matter_requires_a_key_and_only_metadata_lines(self):
        for article in (
            "---\ntitle: Chờ !\nitems:\n  label: Chờ !\n  ---\n- Chờ !\n# Chờ !\n...\nDừng !",
            '+++\n\ntitle = "Chờ !"\n# Chờ !\n+++\nDừng !',
        ):
            with self.subTest(article=article):
                self.assert_hits(article, [("space-before-punctuation", len(article.splitlines()), " !")], columns=[5])
        for article, columns in (
            ("---\ntitle: Chờ !\nDừng !\n---\nKết.", [11, 5]),
            ("---\n# Chờ !\n- Chờ !\n---\nKết.", [6, 6]),
            ("---\ntitle = Chờ !\n# Chờ !\n---\nKết.", [12, 6]),
        ):
            with self.subTest(article=article):
                self.assert_hits(article, [("space-before-punctuation", 2, " !"),
                                          ("space-before-punctuation", 3, " !")], columns=columns)

    def test_unclosed_list_fence_hides_to_eof(self):
        article = "Dừng !\n- ````md\n  ```\n  Trong  code !\nCuối  bài !\n\n"
        result = self.format.check(article, today=CHECKED)
        self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 1, 5)])
        self.assertEqual(result["coverage"], {"scanned": 1, "total": 5, "skipped": [
            {"start": 2, "end": 6, "reason": "khối mã"},
        ]})
        self.assertEqual(result["reminders"], [
            "CHƯA SOI HẾT BÀI. Có 1 lời báo ở 1 dòng đã soi, và còn 4 dòng chưa soi: 2–6 "
            "(khối mã mở ở dòng 2 chưa đóng). Bạn hãy xem 1 lời báo ở trên, thêm dòng đóng khối mã, "
            "rồi chạy lại vì có thể còn lỗi khác.",
        ])

    def test_unclosed_fence_reminder_is_visible_in_both_cli_formats(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            article = Path(directory) / "article.md"
            for first, opener, code in (("Trước.", "```md", 0), ("Dừng !", "- ~~~md", 1)):
                reminder = (
                    "CHƯA SOI HẾT BÀI. Có 1 lời báo ở 1 dòng đã soi, và còn 2 dòng chưa soi: 2–3 "
                    "(khối mã mở ở dòng 2 chưa đóng). Bạn hãy xem 1 lời báo ở trên, thêm dòng đóng khối mã, "
                    "rồi chạy lại vì có thể còn lỗi khác." if code else
                    "CHƯA SOI HẾT BÀI. Chưa thấy lỗi ở 1 dòng đã soi, nhưng còn 2 dòng chưa soi: 2–3 "
                    "(khối mã mở ở dòng 2 chưa đóng). Bạn hãy thêm dòng đóng khối mã, rồi chạy lại."
                )
                article.write_text(f"{first}\n{opener}\n  Chờ !", encoding="utf-8")
                for flags in ([], ["--json"]):
                    with self.subTest(first=first, flags=flags), patch.object(self.format, "date", wraps=date) as clock:
                        clock.today.return_value = CHECKED
                        stdout = io.StringIO()
                        with redirect_stdout(stdout):
                            self.assertEqual(self.format.main([str(article), *flags]), code)
                        if flags:
                            result = json.loads(stdout.getvalue())
                            expected = [("space-before-punctuation", 1, 5)] if code else []
                            self.assertEqual(positions(result["findings"]), expected)
                            self.assertEqual(result["coverage"], {"scanned": 1, "total": 3, "skipped": [
                                {"start": 2, "end": 3, "reason": "khối mã"},
                            ]})
                            self.assertEqual(result["reminders"], [reminder])
                        else:
                            lines = stdout.getvalue().splitlines()
                            self.assertEqual(lines[code:], [
                                "Đã soi 1 trên 3 dòng có chữ.", reminder,
                            ])
                            if code:
                                self.assertTrue(lines[0].startswith("1:5 "))

    def test_indented_list_code_after_blank_uses_content_indent(self):
        article = "- Ví dụ:\n\n      Chờ !\n      Hai  từ.\n\n  Chờ !\n  Hai  từ.\nDừng !"
        self.assert_hits(article, [("space-before-punctuation", 6, " !"), ("double-space", 7, "  "),
                                  ("space-before-punctuation", 8, " !")], columns=[6, 6, 5])
        self.assert_hits("- Ví dụ:\n      Chờ !\nDừng !",
                         [("space-before-punctuation", 2, " !"), ("space-before-punctuation", 3, " !")],
                         columns=[10, 5])

    def test_indented_code_containing_a_list_fence_does_not_swallow_prose(self):
        self.assert_hits("    - ```md\n    Trong  code !\n\nDừng !",
                         [("space-before-punctuation", 4, " !")], columns=[5])

    def test_balanced_url_and_markdown_destinations(self):
        for destination in ("https://a.vn/abc_(x,y)/2kg", "[mẫu](./abc_(x,y)/2kg)",
                            "![mẫu](./abc_(x,y)/2kg)", '![x](<a b(x,y).png> "x  y")'):
            with self.subTest(destination=destination):
                self.assert_hits(f"Đọc {destination} và 3kg.", [("unit-spacing", 1, "kg")],
                                 columns=[len(destination) + 10])
        self.assert_hits("Đọc ![mẫu] rồi dừng !", [("space-before-punctuation", 1, " !"),
                                                    ("space-before-punctuation", 1, " !")], columns=[4, 20])

    def test_bare_domains_hide_balanced_paths_but_leave_neighboring_units(self):
        for url, column in (("example.org/tin/2kg", 35), ("example.org/tin_(x,y)/2kg", 41)):
            with self.subTest(url=url):
                self.assert_hits(f"Xem ({url}) và mua 2kg.", [("unit-spacing", 1, "kg")], columns=[column])
        self.assert_hits("Xem example.org/tin_(x,y)/2kg) và mua 2kg.",
                         [("unbalanced-pair", 1, ")"), ("unit-spacing", 1, "kg")], columns=[30, 40])

    def test_invalid_image_target_does_not_hide_prose(self):
        self.assert_hits("Đọc ![mẫu](không  có đích) rồi dừng !",
                         [("space-before-punctuation", 1, " !"), ("double-space", 1, "  "),
                          ("space-before-punctuation", 1, " !")], columns=[4, 17, 36])

    def test_straight_quotes_distinguish_unmatched_openers_and_inches(self):
        self.assert_hits('Mở "quên.\nDừng !\nNói "a  b" xong.', [("space-before-punctuation", 2, " !")],
                         columns=[5])
        self.assert_hits('Màn hình 15" và  17". Đọc "có  cặp !" rồi dừng !',
                         [("double-space", 1, "  "), ("space-before-punctuation", 1, " !")], columns=[16, 47])

    def test_straight_quotes_inside_emphasis_hide_only_the_quoted_text(self):
        for marker, column in (("**", 34), ("_", 32)):
            with self.subTest(marker=marker):
                self.assert_hits(f'Anh nói {marker}"Chờ  tôi !"{marker} rồi dừng !',
                                 [("space-before-punctuation", 1, " !")], columns=[column])

    def test_parenthesized_order_marks_restore_only_related_openers(self):
        for article, expected in (
            ("(gồm a) mở; b) đóng)", []),
            ("(gồm a) mở; b) đóng))", [("unbalanced-pair", 1, 21)]),
            ("(Điều 8)", []),
            ("Xem (Điều 8). Văn bản này có hiệu lực).", [("unbalanced-pair", 1, 38)]),
            ("(REPORT mục 8) rồi (thiếu", [("unbalanced-pair", 1, 20)]),
            ("(gồm 1) mở; 2) đóng) rồi dừng !", [("space-before-punctuation", 1, 30)]),
            ("(1) x; 2) y; 3) z)", []),
            ("(gồm 1) x; 2) y; 3) z)", []),
            ("(gồm a) mở;\nb) đóng) rồi dừng !", [("space-before-punctuation", 2, 18)]),
            ("(gồm a) mở; c) đóng)", []),
            ("(gồm a) mở; b) c)", []),
            ("(gồm d) mở; đ) đóng; e) hết)", []),
            ("(gồm d) mở; đ) đóng))", [("unbalanced-pair", 1, 21)]),
            ("(bước 1) làm; 2) kiểm.", []),
            ("(bước 1) làm; 2) kiểm, rồi (thiếu", [("unbalanced-pair", 1, 28)]),
            ("Xem (Điều 8) rồi đến 9)", []),
            ("Xem (Điều 8). 9) QA chạy.", []),
            ("Xem (Điều 8) đã ghi. 9) QA chạy.", []),
        ):
            with self.subTest(article=article):
                self.assertEqual(positions(self.findings(article)), expected)

    def test_half_open_numeric_ranges_exempt_only_the_two_ends(self):
        text = "[0,25–0,5), (0,5–1,0], [1  – 3) và [abc) rồi dừng !"
        self.assert_hits(text, [("double-space", 1, "  "), ("unbalanced-pair", 1, "["),
                                ("unbalanced-pair", 1, ")"), ("space-before-punctuation", 1, " !")],
                         columns=[26, 36, 40, 50])
        self.assert_hits("[0,25–0,5 rồi dừng !", [("unbalanced-pair", 1, "["),
                                                ("space-before-punctuation", 1, " !")])

    def test_tone_sentence_start_continues_across_soft_breaks_and_resets_in_lists(self):
        self.assert_hits("Tôi gọi\nHoà đến nghe hòa nhạc !", [("space-before-punctuation", 2, " !")])
        self.assert_hits("Có người đến\n- Hoà vào nền. Ta hòa tiếp !",
                         [("mixed-tone-placement", 2, "hòa"), ("space-before-punctuation", 2, " !")])
        self.assert_hits("Đã xong.\nHoà vào nền và hòa tiếp !",
                         [("mixed-tone-placement", 2, "hòa"), ("space-before-punctuation", 2, " !")])

    def test_currency_suffix_votes_on_grouping_without_becoming_a_unit(self):
        for suffix in ("đ", "₫"):
            with self.subTest(suffix=suffix):
                self.assert_hits(f"Giá 1.234.567,89{suffix} và 1,234,567.89{suffix}, mua 3kg.",
                                 [("mixed-thousands-separator", 1, "1,234,567.89"), ("unit-spacing", 1, "kg")])

    def test_emphasized_serial_slots_keep_other_double_space(self):
        for label in ("**Số:**", "_Số:_", "__Số__:", "*Số*:"):
            with self.subTest(label=label):
                self.assert_hits(label + "     /QĐ-ABC, hai  từ", [("double-space", 1, "  ")],
                                 columns=[len(label) + 18])

    def test_underscores_distinguish_emphasized_values_and_identifiers(self):
        self.assert_hits("ma_12kg_a, _12kg_, _05-01-2026_ cạnh 05/01/2026 và dừng !",
                         [("unit-spacing", 1, "kg"), ("mixed-date-format", 1, "05/01/2026"),
                          ("space-before-punctuation", 1, " !")], columns=[15, 38, 56])
        self.assert_hits("_1.234.567_ và _1,234,567_ !",
                         [("mixed-thousands-separator", 1, "1,234,567"), ("space-before-punctuation", 1, " !")])

    def test_ignored_phrase_preserves_punctuation_outside_it(self):
        self.assert_hits("Tôi gặp Hoà,hôm nay; gặp Nhãn  lạ rồi dừng !",
                         [("missing-space-after-punctuation", 1, "h"), ("space-before-punctuation", 1, " !")],
                         ignore=("Hoà", "Hoà", "Nhãn  lạ"))

    def test_duplicate_ignore_phrases_are_compiled_once(self):
        with patch.object(re, "compile", wraps=re.compile) as compile_rx:
            self.assert_hits("Gặp Hoà,hôm nay !",
                             [("missing-space-after-punctuation", 1, "h"), ("space-before-punctuation", 1, " !")],
                             ignore=("Hoà", " Hoa\u0300 ", "Hoà"))
        self.assertEqual(sum("Hoà" in str(call.args[0]) for call in compile_rx.call_args_list), 1)

    def test_invalid_rule_metadata_stops_before_reporting_real_error(self):
        for mutation, diagnostic in (("duplicate-rule", "trùng"), ("duplicate-source", "trùng"),
                                     ("unofficial-law", "official"), ("unconfirmed-law", "status"),
                                     ("string-checkable", "checkable")):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory(dir=ROOT) as directory:
                data = json.loads(RULES.read_text(encoding="utf-8"))
                unit = next(rule for rule in data["rules"] if rule["id"] == "unit-spacing")
                if mutation == "duplicate-rule":
                    data["rules"].append(unit.copy())
                elif mutation == "duplicate-source":
                    data["sources"].append(data["sources"][0].copy())
                elif mutation == "unofficial-law":
                    unit["basis"] = "law"
                elif mutation == "unconfirmed-law":
                    source = next(source for source in data["sources"] if source["id"] == "nd30")
                    self.assertEqual(source["confidence"], "official")
                    source["status"] = "unconfirmed"
                else:
                    unit["checkable"] = "yes"
                article = Path(directory) / "article.md"
                article.write_text("Thùng 3kg !", encoding="utf-8")
                catalog = Path(directory) / "rules.json"
                catalog.write_text(json.dumps(data), encoding="utf-8")
                stdout, stderr = io.StringIO(), io.StringIO()
                with patch.object(self.format, "RULES_PATH", catalog), redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(self.format.main([str(article)]), 2)
                self.assertEqual(stdout.getvalue(), "")
                self.assertIn(diagnostic, stderr.getvalue())

    def test_padding_after_list_and_footnote_markers(self):
        self.assert_hits("-  Mục  lỗi\n[^1]:  Ghi chú  lỗi\n2)  Lại sai !",
                         [("double-space", 1, "  "), ("double-space", 2, "  "),
                          ("space-before-punctuation", 3, " !")], columns=[7, 15, 12])

    def test_html_entities_and_tags_exempt_syntax_only(self):
        self.assert_hits('Chào &nbsp;bạn. <img src="a"  alt="b"> <em>Bên  trong !</em> Dừng !',
                         [("double-space", 1, "  "), ("space-before-punctuation", 1, " !"),
                          ("space-before-punctuation", 1, " !")], columns=[47, 54, 66])

    def test_math_pairs_and_single_dollar_price_markers(self):
        self.assert_hits("$f(x,y)$ và $a_{i,j}$, giá $5 và  $6, rồi dừng !",
                         [("double-space", 1, "  "), ("space-before-punctuation", 1, " !")])

    def test_order_marker_requires_list_start_or_item_word(self):
        self.assert_hits("a) Xem điểm a), khoản 2) và mục b). Năm 2026) còn lỗi !",
                         [("unbalanced-pair", 1, ")"), ("space-before-punctuation", 1, " !")], columns=[45, 54])

    def test_backslash_inside_code_does_not_escape_closing_backtick(self):
        self.assert_hits("Giữ `Mở  !\\` rồi dừng !", [("space-before-punctuation", 1, " !")])

    def test_composable_latin_letters_and_original_neighboring_error(self):
        self.assert_hits("Franc\u0327ois vä thử !",
                         [("decomposed-diacritics", 1, "ç"), ("decomposed-diacritics", 1, "ä"),
                          ("space-before-punctuation", 1, " !")])

    def test_a_latin_letter_can_compose_even_with_a_remaining_mark(self):
        self.assert_hits("Franc\u0327\u0338ois thử !",
                         [("decomposed-diacritics", 1, "ç"), ("space-before-punctuation", 1, " !")])

    def test_general_matches_the_entire_locked_answer(self):
        expected = json.loads((CORPUS / "expected.json").read_text(encoding="utf-8"))
        expected = Counter((row["file"], row["rule"], row["line"], row["column"])
                           for row in expected if row["profile"] == "general")
        actual = Counter()
        for path in sorted(CORPUS.rglob("*.md")):
            file = path.relative_to(CORPUS).as_posix()
            actual.update((file, *hit) for hit in positions(self.findings(path.read_text(encoding="utf-8"))))
        self.assertEqual(actual, expected)

    def test_clean_corpus(self):
        for path in sorted((CORPUS / "clean").glob("*.md")):
            with self.subTest(path=path.name):
                self.assertEqual(self.findings(path.read_text(encoding="utf-8")), [])

    def test_protected_regions_keep_columns_and_do_not_create_findings(self):
        text = ('---\ntitle: Ca\u0301t  !\n---\n> Ca\u0301t  !\n'
                '~~~md\nCa\u0301t  !\n~~~\n'
                '“Ca\u0301t  !”, "Ca\u0301t  !"; ``Ca\u0301t  !``; Mở !\n'
                'URL https://example.org/Mở!máy, tệp tủ.md và tên miền example.org.\n'
                'Từ Nhãn  lạ ! và Nhãn  lạ quá.\n'
                'Mở“giữ nguyên”máy, giữ `một` dấu cách.')
        self.assertEqual(positions(self.findings(text, ignore=("Nhãn  lạ !", "Nhãn  lạ"))),
                         [("space-before-punctuation", 8, 35)])

    def test_indented_code_is_protected_and_multiline_quote_content_is_checked(self):
        text = '    Nhãn  thử !\n    Ca\u0301t !\n\nMục “Nhãn  thử !\nCa\u0301t !”, rồi kết.\nDừng !'
        self.assertEqual(positions(self.findings(text)), [
            ("double-space", 4, 10), ("space-before-punctuation", 4, 15),
            ("decomposed-diacritics", 5, 2), ("space-before-punctuation", 5, 4),
            ("space-before-punctuation", 6, 5),
        ])

    def test_inline_code_wrapped_across_lines_is_checked(self):
        text = 'Nhãn ``Ca\u0301t  ghi !\nchờ  máy !`` và dừng !'
        result = self.format.check(text, today=CHECKED)
        self.assertEqual(positions(result["findings"]), [])
        self.assertEqual(result["coverage"], {"scanned": 0, "total": 2, "skipped": [skipped_code(1, 2)]})

    def assert_cli_output(self, article, coverage, reminders, *, findings=(), regulatory=None):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "article.md"
            path.write_text(article, encoding="utf-8")
            for flags in ([], ["--json"]):
                with self.subTest(flags=flags), patch.object(self.format, "date", wraps=date) as clock:
                    clock.today.return_value = CHECKED
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        self.assertEqual(self.format.main([str(path), *flags]), int(bool(findings)))
                    if flags:
                        result = json.loads(stdout.getvalue())
                        self.assertEqual(positions(result["findings"]), list(findings))
                        self.assertEqual(result["coverage"], coverage)
                        self.assertEqual(result["reminders"], reminders)
                    else:
                        lines = stdout.getvalue().splitlines()
                        self.assertEqual([line.split(" ", 1)[0] for line in lines[:len(findings)]],
                                         [f"{line}:{column}" for _, line, column in findings])
                        expected = [f"Đã soi {coverage['scanned']} trên {coverage['total']} dòng có chữ."]
                        if regulatory:
                            expected.append(regulatory)
                        self.assertEqual(lines[len(findings):], expected + reminders)

    def test_dangling_code_reports_the_same_unchecked_paragraph_in_both_cli_formats(self):
        for article, start, end, skipped, regulatory in (
            ("(Nội dung.\nChờ `\nCuối]", 2, 3, [skipped_code(2, 2)], None),
            ("| Mục |\n| --- |\n| (Mở |\n| `Mã |\n| Cuối] |", 4, 5, [
                {"start": 2, "end": 2, "reason": "dòng phân cách bảng"}, skipped_code(4, 4),
            ], "Bỏ qua theo quy định: dòng phân cách bảng ở dòng 2. Nếu đó là văn của bạn, hãy tự đọc lại."),
            ("- (Mở\n- `Mã\n- Cuối]", 2, 3, [skipped_code(2, 2)], None),
        ):
            with self.subTest(article=article):
                scanned = end - len(skipped)
                summary = (f"CHƯA SOI HẾT BÀI. Chưa thấy lỗi ở {scanned} dòng đã soi, nhưng còn 1 dòng chưa soi: "
                           f"{start} (có dấu ` chưa khép trong dòng). Chưa kiểm cặp ngoặc và nháy ở dòng 1–{end}. "
                           "Bạn hãy thêm hoặc bỏ dấu ` cho đủ cặp trên từng dòng đó, rồi chạy lại. "
                           "Nếu đoạn mã bị ngắt sang dòng sau, hãy viết nó trọn trên một dòng.")
                self.assert_cli_output(article, {"scanned": scanned, "total": end, "skipped": skipped},
                                       [summary], regulatory=regulatory)

    def test_dangling_code_checks_other_lines_and_reports_incomplete_with_findings(self):
        self.assert_cli_output("Giữ `mã\nđuôi` rồi dừng !\nDừng !",
                               {"scanned": 1, "total": 3, "skipped": [skipped_code(1, 2)]}, [
            "CHƯA SOI HẾT BÀI. Có 1 lời báo ở 1 dòng đã soi, và còn 2 dòng chưa soi: 1–2 "
            "(có dấu ` chưa khép trong dòng). Chưa kiểm cặp ngoặc và nháy ở dòng 1–3. Bạn hãy xem 1 lời báo "
            "ở trên, sửa dấu ` ở các dòng này, rồi chạy lại vì có thể còn lỗi khác. "
            "Nếu đoạn mã bị ngắt sang dòng sau, hãy viết nó trọn trên một dòng.",
        ], findings=[("space-before-punctuation", 3, 5)])

    def test_dangling_code_depends_on_the_length_of_each_run(self):
        result = self.format.check("``a` b`\nDừng !", today=CHECKED)
        self.assertEqual(positions(result["findings"]), [("space-before-punctuation", 2, 5)])
        self.assertEqual(result["coverage"], {"scanned": 1, "total": 2, "skipped": [skipped_code(1, 1)]})

    def test_only_metadata_or_closed_fence_is_a_complete_scan_in_both_cli_formats(self):
        for article, reason in (("---\ntitle: Ví dụ\n---", "phần đầu tệp"), ("~~~\nChờ !\n~~~", "khối mã")):
            with self.subTest(reason=reason):
                self.assert_cli_output(article, {"scanned": 0, "total": 3, "skipped": [
                    {"start": 1, "end": 3, "reason": reason},
                ]}, [complete_summary(0)], regulatory=(
                    f"Bỏ qua theo quy định: {reason} ở dòng 1–3. Nếu đó là văn của bạn, hãy tự đọc lại."
                ))

    def test_parenthesis_ranges_with_emphasis_and_punctuation(self):
        for article, expected in (
            ("làm 1)–5); xong", []),
            ("**a) Tier model 1–5: …**", []),
            ("_a) Phạm vi_", []),
            ("(theo điểm a), b) khoản 1 của Nghị định này)", []),
            ("(theo DN3 (a) đã chốt)", []),
            ("(theo DN3 (a) đã chốt", [("unbalanced-pair", 1, 1)]),
            ("[a (b]", [("unbalanced-pair", 1, 4)]),
            ("b1) 7b) ii)", [("unbalanced-pair", 1, column) for column in (3, 7, 11)]),
        ):
            with self.subTest(article=article):
                self.assertEqual(positions(self.findings(article)), expected)

    def test_tone_reports_whole_syllable_of_later_style_in_tie(self):
        found, = self.findings("Khỏe rồi. Ta khoẻ tiếp.")
        self.assertEqual((found["column"], found["excerpt"]), (14, "khoẻ"))
        self.assertEqual(found["rule"], "mixed-tone-placement")

    def test_uniform_tone_styles_and_capitalized_mid_sentence_name(self):
        for text in ("hoà và khoẻ", "hòa và khỏe", "Chị Hoà Mây viết hòa.", "Chị viết hòa; Hoà Mây ghi tiếp."):
            with self.subTest(text=text):
                self.assertEqual(self.findings(text), [])

    def test_first_word_after_a_list_number_counts_as_sentence_initial(self):
        found, = self.findings("1) Hòa trên giấy. Ta hoà vào nước.")
        self.assertEqual(found["excerpt"], "hoà")

    def test_columns_and_excerpts_are_on_the_normalized_line(self):
        found = self.findings("Ca\u0301t  â\u0301m !")
        self.assertEqual(positions(found), [("decomposed-diacritics", 1, 2),
                                             ("double-space", 1, 4),
                                             ("decomposed-diacritics", 1, 6),
                                             ("space-before-punctuation", 1, 8)])
        self.assertEqual([item["excerpt"] for item in found], ["á", "  ", "ấ", " !"])

    def test_single_group_cannot_vote_on_style(self):
        for text in ("1.500", "1.500 và 1,234,567", "1,500 và 1.234.567", "1.234,5 và 1,234,567"):
            with self.subTest(text=text):
                self.assertEqual(self.findings(text), [])

    def test_thousands_can_vote_with_two_groups_and_a_decimal_tail(self):
        found, = self.findings("1.234.567,89 và 1,234,567.89")
        self.assertEqual((found["rule"], found["excerpt"]), ("mixed-thousands-separator", "1,234,567.89"))

    def test_dates_need_real_calendar_values_exact_width_and_token_boundaries(self):
        invalid = ('29-02-2025 31-04-2026 01-13-2026 01-01-0000 0-12-2026 '
                   'x01-12-2026 01-12-2026x 101-12-2026 01-12-20261 '
                   '/01-12-2026 01-12-2026/ -01-12-2026 01-12-2026-')
        self.assertEqual(self.findings("29/02/2024 " + invalid), [])
        self.assertEqual(positions(self.findings("29/02/2024 29-02-2024")), [("mixed-date-format", 1, 12)])

    def test_only_listed_units_and_unit_report_copies_catalog(self):
        rules = json.loads(RULES.read_text(encoding="utf-8"))["rules"]
        unit = next(rule for rule in rules if rule["id"] == "unit-spacing")
        units = "mm cm km mg kg ml ha kW kWh °C".split()
        found = self.findings(" ".join("2" + unit for unit in units) + " 2% 2đ 2m 2g 2L 2KWh 2kgx")
        self.assertEqual([item["excerpt"] for item in found], units)
        self.assertEqual({item["rule"] for item in found}, {"unit-spacing"})
        self.assertEqual({(item["basis"], item["message"]) for item in found}, {("convention", unit["message"])})
        self.assertIn("chưa xác nhận còn hiệu lực", unit["message"])

    def test_unit_spacing_needs_a_number_but_not_its_exact_value(self):
        found, = self.findings("1,500kg và mã 1.2.3kg")
        self.assertEqual((found["rule"], found["column"]), ("unit-spacing", 6))

    def test_missing_space_after_period_requires_lowercase_word_and_titlecase_word(self):
        good = "A.Mở sổ. SỔ.Mở rồi. chốt.MỞ cửa. 7.30 TP.HCM PGS.TS bai.md."
        self.assertEqual(self.findings(good), [])
        self.assertEqual(positions(self.findings("Chốt sổ.Mở cửa.")),
                         [("missing-space-after-punctuation", 1, 9)])

    def test_period_prefix_exceptions_and_emoticons(self):
        self.assertEqual(self.findings("Tệp .md và .NET, số .5, chuỗi ..., dấu :) và ;) và :-(."), [])
        self.assertEqual(positions(self.findings("Hết câu .")), [("space-before-punctuation", 1, 8)])

    def test_reminders_use_injected_day_and_active_sources_only(self):
        self.assertEqual(self.format.check("", today=CHECKED + timedelta(days=180))["reminders"], [])
        result = self.format.check("", today=CHECKED + timedelta(days=181))
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["reminders"], self.expected_reminders())

    def expected_reminders(self):
        return [
            "Kiểm lại nguồn Quy cách chữ Việt của xưởng viết (kiểm lần cuối ngày 2026-12-27).",
            "Kiểm lại nguồn 86/2012/NĐ-CP (kiểm lần cuối ngày 2026-12-27).",
        ]

    def test_empty_input_and_crlf(self):
        self.assertEqual(self.findings(""), [])
        self.assertEqual(positions(self.findings("Đúng.\r\nMở !\r\n")), [("space-before-punctuation", 2, 3)])

    def test_document_number_blanks_exempt_only_the_fill_slot(self):
        for suffix in ("QĐ-ABC", "TTr-ABC"):
            with self.subTest(suffix=suffix):
                stamp = "Số:     /" + suffix
                self.assertEqual(positions(self.findings(stamp + " bị  lỗi")), [("double-space", 1, len(stamp) + 4)])

    def test_place_date_blanks_exempt_only_day_and_month_slots(self):
        self.assertEqual(self.findings("Hà Nội, ngày     tháng     năm 2026"), [])
        self.assertEqual(positions(self.findings("Hà Nội, ngày     tháng     năm 2026, hai  từ")),
                         [("double-space", 1, 41)])
        self.assertEqual(positions(self.findings("Hẹn ngày     tháng     năm sau.")),
                         [("double-space", 1, 9), ("double-space", 1, 19)])

    def test_scanner_and_humanizer_use_shared_number_reader(self):
        spec = importlib.util.spec_from_file_location("polish_check", ROOT / "skills/04-humanizer/scripts/polish_check.py")
        polish = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(polish)
        self.assertIs(self.format.NUMBERS, polish.NUMBERS)
        reader = self.format.NUMBERS.read_number_part

        def without_group_style(part):
            return reader(part)._replace(value="123", thousands_separator=None)

        with patch.object(polish.NUMBERS, "read_number_part", side_effect=without_group_style):
            self.assertEqual(self.findings("1.234.567 và 1,234,567"), [])
            self.assertEqual(list(polish.number_tokens("1.234.567")), [((("123", False),), "")])

    def test_scanner_uses_tone_spans(self):
        with patch.object(self.format.COUNTERS, "tone_mark_spans", return_value=[(0, 2, "old"), (3, 6, "new")]):
            self.assertEqual(positions(self.findings("Ta nay")), [("mixed-tone-placement", 1, 4)])

    def test_cli_option_list_and_no_fix(self):
        help_result = self.cli("--help")
        self.assertEqual(set(re.findall(r"--[\w-]+", help_result.stdout)),
                         {"--help", "--profile", "--ignore-file", "--json"})
        result = self.cli(CORPUS / "faulty/punctuation.md", "--fix")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("unrecognized arguments: --fix", result.stderr)

    def test_cli_administrative_reports_unsupported(self):
        result = self.cli(CORPUS / "clean/story.md", "--profile", "administrative", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("chưa hỗ trợ", result.stderr)
        with self.assertRaisesRegex(ValueError, "chưa hỗ trợ"):
            self.format.check("", profile="administrative")

    def test_cli_read_only_with_labels_ignore_and_exit_codes(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            article = Path(directory) / "bài.md"
            ignored = Path(directory) / "bỏ qua.txt"
            source = "\ufeffNhãn  lạ\r\nCa\u0301t !\r\n".encode("utf-8")
            article.write_bytes(source)
            ignored.write_text("Nhãn  lạ\n", encoding="utf-8-sig")
            result = self.cli(article, "--ignore-file", ignored, "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(positions(findings), [("decomposed-diacritics", 2, 2), ("space-before-punctuation", 2, 4)])
            self.assertEqual({item["basis"] for item in findings}, {"convention", "technical"})
            readable = self.cli(article, "--ignore-file", ignored)
            self.assertIn("thông lệ", readable.stdout)
            self.assertIn("kỹ thuật", readable.stdout)
            self.assertEqual(article.read_bytes(), source)
            self.assertEqual(self.cli(CORPUS / "clean/story.md").returncode, 0)
            self.assertEqual(self.cli(article.with_suffix(".missing")).returncode, 2)
            self.assertEqual(self.cli(article, "--ignore-file", ignored.with_suffix(".missing")).returncode, 2)

    def test_cli_reminders_do_not_change_exit_code(self):
        later = CHECKED + timedelta(days=181)
        for name, expected, count in (("clean/story.md", 0, 7), ("faulty/punctuation.md", 1, 16)):
            reminders = self.expected_reminders() + ([] if expected else [complete_summary(count)])
            for flags in ([], ["--json"]):
                with self.subTest(name=name, flags=flags), patch.object(self.format, "date", wraps=date) as clock:
                    clock.today.return_value = later
                    stdout = io.StringIO()
                    with redirect_stdout(stdout):
                        self.assertEqual(self.format.main([str(CORPUS / name), *flags]), expected)
                    if flags:
                        result = json.loads(stdout.getvalue())
                        self.assertEqual(list(result), ["findings", "coverage", "reminders"])
                        self.assertEqual(bool(result["findings"]), bool(expected))
                        self.assertEqual(result["reminders"], reminders)
                    else:
                        lines = stdout.getvalue().splitlines()
                        self.assertEqual([line for line in lines if line.startswith("Kiểm lại nguồn ")],
                                         self.expected_reminders())
                        self.assertEqual(lines[-len(reminders):], reminders)
                        summaries = [index for index, line in enumerate(lines[:-len(reminders)])
                                     if line.startswith("Đã soi ")]
                        self.assertEqual(len(summaries), 1)
                        summary = summaries[0]
                        self.assertEqual(lines[summary], f"Đã soi {count} trên {count} dòng có chữ.")
                        self.assertEqual(any(re.match(r"^\d+:\d+ ", line) for line in lines[:summary]), bool(expected))
                        self.assertEqual(lines[summary + 1:-len(reminders)], [])

    def test_cli_reports_malformed_catalog(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            catalog = Path(directory) / "broken.json"
            for value in ("not json", "{}", '{"review_after_days": 180, "sources": [], "rules": []}'):
                with self.subTest(value=value):
                    catalog.write_text(value, encoding="utf-8")
                    with patch.object(self.format, "RULES_PATH", catalog):
                        self.assertEqual(self.format.main([str(CORPUS / "clean/story.md")]), 2)

    def test_catalog_missing_a_general_rule_is_an_error_even_on_an_empty_article(self):
        data = json.loads(RULES.read_text(encoding="utf-8"))
        data["rules"] = [rule for rule in data["rules"] if rule["id"] != "unbalanced-pair"]
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            catalog = Path(directory) / "partial.json"
            catalog.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(self.format, "RULES_PATH", catalog):
                with self.assertRaisesRegex(ValueError, "unbalanced-pair"):
                    self.format.check("")

    def test_preferences_order_markers_and_table_padding_are_accepted(self):
        text = ('a) Tên & việc — ghi "nháp", và xem mục a).\n'
                '1) Nhắc lại (theo mẫu).\n'
                '| Nhãn  | Giá trị    |\n'
                '  Đầu dòng, giữ hai dấu cuối dòng.  ')
        self.assertEqual(self.findings(text), [])
