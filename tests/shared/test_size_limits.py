"""Trần độ dài của skill và lệnh — thứ agent phải đọc mỗi lần gọi.

Ba trần, áp ở mỗi commit:

1. `SKILL.md` ≤ 5.000 byte sau khi đổi CRLF thành LF (để Windows và Linux đo ra cùng một số);
2. `SKILL.md` ≤ 550 từ theo `len(text.split())`;
3. `description` ≤ 350 ký tự, ở cả `SKILL.md` lẫn file lệnh.

Kiến thức dài nằm ở `references/`. Vượt trần thì chuyển chữ xuống đó, không nới trần.
"""

import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]

MAX_BYTES = 5000
MAX_WORDS = 550
MAX_DESCRIPTION = 350

SKILL_FILES = sorted(ROOT.glob("skills/**/SKILL.md"))
COMMAND_FILES = sorted(ROOT.glob("commands/*.md"))

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


def text_of(path):
    return path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")


def description(path):
    match = FRONTMATTER.match(text_of(path))
    assert match, f"{path.name}: thiếu frontmatter"
    return yaml.safe_load(match.group(1))["description"]


class SizeLimitTests(unittest.TestCase):
    def test_nine_skills_and_seven_commands_are_measured(self):
        """Quét rỗng thì ba trần dưới đây luôn xanh."""
        self.assertEqual(len(SKILL_FILES), 9)
        self.assertEqual(len(COMMAND_FILES), 7)

    def test_skill_byte_limit(self):
        for path in SKILL_FILES:
            with self.subTest(skill=path.parent.name):
                self.assertLessEqual(len(text_of(path).encode("utf-8")), MAX_BYTES)

    def test_skill_word_limit(self):
        for path in SKILL_FILES:
            with self.subTest(skill=path.parent.name):
                self.assertLessEqual(len(text_of(path).split()), MAX_WORDS)

    def test_description_limit(self):
        for path in SKILL_FILES + COMMAND_FILES:
            with self.subTest(file=path.relative_to(ROOT).as_posix()):
                self.assertLessEqual(len(description(path)), MAX_DESCRIPTION)

    def test_contributing_lists_the_current_size_limits(self):
        guide = text_of(ROOT / ".github/CONTRIBUTING.md")
        for limit, unit in ((MAX_WORDS, "từ"), (MAX_BYTES, "byte"), (MAX_DESCRIPTION, "ký tự")):
            with self.subTest(unit=unit):
                value = f"{limit:,}".replace(",", ".")
                self.assertIn(f"{value} {unit}", guide)


if __name__ == "__main__":
    unittest.main()
