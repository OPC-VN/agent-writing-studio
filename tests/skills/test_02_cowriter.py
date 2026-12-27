"""Hợp đồng của trục 2 (`02-cowriter`).

Trục 2 là trục duy nhất SINH ra văn bản, nên ba ranh giới dưới đây không có gì khác trong repo
phát hiện được nếu chúng vỡ:

1. **Không có `context.json` thì không viết.** Bỏ luật này là bỏ luôn trục 1: skill sẽ tự phỏng
   vấn qua loa rồi viết, và bài ra đời từ một bối cảnh không ai duyệt.
2. **`draft.meta.json` với `machine_written_spans[]` là bắt buộc** (`ARCHITECTURE.md` §2.5).
   Đây là bản tự khai của chính studio, và là ground truth duy nhất để đo trục 5. Mất nó thì
   repo mất tư cách nói về liêm chính.
3. **Chống khuôn áp NGAY KHI SINH.** `references/04-anti-llm-patterns.md` phải trỏ tới
   `anti_llm_defaults[]` của §2 và bảo đọc trước khi viết; bỏ sót thì khuôn lọt xuống tận trục 4, nơi gỡ
   nó đồng nghĩa với viết lại cả đoạn.
"""

import json
import re
import unittest
from copy import deepcopy
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/02-cowriter/SKILL.md"
REFERENCES = ROOT / "skills/02-cowriter/references"
DRAFT_SCHEMA = ROOT / "shared/schemas/draft.schema.json"
GENRES_DIR = ROOT / "shared/genres"
TELLS = ROOT / "shared/rules/vi-ai-tells.json"

REQUIRED_REFERENCES = (
    "01-three-layer-outline.md",
    "02-revise-evaluate-keep-loop.md",
    "03-provenance-self-declaration.md",
    "04-anti-llm-patterns.md",
    "05-source-attribution.md",
)

# Bốn họ tell mô tả CHỖ ĐẶT của một câu chứ không phải cách dùng từ, nên phải chặn lúc sinh.
ALWAYS_ON_TELLS = ("T25", "T27", "T28", "T32")

HEADING = re.compile(r"(?m)^##\s+(\d)\.\s")
YAML_BLOCK = re.compile(r"(?ms)^```yaml\r?\n(.*?)^```")

# draft.meta.json mẫu — hình dạng mà trục 2 phải xuất ra sau mỗi lần viết.
DRAFT_META_SAMPLE = {
    "schema_version": "1.0",
    "created_at": "2026-08-30",
    "context_ref": "workspaces/ca-mau-01/context.json",
    "genre": "essay",
    "structure_id": "luan_de_phan_de",
    "outline_approved": True,
    "outline_depth_reached": 3,
    "machine_written_spans": [
        {
            "sentence_id": "s0004",
            "origin": "machine",
            "note": "Câu chuyển đoạn, viết theo quan hệ đối lập đã khai ở tầng hai outline",
        },
        {
            "sentence_id": "s0011",
            "origin": "machine_edited_by_human",
            "note": "Tác giả đổi hai từ và thêm mốc thời gian",
        },
        {"sentence_id": "s0019", "origin": "human_edited_by_machine"},
    ],
    "model": {"name": "claude-opus", "version": "5"},
    "profile_used": "writer-a",
    "self_checks": [
        {"name": "counters.py", "passed": True, "detail": "NOMINAL 6,8/1000; không cột nào bất thường"},
        {"name": "lens:task_response", "passed": True, "detail": "Bốn đoạn thân đều ánh xạ về luận đề"},
    ],
}


def skill_text():
    return SKILL.read_text(encoding="utf-8")


def reference_text(name):
    return (REFERENCES / name).read_text(encoding="utf-8")


def normalise(text):
    """Bỏ khác biệt xuống dòng: chuỗi dài trong file bị wrap, trong YAML thì không."""
    return " ".join(text.split())


def genre_section_yaml(genre, number):
    text = (GENRES_DIR / f"{genre}.md").read_text(encoding="utf-8")
    heads = list(HEADING.finditer(text))
    for index, head in enumerate(heads):
        if head.group(1) != str(number):
            continue
        end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
        block = YAML_BLOCK.search(text[head.end():end])
        assert block, f"{genre}.md §{number} không có khối yaml"
        return yaml.safe_load(block.group(1))
    raise AssertionError(f"{genre}.md không có mục §{number}")


