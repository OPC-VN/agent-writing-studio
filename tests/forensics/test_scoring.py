import json
import math
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from shared.scripts.scoring import score_evidence

        cls.score_evidence = staticmethod(score_evidence)
        cls.rules = json.loads(
            (ROOT / "shared/rules/forensics-scoring-v3.json").read_text(encoding="utf-8")
        )

    def reading(self, labels, group_scores=None):
        return {
            "sealed_before_counters": True,
            "sentences": [
                {"id": f"s{i:04d}", "label": label}
                for i, label in enumerate(labels, start=1)
            ],
            "group_scores": group_scores or {"G1": 0, "G2": 0, "G3": 0, "G4": 0},
            "limitations": ["Chưa có corpus mốc cùng thể loại."],
        }

    def test_same_input_produces_same_output(self):
        reading = self.reading(
            ["FLAG", "NOTE", "PLAIN", "SKIP"],
            {"G1": 18, "G2": 17, "G3": 11, "G4": 18},
        )
        first = self.score_evidence(reading, genre="essay", rules=self.rules)
        second = self.score_evidence(reading, genre="essay", rules=self.rules)
        self.assertEqual(first, second)
        first_bytes = json.dumps(first, ensure_ascii=False, sort_keys=True).encode("utf-8")
        second_bytes = json.dumps(second, ensure_ascii=False, sort_keys=True).encode("utf-8")
        self.assertEqual(first_bytes, second_bytes)
        self.assertNotIn("ai_probability", first)

    def test_vocab_and_form_only_cannot_reach_priority_check(self):
        result = self.score_evidence(
            self.reading(["FLAG"] * 5, {"G1": 30, "G2": 20, "G3": 0, "G4": 0}),
            genre="essay",
            rules=self.rules,
        )
        self.assertEqual(result["review_priority"], 30)
        self.assertEqual(result["label"], "worth_reviewing")

    def test_coverage_excludes_skip_and_weights_note(self):
        result = self.score_evidence(
            self.reading(["FLAG", "NOTE", "PLAIN", "SKIP"]),
            genre="essay",
            rules=self.rules,
        )
        self.assertEqual(result["ai_signal_coverage"]["eligible_sentence_count"], 3)
        self.assertEqual(result["ai_signal_coverage"]["flag_count"], 1)
        self.assertEqual(result["ai_signal_coverage"]["note_count"], 1)
        self.assertEqual(result["ai_signal_coverage"]["percent"], 46.7)

    def test_unsealed_reading_is_rejected(self):
        reading = self.reading(["PLAIN"])
        reading["sealed_before_counters"] = False
        with self.assertRaisesRegex(ValueError, "đọc mù"):
            self.score_evidence(reading, genre="essay", rules=self.rules)

    def test_string_false_cannot_bypass_blind_reading_seal(self):
        reading = self.reading(["PLAIN"])
        reading["sealed_before_counters"] = "false"
        with self.assertRaisesRegex(ValueError, "đọc mù"):
            self.score_evidence(reading, genre="essay", rules=self.rules)

    def test_calibration_flag_must_be_boolean(self):
        with self.assertRaisesRegex(ValueError, "calibrated"):
            self.score_evidence(
                self.reading(["PLAIN"]),
                genre="essay",
                rules=self.rules,
                calibration={"calibrated": "false"},
            )

    def test_non_finite_group_score_is_rejected(self):
        for invalid in (math.nan, math.inf, -math.inf):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "hữu hạn"):
                    self.score_evidence(
                        self.reading(
                            ["PLAIN"],
                            {"G1": invalid, "G2": 0, "G3": 0, "G4": 0},
                        ),
                        genre="essay",
                        rules=self.rules,
                    )

    def test_non_finite_calibration_margin_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "hữu hạn"):
            self.score_evidence(
                self.reading(["PLAIN"]),
                genre="essay",
                rules=self.rules,
                calibration={
                    "calibrated": True,
                    "review_priority_margin": math.nan,
                    "coverage_margin": 10,
                },
            )

    def test_uncalibrated_result_has_wide_ranges(self):
        result = self.score_evidence(
            self.reading(["FLAG", "PLAIN"], {"G1": 10, "G2": 5, "G3": 20, "G4": 10}),
            genre="essay",
            rules=self.rules,
        )
        self.assertEqual(result["review_priority_range"], {"low": 20, "high": 70, "calibrated": False})
        self.assertEqual(result["ai_signal_coverage"]["low"], 40.0)
        self.assertEqual(result["ai_signal_coverage"]["high"], 60.0)

    def test_conflict_checks_are_explicit(self):
        result = self.score_evidence(
            self.reading(
                ["FLAG"] + ["PLAIN"] * 19,
                {"G1": 20, "G2": 10, "G3": 20, "G4": 20},
            ),
            genre="essay",
            rules=self.rules,
        )
        self.assertIn("document_level_signal", result["conflict_checks"])

    def test_a_missing_group_score_is_refused_instead_of_counting_as_zero(self):
        full = {"G1": 10, "G2": 5, "G3": 11, "G4": 8}
        for group in full:
            with self.subTest(missing=group):
                partial = {key: value for key, value in full.items() if key != group}
                with self.assertRaisesRegex(ValueError, f"Thiếu điểm nhóm: {group}"):
                    self.score_evidence(self.reading(["PLAIN"], partial), genre="essay", rules=self.rules)
        reading = self.reading(["PLAIN"])
        del reading["group_scores"]
        with self.assertRaisesRegex(ValueError, "Thiếu điểm nhóm: G1, G2, G3, G4"):
            self.score_evidence(reading, genre="essay", rules=self.rules)

    def test_no_eligible_sentence_returns_insufficient_evidence(self):
        result = self.score_evidence(
            self.reading(["SKIP", "SKIP"]), genre="essay", rules=self.rules
        )
        self.assertEqual(result["label"], "insufficient_evidence")
        self.assertNotIn("ai_probability", result)


    def test_second_review_group_scores_must_be_an_object(self):
        reading = dict(self.reading(["PLAIN"]), group_scores=None)
        with self.assertRaisesRegex(ValueError, "group_scores.*object"):
            self.score_evidence(reading, genre="essay", rules=self.rules)


