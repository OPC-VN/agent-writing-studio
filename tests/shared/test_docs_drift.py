"""Cổng chống trôi tài liệu: chữ nói đúng thứ mã và manifest đang làm.

Tài liệu là thứ người ngoài đọc TRƯỚC lệnh đầu tiên. Mã đổi mà chữ không đổi thì người đọc không thấy
lỗi — họ chỉ thấy một phiên bản cũ, một lệnh thiếu, hay một con số test đã sai từ ba bản trước.

Khoá bốn thứ:
1. **Phiên bản:** mục đầu của CHANGELOG = phiên bản trong manifest; ngày mục đó = `date-released` của
   CITATION. Không tài liệu nào (mọi `.md`/`.html` public, trừ CHANGELOG) ghi cứng số test.
2. **Lệnh:** mọi lệnh con của `studio.py` được kể trong cả hai README và cả hai GUIDE; GUIDE kể đủ sáu lệnh
   của chuỗi viết.
3. **Cặp ngôn ngữ:** README và GUIDE mỗi bản trỏ sang bản ngôn ngữ kia.
4. **Tên workspace:** trang chỉ đường (lệnh, host, GUIDE, web) nói `workspaces/`, không còn
   `.work/`. Tên cũ chỉ được nhắc ở chỗ giải thích việc dời (README, AGENTS,
   troubleshooting) — và ở đó phải kèm lệnh `studio.py migrate`.

Liên kết tương đối trong mọi file `.md` đã có `tests/forensics/test_markdown_links.py` canh.
"""

import importlib.util
import json
import re
import shlex
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
READMES = ("README.md", "README.vi.md")
GUIDES = ("GUIDE.md", "GUIDE.vi.md")
CHAIN = ("01-context", "02-draft", "03-critique", "04-humanize", "05-audit", "deliver-docx")
NO_LEGACY_WORKSPACE = [*GUIDES, "docs/index.html", "docs/install/index.html",
                       *[str(p.relative_to(ROOT).as_posix()) for p in sorted((ROOT / "commands").glob("*.md"))]]
PUBLIC_DOCS = [*READMES, *GUIDES, "docs/index.html", "docs/install/index.html",
               "docs/troubleshooting.md", "tests/README.md"]
# Thư mục KHÔNG thuộc cây public (dữ liệu người dùng, nhật ký nội bộ) — gitignored, có thể có trên máy.
NOT_PUBLIC = {"workspaces", ".work", ".venv", ".git", "fixtures", "node_modules", ".pytest_cache"}
NOT_PUBLIC_PREFIX = ("docs/plans/", "docs/results/", "shared/writers/")
# CHANGELOG là lịch sử: nó được phép kể "bản X thêm N test".
COUNT_EXEMPT = {"CHANGELOG.md"}
COUNT_RX = re.compile(r"\b\d{2,}\s+(?:passed|test)\b")


def every_doc():
    """Mọi `.md`/`.html` của cây public — không chỉ trang chỉ đường: số test cứng từng nằm ở
    `docs/ARCHITECTURE.md` (ghi 375 khi bộ test đã gần 480) mà danh sách PUBLIC_DOCS không phủ."""
    for path in sorted([*ROOT.rglob("*.md"), *ROOT.rglob("*.html")]):
        rel = path.relative_to(ROOT).as_posix()
        if NOT_PUBLIC & set(rel.split("/")[:-1]) or rel.startswith(NOT_PUBLIC_PREFIX):
            continue
        yield rel


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def manifest_version():
    return json.loads(read(".claude-plugin/plugin.json"))["version"]


def studio_subcommands():
    spec = importlib.util.spec_from_file_location("studio_for_drift", ROOT / "studio.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    action = next(a for a in module.build_parser()._actions
                  if a.__class__.__name__ == "_SubParsersAction")
    return sorted(action.choices)


def changelog_head():
    match = re.search(r"(?m)^## \[(\d+\.\d+\.\d+)\] — (\d{4}-\d{2}-\d{2})", read("CHANGELOG.md"))
    return match.groups() if match else (None, None)


