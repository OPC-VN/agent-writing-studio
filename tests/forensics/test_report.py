import importlib.util
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORT_PATH = ROOT / "skills/05-forensics/scripts/report.py"


def load_report_module():
    spec = importlib.util.spec_from_file_location("forensics_report", REPORT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# Nguồn đã được người tra tay: điều kiện để báo cáo mang nhãn `verified_fabrication` in được.
HUMAN_CHECKED = {"raw": "Nguồn X", "status": "verified_fabrication", "checked_by_human": True}


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_report_module()

    def evidence(self):
        return {
            "schema_version": "2.0",
            "run": {
                "created_at": "2026-08-30T00:00:00+07:00",
                "skill_version": "2.0",
                "measurement_mode": "agent_read",
                "branches": {
                    "blind_agent": {"model": "test", "sealed_before_counters": True},
                    "deterministic": {},
                },
            },
            "document": {"sha256": "a" * 64, "genre": "essay", "language": "vi"},
            "verdict": {
                "review_priority": 64,
                "review_priority_range": {"low": 39, "high": 89, "calibrated": False},
                "ai_signal_coverage": {
                    "percent": 13.0,
                    "low": 3.0,
                    "high": 23.0,
                    "flag_count": 4,
                    "note_count": 5,
                    "eligible_sentence_count": 46,
                },
                "label": "priority_check",
                "confidence": "low",
                "limitations": ["Chưa có corpus mốc cùng thể loại."],
            },
            "findings": [
                {
                    "id": "F01",
                    "rule_id": "G2-EMPTY-CLAIM",
                    "group": "G2",
                    "tier": "agent",
                    "stability": "unstable",
                    "location": {
                        "section": "2.1",
                        "paragraph_index": 4,
                        "sentence_id": "s0042",
                        "quote_anchor": "Trong bối cảnh chuyển đổi số",
                    },
                    "quoted_text": "Trong bối cảnh chuyển đổi số, AI đóng vai trò quan trọng.",
                    "severity": "medium",
                    "evidence": "Câu thiếu chủ thể và dữ kiện kiểm chứng.",
                    "counterevidence": "Có thể là câu mở đoạn theo văn nghị luận.",
                    "suggested_fix": "Nêu đơn vị, hành động và kết quả cụ thể.",
                    "verification_question": "Đơn vị nào đã làm gì và đo kết quả ra sao?",
                    "genre_basis": "essay",
                }
            ],
            "sentences": [],
        }

    def test_renders_score_coverage_range_and_interpretation(self):
        rendered = self.module.render(self.evidence())
        self.assertIn("64/100", rendered)
        self.assertIn("39–89", rendered)
        self.assertIn("13.0%", rendered)
        self.assertIn("không phải xác suất", rendered.lower())

    def test_renders_located_finding_counterevidence_fix_and_question(self):
        rendered = self.module.render(self.evidence())
        self.assertIn("§2.1 · đoạn 4", rendered)
        self.assertIn("Phản chứng", rendered)
        self.assertIn("Có thể là câu mở đoạn", rendered)
        self.assertIn("Cách sửa", rendered)
        self.assertIn("Câu hỏi xác minh", rendered)

    def test_refuses_empty_limitations(self):
        evidence = self.evidence()
        evidence["verdict"]["limitations"] = []
        with self.assertRaises(SystemExit):
            self.module.render(evidence)

    def test_refuses_incomplete_finding(self):
        evidence = self.evidence()
        evidence["findings"][0].pop("counterevidence")
        with self.assertRaisesRegex(SystemExit, "counterevidence"):
            self.module.render(evidence)

    def test_refuses_score_without_range(self):
        evidence = self.evidence()
        evidence["verdict"].pop("review_priority_range")
        with self.assertRaisesRegex(SystemExit, "review_priority_range"):
            self.module.render(evidence)

    def test_refuses_findings_when_evidence_is_insufficient(self):
        evidence = self.evidence()
        evidence["verdict"]["label"] = "insufficient_evidence"
        with self.assertRaisesRegex(SystemExit, "insufficient_evidence"):
            self.module.render(evidence)

    def test_escapes_untrusted_markdown_in_report_fields(self):
        evidence = self.evidence()
        evidence["findings"][0]["quoted_text"] = "Câu đầu.\n# Tiêu đề giả\n![ảnh](https://invalid.example/x.png)"
        evidence["findings"][0]["evidence"] = "[Bấm vào đây](https://invalid.example)"
        rendered = self.module.render(evidence)
        self.assertNotIn("\n# Tiêu đề giả", rendered)
        self.assertNotIn("![ảnh]", rendered)
        self.assertIn("> \\# Tiêu đề giả", rendered)

    def test_refuses_schema_invalid_missing_confidence(self):
        evidence = self.evidence()
        evidence["verdict"].pop("confidence")
        with self.assertRaisesRegex(SystemExit, "confidence"):
            self.module.render(evidence)

    def test_refuses_verdict_markdown_injection_before_render(self):
        evidence = self.evidence()
        evidence["verdict"]["ai_signal_coverage"]["percent"] = "12\n# injected"
        with self.assertRaisesRegex(SystemExit, "percent"):
            self.module.render(evidence)


class ReleaseReviewReportTests(unittest.TestCase):
    evidence = ReportTests.evidence

    @classmethod
    def setUpClass(cls):
        cls.module = load_report_module()

    def test_second_review_invalid_ranges_name_the_affected_field(self):
        for field, score in (("review_priority_range", 64), ("ai_signal_coverage", 13)):
            for case, bounds, message in (
                ("thiếu dưới", {"high": 90}, "low"),
                ("thiếu trên", {"low": 0}, "high"),
                ("đảo", {"low": 99, "high": 10}, "cận dưới"),
                ("ngoài", {"low": score + 1, "high": 99}, "ngoài khoảng"),
            ):
                with self.subTest(field=field, case=case):
                    evidence = self.evidence()
                    interval = evidence["verdict"][field]
                    interval.pop("low")
                    interval.pop("high")
                    interval.update(bounds)
                    with self.assertRaisesRegex(SystemExit, f"{field}.*{message}"):
                        self.module.render(evidence)

    def test_second_review_verdict_must_be_an_object(self):
        for value in ("priority_check", [1], [], None):
            with self.subTest(value=value):
                evidence = self.evidence()
                evidence["verdict"] = value
                with self.assertRaisesRegex(SystemExit, "verdict.*object"):
                    self.module.render(evidence)


class InsufficientCalibrationReportTests(unittest.TestCase):
    def test_renders_findings_without_any_score(self):
        evidence = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )
        rendered = load_report_module().render(evidence)
        self.assertIn(
            "**S và C:** chưa tính, vì chưa có hồ sơ hiệu chỉnh cho ngôn ngữ và thể loại này",
            rendered,
        )
        for absent in ("/100", "None", "%", "Khoảng S", "Điểm theo nhóm", "ÍT DẤU HIỆU"):
            with self.subTest(absent=absent):
                self.assertNotIn(absent, rendered)
        for present in ("insufficient\\_calibration", "Phản chứng", "Câu hỏi xác minh",
                        "Giới hạn của báo cáo", "Chưa có hồ sơ hiệu chỉnh"):
            with self.subTest(present=present):
                self.assertIn(present, rendered)


