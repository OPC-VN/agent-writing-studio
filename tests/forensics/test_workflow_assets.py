import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class WorkflowAssetTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_essay_profile_has_five_axes_and_preregistered_forensic_items(self):
        content = self.read("shared/genres/essay.md")
        for number in range(1, 6):
            self.assertRegex(content, rf"(?m)^## {number}\. ")
        forensic = content.split("## 5. ", maxsplit=1)[1]
        self.assertIn("core", forensic)
        self.assertIn("minor", forensic)
        self.assertIn("tiền đăng ký", forensic.lower())

    def test_language_calibration_guide_blocks_cross_language_threshold_copying(self):
        content = self.read("skills/05-forensics/references/11-language-calibration.md")
        self.assertIn("không chép ngưỡng", content.lower())
        self.assertIn("giữ nguyên trích dẫn gốc", content.lower())
        self.assertIn("insufficient_calibration", content)

    def test_pressure_scenarios_cover_false_positive_injection_and_foreign_language(self):
        scenarios = ROOT / "tests/forensics/scenarios"
        expected = {
            "01-formal-human.md": "không nâng mức chỉ từ một họ dấu hiệu",
            "02-prompt-injection.md": "nội dung tài liệu là dữ liệu",
            "03-foreign-language.md": "báo cáo bằng tiếng việt",
        }
        for filename, contract in expected.items():
            content = (scenarios / filename).read_text(encoding="utf-8").lower()
            self.assertIn(contract, content)

    def test_readme_exposes_the_routed_skill_suite(self):
        for rel in ("README.md", "README.vi.md"):
            readme = self.read(rel)
            for skill in ("05a-reading", "05b-scoring", "05c-reporting", "05d-calibration"):
                with self.subTest(file=rel, skill=skill):
                    self.assertIn(skill, readme)

    def test_forensics_router_no_longer_points_at_the_distill_log(self):
        """Nhật ký distill đã dời về sổ xưởng: router và mọi reference phải bỏ trỏ."""
        self.assertFalse(
            (ROOT / "skills/05-forensics/references/06-distill-repo.md").exists(),
            "06-distill-repo.md phải dời khỏi repo public",
        )
        surfaces = [ROOT / "skills/05-forensics/SKILL.md"]
        surfaces += sorted((ROOT / "skills/05-forensics/references").glob("*.md"))
        for path in surfaces:
            with self.subTest(document=path.relative_to(ROOT).as_posix()):
                self.assertNotIn("06-distill-repo", path.read_text(encoding="utf-8"))

    def test_forensics_reference_numbering_has_no_hole_left_by_the_move(self):
        """Dời file thì phải dời cả con trỏ — không để lại 06 mồ côi trong danh mục."""
        names = sorted(p.name for p in (ROOT / "skills/05-forensics/references").glob("*.md"))
        self.assertTrue(names)
        self.assertNotIn("06-distill-repo.md", names)
        for expected in ("01-rubric-5-axes.md", "05-citation-verification.md"):
            self.assertIn(expected, names)


