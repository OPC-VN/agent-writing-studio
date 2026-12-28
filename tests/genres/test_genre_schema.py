"""Kiểm hợp đồng `shared/genres/*.md` theo `shared/genres/_schema.md`.

Test này là cổng chặn của Phase 0: hồ sơ thể loại là DỮ LIỆU, nên nó phải parse được
bằng máy. Nếu một hồ sơ không qua đây thì bốn skill viết không có gì để đọc.
"""

import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
GENRES_DIR = ROOT / "shared/genres"
SCHEMA_DOC = GENRES_DIR / "_schema.md"

SECTION_TITLES = {
    1: "Intent và bối cảnh",
    2: "Khung viết",
    3: "Rubric chất lượng",
    4: "Quy tắc biên tập",
    5: "Must-have cho forensics",
}

REQUIRED_KEYS = {
    1: {"required_inputs", "intent_questions", "audience_fields", "stop_if_missing"},
    2: {"structures", "default_structure", "anti_llm_defaults", "outline_depth", "outline_layers"},
    3: {"criteria", "lenses", "blind_referee"},
    4: {
        "preserve",
        "moves_allowed",
        "moves_forbidden",
        "tell_families",
        "voice_priority",
    },
    5: {"must_have", "genre_baseline"},
}

# Danh mục lăng kính. Nguồn thật sẽ là `skills/03-critique/references/01-lenses.md`
# (Phase 2); khi file đó tồn tại, test đọc từ đó và danh sách dưới chỉ còn là dự phòng.
LENS_CATALOGUE_FALLBACK = {
    "fallacy_scan",
    "claim_check",
    "task_response",
    "source_reliability",
    "source_independence",
    "balance_check",
    "method_rigor",
    "plot_consistency",
    "character_consistency",
    "pacing_curve",
    "three_chapter_selfcheck",
    "value_density",
    "retention",
}

# Hồ sơ đầy đủ (đủ §1–§5) và hồ sơ một phần (chỉ §5). Danh sách này là hợp đồng của Phase 1b:
# thêm thể loại mới thì thêm vào đây, nhưng không được HẠ một hồ sơ full xuống partial mà không ai biết.
FULL_GENRES = {"administrative", "essay", "research", "novel", "journalism", "blog"}
PARTIAL_GENRES = {
    "commentary",
    "thesis-proposal",
    "internship-report",
    "teaching-initiative",
}

HEADING = re.compile(r"(?m)^##\s+(\d)\.\s+(.+?)\s*$")
YAML_BLOCK = re.compile(r"(?ms)^```yaml\r?\n(.*?)^```\s*$")


def lens_catalogue():
    """Danh mục lăng kính: đọc từ reference của trục 3 nếu đã có, nếu chưa thì dùng bản dự phòng."""
    reference = ROOT / "skills/03-critique/references/01-lenses.md"
    if not reference.is_file():
        return LENS_CATALOGUE_FALLBACK
    text = reference.read_text(encoding="utf-8")
    found = set(re.findall(r"`([a-z][a-z0-9_]+)`", text))
    return found & LENS_CATALOGUE_FALLBACK or LENS_CATALOGUE_FALLBACK


def genre_files():
    return sorted(p for p in GENRES_DIR.glob("*.md") if p.name != "_schema.md")


def split_sections(text):
    """Trả {số mục: (tiêu đề, thân mục)} theo các heading `## N. …`."""
    matches = list(HEADING.finditer(text))
    sections = {}
    for index, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections[number] = (match.group(2), text[match.end(): end])
    return sections


