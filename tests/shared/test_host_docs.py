"""Tài liệu theo host: bốn mục host trong GUIDE có thật, và mọi lệnh chúng dạy đều có thật trong repo.

Hỏng kiểu này thì hỏng im lặng: một trang host dạy `studio.py <lệnh>` đã bị bỏ, `--host <tên>` không
có trong `studio.py`, hay `/agent-writing-studio:<lệnh>` đã đổi tên — người đọc chỉ thấy lỗi khi gõ.
Test đọc mã (`studio.py` qua parser của chính nó, `commands/` trên đĩa) rồi đối chiếu với chữ.
"""

import importlib.util
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HOSTS = ("claude", "codex", "antigravity", "claude-desktop")
# Từ 0.5.0 hướng dẫn theo host là các mục `### <host>` trong cả hai GUIDE (trước đó: `hosts/<host>/README.md`).
GUIDES = ("GUIDE.md", "GUIDE.vi.md")
HOST_HEADINGS = {"claude": "### Claude Code", "codex": "### Codex", "antigravity": "### Antigravity",
                 "claude-desktop": "### Claude Desktop"}
# Tài liệu dạy lệnh cho người dùng hoặc agent. AGENTS.md có trong đây: nó là nguồn hướng dẫn chuẩn.
TEACHING_DOCS = ["AGENTS.md", "INSTALL.md", "START-HERE.md", "README.md", "README.vi.md",
                 *GUIDES, "docs/troubleshooting.md"]
PLUGIN_REF = "agent-writing-studio@agent-writing-studio"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def studio():
    spec = importlib.util.spec_from_file_location("studio_for_host_docs", ROOT / "studio.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def subcommands(module):
    parser = module.build_parser()
    action = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction")
    return set(action.choices)


def host_section(text, heading):
    start = text.index(heading)
    rest = text[start + len(heading):]
    end = re.search(r"(?m)^#{2,3} ", rest)
    return rest[: end.start()] if end else rest


class HostPageTests(unittest.TestCase):
    def test_every_guide_names_doctor(self):
        for rel in GUIDES:
            with self.subTest(page=rel):
                self.assertIn("studio.py doctor", read(rel), f"{rel} không chỉ tới `studio.py doctor`")

    def test_every_host_has_a_section_in_both_guides(self):
        for rel in GUIDES:
            text = read(rel)
            for host, heading in HOST_HEADINGS.items():
                with self.subTest(page=rel, host=host):
                    self.assertIn(f"\n{heading}", text)
                    self.assertTrue(host_section(text, heading).strip(), "mục host rỗng")

    def test_host_list_matches_studio(self):
        self.assertEqual(set(studio().HOSTS), set(HOSTS))

    def test_host_pages_do_not_teach_copying_skills(self):
        for rel in GUIDES:
            text = read(rel)
            for banned in ("cp -r", "Copy-Item", "~/.claude/skills", "~/.codex/skills"):
                with self.subTest(page=rel, banned=banned):
                    self.assertNotIn(banned, text)


class CommandsAreRealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = studio()
        cls.subs = subcommands(cls.module)
        cls.commands = {p.stem for p in (ROOT / "commands").glob("*.md") if p.name != "README.md"}

    def test_parser_knows_the_documented_lifecycle(self):
        self.assertEqual(self.subs, {"doctor", "install", "update", "uninstall", "migrate"})

    def test_every_studio_subcommand_taught_exists(self):
        for rel in TEACHING_DOCS:
            named = set(re.findall(r"studio\.py ([a-z][a-z-]+)", read(rel)))
            with self.subTest(doc=rel):
                self.assertEqual(named - self.subs, set(), f"{rel} dạy lệnh studio.py không có")

    def test_every_host_flag_value_is_a_real_host(self):
        for rel in TEACHING_DOCS:
            values = set(re.findall(r"--host ([a-z][a-z-]*)", read(rel)))
            with self.subTest(doc=rel):
                self.assertEqual(values - set(HOSTS), set(), f"{rel} dùng --host không có")

    def test_every_slash_command_taught_exists(self):
        # Bảng lỗi ở troubleshooting nhắc CỐ Ý một tên lệnh đã bỏ (triệu chứng của plugin cũ).
        for rel in [d for d in TEACHING_DOCS if d != "docs/troubleshooting.md"]:
            named = set(re.findall(r"/agent-writing-studio:([a-z0-9][a-z0-9-]*)", read(rel)))
            with self.subTest(doc=rel):
                self.assertEqual(named - self.commands, set(), f"{rel} dạy lệnh / không có trong commands/")

    def test_plugin_install_lines_use_the_real_plugin_ref(self):
        for rel in [*GUIDES, "INSTALL.md", "README.md", "README.vi.md"]:
            for ref in re.findall(r"claude plugin (?:install|update|uninstall) (\S+)", read(rel)):
                with self.subTest(doc=rel, ref=ref):
                    self.assertEqual(ref.strip("`.,;"), PLUGIN_REF)

    def test_detector_catches_an_invented_subcommand(self):
        """Đột biến: một lệnh bịa phải bị bắt."""
        named = set(re.findall(r"studio\.py ([a-z][a-z-]+)", "chạy `python studio.py repair`"))
        self.assertEqual(named - self.subs, {"repair"})


if __name__ == "__main__":
    unittest.main()
