"""Một luật giám định: skill, lệnh, tài liệu kèm và tài liệu công khai phải nói như nhau."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def flat(relative):
    return " ".join((ROOT / relative).read_text(encoding="utf-8").split())


def published_texts():
    """Mọi tài liệu người hay agent đọc; CHANGELOG không tính vì chỉ được chép thêm."""
    paths = [path for pattern in ("skills/**/*.md", "commands/*.md", "docs/**/*.md", "docs/**/*.html")
             for path in ROOT.glob(pattern)]
    paths += [ROOT / name for name in ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md")]
    return {path.relative_to(ROOT).as_posix(): flat(path.relative_to(ROOT)) for path in paths}


class ModeRuleTests(unittest.TestCase):
    def test_no_text_calls_an_undeclared_sentence_machine_written_or_blind_the_default(self):
        banned = ("câu máy chưa khai", "câu máy viết mà chưa khai", "câu nào máy viết mà chưa khai",
                  "`blind`** (mặc định)", "`blind` (mặc định)", "mặc định `audit`", "mặc định <code>audit</code>")
        for relative, text in published_texts().items():
            for phrase in banned:
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_router_and_command_state_the_two_file_condition(self):
        self.assertIn("## Hai chế độ: có cả `draft.meta.json` và `sentences.json` thì `audit`, còn lại `blind`",
                      flat("skills/05-forensics/SKILL.md"))
        command = flat("commands/05-audit.md")
        self.assertIn("audit mode when both draft.meta.json and sentences.json exist, otherwise blind", command)
        self.assertIn("`audit` khi có cả `draft.meta.json` và `sentences.json`, còn lại `blind`; `--blind` ép chạy mù",
                      command)
        self.assertNotIn("chỉ để hiệu chuẩn", command)
        self.assertNotIn("only for calibration", command)

    def test_forced_blind_is_stated_where_the_mode_is_chosen(self):
        for relative in ("skills/05-forensics/SKILL.md", "commands/05-audit.md",
                         "skills/05-forensics/references/03-false-positive-guard.md"):
            with self.subTest(file=relative):
                self.assertRegex(flat(relative), r"người dùng gõ `--blind`")

    def test_an_undeclared_sentence_is_read_as_the_authors_own_claim(self):
        needle = ("`doi-chieu.json`). Câu chưa khai nghĩa là bản tự khai coi câu đó do người viết, không phải lỗi "
                  "hay dấu hiệu máy viết. `writing_mode` là `co-writing`, `author-only` hoặc không ghi thì liệt kê "
                  "trung tính. Là `ai-drafting` thì ghi «có thể khai thiếu, cần tác giả xác nhận».")
        for relative in ("commands/05-audit.md", "skills/05-forensics/references/03-false-positive-guard.md"):
            with self.subTest(file=relative):
                self.assertIn(needle, flat(relative))


class RegistrationAndScoreTableTests(unittest.TestCase):
    def test_reading_registers_every_requirement_before_the_first_read(self):
        text = flat("skills/05-forensics/05a-reading/SKILL.md")
        register = text.index("**Tiền đăng ký thể loại trước khi đọc bài.** Chép mọi mục `must_have`")
        self.assertLess(register, text.index("**Đọc trôi toàn bài.**"))
        self.assertIn("không thêm mục sau khi đã đọc", text)


if __name__ == "__main__":
    unittest.main()
