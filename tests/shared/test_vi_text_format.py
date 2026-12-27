import json
import re
import unittest
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "shared" / "references" / "vi-text-format.md"
RULES = ROOT / "shared" / "rules" / "vi-text-rules.json"
BYTE_LIMIT = 6_000
MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\(([^)\n]+)\)")
DOCUMENT_NUMBER = re.compile(
    r"\b\d+(?:(?:/\d{4})?/[A-ZĐ][\w-]*|-[A-ZĐ][\w-]*/[A-ZĐ][\w-]*)\b"
)


class ViTextFormatTests(unittest.TestCase):
    def read_guide(self):
        self.assertTrue(GUIDE.is_file(), f"Chưa có {GUIDE.relative_to(ROOT).as_posix()}")
        return GUIDE.read_text(encoding="utf-8")

    def assert_byte_limit(self, content):
        self.assertLessEqual(len(content.encode("utf-8")), BYTE_LIMIT, "Vượt 6.000 byte UTF-8")

    def assert_links_open(self, content):
        targets = MARKDOWN_LINK.findall(content)
        self.assertTrue(targets, "Thiếu liên kết tham chiếu")
        for target in targets:
            path = unquote(target.strip().strip("<>").partition("#")[0])
            resolved = (GUIDE.parent / path).resolve()
            self.assertTrue(resolved.is_relative_to(ROOT), f"Liên kết ngoài repo: {target}")
            try:
                with resolved.open("rb") as reference:
                    reference.read(1)
            except OSError:
                self.fail(f"Không mở được liên kết: {target}")

    def assert_document_numbers_registered(self, content):
        sources = json.loads(RULES.read_text(encoding="utf-8"))["sources"]
        registered = {
            number
            for source in sources
            for number in DOCUMENT_NUMBER.findall(source["number"] or "")
        }
        mentioned = set(DOCUMENT_NUMBER.findall(content))
        self.assertTrue(mentioned, "Thiếu số hiệu văn bản tham chiếu")
        unknown = sorted(mentioned - registered)
        self.assertFalse(unknown, f"Số hiệu chưa đăng ký: {', '.join(unknown)}")

    def test_guide_within_byte_limit(self):
        self.assert_byte_limit(self.read_guide())

    def test_byte_limit_rejects_oversize_utf8(self):
        self.assert_byte_limit("ệ" * 2_000)
        with self.assertRaisesRegex(AssertionError, "Vượt 6.000 byte"):
            self.assert_byte_limit("ệ" * 2_000 + "a")

    def test_guide_links_open(self):
        self.assert_links_open(self.read_guide())

    def test_links_reject_missing_file(self):
        with self.assertRaisesRegex(AssertionError, "Không mở được liên kết"):
            self.assert_links_open("[Bảng luật](../rules/vi-text-rules-khong-ton-tai.json)")

    def test_guide_document_numbers_registered(self):
        self.assert_document_numbers_registered(self.read_guide())

    def test_document_numbers_reject_unknown_number(self):
        for number in ("999/2020/NĐ-CP", "999/QĐ-BGDĐT", "999-QĐ/TW"):
            with self.subTest(number=number):
                with self.assertRaisesRegex(AssertionError, re.escape(number)):
                    self.assert_document_numbers_registered(f"30/2020/NĐ-CP và {number}")


if __name__ == "__main__":
    unittest.main()