class SkillStructureTests(unittest.TestCase):
    def test_skill_file_exists_with_frontmatter_contract(self):
        self.assertTrue(SKILL.is_file(), "Thiếu skills/02-cowriter/SKILL.md")
        text = skill_text()
        self.assertRegex(text, r"(?m)^name: 02-cowriter$")
        self.assertRegex(text, r"(?m)^description: Use when ")

    def test_skill_stays_under_the_word_budget(self):
        words = len(skill_text().split())
        self.assertLessEqual(words, 550, f"SKILL.md dài {words} từ, trần là 550")

    def test_all_references_exist_and_are_linked(self):
        text = skill_text()
        for name in REQUIRED_REFERENCES:
            with self.subTest(reference=name):
                path = REFERENCES / name
                self.assertTrue(path.is_file(), f"Thiếu references/{name}")
                self.assertTrue(path.read_text(encoding="utf-8").strip())
                self.assertIn(f"references/{name}", text, f"SKILL.md không trỏ tới {name}")

    def test_skill_has_no_genre_branching(self):
        text = skill_text()
        for forbidden in ("if genre", 'genre == "'):
            self.assertNotIn(forbidden, text, f"SKILL.md chứa nhánh theo thể loại: {forbidden!r}")


class RefusalTests(unittest.TestCase):
    """Không có bối cảnh thì không viết — luật đầu tiên của trục này."""

    def test_skill_refuses_to_write_without_a_context_file(self):
        text = skill_text()
        self.assertIn("context.json", text)
        self.assertIn("từ chối", text)

    def test_skill_names_the_axis_one_skill_to_call_instead(self):
        self.assertIn("01-context-architect", skill_text())

    def test_skill_stops_on_unresolved_context(self):
        self.assertIn("unresolved", skill_text())

    def test_skill_refuses_the_exploratory_paragraph_loophole(self):
        """"Viết thử một đoạn cho dễ hình dung" là cách thông dụng nhất để lách cổng duyệt."""
        text = skill_text()
        self.assertIn("Không viết thử một đoạn", text)


class ReadingContractTests(unittest.TestCase):
    def test_skill_reads_section_two_of_the_genre_profile(self):
        text = skill_text()
        self.assertIn("§2", text)
        for key in ("structures", "default_structure", "anti_llm_defaults", "outline_depth"):
            with self.subTest(key=key):
                self.assertIn(key, text)

    def test_skill_reads_the_writer_profile_including_a_draft_one(self):
        text = skill_text()
        self.assertIn("writer_profile_ref", text)
        self.assertIn("status: draft", text, "Hồ sơ dưới ba bài vẫn dùng được, phải nói rõ dùng thế nào")

    def test_skill_walks_outline_then_waits_then_writes(self):
        text = skill_text()
        order = [text.find("outline"), text.find("chờ duyệt"), text.find("Viết prose")]
        self.assertNotIn(-1, order, "SKILL.md thiếu một trong ba bước outline → duyệt → prose")
        self.assertEqual(order, sorted(order), "Ba bước phải đúng thứ tự trong SKILL.md")

    def test_skill_self_checks_before_handing_over(self):
        text = skill_text()
        self.assertIn("counters.py", text)
        self.assertIn("lăng kính", text)

    def test_skill_writes_both_output_files(self):
        text = skill_text()
        self.assertIn("draft.md", text)
        self.assertIn("draft.meta.json", text)
        self.assertIn("draft.schema.json", text)


class DraftMetaContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(DRAFT_SCHEMA.read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator(cls.schema)

    def test_sample_draft_meta_validates(self):
        self.assertEqual(sorted(self.validator.iter_errors(DRAFT_META_SAMPLE), key=str), [])

    def test_machine_written_spans_is_required_even_when_nothing_is_machine_written(self):
        empty = deepcopy(DRAFT_META_SAMPLE)
        empty["machine_written_spans"] = []
        self.assertEqual(sorted(self.validator.iter_errors(empty), key=str), [])

        missing = deepcopy(DRAFT_META_SAMPLE)
        del missing["machine_written_spans"]
        self.assertTrue(
            list(self.validator.iter_errors(missing)),
            "Bỏ hẳn machine_written_spans phải là file KHÔNG hợp lệ — rỗng khác với vắng mặt",
        )

    def test_approved_outline_must_declare_the_depth_it_reached(self):
        broken = deepcopy(DRAFT_META_SAMPLE)
        del broken["outline_depth_reached"]
        self.assertTrue(list(self.validator.iter_errors(broken)))

    def test_origin_values_are_closed(self):
        broken = deepcopy(DRAFT_META_SAMPLE)
        broken["machine_written_spans"][0]["origin"] = "co-written"
        self.assertTrue(list(self.validator.iter_errors(broken)))

    def test_structure_id_of_the_sample_exists_in_the_genre_profile(self):
        structures = genre_section_yaml(DRAFT_META_SAMPLE["genre"], 2)["structures"]
        self.assertIn(
            DRAFT_META_SAMPLE["structure_id"], [item["id"] for item in structures]
        )


class OutlineReferenceTests(unittest.TestCase):
    def test_outline_depth_comes_from_the_genre_not_from_the_reference(self):
        text = reference_text("01-three-layer-outline.md")
        self.assertIn("outline_depth", text)
        self.assertIn("§2", text)

    def test_reference_names_all_three_layers(self):
        text = reference_text("01-three-layer-outline.md")
        for layer in ("Tầng 1", "Tầng 2", "Tầng 3"):
            with self.subTest(layer=layer):
                self.assertIn(layer, text)
        self.assertIn("bằng chứng", text)

    def test_reference_gates_prose_behind_an_approved_outline(self):
        text = normalise(reference_text("01-three-layer-outline.md"))
        self.assertIn("outline_approved", text)
        self.assertIn("không được nộp", text)

    def test_reference_forbids_filling_an_empty_evidence_slot_with_prose(self):
        text = normalise(reference_text("01-three-layer-outline.md"))
        self.assertIn("Chỗ trống ở tầng ba là chỗ trống thật", text)
        self.assertIn("T05", text, "Nguồn mơ hồ là tell phải gọi tên, không nói chung chung")

    def test_research_outline_carries_its_citations_from_the_start(self):
        text = normalise(reference_text("01-three-layer-outline.md"))
        self.assertIn("nguồn phải gắn ngay tại đây", text)
        self.assertIn("research.md", text)


class ModifyEvaluateKeepTests(unittest.TestCase):
    def test_reference_credits_the_studio_rulebook_not_a_repo(self):
        """De-name: sơ đồ ba bước là kiến thức chung, nguồn ghi ở sổ xưởng."""
        text = normalise(reference_text("02-revise-evaluate-keep-loop.md"))
        self.assertIn("kiến thức chung của ngành", text)
        self.assertIn("bộ luật của studio", text)
        self.assertIn("sổ xưởng", text)
        for banned in ("autonovel", "vendor-notes/"):
            with self.subTest(banned=banned):
                self.assertNotIn(banned, text)

    def test_reference_runs_counters_plus_one_or_two_lenses(self):
        text = normalise(reference_text("02-revise-evaluate-keep-loop.md"))
        self.assertIn("counters.py", text)
        self.assertIn("lăng kính", text)
        self.assertIn("01-lenses.md", text, "Danh mục lăng kính là của trục 3, phải trỏ sang")

    def test_reference_keeps_the_old_version_when_the_new_one_does_not_win(self):
        text = normalise(reference_text("02-revise-evaluate-keep-loop.md"))
        self.assertIn("giữ bản cũ", text.lower())

    def test_reference_states_the_anti_goodhart_rule(self):
        text = normalise(reference_text("02-revise-evaluate-keep-loop.md"))
        self.assertIn("Goodhart", text)
        self.assertIn("Không sửa để con số đẹp lên", text)
        self.assertIn("genre_baseline", text)

    def test_reference_describes_the_three_chapter_self_check_as_active(self):
        """`novel.md` đã có từ Phase 1b: mục 5 phải là luật đang chạy, không phải mô tả."""
        text = normalise(reference_text("02-revise-evaluate-keep-loop.md"))
        self.assertIn("ba chương", text)
        self.assertIn("novel.md", text)
        self.assertIn("luật đang chạy", text)
        self.assertNotIn("Chưa dùng được", text)
        self.assertNotIn("chưa tồn tại", text)
        for lens in ("character_consistency", "plot_consistency", "pacing_curve",
                     "three_chapter_selfcheck"):
            with self.subTest(lens=lens):
                self.assertIn(lens, text)


class SelfDeclarationReferenceTests(unittest.TestCase):
    def test_reference_cites_the_conflict_of_interest_rule(self):
        text = normalise(reference_text("03-provenance-self-declaration.md"))
        self.assertIn("§2.5", text)
        self.assertIn("mất tư cách nói về liêm chính", text)

    def test_reference_explains_why_an_empty_array_is_a_claim(self):
        text = normalise(reference_text("03-provenance-self-declaration.md"))
        self.assertIn("một khẳng định, không phải một chỗ trống", text)

    def test_reference_ties_spans_to_sentence_ids_from_extract(self):
        text = normalise(reference_text("03-provenance-self-declaration.md"))
        self.assertIn("sentence_id", text)
        self.assertIn("sentences.json", text)
        self.assertIn("extract.py", text)

    def test_reference_covers_all_three_origin_values(self):
        text = reference_text("03-provenance-self-declaration.md")
        schema = json.loads(DRAFT_SCHEMA.read_text(encoding="utf-8"))
        origins = schema["properties"]["machine_written_spans"]["items"]["properties"]["origin"]["enum"]
        for origin in origins:
            with self.subTest(origin=origin):
                self.assertIn(origin, text)

    def test_reference_warns_that_edits_shift_sentence_ids(self):
        text = normalise(reference_text("03-provenance-self-declaration.md"))
        self.assertIn("dịch hết", text)
        self.assertIn("chạy lại extract", text)

    def test_reference_keeps_axis_three_and_five_blind(self):
        text = normalise(reference_text("03-provenance-self-declaration.md"))
        self.assertIn("Trục 3 không xem `draft.meta.json` trước khi chấm xong", text)
        self.assertIn("Trục 5 chạy mù", text)


class SentenceIndexLifecycleTests(unittest.TestCase):
    """`sentences.json` sinh ở bước 2, sinh lại khi bản văn đổi, bước sau đọc lại hoặc sinh khi thiếu."""

    def read(self, relative):
        return normalise((ROOT / relative).read_text(encoding="utf-8"))

    def test_cowriter_lists_the_index_as_an_output(self):
        self.assertIn("`sentences.json` sinh từ `draft.md` cuối", normalise(SKILL.read_text(encoding="utf-8")))

    def test_draft_command_regenerates_the_index_when_the_draft_changes(self):
        text = self.read("commands/02-draft.md")
        self.assertNotIn("sinh **một lần**", text)
        self.assertIn("**sinh lại mỗi khi `draft.md` đổi**", text)

    def test_declaration_example_carries_a_quote_and_fits_the_schema(self):
        text = reference_text("03-provenance-self-declaration.md")
        example = json.loads(re.search(r'(?s)\{ "sentence_id".*?\}', text).group(0))
        self.assertIn("quote", example)
        schema = json.loads(DRAFT_SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator(schema["properties"]["machine_written_spans"]["items"]).validate(example)

    def test_declaration_rechecks_ids_and_has_no_way_around_the_review(self):
        text = self.read("skills/02-cowriter/references/03-provenance-self-declaration.md")
        self.assertIn('check_spans.py" --meta <thư mục ca>/draft.meta.json --text <thư mục ca>/draft.md', text)
        self.assertIn("Đừng bê mảng cũ sang", text)
        self.assertNotIn("không đủ thời gian soát", text)

    def test_referee_compares_ids_only_after_the_score_is_sealed(self):
        text = self.read("skills/03-critique/references/03-blind-referee.md")
        self.assertIn('**sau khi khoá phần chấm** mới chạy `python "<gốc_plugin>/shared/scripts/check_spans.py"', text)
        self.assertNotIn("Phase 5", text)

    def test_later_steps_generate_a_missing_index_with_extract(self):
        for relative in ("skills/04-humanizer/references/06-output-modes.md", "commands/04-humanize.md"):
            with self.subTest(file=relative):
                self.assertIn('skills/05-forensics/scripts/extract.py"', self.read(relative))
        command = r'sinh (lại )?bằng `python "<gốc_plugin>/skills/05-forensics/scripts/extract\.py"'
        for relative in ("commands/03-critique.md", "commands/04-humanize.md", "commands/05-audit.md"):
            with self.subTest(command=relative):
                self.assertRegex(self.read(relative), command)

    def test_audit_regenerates_a_stale_index_and_reconciles_against_the_draft(self):
        command = self.read("commands/05-audit.md")
        self.assertRegex(command, r'văn bản cần đọc khác bản đã sinh ra nó[^:]*: sinh lại bằng `python "<gốc_plugin>/skills/05-forensics/scripts/extract.py"')
        for relative in ("commands/05-audit.md", "skills/05-forensics/references/03-false-positive-guard.md"):
            with self.subTest(file=relative):
                text = self.read(relative)
                self.assertIn('--meta <ca>/draft.meta.json --text <ca>/draft.md --out <ca>/doi-chieu.json`, **không** kèm `--sentences`', text)
                flat = " ".join(text.split())
                for needle in (
                        "Nối câu của `polished.md` về **câu của `draft.md`**: trùng nguyên văn, hoặc qua `after` → `before` trong `polish.diff.json`; không theo mã câu.",
                        "nằm trong danh sách chưa khai thì ghi «chưa khai»; câu gộp có một phần chưa khai cũng ghi «chưa khai»",
                        "Chỉ câu không nối được về `draft.md` mới ghi «chưa đối chiếu được», **không** gọi là câu chưa khai hay câu máy viết, và ghi kèm «sổ sửa có thể thiếu»",
                        "Báo cáo nêu số câu và liệt kê từng câu của cả hai loại; còn câu chưa đối chiếu thì không kết luận «khớp».",
                        "Mã 0 không có nghĩa là không có câu chưa khai, phải đọc danh sách (`undeclared` trong `doi-chieu.json`)."):
                    with self.subTest(needle=needle):
                        self.assertIn(needle, flat)
                self.assertNotIn("theo `quote`", flat)

    def test_every_reader_regenerates_an_index_of_another_text(self):
        for relative in ("commands/03-critique.md", "commands/04-humanize.md", "commands/05-audit.md"):
            with self.subTest(file=relative):
                self.assertIn("hoặc văn bản cần đọc khác bản đã sinh ra nó", " ".join(self.read(relative).split()))

    def test_every_statement_of_the_no_script_rule_names_the_extract_exception(self):
        protocol = self.read("skills/05-forensics/references/08-sentence-reading-protocol.md")
        self.assertIn("không được phép chạy trước nó, trừ `extract.py` để sinh `sentences.json`.", protocol)
        self.assertIn("Chỉ bây giờ mới được chạy script, trừ `extract.py` để sinh `sentences.json`", protocol)
        router = self.read("skills/05-forensics/SKILL.md")
        self.assertIn("Ngoài `extract.py`, script là tùy chọn **sau** bản đọc mù: đếm lặp", router)

    def test_scoring_names_the_two_required_arguments(self):
        text = self.read("skills/05-forensics/05b-scoring/SKILL.md")
        self.assertIn("kèm hai tham số `genre=<slug>` và `rules=` nội dung `shared/rules/forensics-scoring-v3.json`", text)

    def test_architecture_holds_back_only_the_declaration(self):
        text = " ".join(self.read("docs/ARCHITECTURE.md").split())
        self.assertNotIn("Đọc hai file đó", text)
        self.assertIn("chỉ `draft.meta.json` mở **sau** khi `05a-reading` đã khoá bản đọc mù", text)

    def test_public_docs_say_the_index_follows_the_latest_text(self):
        for relative in ("README.vi.md", "docs/ARCHITECTURE.md"):
            with self.subTest(file=relative):
                self.assertIn("sinh từ bản văn cuối, sinh lại khi bản văn đổi", self.read(relative))


class AntiTemplateReferenceTests(unittest.TestCase):
    """`anti_llm_defaults[]` chỉ có một nguồn là hồ sơ thể loại; tài liệu trỏ tới đó, không chép lại."""

    @classmethod
    def setUpClass(cls):
        cls.text = normalise(reference_text("04-anti-llm-patterns.md"))

    def test_the_full_profiles_declare_at_least_33_non_empty_patterns(self):
        collected = 0
        for path in sorted(GENRES_DIR.glob("*.md")):
            if path.name == "_schema.md":
                continue
            text = path.read_text(encoding="utf-8")
            # Hồ sơ `partial` chỉ có §5 (4 thể loại VN đặc thù): trục 2 theo `write_with` của chúng,
            # nên chúng không khai anti_llm_defaults và không được tính vào phép gom này.
            if not re.search(r"(?m)^##\s+2\.\s", text):
                continue
            defaults = genre_section_yaml(path.stem, 2)["anti_llm_defaults"]
            for item in defaults:
                collected += 1
                with self.subTest(genre=path.stem, default=item[:40]):
                    self.assertTrue(str(item).strip(), "khuôn rỗng")
        self.assertGreaterEqual(
            collected, 36, "Sáu hồ sơ đầy đủ khai 36 khuôn; thiếu là lỗi"
        )

    def test_reference_sends_the_writer_to_the_profile_list_before_writing(self):
        self.assertIn(
            "Đọc `anti_llm_defaults[]` của **một** thể loại đang viết **trước khi viết**; **nguồn thật vẫn là "
            "`§2` của hồ sơ**. Không mang danh sách của thể loại này sang thể loại khác.",
            self.text,
        )

    def test_every_always_on_family_keeps_its_replacement(self):
        for tell_id in ALWAYS_ON_TELLS:
            with self.subTest(tell=tell_id):
                self.assertRegex(self.text, rf"\| `{tell_id}` — [^|]+\| [^|]+\| [^|\s][^|]* \|")

    def test_the_four_always_on_tell_families_are_listed_with_a_fix(self):
        entries = {
            item["id"]: item
            for item in json.loads(TELLS.read_text(encoding="utf-8"))["entries"]
        }
        for tell_id in ALWAYS_ON_TELLS:
            with self.subTest(tell=tell_id):
                self.assertIn(tell_id, self.text)
                self.assertIn(normalise(entries[tell_id]["label"]).lower(), self.text.lower())

    def test_reference_applies_at_generation_time_not_at_axis_four(self):
        self.assertIn("ngay khi sinh", self.text)
        self.assertIn("không đợi trục 4", self.text)

    def test_genre_baseline_and_writer_samples_beat_the_list(self):
        self.assertIn("genre_baseline", self.text)
        self.assertIn("thắng", self.text)
        self.assertIn("pet_templates", self.text)

    def test_reference_says_the_genre_profile_is_the_real_source(self):
        self.assertIn("nguồn thật vẫn là", self.text)

class AuthorOnlyOutlineFieldsTests(unittest.TestCase):
    """Hai ô dàn ý không áp cho `author-only`; mọi chỗ đòi chúng phải nói vậy."""

    def test_exception_is_stated_where_the_fields_are_required(self):
        for path, needle in (
            ("skills/02-cowriter/SKILL.md", "`outline_approved` (`author-only` bỏ hai ô này)"),
            ("skills/02-cowriter/references/03-provenance-self-declaration.md",
             "`author-only` không khai `outline_approved` và `structure_id`"),
        ):
            with self.subTest(path=path):
                root = Path(__file__).resolve().parents[2]
                self.assertIn(needle, " ".join((root / path).read_text(encoding="utf-8").split()))


class AuthorOnlyModelNameTests(unittest.TestCase):
    def test_model_name_does_not_claim_the_model_wrote_anything(self):
        text = (ROOT / "skills/02-cowriter/references/06-continuity.md").read_text(encoding="utf-8")
        bullet = next(line for line in text.splitlines() if line.startswith("- `author-only`"))
        self.assertIn(
            "`model.name` ghi mô hình lập hồ sơ này; tên ở đó không có nghĩa là mô hình đã viết "
            "hay sửa câu nào.",
            bullet,
        )


class OutlineDepthFollowsTheGenreTests(unittest.TestCase):
    def test_skill_command_and_presentation_do_not_demand_three_layers(self):
        command = (ROOT / "commands/02-draft.md").read_text(encoding="utf-8")
        reference = reference_text("01-three-layer-outline.md")
        presentation = reference[reference.index("## 3. Cổng duyệt"):reference.index("## 4.")]
        for name, text in (("skill", skill_text()), ("command", command), ("presentation", presentation)):
            flat_text = " ".join(text.split())
            with self.subTest(where=name):
                self.assertNotRegex(flat_text, r"(?i)ba tầng(?!\]\()|three layers|three-layer outline")
                self.assertIn("outline_depth", flat_text)
        self.assertIn("outline to the depth the genre asks for", skill_text())
        self.assertIn("build an outline to the depth the genre asks for", command)
        self.assertEqual(command.count("dàn ý theo số tầng của thể loại (`outline_depth`)")
                         + command.count("Dàn ý theo số tầng của thể loại (`outline_depth`)"), 2)

    def test_pointers_may_start_at_the_project_root(self):
        self.assertIn("`WRITING_STUDIO_KNOWLEDGE` hoặc gốc dự án", " ".join(skill_text().split()))

    def test_review_budget_names_the_manifest_field(self):
        text = " ".join(reference_text("06-continuity.md").split())
        self.assertNotIn("ngân sách phản biện", text)
        self.assertIn("(`review_limit` của `review-manifest.json`)", text)


class FictionWordingTests(unittest.TestCase):
    def test_the_load_step_reads_section_four_when_writing_fiction(self):
        flat = " ".join(skill_text().split())
        self.assertIn("`outline_depth`, `outline_layers[]`; hư cấu thêm `§4` → writer profile", flat)

    def test_only_this_step_may_invent_and_only_where_the_genre_says(self):
        flat = " ".join(skill_text().split())
        self.assertIn("Riêng bước này hư cấu theo `§4` khai, không tự suy.", flat)
        self.assertNotIn("Ngoại lệ hư cấu", flat)


THREE_LAYERS = re.compile(
    r"(?i)(dàn ý|outline)(\s+(phải|đủ|gồm|có|theo|với))*\W{0,4}(ba|3)[ -](tầng|lớp)|(ba|3)[ -](tầng|lớp)\W{0,4}(dàn ý|outline|→|->)"
    r"|(?<!\d\d-)(three|3)[- ](layer|tier|level)s?\W{0,3}outline|outline in (three|3) (layers|tiers|levels)")


class OutlineWordingAndGateTests(unittest.TestCase):
    """Số tầng theo thể loại ở mọi trang giới thiệu; cổng duyệt và câu tự suy giữ nguyên văn."""

    def flat(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def test_no_page_promises_a_three_layer_outline(self):
        paths = [ROOT / name for name in ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md", "skills/README.md")]
        for pattern in ("docs/**/*.md", "docs/**/*.html", "commands/*.md", "skills/**/*.md"):
            paths += ROOT.glob(pattern)
        for path in paths:
            relative = path.relative_to(ROOT).as_posix()
            text = self.flat(relative)
            if relative.endswith("05d-calibration/references/01-corpus-log.md"):
                # sổ ghi việc đã làm: chỉ miễn đúng chuỗi cũ này, chữ khác trong tệp vẫn quét
                text = text.replace("`context.json` → outline 3 tầng → Y2", "")
            with self.subTest(file=relative):
                self.assertNotRegex(text, THREE_LAYERS)

    def test_the_skills_index_line_names_the_genre_depth(self):
        self.assertIn("| `02-cowriter/` | Y2 | Dàn ý theo số tầng của thể loại → chờ bạn duyệt → viết văn xuôi, "
                      "kèm bản tự khai câu nào máy viết. |", self.flat("skills/README.md"))

    def test_the_site_step_keeps_the_depth_and_the_approval(self):
        self.assertIn("<p>Dàn ý theo số tầng của thể loại, duyệt xong mới viết văn xuôi.</p>",
                      self.flat("docs/index.html"))

    def test_the_outline_reference_waits_for_the_last_layer(self):
        text = self.flat("skills/02-cowriter/references/01-three-layer-outline.md")
        self.assertTrue(text.startswith("# Outline theo số tầng của thể loại — duyệt xong tầng cuối mới được viết prose"))
        for needle in ("1. chỗ nào ở tầng cuối đang trống, và trống thì đoạn nào sẽ phải hạ mức khẳng định;",
                       "- Không giữ nguyên tầng cuối khi viết."):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_approval_gate_stays_in_the_command_skill_and_reference(self):
        for relative, sentence in (
                ("commands/02-draft.md",
                 "Dàn ý theo số tầng của thể loại (`outline_depth`) phải được **người dùng duyệt** rồi mới viết văn "
                 "xuôi. Đây là cổng của chính trục 2, không phải nghi thức: trình dàn ý, chờ trả lời, rồi mới viết."),
                ("skills/02-cowriter/SKILL.md",
                 "3. **Dừng, trình outline, chờ duyệt.** Cổng cứng, không phải lời mời góp ý."),
                ("skills/02-cowriter/SKILL.md",
                 "- **Không viết prose trước khi outline được duyệt.** Chưa duyệt mà vẫn cần bản thăm dò thì "
                 "`outline_approved: false`, và bản đó không được nộp."),
                ("skills/02-cowriter/references/01-three-layer-outline.md",
                 "Trục 2 **dừng lại và chờ người dùng** sau khi trình đủ `outline_depth` tầng. Không có ngoại lệ "
                 "\"viết thử một đoạn cho dễ hình dung\"")):
            with self.subTest(file=relative, sentence=sentence[:50]):
                self.assertIn(sentence, self.flat(relative))

    def test_readers_are_tried_before_the_outline_is_shown(self):
        text = self.flat("skills/02-cowriter/references/01-three-layer-outline.md")
        check = ("Trước khi trình, chạy [đọc thử bằng mắt độc giả](../../01-context-architect/references/"
                 "02-reader-testing.md) và kèm ba câu hỏi họ sẽ hỏi.")
        self.assertIn(check, text)
        self.assertLess(text.index(check), text.index("Trình dàn ý theo đúng các tầng của thể loại"))

    def test_an_inferred_answer_still_has_to_be_confirmed(self):
        for relative, sentence in (
                ("skills/01-context-architect/SKILL.md",
                 "- **Không tự trả lời hộ.** Suy ra đáp án thì `answers[].source` ghi `inferred` và phải được người "
                 "dùng xác nhận trước khi trục 2 dùng."),
                ("skills/01-context-architect/SKILL.md", "chỗ tự suy gắn `inferred`."),
                ("skills/01-context-architect/references/01-brief-interview.md",
                 "Nếu buộc phải suy, mục `answers[].source` phải ghi `inferred`, và người dùng phải xác nhận trước "
                 "khi trục 2 chạy."),
                ("skills/01-context-architect/references/01-brief-interview.md",
                 "Câu nào lời giao hoặc tài liệu đã trả lời thì ghi luôn, `source` là `user` hoặc `document`, không "
                 "hỏi lại."),
                ("skills/01-context-architect/references/01-brief-interview.md",
                 "- mọi `answers[].source: inferred` đã được xác nhận;")):
            with self.subTest(file=relative, sentence=sentence[:50]):
                self.assertIn(sentence, self.flat(relative))


class BanSentencePinTests(unittest.TestCase):
    """Câu cấm và câu chở luật của bước 2 mà schema không giữ hộ: so nguyên câu."""

    def test_the_skill_still_forces_the_outline_depth(self):
        self.assertIn("2. **Dựng outline đủ `outline_depth` tầng.**", normalise(skill_text()))

    def test_anti_pattern_list_loads_first_and_the_writers_sample_wins(self):
        text = normalise(reference_text("04-anti-llm-patterns.md"))
        for sentence in (
            "Nên trục 2 nhận danh sách này **trước khi gõ câu đầu tiên**, ở bước nạp hồ sơ.",
            "3. **Bài mẫu của người viết thắng cả hai.**",
        ):
            with self.subTest(sentence=sentence[:30]):
                self.assertIn(sentence, text)

    def test_the_machine_spans_field_is_required_even_when_empty(self):
        self.assertIn(
            "**Trường bắt buộc, được phép rỗng.** Mảng rỗng nghĩa là *\"không câu nào do máy viết\"* — một khẳng "
            "định, không phải một chỗ trống. Bỏ hẳn trường đi thì file không hợp lệ theo schema, và đó là chủ ý.",
            normalise(reference_text("03-provenance-self-declaration.md")),
        )


class OutlineDepthSentencePinTests(unittest.TestCase):
    def test_the_reference_says_how_many_layers_must_be_approved(self):
        self.assertIn(
            "Trục 2 đọc `outline_depth` và `outline_layers[]` ở `§2` của hồ sơ thể loại: `outline_depth` cho "
            "biết phải duyệt xong bao nhiêu tầng, `outline_layers[]` cho biết mỗi tầng là gì.",
            " ".join(reference_text("01-three-layer-outline.md").split()),
        )


class OutlinePinsTests(unittest.TestCase):
    def flat(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def test_the_banned_wording_also_covers_its_variants(self):
        for text in ("Dựng dàn ý đủ ba tầng", "dàn ý ba lớp", "Dàn ý 3 tầng → chờ duyệt", "3 tầng dàn ý",
                     "a 3-layer outline", "Dàn ý gồm 3 tầng", "Dàn ý gồm đủ ba tầng", "Dàn ý phải có 3 tầng"):
            with self.subTest(text=text):
                self.assertRegex(text, THREE_LAYERS)

    def test_profile_paths_stay_relative_and_gaps_stay_gaps(self):
        for relative, sentence in (
                ("skills/01-context-architect/SKILL.md",
                 "`writer_profile_ref` ghi slug hoặc đường tương đối (xem cầu nối), **không nhúng nội dung**"),
                ("skills/01-context-architect/references/03-knowledge-bridge.md",
                 "Đường **tương đối**, agent tự ghép"),
                ("skills/01-context-architect/references/03-knowledge-bridge.md",
                 "`null` = giọng mặc định thể loại. Không bao giờ ghi đường tuyệt đối."),
                ("skills/02-cowriter/SKILL.md", "chỗ trống ở tầng cuối là chỗ trống thật"),
                ("skills/02-cowriter/references/01-three-layer-outline.md",
                 "- **Chỗ trống ở tầng ba là chỗ trống thật.** Không được lấp bằng prose."),
                ("skills/01-context-architect/references/01-brief-interview.md",
                 "`source` là `user` hoặc `document`, không hỏi lại. Còn lại hỏi **từng câu**, không gộp năm câu vào "
                 "một tin nhắn")):
            with self.subTest(file=relative, sentence=sentence):
                self.assertIn(sentence, self.flat(relative))

    def test_nothing_says_an_inferred_answer_needs_no_question(self):
        for path in (ROOT / "skills/01-context-architect").rglob("*.md"):
            with self.subTest(file=path.name):
                self.assertNotRegex(" ".join(path.read_text(encoding="utf-8").split()),
                                    r"(?i)tự suy[^.]{0,40}không (cần |phải )?hỏi")


class HypotheticalExampleTests(unittest.TestCase):
    def test_the_mandatory_reading_forbids_invented_names_in_examples(self):
        self.assertIn(
            "Ví dụ giả định phải ghi là giả định và gọi người theo vai («người phụ trách»); không đặt t"
            "ên riêng hay nguồn ngoài chất liệu; con số giả định phải có nhãn ngay cạnh. Hư cấu theo `§4` của hồ sơ thể loại.",
            " ".join(reference_text("06-continuity.md").split()),
        )
        self.assertIn("Đọc [chế độ viết và mạch bài](references/06-continuity.md).", skill_text())


if __name__ == "__main__":
    unittest.main()
