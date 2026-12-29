"""Hợp đồng của trục 4 (`04-humanizer`).

Trục 4 là con dao hai lưỡi của repo: nó SỬA văn bản thật. Vì vậy test ở đây canh ba thứ mà
không có gì khác trong repo phát hiện được nếu chúng vỡ:

1. **Ranh giới đạo đức** còn nguyên trong SKILL.md — làm văn hay hơn, không phải né máy chấm.
2. **Chống sửa oan** còn giữ đủ các chốt đã tốn một ca giám định thật mới rút ra được:
   văn hành chính chuẩn, lặp có chủ ý, câu Link của PEEL, carve-out của `value_density`,
   và danh sách mẫu tiếng Anh KHÔNG được mang sang.
3. **Cổng 0-token** fail-closed khi có fact bị thêm, và đọc `genre_baseline` TRƯỚC khi báo
   counter.
"""

import contextlib
import importlib.util
import io
import json
import re
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/04-humanizer/SKILL.md"
REFERENCES = ROOT / "skills/04-humanizer/references"
SCRIPT = ROOT / "skills/04-humanizer/scripts/polish_check.py"
TELLS = ROOT / "shared/rules/vi-ai-tells.json"
SCENARIO = ROOT / "tests/skills/scenarios/04-human-formal-prose.md"

REQUIRED_REFERENCES = (
    "01-two-pass-process.md",
    "02-protected-zones.md",
    "03-anti-overcorrection.md",
    "04-error-fix-map.md",
    "05-spelling.md",
    "06-output-modes.md",
)

# Những từ chỉ xuất hiện nếu ai đó dịch một blacklist tiếng Anh rồi dán vào. Danh mục tell của
# repo này là HỌ TÍN HIỆU kèm phản chứng tiếng Việt, không phải danh sách từ.
ENGLISH_SLOP = (
    "delve", "leverage", "furthermore", "moreover", "tapestry", "landscape",
    "utilize", "seamless", "realm", "underscore", "pivotal", "testament",
    "crucial", "robust", "notably", "intricate", "multifaceted", "elevate",
)


def skill_text():
    return SKILL.read_text(encoding="utf-8")


def reference_text(name):
    return (REFERENCES / name).read_text(encoding="utf-8")


