"""Tài liệu cài đặt: một đường cài có thật, prompt dán ngắn, host nào cũng có hướng dẫn.

Hỏng kiểu này thì hỏng im lặng: README quay lại dạy chép thư mục `skills/` bằng tay (hai bản trôi khỏi
nhau), prompt dán dài tới mức người dùng cắt mất nửa, hay `CLAUDE.md` tự mọc luật riêng lệch
`AGENTS.md`. Test đọc đúng những chỗ đó.
"""

import html
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOSTS = ("claude", "codex", "antigravity", "claude-desktop")
SUBCOMMANDS = ("doctor", "install", "update", "uninstall")
FENCE = re.compile(r"(?ms)^```text\r?\n(.*?)^```")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def section(text, heading):
    start = text.index(heading)
    rest = text[start + len(heading):]
    end = re.search(r"(?m)^#{2,3} ", rest)
    return rest[: end.start()] if end else rest


# README tiếng Anh (README.md) và tiếng Việt (README.vi.md) — mỗi bản có mục cài của riêng nó.
README_INSTALL = (("README.md", "## 2. Install", "default workspace"),
                  ("README.vi.md", "### Cài", "workspace mặc định"))


class ReadmeInstallTests(unittest.TestCase):
    def test_install_section_does_not_copy_skills_by_hand(self):
        for rel, heading, _ in README_INSTALL:
            install = section(read(rel), heading)
            for banned in ("cp -r", "Copy-Item", "~/.claude/skills", "~/.codex/skills"):
                with self.subTest(file=rel, banned=banned):
                    self.assertNotIn(banned, install)

    def test_skills_readme_does_not_copy_skills_by_hand(self):
        """`skills/README.md` từng dạy chép sang `~/.claude/skills/` — trái hướng dẫn theo host trong GUIDE."""
        text = read("skills/README.md")
        for banned in ("cp -r", "Copy-Item", "~/.claude/skills", "~/.codex/skills"):
            with self.subTest(banned=banned):
                self.assertNotIn(banned, text)
        self.assertIn("GUIDE.vi.md", text, "trỏ về hướng dẫn cài theo host")

    def test_install_section_names_the_plugin_path_and_the_clone_path(self):
        for rel, heading, _ in README_INSTALL:
            install = section(read(rel), heading)
            with self.subTest(file=rel):
                self.assertIn("claude plugin install agent-writing-studio@agent-writing-studio", install)
                self.assertIn("git clone", install)
                self.assertIn("studio.py", install)
                self.assertIn("python3.12", install, "macOS gọi Python bằng tên có số phiên bản")

    def test_station_is_optional_and_shown_for_both_systems(self):
        for rel, _, default_phrase in README_INSTALL:
            readme = read(rel)
            with self.subTest(file=rel):
                self.assertIn(default_phrase, readme)
                self.assertIn("setx WS_AGENT_WRITING_STUDIO", readme)
                self.assertIn("export WS_AGENT_WRITING_STUDIO", readme)
                self.assertIn("WRITING_STUDIO_DATA", readme, "tên cũ vẫn được nhắc là bí danh còn chạy")

    def test_both_readmes_explain_the_workspace_migration(self):
        for rel, _, _ in README_INSTALL:
            readme = read(rel)
            with self.subTest(file=rel):
                for needle in ("studio.py migrate", "migrate --yes", "migrate --undo --yes", ".work/"):
                    self.assertIn(needle, readme)


# Hướng dẫn cài sống trong GUIDE (0.5.0 gộp INSTALL.md, START-HERE.md, hosts/ vào đây).
# (file, mục cài, mục prompt, bước plugin, mục lỗi) — mỗi bản ngôn ngữ một bộ tiêu đề.
GUIDE_INSTALL = (("GUIDE.vi.md", "## Cài đặt", "## Prompt copy-dán", "### Bước 3a", "## Lỗi hay gặp"),
                 ("GUIDE.md", "## Install", "## Copy-paste prompts", "### Step 3a", "## Common problems"))


