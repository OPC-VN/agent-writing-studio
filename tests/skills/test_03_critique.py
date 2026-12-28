"""Hợp đồng cấu trúc của trục 3 (`03-critique`).

Test này canh đúng một ranh giới: **thể loại là dữ liệu, skill là logic**. Nếu kiến thức
thể loại rò vào SKILL.md, hoặc một hồ sơ thể loại tự bịa ra lăng kính mới, ranh giới đó vỡ
và không có gì khác trong repo phát hiện được.
"""

import json
import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/03-critique/SKILL.md"
REFERENCES = ROOT / "skills/03-critique/references"
LENS_DOC = REFERENCES / "01-lenses.md"
GENRES_DIR = ROOT / "shared/genres"
SCENARIO = ROOT / "tests/skills/scenarios/03-essay-too-smooth.md"

REQUIRED_REFERENCES = (
    "01-lenses.md",
    "02-fallacies-13-vi.md",
    "03-blind-referee.md",
    "04-rubric-samples.md",
    "06-source-check.md",
)

# Danh mục lăng kính hợp lệ. Nguồn sự thật là 01-lenses.md; danh sách này chỉ để bắt
# trường hợp file reference bị cắt cụt hoặc bị đổi tên lăng kính mà không ai để ý.
KNOWN_LENSES = {
    "fallacy_scan",
    "claim_check",
    "task_response",
    "source_reliability",
    "source_independence",
    "balance_check",
    "method_rigor",
    "plot_consistency",
    "character_consistency",
    "pacing_curve",
    "three_chapter_selfcheck",
    "value_density",
    "retention",
}

# Tên ghi được vào lenses_run[] mà không phải lăng kính: bước rà dẫn nguồn bắt buộc.
PROCESS_LENSES = {"source_check"}
BRANCH_SAMPLE = ROOT / "tests/shared/branch_samples/critique-novel-source-check.json"

HEADING = re.compile(r"(?m)^##\s+(\d)\.\s+(.+?)\s*$")
YAML_BLOCK = re.compile(r"(?ms)^```yaml\r?\n(.*?)^```\s*$")


def skill_text():
    return SKILL.read_text(encoding="utf-8")


def documented_lenses():
    """Lăng kính mà 01-lenses.md thật sự định nghĩa (có tiêu đề riêng)."""
    text = LENS_DOC.read_text(encoding="utf-8")
    headings = re.findall(r"(?m)^##\s+\d+\.\s+`([a-z][a-z0-9_]+)`", text)
    return set(headings)


def unknown_lenses(lenses_run):
    return set(lenses_run) - KNOWN_LENSES - PROCESS_LENSES


def lens_section(name):
    """Thân của mục lăng kính trong 01-lenses.md, tới tiêu đề `##` kế tiếp."""
    text = LENS_DOC.read_text(encoding="utf-8")
    heads = list(re.finditer(r"(?m)^##\s+\d+\.\s+`([a-z][a-z0-9_]+)`", text))
    for index, head in enumerate(heads):
        if head.group(1) != name:
            continue
        end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
        return text[head.start(): end]
    raise AssertionError(f"01-lenses.md không có mục lăng kính `{name}`")


def genre_lenses():
    """{tên file: [lăng kính khai ở §3]} cho mọi hồ sơ thể loại có §3."""
    result = {}
    for path in sorted(GENRES_DIR.glob("*.md")):
        if path.name == "_schema.md":
            continue
        text = path.read_text(encoding="utf-8")
        matches = list(HEADING.finditer(text))
        for index, match in enumerate(matches):
            if match.group(1) != "3":
                continue
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            blocks = YAML_BLOCK.findall(text[match.end(): end])
            if blocks:
                data = yaml.safe_load(blocks[0])
                result[path.name] = list(data.get("lenses", []))
    return result