class CalibrationProfileGateTests(unittest.TestCase):
    """Nhãn phải khớp chuyện có hay chưa có hồ sơ cho ngôn ngữ và thể loại."""

    @classmethod
    def setUpClass(cls):
        cls.module = load_report_module()

    def unscored(self, language="ja", genre="essay"):
        evidence = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )
        evidence["document"].update(language=language, genre=genre)
        return evidence

    def scored(self, label, score, language="vi", genre="essay", calibrated=False):
        evidence = self.unscored(language, genre)
        evidence["verdict"].update(
            label=label,
            review_priority=score,
            review_priority_range={"low": 0, "high": 100, "calibrated": calibrated},
        )
        evidence["verdict"]["ai_signal_coverage"].update(percent=8, low=0, high=18)
        evidence["sentences"][0]["review_priority"] = score
        if label == "verified_fabrication":
            evidence["citations"] = [dict(HUMAN_CHECKED)]
        return evidence

    LABELS = (("low_signal", 9), ("worth_reviewing", 40), ("priority_check", 70))

    def test_vietnamese_genre_with_a_profile_cannot_skip_scoring(self):
        for genre in ("essay", "commentary", "thesis-proposal"):
            with self.subTest(genre=genre):
                with self.assertRaisesRegex(SystemExit, "thể loại này đã có hồ sơ"):
                    self.module.render(self.unscored("vi", genre))

    def test_vietnamese_genre_without_a_profile_cannot_be_scored(self):
        for genre in ("chinh_luan", "_schema", "../genres/essay"):
            for label, score in self.LABELS:
                with self.subTest(genre=genre, label=label):
                    with self.assertRaisesRegex(SystemExit, "chưa có hồ sơ hiệu chỉnh"):
                        self.module.render(self.scored(label, score, genre=genre))

    def test_other_language_needs_calibration_to_be_scored(self):
        for label, score in self.LABELS:
            with self.subTest(label=label):
                with self.assertRaisesRegex(SystemExit, "chưa có hồ sơ hiệu chỉnh"):
                    self.module.render(self.scored(label, score, language="ja"))
                with self.assertRaisesRegex(SystemExit, "hồ sơ hiệu chỉnh.*máy đọc"):
                    self.module.render(self.scored(label, score, language="ja", calibrated=True))

    def test_second_review_self_declared_calibration_cannot_open_foreign_scores(self):
        for language in ("ja", "en-US"):
            with self.subTest(language=language):
                evidence = self.scored("priority_check", 70, language=language, calibrated=True)
                with self.assertRaisesRegex(SystemExit, "hồ sơ hiệu chỉnh.*máy đọc"):
                    self.module.render(evidence)

    def test_vietnamese_genre_with_a_profile_is_scored_and_missing_one_is_not(self):
        self.assertIn("9/100", self.module.render(self.scored("low_signal", 9)))
        self.assertIn("chưa tính", self.module.render(self.unscored("vi", "chinh_luan")))

    def test_spelling_of_vietnamese_codes_does_not_dodge_the_profile_check(self):
        for language in ("vie", " vi", "VI", "vi-VN", "vi_VN"):
            with self.subTest(language=language):
                with self.assertRaisesRegex(SystemExit, "thể loại này đã có hồ sơ"):
                    self.module.render(self.unscored(language))
                self.assertIn("9/100", self.module.render(self.scored("low_signal", 9, language=language)))
                with self.assertRaisesRegex(SystemExit, "chưa có hồ sơ hiệu chỉnh"):
                    self.module.render(
                        self.scored("low_signal", 9, language=language, genre="chinh_luan", calibrated=True)
                    )

    def test_language_that_is_not_a_code_is_refused(self):
        for language in ("Vietnamese", "tiếng Việt", "", "vi VN"):
            for evidence in (self.unscored(language), self.scored("low_signal", 9, language, calibrated=True)):
                with self.subTest(language=language, label=evidence["verdict"]["label"]):
                    with self.assertRaisesRegex(SystemExit, "language phải là mã như vi, en, ja"):
                        self.module.render(evidence)

    def test_spelling_of_the_genre_does_not_dodge_the_profile_check(self):
        for genre in ("Essay", "essay "):
            with self.subTest(genre=genre):
                with self.assertRaisesRegex(SystemExit, "thể loại này đã có hồ sơ"):
                    self.module.render(self.unscored("vi", genre))
                self.assertIn("9/100", self.module.render(self.scored("low_signal", 9, genre=genre)))

    def test_labels_without_a_score_print_no_score_and_no_priority(self):
        for label in ("insufficient_evidence", "verified_fabrication"):
            with self.subTest(label=label):
                evidence = self.scored(label, 80, language="ja", calibrated=False)
                if label == "insufficient_evidence":
                    evidence["findings"] = []
                rendered = self.module.render(evidence)
                for phrase in ("/100", "ƯU TIÊN KIỂM TRA", "C — độ phủ", "Phép đếm C", "Khoảng S", "Điểm theo nhóm"):
                    self.assertNotIn(phrase, rendered)
                self.assertIn(label.replace("_", "\\_"), rendered)
                if label == "verified_fabrication":
                    self.assertIn(evidence["findings"][0]["id"], rendered)

    def test_a_calibrated_range_does_not_replace_the_genre_profile(self):
        for language in ("ja", "en", "vi"):
            for label, score in self.LABELS:
                with self.subTest(language=language, label=label):
                    with self.assertRaisesRegex(SystemExit, "chưa có hồ sơ hiệu chỉnh"):
                        self.module.render(
                            self.scored(label, score, language=language, genre="chinh_luan", calibrated=True)
                        )

    def test_fabrication_without_a_profile_says_why_there_is_no_score(self):
        line = "- **S và C:** không in, vì chưa có hồ sơ hiệu chỉnh cho ngôn ngữ và thể loại này"
        self.assertIn(line, self.module.render(self.scored("verified_fabrication", 80, language="ja")))
        self.assertNotIn(line, self.module.render(self.scored("verified_fabrication", 80)))

    def test_verified_fabrication_with_a_profile_keeps_its_score(self):
        rendered = self.module.render(self.scored("verified_fabrication", 80))
        self.assertIn("80/100", rendered)
        self.assertIn("ƯU TIÊN KIỂM TRA", rendered)

    def test_the_refusal_names_an_unknown_genre_as_a_possible_cause(self):
        with self.assertRaisesRegex(SystemExit, r"hoặc `genre` chưa phải tên file trong `shared/genres/` "
                                                r"\(ví dụ `commentary`\)"):
            self.module.render(self.scored("low_signal", 9, genre="chinh_luan"))

    def test_unscored_report_only_suggests_rereading(self):
        evidence = self.unscored()
        evidence["unsourced_numbers"] = [{"value": "42%", "sentence_id": "s0001", "context": "x"}]
        rendered = self.module.render(evidence)
        plain = rendered.replace("*", "")
        self.assertIn(
            "Đây không phải kết luận về tác giả và không phải xác suất AI. Chưa có mốc so sánh cho "
            "loại bài này: nhận xét dưới đây chỉ là gợi ý đọc lại, có thể là nét bình thường của "
            "ngôn ngữ hoặc thể loại.",
            plain,
        )
        self.assertTrue(plain.endswith(
            "Không dùng báo cáo này để kết luận nguồn gốc, yêu cầu giải trình hay kỷ luật."
        ))
        for absent in ("xin nguồn", "bản nháp", "vấn đáp", "trưng nguồn", "Các chỉ số", "medium"):
            with self.subTest(absent=absent):
                self.assertNotIn(absent, rendered)
        for present in ("Phản chứng", "Câu hỏi xác minh", "42%"):
            with self.subTest(present=present):
                self.assertIn(present, rendered)

    def test_unscored_findings_follow_their_position_not_their_severity(self):
        evidence = self.unscored()
        later = json.loads(json.dumps(evidence["findings"][0]))
        later.update(id="F02", severity="high")
        later["location"]["paragraph_index"] = 9
        evidence["findings"].insert(0, later)
        rendered = self.module.render(evidence)
        self.assertLess(rendered.index("### F01"), rendered.index("### F02"))
        for severity in ("high", "medium"):
            self.assertNotIn(severity, rendered)


