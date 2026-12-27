"""Đếm kiểu bỏ dấu: trục 5 và hồ sơ giọng dùng chung một phép đếm, nên phải cho cùng một số."""

import importlib.util
import re
import unicodedata
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


COUNTERS = load("tone_counters", "skills/05-forensics/scripts/counters.py")
PROFILE = load("tone_profile_build", "shared/scripts/profile_build.py")

# (câu, số âm tiết kiểu cũ, số âm tiết kiểu mới)
CASES = (
    ("Toàn bộ kế hoạch hoàn thành.", 0, 0),
    ("hoạ hoả khoẻ", 0, 3),
    ("họa hỏa khỏe", 3, 0),
    ("Ủy ban", 1, 0),
    ("CỘNG HÒA", 1, 0),
    ("CỘNG HOÀ", 0, 1),
    ("Uỷ ban", 0, 1),
    ("quý quỳ quỷ QUÝ Quỹ", 0, 0),
    ("khoảng hoạt hoài huyện khuỷu ngoáy Huỳnh", 0, 0),
    (unicodedata.normalize("NFD", "Ủy ban, hoạ sĩ"), 1, 1),
    # Đủ năm dấu cho từng vần oa, oe, uy ở cả hai kiểu.
    ("hòa hóa hỏa hõa họa", 5, 0),
    ("hoà hoá hoả hoã hoạ", 0, 5),
    ("hòe hóe hỏe hõe họe", 5, 0),
    ("hoè hoé hoẻ hoẽ hoẹ", 0, 5),
    ("tùy túy tủy lũy tụy", 5, 0),
    ("tuỳ tuý tuỷ luỹ tuỵ", 0, 5),
)


class ToneMarkTests(unittest.TestCase):
    def test_spans_cover_the_whole_syllable_in_original_text_order(self):
        text = "Một vệt hòa, khoẻ, thủy, toàn, quý."
        spans = COUNTERS.tone_mark_spans(text)
        self.assertEqual(spans, [(8, 11, "old"), (13, 17, "new"), (19, 23, "old")])

    def test_spans_index_the_original_decomposed_input(self):
        text = "Ca\u0301t ho\u0300a khoe\u0309"
        self.assertEqual(COUNTERS.tone_mark_spans(text), [(5, 9, "old"), (10, 15, "new")])

    def test_counts_use_span_classifier(self):
        self.assertTrue(hasattr(COUNTERS, "tone_mark_spans"))
        with mock.patch.object(COUNTERS, "tone_mark_spans", return_value=[(0, 1, "new")]):
            self.assertEqual(COUNTERS.tone_marks("x"), {"old": 0, "new": 1})

    def test_both_places_count_every_sentence_the_same_way(self):
        for text, old, new in CASES:
            with self.subTest(text=unicodedata.normalize("NFC", text)):
                self.assertEqual({"old": old, "new": new}, COUNTERS.tone_marks(text))
                self.assertEqual({"old": old, "new": new, "mixed": bool(old and new)},
                                 COUNTERS.unicode_scan(text)["tone_style"])
                self.assertEqual({"old": old, "new": new}, PROFILE.detect_tone_style(text)[1])

    def test_misplaced_marks_after_q_or_before_a_final_consonant_do_not_count(self):
        for text in ("qúy QỦY", "tòan khóat ngóai"):
            with self.subTest(text=text):
                self.assertEqual({"old": 0, "new": 0}, COUNTERS.tone_marks(text))

    def test_the_voice_profile_asks_the_shared_counter(self):
        with mock.patch.object(PROFILE.COUNTERS, "tone_marks", return_value={"old": 0, "new": 7}):
            self.assertEqual(("new", {"old": 0, "new": 7}), PROFILE.detect_tone_style("x"))

    def test_the_voice_profile_keeps_no_tone_regex_of_its_own(self):
        source = (ROOT / "shared/scripts/profile_build.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"_TONE_(OLD|NEW)_RX|\[[òóỏõọùúủũụàáảãạèéẻẽẹỳýỷỹỵ]{5,6}\]")

    def test_label_thresholds_stay_at_five_hits_and_eighty_percent(self):
        for text, label in (("hòa " * 4, "unknown"), ("hòa " * 5, "old"), ("hoà " * 5, "new"),
                            ("hòa " * 4 + "hoà", "old"), ("hoà " * 4 + "hòa", "new"),
                            ("hòa " * 3 + "hoà " * 2, "mixed")):
            with self.subTest(text=text):
                self.assertEqual(label, PROFILE.detect_tone_style(text)[0])

    def test_the_known_false_positive_is_written_next_to_the_counter(self):
        source = (ROOT / "skills/05-forensics/scripts/counters.py").read_text(encoding="utf-8")
        before = source[:source.index("def tone_marks(")]
        note = " ".join(re.sub(r"(?m)^#\s?", "", before[-1500:]).split())
        for name in ("Chloé", "Zoé", "Noé", "boá"):
            with self.subTest(name=name):
                self.assertIn(name, note)


if __name__ == "__main__":
    unittest.main()
