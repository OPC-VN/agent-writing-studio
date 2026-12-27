import json
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]


class ResultSchemaTests(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads(
            (ROOT / "skills/05-forensics/assets/result.schema.json").read_text(encoding="utf-8")
        )
        self.validator = Draft202012Validator(self.schema["$defs"]["finding"])
        self.bundle_validator = Draft202012Validator(self.schema)

    def valid_finding(self):
        return {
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
            "evidence": "Câu thiếu chủ thể và không có dữ kiện kiểm chứng.",
            "counterevidence": "Có thể là câu mở đoạn theo văn nghị luận.",
            "suggested_fix": "Nêu đơn vị, hành động và kết quả cụ thể.",
            "verification_question": "Đơn vị nào đã làm việc gì và đo kết quả ra sao?",
            "genre_basis": "essay",
        }

    def test_complete_finding_is_valid(self):
        self.assertEqual(list(self.validator.iter_errors(self.valid_finding())), [])

    def test_missing_counterevidence_is_invalid(self):
        finding = self.valid_finding()
        finding.pop("counterevidence")
        self.assertTrue(list(self.validator.iter_errors(finding)))

    def test_high_agent_finding_requires_verification_question(self):
        finding = self.valid_finding()
        finding["severity"] = "high"
        finding["verification_question"] = ""
        self.assertTrue(list(self.validator.iter_errors(finding)))

    def valid_bundle(self):
        return {
            "schema_version": "2.0",
            "run": {
                "created_at": "2026-08-30T10:00:00+07:00",
                "skill_version": "2.0",
                "measurement_mode": "agent_read",
                "branches": {
                    "blind_agent": {"model": "agent", "sealed_before_counters": True},
                    "deterministic": {},
                },
            },
            "document": {"sha256": "a" * 64, "language": "vi", "genre": "essay"},
            "verdict": {
                "review_priority": 64,
                "review_priority_range": {"low": 39, "high": 89, "calibrated": False},
                "ai_signal_coverage": {
                    "percent": 13,
                    "low": 3,
                    "high": 23,
                    "flag_count": 4,
                    "note_count": 5,
                    "eligible_sentence_count": 46,
                    "formula": "100 * (FLAG + 0.4 * NOTE) / eligible_sentences",
                },
                "label": "priority_check",
                "confidence": "low",
                "limitations": ["Chưa hiệu chỉnh cùng thể loại."],
            },
            "findings": [self.valid_finding()],
            "sentences": [],
        }

    def test_complete_bundle_is_valid(self):
        self.assertEqual(list(self.bundle_validator.iter_errors(self.valid_bundle())), [])

    def test_insufficient_evidence_bundle_allows_zero_eligible_sentences(self):
        bundle = self.valid_bundle()
        bundle["verdict"]["label"] = "insufficient_evidence"
        bundle["verdict"]["ai_signal_coverage"].update(
            {"percent": 0, "low": 0, "high": 0, "flag_count": 0, "note_count": 0,
             "eligible_sentence_count": 0}
        )
        bundle["findings"] = []
        self.assertEqual(list(self.bundle_validator.iter_errors(bundle)), [])

    def test_insufficient_evidence_rejects_findings(self):
        bundle = self.valid_bundle()
        bundle["verdict"]["label"] = "insufficient_evidence"
        self.assertTrue(list(self.bundle_validator.iter_errors(bundle)))

    def test_bundle_requires_score_range(self):
        bundle = self.valid_bundle()
        bundle["verdict"].pop("review_priority_range")
        self.assertTrue(list(self.bundle_validator.iter_errors(bundle)))

    def test_group_scores_use_canonical_keys_and_caps(self):
        bundle = self.valid_bundle()
        bundle["verdict"]["group_scores"] = {"G1": 30, "G2": 20, "G3": 25, "G4": 25}
        self.assertEqual(list(self.bundle_validator.iter_errors(bundle)), [])
        bundle["verdict"]["group_scores"]["G1"] = 31
        self.assertTrue(list(self.bundle_validator.iter_errors(bundle)))

    def test_verified_fabrication_requires_human_check(self):
        bundle = self.valid_bundle()
        bundle["citations"] = [{"raw": "Nguồn X", "status": "verified_fabrication"}]
        self.assertTrue(list(self.bundle_validator.iter_errors(bundle)))
        bundle["citations"][0]["checked_by_human"] = True
        self.assertEqual(list(self.bundle_validator.iter_errors(bundle)), [])


class VerifiedFabricationFlagTests(unittest.TestCase):
    """Khuôn không nhận mục bịa nguồn mà ô người kiểm ghi `false`."""

    def test_false_is_not_a_human_check(self):
        base = ResultSchemaTests("test_complete_bundle_is_valid")
        base.setUp()
        bundle = base.valid_bundle()
        bundle["citations"] = [{"raw": "Nguồn X", "status": "verified_fabrication", "checked_by_human": False}]
        errors = [list(error.absolute_path) for error in base.bundle_validator.iter_errors(bundle)]
        self.assertEqual([["citations", 0, "checked_by_human"]], errors)


class InsufficientCalibrationTests(unittest.TestCase):
    """Nhãn chưa đủ mẫu: mọi mức điểm là null; mọi nhãn khác vẫn phải có số."""

    NUMBERED = (
        ("verdict", "review_priority"),
        ("verdict", "review_priority_range"),
        ("verdict", "ai_signal_coverage", "percent"),
        ("verdict", "ai_signal_coverage", "low"),
        ("verdict", "ai_signal_coverage", "high"),
        ("sentences", 0, "review_priority"),
    )

    def setUp(self):
        schema = json.loads(
            (ROOT / "skills/05-forensics/assets/result.schema.json").read_text(encoding="utf-8")
        )
        self.validator = Draft202012Validator(schema)
        self.unscored = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )
        self.scored = deepcopy(self.unscored)
        self.scored["verdict"].update(
            label="low_signal",
            review_priority=9,
            review_priority_range={"low": 0, "high": 34, "calibrated": False},
        )
        self.scored["verdict"]["ai_signal_coverage"].update(percent=8, low=0, high=18)
        self.scored["sentences"][0]["review_priority"] = 9

    def valid(self, bundle):
        return not list(self.validator.iter_errors(bundle))

    def changed(self, bundle, path, value):
        copy = deepcopy(bundle)
        node = copy
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
        return copy

    def test_both_base_bundles_are_valid(self):
        self.assertTrue(self.valid(self.unscored))
        self.assertTrue(self.valid(self.scored))

    def test_every_other_label_still_needs_each_number(self):
        for path in self.NUMBERED:
            with self.subTest(path=path):
                self.assertFalse(self.valid(self.changed(self.scored, path, None)))

    def test_new_label_rejects_each_number(self):
        for path in self.NUMBERED:
            with self.subTest(path=path):
                value = self.scored
                for key in path:
                    value = value[key]
                self.assertFalse(self.valid(self.changed(self.unscored, path, value)))

    def test_new_label_rejects_group_scores_and_sentence_label(self):
        for path, value in (
            (("verdict", "group_scores"), {"G1": 5}),
            (("sentences", 0, "label"), "low_signal"),
        ):
            with self.subTest(path=path):
                self.assertFalse(self.valid(self.changed(self.unscored, path, value)))

    def test_insufficient_evidence_with_findings_is_still_rejected(self):
        self.assertTrue(self.scored["findings"])
        broken = self.changed(self.scored, ("verdict", "label"), "insufficient_evidence")
        self.assertFalse(self.valid(broken))