class FabricationNeedsAHumanCheckTests(unittest.TestCase):
    """Nhãn «bịa nguồn đã xác minh» chỉ in được khi có một mục nguồn đã người tra tay."""

    WHAT_NOW = (
        "Chưa có người thật tra nguồn thì KHÔNG tự ghi `checked_by_human: true`: ghi `status` đúng kết quả đã tra "
        "(`not_found`, `ambiguous`, `service_unavailable`); chưa tra thì bỏ mục đó khỏi `citations[]` và ghi vào "
        "giới hạn. Hạ nhãn theo S (chưa có hồ sơ hiệu chỉnh thì `insufficient_calibration`). Chỉ ghi `true` khi "
        "người dùng nói rõ ai đã tra nguồn nào. `report.md` cũ, nếu có, là của lần trước, đừng giao.")
    REFUSAL = "^" + re.escape(
        "TỪ CHỐI RENDER: nhãn verified_fabrication cần ít nhất một mục `citations[]` có "
        "`status: verified_fabrication` và `checked_by_human: true`. " + WHAT_NOW) + "$"
    BLANK_SOURCE = "^" + re.escape(
        "TỪ CHỐI RENDER: mục nguồn đã người kiểm phải ghi `raw` là nguồn nào, không để rỗng. " + WHAT_NOW) + "$"
    CHECKED_HEADING = "## Nguồn được ghi là đã có người kiểm"

    @classmethod
    def setUpClass(cls):
        cls.module = load_report_module()

    def evidence(self, label="verified_fabrication", **extra):
        evidence = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )
        evidence["document"].update(language="vi", genre="essay")
        evidence["verdict"].update(label=label, review_priority=40,
                                   review_priority_range={"low": 0, "high": 100, "calibrated": False})
        evidence["verdict"]["ai_signal_coverage"].update(percent=8, low=0, high=18)
        evidence["sentences"][0]["review_priority"] = 40
        evidence.update(extra)
        return evidence

    def test_no_human_checked_source_is_refused_in_plain_words(self):
        unchecked = {"raw": "Nguồn X", "status": "verified_fabrication"}
        cases = {
            "không có citations": {},
            "citations rỗng": {"citations": []},
            "thiếu checked_by_human": {"citations": [unchecked]},
            "false": {"citations": [dict(unchecked, checked_by_human=False)]},
            "chuỗi true": {"citations": [dict(unchecked, checked_by_human="true")]},
            "số 1": {"citations": [dict(unchecked, checked_by_human=1)]},
            "người kiểm nhưng trạng thái khác": {
                "citations": [{"raw": "Nguồn X", "status": "not_found", "checked_by_human": True}]},
            "citations không phải mảng": {"citations": "Nguồn X"},
            "citations là số": {"citations": 1},
            "citations null": {"citations": None},
            "mục null": {"citations": [None]},
            "mục là chuỗi": {"citations": ["Nguồn X"]},
            "checked_by_human null": {"citations": [dict(unchecked, checked_by_human=None)]},
            "ambiguous kèm true": {
                "citations": [{"raw": "Nguồn X", "status": "ambiguous", "checked_by_human": True}]},
        }
        for name, extra in cases.items():
            with self.subTest(case=name):
                with self.assertRaisesRegex(SystemExit, self.REFUSAL):
                    self.module.render(self.evidence(**extra))

    def test_a_human_checked_source_lets_the_report_print(self):
        other = {"raw": "Nguồn Y", "status": "not_found"}
        rendered = self.module.render(self.evidence(citations=[other, dict(HUMAN_CHECKED)]))
        self.assertIn("verified\\_fabrication", rendered)

    def test_the_report_lists_the_sources_recorded_as_checked(self):
        citations = [{"raw": "Nguồn Y", "status": "not_found"},
                     dict(HUMAN_CHECKED, raw="Trần A. (2020)\n## giả *đậm*"),
                     dict(HUMAN_CHECKED, raw="Nguồn Z")]
        lines = self.module.render(self.evidence(citations=citations)).split("\n")
        start = lines.index(self.CHECKED_HEADING)
        self.assertEqual(["", "- Trần A. \\(2020\\) \\#\\# giả \\*đậm\\*", "- Nguồn Z", ""],
                         lines[start + 1:start + 5])
        self.assertNotIn("Nguồn Y", "\n".join(lines))

    def test_other_labels_do_not_print_that_section(self):
        rendered = self.module.render(self.evidence("worth_reviewing", citations=[dict(HUMAN_CHECKED)]))
        self.assertNotIn(self.CHECKED_HEADING, rendered)

    def test_a_checked_source_must_say_which_source_it_is(self):
        no_raw = {"status": "verified_fabrication", "checked_by_human": True}
        for name, entry in (("thiếu raw", no_raw), ("raw rỗng", dict(no_raw, raw="")),
                            ("raw toàn khoảng trắng", dict(no_raw, raw=" \t\n\u00a0")),
                            ("raw không phải chuỗi", dict(no_raw, raw=7))):
            for citations in ([entry], [dict(HUMAN_CHECKED), entry]):
                with self.subTest(case=name, entries=len(citations)):
                    with self.assertRaisesRegex(SystemExit, self.BLANK_SOURCE):
                        self.module.render(self.evidence(citations=citations))

    def test_the_documents_tell_the_agent_not_to_fill_in_the_checker(self):
        for relative, text in (
            ("docs/SCORING.md",
             "`report.py` chỉ in nhãn `verified_fabrication` khi `citations[]` có ít nhất một mục "
             "`status: verified_fabrication` kèm `checked_by_human: true`. Agent không tự điền "
             "`checked_by_human: true`: chỉ ghi khi người dùng nói rõ ai đã tra nguồn nào."),
            ("skills/05-forensics/references/10-report-template-and-fixes.md",
             "bổ sung phần còn thiếu ở mục 5. Ngoại lệ: chưa có người thật tra nguồn thì KHÔNG tự ghi "
             "`checked_by_human: true`: ghi `status` đúng kết quả đã tra (`not_found`, `ambiguous`, "
             "`service_unavailable`); chưa tra thì bỏ mục đó khỏi `citations[]` và ghi vào giới hạn. Hạ nhãn theo S "
             "(chưa có hồ sơ hiệu chỉnh thì `insufficient_calibration`). Chỉ ghi `true` khi người dùng nói rõ ai đã "
             "tra nguồn nào. Viết tay cũng không dùng `verified_fabrication` khi chưa có mục nguồn đã người kiểm. "
             "Không chạy được thì viết theo mẫu dưới."),
        ):
            with self.subTest(path=relative):
                self.assertIn(text, " ".join((ROOT / relative).read_text(encoding="utf-8").split()))

    def test_one_checked_source_does_not_excuse_an_unchecked_one(self):
        unchecked = {"raw": "Nguồn Y", "status": "verified_fabrication"}
        with self.assertRaisesRegex(SystemExit, "schema lỗi tại citations"):
            self.module.render(self.evidence(citations=[dict(HUMAN_CHECKED), unchecked]))

    def test_a_blocked_checker_field_never_invites_filling_it_in(self):
        missing = {"raw": "Nguồn Y", "status": "verified_fabrication"}
        for kind, entry in (("thiếu", missing), ("sai", dict(missing, checked_by_human=False))):
            for name, label, citations in (
                ("nhãn khác", "worth_reviewing", [entry]),
                ("cạnh mục đã kiểm", "verified_fabrication", [dict(HUMAN_CHECKED), entry]),
            ):
                with self.subTest(kind=kind, case=name):
                    with self.assertRaisesRegex(
                        SystemExit,
                        "^TỪ CHỐI RENDER: schema lỗi tại citations.*\\. " + re.escape(self.WHAT_NOW) + "$",
                    ):
                        self.module.render(self.evidence(label, citations=citations))

    def test_other_schema_errors_do_not_carry_the_checker_advice(self):
        with self.assertRaises(SystemExit) as refused:
            self.module.render(self.evidence("worth_reviewing", citations=[{"raw": "Nguồn Y"}]))
        self.assertIn("schema lỗi tại citations", str(refused.exception))
        self.assertNotIn("checked_by_human", str(refused.exception))

    def test_evidence_written_as_the_refusal_says_renders(self):
        looked_up = [{"raw": f"Nguồn {status}", "status": status}
                     for status in ("not_found", "ambiguous", "service_unavailable")]
        for name, citations in (("đã tra", looked_up), ("chưa tra, bỏ mục", [])):
            with self.subTest(case=name):
                evidence = self.evidence("worth_reviewing", citations=citations)
                evidence["verdict"]["limitations"] = ["Chưa tra nguồn Z."]
                self.assertIn("Chưa tra nguồn Z.", self.module.render(evidence))

    def test_both_scores_say_when_they_are_not_calibrated(self):
        for name, calibrated, suffix in (("chưa", False, ", chưa hiệu chỉnh"), ("đã", True, "")):
            with self.subTest(case=name):
                evidence = self.evidence("worth_reviewing")
                evidence["verdict"]["review_priority_range"]["calibrated"] = calibrated
                lines = self.module.render(evidence).split("\n")
                self.assertIn(f"- **C — độ phủ dấu hiệu:** **8%** (khoảng 0–18%{suffix})", lines)
                self.assertIn(f"- **Khoảng S:** 0–100, {'đã' if calibrated else 'chưa'} hiệu chỉnh", lines)

    def test_other_labels_are_not_affected(self):
        self.assertIn("worth\\_reviewing", self.module.render(self.evidence("worth_reviewing")))


