"""Kiểm hợp đồng của bảng quy tắc chữ Việt và nguồn của từng lời báo."""

import json
import re
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = "shared/rules/vi-text-rules.json"
ND30 = "nd30"
ND30_NUMBER = "30/2020/NĐ-CP"
ND30_URL = "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-30-2020-nd-cp-30858.htm"
# Khi kiểm lại nguồn thật, cập nhật ngày trong dữ liệu và ngày đối chứng ở đây theo hồ sơ khảo sát.
RESEARCH_CHECKED_AT = "2026-12-27"
SOURCE_NUMBERS = {
    ND30: ND30_NUMBER,
    "nd30-status": ND30_NUMBER,
    "qd2279": "2279/QĐ-TTg",
    "nd187": "187/2025/NĐ-CP",
    "nd78": "78/2025/NĐ-CP",
    "nd86": "86/2012/NĐ-CP",
    "accounting-law": "88/2015/QH13",
    "nd55": "55/2024/NĐ-CP",
    "intellectual-property-law": "67/VBHN-VPQH",
    "qd1989": "1989/QĐ-BGDĐT",
    "party-documents": "05-HD/VPTW và 399-QĐ/TW",
}
UNCONFIRMED_IDS = {"nd86", "qd1989", "party-documents"}
GENERAL_IDS = {
    "space-before-punctuation", "missing-space-after-punctuation", "double-space", "unbalanced-pair",
    "decomposed-diacritics", "mixed-tone-placement", "mixed-thousands-separator", "mixed-date-format",
    "unit-spacing",
}
LAW_LOCATORS = {
    "nd30-number-leading-zero": "Điều 8 khoản 4 và Điều 9 / Phụ lục I, Phần I, Mục II, điểm c khoản 3",
    "nd30-date-leading-zero": "Điều 8 khoản 4 và Điều 9 / Phụ lục I, Phần I, Mục II, điểm b khoản 4",
    "nd30-basis-paragraph": "Điều 8 khoản 4 và Điều 9 / Phụ lục I, Phần I, Mục II, điểm a khoản 6",
    "nd30-basis-ending": "Phụ lục I, Phần I, Mục II, điểm a khoản 6",
    "nd30-missing-colon": "Điều 8 khoản 4 và Điều 9 / Phụ lục I, Phần I, Mục II, điểm c khoản 3 và điểm d khoản 9",
    "nd30-article-lowercase": "Điều 9 / Phụ lục II, Mục V, số 7",
}
RULE_BASES = {
    **dict.fromkeys(GENERAL_IDS, "convention"),
    **dict.fromkeys(LAW_LOCATORS, "law"),
    "decomposed-diacritics": "technical",
    "basis-proposal-ending": "convention",
    "nd30-decision-line": "convention",
}
SOURCE_FIELDS = {"id", "number", "title", "url", "scope", "status", "effective_from", "checked_at", "confidence"}
RULE_FIELDS = {"id", "profile", "basis", "source", "locator", "message", "checkable"}
INTERNAL_REFERENCES = re.compile(r"\b(?:SPEC|RESEARCH|TK\d+)\b|\bSPR(?:-|\s*\d)", re.IGNORECASE)
ND30_SCOPE = (
    "Điều 2 khoản 1 áp dụng Nghị định này đối với cơ quan, tổ chức nhà nước và doanh nghiệp nhà nước.\n"
    "Điều 2 khoản 2 yêu cầu tổ chức chính trị, tổ chức chính trị - xã hội, tổ chức xã hội và tổ chức xã hội - "
    "nghề nghiệp căn cứ Nghị định này cùng các quy định của Đảng và pháp luật có liên quan để áp dụng cho phù hợp.\n"
    "Diễn giải của repo: Đơn vị khác không được Điều 2 nêu có thể tự chọn áp dụng."
)