class ScoreTableVersionTests(unittest.TestCase):
    def test_version_3_1_keeps_every_number_of_3_0(self):
        rules = json.loads(
            (ROOT / "shared/rules/forensics-scoring-v3.json").read_text(encoding="utf-8")
        )
        self.assertEqual(rules["schema_version"], "3.1")
        self.assertEqual(rules["group_caps"], {"G1": 30, "G2": 20, "G3": 25, "G4": 25})
        self.assertEqual(rules["form_vocabulary_only_multiplier"], 0.6)
        self.assertEqual(rules["sentence_weights"], {"PLAIN": 0.0, "NOTE": 0.4, "FLAG": 1.0})
        self.assertEqual(rules["uncalibrated_margin"], {"review_priority": 25, "coverage_percent": 10})
        self.assertEqual(
            [(band["minimum"], band["maximum"], band["label"]) for band in rules["label_bands"]],
            [(0, 29, "low_signal"), (30, 59, "worth_reviewing"), (60, 100, "priority_check")],
        )
        self.assertEqual(rules["conflict_thresholds"], {
            "marked_sentence_ratio": 0.25, "document_level_score": 60, "document_level_coverage": 10,
            "weak_distributed_score": 30, "weak_distributed_coverage": 30,
        })


class ClusterRequirementTests(unittest.TestCase):
    """Luật cụm: tín hiệu đứng CỤM mới được cộng điểm G1/G2.

    Một khuôn tu từ lẻ, một câu danh từ hoá lẻ là văn người bình thường. Cái phân biệt được
    dáng máy là NHIỀU HỌ dồn về một chỗ, hoặc MỘT HỌ lặp như phản xạ. Chấm điểm tín hiệu lẻ
    là chấm xác suất nền của tiếng Việt — đúng cơ chế sinh ra báo oan.

    Ba file phải nói cùng một luật, nếu không thì rule máy đọc và luật người đọc trôi khỏi nhau.
    """

    @classmethod
    def setUpClass(cls):
        cls.rules = json.loads(
            (ROOT / "shared/rules/forensics-scoring-v3.json").read_text(encoding="utf-8")
        )
        cls.reference = (
            ROOT / "skills/05-forensics/references/09-agent-first-scoring.md"
        ).read_text(encoding="utf-8")
        cls.skill = (ROOT / "skills/05-forensics/05b-scoring/SKILL.md").read_text(encoding="utf-8")

    def test_rules_declare_the_cluster_requirement(self):
        cluster = self.rules["cluster_requirement"]
        self.assertEqual(cluster["applies_to_groups"], ["G1", "G2"])
        self.assertEqual(cluster["distinct_families_in_one_paragraph"], 2)
        self.assertEqual(cluster["same_family_repeats_in_document"], 3)
        self.assertEqual(cluster["solo_signal_max_label"], "NOTE")
        self.assertIs(cluster["solo_signal_scores"], False)

    def test_cluster_requirement_does_not_change_the_existing_caps(self):
        """Luật cụm thêm ĐIỀU KIỆN, không đổi THANG. Trần G1/G2 phải nguyên như cũ."""
        self.assertEqual(self.rules["group_caps"]["G1"], 30)
        self.assertEqual(self.rules["group_caps"]["G2"], 20)
        self.assertEqual(self.rules["group_caps"]["G3"], 25)
        self.assertEqual(self.rules["group_caps"]["G4"], 25)
        self.assertEqual(self.rules["sentence_weights"], {"PLAIN": 0.0, "NOTE": 0.4, "FLAG": 1.0})

    def test_reference_states_the_cluster_rule_as_a_general_law(self):
        text = self.reference
        self.assertIn("cluster_requirement", text, "reference phải trỏ tới rule máy đọc")
        self.assertIn("≥2 họ tín hiệu khác nhau", text)
        self.assertIn("≥3 lượt", text)
        self.assertIn("không bao giờ `FLAG`", text)
        self.assertIn(
            "không đổi thang",
            text.lower(),
            "phải nói rõ luật cụm không đụng tới trần G1≤30 / G2≤20",
        )

    def test_reference_explains_why_a_solo_signal_is_not_evidence(self):
        flat = " ".join(self.reference.split())
        self.assertIn("văn người bình thường", flat, "phải nói rõ vì sao tell lẻ không phải bằng chứng")
        self.assertIn("báo oan", flat)

    def test_scoring_skill_carries_the_same_rule(self):
        text = self.skill
        self.assertIn("cluster_requirement", text)
        self.assertIn("≥2 họ tín hiệu khác nhau", text)
        self.assertIn("≥3 lượt", text)
        self.assertIn("không cộng điểm", text)

    def test_humanizer_orders_edits_by_cluster_density(self):
        """Trục 4 dùng cùng ranh giới ấy để xếp thứ tự sửa, không để buộc tội."""
        text = (
            ROOT / "skills/04-humanizer/references/04-error-fix-map.md"
        ).read_text(encoding="utf-8")
        self.assertIn("cụm trước, lẻ sau", text)
        self.assertIn("09-agent-first-scoring.md", text)
        self.assertIn("lượt hai", text)