class GenreSchemaTests(unittest.TestCase):
    def test_administrative_asks_both_signing_levels(self):
        text = (GENRES_DIR / "administrative.md").read_text(encoding="utf-8")
        intake = yaml.safe_load(YAML_BLOCK.findall(split_sections(text)[1][1])[0])
        questions = "\n".join(intake["intent_questions"])
        for term in ("signer_roles[]", "authority", "principal", "TM. rồi KT.", "TL. rồi KT.",
                     "người đứng đầu đơn vị", "Chức vụ thực tế của người ký"):
            self.assertIn(term, questions)
        for term in ("`signer_authority`", "`signer_principal`", "Khung chỉ ghi một tư cách"):
            self.assertNotIn(term, text)

    def test_administrative_intake_and_sources_require_evidence_for_proposals(self):
        text = (GENRES_DIR / "administrative.md").read_text(encoding="utf-8")
        sections = split_sections(text)
        intake = yaml.safe_load(YAML_BLOCK.findall(sections[1][1])[0])
        questions = "\n".join(intake["intent_questions"])
        self.assertIn("Tài liệu nào xác nhận từng căn cứ và đề nghị?", questions)
        self.assertIn("căn cứ nào cho thẩm quyền ban hành?", questions)
        criteria = yaml.safe_load(YAML_BLOCK.findall(sections[3][1])[0])["criteria"]
        sources = next(item for item in criteria if item["id"] == "sources")
        self.assertEqual(sources["evidence"], "Nguồn của từng dữ kiện chính, từng căn cứ, từng đề nghị, quyền ký và thẩm quyền ban hành của quyết định")
        self.assertEqual(sources["question"], "Dữ kiện, căn cứ, đề nghị hay quyền ký nào thiếu nguồn, căn cứ nào chưa kiểm hiệu lực? Với quyết định, đã xác nhận thẩm quyền ban hành chưa?")

    def test_schema_doc_exists_and_lists_five_sections(self):
        self.assertTrue(SCHEMA_DOC.is_file(), "Thiếu shared/genres/_schema.md")
        doc = SCHEMA_DOC.read_text(encoding="utf-8")
        for number, title in SECTION_TITLES.items():
            self.assertIn(f"§{number} ·", doc, f"_schema.md chưa mô tả mục §{number}")
            self.assertIn(title, doc, f"_schema.md chưa nêu tên mục §{number}")
        for keys in REQUIRED_KEYS.values():
            for key in keys:
                self.assertIn(f"`{key}`", doc, f"_schema.md chưa giải thích khoá {key}")

    def test_at_least_one_genre_profile_exists(self):
        self.assertTrue(genre_files(), "Chưa có hồ sơ thể loại nào trong shared/genres/")

    def test_every_genre_profile_matches_schema(self):
        catalogue = lens_catalogue()
        for path in genre_files():
            with self.subTest(genre=path.name):
                text = path.read_text(encoding="utf-8")
                sections = split_sections(text)
                present = sorted(sections)

                # full = đủ 1..5; partial = CHỈ có §5. Không có tổ hợp thứ ba.
                if present == [5]:
                    expected = [5]
                else:
                    expected = [1, 2, 3, 4, 5]
                self.assertEqual(
                    present,
                    expected,
                    f"{path.name}: hồ sơ phải có đủ ## 1.–## 5., hoặc chỉ ## 5. (partial)",
                )

                for number in expected:
                    title, body = sections[number]
                    self.assertEqual(
                        title,
                        SECTION_TITLES[number],
                        f"{path.name} §{number}: tên mục phải là '{SECTION_TITLES[number]}'",
                    )
                    blocks = YAML_BLOCK.findall(body)
                    self.assertEqual(
                        len(blocks),
                        1,
                        f"{path.name} §{number}: phải có đúng một khối yaml, đang có {len(blocks)}",
                    )
                    data = yaml.safe_load(blocks[0])
                    self.assertIsInstance(
                        data, dict, f"{path.name} §{number}: khối yaml phải là mapping"
                    )
                    missing = REQUIRED_KEYS[number] - set(data)
                    self.assertFalse(
                        missing,
                        f"{path.name} §{number}: thiếu khoá {sorted(missing)}",
                    )
                    self.check_section(path.name, number, data, catalogue)

    def check_section(self, name, number, data, catalogue):
        if number == 1:
            for key in REQUIRED_KEYS[1]:
                self.assertIsInstance(data[key], list, f"{name} §1: {key} phải là list")
            self.assertTrue(data["intent_questions"], f"{name} §1: intent_questions rỗng")
            self.assertTrue(data["stop_if_missing"], f"{name} §1: stop_if_missing rỗng")

        if number == 2:
            self.assertIsInstance(data["structures"], list)
            ids = []
            for item in data["structures"]:
                self.assertIsInstance(item, dict, f"{name} §2: mỗi structure phải là mapping")
                self.assertIn("id", item)
                self.assertIn("parts", item)
                self.assertIsInstance(item["parts"], list)
                self.assertTrue(item["parts"], f"{name} §2: structure {item['id']} rỗng parts")
                ids.append(item["id"])
            self.assertIn(
                data["default_structure"],
                ids,
                f"{name} §2: default_structure phải là một id trong structures",
            )
            self.assertIsInstance(data["anti_llm_defaults"], list)
            self.assertIsInstance(data["outline_depth"], int)
            self.assertGreaterEqual(data["outline_depth"], 1)
            # Skill ép SỐ tầng, hồ sơ thể loại khai NGHĨA từng tầng. Lệch số mục là hợp đồng
            # gãy: trục 2 duyệt ba tầng trong khi hồ sơ chỉ nói được nghĩa của hai.
            self.assertIsInstance(data["outline_layers"], list, f"{name} §2: outline_layers phải là list")
            self.assertEqual(
                len(data["outline_layers"]),
                data["outline_depth"],
                f"{name} §2: outline_layers phải có đúng outline_depth mục",
            )
            for layer in data["outline_layers"]:
                self.assertTrue(
                    str(layer).strip(),
                    f"{name} §2: outline_layers có mục rỗng — tầng không nói được nghĩa thì không duyệt được",
                )

        if number == 3:
            self.assertIsInstance(data["criteria"], list)
            self.assertTrue(data["criteria"], f"{name} §3: criteria rỗng")
            seen = set()
            for item in data["criteria"]:
                self.assertIsInstance(item, dict)
                missing = {"id", "name", "evidence", "question"} - set(item)
                self.assertFalse(missing, f"{name} §3: criterion thiếu {sorted(missing)}")
                self.assertNotIn(item["id"], seen, f"{name} §3: trùng id {item['id']}")
                seen.add(item["id"])
                self.assertTrue(
                    str(item["question"]).strip().endswith("?"),
                    f"{name} §3: criterion {item['id']} phải hỏi một câu hỏi thật",
                )
            self.assertIsInstance(data["lenses"], list)
            unknown = set(data["lenses"]) - catalogue
            self.assertFalse(
                unknown,
                f"{name} §3: lăng kính ngoài danh mục {sorted(unknown)}",
            )
            self.assertIsInstance(data["blind_referee"], bool)

        if number == 4:
            for key in ("preserve", "moves_allowed", "moves_forbidden", "tell_families"):
                self.assertIsInstance(data[key], list, f"{name} §4: {key} phải là list")
            self.assertTrue(data["preserve"], f"{name} §4: preserve rỗng")
            for tell_id in data["tell_families"]:
                self.assertRegex(
                    str(tell_id),
                    r"^T\d{2}$",
                    f"{name} §4: tell_families phải là id dạng T07, gặp {tell_id!r}",
                )
            self.assertEqual(
                data["voice_priority"][:2],
                ["writer_profile", "genre_default"],
                f"{name} §4: writer_profile phải đứng trước genre_default",
            )

        if number == 5:
            self.assertIsInstance(data["must_have"], list)
            self.assertTrue(data["must_have"], f"{name} §5: must_have rỗng")
            levels = set()
            for item in data["must_have"]:
                self.assertIsInstance(item, dict)
                missing = {"level", "statement", "verify"} - set(item)
                self.assertFalse(missing, f"{name} §5: must_have thiếu {sorted(missing)}")
                self.assertIn(
                    item["level"],
                    {"core", "minor"},
                    f"{name} §5: level phải là core hoặc minor, gặp {item['level']!r}",
                )
                levels.add(item["level"])
            self.assertIn("core", levels, f"{name} §5: phải có ít nhất một must_have core")
            baseline = data["genre_baseline"]
            self.assertIsInstance(baseline, dict, f"{name} §5: genre_baseline phải là mapping")
            self.assertIn("normal_signals", baseline)
            self.assertIsInstance(baseline["normal_signals"], list)

    def test_the_ten_expected_profiles_exist_with_the_expected_shape(self):
        """5 hồ sơ đầy đủ + 4 hồ sơ một phần. Đây là sản phẩm của Phase 1b."""
        present = {path.stem for path in genre_files()}
        missing = (FULL_GENRES | PARTIAL_GENRES) - present
        self.assertFalse(missing, f"Thiếu hồ sơ thể loại: {sorted(missing)}")
        for slug in sorted(FULL_GENRES | PARTIAL_GENRES):
            with self.subTest(genre=slug):
                sections = split_sections(
                    (GENRES_DIR / f"{slug}.md").read_text(encoding="utf-8")
                )
                expected = [5] if slug in PARTIAL_GENRES else [1, 2, 3, 4, 5]
                self.assertEqual(
                    sorted(sections),
                    expected,
                    f"{slug}.md: hồ sơ {'partial' if slug in PARTIAL_GENRES else 'full'} sai hình dạng",
                )

    def test_every_section_opens_with_the_sentence_saying_who_reads_it(self):
        """Tiêu chí nghiệm thu spec §4: mỗi mục mở đầu bằng 'Trục N đọc mục này để …'."""
        for path in genre_files():
            sections = split_sections(path.read_text(encoding="utf-8"))
            for number, (_, body) in sections.items():
                with self.subTest(genre=path.name, section=number):
                    self.assertTrue(
                        body.lstrip().startswith(f"Trục {number} đọc mục này để"),
                        f"{path.name} §{number}: mục phải mở bằng 'Trục {number} đọc mục này để …'",
                    )

    def test_every_genre_baseline_slug_in_the_tells_registry_has_a_profile(self):
        """Baseline trỏ tới thể loại không có hồ sơ = trục 5 không tìm được §5 để hạ tín hiệu.

        Lỗi này im lặng: `polish_check.py` chỉ ghi 'KHÔNG đọc được' rồi chạy tiếp, nên
        không có test thì không ai biết. Nguồn: cổng Phase 0 (Fable, 30/08).
        """
        registry_path = ROOT / "shared/rules/vi-ai-tells.json"
        if not registry_path.is_file():
            self.skipTest("Chưa có shared/rules/vi-ai-tells.json")
        import json

        slugs = set()
        for entry in json.loads(registry_path.read_text(encoding="utf-8"))["entries"]:
            slugs.update(entry.get("genre_baseline", []))
        self.assertTrue(slugs, "Không mục tell nào khai genre_baseline")
        present = {path.stem for path in genre_files()}
        orphan = slugs - present
        self.assertFalse(
            orphan,
            f"genre_baseline trỏ tới thể loại không có hồ sơ shared/genres/<slug>.md: {sorted(orphan)}",
        )

    def test_tell_families_reference_real_entries(self):
        registry_path = ROOT / "shared/rules/vi-ai-tells.json"
        if not registry_path.is_file():
            self.skipTest("Chưa có shared/rules/vi-ai-tells.json")
        import json

        known = {
            entry["id"]
            for entry in json.loads(registry_path.read_text(encoding="utf-8"))["entries"]
        }
        for path in genre_files():
            sections = split_sections(path.read_text(encoding="utf-8"))
            if 4 not in sections:
                continue
            blocks = YAML_BLOCK.findall(sections[4][1])
            data = yaml.safe_load(blocks[0])
            unknown = set(data["tell_families"]) - known
            self.assertFalse(
                unknown,
                f"{path.name} §4: tell_families trỏ tới id không có trong vi-ai-tells.json: {sorted(unknown)}",
            )