class InstallGuideTests(unittest.TestCase):
    def test_prompts_exist_in_two_languages_and_stay_short(self):
        for rel, _, prompts_heading, _, _ in GUIDE_INSTALL:
            blocks = FENCE.findall(section(read(rel), prompts_heading))
            with self.subTest(file=rel):
                self.assertEqual(len(blocks), 2, "cần đúng hai prompt: tiếng Việt và tiếng Anh")
            for block in blocks:
                with self.subTest(file=rel, prompt=block[:30]):
                    lines = [line for line in block.splitlines() if line.strip()]
                    self.assertLessEqual(len(lines), 12)
                    self.assertRegex(block, r"/blob/main/GUIDE(\.vi)?\.md")
                    self.assertIn("studio.py doctor", block)

    def test_every_lifecycle_command_is_documented(self):
        for rel, *_ in GUIDE_INSTALL:
            for command in SUBCOMMANDS:
                with self.subTest(file=rel, command=command):
                    self.assertIn(f"studio.py {command}", read(rel))

    def test_both_operating_systems_are_covered(self):
        for rel, *_ in GUIDE_INSTALL:
            for word in ("Windows", "macOS", "winget", "brew"):
                with self.subTest(file=rel, word=word):
                    self.assertIn(word, read(rel))

    def test_macos_gaps_are_closed(self):
        """Ba chỗ hổng macOS: tên Python có số phiên bản, kiểm biến qua login shell, plugin vẫn cần clone."""
        for rel, _, _, plugin_heading, _ in GUIDE_INSTALL:
            text = read(rel)
            with self.subTest(file=rel):
                self.assertIn("python3.12", text)
                self.assertIn("zsh -lic", text)
                plugin = section(text, plugin_heading)
                self.assertIn("3b", plugin, "đường plugin phải nói cách có studio.py cho bước doctor")
                self.assertIn("doctor", plugin)

    def test_error_table_lives_in_troubleshooting(self):
        for rel, _, _, _, errors_heading in GUIDE_INSTALL:
            text = read(rel)
            with self.subTest(file=rel):
                self.assertIn("docs/troubleshooting.md", section(text, errors_heading))
                self.assertNotIn("| Triệu chứng |", text, "bảng lỗi đã dời sang docs/troubleshooting.md")
        self.assertIn("| Triệu chứng |", read("docs/troubleshooting.md"))

    def test_every_documented_flag_exists_in_studio(self):
        source = read("studio.py")
        for rel, *_ in GUIDE_INSTALL:
            for flag in set(re.findall(r"studio\.py \w+[^\n`]*?(--[a-z-]+)", read(rel))):
                with self.subTest(file=rel, flag=flag):
                    self.assertIn(f'"{flag}"', source)


class LegacyPointerTests(unittest.TestCase):
    """`INSTALL.md`, `START-HERE.md` là con trỏ GIỮ VÔ THỜI HẠN: prompt cài đã phát tán trỏ `blob/main/INSTALL.md`
    và bảo agent làm bài mẫu «trong START-HERE.md». Hồi quy nó bắt: ai đó xoá con trỏ, hoặc con trỏ phình lại
    thành bản hướng dẫn thứ hai trôi khỏi GUIDE."""

    def test_pointers_exist_are_short_and_lead_to_both_guides(self):
        for rel, anchor_vi, anchor_en in (("INSTALL.md", "GUIDE.vi.md#cài-đặt", "GUIDE.md#install"),
                                          ("START-HERE.md", "GUIDE.vi.md#bài-đầu-tiên-mười-phút",
                                           "GUIDE.md#first-exercise-ten-minutes")):
            text = read(rel)
            with self.subTest(file=rel):
                self.assertLessEqual(len([l for l in text.splitlines() if l.strip()]), 6)
                self.assertIn(f"]({anchor_vi})", text)
                self.assertIn(f"]({anchor_en})", text)
                self.assertNotIn("```", text, "con trỏ không chứa lệnh — lệnh chỉ sống ở GUIDE")

    def test_pointer_anchors_exist_in_the_guides(self):
        for rel, heading in (("GUIDE.vi.md", "## Cài đặt"), ("GUIDE.vi.md", "## Bài đầu tiên (mười phút)"),
                             ("GUIDE.md", "## Install"), ("GUIDE.md", "## First exercise (ten minutes)")):
            with self.subTest(file=rel, heading=heading):
                self.assertIn(f"\n{heading}\n", read(rel))


HOST_HEADINGS = {"claude": "### Claude Code", "codex": "### Codex", "antigravity": "### Antigravity",
                 "claude-desktop": "### Claude Desktop"}


