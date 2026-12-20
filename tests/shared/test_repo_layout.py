"""Khoá bố cục gốc repo và các đường dẫn mà người ngoài đã cầm trong tay.

Ba thứ:
1. **Tập mục ở gốc** (theo `git ls-files`): thêm hay bỏ một mục gốc phải là quyết định có chủ đích —
   sửa tập `EXPECTED_ROOT` cùng commit. Hồi quy nó bắt: file lạc ra gốc, thư mục bị dời mà quên cập nhật
   chuẩn (repo-standard v4 đếm mục gốc lạ thành Ghi chú).
2. **Link GitHub tuyệt đối tới chính repo** (`github.com/OPC-VN/agent-writing-studio/blob|tree/main/<đường>`)
   trong mọi `.md`/`.html` public phải trỏ tới đường còn có trong cây. Hồi quy nó bắt: dời/bỏ một file
   (vd `hosts/`, `INSTALL.md`) làm gãy link trên trang web và trong prompt cài đã phát tán — thứ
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
    "AGENTS.md", "CHANGELOG.md", "CITATION.cff", "ECOSYSTEM.md", "GUIDE.md", "GUIDE.vi.md",
    "LICENSE", "NOTICE", "README.md", "README.vi.md",
    "commands", "docs", "provenance.json",
    "requirements-dev.txt", "scripts", "shared", "skills", "studio.py", "tests", "workspace.station.json",
}

SELF_LINK = re.compile(r"https://github\.com/OPC-VN/agent-writing-studio/(?:blob|tree)/main/([^\s\"')#?]+)")
HTML_REF = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""")
NOT_PUBLIC = {"workspaces", ".work", ".venv", "venv", ".git", "node_modules", ".pytest_cache", ".tmp"}
NOT_PUBLIC_PREFIX = ("docs/plans/", "docs/results/", "shared/writers/", ".claude/worktrees/")


def tracked_files(*, include_new=False):
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        return None
    args = ["git", "-C", str(ROOT), "ls-files", "-z"]
    if include_new:
        args.extend(("--cached", "--others", "--exclude-standard"))
    out = subprocess.run(args, capture_output=True, check=False)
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
        files = tracked_files(include_new=True)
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


class PagesCopyTests(unittest.TestCase):
    """DN7 bước hai (sau TK11): nguồn Pages là `/docs`, trang web chỉ còn ở `docs/`.

    Hồi quy nó bắt: ai đó dựng lại bản sao ở gốc — hai bản trôi lệch, người sửa nhầm bản không ai thấy.
    """

    def test_trang_web_chi_o_docs(self):
        for rel in ("docs/index.html", "docs/install/index.html"):
            with self.subTest(file=rel):
                self.assertTrue((ROOT / rel).is_file())
        for rel in ("index.html", "install"):
            with self.subTest(file=rel):
                self.assertFalse((ROOT / rel).exists(), f"{rel} ở gốc đã gỡ — trang web chỉ sống ở docs/")

    def test_docs_tat_jekyll(self):
        self.assertTrue((ROOT / "docs" / ".nojekyll").is_file(), "Pages chạy Jekyll sẽ bỏ file bắt đầu bằng _")


class ReadmeHeadTests(unittest.TestCase):
    """US4: người lần đầu mở README thấy ngay dùng làm gì, cho ai, ví dụ và nút Cài · Dùng · Trang web."""

    NEEDLES = {
        "README.md": ("What it gives you", "Who it is for", "Three things you can ask", "GUIDE.md#install",
                      "GUIDE.md#first-exercise-ten-minutes", "https://opc-vn.github.io/agent-writing-studio/"),
        "README.vi.md": ("Dùng để làm gì", "Cho ai", "Ba ví dụ", "GUIDE.vi.md#cài-đặt",
                         "GUIDE.vi.md#bài-đầu-tiên-mười-phút", "https://opc-vn.github.io/agent-writing-studio/"),
    }

    def test_ba_muc_va_nut_nam_trong_30_dong_dau(self):
        for rel, needles in self.NEEDLES.items():
            head = "\n".join((ROOT / rel).read_text(encoding="utf-8").splitlines()[:30])
            for needle in needles:
                with self.subTest(file=rel, needle=needle):
                    self.assertIn(needle, head)

    def test_ba_vi_du_danh_so(self):
        for rel in self.NEEDLES:
            head = (ROOT / rel).read_text(encoding="utf-8").splitlines()[:30]
            with self.subTest(file=rel):
                self.assertEqual(sum(1 for line in head if line[:3] in ("1. ", "2. ", "3. ")), 3)

    def test_license_dung_khuon_mit(self):
        """GitHub nhận `MIT` chỉ khi LICENSE không chen chữ lạ (dòng `Project:` cũ làm nó ra `Other`)."""
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("MIT License\n\nCopyright (c) "))
        self.assertNotIn("Project:", text)
        self.assertTrue(text.rstrip().endswith("DEALINGS IN THE\nSOFTWARE."))
        self.assertIn("github.com/OPC-VN/agent-writing-studio", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_anh_mang_xa_hoi_dung_kich_thuoc(self):
        png = (ROOT / "docs" / "media" / "social-preview.png").read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
        self.assertEqual((width, height), (1280, 640))
        self.assertLess(len(png), 1_000_000)


class CommunityProfileTests(unittest.TestCase):
    """DN4: hồ sơ cộng đồng GitHub. `CONTRIBUTING.md` ở `.github/` — GitHub nhận ở đó, gốc giữ đúng chuẩn."""

    def test_huong_dan_dong_gop_va_hai_mau_issue(self):
        self.assertTrue((ROOT / ".github" / "CONTRIBUTING.md").is_file())
        self.assertFalse((ROOT / "CONTRIBUTING.md").exists(), "gốc repo theo chuẩn không có CONTRIBUTING.md")
        for name in ("bug_report.md", "feature_request.md"):
            with self.subTest(template=name):
                text = (ROOT / ".github" / "ISSUE_TEMPLATE" / name).read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\nname: "))
                self.assertIn("người thật", text)


if __name__ == "__main__":
    unittest.main()