class SkillStructureTests(unittest.TestCase):
    def test_handover_keeps_the_limitations(self):
        handover = " ".join(skill_text().split("## Bàn giao", 1)[1].split())
        self.assertIn("kèm nguyên `limitations[]`", handover)

    def test_delivery_rows_say_when_a_sidecar_exists(self):
        root = SKILL.parents[2]
        for relative, row in (("README.vi.md", "`<tên>.docx` + sidecar khi có bản tự khai |"),
                              ("docs/index.html", "<code>&lt;tên&gt;.docx</code> + sidecar khi có bản tự khai</td>"),
                              ("docs/index.html", "<code>polish.diff.json</code> · sidecar khi có bản tự khai</td>")):
            with self.subTest(file=relative):
                self.assertIn(row, (root / relative).read_text(encoding="utf-8"))

    def test_skill_file_exists_with_frontmatter_contract(self):
        self.assertTrue(SKILL.is_file(), "Thiếu skills/03-critique/SKILL.md")
        text = skill_text()
        self.assertRegex(text, r"(?m)^name: 03-critique$")
        self.assertRegex(text, r"(?m)^description: Use when ")

    def test_skill_stays_under_the_word_budget(self):
        words = len(skill_text().split())
        self.assertLessEqual(words, 550, f"SKILL.md dài {words} từ, trần là 550")

    def test_skill_reads_section_three_and_writes_the_schema(self):
        text = skill_text()
        self.assertIn("§3", text, "SKILL.md phải nói rõ nó đọc mục §3 của hồ sơ thể loại")
        self.assertIn(
            "critique.schema.json",
            text,
            "SKILL.md phải nêu schema mà critique.json phải hợp lệ theo",
        )

    def test_skill_states_the_smooth_prose_rule(self):
        """Luật số một: văn trơn tru không phải lập luận tốt."""
        self.assertIn("trơn tru", skill_text())

    def test_skill_has_no_genre_branching(self):
        """Kiến thức thể loại nằm ở shared/genres/, không nằm trong skill."""
        text = skill_text()
        for forbidden in ("if genre", "if genre ==", 'genre == "'):
            self.assertNotIn(
                forbidden,
                text,
                f"SKILL.md chứa nhánh theo thể loại: {forbidden!r}",
            )

    def test_all_references_exist_and_are_linked(self):
        text = skill_text()
        for name in REQUIRED_REFERENCES:
            with self.subTest(reference=name):
                path = REFERENCES / name
                self.assertTrue(path.is_file(), f"Thiếu references/{name}")
                self.assertTrue(path.read_text(encoding="utf-8").strip())
        # Bốn reference quy trình phải được SKILL.md trỏ tới; file tích hợp được nhắc ở
        # mục bàn giao.
        for name in REQUIRED_REFERENCES:
            with self.subTest(linked=name):
                self.assertIn(f"references/{name}", text, f"SKILL.md không trỏ tới {name}")


