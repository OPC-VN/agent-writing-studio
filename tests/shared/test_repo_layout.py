"""Khoá bố cục gốc repo và các đường dẫn mà người ngoài đã cầm trong tay.

Ba thứ:
1. **Tập mục ở gốc** (theo `git ls-files`): thêm hay bỏ một mục gốc phải là quyết định có chủ đích —
   sửa tập `EXPECTED_ROOT` cùng commit. Hồi quy nó bắt: file lạc ra gốc, thư mục bị dời mà quên cập nhật
   chuẩn (repo-standard v4 đếm mục gốc lạ thành Ghi chú).
2. **Link GitHub tuyệt đối tới chính repo** (`github.com/OPC-VN/agent-writing-studio/blob|tree/main/<đường>`)
   trong mọi `.md`/`.html` public phải trỏ tới đường còn có trong cây. Hồi quy nó bắt: dời/bỏ một file
   (vd `hosts/`, `START-HERE.md`) làm gãy link trên trang web và trong prompt cài đã phát tán — thứ
   `test_markdown_links.py` (chỉ link tương đối trong `.md`) không thấy.
3. **Link tương đối trong `.html`** (`href`, `src`) phải trỏ tới file/thư mục có thật. Hồi quy nó bắt:
   dời trang web (`index.html`, `install/`) sang `docs/` mà quên ảnh, CSS hay trang con.
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]

EXPECTED_ROOT = {
    ".claude", ".claude-plugin", ".codex-plugin", ".gitattributes", ".github", ".gitignore", ".mcp.json",
    "AGENTS.md", "CHANGELOG.md", "CITATION.cff", "ECOSYSTEM.md", "GEMINI.md", "GUIDE.md", "GUIDE.vi.md",
    "INSTALL.md", "LICENSE", "NOTICE", "README.md", "README.vi.md", "START-HERE.md",
    "assets", "commands", "docs", "fixtures", "hosts", "index.html", "install", "provenance.json",
    "requirements-dev.txt", "samples", "shared", "skills", "studio.py", "tests",
}

SELF_LINK = re.compile(r"https://github\.com/OPC-VN/agent-writing-studio/(?:blob|tree)/main/([^\s\"')#?]+)")
HTML_REF = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""")
NOT_PUBLIC = {"workspace", ".work", ".venv", "venv", ".git", "node_modules", ".pytest_cache", ".tmp"}
NOT_PUBLIC_PREFIX = ("docs/plans/", "docs/results/", "shared/writers/", ".claude/worktrees/")


def tracked_files():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        return None
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=False)
    if out.returncode != 0:
        return None
    return [p for p in out.stdout.decode("utf-8").split("\0") if p]


def public_docs(suffixes=(".md", ".html")):
    for path in sorted(p for s in suffixes for p in ROOT.rglob(f"*{s}")):
        rel = path.relative_to(ROOT).as_posix()
        if NOT_PUBLIC & set(rel.split("/")[:-1]) or rel.startswith(NOT_PUBLIC_PREFIX):
            continue
        yield rel, path


class RepoLayoutTests(unittest.TestCase):
    def test_root_entries_are_the_agreed_set(self):
        files = tracked_files()
        if files is None:
            self.skipTest("không có git: bản cài từ marketplace không mang lịch sử")
        root = {f.split("/", 1)[0] for f in files}
        self.assertEqual(sorted(root - EXPECTED_ROOT), [], "mục gốc mới chưa được khai trong EXPECTED_ROOT")
        self.assertEqual(sorted(EXPECTED_ROOT - root), [], "mục gốc đã bỏ nhưng EXPECTED_ROOT còn giữ")

    def test_absolute_self_links_resolve(self):
        broken = []
        for rel, path in public_docs():
            for target in SELF_LINK.findall(path.read_text(encoding="utf-8")):
                if not (ROOT / unquote(target).rstrip("/")).exists():
                    broken.append(f"{rel} -> {target}")
        self.assertEqual(broken, [], "link GitHub tới chính repo bị gãy:\n" + "\n".join(broken))

    def test_relative_html_refs_resolve(self):
        broken = []
        for rel, path in public_docs((".html",)):
            for raw in HTML_REF.findall(path.read_text(encoding="utf-8")):
                target = raw.split("#", 1)[0].split("?", 1)[0]
                if not target or "://" in target or target.startswith(("mailto:", "data:", "javascript:", "//")):
                    continue
                if not (path.parent / unquote(target)).resolve().exists():
                    broken.append(f"{rel} -> {raw}")
        self.assertEqual(broken, [], "link tương đối trong trang web bị gãy:\n" + "\n".join(broken))

    def test_self_link_pattern_catches_a_removed_path(self):
        """Ca âm: mẫu link thật sự bắt được một đường không có trong cây."""
        sample = "xem https://github.com/OPC-VN/agent-writing-studio/blob/main/hosts-removed/README.md nhé"
        targets = SELF_LINK.findall(sample)
        self.assertEqual(targets, ["hosts-removed/README.md"])
        self.assertFalse((ROOT / targets[0]).exists())


if __name__ == "__main__":
    unittest.main()