class VersionDriftTests(unittest.TestCase):
    def test_changelog_head_matches_the_manifest(self):
        self.assertEqual(changelog_head()[0], manifest_version(),
                         "phát hành bản mới thì mục đầu CHANGELOG phải là bản đó")

    def test_changelog_date_matches_citation(self):
        released = re.search(r'(?m)^date-released:\s*"?([\d-]+)"?', read("CITATION.cff")).group(1)
        self.assertEqual(changelog_head()[1], released)

    def test_no_document_hardcodes_a_test_count(self):
        docs = [rel for rel in every_doc() if rel not in COUNT_EXEMPT]
        self.assertTrue(set(PUBLIC_DOCS) <= set(docs), "cổng phải phủ ít nhất các trang chỉ đường")
        self.assertIn("docs/ARCHITECTURE.md", docs)
        for rel in docs:
            text = re.sub(r"<[^>]+>", " ", read(rel))
            with self.subTest(doc=rel):
                self.assertEqual(COUNT_RX.findall(text), [],
                                 "số test đổi theo từng commit — đừng ghi cứng")


class CommandDriftTests(unittest.TestCase):
    def test_every_studio_subcommand_is_documented(self):
        for rel in (*READMES, *GUIDES):
            text = read(rel)
            for sub in studio_subcommands():
                with self.subTest(doc=rel, command=sub):
                    self.assertIn(sub, text)

    def test_guides_walk_the_whole_chain(self):
        for rel in GUIDES:
            text = read(rel)
            for command in CHAIN:
                with self.subTest(doc=rel, command=command):
                    self.assertIn(f"`{command}`", text)
                    self.assertTrue((ROOT / "commands" / f"{command}.md").is_file())