class UnscoredVerdictLimitTests(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads(
            (ROOT / "skills/05-forensics/assets/result.schema.json").read_text(encoding="utf-8")
        )
        self.validator = Draft202012Validator(self.schema)
        self.bundle = json.loads(
            (ROOT / "tests/shared/branch_samples/evidence-insufficient-calibration.json")
            .read_text(encoding="utf-8")
        )

    def test_confidence_is_low(self):
        for confidence in ("medium", "high"):
            with self.subTest(confidence=confidence):
                bundle = deepcopy(self.bundle)
                bundle["verdict"]["confidence"] = confidence
                self.assertTrue(list(self.validator.iter_errors(bundle)))

    def test_no_score_under_another_name(self):
        for key in ("action_band", "S", "C"):
            with self.subTest(key=key):
                bundle = deepcopy(self.bundle)
                bundle["verdict"][key] = 9
                self.assertTrue(list(self.validator.iter_errors(bundle)))
        bundle = deepcopy(self.bundle)
        bundle["sentences"][0]["signals"] = {"agent": [
            {"code": "G2", "evidence": "e", "counterevidence": "c", "strength": 0.9}
        ]}
        self.assertTrue(list(self.validator.iter_errors(bundle)))

    def test_genre_examples_are_real_profile_slugs(self):
        examples = self.schema["properties"]["document"]["properties"]["genre"]["examples"]
        slugs = {path.stem for path in (ROOT / "shared/genres").glob("*.md")} - {"_schema"}
        self.assertEqual(set(examples) - slugs, set())


if __name__ == "__main__":
    unittest.main()