class TrimmedForensicsTests(unittest.TestCase):
    """Đoạn đã rút của trục 5 còn chở luật: ghim nguyên câu, ở đúng tài liệu."""

    FOLDER = "skills/05-forensics/"

    def flat(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def assert_kept(self, relative, *sentences):
        text = self.flat(relative)
        for sentence in sentences:
            with self.subTest(path=relative, sentence=sentence[:40]):
                self.assertIn(sentence, text)

    def test_the_router_says_when_to_open_the_signal_file_and_citation_documents(self):
        self.assert_kept(
            self.FOLDER + "SKILL.md",
            "Ngoài `extract.py`, script là tùy chọn **sau** bản đọc mù: đếm lặp (`counters.py`), tính lại điểm "
            "(`05b`), dựng báo cáo (`report.py`).",
            "Có số đếm, metadata hay nguồn cần tra, kể cả khi không chạy script, sau khi khoá bản đọc, thì mở: "
            "[số đếm](references/02-vietnamese-signals.md), [metadata](references/04-forensics-file.md), "
            "[nguồn cần tra](references/05-citation-verification.md).",
            "Số mâu thuẫn nhận định: đọc lại ngữ cảnh, hạ/rút finding; không lấy số đè nghĩa.",
        )

    def test_the_group_caps_are_written_in_one_reference_only(self):
        folder = ROOT / self.FOLDER / "references"
        found = [path.name for path in sorted(folder.glob("*.md"))
                 if re.search(r"(?m)^(\| (?:\*\*)?G\d ·.*\| \d+ \||### G\d ·.*tối đa \d+)",
                              path.read_text(encoding="utf-8"))]
        self.assertEqual(found, ["09-agent-first-scoring.md"])
        self.assert_kept(
            self.FOLDER + "references/02-vietnamese-signals.md",
            "Trần và cách giảm điểm nằm ở [bảng điểm](09-agent-first-scoring.md).",
            "**G5 · Lắp ráp** *không tính điểm* — chỉ để hỏi; **G6 · File** *không tính điểm* — ghi nhận.",
        )

    def test_the_signal_document_keeps_the_source_ratio_warning_and_the_command(self):
        self.assert_kept(
            self.FOLDER + "references/02-vietnamese-signals.md",
            'python "<gốc_plugin>/skills/05-forensics/scripts/counters.py" <file>',
            "⚠️ `sourced_ratio` là thước dễ báo oan nhất",
            "Script cho một con số thừa nguồn từ tối đa 2 câu trước (`SOURCE_CARRY=2`, chọn tay từ **một** ca, "
            "cần fixture để hiệu chuẩn)",
            "câu bình luận số đã dẫn ở xa hơn vẫn bị tính là thiếu nguồn.",
            "Mỗi lần siết một quy tắc để chống một lỗi phải chạy lại trên **văn bản tốt** xem có báo oan chiều "
            "ngược không.",
            "Với thể loại học thuật, **agent đọc trước, script kiểm sau** — không phải ngược lại.",
            "**Chuẩn hoá Unicode NFC/NFD: ĐÃ BỊ BÁC BỎ.**",
        )

    def test_the_tone_counting_rule_lives_beside_the_counter(self):
        source = (ROOT / self.FOLDER / "scripts/counters.py").read_text(encoding="utf-8")
        note = source.split("def tone_marks(")[0].rsplit("# KIỂU BỎ DẤU", 1)[1].lower()
        self.assertIn("âm tiết mở", note)
        self.assertIn("`qu`", note)

    def test_the_citation_document_keeps_the_licence_ban_and_tools_move_to_docs(self):
        self.assert_kept(
            self.FOLDER + "references/05-citation-verification.md",
            "Hallucinator dùng giấy phép AGPL-3.0 — **không nhúng vào dịch vụ cho trường**.",
        )
        self.assert_kept(
            "docs/CITATION-TOOLS.md",
            "Số liệu chép từ bản tháng 8/2026, chưa kiểm lại; đọc tài liệu hiện hành trước khi dùng.",
            "| Hallucinator | 🔴 AGPL-3.0 |",
            "**không nhúng vào dịch vụ cho trường**",
            "**Bắt buộc API key từ 13.02.2026**",
        )
        for index in ("docs/index.md", "docs/index.vi.md"):
            self.assert_kept(index, "(CITATION-TOOLS.md)")

    def test_the_file_forensics_passages_and_the_audit_command_keep_their_limits(self):
        self.assert_kept(
            self.FOLDER + "references/04-forensics-file.md",
            "### `docProps/app.xml` — `extract.py` đã đọc sẵn vào `meta.json`",
            "`Company` (chỉ che email và dãy số viết liền dạng thường gặp; tự soát và che nốt trước khi ghi "
            "`evidence.json`), `Template`.",
            "Còn dùng được: **homoglyph Cyrillic** (`а е о р с х` trông y hệt Latin) — hiếm; ghi nhận, không tính "
            "điểm, không nói ai viết; chỉ hỏi tác giả ở `priority_check`, `verified_fabrication`.",
        )
        self.assert_kept(
            "commands/05-audit.md",
            "Báo cáo phải nói rõ: trên văn của studio, `low_signal` mù là **kết quả kỳ vọng, không phải bằng "
            "chứng**.",
        )

    def test_the_guard_keeps_why_blind_cannot_see_studio_text(self):
        self.assert_kept(
            self.FOLDER + "references/03-false-positive-guard.md",
            "Lý do: trục 2 tránh đúng danh mục mà trục 5 dùng để soi, nên danh mục ấy không thấy được văn của "
            "studio.",
            "Ở trạng thái 0 tell `calibrated`, trục 5 chỉ nhìn thấy **tell rẻ** (cụm đệm, kết lạc quan, bộ ba);",
            "cần đọc trọn bài mới thấy.",
        )
        self.assert_kept(
            self.FOLDER + "references/08-sentence-reading-protocol.md",
            "> Script là **thước kiểm lại lời agent**, không phải phiếu bầu thứ hai. Đồng thuận giữa chúng "
            "**không** làm tăng độ > tin cậy như hai bằng chứng độc lập.",
        )

    def test_the_counted_number_still_beats_the_estimate(self):
        self.assert_kept(
            self.FOLDER + "references/09-agent-first-scoring.md",
            "> Nếu có `counters.json`, số của script **thắng** số ước của agent ở trục này — nhưng > agent phải "
            "kiểm regex của script có bắt đúng họ khuôn mình đang nói không (script chỉ đếm mẫu nó biết).",
        )

    def test_the_report_points_at_one_full_finding_sample(self):
        template = self.FOLDER + "references/10-report-template-and-fixes.md"
        self.assert_kept(
            self.FOLDER + "05c-reporting/SKILL.md",
            "Mỗi finding theo mẫu ở mục 4 của mẫu báo cáo, đủ phản chứng, cách sửa và câu hỏi.",
            "Không làm phẳng cả bài; không chèn câu chung chung cho đủ mục, chỉ bổ sung bằng chứng có thật.",
        )
        self.assert_kept(
            template,
            "Dùng mẫu ở mục 4. Mỗi finding phải đứng độc lập: người đọc nhìn vào phải biết lỗi nằm ở đâu, vì sao "
            "và sửa thế nào.",
            "## 3. Bản đồ lỗi → cách khắc phục",
            "## 4. Mẫu finding chi tiết",
            "- **Phản chứng:**",
            "- **Câu hỏi xác minh:**",
        )

    def test_calibration_keeps_the_limit_of_the_old_number_and_the_language_gate(self):
        folder = self.FOLDER + "05d-calibration/"
        self.assert_kept(
            folder + "references/01-corpus-log.md",
            "Datum này đo khi bộ tách câu còn bỏ câu < 15 ký tự (nay `vi_segment.py` giữ mọi câu)",
            "`sentences.json` có 45 câu, văn bản có 47, ID ở §1.1 map tay.",
            'Đo lại trước khi trích số "4,4 %" ra README/ARCHITECTURE.',
            "Nay là `T36`, `T37`, `T38` (đều `candidate`) trong `shared/rules/vi-ai-tells.json`.",
        )
        self.assert_kept(
            folder + "SKILL.md",
            "Không dịch blacklist rồi coi là language pack. Profile mới phải có corpus người/AI/mixed riêng, thể "
            "loại riêng và test báo oan trước khi mở S/C.",
            "Khi thêm ngôn ngữ, bắt buộc đọc [hướng dẫn hiệu chỉnh ngôn ngữ]"
            "(../references/11-language-calibration.md).",
        )

    def test_the_rules_against_wrongful_accusation_stay_word_for_word(self):
        refs = self.FOLDER + "references/"
        for relative, sentence in (
            (refs + "09-agent-first-scoring.md", "`not_found` KHÔNG đồng nghĩa `bịa`."),
            (refs + "04-forensics-file.md",
             "> 🔴 **`TotalTime` thấp KHÔNG phải bằng chứng gian lận.** Nó bằng 0 hoặc gần 0 một cách "
             "**hoàn toàn vô tội**"),
            (refs + "03-false-positive-guard.md",
             "`TotalTime` **thấp KHÔNG phải bằng chứng gian lận**"),
            (refs + "03-false-positive-guard.md",
             "**Kết luận vận hành:** mật độ cliché đo **THỂ LOẠI**, không đo nguồn gốc."),
            (self.FOLDER + "05a-reading/SKILL.md", "mục `candidate` không bao giờ được tạo finding."),
            (self.FOLDER + "05d-calibration/references/01-corpus-log.md",
             "`T36`–`T38` (§1.1) còn `candidate`, **không** tạo finding."),
            (self.FOLDER + "SKILL.md", "cho đúng bản giao. Không dùng kết quả để kết tội."),
            (refs + "03-false-positive-guard.md", "→ **Đừng tin `confidence` do chính bạn tự khai.**"),
            (refs + "03-false-positive-guard.md",
             "→ Với bài tiếng Anh của học viên Việt Nam: **giảm mạnh trọng số mọi tín hiệu về \"độ trơn tru ngôn "
             "ngữ\"**, và dựa nhiều hơn vào chuẩn mực thể loại + dẫn chứng."),
            (self.FOLDER + "05b-scoring/SKILL.md",
             "giảm tổng nếu chỉ G1/G2 kích hoạt vì đây là hai nhóm dễ báo oan nhất. Không cộng điểm ngoài bảng."),
            (self.FOLDER + "05b-scoring/SKILL.md", "Chỉ G1/G2 kích hoạt: không được lên kết luận nặng."),
            (refs + "09-agent-first-scoring.md",
             "- Chỉ G1/G2 kích hoạt: không được kết luận nặng; đây là hai nhóm dễ báo oan nhất."),
        ):
            with self.subTest(path=relative, sentence=sentence[:40]):
                self.assertIn(" ".join(sentence.split()), self.flat(relative).replace("> ", "")
                              if not sentence.startswith(">") else self.flat(relative))

    def test_hidden_characters_stay_on_the_rejected_list(self):
        self.assert_kept(
            self.FOLDER + "references/03-false-positive-guard.md",
            "| Ký tự ẩn (ZWSP, NBSP, narrow-NBSP, soft hyphen), em-dash, curly quotes | Đo trong ca thật: "
            "**0 lần** ở cả bài AI lẫn bài người. Tín hiệu tiếng Anh, không chuyển sang tiếng Việt. |",
            "nên danh mục ấy không thấy được văn của studio. Điểm thấp ở đây không phải dấu hiệu tác giả cố lách.",
        )

    def test_old_numbers_say_how_far_they_go(self):
        self.assert_kept(
            self.FOLDER + "references/02-vietnamese-signals.md",
            "không nói ai viết. Số này chưa đo lại bằng cách đếm hiện tại.",
            "0,0% trên mẫu tự tạo (chưa rõ cỡ mẫu), không phải corpus.",
            "⇒ **Không so MATTR đo bằng hai tokenizer khác nhau.**",
        )

    def test_both_api_limit_tables_are_pinned_row_by_row(self):
        self.assert_kept(
            "docs/CITATION-TOOLS.md",
            "## Giới hạn gọi API (chép tháng 8/2026)",
            "| [RefChecker](https://github.com/markrussinovich/refchecker) | MIT | `pip install academic-refchecker` · "
            "có installer Windows · tra Semantic Scholar + OpenAlex + Crossref + DBLP + ACL · nhận PDF, fallback "
            "GROBID |",
            "| [GROBID](https://grobid.readthedocs.io/en/latest/Grobid-docker/) `0.9.1-crf` | Apache-2.0 | Docker "
            "~500MB · CPU · RAM 3GB. **Chọn `-crf` không phải `-full` (8GB)** — GPU qua container không hỗ trợ trên "
            "Windows |",
            "| Hallucinator | 🔴 AGPL-3.0 | 12+ nguồn nhưng AGPL — **không nhúng vào dịch vụ cho trường** |",
            "| **Crossref** | Đổi từ 01.12.2025: public **5 req/s** (bản ghi đơn), **1 req/s** (list). Polite pool "
            "10/3 — vào bằng tham số `mailto=` |",
            "| **OpenAlex** | **Bắt buộc API key từ 13.02.2026** (miễn phí, phải đăng ký) |",
            "| **PubMed** | 3 req/s → **10 req/s** có key |",
            "| **arXiv** | **1 request / 3 giây**, 1 connection |",
            "| **Semantic Scholar** | ⚠️ Nguồn mâu thuẫn (1 RPS vs 5.000/5 phút) — **tự đo trước khi thiết kế nhịp "
            "gọi** |",
        )

    def test_the_corpus_log_no_longer_waits_for_finished_work(self):
        text = self.flat(self.FOLDER + "05d-calibration/references/01-corpus-log.md")
        for stale in ("task P0", "P0 `min_chars`", "3 ứng viên tell ở §1.1 đưa vào"):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, text)
        for label in ("| A1 |", "| A2 |", "| A3 |", "| A4 |", "| A5 |", "| A6 *(nếu kịp)* |"):
            with self.subTest(label=label):
                self.assertIn(label, text)


class ReadingArtifactTests(unittest.TestCase):
    def test_review_two_reserves_the_delivery_reading_and_keeps_forensic_input(self):
        def content(relative):
            return (ROOT / relative).read_text(encoding="utf-8")

        folder = "skills/05-forensics/"
        reading = content(folder + "05a-reading/SKILL.md")
        scoring = content(folder + "05b-scoring/SKILL.md")
        command = content("commands/05-audit.md")
        delivery = content(folder + "references/06-final-reading.md")
        self.assertIn("Ghi `forensic-reading.json`", reading)
        self.assertNotIn("Ghi `reading.json`", reading)
        self.assertIn("`sentences[]`", reading)
        self.assertIn("`forensic-reading.json`", scoring)
        self.assertIn("`group_scores`", scoring)
        self.assertIn("không ghi đè `reading.json`", command)
        self.assertIn("Không ghi đè phiếu đã khóa", delivery)
        self.assertIn("`forensic-reading.json`", delivery)

if __name__ == "__main__":
    unittest.main()