class HostAndPointerTests(unittest.TestCase):
    def test_every_host_has_a_section_in_both_guides(self):
        """Trước 0.5.0 mỗi host một `hosts/<host>/README.md`; nay mỗi host một mục trong cả hai GUIDE."""
        self.assertEqual(set(HOST_HEADINGS), set(HOSTS))
        for rel in ("GUIDE.md", "GUIDE.vi.md"):
            lines = read(rel).splitlines()
            for host, heading in HOST_HEADINGS.items():
                with self.subTest(file=rel, host=host):
                    self.assertTrue(any(line.startswith(heading) for line in lines))

    def test_claude_and_gemini_files_only_point_to_agents(self):
        for name in (".claude/CLAUDE.md", "GEMINI.md"):
            with self.subTest(file=name):
                text = read(name)
                self.assertIn("AGENTS.md", text)
                self.assertLess(len(text.split()), 80, f"{name} là con trỏ, không chứa luật riêng")

    def test_claude_md_lives_in_dot_claude_and_imports_agents_md(self):
        # `claude plugin validate --strict` đỏ khi có `CLAUDE.md` ở gốc plugin; `@import` tính đường từ file chứa nó.
        self.assertFalse((ROOT / "CLAUDE.md").exists())
        self.assertIn("@../AGENTS.md", read(".claude/CLAUDE.md").splitlines())

    def test_agents_routes_every_axis_to_its_skill_file(self):
        text = read("AGENTS.md")
        for axis in ("01-context-architect", "02-cowriter", "03-critique", "04-humanizer", "05-forensics"):
            with self.subTest(axis=axis):
                self.assertIn(f"skills/{axis}/SKILL.md", text)


class WebInstallTests(unittest.TestCase):
    """Trang giới thiệu và trang `/install/` nói cùng một đường cài với GUIDE."""

    def test_landing_page_does_not_teach_copying_skills(self):
        page = read("index.html")
        for banned in ("cp -r", "Copy-Item"):
            with self.subTest(banned=banned):
                self.assertNotIn(banned, page)
        self.assertIn('href="install/"', page)

    def test_install_page_carries_the_same_prompts_as_install_md(self):
        page = html.unescape(read("install/index.html"))
        page_text = " ".join(re.sub(r"<[^>]+>", "", page).split())
        for block in FENCE.findall(section(read("GUIDE.vi.md"), "## Prompt copy-dán")):
            with self.subTest(prompt=block[:30]):
                self.assertIn(" ".join(block.split()), page_text)

    def test_install_page_is_static(self):
        page = read("install/index.html")
        self.assertNotIn("<script", page)
        self.assertIn("prefers-color-scheme:dark", page)


# Trang người dùng mở ra rồi gõ lệnh theo. Mac: `python` thường không có, `python3` của hệ thống có thể
# là 3.9 (studio.py cần 3.10+) — trang nào dạy `python studio.py` phải nói tên macOS là `python3.12`.
ENTRY_PAGES = ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md", "INSTALL.md", "START-HERE.md",
               "index.html", "install/index.html", "docs/troubleshooting.md")
BARE_PYTHON3 = re.compile(r"\bpython3\b(?![.\d])")


def plain(rel):
    return " ".join(re.sub(r"<[^>]+>", " ", html.unescape(read(rel))).split())


class MacPythonTests(unittest.TestCase):
    def test_every_page_teaching_studio_py_names_python312_for_macos(self):
        for rel in ENTRY_PAGES:
            text = plain(rel)
            if "python studio.py" not in text:
                continue
            with self.subTest(page=rel):
                self.assertIn("python3.12", text, "trang dạy `python studio.py` mà không nói tên lệnh trên macOS")

    def test_bare_python3_is_only_named_as_too_old(self):
        """`python3` trơn chỉ được nhắc để cảnh báo nó có thể là 3.9 — không bao giờ là lời khuyên gọi nó."""
        for rel in ENTRY_PAGES:
            for line in read(rel).splitlines():
                if BARE_PYTHON3.search(line):
                    with self.subTest(page=rel, line=line.strip()[:60]):
                        self.assertIn("3.9", line)

    def test_detector_catches_the_old_install_page_advice(self):
        """Đột biến: đúng câu `install/index.html` từng ghi trước 0.4.1."""
        line = "python studio.py install --host codex     # hoặc antigravity; macOS có thể là python3"
        self.assertTrue(BARE_PYTHON3.search(line))
        self.assertNotIn("3.9", line)
        self.assertFalse(BARE_PYTHON3.search("macOS: python3.12 studio.py doctor"))


if __name__ == "__main__":
    unittest.main()