class PartialGenreWriteWithTests(unittest.TestCase):
    """Hồ sơ một phần khai `write_with`: trục 1–4 dùng §1–§4 của hồ sơ đầy đủ đó."""

    WRITE_WITH = {
        "commentary": "essay",
        "internship-report": "research",
        "teaching-initiative": "research",
        "thesis-proposal": "research",
    }
    # Câu cũ: nói các trục viết không đọc, hay chỉ trục 5 dùng hồ sơ một phần.
    STALE = re.compile(
        r"[Tt]rục (1[–-][34]|2|1 đến trục 4) không đọc"
        r"|riêng (cho )?(trục 5|giám định|giai đoạn giám định)"
        r"|chỉ dùng cho trục 5"
        r"|audit section only"
        r"|\(axis 5 only\)|\(chỉ trục 5\)"
    )

    def yaml_of(self, slug):
        sections = split_sections((GENRES_DIR / f"{slug}.md").read_text(encoding="utf-8"))
        return yaml.safe_load(YAML_BLOCK.findall(sections[5][1])[0])

    def test_each_partial_profile_points_at_a_full_one(self):
        self.assertEqual(set(self.WRITE_WITH), PARTIAL_GENRES)
        for slug, target in self.WRITE_WITH.items():
            with self.subTest(genre=slug):
                self.assertEqual(self.yaml_of(slug).get("write_with"), target)
                self.assertIn(target, FULL_GENRES)
                self.assertTrue((GENRES_DIR / f"{target}.md").is_file())

    def test_full_profiles_do_not_declare_it(self):
        for slug in sorted(FULL_GENRES):
            with self.subTest(genre=slug):
                self.assertNotIn("write_with", self.yaml_of(slug))

    def test_schema_doc_explains_the_key_and_where_the_choice_is_recorded(self):
        doc = SCHEMA_DOC.read_text(encoding="utf-8")
        for token in ("`write_with`", "`constraints[]`", "`self_checks[]`",
                      "`limitations[]`", "`warnings[]`"):
            with self.subTest(token=token):
                self.assertIn(token, doc)

    def test_no_document_still_says_the_writing_axes_skip_partial_profiles(self):
        paths = [ROOT / name for name in ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md")]
        for folder in ("shared", "docs", "skills"):
            paths += sorted((ROOT / folder).rglob("*.md"))
        for path in paths:
            text = " ".join(path.read_text(encoding="utf-8").replace("*", "").split())
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                found = self.STALE.search(text)
                self.assertIsNone(found, found and found.group(0))


class WriteWithReachesEveryWritingStepTests(unittest.TestCase):
    """Hồ sơ một phần chỉ dùng được khi từng bước viết biết theo `write_with`."""

    def test_every_writing_step_names_the_key(self):
        for relative in ("skills/01-context-architect/SKILL.md", "skills/02-cowriter/SKILL.md",
                         "skills/03-critique/SKILL.md",
                         "skills/04-humanizer/references/02-protected-zones.md"):
            with self.subTest(file=relative):
                self.assertIn("`write_with`", (ROOT / relative).read_text(encoding="utf-8"))

    def test_the_editing_step_points_at_the_section_that_names_it(self):
        skill = (ROOT / "skills/04-humanizer/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("thiếu `§4`: `references/02` mục 2", skill)
        zones = (ROOT / "skills/04-humanizer/references/02-protected-zones.md").read_text(encoding="utf-8")
        second = zones[zones.index("## 2. "):zones.index("## 3. ")]
        self.assertIn("`write_with`", second)

    def test_the_new_genre_checklist_asks_for_the_key(self):
        self.assertIn("- [ ] Hồ sơ `partial` khai `write_with` trỏ một hồ sơ `full`.",
                      (ROOT / "docs/GENRES.md").read_text(encoding="utf-8"))


class BorrowedProfileRuleTests(unittest.TestCase):
    """Dùng hồ sơ thay không được đổi thể loại của bài hay chấm oan thể loại đó."""

    def read(self, relative):
        return " ".join((ROOT / relative).read_text(encoding="utf-8").split())

    def test_genre_stays_and_its_baseline_is_not_an_error(self):
        doc = self.read("shared/genres/_schema.md")
        self.assertIn(
            "`genre` ở mọi file vẫn là slug của chính thể loại; không thay bằng slug của "
            "`write_with`. Trục 3 không coi tín hiệu trong `genre_baseline` đó là lỗi.",
            doc,
        )

    def test_the_user_is_told_which_profile_stands_in(self):
        for relative in ("shared/genres/_schema.md",
                         "skills/02-cowriter/references/04-anti-llm-patterns.md"):
            with self.subTest(path=relative):
                text = self.read(relative)
                self.assertIn("nói với người dùng một câu", text)
                self.assertIn("thể loại này chưa có hồ sơ viết riêng, đang dùng hồ sơ <slug>", text)

    def test_criteria_that_cannot_apply_are_left_out_not_zeroed(self):
        rubric = self.read("skills/03-critique/references/04-rubric-samples.md")
        self.assertIn(
            "Tiêu chí của hồ sơ dùng thay không áp được cho thể loại này (đề cương chưa có kết quả) "
            "thì không đưa vào `criteria_scores[]`: không cho 0, không tự suy ra điểm; ghi tên tiêu "
            "chí và lý do vào `limitations[]`.",
            rubric,
        )
        self.assertIn("dựa dữ liệu thì lấy `research`, dựa lập luận thì lấy `essay`", rubric)
        self.assertIn(
            "phủ hết `criteria[]` áp được của `§3`", self.read("skills/03-critique/SKILL.md")
        )

    def test_critique_results_never_travel_without_their_limits(self):
        command = self.read("commands/03-critique.md")
        output = command.split("## Đầu ra", 1)[1].split("## ", 1)[0]
        self.assertIn(
            "Đưa kết quả chấm cho ai, dưới dạng nào, cũng kèm nguyên `limitations[]`; "
            "`blind_referee: false` thì nói rõ.",
            output,
        )


if __name__ == "__main__":
    unittest.main()