def load(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def is_iso_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def is_checked_date(value):
    return value == RESEARCH_CHECKED_AT


def is_single_sentence(value):
    return re.fullmatch(r"[^\n]+\.", value) is not None and re.search(r"[.!?]\s+\S", value) is None


def reviewed_rule_errors(rule):
    rule_id = rule["id"]
    errors = []
    if rule.get("basis") != RULE_BASES.get(rule_id):
        errors.append(f"{rule_id}: basis lệch nhãn đã rà")
    if rule_id in LAW_LOCATORS and rule.get("locator") != LAW_LOCATORS[rule_id]:
        errors.append(f"{rule_id}: locator lệch căn cứ đã rà")
    return errors


def rule_source_errors(data):
    """Kiểm liên kết và căn cứ pháp lý trên dữ liệu truyền vào."""
    errors = []
    sources = {}
    for source in data["sources"]:
        source_id = source["id"]
        if source_id in sources:
            errors.append(f"nguồn trùng id: {source_id}")
        sources[source_id] = source

    seen = set()
    for rule in data["rules"]:
        rule_id = rule["id"]
        if rule_id in seen:
            errors.append(f"quy tắc trùng id: {rule_id}")
        seen.add(rule_id)
        source = sources.get(rule.get("source"))
        if source is None:
            errors.append(f"{rule_id}: không tìm thấy nguồn {rule.get('source')}")
            continue
        if rule["basis"] != "law":
            continue

        required = {
            "source": source["id"] == ND30,
            "profile": rule["profile"] == "administrative",
            "confidence": source.get("confidence") == "official",
            "status": source.get("status") == "in_force",
            "number": source.get("number") == ND30_NUMBER,
            "url": source.get("url") == ND30_URL,
            "scope": source.get("scope") == ND30_SCOPE,
            "checked_at": is_checked_date(source.get("checked_at")),
            "locator": isinstance(rule.get("locator"), str) and bool(rule["locator"].strip()),
        }
        errors.extend(f"{rule_id}: căn cứ law không hợp lệ ({field})" for field, valid in required.items() if not valid)
    return errors


def unconfirmed_source_errors(sources):
    confidence_by_id = {source["id"]: source.get("confidence") for source in sources}
    return sorted(source_id for source_id in UNCONFIRMED_IDS if confidence_by_id.get(source_id) != "unconfirmed")


def provenance_errors(provenance):
    if RULES_PATH not in provenance.get("first_party_data", []):
        return [f"file dữ liệu chưa khai trong first_party_data: {RULES_PATH}"]
    return []


class TextRulesTests(unittest.TestCase):
    def test_rule_sources(self):
        self.assertTrue((ROOT / RULES_PATH).is_file(), f"Chưa có bảng quy tắc {RULES_PATH}")
        self.assertEqual(rule_source_errors(load(RULES_PATH)), [])

    def test_rule_catalog_has_the_agreed_ids_and_fields(self):
        data = load(RULES_PATH)
        self.assertEqual(data["review_after_days"], 180)
        self.assertEqual(len(data["rules"]), 17)
        self.assertEqual({rule["id"] for rule in data["rules"]}, RULE_BASES.keys())
        for rule in data["rules"]:
            rule_id = rule["id"]
            with self.subTest(rule=rule_id):
                self.assertLessEqual(RULE_FIELDS, rule.keys())
                self.assertIs(rule["checkable"], True)
                for field in ("source", "locator", "message"):
                    self.assertTrue(rule[field].strip(), f"{rule_id}: {field} rỗng")
                profile = "general" if rule_id in GENERAL_IDS else "administrative"
                self.assertEqual(rule["profile"], profile)
                self.assertEqual(reviewed_rule_errors(rule), [])

    def test_catalog_has_no_internal_project_references(self):
        data = load(RULES_PATH)
        self.assertIsNone(INTERNAL_REFERENCES.search(json.dumps(data, ensure_ascii=False)))

    def test_messages_and_nonlegal_explanations_are_one_sentence(self):
        for rule in load(RULES_PATH)["rules"]:
            with self.subTest(rule=rule["id"]):
                if rule["id"] == "nd30-basis-ending":
                    regulation, separator, guidance = rule["message"].partition(". ")
                    self.assertTrue(separator)
                    self.assertTrue(is_single_sentence(regulation + "."), regulation)
                    self.assertTrue(is_single_sentence(guidance), guidance)
                else:
                    self.assertTrue(is_single_sentence(rule["message"]), rule["message"])
                if rule["basis"] != "law":
                    self.assertTrue(is_single_sentence(rule["locator"]), rule["locator"])

    def test_basis_paragraph_message_distinguishes_line_breaks_and_markdown(self):
        messages = {rule["id"]: rule["message"] for rule in load(RULES_PATH)["rules"]}
        self.assertEqual(
            messages["nd30-basis-paragraph"],
            "Theo Nghị định 30, sau mỗi căn cứ phải xuống dòng, hãy tách hai căn cứ đang viết chung thành hai đoạn Markdown.",
        )

    def test_law_ending_message_covers_only_endings_of_legal_bases(self):
        rules = {rule["id"]: rule for rule in load(RULES_PATH)["rules"]}
        message = rules["nd30-basis-ending"]["message"]
        self.assertNotRegex(message, r"Theo đề nghị của|quy ước|mẫu quyết định")
        # Căn cứ cuối còn dòng đề nghị đứng sau thì cần «;»: không hứa dấu chấm cho riêng căn cứ cuối.
        self.assertNotIn("căn cứ cuối", message)
        for fragment in ("Nghị định 30", "chấm phẩy", "dòng cuối cùng của khối kết bằng dấu chấm"):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, message)
        regulation, separator, guidance = message.partition(". ")
        self.assertTrue(separator)
        self.assertIn("mỗi căn cứ", regulation)
        self.assertNotIn("khối", regulation)
        self.assertTrue(guidance.startswith("Hãy sửa dấu cuối"))
        self.assertIn("vị trí trong khối", guidance)

    def test_proposal_ending_message_and_locator_anchor_the_studio_convention(self):
        rules = {rule["id"]: rule for rule in load(RULES_PATH)["rules"]}
        self.assertIn("basis-proposal-ending", rules)
        proposal = rules["basis-proposal-ending"]
        self.assertEqual(proposal["source"], ND30)
        self.assertIn("Mẫu 1.2", proposal["locator"])
        self.assertIn("Phụ lục III", proposal["locator"])
        for fragment in ("Theo đề nghị của", "xưởng viết", "quy ước", "mẫu quyết định 1.2", "chấm phẩy", "dấu chấm"):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment.casefold(), proposal["message"].casefold())

    def test_source_catalog_includes_all_eleven_research_sources(self):
        sources = load(RULES_PATH)["sources"]
        self.assertLessEqual(SOURCE_NUMBERS.keys(), {source["id"] for source in sources})
        for source in sources:
            with self.subTest(source=source["id"]):
                self.assertLessEqual(SOURCE_FIELDS, source.keys())
                self.assertIn(source["confidence"], {"official", "secondary", "unconfirmed"})
                self.assertEqual(source["checked_at"], RESEARCH_CHECKED_AT)
                if source["id"] in SOURCE_NUMBERS:
                    self.assertEqual(source["number"], SOURCE_NUMBERS[source["id"]])
                if source["effective_from"] is not None:
                    self.assertTrue(is_iso_date(source["effective_from"]))

    def test_nd55_scope_matches_the_reviewed_evidence(self):
        nd55 = next(source for source in load(RULES_PATH)["sources"] if source["id"] == "nd55")
        self.assertEqual(
            nd55["scope"],
            "Điều 6 quy định cách trình bày hợp đồng giấy với người tiêu dùng và hợp đồng theo mẫu.",
        )

    def test_nd30_scope_separates_article_2_from_repo_interpretation(self):
        nd30 = next(source for source in load(RULES_PATH)["sources"] if source["id"] == ND30)
        self.assertEqual(nd30["scope"], ND30_SCOPE)

    def test_unconfirmed_research_sources_keep_their_label(self):
        self.assertEqual(unconfirmed_source_errors(load(RULES_PATH)["sources"]), [])

    def test_rules_data_is_declared_in_provenance(self):
        self.assertEqual(provenance_errors(load("provenance.json")), [])


class TextRuleValidationTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "id": ND30,
            "number": ND30_NUMBER,
            "url": ND30_URL,
            "scope": ND30_SCOPE,
            "status": "in_force",
            "checked_at": RESEARCH_CHECKED_AT,
            "confidence": "official",
        }
        self.rule = {
            "id": "nd30-test-rule",
            "profile": "administrative",
            "basis": "law",
            "source": ND30,
            "locator": "Phụ lục I, Phần I, Mục II, điểm c mục 3",
        }
        self.data = {"sources": [self.source], "rules": [self.rule]}

    def test_complete_official_law_data_is_accepted(self):
        self.assertEqual(rule_source_errors(self.data), [])

    def test_law_rejects_missing_citation_fields(self):
        for field in ("locator", "scope", "url", "number", "checked_at", "status"):
            with self.subTest(field=field):
                data = deepcopy(self.data)
                entry = data["rules"][0] if field == "locator" else data["sources"][0]
                del entry[field]
                self.assertEqual(rule_source_errors(data), [f"nd30-test-rule: căn cứ law không hợp lệ ({field})"])

    def test_law_rejects_unreliable_sources(self):
        mutations = (
            ("confidence", "secondary"),
            ("confidence", "unconfirmed"),
            ("status", "unconfirmed"),
            ("url", "https://example.org/nghi-dinh-30"),
            ("checked_at", "2026-02-30"),
            ("number", "31/2020/NĐ-CP"),
            ("scope", ND30_SCOPE.rsplit("\n", 1)[0]),
        )
        for field, value in mutations:
            with self.subTest(field=field, value=value):
                data = deepcopy(self.data)
                data["sources"][0][field] = value
                self.assertEqual(rule_source_errors(data), [f"nd30-test-rule: căn cứ law không hợp lệ ({field})"])

    def test_review_rejects_the_decision_line_promoted_to_law(self):
        rule = {"id": "nd30-decision-line", "basis": "law"}
        self.assertEqual(reviewed_rule_errors(rule), ["nd30-decision-line: basis lệch nhãn đã rà"])

    def test_review_rejects_a_nonempty_wrong_law_locator(self):
        rule = {"id": "nd30-date-leading-zero", "basis": "law", "locator": "Điều 999"}
        self.assertEqual(reviewed_rule_errors(rule), ["nd30-date-leading-zero: locator lệch căn cứ đã rà"])

    def test_review_rejects_valid_dates_other_than_the_day_checked(self):
        self.assertTrue(is_checked_date(RESEARCH_CHECKED_AT))
        for wrong_date in ("2020-01-01", "2099-01-01"):
            with self.subTest(checked_at=wrong_date):
                self.source["checked_at"] = wrong_date
                self.assertFalse(is_checked_date(wrong_date))
                self.assertEqual(rule_source_errors(self.data), ["nd30-test-rule: căn cứ law không hợp lệ (checked_at)"])

    def test_only_nd30_can_ground_a_law_rule(self):
        self.source["id"] = self.rule["source"] = "another-decree"
        self.assertEqual(rule_source_errors(self.data), ["nd30-test-rule: căn cứ law không hợp lệ (source)"])

    def test_law_cannot_run_in_the_general_profile(self):
        self.rule["profile"] = "general"
        self.assertEqual(rule_source_errors(self.data), ["nd30-test-rule: căn cứ law không hợp lệ (profile)"])

    def test_duplicate_source_and_rule_ids_are_rejected(self):
        self.data["sources"].append(self.source.copy())
        self.data["rules"].append(self.rule.copy())
        self.assertEqual(rule_source_errors(self.data), ["nguồn trùng id: nd30", "quy tắc trùng id: nd30-test-rule"])

    def test_unknown_source_is_rejected(self):
        self.rule["source"] = "missing"
        self.assertEqual(rule_source_errors(self.data), ["nd30-test-rule: không tìm thấy nguồn missing"])

    def test_unconfirmed_sources_cannot_be_relabelled_as_official(self):
        sources = [{"id": source_id, "confidence": "unconfirmed"} for source_id in sorted(UNCONFIRMED_IDS)]
        self.assertEqual(unconfirmed_source_errors(sources), [])
        for source in sources:
            with self.subTest(source=source["id"]):
                wrong = {**source, "confidence": "official"}
                others = [entry for entry in sources if entry is not source]
                self.assertEqual(unconfirmed_source_errors(others + [wrong]), [source["id"]])

    def test_provenance_requires_the_exact_first_party_path(self):
        self.assertEqual(provenance_errors({"first_party_data": [RULES_PATH]}), [])
        self.assertTrue(provenance_errors({"first_party_data": ["vi-text-rules.json"]}))
