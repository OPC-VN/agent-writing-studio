"""Một luật giám định: skill, lệnh, tài liệu kèm và tài liệu công khai phải nói như nhau."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
UNDECLARED = ("Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do người viết, liệt kê trung tính. "
              "`ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận», không kết luận «khớp». Không ghi "
              "`writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác giả», không "
              "kết luận «khớp». Cả ba đều không suy ra máy viết.")
# 05c và mẫu báo cáo nói thêm câu hỏi đó dùng để làm gì.
UNDECLARED_REPORT = UNDECLARED.replace("xác nhận»", "xác nhận» (hỏi để bổ sung bản tự khai, không phải vì điểm)").replace(
    "hỏi tác giả»", "hỏi tác giả» (hỏi để bổ sung bản tự khai, không phải vì điểm)")
# Mỗi nơi chọn chế độ phải giữ điều kiện đủ bản tự khai, bản nháp và chỉ mục.
AUDIT_INPUTS = {
    "skills/05-forensics/SKILL.md": [
        "**`audit`** — cần đủ `draft.meta.json`, `draft.md` và `sentences.json`.",
        "Thiếu tệp đối chiếu thì ghi vào `limitations[]` và chạy `blind`.",
        "(không suy ra máy viết)"],
    "commands/05-audit.md": [
        "audit mode requires draft.meta.json, draft.md and sentences.json, otherwise blind",
        "có đủ `draft.meta.json` và `draft.md`. Thiếu tệp nào thì chạy `blind`, "
        "bỏ phép đối chiếu và ghi tên tệp thiếu vào `limitations[]`.",
        "**`audit`** — cần đủ hai tệp trên và `sentences.json` của bản đọc.",
        "`--blind` ép chạy mù.",
        "(không suy ra máy viết)"],
    "docs/ARCHITECTURE.md": ["**`audit`** cần đủ `draft.meta.json`, `draft.md` và `sentences.json`."],
    "README.md": ["`audit` requires `draft.meta.json`, `draft.md` and `sentences.json`; otherwise `blind`."],
    "README.vi.md": [
        "Lệnh `05-audit` cần đủ `draft.meta.json`, `draft.md` và `sentences.json` để chạy `audit`.",
        "| `audit` | đủ `draft.meta.json`, `draft.md` và `sentences.json` |"],
    "GUIDE.vi.md": ["Ca có đủ `draft.meta.json`, `draft.md` và `sentences.json` thì chạy **`audit`**:",
                    "còn lại, hoặc khi gõ `--blind`, thì chạy **`blind`**."],
    "GUIDE.md": ["When the case has `draft.meta.json`, `draft.md` and `sentences.json`, **`audit`** runs:",
                 "otherwise, or with `--blind`, **`blind`** runs."],
}

WEAK_SENTENCES = {
    "skills/05-forensics/references/02-vietnamese-signals.md": [
        "Chênh giữa hai bài, chưa đủ mẫu; chỉ để đọc lại ngữ cảnh. Bậc điểm ở `docs/SCORING.md`, chưa hiệu chuẩn",
        "Đo trên một bài chưa rõ ai viết; ≥5 lần cùng khuôn thì đọc lại",
        "Mức am hiểu thể loại, đo trên hai bài; không nói nguồn gốc",
        "*không tính điểm* — chỉ để hỏi",
        "tỷ lệ kiểu cũ/mới là 1/11, n=1. Chỉ ghi nhận, không tính điểm, không nói ai viết."],
    "skills/05-forensics/references/01-rubric-5-axes.md": [
        "**7–8 lần trong 18.000 ký tự**: đo trên một bài chưa rõ ai viết, chưa hiệu chuẩn.",
        "Gloss *mọi* khái niệm là chỗ cần đọc lại.",
        "đúng ý — không tự chứng minh ai viết.",
        '## Trục 3 — Khuôn tu từ lặp (thay "danh sách cliché")',
        "xuyên suốt bài**. Đó là chỗ cần đọc lại.",
        "Khuôn cần tìm:", "**Dấu hiệu cần đọc lại:**", "**Dữ kiện có lợi cho tác giả:**",
        "Mở sau lượt đọc trôi. Trục ở đây ứng với nhóm điểm: trục 1, 3 và phần đối xứng của trục 4 → G1; trục 2 → G2; "
        "trục 5 → G3; chuẩn mực thể loại của trục 4 → G4; dấu vết lắp ráp không tính điểm.",
        "Không suy ra phần nào do AI viết",
        "UNESCO); phần còn lại thì mơ hồ.",
        "Chưa đủ để nói mức nào là của máy."],
    "docs/SCORING.md": [
        "7 lần/18k ký tự: đo trên một bài chưa rõ ai viết, chưa hiệu chuẩn",
        "Chưa đủ để nói mức nào là của máy."],
    "shared/rules/vi-ai-tells.json": ["gấp đôi bài nghi vấn, chưa rõ ai viết"],
    "shared/genres/journalism.md": [
        "Ba mục này phải đối chiếu ra ngoài bài mới kiểm được: hỏi phóng viên, nghe ghi âm, xem ghi chép. Thiếu mục "
        "này nói về mức kiểm chứng của bài, không nói ai viết."],
    "shared/genres/novel.md": ["Biên tập vô ý sẽ xoá đúng thứ mà trục 3 vừa chấm."],
    "skills/05-forensics/references/03-false-positive-guard.md": [
        "Phép so đó không dùng được. Bài nghi vấn chưa rõ ai viết; ca này không cho biết cách đo nào đúng.",
        "Chỉ trao đổi với tác giả, kiểm nguồn và xem bản nháp; không kết luận kỷ luật.",
        "dựa nhiều hơn vào chuẩn mực thể loại + dẫn chứng."],
    "skills/05-forensics/references/04-forensics-file.md": [
        "Chỉ để hỏi, không nói ai viết.",
        "`TotalTime` **cao** là dữ kiện có lợi cho tác giả, nên nêu; không tự chứng minh ai viết."],
    "skills/05-forensics/scripts/counters.py": [
        "cao là dữ kiện có lợi cho tác giả, nên nêu; không tự chứng minh ai viết."],
    "skills/05-forensics/references/05-citation-verification.md": [
        "Cho thời gian hợp lý; chưa nộp được thì ghi «chưa kiểm chứng», không suy ra bịa."],
    "skills/05-forensics/SKILL.md": ["- dấu hiệu ngược lại, có lợi cho tác giả;"],
    "skills/05-forensics/05c-reporting/SKILL.md": ["4. Dấu hiệu ngược lại, có lợi cho tác giả."],
    "skills/05-forensics/references/10-report-template-and-fixes.md": ["3. Dấu hiệu ngược lại, có lợi cho tác giả."],
    "skills/05-forensics/05a-reading/SKILL.md": [
        "description: Use when an agent must read a document closely, locate possible AI-writing signals, mark where "
        "the voice changes, or prepare evidence before any score is calculated."],
    "skills/05-forensics/references/08-sentence-reading-protocol.md": [
        'thấy "đổi giọng" giữa chừng?',
        "chỉ lúc này mới nạp `genre_baseline` và writer baseline; chúng chỉ được hạ/bỏ G1–G2, không được tạo nghi vấn "
        "mới.",
        "Câu hỏi tốt hỏi về nguồn, việc làm hoặc lựa chọn cụ thể trong bài; trả lời được hay không đều không tự chứng "
        "minh ai viết."],
}
REMOVED_INFERENCES = (
    "là thói quen sinh văn của LLM", "vì LLM thuộc lòng", "bất thường mạnh", "con số thực đo từ ca đã giám định",
    "thực đo: 7 lần/18k", "bất thường rõ với văn tiếng Việt", "**Tín hiệu mạnh.**", "**Tín hiệu mạnh theo thể loại**",
    "ghi nhận để diễn giải", "máy nhất quán tuyệt đối", 'nghiêng "người"', "gấp đôi bài AI",
    "bài do máy sinh trượt sớm nhất", "bản thảo do máy sinh hỏng nặng", 'trông "người" hơn',
    "Chưa biết chắc ai viết thì", "+ forensics file", '"đổi người viết"', "bài do LLM viết",
    "là bằng chứng có hai người viết", "nghiêng người/máy", "dấu hiệu của người thật đang vật lộn",
    "dấu tay người", "**bênh vực** tác giả", "bằng chứng có người ngồi", "chứng minh có người ngồi viết",
    "chứng minh người viết thật", "LLM thì không", "mixed authorship", "BÊNH VỰC", "tín hiệu mạnh nhất",
    "nhịp tim", "trong văn AI tiếng Việt", "**Máy:**", "**Người:**", "Ai trích thật làm được",
    "người thật sự viết bài trả lời được", "cho thấy người thật có tham gia", "cho thấy có người thật tham gia",
    )

# Mọi bậc điểm và hành động: đổi một số hay một chữ là phải sửa ca này có chủ ý.
SCORE_TABLES = {
    "docs/SCORING.md": (
        (('## 1.', '## 2.'), ('## 4.', '## 5.')),
        [
            '| Quan sát | Nguồn đo | Bậc → điểm |',
            '| Khuôn tu từ lặp nhiều nhất (max count của MỘT khuôn trong `template_repeats`) | `counters.G1.template_repeats` | 0–2 → **0** · 3–4 → **8** · 5–6 → **14** · ≥7 → **18** |',
            '| Khuôn phụ: mỗi khuôn KHÁC đạt count ≥3 | như trên | +**3** mỗi khuôn, tối đa +**6** |',
            '| CV độ dài câu | `counters.G1.sentence_len.cv` | ≥0,45 → **0** · [0,35–0,45) → **2** · [0,25–0,35) → **5** · <0,25 → **10** |',
            '| Đối xứng bullet (SD số bullet mỗi khối, cần ≥3 khối) | `counters.G1.bullet_symmetry.sd` | null hoặc <3 khối → **0** · ≤0,5 → **6** · (0,5–1,0] → **3** · >1,0 → **0** |',
            '| Quan sát | Nguồn đo | Bậc → điểm |',
            '| Gloss tiếng Anh /1000 âm tiết | `counters.G2.english_gloss.per_1000_syllables` | <1 → **0** · [1–3) → **4** · [3–6) → **9** · ≥6 → **12** |',
            '| Danh từ hoá /1000 âm tiết | `counters.G2.nominalisation.per_1000_syllables` | <8 → **0** · [8–15) → **2** · [15–25) → **5** · ≥25 → **8** |',
            '| MATTR-100 | — | **0 điểm, vĩnh viễn** — đã bị bác bỏ thực nghiệm (`references/03` mục 6). Giữ trong JSON để tham khảo, cấm đưa vào điểm |',
            '| Quan sát | Nguồn đo | Bậc → điểm |',
            '| Tỷ lệ con số có nguồn `r` (chỉ tính khi tổng số thực chứng N ≥5; N<5 → 0đ vì thiếu chất liệu) | `counters.G3.numbers.sourced_ratio` | ≥0,5 → **0** · [0,25–0,5) → **5** · [0,1–0,25) → **9** · <0,1 → **12** |',
            '| Mật độ số /1000 âm tiết (chỉ tính khi r <0,5 — không phạt bài giàu số liệu CÓ nguồn) | `counters.G3.numbers.per_1000_syllables` | <6 → **0** · [6–12) → **2** · ≥12 → **4** |',
            '| Nguồn mơ hồ ("theo các nghiên cứu gần đây"…) | `counters.G3.vague_sources` (đếm) | 0 → **0** · 1–2 → **2** · ≥3 → **4** |',
            '| Vắng trải nghiệm cá nhân (regex + agent xác nhận khi đọc) | `counters.G3.personal_experience` = rỗng | thể loại KỲ VỌNG trải nghiệm (báo cáo thực tập, SKKN) → **5** · thể loại trung tính (blog, chính luận, bài luận) → **2** · thể loại KHÔNG kỳ vọng (nghiên cứu, báo chí thuần tin) → **0** |',
            '| Tình trạng | Điểm |',
            '| Đủ mọi mục | **0** |',
            '| Thiếu ≥1 mục `minor`, đủ mọi mục `core` | **8** |',
            '| Chỉ thiếu 1 mục, là mục `core` | **18** |',
            '| Thiếu ≥2 mục trong đó có `core` | **25** |',
            '| S (danh nghĩa) | Nhãn | C tham chiếu | Hành động |',
            '| 0–29 | ⚪ `low_signal` | thường <10% | **Không làm gì, không lưu hồ sơ nghi vấn** |',
            '| 30–59 | 🟡 `worth_reviewing` | 10–25% | Chỉ giảng viên xem trong ngữ cảnh; không thông báo học viên |',
            '| 60–100 | 🔴 `priority_check` | thường >20% hoặc S dồn vào G3+G4 | Mời trao đổi/vấn đáp; yêu cầu nguồn cho con số và bản nháp |',
            '| bất kỳ | `insufficient_evidence` | — | <300 âm tiết · sai thể loại · OCR → dừng, không điểm |',
            '| bất kỳ | `insufficient_calibration` | — | chưa có profile (hồ sơ hiệu chỉnh) cho ngôn ngữ × thể loại → không điểm, không mức hành động, chỉ giao nhận xét định tính; bài tiếng Việt đã có profile mà corpus chưa đủ thì vẫn cho điểm với ±25/±10; ngôn ngữ khác phải qua `05d` trước |',
            '| bất kỳ | `verified_fabrication` | — | Chỉ sau khi NGƯỜI tra tay nguồn bịa → quy trình liêm chính đầy đủ |',
        ]),
    "skills/05-forensics/references/09-agent-first-scoring.md": (
        (('## 2.', '## 4.'),),
        [
            '| Quan sát | Điểm |',
            '| Khuôn tu từ lặp nhiều nhất: 0–2 / 3–4 / 5–6 / ≥7 lượt | 0 / 8 / 14 / 18 |',
            '| Mỗi khuôn khác lặp ≥3 lượt | +3, tối đa +6 |',
            '| Nhịp/khung đoạn quá đều: không / nhẹ / lặp rõ ở ≥3 đoạn / xuyên suốt | 0 / 2 / 5 / 10 |',
            '| Đối xứng bullet hoặc section máy móc: không / vừa / rõ | 0 / 3 / 6 |',
            '| Quan sát | Điểm |',
            '| Gloss/thuật ngữ Anh không cần thiết: không / cụm cục bộ / lặp nhiều đoạn / xuyên suốt | 0 / 4 / 8 / 12 |',
            '| Danh từ hóa, chủ thể mờ, câu đệm rỗng: không / nhẹ / lặp ≥3 đoạn / xuyên suốt | 0 / 2 / 5 / 8 |',
            '| Quan sát | Điểm |',
            '| Tỷ lệ khẳng định có nguồn `r`: ≥0,5 / 0,25–<0,5 / 0,1–<0,25 / <0,1 | 0 / 5 / 9 / 12 |',
            '| Rắc số liệu tròn, dàn đều nhưng không làm rõ đơn vị/phạm vi: không / vừa / rõ | 0 / 2 / 4 |',
            '| Nguồn mơ hồ: 0 / 1–2 / ≥3 lượt | 0 / 2 / 4 |',
            '| Thiếu trải nghiệm riêng: thể loại không cần / trung tính / bắt buộc cần | 0 / 2 / 5 |',
            '| Tình trạng | Điểm |',
            '| Đủ mọi mục | 0 |',
            '| Thiếu ≥1 mục `minor`, đủ mọi mục `core` | 8 |',
            '| Chỉ thiếu 1 mục, là mục `core` | 18 |',
            '| Thiếu ≥2 mục, trong đó có `core` | 25 |',
            '| S | Nhãn | Hành động |',
            '| 0–29 | `low_signal` | Không lưu hồ sơ nghi vấn |',
            '| 30–59 | `worth_reviewing` | Đọc lại trong ngữ cảnh, chưa thông báo tác giả |',
            '| 60–100 | `priority_check` | Vấn đáp, xin nguồn và bản nháp |',
        ]),
}


def flat(relative):
    return " ".join((ROOT / relative).read_text(encoding="utf-8").split())


def published_texts():
    """Mọi tài liệu người hay agent đọc; CHANGELOG không tính vì chỉ được chép thêm."""
    paths = [path for pattern in ("skills/**/*.md", "commands/*.md", "docs/**/*.md", "docs/**/*.html")
             for path in ROOT.glob(pattern)]
    paths += [ROOT / name for name in ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md")]
    return {path.relative_to(ROOT).as_posix(): flat(path.relative_to(ROOT)) for path in paths}


class ModeRuleTests(unittest.TestCase):
    def test_no_text_calls_an_undeclared_sentence_machine_written_or_blind_the_default(self):
        banned = ("câu máy chưa khai", "câu máy viết mà chưa khai", "câu nào máy viết mà chưa khai",
                  "`blind`** (mặc định)", "`blind` (mặc định)", "mặc định `audit`", "mặc định <code>audit</code>")
        for relative, text in published_texts().items():
            for phrase in banned:
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_router_and_command_describe_blind_and_audit(self):
        self.assertIn("## Hai chế độ", flat("skills/05-forensics/SKILL.md"))
        command = flat("commands/05-audit.md")
        self.assertIn("audit mode requires draft.meta.json, draft.md and sentences.json, otherwise blind", command)
        self.assertIn("`--blind` ép chạy mù.", command)
        self.assertNotIn("chỉ để hiệu chuẩn", command)
        self.assertNotIn("only for calibration", command)

    def test_no_guide_still_says_two_files_or_runs_the_comparison_unconditionally(self):
        for relative in ("README.vi.md", "docs/index.html"):
            with self.subTest(file=relative):
                self.assertNotIn("đủ hai file", flat(relative))
                self.assertIn("khi đủ ba file", flat(relative))
        inputs = flat("commands/05-audit.md").split("## Đầu vào", 1)[1].split("## ", 1)[0]
        self.assertIn("cho chế độ `audit` — `draft.meta.json` cùng `draft.md`, kể cả khi đọc bản cuối", inputs)
        self.assertIn("nếu có đủ bản tự khai và **bản nháp**", flat("GUIDE.vi.md"))

    def test_every_entry_point_requires_all_inputs_for_audit(self):
        for relative, sentences in AUDIT_INPUTS.items():
            text = flat(relative)
            for sentence in sentences:
                with self.subTest(file=relative, sentence=sentence):
                    self.assertIn(sentence, text)
            for phrase in ("một trong hai", "luôn bật", "luôn `audit`", "`audit` luôn", "either of the two"):
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_no_text_keeps_audit_as_an_unconditional_default(self):
        for relative, text in published_texts().items():
            for phrase in ("mặc định là chế độ **`audit`**", "the default is **`audit`** mode"):
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_a_blind_run_with_a_declaration_is_never_silent(self):
        for relative in ("commands/05-audit.md", "skills/05-forensics/references/03-false-positive-guard.md"):
            with self.subTest(file=relative):
                self.assertIn("Thiếu `sentences.json` thì sinh lại **trước khi** chọn chế độ. Có bản tự khai mà vẫn "
                              "chạy `blind` thì báo cáo ghi rõ «chưa đối chiếu bản tự khai» và lý do.", flat(relative))
        self.assertIn("Có tự khai mà chạy `blind` thì nêu lý do.",
                      flat("skills/05-forensics/SKILL.md"))

    def test_registration_takes_the_genre_without_opening_the_declaration(self):
        protocol = flat("skills/05-forensics/references/08-sentence-reading-protocol.md")
        for sentence in ("Trước bước A, chép mọi mục `must_have` của thể loại.",
                         "Thể loại lấy từ người dùng, hoặc nhờ lệnh chỉ in ô `genre` của `context.json`; không xem "
                         "`writing_mode` và không mở `draft.meta.json` trước khi khoá bản đọc.",
                         "Chưa rõ, lệnh lỗi hoặc thiếu ô `genre` thì không mở file và không dừng hỏi: chọn tạm thể loại theo tên tệp và tiêu đề, không đọc thân bài, ghi «thể loại tạm, chưa xác nhận» vào giới hạn của báo cáo rồi làm tiếp."):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, protocol)
        for relative in ("skills/05-forensics/SKILL.md", "skills/05-forensics/05a-reading/SKILL.md"):
            with self.subTest(file=relative):
                self.assertNotIn("context.json", flat(relative))
        # lệnh chỉ được nhắc file ấy trong câu xét «câu chưa khai», tức sau khi bản đọc đã khoá
        self.assertNotIn("context.json", flat("commands/05-audit.md").replace(UNDECLARED, ""))
        self.assertIn("là thiếu một yêu cầu; không nói ai viết",
                      " ".join(flat("skills/05-forensics/scripts/counters.py").split('"')))

    def test_an_unclear_genre_never_stops_the_forensic_run(self):
        reading = flat("skills/05-forensics/05a-reading/SKILL.md")
        self.assertIn("Thiếu thể loại: chọn tạm, không dừng hỏi.", reading)
        self.assertLess(reading.index("chọn tạm, không dừng hỏi"), reading.index("**Đọc trôi toàn bài.**"))
        protocol = flat("skills/05-forensics/references/08-sentence-reading-protocol.md")
        for asking in ("chưa rõ thì hỏi", "cũng hỏi người dùng"):
            self.assertNotIn(asking, protocol)
        self.assertIn("rồi làm tiếp. Thể loại còn tạm thì ghi 0 cho G4 và cho dòng thiếu trải nghiệm riêng của G3, không gắn `NOTE`/`FLAG` vì thiếu mục `must_have`, và ghi vào giới hạn «chưa chấm chuẩn thể loại».", protocol)
        self.assertIn("Thể loại còn tạm: ghi 0 cho G4 và cho dòng thiếu trải nghiệm riêng của G3, theo [giao thức từng câu](../references/08-sentence-reading-protocol.md).",
                      flat("skills/05-forensics/05b-scoring/SKILL.md"))

    def test_the_genre_command_prints_nothing_but_the_genre(self):
        protocol = flat("skills/05-forensics/references/08-sentence-reading-protocol.md")
        code = re.search(r'`python -X utf8 -c "([^"]+)" <ca>/context\.json`', protocol).group(1)
        with tempfile.TemporaryDirectory() as folder:
            context = Path(folder) / "context.json"
            context.write_text('{"genre": "essay", "writing_mode": "ai-drafting"}', encoding="utf-8")
            run = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(context)],
                                 capture_output=True, encoding="utf-8", check=True)
        self.assertEqual("essay", run.stdout.strip())

    def test_the_mode_table_keeps_who_runs_blind_and_who_runs_audit(self):
        guard = flat("skills/05-forensics/references/03-false-positive-guard.md")
        for row in ("| `blind` (thiếu tệp đối chiếu, hoặc người dùng gõ `--blind`) |",
                    "| `audit` | thêm `draft.meta.json` và `draft.md`, đọc để đối chiếu **sau** khi bản đọc mù đã khoá;"):
            with self.subTest(row=row):
                self.assertIn(row, guard)

    def test_forced_blind_is_stated_where_the_mode_is_chosen(self):
        for relative in ("skills/05-forensics/SKILL.md", "commands/05-audit.md",
                         "skills/05-forensics/references/03-false-positive-guard.md"):
            with self.subTest(file=relative):
                self.assertRegex(flat(relative), r"người dùng gõ `--blind`")

    def test_an_undeclared_sentence_is_read_as_the_authors_own_claim(self):
        for relative in ("commands/05-audit.md", "skills/05-forensics/references/03-false-positive-guard.md",
                         "skills/05-forensics/05c-reporting/SKILL.md",
                         "skills/05-forensics/references/10-report-template-and-fixes.md"):
            with self.subTest(file=relative):
                wanted = UNDECLARED_REPORT if "05c" in relative or "10-report" in relative else UNDECLARED
                self.assertIn(wanted, flat(relative))
                self.assertNotIn("mặc định đọc là người viết", flat(relative))


class RegistrationAndScoreTableTests(unittest.TestCase):
    SCORING = "docs/SCORING.md"
    REFERENCE = "skills/05-forensics/references/09-agent-first-scoring.md"

    def test_both_documents_give_eight_points_to_any_number_of_minor_gaps(self):
        for relative in (self.SCORING, self.REFERENCE):
            with self.subTest(file=relative):
                text = flat(relative)
                self.assertRegex(text, r"\| Thiếu ≥1 mục `minor`, đủ mọi mục `core` \| \*{0,2}8\*{0,2} \|")
                self.assertIn("Bảng điểm 3.1: làm rõ ca thiếu từ hai mục phụ = 8", text)
        rules = flat("shared/rules/forensics-scoring-v3.json")
        self.assertIn('"schema_version": "3.1"', rules)

    def test_every_score_tier_and_action_stays_as_registered(self):
        for relative, (spans, expected) in SCORE_TABLES.items():
            text = (ROOT / relative).read_text(encoding="utf-8")
            rows = []
            for start, end in spans:
                section = text[text.index("\n" + start):text.index("\n" + end)]
                rows += [line for line in section.splitlines() if line.startswith("|") and not line.startswith("|-")]
            with self.subTest(file=relative):
                self.assertEqual(expected, rows)

    def test_both_s_formula_blocks_stay_as_registered(self):
        """Hạ điểm ×0,6 chỉ khi CẢ G3 và G4 bằng 0; đổi «và» thành «hoặc» ở một nơi là đổi điểm."""
        blocks = {
            self.SCORING: ("## 2.", [
                "S_raw = min(G1_raw, 30) + min(G2_raw, 20) + min(G3_raw, 25) + min(G4_raw, 25)      ∈ [0, 100]",
                "",
                "Luật tương tác (kế thừa references/02, nay thành công thức):",
                "  nếu G3_capped = 0 VÀ G4_capped = 0  →  S = round(S_raw × 0,6)",
                "  (chỉ nhóm hình thức + từ vựng kích hoạt = hai nhóm dễ báo oan nhất với văn hành chính)",
                "  ngược lại                            →  S = S_raw",
            ]),
            self.REFERENCE: ("## 3.", [
                "S_raw = min(G1,30) + min(G2,20) + min(G3,25) + min(G4,25)",
                "",
                "Nếu G3 = 0 và G4 = 0:",
                "    S = round(S_raw × 0,6)",
                "Ngược lại:",
                "    S = S_raw",
            ]),
        }
        for relative, (heading, expected) in blocks.items():
            with self.subTest(file=relative):
                section = (ROOT / relative).read_text(encoding="utf-8").split("\n" + heading, 1)[1]
                block = re.search(r"\n```[a-z]*\n(.*?)\n```", section, re.S).group(1)
                self.assertEqual(expected, block.splitlines())

    def test_both_documents_carry_the_same_genre_score_table(self):
        expected = ["| Tình trạng | Điểm |",
                    "| Đủ mọi mục | 0 |",
                    "| Thiếu ≥1 mục `minor`, đủ mọi mục `core` | 8 |",
                    "| Chỉ thiếu 1 mục, là mục `core` | 18 |",
                    "| Thiếu ≥2 mục, trong đó có `core` | 25 |"]
        for relative in (self.SCORING, self.REFERENCE):
            text = (ROOT / relative).read_text(encoding="utf-8")
            section = text.split("### G4 ·", 1)[1].split("Bảng điểm 3.1", 1)[0]
            rows = [row.replace("**", "").replace(" mục trong đó", " mục, trong đó")
                    for row in section.splitlines() if row.startswith("|") and not row.startswith("|---")]
            with self.subTest(file=relative):
                self.assertEqual(expected, rows)
                self.assertNotIn("sau khi đọc bài", text)

    def test_costly_actions_never_move_to_the_headline_score(self):
        for relative, sentence in (
                (self.SCORING, "Hành động **đắt hoặc không đảo ngược được** (lưu hồ sơ nghi vấn, báo hội đồng, ghi vào "
                               "học bạ) → theo **CẬN DƯỚI của khoảng bất định**. Khoảng [39–89] thì được mời trao đổi "
                               "(danh nghĩa 64 🔴) nhưng **không được lưu hồ sơ** (cận dưới 39 < 60)."),
                (self.REFERENCE, "Việc đắt hoặc không đảo ngược được (lưu hồ sơ nghi vấn, báo hội đồng, ghi vào học bạ) "
                                 "theo **cận dưới của khoảng**, không theo S danh nghĩa: khoảng 39–89 thì **không được "
                                 "lưu hồ sơ**")):
            with self.subTest(file=relative):
                self.assertIn(sentence, flat(relative))

    def test_genre_matching_uses_only_the_registered_list(self):
        protocol = flat("skills/05-forensics/references/08-sentence-reading-protocol.md")
        for sentence in ("Mở danh sách đã đăng ký, kiểm từng mục bài có không.",
                         "Chỉ đối chiếu với các mục `must_have` đã chép trước khi đọc; không thêm mục. Không có hồ sơ "
                         "thể loại thì không chấm điểm, không gọi `score_evidence`: trả `insufficient_calibration`, ghi "
                         "giới hạn.",
                         "Nhận định về số lần mà script không đo được thì liệt kê từng vị trí; không liệt kê được thì rút."):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, protocol)
        self.assertNotIn("không chấm G4", protocol)
        self.assertNotIn("hãy tự xây kỳ vọng", protocol)
        rubric = flat("skills/05-forensics/references/01-rubric-5-axes.md")
        self.assertIn("Dùng đúng các mục `must_have` đã đăng ký ở §5 hồ sơ thể loại.", rubric)
        for phrase in ("TÍN HIỆU MẠNH NHẤT VÀ", "LLM hay thiếu", "còn LLM thì không", "thể loại này bắt buộc phải có gì? Bài"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, rubric)
        example = ("- `minor` · Có liên hệ thực tiễn ở địa phương, ngành hoặc cơ quan của tác giả với số liệu cụ thể.")
        self.assertIn(example, flat(self.SCORING))
        self.assertIn("Có liên hệ thực tiễn ở địa phương, ngành hoặc cơ quan của tác giả với số liệu cụ thể",
                      flat("shared/genres/commentary.md"))
        self.assertNotIn("liên hệ chủ trương/chính sách cụ thể", flat(self.SCORING))

    def test_no_text_limits_the_registered_requirements_to_two_to_four(self):
        paths = [path for pattern in ("skills/**/*.md", "docs/**/*.md", "docs/**/*.html", "shared/genres/*.md")
                 for path in ROOT.glob(pattern)]
        for path in paths:
            relative = path.relative_to(ROOT).as_posix()
            with self.subTest(file=relative):
                self.assertNotRegex(flat(relative), r"2[–-]4 (mục|yêu cầu)")

    def test_reading_registers_every_requirement_before_the_first_read(self):
        text = flat("skills/05-forensics/05a-reading/SKILL.md")
        register = text.index("**Tiền đăng ký thể loại trước khi đọc bài.** Chép mọi mục `must_have`")
        self.assertLess(register, text.index("**Đọc trôi toàn bài.**"))
        self.assertIn("không thêm mục sau khi đã đọc", text)

    def test_costly_actions_follow_the_lower_bound(self):
        text = flat(self.REFERENCE)
        self.assertIn("theo **cận dưới của khoảng**", text)
        self.assertIn("**không được lưu hồ sơ**", text)

    def test_weak_distributed_flags_keep_the_low_label(self):
        for relative in (self.SCORING, self.REFERENCE):
            with self.subTest(file=relative):
                text = flat(relative)
                self.assertIn("nhãn giữ `low_signal`", text)
                self.assertNotRegex(text, r"hạ (nhãn|kết luận) một bậc")


class KeptAntiFalseAccusationTests(unittest.TestCase):
    """Luật chống kết tội oan phải còn nguyên câu ở đúng tệp đang chở nó."""

    KEPT = {
        "SKILL.md": ("Đọc trước, đếm sau.",),
        "references/02-vietnamese-signals.md": (
            "⚠️ **Không phân biệt được.** Giữ để tham khảo, không tính điểm |",
            "Chưa đủ để nói mức nào là của máy.",
        ),
        "references/03-false-positive-guard.md": (
            "Một bài mốc **không phải** phân bố. Không được nói \"phân vị\" khi chỉ có một bài.",
            "danh mục đó chưa hiệu chuẩn. Không suy ra \"bài do người viết\".",
            "Bản giao thiếu sidecar provenance là một **khiếm khuyết quy trình** đáng nêu trong báo cáo — nhưng vẫn "
            "**không** phải bằng chứng về nguồn gốc.",
        ),
        "references/04-forensics-file.md": (
            "Nhưng nó **không bao giờ đủ để kết luận một mình**.",
            "Và nó **không phải** dấu hiệu AI.",
        ),
        "references/05-citation-verification.md": ("**`not_found` KHÔNG đồng nghĩa `bịa`.**",),
        "references/10-report-template-and-fixes.md": (
            "| S — Điểm nghi vấn | 58/100 | 33–83, chưa hiệu chỉnh |",
            "| 17,5% | 7,5–27,5%, chưa hiệu chỉnh |",
        ),
    }
    ROUTER_WORDS = (
        "); không gọi trong lượt review thường.",
        "`05a-reading` — đọc mù (",
        "`05b-scoring` — chấm (",
        "`05c-reporting` — viết báo cáo (",
        "kể cả khi không chạy script, sau khi khoá bản đọc, thì mở:",
    )

    def test_each_rule_is_still_stated(self):
        for name, sentences in self.KEPT.items():
            text = flat("skills/05-forensics/" + name)
            for sentence in sentences:
                with self.subTest(path=name, sentence=sentence[:40]):
                    self.assertIn(sentence, text)

    def test_router_says_blind_reading_comes_first(self):
        text = flat("skills/05-forensics/SKILL.md")
        for sentence in self.ROUTER_WORDS:
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, text)


class FlagNeedsAClusterTests(unittest.TestCase):
    """Một dấu hiệu đơn không lên được `FLAG`, và mọi nơi nói ngưỡng bằng cùng con số."""

    KEPT = {
        "skills/05-forensics/references/09-agent-first-scoring.md": (
            "| `FLAG` | 1,0 | ≥2 họ dấu hiệu khác bản chất trong cùng một đoạn, hoặc một khuôn đặc hiệu lặp ≥3 lượt toàn bài (ít nhất ba vị trí) |",
            "một dấu hiệu đứng một mình dừng ở `NOTE`, hội tụ mới lên `FLAG`. Đủ cụm mới là điều kiện cần: `FLAG` còn đòi hai họ khác bản chất hoặc một khuôn đặc hiệu, theo `05a-reading`.",
        ),
        "skills/05-forensics/references/08-sentence-reading-protocol.md": (
            "**Không có phản chứng thì không được ghi `FLAG`.**",
        ),
        "skills/05-forensics/05b-scoring/SKILL.md": (
            "dùng khoảng rộng trong reference và ghi `chưa hiệu chỉnh`.",
        ),
        "docs/SCORING.md": (
            "| `FLAG` (≥2 họ dấu hiệu khác bản chất trong cùng một đoạn, hoặc một khuôn đặc hiệu lặp ≥3 lượt toàn bài; có phản chứng) | 1,0 |",
            'báo cáo phải in dòng *"chưa hiệu chuẩn — chưa có corpus mốc"* |',
        ),
        "README.vi.md": ("Trục 5 vẫn không kết luận ai viết.",),
    }

    def test_each_rule_is_still_stated(self):
        for name, sentences in self.KEPT.items():
            text = flat(name)
            for sentence in sentences:
                with self.subTest(path=name, sentence=sentence[:40]):
                    self.assertIn(sentence, text)


class AuditReportsTheCommandTests(unittest.TestCase):
    def test_audit_report_names_the_command_and_its_real_exit_code(self):
        for relative, sentence in (
            ("commands/05-audit.md",
             "Báo cáo nêu từng lệnh `check_spans.py` đã chạy và mã thoát thật của nó; lệnh chưa chạy thì ghi là chưa chạy. Mã khác 0 mà không in bảng đối chiếu là lệnh hỏng, không phải bản khai lệch."),
            ("skills/05-forensics/05c-reporting/SKILL.md",
             "Mục này nêu từng lệnh `check_spans.py` đã chạy và mã thoát thật của nó; lệnh chưa chạy thì ghi là chưa chạy. Mã khác 0 mà không in bảng đối chiếu là lệnh hỏng, không phải bản khai lệch."),
        ):
            with self.subTest(path=relative):
                self.assertIn(sentence, flat(relative))


class CalibrationProfileTextTests(unittest.TestCase):
    def test_label_table_says_when_there_is_no_score(self):
        self.assertIn(
            "| bất kỳ | `insufficient_calibration` | — | chưa có profile (hồ sơ hiệu chỉnh) cho ngôn ngữ × thể loại → không điểm, không mức hành động, chỉ giao "
            "nhận xét định tính; bài tiếng Việt đã có profile mà corpus chưa đủ thì vẫn cho điểm với ±25/±10; "
            "ngôn ngữ khác phải qua `05d` trước |",
            flat("docs/SCORING.md"),
        )

    def test_scoring_skill_does_not_score_without_a_profile(self):
        self.assertIn(
            "trả `insufficient_calibration`, `S=null`, `C=null`, `confidence=low`, không action band, "
            "không gọi `score_evidence`",
            flat("skills/05-forensics/05b-scoring/SKILL.md"),
        )

    def test_reference_defines_what_counts_as_a_profile(self):
        self.assertIn(
            "Bài tiếng Việt: hồ sơ thể loại trong `shared/genres/`. Ngôn ngữ khác: profile đã qua "
            "`05d-calibration`, có biên độ do bước đó cấp và ghi `calibrated: true`; corpus còn ít thì giữ biên rộng "
            "(tới ±25/±10) và nói rõ ở `limitations[]`.",
            flat("skills/05-forensics/references/09-agent-first-scoring.md"),
        )


def forensic_documents():
    paths = [path for pattern in ("skills/05-forensics/**/*.md", "shared/genres/*.md") for path in ROOT.glob(pattern)]
    paths += [ROOT / "commands/05-audit.md", ROOT / "docs/SCORING.md"]
    return {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8") for path in paths}


class WeakSignalTests(unittest.TestCase):
    def test_no_text_infers_the_writer_from_a_weak_trace(self):
        banned = ("tín hiệu mạnh hơn bất kỳ con số nào", "nghiêng về lắp ráp", "nghiêng về biên tập/lắp ráp",
                  "khớp với biên tập/lắp ráp", "LLM hầu như không sai kiểu này", "Đường ranh lắp ráp mạnh hơn",
                  "người ghép và nộp bài do AI viết", "theo hướng lắp ráp", "người viết ↔ người ghép",
                  "người dự thi thật **biết**", "Người dự thi thật **biết**", "cao hơn bài do máy sinh",
                  "bài chính luận do LLM sinh", "22×")
        for relative, text in forensic_documents().items():
            text = " ".join(text.split())
            for phrase in banned:
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_a_gloss_benchmark_says_how_many_texts_it_was_measured_on(self):
        for relative, text in forensic_documents().items():
            for paragraph in re.split(r"\n\s*\n", text):
                if re.search(r"5,8 gloss|5,79", paragraph):
                    with self.subTest(file=relative, paragraph=paragraph[:60]):
                        self.assertRegex(paragraph, r"hai bài|một bài")

    def test_each_weak_trace_carries_its_new_reading(self):
        for relative, sentences in WEAK_SENTENCES.items():
            text = flat(relative)
            for sentence in sentences:
                with self.subTest(file=relative, sentence=sentence):
                    self.assertIn(sentence, text)

    def test_no_published_or_shared_text_keeps_a_removed_inference(self):
        texts = published_texts()
        texts.update({path.relative_to(ROOT).as_posix(): flat(path.relative_to(ROOT))
                      for path in ROOT.glob("shared/**/*") if path.suffix in (".md", ".json")})
        texts.update({path.relative_to(ROOT).as_posix(): flat(path.relative_to(ROOT))
                      for path in ROOT.glob("skills/05-forensics/scripts/*.py")})
        for relative, text in texts.items():
            for phrase in REMOVED_INFERENCES:
                with self.subTest(file=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)
            with self.subTest(file=relative, phrase="07-case-study"):
                self.assertNotIn("07-case-study", text)
            with self.subTest(file=relative, phrase="≤ 5 phút"):
                self.assertNotRegex(text, r"(≤|<=|dưới) ?5 phút")

    def test_assembly_traces_only_raise_questions(self):
        self.assertIn("## Dấu vết LẮP RÁP — chỉ để hỏi", flat("skills/05-forensics/references/01-rubric-5-axes.md"))
        self.assertIn("chỉ ghi nhận để hỏi, không tính điểm, không nói ai viết.",
                      flat("skills/05-forensics/references/02-vietnamese-signals.md"))
        self.assertIn("chỉ dùng để nêu **chỗ cần hỏi** trong báo cáo, không nói ai viết", flat("docs/SCORING.md"))
        self.assertIn("Đường ranh chỉ là chỗ cần hỏi.", flat("skills/05-forensics/05a-reading/SKILL.md"))

    def test_no_text_points_at_the_removed_case_study(self):
        self.assertFalse((ROOT / "skills/05-forensics/references/07-case-study.md").exists())
        for relative, text in published_texts().items():
            with self.subTest(file=relative):
                self.assertNotIn("07-case-study", text)

    def test_the_guard_keeps_what_only_the_case_study_said(self):
        guard = flat("skills/05-forensics/references/03-false-positive-guard.md")
        for needle in ("không lấy trung bình, phải điều tra chỗ lệch",
                       "cả hai đồng thuận cũng chưa chứng minh được nguồn gốc",
                       "không thay được nguồn, bản nháp hoặc vấn đáp", "không kết luận kỷ luật"):
            with self.subTest(needle=needle):
                self.assertIn(needle, guard)


class ReportingRuleTests(unittest.TestCase):
    ROUTER = "skills/05-forensics/SKILL.md"
    REPORTING = "skills/05-forensics/05c-reporting/SKILL.md"
    PROTOCOL = "skills/05-forensics/references/08-sentence-reading-protocol.md"
    TEMPLATE = "skills/05-forensics/references/10-report-template-and-fixes.md"

    def test_the_question_count_is_stated_the_same_way_everywhere(self):
        for relative, text in published_texts().items():
            with self.subTest(file=relative):
                self.assertNotRegex(text, r"3\s?[–-]\s?5 câu")
        for relative in (self.ROUTER, self.REPORTING, self.PROTOCOL, self.TEMPLATE):
            with self.subTest(file=relative):
                self.assertIn("tối đa 5 câu, 0 câu khi không có nhận xét đứng vững", flat(relative))

    def test_the_middle_band_sample_does_not_tell_the_reader_to_question_the_author(self):
        text = (ROOT / self.TEMPLATE).read_text(encoding="utf-8")
        line = next(row for row in text.splitlines() if row.startswith("**Nhãn:** `worth_reviewing`"))
        self.assertNotIn("hỏi tác giả", line)
        self.assertIn("chưa thông báo tác giả", line)

    def test_the_audit_report_opens_with_the_reconciliation_before_any_score(self):
        for relative, score in ((self.REPORTING, "Bảng S/C"), (self.TEMPLATE, "| Chỉ số |")):
            with self.subTest(file=relative):
                text = flat(relative)
                self.assertLess(text.index("Đối chiếu bản tự khai"), text.index(score))
                for needle in ("«chưa khai»", "«chưa đối chiếu được»", "liệt kê từng câu",
                               "còn câu chưa đối chiếu thì không kết luận «khớp»", "sổ sửa có thể thiếu",
                               UNDECLARED_REPORT, "«có thể khai thiếu, cần tác giả xác nhận»",
                               "không dùng để phán xét"):
                    self.assertIn(needle, text)

    def test_precision_is_measured_on_mixed_authorship_and_handled_one_way(self):
        skill = flat("skills/05-forensics/05d-calibration/SKILL.md")
        scoring = flat("docs/SCORING.md")
        self.assertIn("đo trên tập có cả bài người và bài AI) bị tắt hoặc chuyển vào profile thể loại", skill)
        self.assertEqual(scoring.count("tắt hoặc chuyển vào hồ sơ thể loại"), 2)
        self.assertEqual(len(re.findall(r"có cả bài người và bài AI", scoring)), 2)
        for text in (skill, scoring):
            self.assertNotRegex(text, r"(dưới 50 ?%|<50%) trên (bài người|human|fixtures)")
            self.assertNotIn("hạ trọng số về một nửa", text)

    def test_calibration_points_to_its_own_log_and_the_summary_script(self):
        skill = flat("skills/05-forensics/05d-calibration/SKILL.md")
        self.assertIn("[sổ corpus](references/01-corpus-log.md)", skill)
        self.assertIn('python "<gốc_plugin>/shared/scripts/evaluate.py" <bản ghi>', skill)
        log = flat("skills/05-forensics/05d-calibration/references/01-corpus-log.md")
        self.assertIn("Trước khi đo, kiểm `sentence_id` khớp giữa các bước bằng `shared/scripts/check_spans.py`", log)


AUDIT_05C = (
    "Chế độ `audit`: mở đầu bằng mục “Đối chiếu bản tự khai”: số câu, số câu đã khai, ID không có hoặc trùng, "
    "trích không khớp; số câu «chưa khai» và «chưa đối chiếu được» (kèm «sổ sửa có thể thiếu»), liệt kê từng câu "
    "của cả hai loại; còn câu chưa đối chiếu thì không kết luận «khớp». ID không có hoặc trùng, hay trích không "
    "khớp, cũng không kết luận «khớp». Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do "
    "người viết, liệt kê trung tính. `ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận» (hỏi để bổ sung bản tự khai, không "
    "phải vì điểm), không kết luận «khớp». Không ghi `writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác "
    "giả» (hỏi để bổ sung bản tự khai, không phải vì điểm), không kết luận «khớp». Cả ba đều không suy ra máy viết. S/C mù ghi sau, nói rõ không dùng để phán xét."
)
AUDIT_TEMPLATE = (
    "Chế độ `audit` giữ mục đối chiếu ở đầu, kể cả khi báo cáo do `report.py` dựng: còn câu chưa đối chiếu thì "
    "không kết luận «khớp». ID không có hoặc trùng, hay trích không khớp, cũng không kết luận «khớp». "
    + AUDIT_05C[AUDIT_05C.index("Câu chưa khai:"):AUDIT_05C.index(" S/C mù ghi sau")]
)
BY_LEVEL_LINES = {
    "skills/05-forensics/SKILL.md": [
        "- hỏi về nhận xét đứng vững: tối đa 5 câu, 0 câu khi không có nhận xét đứng vững;",
    ],
    "skills/05-forensics/05c-reporting/SKILL.md": [
        "6. Câu hỏi về findings mạnh nhất (chỉ `priority_check`, `verified_fabrication` gửi tác giả; mức khác để tự kiểm): tối đa 5 câu, 0 câu khi không có nhận xét đứng vững.",
    ],
    "skills/05-forensics/references/10-report-template-and-fixes.md": [
        "**Nhãn:** `worth_reviewing` · **Khuyến nghị:** đọc lại các đoạn F02, F04 trong ngữ cảnh; chưa thông báo "
        "tác giả.",
        "`insufficient_calibration`: bỏ bảng S/C, dòng đếm và khuyến nghị; ghi lý do chưa tính.",
        "`insufficient_evidence`: không điểm, không nhận xét, 0 câu hỏi.",
        "1. Câu hỏi về nhận xét mạnh nhất: tối đa 5 câu, 0 câu khi không có nhận xét đứng vững. Chỉ "
        "`priority_check`, `verified_fabrication` hỏi tác giả; mức khác là câu tự kiểm, chưa gửi tác giả.",
        "5. Khuyến nghị theo mức, hành động rẻ và đảo ngược được trước: `priority_check`, `verified_fabrication` "
        "thì hỏi tác giả, kiểm nguồn, xem bản nháp; `low_signal`, `worth_reviewing` chỉ đọc lại trong ngữ cảnh, "
        "chưa thông báo tác giả, `low_signal` không lưu hồ sơ nghi vấn; `insufficient_evidence`, "
        "`insufficient_calibration` không yêu cầu hỏi tác giả; không kết tội.",
    ],
    "skills/05-forensics/05d-calibration/SKILL.md": [
        "4. Đo FPR người thật, recall AI, precision từng finding, span overlap của mixed, abstention và độ ổn",
        "5. Rule có precision dưới 50% (đo trên tập có cả bài người và bài AI) bị tắt hoặc chuyển vào profile thể "
        "loại. Đo trên số bài người và bài AI bằng nhau; luôn ghi kèm tỷ lệ bài người bị cờ đó gắn. Cờ gắn bài "
        "người bằng hoặc nhiều hơn bài AI thì cũng tắt hoặc chuyển.",
    ],
    "skills/05-forensics/references/11-language-calibration.md": [
        "- Đo false positive trước: rule có precision dưới 50 % (đo trên tập có cả bài người và bài AI, số lượng "
        "bằng nhau) thì tắt hoặc chuyển vào hồ sơ thể loại. Luôn ghi kèm tỷ lệ bài người bị cờ đó gắn; cờ gắn bài "
        "người bằng hoặc nhiều hơn bài AI thì cũng tắt hoặc chuyển.",
    ],
}
EVEN_SET = ("Đo trên số bài người và bài AI bằng nhau; luôn ghi kèm tỷ lệ bài người bị cờ đó gắn. Cờ gắn bài người "
            "bằng hoặc nhiều hơn bài AI thì cũng tắt hoặc chuyển.")
BY_LEVEL_SENTENCES = {
    "docs/SCORING.md": [
        "Precision của từng loại cờ đo trên tập **có cả bài người và bài AI**; cờ nào dưới 50 % thì tắt hoặc chuyển "
        "vào hồ sơ thể loại ở bản kế tiếp (quy trình sửa bảng: đo → sửa tài liệu này → tăng version `scoring.py`, "
        "không sửa nóng). " + EVEN_SET,
        "3. Rule có precision dưới 50 % (đo trên tập có cả bài người và bài AI) thì tắt hoặc chuyển vào hồ sơ thể "
        "loại. " + EVEN_SET,
        "- Hành động **rẻ và đảo ngược được** → theo **S danh nghĩa**: đọc kỹ lại; hỏi tác giả, xin nguồn chỉ khi "
        "nhãn là `priority_check` hoặc `verified_fabrication`.",
        "xếp thứ tự phần cần đọc lại; chỉ `priority_check`, `verified_fabrication` mới hỏi nguồn hoặc vấn đáp.",
        "{chỉ `priority_check` và `verified_fabrication` dùng tiêu đề này; `low_signal`, `worth_reviewing`, "
        "`insufficient_calibration` đổi thành «Câu hỏi để tự kiểm khi đọc lại (chưa gửi tác giả)»; tối đa 5 câu, "
        "0 câu khi không có nhận xét đứng vững, lúc đó bỏ cả mục}",
        "{`priority_check`, `verified_fabrication`: đọc lại trong ngữ cảnh → xin nguồn/bản nháp → vấn đáp; "
        "`low_signal`, `worth_reviewing`: «đọc lại trong ngữ cảnh, chưa thông báo tác giả», `low_signal` thêm "
        "«không lưu hồ sơ nghi vấn»; `insufficient_evidence`, `insufficient_calibration`: không yêu cầu hỏi tác "
        "giả; mức nào cũng không dùng báo cáo làm căn cứ kỷ luật độc lập}",
        "Nếu là `verified_fabrication`: «Nguồn không tồn tại là lỗi dẫn chứng, không nói ai viết.»",
        "Ưu tiên hành động rẻ và đảo ngược được: đọc lại trong ngữ cảnh; ở `priority_check` hoặc "
        "`verified_fabrication` thì hỏi tác giả, xin nguồn, xem bản nháp, đối chiếu lịch sử chỉnh sửa. Không lưu "
        "hồ sơ nghi vấn hoặc đưa ra quyết định bất lợi chỉ từ S/C.",
    ],
    "skills/05-forensics/references/10-report-template-and-fixes.md": [
        "Không chạy được thì viết theo mẫu dưới. `report.py` từ chối thì sửa `evidence.json` theo lời từ chối, "
        "không viết tay bảng S/C để thay. Ở `audit`, chèn mục đối chiếu lên đầu và ghi ngay cạnh S/C: điểm "
        "mù, không dùng để phán xét.",
    ],
    "skills/05-forensics/05c-reporting/SKILL.md": [
        "Không viết “AI đã viết”. Viết “đoạn này mang các dấu hiệu…, nhưng cũng có thể do…; nên xác minh bằng…”.",
    ],
    "skills/05-forensics/references/08-sentence-reading-protocol.md": [
        "Nếu không có `FLAG` đứng vững, xuất 0 câu hỏi; không bịa nghi vấn để đủ số lượng.",
    ],
    "skills/05-forensics/05d-calibration/references/01-corpus-log.md": [
        "4. Kết quả kỳ vọng để ra quyết định, chỉ áp cho ứng viên ở đợt tối thiểu (n = 5):",
    ],
}


class ReportingWordingTests(unittest.TestCase):
    def paragraph(self, relative, opening):
        text = (ROOT / relative).read_text(encoding="utf-8")
        return " ".join(next(block for block in text.split("\n\n") if block.startswith(opening)).split())

    def test_the_audit_paragraphs_are_kept_word_for_word(self):
        self.assertEqual(AUDIT_05C, self.paragraph("skills/05-forensics/05c-reporting/SKILL.md", "Chế độ `audit`:"))
        self.assertEqual(AUDIT_TEMPLATE, self.paragraph(
            "skills/05-forensics/references/10-report-template-and-fixes.md", "Chế độ `audit` giữ"))

    def test_advice_by_level_and_precision_lines_are_kept_word_for_word(self):
        for relative, expected in BY_LEVEL_LINES.items():
            lines = (ROOT / relative).read_text(encoding="utf-8").splitlines()
            for line in expected:
                with self.subTest(file=relative, line=line):
                    self.assertIn(line, lines)

    def test_advice_and_prohibitions_are_kept_word_for_word(self):
        for relative, expected in BY_LEVEL_SENTENCES.items():
            text = flat(relative)
            for sentence in expected:
                with self.subTest(file=relative, sentence=sentence):
                    self.assertIn(sentence, text)

    def test_the_scoring_template_reconciles_before_any_score(self):
        template = flat("docs/SCORING.md").split("## 14. Khung Markdown", 1)[1]
        self.assertLess(template.index("## Đối chiếu bản tự khai (chỉ chế độ `audit`; đứng trước S/C)"),
                        template.index("| S — điểm dấu hiệu |"))
        self.assertIn("- S/C ghi sau mục này là điểm mù, không dùng để phán xét.", template)
        self.assertNotIn("3. {câu hỏi về quá trình tạo bản nháp} 4.", template)


ROUND_TWO = {
    "skills/05-forensics/05c-reporting/SKILL.md": [
        "Tra bảng lỗi → cách khắc phục ở mục 3 của mẫu báo cáo. Không làm phẳng cả bài; không chèn câu chung chung cho "
        "đủ mục, chỉ bổ sung bằng chứng có thật.",
        "6. Câu hỏi về findings mạnh nhất (chỉ `priority_check`, `verified_fabrication` gửi tác giả; mức khác để tự "
        "kiểm): tối đa 5 câu, 0 câu khi không có nhận xét đứng vững.",
        "với `insufficient_calibration`, ghi `S=null`, `C=null`, lý do và không tạo action band.",
        "Nếu người dùng chỉ yêu cầu review, không tự viết lại toàn văn.",
        "`verified_fabrication` chỉ dùng sau khi con người kiểm nguồn.",
        "Với bài ngôn ngữ khác, giữ nguyên câu trích và thêm diễn giải tiếng Việt; không dịch câu rồi dùng bản dịch "
        "làm bằng chứng ngôn ngữ.",
    ],
    "skills/05-forensics/references/10-report-template-and-fixes.md": [
        "| Thiếu chuẩn thể loại | Thêm câu chung chung cho đủ mục | Bổ sung bằng chứng/chi tiết **có thật** mà người "
        "trong nghề thực sự cần |",
        "## Đối chiếu bản tự khai (chỉ chế độ `audit`; S/C mù ghi sau, không dùng để phán xét)",
    ],
    "skills/05-forensics/references/11-language-calibration.md": [
        "thì tắt hoặc chuyển vào hồ sơ thể loại. Luôn ghi kèm tỷ lệ bài người bị cờ đó gắn; cờ gắn bài người bằng "
        "hoặc nhiều hơn bài AI thì cũng tắt hoặc chuyển.",
    ],
    "skills/05-forensics/05d-calibration/SKILL.md": [
        "3. Chỉ chỉnh trên dev; test ẩn chạy một lần sau khi đóng băng.",
    ],
    "skills/05-forensics/SKILL.md": [
        "`insufficient_calibration` và không tạo action band;",
    ],
    "docs/SCORING.md": [
        "| FPR `priority_check` trên human | Bao nhiêu bài người bị đẩy lên kiểm tra ưu tiên? |",
        '*"X% câu hợp lệ mang dấu hiệu đo được"*. Cấm viết "X% bài này do AI viết" hoặc gọi C là xác suất.',
        '- C viết là "X% câu hợp lệ mang dấu hiệu đo được", không viết "X% bài do AI viết".',
        "## Đối chiếu bản tự khai (chỉ chế độ `audit`; đứng trước S/C)",
        "`verified_fabrication` chỉ dùng sau khi con người kiểm chứng nguồn cụ thể.",
    ],
}
ASK_FOR_THE_DECLARATION = "hỏi để bổ sung bản tự khai, không phải vì điểm"


class ReportingPinsTests(unittest.TestCase):
    def test_constraint_sentences_of_the_reporting_axis_stay(self):
        for relative, sentences in ROUND_TWO.items():
            text = flat(relative)
            for sentence in sentences:
                with self.subTest(file=relative, sentence=sentence):
                    self.assertIn(sentence, text)

    def test_a_question_from_the_audit_is_for_the_declaration_not_the_score(self):
        for relative in ("skills/05-forensics/05c-reporting/SKILL.md",
                         "skills/05-forensics/references/10-report-template-and-fixes.md"):
            text = flat(relative)
            for quoted in ("«có thể khai thiếu, cần tác giả xác nhận»", "«chưa rõ cách viết, cần hỏi tác giả»"):
                with self.subTest(file=relative, quoted=quoted):
                    self.assertIn(f"{quoted} ({ASK_FOR_THE_DECLARATION}), không kết luận «khớp».", text)


if __name__ == "__main__":
    unittest.main()