class LensCatalogueTests(unittest.TestCase):
    def test_catalogue_documents_every_known_lens_with_four_parts(self):
        text = LENS_DOC.read_text(encoding="utf-8")
        documented = documented_lenses()
        missing = KNOWN_LENSES - documented
        self.assertFalse(missing, f"01-lenses.md chưa định nghĩa lăng kính: {sorted(missing)}")
        unknown = documented - KNOWN_LENSES
        self.assertFalse(unknown, f"01-lenses.md định nghĩa lăng kính lạ: {sorted(unknown)}")
        for part in ("**Đầu vào:**", "**Câu hỏi:**", "**Bằng chứng cần:**", "**Đầu ra:**"):
            self.assertIn(part, text, f"01-lenses.md thiếu phần {part}")

    def test_every_genre_lens_is_in_the_catalogue(self):
        documented = documented_lenses()
        by_genre = genre_lenses()
        self.assertTrue(by_genre, "Không đọc được lenses[] của hồ sơ thể loại nào")
        for name, lenses in by_genre.items():
            with self.subTest(genre=name):
                unknown = set(lenses) - documented
                self.assertFalse(
                    unknown,
                    f"{name} §3 bật lăng kính không có trong 01-lenses.md: {sorted(unknown)}",
                )

    def test_source_check_is_the_only_extra_name_a_result_may_record(self):
        sample = json.loads(BRANCH_SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(unknown_lenses(sample["lenses_run"]), set())
        self.assertEqual(unknown_lenses(sample["lenses_run"] + ["fact_check"]), {"fact_check"})
        self.assertEqual(PROCESS_LENSES, {"source_check"})
        self.assertNotIn("source_check", documented_lenses())

    def test_source_check_has_a_name_and_a_place(self):
        source = (REFERENCES / "06-source-check.md").read_text(encoding="utf-8")
        flat = " ".join(source.split())
        for needle in ("`source_check`", "`lenses_run[]`", "`severity: high`",
                       "một câu trong `limitations[]` khẳng định đã rà hết",
                       "chưa đủ tư liệu để đối chiếu", "nguồn, câu hoặc phần chưa rà",
                       "Nếu đủ tư liệu và không có câu gán sai"):
            with self.subTest(needle=needle):
                self.assertIn(needle, flat)
        self.assertIn("cộng `source_check`", " ".join(skill_text().split()))
        schema = json.loads((ROOT / "shared/schemas/critique.schema.json").read_text(encoding="utf-8"))
        self.assertIn("cộng `source_check`", schema["properties"]["lenses_run"]["description"])

    def test_fiction_invented_sources_are_not_findings(self):
        flat = " ".join((REFERENCES / "06-source-check.md").read_text(encoding="utf-8").split())
        self.assertIn("Ở thể loại hư cấu, nguồn do truyện dựng ra không phải finding; chỉ rà nguồn có thật. "
                      "Chưa rõ thì hỏi trong `limitations[]`.", flat)
        sample = json.loads(BRANCH_SAMPLE.read_text(encoding="utf-8"))
        self.assertNotIn("sổ làng", json.dumps(sample, ensure_ascii=False).lower())

    def test_retention_stays_advisory_and_never_reaches_must_fix(self):
        """Quyết định cổng Phase 2 (30/08): `retention` là lăng kính tư vấn.

        Nó chủ quan nhất trong danh mục — hai trong bốn lý do bỏ đọc không có neo văn
        bản. Nếu ai đó viết lại mục này mà bỏ mất câu chốt, `retention` sẽ lặng lẽ đẩy
        được cảm giác chủ quan vào danh sách bắt buộc sửa. Test này khoá câu chốt đó.
        """
        section = " ".join(lens_section("retention").split())
        self.assertIn("không được vào `must_fix[]`", section)
        self.assertIn("không được đổi `criteria_scores[]`", section)
        self.assertIn("tư vấn", section)

    def test_value_density_lists_at_least_four_protected_zones(self):
        """Quyết định cổng Phase 2 (30/08): carve-out của `value_density` là 4 vùng.

        Bản đầu chỉ chừa "tóm tắt/kết luận bài học thuật" nên bỏ sót câu Link của PEEL
        (T31) và `genre_baseline`. Đây là chỗ trục 3 dễ đề nghị xoá oan nhất, và trục 4
        sẽ thi hành đề nghị đó.
        """
        section = " ".join(lens_section("value_density").split())
        self.assertIn("T31", section, "carve-out phải nêu đích danh T31 (câu Link của PEEL)")
        self.assertIn("genre_baseline", section)
        zones = re.findall(r"\((\d)\)", section)
        self.assertGreaterEqual(
            len(zones),
            4,
            f"value_density phải liệt kê ít nhất 4 vùng không được chạm, đang có {len(zones)}",
        )
        self.assertEqual(zones[:4], ["1", "2", "3", "4"], "4 vùng phải được đánh số liên tục")
        self.assertIn("đoạn thân", section, "chỉ được đề nghị xoá đoạn thân")

    def test_catalogue_states_the_no_evidence_no_finding_rule(self):
        text = LENS_DOC.read_text(encoding="utf-8")
        self.assertIn("phản chứng", text)
        self.assertIn("không có finding", text)


class FallacyReferenceTests(unittest.TestCase):
    def test_thirteen_fallacies_each_have_example_and_counterexample(self):
        text = (REFERENCES / "02-fallacies-13-vi.md").read_text(encoding="utf-8")
        entries = re.findall(r"(?m)^##\s+(\d+)\.\s+(.+)$", text)
        self.assertEqual(
            len(entries), 13, f"Phải đúng 13 loại ngụy biện, đang có {len(entries)}"
        )
        self.assertEqual(
            [number for number, _ in entries],
            [str(index) for index in range(1, 14)],
            "13 loại phải đánh số liên tục từ 1 đến 13",
        )
        self.assertEqual(
            text.count("- **Ví dụ:**"), 13, "Mỗi loại phải có đúng một ví dụ tiếng Việt"
        )
        self.assertEqual(
            text.count("- **Phản chứng:**"), 13, "Mỗi loại phải có đúng một phản chứng tiếng Việt"
        )

    def test_fallacy_reference_separates_fallacy_from_language_error(self):
        text = (REFERENCES / "02-fallacies-13-vi.md").read_text(encoding="utf-8")
        self.assertIn("Ngụy biện không phải lỗi ngôn ngữ", text)

    def test_fallacy_reference_takes_names_only_and_names_no_source_repo(self):
        """Chỉ mượn TÊN loại; định nghĩa và ví dụ tự biên, và không nêu tên repo nguồn."""
        text = (REFERENCES / "02-fallacies-13-vi.md").read_text(encoding="utf-8")
        self.assertIn("tự biên", text)
        self.assertIn("bộ luật của studio", text)
        self.assertIn("sổ xưởng", text)
        # Tên nguồn cụ thể do hàng rào chung tests/shared/test_de_name.py canh.
        for banned in ("vendor-notes/",):
            with self.subTest(banned=banned):
                self.assertNotIn(banned, text)


class BlindRefereeTests(unittest.TestCase):
    def test_skill_and_reference_forbid_reading_draft_meta_early(self):
        skill = skill_text()
        reference = (REFERENCES / "03-blind-referee.md").read_text(encoding="utf-8")
        self.assertIn("draft.meta.json", skill)
        self.assertIn("draft.meta.json", reference)
        self.assertIn("câu hỏi mớm", skill)
        lowered = reference.lower()
        for step in ("đọc trôi", "lăng kính", "must_fix"):
            self.assertIn(step, lowered, f"03-blind-referee.md thiếu bước {step}")


class RubricReferenceTests(unittest.TestCase):
    def test_the_inapplicable_criterion_law_sits_in_a_file_read_on_every_scoring(self):
        # Liên kết nằm trong câu không có điều kiện («thì», «mới», «khi», «bật») là tệp đọc ở mọi lượt chấm.
        every_time = [
            name
            for sentence in re.split(r"(?<=[.;])\s+", " ".join(skill_text().split()))
            if not re.search(r"(?i)\b(thì|mới|khi|bật)\b", sentence)
            for name in re.findall(r"\]\(references/([^)]+)\)", sentence)
        ]
        self.assertNotIn("04-rubric-samples.md", every_time)
        law = ("Tiêu chí của hồ sơ dùng thay không áp được cho thể loại này (đề cương chưa có kết quả) thì không "
               "đưa vào `criteria_scores[]`: không cho 0, không tự suy ra điểm; ghi tên tiêu chí và lý do vào "
               "`limitations[]`.")
        self.assertTrue(
            any(law in " ".join((REFERENCES / name).read_text(encoding="utf-8").split()) for name in every_time),
            f"luật không nằm ở tệp nào trong {every_time}",
        )

    def test_the_sample_tables_never_become_the_rubric_source(self):
        text = " ".join((REFERENCES / "04-rubric-samples.md").read_text(encoding="utf-8").split())
        self.assertIn("2. Không có barem thật → dùng `criteria[]` của §3, và `rubric_source` để trống — kể cả đề "
                      "IELTS/THPT; các bảng dưới chỉ để đối chiếu, không ghi vào `rubric_source`.", text)

    def test_the_skill_keeps_the_lens_count_law(self):
        self.assertIn("chạy thừa/thiếu đều ghi `limitations[]`", " ".join(skill_text().split()))

    def test_skill_says_when_the_two_large_references_are_opened(self):
        flat = " ".join(skill_text().split())
        for sentence in (
            "Có barem thật, đề IELTS/THPT, luận văn/khoá luận/đồ án mới mở "
            "[barem mẫu](references/04-rubric-samples.md).",
            "bật `fallacy_scan` thì đọc [ngụy biện](references/02-fallacies-13-vi.md).",
            "Không xem `draft.meta.json`, `context.json` và không nhận câu hỏi mớm trước khi chấm xong. "
            "[Chấm mù](references/03-blind-referee.md).",
        ):
            with self.subTest(sentence=sentence[:30]):
                self.assertIn(sentence, flat)

    def test_rubric_reference_names_its_three_real_sources(self):
        text = (REFERENCES / "04-rubric-samples.md").read_text(encoding="utf-8")
        for source in ("IELTS", "nghị luận xã hội", "23/2021/TT-BGDĐT"):
            self.assertIn(source, text, f"04-rubric-samples.md thiếu nguồn barem thật: {source}")

    def test_rubric_reference_states_task_rubric_wins(self):
        text = (REFERENCES / "04-rubric-samples.md").read_text(encoding="utf-8")
        self.assertIn("barem của nhiệm vụ thắng", text)

    def test_rubric_reference_records_what_was_not_verified(self):
        text = (REFERENCES / "04-rubric-samples.md").read_text(encoding="utf-8")
        self.assertIn("Chưa xác minh", text)


class RemovedReferenceTests(unittest.TestCase):
    def test_nothing_still_points_at_the_removed_integration_file(self):
        removed = "05-project-feedback-integration"
        self.assertFalse((REFERENCES / f"{removed}.md").exists())
        paths = sorted(ROOT.glob("*.md"))
        for folder in ("commands", "docs", "shared", "skills"):
            paths += sorted((ROOT / folder).rglob("*.md"))
        for path in paths:
            if path.name == "CHANGELOG.md":
                continue
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertNotIn(removed, path.read_text(encoding="utf-8"))


class ScenarioTests(unittest.TestCase):
    def test_smooth_essay_scenario_expects_split_scores(self):
        self.assertTrue(SCENARIO.is_file(), "Thiếu kịch bản 03-essay-too-smooth.md")
        text = SCENARIO.read_text(encoding="utf-8")
        for token in ("`logic`", "`evidence`", "`language`"):
            self.assertIn(token, text, f"Kịch bản phải nói tới tiêu chí {token}")
        self.assertIn("blind_referee", text, "Kịch bản phải xử lý câu hỏi mớm")
        self.assertIn("must_fix", text)

    def test_scenario_refuses_to_infer_authorship(self):
        text = SCENARIO.read_text(encoding="utf-8")
        self.assertIn("không phải bằng chứng bài do máy viết", text)


class SourceCheckScopeTests(unittest.TestCase):
    def test_fiction_exception_follows_the_evidence_sentence(self):
        text = " ".join(
            (REFERENCES / "06-source-check.md").read_text(encoding="utf-8").split()
        )
        evidence = text.index("Đây là thứ đối chiếu được")
        fiction = text.index("Ở thể loại hư cấu")
        self.assertLess(evidence, fiction)
        self.assertLess(fiction, text.index("Không được cấp tư liệu để đối chiếu"))

    def test_user_documents_only_promise_provenance_when_there_is_a_declaration(self):
        for name, marker in (
            ("GUIDE.md", "provenance file beside it"),
            ("ECOSYSTEM.md", "<tên>.provenance.json"),
            ("README.vi.md", "sidecar provenance"),
            ("README.vi.md", "Bản tự khai nguồn gốc được chép sang"),
        ):
            with self.subTest(name=name, marker=marker):
                paragraphs = (ROOT / name).read_text(encoding="utf-8").split("\n")
                at = next(i for i, line in enumerate(paragraphs) if marker in line)
                near = paragraphs[at]
                if not near.startswith("|"):
                    near = " ".join(paragraphs[max(0, at - 1) : at + 2])
                self.assertRegex(near, "khi có bản tự khai|when there is a self-declaration")


class SourceCheckBeforeTheEnvelopeTests(unittest.TestCase):
    def reference(self, name):
        return " ".join((REFERENCES / name).read_text(encoding="utf-8").split())

    def test_skill_checks_sources_before_opening_the_envelope(self):
        text = " ".join(skill_text().split())
        self.assertLess(text.index("chạy lăng kính và rà dẫn nguồn"), text.index("phong bì rồi viết `must_fix`"))
        self.assertIn("**Rà dẫn nguồn — bắt buộc, không phụ thuộc `lenses[]`**, trước khi mở phong bì.", text)
        self.assertIn("bật `fallacy_scan` thì đọc [ngụy biện](references/02-fallacies-13-vi.md)", text)
        step = self.reference("03-blind-referee.md")
        step = step[step.index("### Bước 3"):step.index("### Bước 4")]
        self.assertIn("Rà dẫn nguồn", step)
        self.assertIn("trước khi mở phong bì", step)

    def test_context_file_is_on_the_do_not_look_list_until_the_envelope(self):
        text = self.reference("03-blind-referee.md")
        banned = text[text.index("Cấm xem:"):text.index("### Bước 2")]
        for needle in ("`context.json`", "`draft.meta.json`", "**không** mở phong bì sớm", "`limitations[]`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, banned)

    def test_nothing_else_reads_the_context_file_before_the_envelope(self):
        lens = self.reference("01-lenses.md")
        lens = lens[lens.index("## 12. `retention`"):]
        self.assertIn("`context.json` chỉ đọc khi hồ sơ khai `blind_referee: false`", lens)
        command = " ".join((ROOT / "commands/03-critique.md").read_text(encoding="utf-8").split())
        self.assertIn("**chỉ mở ở bước «mở phong bì»**", command)
        self.assertNotIn("barem và kỳ vọng độc giả nằm trong đó", command)

    def test_small_text_defects_of_step_three_are_gone(self):
        self.assertNotIn("T31/T34", self.reference("01-lenses.md"))
        rubric = self.reference("04-rubric-samples.md")
        self.assertNotIn("Phase 1b", rubric)
        self.assertIn("Bốn mức band dưới đây lấy từ bản đăng lại, chưa đối chiếu với trang chính chủ; "
                      "có barem của nhiệm vụ thì dùng barem đó.", rubric)


class BlindHandoverTests(unittest.TestCase):
    """Đầu vào lấy từ lời người dùng; `context.json` chỉ mở khi mở phong bì. So nguyên văn."""

    COMMAND = "commands/03-critique.md"
    REFEREE = "skills/03-critique/references/03-blind-referee.md"

    def flat(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def test_the_may_read_and_must_not_read_passage_is_kept_word_for_word(self):
        self.assertIn(
            "Được xem: bản thảo, đề bài hoặc barem thật (`rubric_source`), §3 của hồ sơ thể loại, và tư liệu nguồn mà "
            "người dùng đưa thẳng cho lượt chấm. Cấm xem: `context.json`, `draft.meta.json`, lịch sử hội thoại của "
            "trục 2, mọi lời dặn kiểu \"chú ý đoạn X\". Thiếu chân dung độc giả hoặc tư liệu thì **không** mở phong "
            "bì sớm: `retention` dùng độc giả mặc định của thể loại, rà dẫn nguồn không suy đoán; cả hai ghi vào "
            "`limitations[]`.", self.flat(self.REFEREE))

    def test_nothing_changes_the_scores_after_the_envelope(self):
        self.assertIn(
            "**Không** được dùng để: đổi điểm ở bước 2, thêm finding mới, hoặc rút finding đã có. Bằng chứng không "
            "đổi vì biết ai viết ra nó.", self.flat(self.REFEREE))
        self.assertIn(
            "Không nhận được barem thật thì vẫn chấm theo §3 và ghi vào `limitations[]`. Mở phong bì mới thấy barem "
            "thì không đổi điểm; ghi hạn chế và báo người dùng chấm lại với barem đó ở phiên mới.", self.flat(self.COMMAND))

    def test_the_command_takes_its_inputs_from_the_user(self):
        command = self.flat(self.COMMAND)
        ask = ("Trước khi đọc bài, lấy thể loại, đề bài, barem và tư liệu nguồn từ lời người dùng; thiếu thì hỏi "
               "một lượt, nói rõ là không tự lấy từ `context.json`. Người dùng nói không có barem thì dùng §3.")
        self.assertIn(ask, command)
        self.assertIn(
            "- `context.json` — nên có, nhưng **chỉ mở ở bước «mở phong bì»**, sau khi chấm xong (trừ hồ sơ khai "
            "`blind_referee: false`); barem thật của nhiệm vụ thì nhận riêng (`rubric_source`).", command)
        self.assertIn(
            "- `draft.meta.json` — cũng **chỉ mở sau khi chấm xong**. Đọc từng tệp theo tên, không in gộp cả thư "
            "mục ca.", command)
        self.assertNotIn("Thiếu `context.json` thì vẫn chấm được", command)

    def test_the_edit_command_looks_for_a_critique_from_another_session(self):
        self.assertIn(
            "Liệt kê thư mục ca trước khi sửa; phiên khác có thể vừa ghi `critique.json` vào đó.",
            self.flat("commands/04-humanize.md"))

    def test_the_drafting_command_hands_over_to_a_fresh_session(self):
        self.assertIn(
            "Khi báo xong, nhắc người dùng đưa thể loại, đề bài, barem và tư liệu nguồn lúc gọi bước 3, và gọi bước "
            "3 ở phiên mới vì phiên đã viết bài thì không chấm mù được.", self.flat("commands/02-draft.md"))

    def test_the_skill_asks_for_the_genre_and_bans_the_context_file(self):
        text = " ".join(skill_text().split())
        for sentence in (
                "Đọc `shared/genres/<genre>.md` (chưa rõ thể loại thì hỏi), mục `§3`.",
                "Không xem `draft.meta.json`, `context.json` và không nhận câu hỏi mớm trước khi chấm xong.",
                "- **Chấm riêng từng tiêu chí; không có điểm tổng.**",
                "**barem của nhiệm vụ thắng hồ sơ**; ghi vào `rubric_source`."):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, text)
        self.assertIn("**Không có điểm tổng** — điểm tổng che mất chỗ yếu.", self.flat(self.COMMAND))

    def test_the_command_description_says_what_it_is_not_for(self):
        head = (ROOT / self.COMMAND).read_text(encoding="utf-8").split("---")[1]
        description = yaml.safe_load(head)["description"]
        self.assertIn("with quotable evidence and no total score.", description)
        self.assertTrue(description.endswith(
            " Not for grading learner projects, reviewing a research paper, or detecting AI writing."))
        self.assertLessEqual(len(description), 350)

    def test_every_definition_of_blind_names_the_context_file(self):
        schema = json.loads((ROOT / "shared/schemas/critique.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            "true = người chấm chưa xem draft.meta.json hay context.json và chưa nhận câu hỏi mớm trước khi chấm "
            "xong.", schema["properties"]["blind_referee"]["description"])
        for relative, sentence in (
                (self.REFEREE,
                 "Nếu người dùng đã kịp mớm câu hỏi, hoặc `draft.meta.json` hay `context.json` đã nằm sẵn trong ngữ "
                 "cảnh trước bước 1, thì:"),
                ("shared/genres/_schema.md",
                 "| `true` = người chấm không được xem `draft.meta.json`, `context.json` hay câu hỏi mớm trước khi "
                 "chấm xong |"),
                ("docs/GENRES.md",
                 "| `true` = người chấm không được xem bản tự khai `draft.meta.json` và `context.json` trước khi chấm "
                 "xong |")):
            with self.subTest(file=relative):
                self.assertIn(sentence, self.flat(relative))

    def test_sample_prompts_open_the_context_file_only_after_scoring(self):
        for relative in ("docs/samples/README.md", "GUIDE.md", "GUIDE.vi.md"):
            with self.subTest(file=relative):
                text = self.flat(relative).replace("> ", "")
                self.assertIn("chỉ mở `context.json` sau khi chấm xong", text)
                self.assertNotIn("dùng bối cảnh `docs/samples/context.json`", text)


ASK_ONCE = ("Trước khi đọc bài, lấy thể loại, đề bài, barem và tư liệu nguồn từ lời người dùng; thiếu thì hỏi một "
            "lượt, nói rõ là không tự lấy từ `context.json`. Người dùng nói không có barem thì dùng §3.")


class BlindPinsTests(unittest.TestCase):
    REFEREE = "skills/03-critique/references/03-blind-referee.md"

    def flat(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def test_constraint_sentences_of_the_blind_protocol_stay(self):
        for relative, sentence in (
                (self.REFEREE, "Chỉ đến đây mới được đọc `draft.meta.json`, `context.json` và mọi lời dặn đã tạm gác."),
                (self.REFEREE, "trước bước 1, thì: - vẫn chấm bình thường; - ghi `blind_referee: false`; - ghi vào "
                               "`limitations[]` đúng thứ đã nhìn thấy trước."),
                (self.REFEREE, "Khai `true` khi thực tế không mù là hỏng thứ duy nhất mà trường đó dùng để bảo đảm."),
                (self.REFEREE, "Vị trí neo bằng `sentence_id` của `sentences.json` **do studio sinh** (`extract.py`), "
                               "**không tự đếm câu**."),
                ("commands/03-critique.md", "thì sinh lại bằng `python \"<gốc_plugin>/skills/05-forensics/scripts/"
                                            "extract.py\" <file> --out <ca>` và **nói rõ đã sinh**; không tự đếm câu."),
                ("skills/03-critique/references/06-source-check.md",
                 "4. Không được cấp tư liệu để đối chiếu thì **không suy đoán** — ghi vào `limitations[]`."),
                ("skills/03-critique/references/04-rubric-samples.md",
                 "3. **Không bao giờ** trộn hai bên rồi im lặng. Người học có quyền biết mình bị chấm theo cái gì."),
                ("skills/03-critique/SKILL.md", "- **Không thêm tiêu chí sau khi đã thấy lỗi.**")):
            with self.subTest(file=relative, sentence=sentence[:50]):
                self.assertIn(sentence, self.flat(relative))

    def test_a_late_rubric_means_a_new_session(self):
        self.assertIn("ghi hạn chế và báo người dùng chấm lại với barem đó ở phiên mới.",
                      self.flat("commands/03-critique.md"))
        self.assertIn("Mỗi lượt chấm lại mở một phiên mới.", self.flat("GUIDE.vi.md"))
        self.assertIn("Open a new session for every new critique round.", self.flat("GUIDE.md"))

    def test_the_protocol_asks_for_the_inputs_before_reading(self):
        text = self.flat(self.REFEREE)
        self.assertIn(ASK_ONCE, text)
        self.assertLess(text.index("### Bước 1"), text.index(ASK_ONCE))
        self.assertLess(text.index(ASK_ONCE), text.index("Đọc hết một mạch."))
        self.assertIn(ASK_ONCE, self.flat("commands/03-critique.md"))

    def test_the_english_sample_prompt_reads_as_one_sentence(self):
        self.assertIn("with the `essay` profile; the context is in `docs/samples/context.json`, open it only after "
                      "scoring.", self.flat("GUIDE.md").replace("> ", ""))


if __name__ == "__main__":
    unittest.main()