COMMON_RULE = (
    "Chưa dấu hiệu nào trong danh mục được hiệu chuẩn, nên danh mục chỉ dùng để **hạ** nghi vấn. Cờ nặng chỉ đặt "
    "khi dấu hiệu đứng thành cụm (từ hai họ trong một đoạn, hoặc một họ lặp từ ba lượt), và mọi con số phải ghi "
    "«chưa hiệu chuẩn»."
)


def flat_text(relative):
    return " ".join((ROOT / relative).read_text(encoding="utf-8").split())


class OneHeavyFlagRuleTests(unittest.TestCase):
    """Một luật cờ nặng ở skill, dữ liệu và tài liệu: số lấy từ `cluster_requirement`."""

    FORENSICS = "skills/05-forensics/"

    @classmethod
    def setUpClass(cls):
        cluster = json.loads(
            (ROOT / "shared/rules/forensics-scoring-v3.json").read_text(encoding="utf-8")
        )["cluster_requirement"]
        cls.families = cluster["distinct_families_in_one_paragraph"]
        cls.repeats = cluster["same_family_repeats_in_document"]

    def test_every_place_states_the_cluster_numbers_of_the_rule_file(self):
        words = {2: "hai", 3: "ba", 4: "bốn", 5: "năm"}
        two, three = self.families, self.repeats
        for relative, clauses in (
            ("05a-reading/SKILL.md",
             (f"`FLAG` cần {words[two]} họ bằng chứng khác bản chất cùng hội tụ, hoặc một khuôn đặc hiệu lặp ở ít "
              f"nhất {words[three]} vị trí;",)),
            ("05b-scoring/SKILL.md",
             (f"cùng một đoạn có **≥{two} họ tín hiệu khác nhau**, hoặc **một họ lặp ≥{three} lượt** toàn bài",)),
            ("references/08-sentence-reading-protocol.md",
             (f"| `FLAG` | ≥{two} họ dấu hiệu khác nhau, khác bản chất, trong cùng một đoạn, hoặc một khuôn đặc hiệu "
              f"lặp ≥{three} lượt toàn bài (ít nhất {words[three]} vị trí) | Ghi đủ: dấu hiệu · phản chứng · câu hỏi "
              "vấn đáp |",)),
            ("references/09-agent-first-scoring.md",
             (f"trong cùng một đoạn có **≥{two} họ tín hiệu khác nhau**",
              f"**một họ lặp ≥{three} lượt** trên toàn bài")),
        ):
            for clause in clauses:
                with self.subTest(path=relative, clause=clause[:30]):
                    self.assertIn(clause, flat_text(self.FORENSICS + relative))

    def test_the_three_documents_carry_the_same_rule(self):
        self.assertIn(f"từ hai họ trong một đoạn, hoặc một họ lặp từ ba lượt", COMMON_RULE)
        self.assertEqual((2, 3), (self.families, self.repeats))
        for relative in ("docs/ARCHITECTURE.md", "README.vi.md",
                         self.FORENSICS + "05d-calibration/references/01-corpus-log.md"):
            with self.subTest(path=relative):
                self.assertIn(COMMON_RULE, flat_text(relative))
        self.assertEqual(2, flat_text("docs/ARCHITECTURE.md").count(COMMON_RULE))

    def test_no_document_still_says_notes_only(self):
        old = ("chỉ được note", "chỉ được `note`", "không được flag", "chưa được dùng tell nào",
               "chỉ ghi chú chứ không kết luận", "không được dùng dấu hiệu `candidate`")
        for path in ROOT.rglob("*.md"):
            relative = path.relative_to(ROOT).as_posix()
            if relative.startswith((".", "tests/", "workspaces/")) or path.name == "CHANGELOG.md":
                continue
            text = " ".join(path.read_text(encoding="utf-8").split()).lower()
            for phrase in old:
                with self.subTest(path=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_the_limits_around_the_rule_stay(self):
        for relative, sentence in (
            (self.FORENSICS + "05b-scoring/SKILL.md",
             "liệt kê được `sentence_id` từng lượt. Tín hiệu **đơn lẻ** tối đa `NOTE`, **không bao giờ `FLAG`**, "
             "**không cộng điểm**. G3, G4 không chịu luật cụm. Lý do và chi tiết: mục 1b của bảng điểm;"),
            (self.FORENSICS + "references/01-rubric-5-axes.md",
             "Người mê phép đối có thể lạm dụng. Lặp 3–4 lần mới chỉ đủ cụm để xét (điểm theo `09`); chỉ tính là "
             "tín hiệu mạnh khi **cùng một khuôn** lặp ≥5 lần."),
            (self.FORENSICS + "05d-calibration/references/01-corpus-log.md",
             "`S` thấp trên bài máy là **kết quả kỳ vọng** của luật, không phải bằng chứng bài là người viết. Mọi "
             'datum trước mốc "tell đầu tiên lên `calibrated`" chỉ dùng để hiệu chuẩn, không dùng để phán xét.'),
            ("docs/ARCHITECTURE.md",
             "2 NOTE (4,4% số câu). Số 4,4 % đo khi bộ tách câu còn bỏ câu < 15 ký tự (nay `vi_segment.py` giữ mọi "
             "câu): đo lại trước khi trích."),
            ("README.vi.md",
             "thay vì làm tròn cho đẹp. Số 4,4 % đo khi bộ tách câu còn bỏ câu < 15 ký tự (nay `vi_segment.py` "
             "giữ mọi câu): đo lại trước khi trích.)*"),
        ):
            with self.subTest(path=relative):
                self.assertIn(sentence, flat_text(relative))


if __name__ == "__main__":
    unittest.main()