class FramedWorkflowDocsTests(unittest.TestCase):
    def test_context_rebuild_question_has_only_one_home_after_the_exception(self):
        followup = "shared/references/review-followup.md"
        question = re.compile(r"hỏi[^.\n]*?bổ sung hay dựng lại từ đầu")
        instructions = ("commands", "skills", "shared/references", "docs")
        locations = set()
        for directory in instructions:
            for path in (ROOT / directory).rglob("*.md"):
                if question.search(" ".join(path.read_text(encoding="utf-8").split())):
                    locations.add(path.relative_to(ROOT).as_posix())
        self.assertEqual(locations, {followup})
        section = " ".join(read(followup).split("## Nhận việc", 1)[1].split("## ", 1)[0].split())
        exception = "Gọi lại khi phiếu còn việc là bổ sung theo phiếu."
        restriction = re.search(
            r"Chỉ ngoài trường hợp này, nếu đã có `context\.json`, mới hỏi người dùng muốn bổ sung hay dựng lại từ đầu\.",
            section,
        )
        self.assertIn(exception, section)
        self.assertIsNotNone(restriction, "Câu hỏi dựng lại chỉ áp dụng ngoài ngoại lệ bổ sung theo phiếu")
        self.assertLess(section.index(exception), restriction.start())
        self.assert_link("commands/01-context.md", followup)
        self.assert_link("skills/01-context-architect/references/05-case-folder.md", followup)

    def test_reader_guides_name_the_exclusion_in_the_sections_that_use_audience(self):
        sections = {
            "skills/01-context-architect/references/02-reader-testing.md": "**Bước 1",
            "skills/02-cowriter/references/01-three-layer-outline.md": "## 3. Cổng duyệt",
            "skills/03-critique/references/01-lenses.md": "## 12. `retention`",
            self.reading: "## Đọc và khóa phiếu",
        }
        for path, heading in sections.items():
            with self.subTest(path=path):
                section = read(path).split(heading, 1)[1].split("\n## ", 1)[0]
                self.assertIn("`unconfirmed_fields`", section)
                self.assertRegex(section, r"giới hạn|`limitations\[\]`")

    def test_shared_sentence_index_example_writes_to_a_separate_child_of_the_case(self):
        guide = "shared/references/sentence-index.md"
        for name in ("03-critique", "04-humanize", "05-audit"):
            self.assert_link(f"commands/{name}.md", guide)
        command, = re.findall(r'^python .*?/extract\.py".*$', read(guide), re.MULTILINE)
        args = shlex.split(command)
        out = args[args.index("--out") + 1]
        self.assertTrue(out.startswith("<ca>/"), command)
        self.assertTrue(out.removeprefix("<ca>/"), command)
        self.assertNotIn("..", Path(out).parts)

    def test_repeat_review_keeps_original_bytes_and_canonical_filenames(self):
        followup = "shared/references/review-followup.md"
        self.assert_link(self.reading, followup, "lưu-phiếu-khi-kiểm-lại")
        self.assert_link("skills/03-critique/references/07-review.md", followup, "lưu-phiếu-khi-kiểm-lại")
        text = " ".join(read(followup).split())
        for term in ("`open_issues`", "`must_fix`", "đã sửa", "cần người dùng trả lời",
                     "thuộc bước khác", "giữ nguyên từng byte", "`review-manifest.json`",
                     "`reviews.critique`", "`reviews.reading`", "`reading.json`", "`critique.json`"):
            with self.subTest(term=term):
                self.assertIn(term, text)
        section = read(followup).split("## Lưu phiếu khi kiểm lại", 1)[1]
        steps = re.findall(r"(?m)^(\d+)\. (.+)$", section)
        actions = (
            "Ghi phiếu mới ở tên riêng",
            "Khóa kết quả ở tên riêng",
            "Chuyển phiếu cũ vào thư mục lưu",
            "Đổi tên phiếu mới thành tên chuẩn",
        )
        self.assertEqual([number for number, _ in steps], ["1", "2", "3", "4"])
        for (number, line), action in zip(steps, actions):
            with self.subTest(step=number):
                self.assertTrue(line.startswith(action), f"Bước {number} phải {action}: {line}")

    def test_missing_administrative_fields_follow_the_interview_stop_rule(self):
        genre = "shared/genres/administrative.md"
        interview = "skills/01-context-architect/references/01-brief-interview.md"
        self.assert_link(genre, interview, "luật-số-một-không-viết-gì-trước-khi-đủ")
        prose = " ".join(read(genre).split("```yaml", 1)[0].split())
        self.assertNotRegex(prose, r"(?i)dừng và hỏi|hỏi lại từng mục thiếu|thiếu chữ viết tắt chính thức thì hỏi")
        gate = read(interview).split("## Luật số một", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Mục chưa hỏi thì hỏi", gate)
        self.assertIn("«chưa có thông tin»", gate)
        self.assertIn("không hỏi lại", gate)
        self.assertIn("vẫn dừng", gate)

    def test_span_comparison_is_gated_before_the_command_example(self):
        for path, heading in (
            ("skills/03-critique/references/03-blind-referee.md", "### Bước 3"),
            ("commands/05-audit.md", "## Chọn chế độ"),
            ("skills/05-forensics/references/03-false-positive-guard.md", "| `audit` |"),
        ):
            with self.subTest(path=path):
                before = read(path).split(heading, 1)[1].split('`python "<gốc_plugin>/shared/scripts/check_spans.py"', 1)[0]
                gate = " ".join(before.split())
                self.assertIn("có đủ `draft.meta.json` và `draft.md`", gate)
                self.assertIn("`limitations[]`", gate)

    def test_outline_hash_uses_the_approved_saved_bytes(self):
        text = " ".join(read("skills/02-cowriter/references/01-three-layer-outline.md").split())
        for term in ("`outline.md`", "`outline_sha256`", "byte gốc", "sau khi đổi trạng thái"):
            with self.subTest(term=term):
                self.assertIn(term, text)

    reading = "skills/05-forensics/references/06-final-reading.md"
    formatting = "shared/references/vi-text-format.md"
    frame_anchor = "soạn-khung-trước-khi-khóa-phiếu-đọc"

    def assert_link(self, source, target, anchor=""):
        for url in re.findall(r"\[[^\]]+\]\(([^)]+)\)", read(source)):
            path, _, fragment = url.partition("#")
            if fragment == anchor and (ROOT / source).parent.joinpath(path).resolve() == ROOT / target:
                self.assertTrue((ROOT / target).is_file())
                if anchor:
                    headings = re.findall(r"(?m)^#+ (.+)$", read(target))
                    self.assertIn(anchor, [re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                                           for heading in headings])
                return
        self.fail(f"{source} thiếu liên kết đến {target}#{anchor}")

    def test_skill_and_three_commands_link_to_current_guidance(self):
        skill = "skills/04-humanizer/SKILL.md"
        spelling = "skills/04-humanizer/references/05-spelling.md"
        commands = [f"commands/{name}.md" for name in ("04-humanize", "05-audit", "deliver-docx")]
        self.assert_link(skill, self.formatting)
        self.assert_link(spelling, self.formatting)
        for command in commands:
            with self.subTest(command=command):
                self.assert_link(command, self.formatting)
                self.assert_link(command, self.reading, self.frame_anchor)
                self.assertNotIn("`source: inferred`", read(command))
        for path in (skill, spelling, *commands, self.reading, *GUIDES, *READMES):
            with self.subTest(path=path):
                self.assertNotIn("text_format" + ".py", read(path))

    def test_frame_preparation_precedes_reading_lock(self):
        text = read(self.reading)
        before = text.split("Khóa phiếu `reading.json`", 1)[0]
        for term in ("`administrative`", "`context.json`", "`layout-data.json`", "`source: inferred`",
                     "không khai `source`", "hỏi", "không tự điền", "bản xem trước"):
            with self.subTest(term=term):
                self.assertIn(term, before)
        self.assert_link(self.reading, "shared/genres/administrative.md", "câu-hỏi--ô-khung")
        self.assert_link(self.reading, "shared/schemas/layout-data.schema.json")
        for term in ("`layout_data_sha256`", "`review-manifest.json`", "byte gốc", "Không ghi đè phiếu đã khóa"):
            with self.subTest(term=term):
                self.assertIn(term, text)

    def test_delivery_reuses_locked_frame_and_returns_to_reading_on_mismatch(self):
        text = " ".join(read("commands/deliver-docx.md").split())
        for term in ("`--layout nd30 --layout-data", "tệp khung đã khóa", "không soạn hay sửa",
                     "Thiếu tệp hoặc lệch mã", "`author-only` không giao kèm khung"):
            with self.subTest(term=term):
                self.assertIn(term, text)
        self.assertNotIn("Bản giao có khung đang chờ nối phép kiểm", text)

    def test_final_reader_receives_the_frame_file(self):
        self.assertIn("Đưa cả bản cuối và tệp khung cho người đọc.", read(self.reading))

    def test_frame_changes_require_a_new_reading_and_version(self):
        text = " ".join(read(self.reading).split())
        self.assertIn("Đổi khung sau khi khóa thì đọc duyệt lại và lập hồ sơ phiên bản mới.", text)

    def test_forensic_audit_recommends_a_session_separate_from_writing(self):
        self.assertIn("Nên giám định ở phiên khác phiên viết bài.", read("commands/05-audit.md"))

    def test_frame_preview_explains_which_duplicate_lines_stop_export(self):
        text = " ".join(read(self.reading).split())
        self.assertIn("Nếu lệnh xác định dòng trùng với khung, lệnh dừng và chỉ số dòng.", text)

    def test_frame_preview_explains_when_a_duplicate_line_only_warns(self):
        text = " ".join(read(self.reading).split())
        for clause in (
            "chỉ nhắc và vẫn xuất khi nhận ra dòng đó thuộc cùng một câu",
            "dòng sau bắt đầu bằng chữ thường hoặc nếu dòng trước chưa kết thúc bằng `.`, `!`, `?` hay `…`",
            "`Giám đốc` trên một dòng và `chịu trách nhiệm tổ chức buổi sinh hoạt.` ở dòng kế tiếp",
            "Lệnh chỉ nhắc vì dòng sau bắt đầu bằng chữ thường.",
            "Người đọc phải xem lại dòng được nhắc.",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)

    def test_frame_preview_explains_uppercase_continuation_and_how_to_fix_it(self):
        text = " ".join(read(self.reading).split())
        self.assertIn("Nếu dòng sau là `Trung tâm Đồi Sim chịu trách nhiệm tổ chức buổi sinh hoạt.`, "
                      "lệnh dừng dù hai dòng cùng câu vì dòng sau bắt đầu bằng tên riêng viết hoa.", text)
        self.assertIn("Để xuất, viết liền thành `Giám đốc Trung tâm Đồi Sim chịu trách nhiệm tổ chức buổi sinh hoạt.`", text)

    def test_frame_preview_uses_a_different_name_from_delivery(self):
        self.assertIn("Đặt tên bản xem trước khác tên bản giao vì lệnh giao không ghi đè.", read(self.reading))

    def test_frame_preview_example_passes_input_frame_and_destination(self):
        example = re.search(
            r'(?m)^python "<gốc_plugin>/shared/scripts/export_docx\.py" .+$', read(self.reading)
        )
        self.assertIsNotNone(example, "Thiếu lệnh mẫu xuất xem trước có khung")
        _, script, source, *options = shlex.split(example[0])
        self.assertTrue((ROOT / script.removeprefix("<gốc_plugin>/")).is_file())
        self.assertTrue(source.endswith(".md>"))
        flags = dict(zip(options[::2], options[1::2], strict=True))
        self.assertEqual(flags.get("--layout"), "nd30")
        self.assertTrue(flags.get("--layout-data", "").endswith(".json>"))
        self.assertTrue(flags.get("--out", "").endswith(".docx>"))
        self.assertNotIn("--review", flags)

    def test_frame_document_numbers_below_ten_need_a_leading_zero(self):
        self.assertIn('Số dưới 10 có số 0 đứng trước, như `"05"`.', read(self.reading))


class LanguagePairTests(unittest.TestCase):
    def test_guides_state_retained_bom_and_exclude_author_only_frames(self):
        self.assertIn("giữ BOM nếu có", read("GUIDE.vi.md"))
        self.assertIn("`author-only` không giao kèm khung", read("GUIDE.vi.md"))
        self.assertIn("preserving any BOM", read("GUIDE.md"))
        self.assertIn("`author-only` delivery cannot include a frame", read("GUIDE.md"))

    def test_guides_state_both_preview_provenance_exceptions(self):
        for guide, sentence in (
            ("GUIDE.vi.md", "Lệnh xem trước từ chối hồ sơ có trường `layout`."),
            ("GUIDE.vi.md", "Bản xem trước có khung cũng từ chối hồ sơ có trường `document`."),
            ("GUIDE.md", "Preview export rejects provenance with a `layout` field."),
            ("GUIDE.md", "A framed preview also rejects provenance with a `document` field."),
        ):
            with self.subTest(guide=guide, sentence=sentence):
                self.assertIn(sentence, read(guide))

    def test_vietnamese_guide_example_uses_standalone_export_directory(self):
        text = read("GUIDE.vi.md")
        self.assertRegex(text, r"(?m)^python shared/scripts/export_docx\.py [^\n]+ --out workspaces/out/bai\.docx ")

    def test_pairs_link_to_each_other(self):
        for first, second in (READMES, GUIDES):
            with self.subTest(pair=first):
                self.assertIn(f"]({second})", read(first))
                self.assertIn(f"]({first})", read(second))


class WorkspaceNameDriftTests(unittest.TestCase):
    def test_route_pages_use_the_new_workspace_name(self):
        for rel in NO_LEGACY_WORKSPACE:
            with self.subTest(doc=rel):
                self.assertNotIn(".work/", read(rel), f"{rel} còn chỉ tới workspace tên cũ")

    def test_migration_is_explained_where_the_old_name_appears(self):
        for rel in (*READMES, "AGENTS.md", "docs/troubleshooting.md"):
            text = read(rel)
            with self.subTest(doc=rel):
                self.assertIn("workspaces/", text)
                if ".work/" in text:
                    self.assertIn("studio.py migrate", text)

    def test_troubleshooting_covers_both_legacy_workspace_names(self):
        sections = read("docs/troubleshooting.md").split("\n## ")[1:4]
        self.assertEqual(len(sections), 3)
        for section in sections:
            with self.subTest(section=section.splitlines()[0]):
                self.assertIn("`workspace/`", section)
                self.assertIn("`.work/`", section)

    def test_detector_catches_a_stale_count(self):
        """Đột biến: con số test ghi cứng phải bị bắt."""
        self.assertTrue(COUNT_RX.findall("bản này: 438 passed"))
        # Đúng dòng cây thư mục đã trôi ở docs/ARCHITECTURE.md trước 0.4.1.
        self.assertTrue(COUNT_RX.findall("├─ tests/   # ✅ 375 test: forensics/ · genres/"))


class ContributorDocsTests(unittest.TestCase):
    def test_fixture_readme_lists_gitignore_exceptions(self):
        exceptions = re.findall(r"(?m)^!tests/fixtures/(\S+)$", read(".gitignore"))
        self.assertTrue(exceptions)
        guide = read("tests/fixtures/README.md")
        for name in exceptions:
            with self.subTest(exception=name):
                self.assertIn(f"`{name}`", guide)

    def test_contributing_lists_actual_issue_template_names(self):
        guide = read(".github/CONTRIBUTING.md")
        templates = sorted((ROOT / ".github/ISSUE_TEMPLATE").glob("*.md"))
        self.assertTrue(templates)
        for path in templates:
            with self.subTest(template=path.name):
                _, header, _ = path.read_text(encoding="utf-8").split("---", 2)
                self.assertIn(f"**{yaml.safe_load(header)['name']}**", guide)


if __name__ == "__main__":
    unittest.main()