def load_polish_check():
    spec = importlib.util.spec_from_file_location("humanizer_polish_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SkillStructureTests(unittest.TestCase):
    def test_skill_file_exists_with_frontmatter_contract(self):
        self.assertTrue(SKILL.is_file(), "Thiếu skills/04-humanizer/SKILL.md")
        text = skill_text()
        self.assertRegex(text, r"(?m)^name: 04-humanizer$")
        self.assertRegex(text, r"(?m)^description: Use when ")

    def test_skill_stays_under_the_word_budget(self):
        words = len(skill_text().split())
        self.assertLessEqual(words, 550, f"SKILL.md dài {words} từ, trần là 550")

    def test_skill_reads_section_four_and_writes_the_schema(self):
        text = skill_text()
        self.assertIn("§4", text, "SKILL.md phải nói rõ nó đọc mục §4 của hồ sơ thể loại")
        self.assertIn("vi-ai-tells.json", text)
        self.assertIn("`fix`", text, "SKILL.md phải nói rõ nó đọc cột fix của danh mục tell")
        self.assertIn("polish.schema.json", text)

    def test_skill_has_no_genre_branching(self):
        text = skill_text()
        for forbidden in ("if genre", 'genre == "'):
            self.assertNotIn(forbidden, text, f"SKILL.md chứa nhánh theo thể loại: {forbidden!r}")

    def test_all_references_exist_and_are_linked(self):
        text = skill_text()
        for name in REQUIRED_REFERENCES:
            with self.subTest(reference=name):
                path = REFERENCES / name
                self.assertTrue(path.is_file(), f"Thiếu references/{name}")
                self.assertTrue(path.read_text(encoding="utf-8").strip())
                self.assertIn(f"references/{name}", text, f"SKILL.md không trỏ tới {name}")


class EthicalBoundaryTests(unittest.TestCase):
    def test_skill_states_the_ethical_boundary(self):
        """Làm văn hay hơn cho người đọc, KHÔNG phải né máy chấm."""
        text = skill_text()
        self.assertIn("Ranh giới đạo đức", text)
        self.assertIn("né máy chấm", text)
        self.assertIn("cho người đọc", text)

    def test_skill_requires_a_declared_origin(self):
        """Trục 4 chỉ chạy khi biết bài từ đâu ra."""
        text = skill_text()
        self.assertIn("draft.meta.json", text)
        self.assertIn("tự khai", text)

    def test_skill_forbids_reading_the_forensics_score(self):
        text = skill_text()
        self.assertIn("Không xem điểm trục 5", text)
        self.assertIn("forensics_score_seen", text)

    def test_skill_requires_the_stylometric_polish_flag(self):
        self.assertIn("stylometric_polish", skill_text())

    def test_skill_rejects_because_it_sounds_like_ai_as_a_reason(self):
        self.assertIn("bớt giống AI", skill_text())


class AntiOverEditTests(unittest.TestCase):
    """`03-anti-overcorrection.md` — file mà mọi chốt trong đó đều đổi bằng một ca thật."""

    def test_reference_keeps_the_measured_cliche_counterevidence(self):
        text = reference_text("03-anti-overcorrection.md")
        self.assertIn("1,04", text)
        self.assertIn("0,50", text)
        self.assertIn("03-false-positive-guard", text)

    def test_reference_protects_intentional_repetition_and_author_asides(self):
        text = reference_text("03-anti-overcorrection.md")
        self.assertIn("Lặp có chủ ý", text)
        self.assertIn("tự sửa mình", text)

    def test_reference_protects_the_peel_link_sentence(self):
        """T31: câu Link của PEEL là cấu trúc bắt buộc, không phải tell."""
        text = reference_text("03-anti-overcorrection.md")
        self.assertIn("T31", text)
        self.assertIn("PEEL", text)

    def test_reference_keeps_the_value_density_carve_out(self):
        text = " ".join(reference_text("03-anti-overcorrection.md").split())
        self.assertIn("value_density", text)
        for zone in ("(1)", "(2)", "(3)", "(4)"):
            self.assertIn(zone, text, "carve-out phải giữ đủ 4 vùng không được chạm")
        self.assertIn("đoạn thân", text)

    def test_reference_protects_the_administrative_report_skeleton(self):
        text = reference_text("03-anti-overcorrection.md")
        self.assertIn("T06", text)
        self.assertIn("phương hướng", text)

    def test_reference_lists_what_was_not_carried_over(self):
        """Em dash và ngoặc kép cong đã bị bác bằng thực đo — phải nói rõ là KHÔNG mang sang."""
        text = reference_text("03-anti-overcorrection.md")
        for excluded in ("Em dash", "Ngoặc kép cong", "Title Case"):
            self.assertIn(excluded, text, f"Thiếu mẫu bị loại: {excluded}")
        self.assertIn("needs_corpus", text, "Pattern 7 phải được nói rõ là vẫn để rỗng")

    def test_reference_says_genre_baseline_wins_over_counters(self):
        text = reference_text("03-anti-overcorrection.md")
        self.assertIn("genre_baseline", text)
        self.assertIn("baseline thể loại", text)


class ProtectedZoneTests(unittest.TestCase):
    def test_reference_lists_the_default_protected_zones(self):
        text = reference_text("02-protected-zones.md")
        for zone in ("Số liệu", "Trích dẫn nguyên văn", "Tên riêng", "frontmatter"):
            self.assertIn(zone, text, f"Thiếu vùng bảo vệ mặc định: {zone}")

    def test_fiction_gets_no_exception_to_the_no_new_facts_rule(self):
        """Truyện hư cấu không phải cửa thêm dữ kiện: `facts_added` rỗng ở mọi thể loại."""
        text = reference_text("02-protected-zones.md")
        self.assertIn("hư cấu", text)
        self.assertIn("không tự suy ra ngoại lệ", text)
        flat = " ".join(text.split())
        self.assertIn("không thêm, đổi hay xoá tình tiết nào", flat)
        self.assertIn("`facts_added`/`facts_removed` vẫn phải rỗng", flat)
        self.assertIn("Kể cả truyện.", skill_text())
        schema = json.loads((ROOT / "shared/schemas/polish.schema.json").read_text(encoding="utf-8"))
        for key in ("facts_added", "facts_removed"):
            self.assertEqual(schema["properties"][key]["maxItems"], 0)
        docs = [SKILL, ROOT / "shared/schemas/polish.schema.json", *sorted(REFERENCES.glob("*.md"))]
        for path in docs:
            with self.subTest(path=path.name):
                joined = " ".join(path.read_text(encoding="utf-8").split())
                self.assertNotIn("ngoại lệ hư cấu", joined.casefold())
        self.assertIn("Luật áp cả cho truyện.", schema["description"])
        self.assertIn("không thêm fact", " ".join(reference_text("01-two-pass-process.md").split()))


class ExampleAndPointerTests(unittest.TestCase):
    """Ví dụ trong hướng dẫn theo đúng luật của hướng dẫn; chỗ trỏ phải tới được."""

    def test_every_after_example_adds_no_number_or_date(self):
        quantity = re.compile(r"\d+(?:[.,/]\d+)*%?|\b(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|nửa)\s+(?:ngày|tuần|tháng|giờ)\b")
        examples = []
        for path in [SKILL, *sorted(REFERENCES.glob("*.md"))]:
            examples += re.findall(
                r'\*\*Trước:\*\*\s*"(.*?)".*?\*\*Sau:\*\*\s*"(.*?)"',
                re.sub(r"\n>\s?", " ", path.read_text(encoding="utf-8")),
                re.S,
            )
        self.assertTrue(examples, "không còn ví dụ Trước/Sau nào để kiểm")
        for before, after in examples:
            with self.subTest(after=after[:40]):
                self.assertEqual(set(quantity.findall(after)) - set(quantity.findall(before)), set())

    def test_the_examples_are_kept_word_for_word(self):
        """So chữ số không thấy «ba phòng ban» hay một tên riêng chèn vào câu «Sau»; sửa ví dụ thì sửa ca."""
        examples = []
        for path in [SKILL, *sorted(REFERENCES.glob("*.md"))]:
            examples += re.findall(
                r'\*\*Trước:\*\*\s*"(.*?)".*?\*\*Sau:\*\*\s*"(.*?)"',
                " ".join(re.sub(r"\n>\s?", " ", path.read_text(encoding="utf-8")).split()),
            )
        self.assertEqual([(
            "Việc nhà trường đưa phần mềm vào duyệt đơn nghỉ học từ tháng 3/2026 đóng vai trò quan trọng, "
            "giúp thời gian duyệt một đơn giảm từ hai ngày xuống nửa ngày.",
            "Từ tháng 3/2026, nhà trường duyệt đơn nghỉ học bằng phần mềm. Nhờ đó, thời gian duyệt một đơn "
            "giảm từ hai ngày xuống nửa ngày.",
        )], examples)

    def test_the_new_number_warning_keeps_its_old_instruction(self):
        warning = load_polish_check().check_new_tokens("Họp ngày 12/9.", "Họp ngày 30/9.")[0]
        self.assertIn("mỗi token phải chỉ được chỗ tương ứng trong bản trước, chỉ không được thì đó là fact thêm",
                      warning)

    def test_only_a_ready_profile_wins_where_the_skill_loads_it(self):
        flat = " ".join(skill_text().split())
        self.assertIn("writer profile (`ready` thì **thắng**; 1–2 bài mẫu chỉ gợi ý);", flat)
        self.assertNotIn("bài mẫu thắng", flat)
        self.assertIn("## 4. Hồ sơ `ready` thắng mọi luật", reference_text("01-two-pass-process.md"))

    def test_shipped_files_point_at_no_missing_results_folder(self):
        """`docs/results/` không nằm trong repo; chỉ `vi-ai-tells.json` được ghi nó làm mã nguồn gốc."""
        scanned = [
            path
            for folder in ("skills", "shared")
            for path in sorted((ROOT / folder).rglob("*"))
            if path.suffix in {".md", ".py", ".json"} and path.name != "vi-ai-tells.json"
        ]
        self.assertIn(SCRIPT, scanned)
        for path in scanned:
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertNotIn("docs/results", path.read_text(encoding="utf-8"))

    def test_self_check_question_is_about_the_reader_not_the_tell_list(self):
        text = skill_text()
        self.assertIn("*còn câu nào làm người đọc khựng hay lệch giọng tác giả?*", text)
        self.assertNotIn("còn câu nào khớp tell", text)

    def test_the_forensics_axis_reads_blind_first_then_compares(self):
        text = " ".join(skill_text().split())
        self.assertIn("rục 5 đọc mù trước, đối chiếu bản tự khai sau.", text)
        self.assertNotIn("phải chạy mù", text)

    def test_only_a_ready_profile_beats_every_rule(self):
        flat = " ".join(reference_text("01-two-pass-process.md").split())
        self.assertIn("Khi có writer profile `status: ready` (dựng từ ≥3 bài chính chủ): **bài mẫu thắng**.", flat)
        self.assertNotIn("đưa 1–3 bài cũ", flat)




class ErrorMapTests(unittest.TestCase):
    def test_every_family_outside_the_map_has_a_fix_in_the_registry(self):
        text = reference_text("04-error-fix-map.md")
        self.assertIn("Họ tell không có trong bảng: đọc thẳng cột `fix` của nó trong `shared/rules/vi-ai-tells.json`.",
                      " ".join(text.split()))
        mapped = set()
        for line in text.splitlines():
            if line.startswith("|"):
                mapped |= set(re.findall(r"`(T\d{2})`", line))
        outside = [e for e in json.loads(TELLS.read_text(encoding="utf-8"))["entries"] if e["id"] not in mapped]
        self.assertTrue(outside)
        for entry in outside:
            with self.subTest(tell=entry["id"]):
                self.assertTrue(entry["fix"].strip() or entry["status"] == "needs_corpus")

    def test_error_map_points_at_the_existing_table_instead_of_copying_it(self):
        text = reference_text("04-error-fix-map.md")
        self.assertIn("10-report-template-and-fixes.md", text)
        self.assertIn("không được chép lại", text)

    def test_error_map_adds_the_tell_id_column(self):
        text = reference_text("04-error-fix-map.md")
        self.assertIn("tell_id", text)
        self.assertGreaterEqual(
            len(set(re.findall(r"`(T\d{2})`", text))), 8, "Bản đồ phải nối được ít nhất 8 họ tell"
        )

    def test_error_map_allows_a_null_tell_id(self):
        text = reference_text("04-error-fix-map.md")
        self.assertIn("`null`", text)


class OutputModeTests(unittest.TestCase):
    """Ba chế độ đầu ra — cùng luật biên tập, khác cái được in và cái được ghi xuống đĩa."""

    def test_skill_makes_the_caller_pick_a_mode(self):
        text = skill_text()
        self.assertIn("references/06-output-modes.md", text)
        for mode in ("dán-text", "file", "nhúng-trong-task"):
            with self.subTest(mode=mode):
                self.assertIn(mode, text, f"SKILL.md phải nêu chế độ {mode}")

    def test_paste_mode_returns_tells_by_sentence_id_then_the_text_then_the_diff(self):
        text = reference_text("06-output-modes.md")
        self.assertIn("sentence_id", text)
        self.assertIn("polish.diff.json", text)
        self.assertIn("Bản đã sửa", text)

    def test_file_mode_never_touches_code_numbers_or_tables(self):
        flat = " ".join(reference_text("06-output-modes.md").split())
        self.assertIn("Tuyệt đối không đụng", flat)
        for protected in ("code block", "bảng", "frontmatter"):
            with self.subTest(protected=protected):
                self.assertIn(protected, flat)

    def test_embedded_mode_returns_only_the_final_text(self):
        flat = " ".join(reference_text("06-output-modes.md").split())
        self.assertIn("Chỉ trả bản cuối", flat)
        self.assertIn("Không diễn giải", flat)
        self.assertIn(
            "vẫn phải sinh",
            flat,
            "im lặng với người đọc không có nghĩa là im lặng với sổ ghi",
        )

    def test_every_mode_still_writes_the_diff(self):
        self.assertIn("cả ba đều sinh diff", skill_text())


class AdHocVoiceMatchingTests(unittest.TestCase):
    """Không có writer profile: 1–2 bài mẫu tại lượt vẫn dùng được, nhưng phải khai đúng."""

    def test_reference_links_to_profile_lookup_and_shows_a_runnable_builder_command(self):
        path = REFERENCES / "06-output-modes.md"
        text = reference_text(path.name)
        lookup = re.search(r"\]\(([^)]+03-knowledge-bridge\.md)\)", text)
        self.assertIsNotNone(lookup, "Thiếu liên kết tới thứ tự tra hồ sơ của trục 1")
        self.assertEqual(
            (path.parent / lookup[1]).resolve(),
            ROOT / "skills/01-context-architect/references/03-knowledge-bridge.md",
        )
        self.assertTrue((path.parent / lookup[1]).is_file())

        example = re.search(r'`(python "<gốc_plugin>/shared/scripts/profile_build\.py" [^`]+)`', text)
        self.assertIsNotNone(example, "Thiếu lệnh dựng hồ sơ tính từ gốc plugin")
        _, script, *options = shlex.split(example[1])
        self.assertTrue((ROOT / script.removeprefix("<gốc_plugin>/")).is_file())
        flags = dict(zip(options[::2], options[1::2], strict=True))
        self.assertTrue(flags.get("--writer"))
        self.assertTrue(flags.get("--samples-dir"))

    def test_reference_treats_ad_hoc_samples_as_a_draft_profile(self):
        flat = " ".join(reference_text("06-output-modes.md").split())
        self.assertIn("status: draft", flat)
        self.assertIn("không ép", flat)
        self.assertIn("fingerprint", flat)

    def test_reference_fixes_the_exact_profile_used_declaration(self):
        flat = " ".join(reference_text("06-output-modes.md").split())
        self.assertIn("ad-hoc (n bài, chưa xác nhận chính chủ)", flat)
        self.assertIn(
            "polish.diff.json",
            flat,
            "khai báo ad-hoc phải nằm trong sổ ghi, không chỉ trong lời nói",
        )

    def test_ad_hoc_samples_cannot_lower_a_forensic_finding(self):
        flat = " ".join(reference_text("06-output-modes.md").split())
        self.assertIn("không** được dùng để hạ finding", flat)

    def test_two_turn_process_also_mentions_the_ad_hoc_path(self):
        flat = " ".join(reference_text("01-two-pass-process.md").split())
        self.assertIn("ad-hoc", flat)
        self.assertIn("06-output-modes.md", flat)


class SystematicIdentificationTests(unittest.TestCase):
    """Bước 1 của quy trình chuẩn là NHẬN DIỆN theo danh mục, không phải sửa."""

    def test_reference_lists_the_four_steps_in_order(self):
        flat = " ".join(reference_text("01-two-pass-process.md").split())
        self.assertIn("bốn bước", flat)
        for step in (
            "Nhận diện theo danh mục",
            "Sửa, giữ nguyên sự kiện",
            "Tự kiểm hai câu hỏi",
            "Chốt bản cuối",
        ):
            with self.subTest(step=step):
                self.assertIn(step, flat)

    def test_identification_happens_before_any_edit(self):
        flat = " ".join(reference_text("01-two-pass-process.md").split())
        self.assertIn("TRƯỚC khi sửa", flat)
        self.assertIn("vi_counterexample", flat)
        self.assertIn("genre_baseline", flat)

    def test_identification_is_a_map_not_a_todo_list(self):
        """Nhận diện trọn bài KHÔNG biến danh mục thành danh sách việc phải gạch."""
        flat = " ".join(reference_text("01-two-pass-process.md").split())
        self.assertIn("bản đồ, không phải danh sách việc", flat)

    def test_skill_puts_identification_before_the_first_pass(self):
        text = skill_text()
        self.assertLess(
            text.index("Nhận diện trọn bài"),
            text.index("Lượt một"),
            "SKILL.md phải đặt bước nhận diện TRƯỚC lượt một",
        )


class SpellingReferenceTests(unittest.TestCase):
    def test_spelling_reference_records_the_copyleft_finding_and_refuses_to_vendor(self):
        text = reference_text("05-spelling.md")
        self.assertIn("GPLv2", text)
        self.assertIn("không vendor", text.lower())
        self.assertIn("tự cài", text)

    def test_spelling_reference_refuses_typos_as_an_authorship_signal(self):
        text = reference_text("05-spelling.md")
        self.assertIn("nói về **người gõ**", text)


class KeptWordingTests(unittest.TestCase):
    def test_skill_keeps_spelling_optional_and_self_installed(self):
        self.assertIn("[Chính tả](references/05-spelling.md): tuỳ chọn, tự cài.", skill_text())

    def test_vision_forbids_sprinkling(self):
        self.assertIn(
            "**Thuần Việt hóa:** Ưu tiên từ và nhịp câu của chính tác giả; không chêm thành ngữ để bài nghe giống "
            "người viết.",
            (ROOT / "docs/VISION.md").read_text(encoding="utf-8"),
        )


class ExcludedPatternTests(unittest.TestCase):
    """Lý do loại chỉ ở dữ liệu; tài liệu nêu tên năm mẫu và điều cấm, không chép lại bảng."""

    def test_the_registry_holds_all_five_with_a_reason(self):
        excluded = json.loads(TELLS.read_text(encoding="utf-8"))["excluded_patterns"]
        self.assertEqual(
            {item["source"]: item["name"] for item in excluded},
            {
                "studio:catalog#14": "em dash / en dash",
                "studio:catalog#15": "in đậm quá tay",
                "studio:catalog#17": "Title Case",
                "studio:catalog#19": "ngoặc kép cong",
                "studio:catalog#26": "cặp gạch nối",
            },
        )
        for item in excluded:
            with self.subTest(name=item["name"]):
                self.assertTrue(item["why"].strip())

    def test_the_reference_only_names_them_and_forbids_editing_for_them(self):
        flat = " ".join(reference_text("03-anti-overcorrection.md").split())
        self.assertIn(
            "Danh mục tell đã loại năm mẫu, lý do ở `excluded_patterns[]` của `shared/rules/vi-ai-tells.json`: "
            "**Em dash / en dash**, **Ngoặc kép cong**, **Title Case**, **mật độ in đậm**, **cặp gạch nối**. "
            "Không sửa câu nào vì các mẫu này.",
            flat,
        )
        self.assertNotIn("Vì sao loại", flat)


class TellRegistryTests(unittest.TestCase):
    """Danh mục tell mà trục 4 đọc: phải là tiếng Việt, không phải blacklist dịch."""

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(TELLS.read_text(encoding="utf-8"))

    def test_no_english_style_blacklist_leaked_into_the_examples(self):
        for entry in self.data["entries"]:
            blob = " ".join(
                str(entry.get(field) or "")
                for field in ("vi_example", "vi_counterexample", "fix", "name")
            ).lower()
            for word in ENGLISH_SLOP:
                with self.subTest(entry=entry["id"], word=word):
                    self.assertNotIn(
                        word, blob, f"{entry['id']} chứa từ tiếng Anh dịch từ blacklist: {word}"
                    )

    def test_pattern_seven_is_still_empty_and_needs_corpus(self):
        entry = next(item for item in self.data["entries"] if item["id"] == "T07")
        self.assertEqual(entry["status"], "needs_corpus")
        for field in ("vi_example", "vi_counterexample", "fix"):
            self.assertEqual(entry[field], "", f"{field} phải để rỗng cho tới khi có corpus")

    def test_rejected_english_patterns_are_still_rejected(self):
        names = " ".join(item["name"] for item in self.data["excluded_patterns"]).lower()
        self.assertIn("em dash", names)
        self.assertIn("ngoặc kép cong", names)


class ExternalTextTests(unittest.TestCase):
    """Bài ngoài (không có draft.meta.json): một luật ở skill, tài liệu chế độ, hai lệnh và script."""

    WARNING = "Bài không có `draft.meta.json`: không có bản tự khai đi kèm; bài đã qua biên tập máy."

    @staticmethod
    def flat(path):
        return " ".join((ROOT / path).read_text(encoding="utf-8").split())

    def test_skill_and_command_tie_the_record_to_draft_meta(self):
        command = self.flat("commands/04-humanize.md")
        self.assertIn("Chỉ khi có `draft.meta.json`", self.flat("skills/04-humanizer/references/06-output-modes.md"))
        self.assertEqual(command.count("(chỉ khi có `draft.meta.json`)"), 2)
        self.assertIn("và, khi có `draft.meta.json`, bản tự khai trước", command)
        self.assertEqual(self.flat("commands/deliver-docx.md").count("(khi có bản tự khai)"), 2)
        self.assertIn(self.WARNING, command)
        for needle in ("không phát `polished.provenance.json`", "chú thích cuối bài", "không bịa mã băm"):
            with self.subTest(needle=needle):
                self.assertIn(needle, command)
        self.assertIn("không xuất bản tự khai, không bịa mã băm", self.flat("skills/04-humanizer/SKILL.md"))
        self.assertIn("**bản xem trước**, không `--review`, không `--provenance`, và nói rõ bài đã qua biên tập máy",
                      self.flat("commands/deliver-docx.md"))

    def test_recipient_and_caller_are_told(self):
        for path in ("commands/04-humanize.md", "commands/deliver-docx.md"):
            with self.subTest(path=path):
                self.assertIn("Đề nghị người dùng báo lại điều này cho người nhận.", self.flat(path))
        modes = self.flat("skills/04-humanizer/references/06-output-modes.md")
        for needle in ("Bài ngoài: trả câu cảnh báo cho bên gọi trong trường dữ liệu, không bỏ qua.",
                       "Thiếu `draft.meta.json` mà thư mục ca có `context.json` hoặc `draft.md`: hỏi người dùng bài "
                       "do studio viết hay đưa từ ngoài vào.",
                       "Do studio viết thì dừng, cùng tác giả dựng lại bản tự khai, không đoán, không coi là bài ngoài.",
                       "Từ ngoài thì theo luật bài ngoài, ghi lời khai vào `source_declared.user_statement`.",
                       "trừ khi người dùng nói rõ muốn nhận `.md`",
                       "Có bản tự khai thì nó đi cùng bản giao (`--provenance`), không bỏ lại ở thư mục ca."):
            with self.subTest(needle=needle):
                self.assertIn(needle, modes)
        self.assertIn("không `--review`, không `--provenance`", self.flat("commands/deliver-docx.md"))

    def test_guides_follow_the_same_rule(self):
        vi, en = self.flat("GUIDE.vi.md"), self.flat("GUIDE.md")
        self.assertNotIn("diff cạnh nó", vi)
        self.assertNotIn("diff beside it", en)
        self.assertIn("diff ở thư mục ca", vi)
        self.assertIn("diff in the case folder", en)
        self.assertIn("`polished.provenance.json` (chỉ khi có `draft.meta.json`", vi)
        self.assertIn("`polished.provenance.json` (only when there is a `draft.meta.json`", en)

    def test_user_declared_text_with_a_record_exits_one(self):
        module = load_polish_check()
        fixture = ROOT / "tests/shared/branch_samples/polish-external.json"
        record = {"schema_version": "1.0", "genre": "essay", "stylometric_polish": True,
                  "origin": {"sentences_total": 1, "machine_pct": 100, "machine_edited_pct": 0, "human_pct": 0},
                  "model": {"name": "test"}, "draft_meta_sha256": "0" * 64}
        with tempfile.TemporaryDirectory() as tmp:
            text = Path(tmp) / "bai.md"
            text.write_text("Một câu đủ dài để không ai nhầm nó với mảnh cụt.", encoding="utf-8")
            module.provenance_path_for(text).write_text(json.dumps(record), encoding="utf-8")
            diff = Path(tmp) / "polish.diff.json"
            diff.write_bytes(fixture.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                code = module.main(["--before", str(text), "--after", str(text), "--diff", str(diff)])
            self.assertEqual(code, 1)
            warnings = str(json.loads(diff.read_text(encoding="utf-8"))["warnings"])
            self.assertIn("user_declared", warnings)
            self.assertIn("ca có `draft.meta.json` thì sửa `source_declared.how` thành `draft_meta` và giữ bản "
                          "tự khai; không có thì gỡ bản đó và nói cho người dùng.", warnings)

    def test_each_record_goes_to_its_own_file(self):
        for path in ("skills/04-humanizer/SKILL.md", "commands/04-humanize.md"):
            with self.subTest(path=path):
                text = self.flat(path)
                self.assertIn("`review-manifest.json`", text)
                self.assertIn("`polish.diff.json`", text)
                self.assertNotIn("Ghi `inventory`", text)

    def test_external_text_exits_one_and_says_why(self):
        module = load_polish_check()
        fixture = ROOT / "tests/shared/branch_samples/polish-external.json"
        with tempfile.TemporaryDirectory() as tmp:
            text = Path(tmp) / "bai.md"
            text.write_text("Một câu đủ dài để không ai nhầm nó với mảnh cụt.", encoding="utf-8")
            diff = Path(tmp) / "polish.diff.json"
            diff.write_bytes(fixture.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()):
                code = module.main(["--before", str(text), "--after", str(text), "--diff", str(diff)])
            self.assertEqual(code, 1)
            warnings = json.loads(diff.read_text(encoding="utf-8"))["warnings"]
            self.assertIn(self.WARNING, warnings)
            joined = " ".join(str(w) for w in warnings)
            self.assertIn("Không có bản tự khai", joined)
            self.assertIn("Bài ngoài không có `draft.meta.json` thì không xuất file này", joined)
            self.assertEqual(list(Path(tmp).glob("*.provenance.json")), [])


class PolishCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_polish_check()

    def test_facts_added_is_fail_closed(self):
        problems = self.module.check_facts({"facts_added": ["48% học sinh"], "facts_removed": []})
        self.assertTrue(problems)
        self.assertIn("facts_added", problems[0])

    def test_facts_removed_is_fail_closed(self):
        problems = self.module.check_facts({"facts_added": [], "facts_removed": ["(OECD, 2023)"]})
        self.assertTrue(problems)

    def test_missing_facts_fields_are_fail_closed_too(self):
        self.assertTrue(self.module.check_facts({}))

    def test_empty_facts_pass(self):
        self.assertEqual(self.module.check_facts({"facts_added": [], "facts_removed": []}), [])

    def test_cli_returns_the_fail_closed_exit_code(self):
        text = "Đây là một câu đủ dài để bộ tách câu giữ lại. " * 12
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            (tmpdir / "before.md").write_text(text, encoding="utf-8")
            (tmpdir / "after.md").write_text(text, encoding="utf-8")
            diff = {
                "schema_version": "1.0",
                "genre": "essay",
                "source_declared": {"how": "user_declared", "user_statement": "Bài của tôi."},
                "edits": [],
                "facts_added": ["một con số mới"],
                "facts_removed": [],
                "counters_before": {},
                "counters_after": {},
                "metadata": {"stylometric_polish": True, "forensics_score_seen": False},
            }
            (tmpdir / "polish.diff.json").write_text(
                json.dumps(diff, ensure_ascii=False), encoding="utf-8"
            )
            with contextlib.redirect_stdout(io.StringIO()):
                code = self.module.main(
                    [
                        "--before", str(tmpdir / "before.md"),
                        "--after", str(tmpdir / "after.md"),
                        "--genre", "essay",
                        "--diff", str(tmpdir / "polish.diff.json"),
                    ]
                )
            self.assertEqual(code, self.module.EXIT_FAIL)
            written = json.loads((tmpdir / "polish.diff.json").read_text(encoding="utf-8"))
            self.assertTrue(written["counters_before"], "counters_before phải được ghi vào diff")
            self.assertTrue(written["counters_after"], "counters_after phải được ghi vào diff")

    def test_baseline_is_read_from_the_tell_registry_before_reporting_counters(self):
        """Thể loại VN có genre_baseline: NOMINAL và TEMPLATES không phải chỗ phải sửa."""
        baseline = self.module.baseline_counters("internship-report")
        self.assertIn("NOMINAL", baseline)
        self.assertIn("T13", baseline["NOMINAL"])
        self.assertIn("TEMPLATES", baseline)

    def test_genre_without_baseline_gets_no_label_from_the_registry(self):
        self.assertEqual(self.module.baseline_counters("essay"), {})
        self.assertEqual(self.module.baseline_counters(""), {})

    def test_section_five_is_the_second_baseline_source(self):
        """Hai nguồn baseline, hợp nhất bằng phép HỢP — §5 vẫn phải sống sau khi thống nhất slug.

        Phase 1b đã thêm `research` vào `genre_baseline` của T13, nên nguồn thứ nhất
        (danh mục tell) từ nay cũng biết cột NOMINAL là baseline của bài nghiên cứu.
        Nguồn thứ hai không vì thế mà thừa: §5 của `research.md` khai những tín hiệu
        KHÔNG ứng với mục tell nào có cột counter — cấu trúc IMRAD lặp lại và cụm quy
        ước mở đầu — nên chỉ đọc danh mục tell là bỏ mất cột TEMPLATES.
        """
        signals = self.module.genre_normal_signals("research")
        self.assertTrue(signals)
        from_signals = self.module.baseline_from_signals(signals)
        self.assertIn("NOMINAL", from_signals)
        self.assertIn("TEMPLATES", from_signals)
        from_registry = self.module.baseline_counters("research")
        self.assertIn("NOMINAL", from_registry, "Phase 1b: T13 phải khai research")
        self.assertNotIn(
            "TEMPLATES",
            from_registry,
            "Nếu danh mục tell đã phủ cả TEMPLATES thì test này phải được viết lại, "
            "không phải xoá: điểm cần khoá là §5 vẫn được đọc",
        )

    def test_section_five_signals_are_exactly_the_yaml_list(self):
        genres = ROOT / "shared/genres"
        slugs = sorted(path.stem for path in genres.glob("*.md") if path.stem != "_schema")
        self.assertEqual(len(slugs), 10)
        for slug in slugs:
            text = (genres / f"{slug}.md").read_text(encoding="utf-8")
            section = text[re.search(r"(?m)^## 5\.", text).end():]
            block = re.search(r"(?ms)^```yaml\n(.*?)^```", section).group(1)
            expected = len(yaml.safe_load(block)["genre_baseline"]["normal_signals"])
            with self.subTest(genre=slug, newline="LF"):
                self.assertEqual(len(self.module.genre_normal_signals(slug)), expected)
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / f"{slug}.md").write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
                with self.subTest(genre=slug, newline="CRLF"):
                    self.assertEqual(len(self.module.genre_normal_signals(slug, Path(folder))), expected)

    def test_missing_genre_profile_is_reported_as_unknown_not_as_no_baseline(self):
        self.assertIsNone(self.module.genre_normal_signals("khong-co-the-loai-nay"))

    def test_counter_rows_label_baseline_columns(self):
        before = {
            "G1_khuon_hinh_thuc": {"template_repeats": {}, "sentence_len": {"cv": 0.5}},
            "G2_tu_vung": {"nominalisation": {"per_1000_syllables": 7.0}, "english_gloss": {}},
        }
        rows = self.module.counter_rows(
            before, before, {"NOMINAL": ["T13"]}, {"TEMPLATES": ["một tín hiệu §5"]}
        )
        by_column = {row["column"]: row for row in rows}
        self.assertTrue(by_column["NOMINAL"]["baseline_the_loai"])
        self.assertTrue(by_column["TEMPLATES"]["baseline_the_loai"])
        self.assertFalse(by_column["SENTENCE_CV"]["baseline_the_loai"])
        rendered = self.module.render(rows, [], [], [])
        self.assertIn("baseline thể loại", rendered)
        self.assertIn("KHÔNG phải chỗ phải sửa", rendered)

    def test_essay_gets_no_templates_baseline_label(self):
        """§5 của essay khai CỤM CHUYỂN ĐOẠN là bình thường; cột TEMPLATES đếm KHUÔN CÂU GHÉP ĐÔI.

        Hai thứ khác nhau. Dán nhãn "baseline thể loại" lên TEMPLATES của bài luận là bảo người sửa
        bỏ qua đúng cột đang đo thứ mà `essay.md` §2 CẤM sinh ra. Nguồn: cổng Phase 5.
        """
        from_signals = self.module.baseline_from_signals(self.module.genre_normal_signals("essay"))
        self.assertNotIn("TEMPLATES", from_signals)
        self.assertEqual({}, self.module.baseline_counters("essay"))
        rows = self.module.counter_rows({}, {}, self.module.baseline_counters("essay"), from_signals)
        by_column = {row["column"]: row for row in rows}
        self.assertFalse(by_column["TEMPLATES"]["baseline_the_loai"])

    def test_a_section_five_signal_that_names_a_tell_maps_explicitly(self):
        """Đường tường minh: §5 nêu mã tell thì không phải dò từ khoá nữa."""
        mapped = self.module.baseline_from_signals(
            ["Bộ ba danh từ song hành trong câu tổng kết (T10): phép tu từ được dạy"]
        )
        self.assertIn("TEMPLATES", mapped)
        self.assertEqual(
            {}, self.module.baseline_from_signals(["Một tín hiệu không nói về cột nào cả"])
        )

    def test_missing_provenance_sidecar_is_a_warning_not_a_silent_pass(self):
        """Ranh giới đạo đức của trục 4 phải quan sát được TỪ BẢN GIAO, không chỉ từ thư mục ca."""
        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / "polished.md"
            after.write_text("Một câu đủ dài để không ai nhầm nó với mảnh cụt.", encoding="utf-8")
            warnings = self.module.check_provenance(after, after.read_text(encoding="utf-8"))
            self.assertTrue(warnings)
            self.assertIn("polished.provenance.json", warnings[0])

    def test_provenance_sidecar_next_to_the_delivered_file_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / "polished.md"
            after.write_text("Một câu đủ dài để không ai nhầm nó với mảnh cụt.", encoding="utf-8")
            sidecar = {
                "schema_version": "1.0",
                "genre": "essay",
                "origin": {
                    "sentences_total": 1,
                    "machine_pct": 100.0,
                    "machine_edited_pct": 0.0,
                    "human_pct": 0.0,
                },
                "model": {"name": "test"},
                "stylometric_polish": True,
                "draft_meta_sha256": "0" * 64,
            }
            self.module.provenance_path_for(after).write_text(
                json.dumps(sidecar, ensure_ascii=False), encoding="utf-8"
            )
            self.assertEqual(
                [], self.module.check_provenance(after, after.read_text(encoding="utf-8"))
            )

    def test_an_html_comment_footer_counts_as_provenance_too(self):
        """Người dùng được chọn footer thay sidecar; điều bắt buộc là bản giao MANG bản tự khai."""
        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / "polished.md"
            payload = {
                "schema_version": "1.0",
                "genre": "essay",
                "origin": {
                    "sentences_total": 1,
                    "machine_pct": 100.0,
                    "machine_edited_pct": 0.0,
                    "human_pct": 0.0,
                },
                "model": {"name": "test"},
                "stylometric_polish": True,
                "draft_meta_sha256": "0" * 64,
            }
            body = "Một câu đủ dài để không ai nhầm nó với mảnh cụt."
            footer = "<!-- provenance: " + json.dumps(payload, ensure_ascii=False) + " -->"
            after.write_text(body + chr(10) + chr(10) + footer, encoding="utf-8")
            text = after.read_text(encoding="utf-8")
            data, source = self.module.load_provenance(after, text)
            self.assertEqual(source, "footer")
            self.assertEqual([], self.module.check_provenance(after, text))

    def test_provenance_that_lies_about_polishing_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / "polished.md"
            after.write_text("Một câu đủ dài để không ai nhầm nó với mảnh cụt.", encoding="utf-8")
            self.module.provenance_path_for(after).write_text(
                json.dumps({"schema_version": "1.0", "stylometric_polish": False}),
                encoding="utf-8",
            )
            warnings = self.module.check_provenance(after, after.read_text(encoding="utf-8"))
            self.assertTrue(any("stylometric_polish" in item for item in warnings))

    def test_route_to_warnings_survive_the_merge(self):
        """Cảnh báo dạng object là việc trục 4 CỐ Ý KHÔNG LÀM — gộp kiểu cũ sẽ làm rơi nó."""
        routed = {
            "message": "must_fix F2 đòi hạ mức khẳng định — việc của vòng viết lại.",
            "route_to": "02-cowriter:round2",
        }
        merged = self.module.merge_warnings([routed, "b"], ["a", "b"])
        self.assertIn(routed, merged)
        self.assertEqual(["a", "b"], [item for item in merged if isinstance(item, str)])

    def test_burstiness_warning_fires_on_a_sharp_cv_jump(self):
        before = {"G1_khuon_hinh_thuc": {"sentence_len": {"cv": 0.40}}}
        after = {"G1_khuon_hinh_thuc": {"sentence_len": {"cv": 0.62}}}
        warnings = self.module.check_burstiness(before, after)
        self.assertTrue(warnings)
        self.assertIn("burstiness", warnings[0])

    def test_burstiness_warning_stays_quiet_on_a_normal_edit(self):
        before = {"G1_khuon_hinh_thuc": {"sentence_len": {"cv": 0.763}}}
        after = {"G1_khuon_hinh_thuc": {"sentence_len": {"cv": 0.761}}}
        self.assertEqual(self.module.check_burstiness(before, after), [])

    def test_short_sentence_ratio_jump_is_its_own_warning(self):
        same = {"G1_khuon_hinh_thuc": {"sentence_len": {"cv": 0.5}}}
        warnings = self.module.check_burstiness(same, same, 0.20, 0.38)
        self.assertTrue(warnings)
        self.assertIn("âm tiết", warnings[0])

    def test_metadata_warnings_cover_the_three_ethical_flags(self):
        warnings = " ".join(
            self.module.check_metadata({"metadata": {"stylometric_polish": False,
                                                     "forensics_score_seen": True}})
        )
        self.assertIn("stylometric_polish", warnings)
        self.assertIn("forensics_score_seen", warnings)
        self.assertIn("source_declared", warnings)

    def test_script_calls_no_model(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for forbidden in ("anthropic", "openai", "requests.post", "urllib.request"):
            self.assertNotIn(forbidden, source, f"Cổng 0-token không được gọi mạng: {forbidden}")


class NewTokenTests(unittest.TestCase):
    """So tập token số và tên viết hoa — cổng Phase 3, Fable 30/08, rủi ro số 4.

    `facts_added` rỗng KHÔNG chứng minh được là không có fact mới, vì trường ấy do chính người
    vừa sửa khai. Phép so dưới đây không tin lời khai; nó đọc thẳng hai bản văn.
    """

    @classmethod
    def setUpClass(cls):
        cls.module = load_polish_check()

    def test_a_fabricated_number_shows_up_as_a_new_token(self):
        before = "Nhà trường đã tập huấn cho giáo viên trong năm 2023."
        after = (
            "Nhà trường đã tập huấn cho giáo viên trong năm 2023. "
            "Khảo sát nội bộ cho thấy 63,5% giáo viên đã dự đủ ba buổi."
        )
        found = self.module.new_tokens(before, after)
        self.assertIn("63,5%", found["numbers"])

    def test_a_fabricated_organisation_shows_up_as_a_new_name(self):
        before = "Nhà trường đã tập huấn cho giáo viên trong năm 2023."
        after = (
            "Nhà trường đã tập huấn cho giáo viên trong năm 2023, "
            "theo báo cáo của Viện Khoa học Giáo dục."
        )
        found = self.module.new_tokens(before, after)
        self.assertIn("Viện", found["names"])

    def test_an_untouched_text_reports_nothing(self):
        text = "Tổ chuyên môn họp ngày 12/9. Cô Hoa báo cáo 24 tiết dự giờ trong học kỳ."
        self.assertEqual(
            self.module.new_tokens(text, text), {"numbers": [], "names": []}
        )

    def test_reformatting_a_number_is_not_a_new_fact(self):
        """`1.000` -> `1000` là sửa cách trình bày, không phải thêm số liệu."""
        before = "Trường có 1.000 học sinh và 0,5 suất ăn dự phòng mỗi lớp."
        after = "Trường có 1000 học sinh. Mỗi lớp có 0.5 suất ăn dự phòng."
        self.assertEqual(self.module.new_tokens(before, after)["numbers"], [])

    def assert_number_pairs(self, pairs, warns):
        for before, after in pairs:
            with self.subTest(before=before, after=after):
                found = self.module.new_tokens(f"Có {before} đơn vị.", f"Có {after} đơn vị.")
                self.assertEqual(bool(found["numbers"]), warns, found["numbers"])

    def test_a_changed_value_is_reported(self):
        self.assert_number_pairs([
            ("1,5", "15"), ("0,125", "125"), ("0.125", "125"), ("1,5%", "15%"), ("2,75", "275"),
            ("1.000", "1,000"), ("1,000", "1.000"), ("1,000", "1000"), ("1,000", "1"), ("1,500", "1,5"),
            ("1.500", "1,5"), ("1.234,5", "12345"), ("20.11.2017", "20112017"), ("5%", "5"),
            ("1.10", "1.1"), ("2.10", "2.1"), ("3.0", "3"),
        ], warns=True)

    def test_three_digits_after_the_last_of_two_separator_kinds_stay_ambiguous(self):
        """`1.500,000` đọc được hai cách (một nghìn năm trăm, hoặc một triệu rưỡi kiểu gõ lẫn): thà báo thừa."""
        self.assert_number_pairs([
            ("1.500,000", "1.500"), ("1,500.000", "1.500"), ("1.500.000,000", "1.500.000"),
            ("1.234,567", "1234567"), ("1234.567", "1234567"),
        ], warns=True)

    def test_three_digits_after_a_single_mark_behind_a_long_head_stay_ambiguous(self):
        """`1500,000`: phần lẻ ba chữ số hay một nhóm nghìn gõ thiếu dấu? Đọc được hai cách."""
        self.assert_number_pairs([("1500,000", "1500")], warns=True)
        self.assert_number_pairs([("1500,50", "1500,5")], warns=False)
        for kept in ("1500,000", "1500.000", "12500,500"):
            with self.subTest(kept=kept):
                self.assertEqual(self.module._normalise_number(kept), kept)

    def test_only_the_spelling_of_a_number_changed(self):
        self.assert_number_pairs([
            ("1.000", "1000"), ("1,5", "1.5"), ("1,50", "1,5"), ("0,5", "0.5"), ("0,500", "0,5"),
            ("1.234.567", "1234567"), ("1,234,567", "1.234.567"), ("1.234,5", "1,234.5"),
            ("12/9", "12/9"), ("63,5%", "63.5%"),
        ], warns=False)

    def test_over_reporting_that_is_accepted_on_purpose(self):
        """Giá trị không đổi mà vẫn báo: cái giá để không bỏ lọt `1.10` → `1.1`. Đừng «sửa»."""
        self.assert_number_pairs([("0.50", "0.5"), ("1,50", "1.50")], warns=True)

    def test_each_rule_of_the_normal_form(self):
        same = (
            ("1.000", "1000"), ("1.234.567", "1234567"), ("1,234,567", "1.234.567"),
            ("1,5", "1.5"), ("1,50", "1.5"), ("0,1250", "0.125"), ("1.234,5", "1,234.5"),
            ("1.234,5", "1,234.50"), ("1.000/2,50", "1000/2,5"), ("1.000%", "1000%"),
        )
        different = (
            ("1,000", "1.000"), ("1,000", "1000"), ("1,000", "1"), ("1.10", "1.1"), ("3.0", "3"),
            ("0,125", "125"), ("12/9", "129"),
        )
        normal = self.module._normalise_number
        for left, right in same:
            with self.subTest(same=(left, right)):
                self.assertEqual(normal(left), normal(right))
        for left, right in different:
            with self.subTest(different=(left, right)):
                self.assertNotEqual(normal(left), normal(right))
        for not_a_number in ("20.11.2017", "1.2.3", "1,000,5", "12.34,5"):
            with self.subTest(kept=not_a_number):
                self.assertEqual(normal(not_a_number), not_a_number)

    def test_second_review_ambiguous_spelling_and_normalised_value_have_distinct_keys(self):
        self.assert_number_pairs([
            ("1234.567", "1234,5670"), ("1234,5670", "1234.567"),
            ("1500.125", "1.500,1250"), ("1.500,1250", "1500.125"),
        ], warns=True)
        self.assert_number_pairs([("1234.567", "1234.567"), ("1500.125", "1500.125")], warns=False)

    def test_an_ambiguous_number_warning_asks_for_a_human(self):
        warnings = self.module.check_new_tokens("Có 1,000 đơn vị.", "Có 1.000 đơn vị.")
        self.assertEqual(len(warnings), 1)
        self.assertIn("đưa vào `facts_added` và dừng", warnings[0])
        self.assertTrue(warnings[0].endswith(
            "Số có thể vẫn nằm ở bản trước dưới cách viết khác: `1,000` đọc được hai cách (một nghìn "
            "hoặc một phẩy không), còn `0.50` và `0.5` được coi là khác nhau; giá trị không đổi thì cần "
            "người xác nhận rồi mới đi tiếp."
        ), warnings[0])

    def test_splitting_a_sentence_does_not_invent_a_name(self):
        """Tách câu đẩy một từ lên đầu câu; tiếng Việt viết hoa đầu câu nên đó không phải tên mới."""
        before = "Cô Hoa dạy lớp 6A và thầy Nam dạy lớp 6B trong học kỳ này."
        after = "Cô Hoa dạy lớp 6A. Thầy Nam dạy lớp 6B trong học kỳ này."
        self.assertEqual(self.module.new_tokens(before, after)["names"], [])

    def test_a_new_sentence_initial_capital_is_not_reported(self):
        """Ngưỡng thấp có chủ ý: đầu câu là vùng mù, đổi lại là không báo oan mỗi lần tách câu."""
        before = "Kết quả cho thấy tỷ lệ đạt tăng."
        after = "Kết quả cho thấy tỷ lệ đạt tăng. Nhiều lớp giữ được nhịp học."
        self.assertEqual(self.module.new_tokens(before, after)["names"], [])

    def test_an_acronym_counts_even_at_the_start_of_a_sentence(self):
        before = "Báo cáo nêu kết quả kiểm tra giữa kỳ."
        after = "Báo cáo nêu kết quả kiểm tra giữa kỳ. OECD xếp Việt Nam ở nhóm giữa."
        self.assertIn("OECD", self.module.new_tokens(before, after)["names"])

    def test_a_name_already_present_anywhere_before_is_not_new(self):
        """Tên đứng đầu câu ở bản trước vẫn tính là đã có — nếu không thì mỗi lần gộp câu là một báo oan."""
        before = "Hoa phụ trách lớp 6A. Tổ đã họp xong."
        after = "Tổ đã họp xong, cô Hoa phụ trách lớp 6A."
        self.assertEqual(self.module.new_tokens(before, after)["names"], [])

    def test_the_warning_lists_the_offending_tokens(self):
        before = "Tổ chuyên môn họp ngày 12/9."
        after = "Tổ chuyên môn họp ngày 12/9. Sở Giáo dục yêu cầu nộp trước 30/9."
        warnings = self.module.check_new_tokens(before, after)
        joined = " ".join(warnings)
        self.assertIn("30/9", joined)
        self.assertIn("Giáo", joined)
        self.assertIn("facts_added", joined)

    def test_no_warning_when_nothing_new_appeared(self):
        text = "Tổ chuyên môn họp ngày 12/9. Cô Hoa báo cáo 24 tiết dự giờ."
        self.assertEqual(self.module.check_new_tokens(text, text), [])

    def test_cli_warns_with_exit_code_one_on_a_fabricated_fact(self):
        base = "Nhà trường tổ chức tập huấn cho giáo viên trong năm học vừa qua. " * 8
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            (tmpdir / "before.md").write_text(base, encoding="utf-8")
            (tmpdir / "after.md").write_text(
                base + "Khảo sát của Viện Khoa học Giáo dục cho thấy 63,5% giáo viên đã dự đủ.",
                encoding="utf-8",
            )
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = self.module.main(
                    [
                        "--before", str(tmpdir / "before.md"),
                        "--after", str(tmpdir / "after.md"),
                        "--genre", "essay",
                    ]
                )
            self.assertEqual(code, self.module.EXIT_WARN)
            output = buffer.getvalue()
            self.assertIn("63,5%", output)
            self.assertIn("Viện", output)


class NumberEditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_polish_check()

    def run_check(self, before, after, edits=None, *, diff_overrides=None):
        # Giữ độ dài bài ổn định để các phép đo khác không ảnh hưởng ca so số.
        tail = " Các kho đều được kiểm tra và bàn giao đầy đủ mỗi ngày." * 32
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            folder = Path(tmp)
            original, revised = folder / "before.md", folder / "after.md"
            original.write_text(before + tail, encoding="utf-8")
            revised.write_text(after + tail, encoding="utf-8")
            self.module.provenance_path_for(revised).write_text(json.dumps({
                "schema_version": "1.0", "genre": "essay", "origin": {}, "model": {},
                "stylometric_polish": True, "draft_meta_sha256": "0" * 64,
            }), encoding="utf-8")
            args = ["--before", str(original), "--after", str(revised)]
            if edits is not None:
                diff = folder / "polish.diff.json"
                diff.write_text(json.dumps({
                    "edits": [
                        {"location": {"sentence_id": f"S{index}"}, "before": old, "after": new,
                         "reason": "Ca kiểm số.", "tell_id": None, "meaning": "unchanged"}
                        for index, (old, new) in enumerate(edits, start=1)
                    ],
                    "facts_added": [], "facts_removed": [],
                    "metadata": {"stylometric_polish": True, "forensics_score_seen": False},
                    "source_declared": {"how": "draft_meta"},
                    **(diff_overrides or {}),
                }), encoding="utf-8")
                args.extend(["--diff", str(diff)])
            buffer = io.StringIO()
            # Máy trần không có underthesea nên có thêm đúng một cảnh báo về bộ tách từ, không thuộc phép so số.
            check_flags = self.module.check_flags
            with contextlib.redirect_stdout(buffer), mock.patch.object(
                    self.module, "check_flags",
                    lambda after: [flag for flag in check_flags(after) if "tokenizer=syllable" not in flag]):
                code = self.module.main(args)
            output = buffer.getvalue()
            if edits is not None:
                measured = json.loads(diff.read_text(encoding="utf-8"))["measured_warnings"]
                self.assertEqual(measured, [line.removeprefix("[CẢNH BÁO] ") for line in output.splitlines()
                                            if line.startswith("[CẢNH BÁO] ")])
            return code, output

    def test_existing_number_added_in_one_edit(self):
        old, new = "Kho thứ nhất còn 1,5 tấn hàng.", "Kho thứ nhất còn 15 tấn hàng."
        rest = " Kho thứ hai còn 15 tấn hàng."
        code, output = self.run_check(old + rest, new + rest, [(old, new)])
        self.assertEqual(code, 1)
        self.assertIn("Nhát 1 (S1) có số mới: 15.", output)
        self.assertIn("số 15: 1 → 2 lần", output)

    def test_existing_number_increases_with_missing_edit_or_diff(self):
        old = "Kho thứ nhất còn 1,5 tấn hàng. Kho thứ hai còn 15 tấn hàng."
        new = "Kho thứ nhất còn 15 tấn hàng. Kho thứ hai còn 15 tấn hàng."
        for edits in ([], None):
            with self.subTest(edits=edits):
                code, output = self.run_check(old, new, edits)
                self.assertEqual(code, 1)
                self.assertIn("số 15: 1 → 2 lần", output)
                self.assertNotIn("Nhát 1", output)

    def test_merging_repeated_number_does_not_warn(self):
        old = "Kho thứ nhất còn 15 tấn hàng. Kho thứ hai cũng còn 15 tấn hàng."
        new = "Hai kho trên đều còn đúng 15 tấn hàng."
        code, output = self.run_check(old, new, [(old, new)])
        self.assertEqual(code, 0, output)
        self.assertIn("Đã so số theo sổ nhát sửa.", output)

    def test_swapping_numbers_in_two_edits_warns_on_both(self):
        first = ("Kho thứ nhất còn 12 tấn hàng.", "Kho thứ nhất còn 15 tấn hàng.")
        second = ("Kho thứ hai còn 15 tấn hàng.", "Kho thứ hai còn 12 tấn hàng.")
        code, output = self.run_check(f"{first[0]} {second[0]}", f"{first[1]} {second[1]}", [first, second])
        self.assertEqual(code, 1)
        self.assertIn("Nhát 1 (S1) có số mới: 15.", output)
        self.assertIn("Nhát 2 (S2) có số mới: 12.", output)
        self.assertNotIn("tăng số lần", output)

    def test_swapping_within_one_edit_or_without_diff_stays_quiet(self):
        old = "Kho thứ nhất còn 12 tấn hàng. Kho thứ hai còn 15 tấn hàng."
        new = "Kho thứ nhất còn 15 tấn hàng. Kho thứ hai còn 12 tấn hàng."
        for edits, notice in (([(old, new)], "Đã so số theo sổ nhát sửa."),
                              (None, "Chưa so số theo nhát vì không kèm --diff.")):
            with self.subTest(edits=edits):
                code, output = self.run_check(old, new, edits)
                self.assertEqual(code, 0, output)
                self.assertIn(notice, output)

    def test_multiple_increases_share_one_warning_using_comparison_keys(self):
        old = "Báo cáo ghi mức 1.000, mức 1,50 và mức 7 theo thứ tự."
        new = "Báo cáo ghi mức 1.000, mức 1,50, mức 1000 và mức 1.5 theo thứ tự."
        code, output = self.run_check(old, new)
        self.assertEqual(code, 1)
        lines = [line for line in output.splitlines() if "tăng số lần" in line]
        self.assertEqual(len(lines), 1, output)
        for value in ("số 1.000: 1 → 2 lần", "số 1,50: 1 → 2 lần"):
            self.assertIn(value, lines[0])
        self.assertNotIn("số 7:", lines[0])

    def test_no_diff_reports_no_edit_comparison_and_keeps_new_number_warning(self):
        old = "Kho thứ nhất còn 12 tấn hàng và 7 kiện."
        new = "Kho thứ nhất còn 15 tấn hàng và 15 kiện."
        code, output = self.run_check(old, new)
        self.assertEqual(code, 1)
        self.assertIn("Chưa so số theo nhát vì không kèm --diff.", output)
        self.assertEqual(output.count("[CẢNH BÁO]"), 1, output)
        self.assertIn("Bản sau có 1 token SỐ không có ở bản trước: 15.", output)

    def test_globally_new_number_gets_one_warning_with_its_edit_location(self):
        old, new = "Kho thứ nhất còn 12 tấn hàng.", "Kho thứ nhất còn 15 tấn hàng."
        code, output = self.run_check(old, new, [(old, new)])
        self.assertEqual(code, 1)
        self.assertEqual(output.count("[CẢNH BÁO]"), 1, output)
        self.assertIn("Bản sau có 1 token SỐ không có ở bản trước: 15.", output)
        self.assertIn("Nhát 1 (S1) có số mới: 15.", output)

    def test_malformed_edits_warn_without_masking_fact_errors(self):
        old, new = "Kho thứ nhất còn 12 tấn hàng.", "Kho thứ nhất còn 15 tấn hàng."
        valid = {"location": {"sentence_id": "S1"}, "before": old, "after": new}
        for edit in (dict(valid, location="P1"), "không phải đối tượng",
                     dict(valid, before=12), dict(valid, after=15)):
            for field in (None, "facts_added", "facts_removed"):
                with self.subTest(edit=edit, field=field):
                    diff = {"edits": [edit]}
                    if field:
                        diff[field] = ["Dữ kiện đổi."]
                    code, output = self.run_check(old, new, [], diff_overrides=diff)
                    self.assertEqual(code, 2 if field else 1, output)
                    if field:
                        self.assertIn(f"[FAIL-CLOSED] `{field}` khác rỗng", output)
                    self.assertIn("[CẢNH BÁO] Nhát 1 không so được", output)
                    self.assertIn("Chưa so số theo nhát vì sổ hỏng.", output)
                    self.assertNotIn("Đã so số theo sổ nhát sửa.", output)

    def test_partly_malformed_log_keeps_indices_and_compares_valid_edits(self):
        old, new = "Kho thứ nhất còn 12 tấn hàng.", "Kho thứ nhất còn 15 tấn hàng."
        edits = [None, {"location": {"sentence_id": "S2"}, "before": old, "after": new}]
        code, output = self.run_check(old, new, [], diff_overrides={"edits": edits})
        self.assertEqual(code, 1, output)
        self.assertIn("[CẢNH BÁO] Nhát 1 không so được", output)
        self.assertIn("Nhát 2 (S2) có số mới: 15.", output)
        self.assertIn("Đã so số theo sổ nhát sửa. Đã so 1/2 nhát.", output)

    def test_empty_or_invalid_edit_list_reports_no_edit_comparison(self):
        text = "Kho thứ nhất còn 15 tấn hàng."
        for edits, state, status in (([], "rỗng", 0), (None, "hỏng", 1), ({}, "hỏng", 1)):
            with self.subTest(edits=edits):
                code, output = self.run_check(text, text, [], diff_overrides={"edits": edits})
                self.assertEqual(code, status, output)
                self.assertIn(f"Chưa so số theo nhát vì sổ {state}.", output)
                self.assertNotIn("Đã so số theo sổ nhát sửa.", output)

    def test_offsetting_count_changes_within_logged_edits_stay_quiet(self):
        before = "1,5 và 15. Có 15 xe."
        after = "15 và 15. Có xe."
        edits = [
            {"location": {"sentence_id": "S1"}, "before": "1,5 và 15.", "after": "15 và 15."},
            {"location": {"sentence_id": "S2"}, "before": "Có 15 xe.", "after": "Có xe."},
        ]
        self.assertEqual(self.module.check_new_tokens(before, after, edits), [])
        limit = ("Số đã có trong một nhát có thể tăng lần mà không bị báo nếu nhát khác "
                 "bớt đi cùng số và số lần trong cả bài không tăng.")
        for text in (self.module._normalise_number.__doc__, reference_text("01-two-pass-process.md")):
            self.assertIn(limit, " ".join(text.split()))

    def test_punctuation_and_spacing_limits_of_number_comparison(self):
        for before, after, warns in (("15 %", "15", False), ("15 %", "15%", True),
                                      ("15/10/2026", "15-10-2026", True),
                                      ("2.500,75", "2 500,75", True)):
            with self.subTest(before=before, after=after):
                warnings = self.module.check_new_tokens(f"Có giá trị {before}.", f"Có giá trị {after}.")
                self.assertEqual(bool(warnings), warns, warnings)


class BanSentencePinTests(unittest.TestCase):
    """Câu cấm và câu giới hạn chỉ còn chữ giữ: so nguyên câu."""

    def assert_all(self, text, sentences):
        text = " ".join(text.split())
        for sentence in sentences:
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, text)

    def test_the_skill_bans(self):
        self.assert_all(skill_text(), (
            "- **Chỉ chạy khi biết nguồn gốc bài:** `draft.meta.json` của trục 2, hoặc người dùng tự khai; thiếu thì "
            "dừng và hỏi.",
            "- **Không đổi mức mạnh của khẳng định,** kể cả khi `must_fix` đòi hạ",
        ))

    def test_a_blocking_item_is_still_not_edited(self):
        self.assert_all(reference_text("02-protected-zones.md"), ("1. **Không sửa.** Kể cả khi `blocking: true`.",))

    def test_the_cliche_measurement_states_its_sample_size(self):
        self.assert_all(reference_text("03-anti-overcorrection.md"), (
            "§2 đã đo trên một cặp bài (một của người, một bị nghi vấn):",
        ))

    def test_the_number_check_states_what_it_cannot_see(self):
        self.assert_all((ROOT / "skills/04-humanizer/scripts/polish_check.py").read_text(encoding="utf-8"), (
            "Giới hạn, phép so chỉ nhìn chữ số và dấu phân cách nên các ca sau VẪN IM: đổi dấu âm (`-5` → `5`); đổi "
            "đơn vị hay chữ đi kèm (`1,5 tỷ` → `1,5 triệu`, `100k` → `100`); ngày viết bằng chấm đổi sang phẩy "
            "(`1.5` → `1,5`); `1.500` theo lối Anh (một phẩy năm) đổi thành `1500`, vì lối Việt đọc đó là một nghìn "
            "năm trăm.",
            "Hai số đổi chỗ trong cùng một nhát, hoặc đổi chỗ mà không ghi sổ, vẫn lọt vì tập số và số lần không đổi.",
        ))

    def test_process_guide_keeps_the_four_number_comparison_examples(self):
        self.assert_all(reference_text("01-two-pass-process.md"), (
            "Mất dấu `%` có khoảng trắng đứng trước (`15 %` → `15`) vẫn lọt.",
            "Ba kiểu đổi có thể báo nhầm",
            "`15 %` → `15%`",
            "`15/10/2026` → `15-10-2026`",
            "`2.500,75` → `2 500,75`",
        ))


class ScenarioTests(unittest.TestCase):
    def test_formal_human_scenario_protects_the_report_skeleton(self):
        self.assertTrue(SCENARIO.is_file(), "Thiếu kịch bản 04-human-formal-prose.md")
        text = SCENARIO.read_text(encoding="utf-8")
        for part in ("Kết quả đạt được", "Tồn tại", "Phương hướng"):
            self.assertIn(part, text, f"Kịch bản phải nêu mục '{part}' là vùng không được xoá")
        for tell in ("T06", "T10", "T13"):
            self.assertIn(tell, text)

    def test_scenario_caps_the_number_of_edits(self):
        text = SCENARIO.read_text(encoding="utf-8")
        self.assertIn("không vượt quá một", text, "Kịch bản phải đặt ngưỡng số nhát sửa")

    def test_scenario_refuses_to_infer_authorship(self):
        text = SCENARIO.read_text(encoding="utf-8")
        self.assertIn("không phải bằng chứng bài do máy viết", text)

    def test_scenario_expects_a_valid_diff_shape(self):
        text = SCENARIO.read_text(encoding="utf-8")
        self.assertIn("facts_added", text)
        self.assertIn("stylometric_polish", text)


class ReadyProfileWinsTests(unittest.TestCase):
    """Hồ sơ `ready` mới thắng; vài bài mẫu chỉ là gợi ý. Cùng một nghĩa ở ba nơi."""

    RULE = "hồ sơ giọng `ready` (dựng từ ≥3 bài chính chủ) thắng mọi quy tắc style; 1–2 bài mẫu chỉ gợi ý"

    def test_the_three_documents_state_the_same_condition(self):
        root = Path(__file__).resolve().parents[2]
        for relative in ("docs/GENRES.md", "shared/genres/_schema.md",
                         "skills/01-context-architect/references/04-voice-calibration.md"):
            text = " ".join((root / relative).read_text(encoding="utf-8").split())
            with self.subTest(file=relative):
                self.assertIn(self.RULE, text)
                self.assertNotRegex(text, r"bài mẫu của người viết thắng mọi")


if __name__ == "__main__":
    unittest.main()
