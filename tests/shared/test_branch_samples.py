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


if __name__ == "__main__":
    unittest.main()