class ActionByLevelTests(unittest.TestCase):
    """Chỉ `priority_check` và `verified_fabrication` khuyên trao đổi với tác giả."""

    SELF_CHECK = "## Câu hỏi để tự kiểm khi đọc lại (chưa gửi tác giả)"
    TO_AUTHOR = "## Câu hỏi trao đổi với tác giả"
    INTRO = ("> **Đây không phải kết luận về tác giả và không phải xác suất AI.** "
             "Các chỉ số chỉ giúp xếp thứ tự phần cần đọc lại")
    CLOSING = "*Không dùng báo cáo này làm căn cứ kỷ luật độc lập. "
    FABRICATED = "Nguồn không tồn tại là lỗi dẫn chứng, không nói ai viết."

    @classmethod
    def setUpClass(cls):
        cls.module = load_report_module()

    def evidence(self, label, findings=6):
        evidence = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )
        sample = evidence["findings"][0]
        evidence["findings"] = [
            dict(sample, id=f"F{number:02d}", verification_question=f"Số đo thứ {number} lấy ở đâu?")
            for number in range(1, findings + 1)
        ]
        evidence["unsourced_numbers"] = [{"value": "42%", "sentence_id": "s0001", "context": "tăng 42%"}]
        if label != "insufficient_calibration":
            score = {"low_signal": 9, "worth_reviewing": 40, "priority_check": 70}.get(label, 40)
            evidence["document"].update(language="vi", genre="essay")
            evidence["verdict"].update(
                label=label,
                review_priority=score,
                review_priority_range={"low": 0, "high": 100, "calibrated": False},
            )
            evidence["verdict"]["ai_signal_coverage"].update(percent=8, low=0, high=18)
            evidence["sentences"][0]["review_priority"] = score
        if label == "insufficient_evidence":
            evidence["findings"] = []
        if label == "verified_fabrication":
            evidence["citations"] = [dict(HUMAN_CHECKED)]
        return evidence

    def lines(self, label, findings=6):
        return self.module.render(self.evidence(label, findings)).split("\n")

    def assert_nobody_is_told_to_ask_the_author(self, lines):
        text = "\n".join(lines).lower()
        for phrase in ("vấn đáp", "trao đổi", "hỏi tác giả", "đề nghị tác giả", "xin nguồn", "trưng nguồn",
                       self.TO_AUTHOR.lower()):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def test_low_and_middle_levels_only_reread(self):
        closing = self.CLOSING + "Bước tiếp theo: đọc lại trong ngữ cảnh, chưa thông báo tác giả."
        for label, last in (("low_signal", closing + " Không lưu hồ sơ nghi vấn.*"),
                            ("worth_reviewing", closing + "*")):
            with self.subTest(label=label):
                lines = self.lines(label)
                for line in (self.INTRO + ".", self.SELF_CHECK, "Danh sách để đọc lại, không phải cáo buộc.", last):
                    self.assertIn(line, lines)
                self.assertEqual(last, lines[-1])
                self.assertNotIn(self.FABRICATED, lines)
                self.assert_nobody_is_told_to_ask_the_author(lines)

    def test_only_the_top_levels_send_questions_to_the_author(self):
        closing = self.CLOSING + ("Bước tiếp theo phù hợp là đọc lại trong ngữ cảnh, xin nguồn/bản nháp và "
                                  "trao đổi với tác giả.*")
        for label in ("priority_check", "verified_fabrication"):
            with self.subTest(label=label):
                lines = self.lines(label)
                for line in (self.INTRO + ", hỏi nguồn hoặc vấn đáp.", self.TO_AUTHOR,
                             "Đề nghị tác giả trưng nguồn; đây là bước xác minh, không phải cáo buộc.", closing):
                    self.assertIn(line, lines)
                self.assertEqual(closing, lines[-1])
                self.assertNotIn(self.SELF_CHECK, lines)
                self.assertEqual(label == "verified_fabrication", self.FABRICATED in lines)

    def test_levels_without_calibration_or_evidence_never_ask_the_author(self):
        for label in ("insufficient_evidence", "insufficient_calibration"):
            with self.subTest(label=label):
                self.assert_nobody_is_told_to_ask_the_author(self.lines(label))
        self.assertIn(self.SELF_CHECK, self.lines("insufficient_calibration"))
        self.assertIn("*Không dùng báo cáo này để kết luận nguồn gốc, yêu cầu giải trình hay kỷ luật.*",
                      self.lines("insufficient_calibration"))

    def test_six_findings_give_five_questions_and_none_gives_no_question_section(self):
        for label, heading in (("worth_reviewing", self.SELF_CHECK), ("priority_check", self.TO_AUTHOR),
                               ("insufficient_calibration", self.SELF_CHECK)):
            with self.subTest(label=label):
                lines = self.lines(label)
                start = lines.index(heading) + 2
                block = lines[start:lines.index("", start)]
                self.assertEqual([f"- Số đo thứ {number} lấy ở đâu?" for number in range(1, 6)], block)
                self.assertFalse([line for line in self.lines(label, 0) if line.startswith("## Câu hỏi")])


if __name__ == "__main__":
    unittest.main()
