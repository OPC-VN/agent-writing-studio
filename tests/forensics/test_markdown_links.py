import re
import unicodedata
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")

# `docs/plans` và `docs/results` là nhật ký làm việc nội bộ: chúng nằm trên máy tác giả,
# KHÔNG đi theo repo. Chúng vẫn nằm trên đĩa nên rglob vẫn thấy — loại ra ở đây để một liên
# kết trong nhật ký cũ không làm đỏ cây public, và để test đo đúng thứ người clone nhận được.
#
# `workspaces/` (tên cũ `.work/`) là workspace mặc định (ca viết của người dùng, Git bỏ qua); `.venv/`, `.git/` và cache
# công cụ và tài liệu tham chiếu sprint trong `.tmp/` cũng nằm ngoài cây public.
EXCLUDED_PREFIXES = ("docs/plans/", "docs/results/", "workspaces/", ".work/", ".venv/", "venv/", ".git/",
                     ".pytest_cache/", ".tmp/", "node_modules/")

# Dữ liệu riêng mà `.gitignore` chặn: ca viết ở tên thư mục cũ, bài mẫu của người viết, bài thật trong
# fixtures, engine tải về, hồ sơ giao việc. README và khuôn của các thư mục đó vẫn được kiểm.
PRIVATE = re.compile(r"(?:workspace|runtime|fixtures|ho-so|shared/writers/[^/]+)/|tests/fixtures/(?!README\.md$)")

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,}).*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", re.M | re.S)
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$", re.M)
HTML_ANCHOR = re.compile(r"<[a-z][^>]*\s(?:id|name)=[\"']([^\"']+)[\"']", re.I)


def heading_slug(title):
    """Neo mà GitHub sinh từ tiêu đề: chữ thường, bỏ dấu câu, dấu cách thành gạch nối."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).lower()
    kept = (char for char in title if char in " -_" or unicodedata.category(char)[0] in "LMN")
    return "".join(kept).replace(" ", "-")


def anchors_of(path):
    content = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() != ".md":
        return set(HTML_ANCHOR.findall(content))
    content = FENCE.sub("", content)
    found, seen = set(HTML_ANCHOR.findall(content)), {}
    for title in HEADING.findall(content):
        slug = heading_slug(title)
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(f"{slug}-{count}" if count else slug)
    return found


def broken_anchors(root):
    """(số liên kết nội bộ có neo, danh sách neo gãy). Chỉ xét liên kết `[chữ](tệp#neo)` ngoài mã."""
    checked, broken = 0, []
    for document in sorted(root.rglob("*.md")):
        name = document.relative_to(root).as_posix()
        if PRIVATE.match(name) or name.startswith(EXCLUDED_PREFIXES):
            continue
        content = re.sub(r"`[^`\n]*`", "`mã`", FENCE.sub("", document.read_text(encoding="utf-8-sig")))
        for raw_target in LINK.findall(content):
            target, _, anchor = unquote(raw_target.strip().strip("<>")).partition("#")
            if not anchor or "://" in target or target.startswith(("mailto:", "skill:")):
                continue
            resolved = (document.parent / target).resolve() if target else document
            if resolved.suffix.lower() not in {".md", ".html"}:
                continue
            checked += 1
            if not resolved.is_file() or anchor not in anchors_of(resolved):
                broken.append(f"{name} -> {raw_target}")
    return checked, broken


class MarkdownLinkTests(unittest.TestCase):
    def test_local_markdown_links_resolve(self):
        broken = []
        for document in ROOT.rglob("*.md"):
            if document.relative_to(ROOT).as_posix().startswith(EXCLUDED_PREFIXES):
                continue
            content = document.read_text(encoding="utf-8")
            for raw_target in LINK.findall(content):
                target = raw_target.strip().strip("<>").split("#", maxsplit=1)[0]
                if not target or "://" in target or target.startswith(("mailto:", "skill:")):
                    continue
                target = unquote(target)
                resolved = (document.parent / target).resolve()
                if not resolved.exists():
                    broken.append(f"{document.relative_to(ROOT)} -> {raw_target}")
        self.assertEqual(broken, [], "Liên kết nội bộ bị gãy:\n" + "\n".join(broken))

    def test_local_markdown_anchors_resolve(self):
        checked, broken = broken_anchors(ROOT)
        self.assertGreater(checked, 0, "Phải quét được liên kết có neo")
        self.assertEqual(broken, [], "Neo nội bộ bị gãy:\n" + "\n".join(broken))

    def test_anchor_scan_reports_only_the_broken_anchor(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "target.md").write_text(
                "## Dời `cũ` sang `mới/`\n\n## Lặp\n\n## Lặp\n\n<a id='tay'></a>\n\n"
                "~~~md\n## Trong mã\n~~~\n",
                encoding="utf-8",
            )
            (root / "README.md").write_text(
                "## Trang chính\n\n[a](#trang-chính) [`b`](target.md#dời-cũ-sang-mới) [c](target.md#lặp-1)\n"
                "[d](target.md#tay) `[mã](target.md#không-có)`\n\n~~~md\n[mã](target.md#không-có)\n~~~\n\n"
                "[sai](target.md#trong-mã)\n",
                encoding="utf-8",
            )
            for private in ("workspace/ca", "shared/writers/an/samples", "tests/fixtures/bai", "ho-so"):
                (root / private).mkdir(parents=True)
                (root / private / "bai.md").write_text("[riêng](#không-có)\n", encoding="utf-8")
            self.assertEqual(broken_anchors(root), (5, ["README.md -> target.md#trong-mã"]))


if __name__ == "__main__":
    unittest.main()
