"""Mỗi nhánh của chuỗi có một đầu ra hợp lệ: khuôn nới đúng nhánh, bản hỏng vẫn bị từ chối."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

from tests.shared import test_schemas as samples


ROOT = Path(__file__).resolve().parents[2]
BRANCHES = Path(__file__).resolve().parent / "branch_samples"


def branch(name):
    return json.loads((BRANCHES / name).read_text(encoding="utf-8"))


def errors(schema, data):
    path = ROOT / "shared/schemas" / f"{schema}.schema.json"
    validator = Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))
    return [error.message for error in validator.iter_errors(data)]


class UnresolvedContextTests(unittest.TestCase):
    def setUp(self):
        self.sample = branch("context-unresolved.json")

    def test_empty_thesis_with_a_reason_is_valid(self):
        self.assertEqual(self.sample["intent"]["thesis_one_sentence"], "")
        self.assertEqual(errors("context", self.sample), [])

    def test_empty_thesis_without_a_reason_is_rejected(self):
        self.sample["intent"]["unresolved"] = []
        self.assertTrue(errors("context", self.sample))
        del self.sample["intent"]["unresolved"]
        self.assertTrue(errors("context", self.sample))

    def test_old_samples_stay_valid(self):
        sample = json.loads((ROOT / "docs/samples/context.json").read_text(encoding="utf-8"))
        self.assertEqual(errors("context", sample), [])
        self.assertEqual(errors("context", samples.CONTEXT_SAMPLE), [])


class AuthorOnlyDraftTests(unittest.TestCase):
    def setUp(self):
        self.sample = branch("draft-author-only.json")

    def test_author_only_needs_no_outline_claims(self):
        self.assertNotIn("structure_id", self.sample)
        self.assertNotIn("outline_approved", self.sample)
        self.assertEqual(errors("draft", self.sample), [])

    def test_author_only_rejects_machine_sentences(self):
        self.sample["machine_written_spans"] = [{"sentence_id": "s0001", "origin": "machine"}]
        self.assertTrue(errors("draft", self.sample))

    def test_other_modes_still_need_the_outline_claims(self):
        full = dict(deepcopy(samples.DRAFT_SAMPLE), writing_mode="co-writing")
        self.assertEqual(errors("draft", full), [])
        for field in ("structure_id", "outline_approved"):
            for mode in ("co-writing", "ai-drafting", None):
                with self.subTest(field=field, mode=mode):
                    broken = {k: v for k, v in full.items() if k not in (field, "writing_mode")}
                    if mode:
                        broken["writing_mode"] = mode
                    self.assertIn(f"'{field}' is a required property", errors("draft", broken))

    def test_unknown_mode_is_rejected(self):
        # Mẫu đầy đủ hai ô dàn ý: chỉ còn `enum` chặn giá trị lạ.
        self.assertTrue(errors("draft", dict(samples.DRAFT_SAMPLE, writing_mode="khac")))

    def test_old_sample_without_a_mode_stays_valid(self):
        self.assertNotIn("writing_mode", samples.DRAFT_SAMPLE)
        self.assertTrue(samples.DRAFT_SAMPLE["machine_written_spans"])
        self.assertEqual(errors("draft", samples.DRAFT_SAMPLE), [])


class NovelSourceCheckTests(unittest.TestCase):
    def test_source_check_finding_is_recordable(self):
        sample = branch("critique-novel-source-check.json")
        self.assertEqual(errors("critique", sample), [])
        finding = sample["findings"][0]
        self.assertEqual((finding["lens"], finding["severity"]), ("source_check", "high"))
        self.assertIn("source_check", sample["lenses_run"])


class ExternalTextTests(unittest.TestCase):
    def setUp(self):
        self.sample = branch("polish-external.json")

    def test_external_polish_diff_is_valid_without_hashes(self):
        self.assertEqual(self.sample["source_declared"]["how"], "user_declared")
        self.assertTrue(self.sample["warnings"])
        self.assertEqual(errors("polish", self.sample), [])

    def test_inventory_does_not_belong_in_the_diff(self):
        self.sample["inventory"] = []
        self.assertTrue(errors("polish", self.sample))

    def test_provenance_needs_a_real_meta_hash(self):
        record = dict(samples.PROVENANCE_SAMPLE)
        self.assertEqual(errors("provenance", record), [])
        record["draft_meta_sha256"] = "không có"
        self.assertTrue(errors("provenance", record))
        del record["draft_meta_sha256"]
        self.assertTrue(errors("provenance", record))


if __name__ == "__main__":
    unittest.main()
