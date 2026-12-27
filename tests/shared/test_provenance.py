"""NOTICE + `provenance.json`: thứ repo mang theo và thứ nó gọi tới đều có nguồn và giấy phép.

Hỏng kiểu này thì hỏng im lặng: ai đó chép một bộ dữ liệu ngoài vào mà không khai, thêm một thư viện tuỳ
chọn mà NOTICE không kể, hay gỡ lời ghi công vì "trông gọn hơn". Test khoá:

1. mọi file git theo dõi không phải `.md`, `.py` nằm ở đúng một trong hai danh sách `bundled` (của bên thứ
   ba) và `first_party_data` (repo tự soạn); file nào mang dấu của bên thứ ba thì phải ở `bundled`;
2. mọi mục `bundled` đủ file, mã băm (nội dung chuẩn hoá LF), commit nguồn, tên nguồn, giấy phép, lời ghi
   công, và NOTICE nêu; NOTICE nói repo không mang dữ liệu khi và chỉ khi `bundled` rỗng;
3. mọi thư viện tuỳ chọn mà `studio.py doctor` kiểm và mọi dòng `requirements-dev.txt` đều có trong
   `runtime_optional` kèm giấy phép, và NOTICE nhắc tên chúng;
4. không thành phần nào tự nhận là đi kèm mà thật ra là thư viện ngoài.

File này được miễn dò dấu vì mang mục mẫu.
"""

import hashlib
import importlib.util
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
HEX40 = re.compile(r"^[0-9a-f]{40}$")
NO_THIRD_PARTY = "Repo này không mang theo dữ liệu bên thứ ba."
THIRD_PARTY_MARKS = (
    re.compile(r'"(attribution|license_notice|copyright_notice|source_repo|thanh_ngu)"\s*:'),
    re.compile(r"Permission is hereby granted"),
)
COPYRIGHT_PREFIX = re.compile(
    r"(?i)(?:copyright\s*(?:\(c\)|©)?\s*\d{4}(?:\s*[-–]\s*\d{4})?|©\s*\d{4}(?:\s*[-–]\s*\d{4})?"
    r"|©(?!\s*\d{4}))\s*,?\s*"
)
COPYRIGHT_SUFFIX = re.compile(r"(?:\.(?=\s|$)|[`*]|</|\s+[–—]\s+)")
COPYRIGHT_JOINER = re.compile(r"(?:[,;–—-]|\s+(?:and|và))\s*$", re.IGNORECASE)
# Ô giấy phép khác MIT trong file dữ liệu: JSON ở bất kỳ đâu, hoặc dòng `license:` của YAML/CFF.
OTHER_LICENSE = (
    re.compile(r'"license"\s*:\s*(?!"MIT")\S'),
    re.compile(r'(?m)^license:[ \t]*(?!"?MIT"?[ \t]*\r?$)\S'),
)
# Miễn dò dấu: nêu tên từng file, không miễn theo thư mục hay đuôi file.
MARK_EXEMPT = {"LICENSE", "tests/shared/test_provenance.py"}
# Giấy phép được phép và câu bắt buộc của nó. Tên khác, kể cả «MIT License», là đỏ.
LICENSES = {"MIT": ("Permission is hereby granted",
                    "The above copyright notice and this permission notice shall be included",
                    "WITHOUT WARRANTY OF ANY KIND")}


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def studio_module():
    spec = importlib.util.spec_from_file_location("studio_for_provenance", ROOT / "studio.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def dotted(data, dotted_path):
    for key in dotted_path.split("."):
        data = data.get(key, {}) if isinstance(data, dict) else {}
    return data if isinstance(data, str) else ""


def tracked_files(root: Path):
    """Mọi file git theo dõi, cộng file mới chưa add. git lỗi thì ném, không bỏ qua."""
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return sorted(name for name in set(listed.split("\0")) if name and (root / name).is_file())


def copyright_holders(text: str):
    notices = list(COPYRIGHT_PREFIX.finditer(text))
    for index, notice in enumerate(notices):
        next_notice = notices[index + 1] if index + 1 < len(notices) else None
        end = next_notice.start() if next_notice else len(text)
        lines = text[notice.end():end].splitlines()
        if not lines:
            continue
        holder = lines[0].strip()
        if next_notice and len(lines) == 1:
            holder = COPYRIGHT_JOINER.sub("", holder)
        if holder.strip():
            yield " ".join(holder.split())


def has_mark(path: Path, owners: set[str]) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False
    flattened = " ".join(text.split())
    if any(mark.search(flattened) for mark in THIRD_PARTY_MARKS):
        return True
    if any(not any(holder == owner or (
        holder.startswith(owner) and COPYRIGHT_SUFFIX.match(holder[len(owner):])
    ) for owner in owners) for holder in copyright_holders(text)):
        return True

    # Giữ phép dò cũ trên chữ đã gộp khoảng trắng, kể cả trường hợp có dấu phẩy hoặc dải năm.
    names = "|".join(re.escape(owner) for owner in sorted(owners))
    ignore_owners = f"(?!{names})" if names else ""
    return re.search(COPYRIGHT_PREFIX.pattern + ignore_owners + r"\S", flattened) is not None


def other_license(root: Path, name) -> bool:
    try:
        text = (root / name).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False
    if name == "provenance.json":  # `runtime_optional` kê giấy phép của thư viện không đi kèm
        data = json.loads(text)
        data.pop("runtime_optional", None)
        text = json.dumps(data)
    return any(mark.search(text) for mark in OTHER_LICENSE)


def entry_errors(root: Path, item, notice):
    """Đã khai thì phải đủ, bất kể giấy phép."""
    path = root / item["path"]
    if not path.is_file():
        return ["thiếu file"]
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = [] if sha256_lf(path) == item["sha256"] else ["mã băm lệch"]
    errors += [] if item["path"] in notice else ["NOTICE không nêu"]
    errors += [f"thiếu {field}" for field in ("upstream_commit_field", "upstream_blob_field")
               if not HEX40.match(dotted(data, item[field]))]
    errors += [] if dotted(data, "attribution.license") == item["license"] else ["giấy phép lệch"]
    errors += [] if dotted(data, "attribution.source_repo").strip() else ["thiếu nguồn"]
    line = dotted(data, "attribution.copyright_notice")
    grant = dotted(data, "attribution.license_notice")
    errors += [] if re.match(r"(?i)^copyright \(c\) \d{4} ", line) else ["thiếu dòng bản quyền"]
    errors += [] if grant.strip() else ["thiếu lời cấp phép"]
    if item["license"] not in LICENSES:
        errors.append(f"giấy phép ngoài danh sách: {item['license']}")
    errors += [f"thiếu câu của giấy phép: {part[:20]}" for part in LICENSES.get(item["license"], ())
               if part not in grant]
    return errors


def data_errors(root: Path):
    """Khai và thực tế có khớp nhau không: cả mục đã khai lẫn file quên khai."""
    prov = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    notice = (root / "NOTICE").read_text(encoding="utf-8")
    third = {item["path"] for item in prov["bundled"]}
    own = prov.get("first_party_data", [])
    errors = [f"{item['path']}: {error}" for item in prov["bundled"] for error in entry_errors(root, item, notice)]
    if bool(third) == (NO_THIRD_PARTY in notice):
        errors.append("NOTICE và bundled nói khác nhau")
    errors += [f"vừa khai của nhà vừa khai bên thứ ba: {name}" for name in sorted(third & set(own))]
    errors += [f"khai hai lần: {name}" for name in sorted({name for name in own if own.count(name) > 1})]
    license_path = root / "LICENSE"
    license_text = license_path.read_text(encoding="utf-8") if license_path.is_file() else ""
    owners = {re.sub(r" \(https?://[^)]+\)$", "", holder) for holder in copyright_holders(license_text)}
    files = tracked_files(root)
    errors += [f"khai mà không có file: {name}" for name in sorted(set(own) - set(files))]
    for name in files:
        if name in third:
            continue
        if Path(name).suffix not in (".md", ".py") and name not in own:
            errors.append(f"file dữ liệu chưa khai: {name}")
        if name in own and Path(name).suffix not in (".md", ".py") and other_license(root, name):
            errors.append(f"giấy phép khác MIT mà khai là của nhà: {name}")
        if name not in MARK_EXEMPT and has_mark(root / name, owners):
            errors.append(f"có dấu của bên thứ ba mà chưa khai: {name}")
    return errors


SAMPLE_PATH = "shared/rules/kho-mau.json"
SAMPLE_ATTRIBUTION = {
    "source_repo": "example/corpus",
    "license": "MIT",
    "repo_commit": "a" * 40,
    "source_file_blob_sha": "b" * 40,
    "copyright_notice": "Copyright (c) 2025 Example Author",
    "license_notice": "Permission is hereby granted ... The above copyright notice and this permission notice shall be "
                      "included in all copies. THE SOFTWARE IS PROVIDED WITHOUT WARRANTY OF ANY KIND.",
}


def write(root: Path, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
                    encoding="utf-8")


def sample_entry(root: Path, license_name="MIT", **changes):
    """Viết file mẫu rồi trả mục khai khớp với nó. `None` là bỏ ô đó."""
    attribution = {**SAMPLE_ATTRIBUTION, "license": license_name, **changes}
    write(root, SAMPLE_PATH, {"attribution": {k: v for k, v in attribution.items() if v is not None}})
    return {"path": SAMPLE_PATH, "license": license_name, "sha256": sha256_lf(root / SAMPLE_PATH),
            "upstream_commit_field": "attribution.repo_commit",
            "upstream_blob_field": "attribution.source_file_blob_sha"}


class ProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prov = load("provenance.json")
        cls.notice = (ROOT / "NOTICE").read_text(encoding="utf-8")

    def test_notice_points_to_license_and_provenance(self):
        self.assertIn("MIT", self.notice)
        self.assertIn("LICENSE", self.notice)
        self.assertIn("provenance.json", self.notice)
        self.assertTrue((ROOT / "LICENSE").is_file())

    def test_every_declared_entry_is_complete(self):
        for item in self.prov["bundled"]:
            with self.subTest(path=item["path"]):
                self.assertEqual(entry_errors(ROOT, item, self.notice), [])

    def test_every_tracked_data_file_is_declared(self):
        self.assertEqual(data_errors(ROOT), [])

    def test_every_optional_library_is_declared_with_a_license(self):
        declared = {entry["name"].lower(): entry for entry in self.prov["runtime_optional"]}
        wanted = {package.lower() for _, package, _ in studio_module().OPTIONAL_LIBS}
        for line in (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines():
            name = re.split(r"[<>=!~\s\[]", line.strip(), maxsplit=1)[0]
            if name and not name.startswith("#"):
                wanted.add(name.lower())
        for name in sorted(wanted):
            with self.subTest(package=name):
                self.assertIn(name, declared, "thư viện chưa khai trong provenance.json")
                self.assertTrue(declared[name]["license"].strip())
                self.assertFalse(declared[name]["bundled"], "thư viện ngoài không đi kèm repo")
                self.assertIn(declared[name]["name"], self.notice)

    def test_checked_date_is_iso(self):
        self.assertRegex(self.prov["checked"], r"^\d{4}-\d{2}-\d{2}$")

    def test_methods_are_not_vendored(self):
        self.assertIs(self.prov["methods_distilled"]["code_copied"], False)
        self.assertTrue((ROOT / self.prov["methods_distilled"]["fence"]).is_file())

    def test_hash_detector_catches_an_edit(self):
        """Đột biến: đổi một byte thì mã băm phải đổi — không để phép so thành xanh giả."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "du-lieu.json"
            path.write_bytes(b'{"a": 1}\r\n')
            raw = path.read_bytes().replace(b"\r\n", b"\n")
            self.assertNotEqual(hashlib.sha256(raw + b" ").hexdigest(), sha256_lf(path))


class DeclaredEntryTests(unittest.TestCase):
    """Chạy phép kiểm từng mục trên mục mẫu, để `bundled` rỗng không thành xanh rỗng."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def errors(self, item, notice=SAMPLE_PATH):
        return entry_errors(self.root, item, notice)

    def test_a_complete_entry_passes(self):
        self.assertEqual(self.errors(sample_entry(self.root)), [])

    def test_each_missing_part_is_caught(self):
        for expected, changes in (
            ("thiếu dòng bản quyền", {"copyright_notice": None}),
            ("thiếu lời cấp phép", {"license_notice": None}),
            ("thiếu câu của giấy phép", {"license_notice": "Permission is hereby granted"}),
            ("thiếu upstream_commit_field", {"repo_commit": None}),
            ("thiếu upstream_blob_field", {"source_file_blob_sha": "abc"}),
            ("thiếu nguồn", {"source_repo": None}),
        ):
            with self.subTest(expected=expected):
                errors = self.errors(sample_entry(self.root, **changes))
                self.assertTrue(any(error.startswith(expected) for error in errors), errors)

    def test_hash_notice_file_and_license_name_must_match(self):
        item = sample_entry(self.root)
        self.assertEqual(self.errors(dict(item, sha256="0" * 64)), ["mã băm lệch"])
        self.assertEqual(self.errors(item, notice=""), ["NOTICE không nêu"])
        self.assertEqual(self.errors(dict(item, path="shared/rules/khong-co.json")), ["thiếu file"])
        self.assertIn("giấy phép lệch", self.errors(dict(sample_entry(self.root), license="Apache-2.0")))

    def test_a_license_outside_the_list_fails_with_or_without_its_notices(self):
        for name in ("MIT License", "CC-BY-4.0"):
            for changes in ({}, {"copyright_notice": None, "license_notice": None}):
                with self.subTest(license=name, stripped=bool(changes)):
                    errors = self.errors(sample_entry(self.root, name, **changes))
                    self.assertIn(f"giấy phép ngoài danh sách: {name}", errors)


class CopyrightHolderTests(unittest.TestCase):
    def test_second_review_copyright_holder_comes_from_the_repository_license(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ("LICENSE", "NOTICE", "provenance.json", "a.md", "b.md", "c.md", "d.md")
            write(root, "LICENSE", "MIT License\n\nCopyright (c) 2026 Đơn vị mẫu (https://example.org)\n")
            write(root, "NOTICE", NO_THIRD_PARTY)
            write(root, "provenance.json", {"bundled": [], "first_party_data": list(names[:3])})
            write(root, "a.md", "Copyright (c) 2026 Đơn vị mẫu — giấy phép MIT")
            write(root, "b.md", "Copyright (c) 2026 Đơn vị mẫu khác")
            write(root, "c.md", "© 2026 Một bên khác")
            write(root, "d.md", "Copyright (c) 2026\nMột bên khác")
            with patch(f"{__name__}.tracked_files", return_value=names):
                errors = data_errors(root)
            self.assertEqual(set(errors), {
                "có dấu của bên thứ ba mà chưa khai: b.md",
                "có dấu của bên thứ ba mà chưa khai: c.md",
                "có dấu của bên thứ ba mà chưa khai: d.md",
            })


    def test_review_two_checks_each_notice_and_preserves_the_legacy_matches(self):
        owner = "Đơn vị mẫu"
        # Biểu thức trước khi đổi cách đọc tên chủ bản quyền, dùng tên mẫu thay tên trong repo.
        legacy = re.compile(
            r"(?i)(?:copyright\s*(?:\(c\)|©)?\s*\d{4}(?:\s*[-–]\s*\d{4})?|©\s*\d{4}(?:\s*[-–]\s*\d{4})?"
            rf"|©(?!\s*\d{{4}}))\s*,?\s*(?!{re.escape(owner)})\S"
        )
        separators = (". ", ", ", "; ", " and ", " và ", " - ", " — ", "\n")
        notices = ("©", "Copyright", "Copyright ©", "Copyright (c)")
        mixed = [
            separator.join(pair)
            for separator in separators
            for first in notices
            for second in notices
            for pair in ((f"{first} 2026 {owner}", f"{second} 2025 Example Co."),
                         (f"{first} 2025 Example Co.", f"{second} 2026 {owner}"))
        ]
        other = (
            "© Example Co.", "© 2020–2025 Example Co.", "Copyright (c) 2025, Example Co.",
            "Copyright (c) 2025\nExample Co.", f"© 2025 {owner} khác",
            f"Copyright © 2025 Example Co.\n© 2026 {owner}",
            f"© 2020–2025 {owner}", f"© 2025, {owner}", "© 2026 © 2025 Example Co.",
        )
        own = (f"© 2026 {owner}.", f"Copyright (c) 2026 {owner} — giấy phép MIT", f"© 2026 {owner}\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notice.md"
            for text in (*mixed, *other, *own):
                with self.subTest(text=text):
                    path.write_text(text, encoding="utf-8")
                    old_detected = bool(legacy.search(" ".join(text.split())))
                    detected = has_mark(path, {owner})
                    if old_detected or text in mixed or text in other:
                        self.assertTrue(detected)
                    elif text in own:
                        self.assertFalse(detected)
            for separator in separators:
                with self.subTest(separator=separator):
                    text = f"© 2026 {owner}{separator}Copyright 2025 Example Co."
                    first_holder = f"{owner}." if separator == ". " else owner
                    self.assertEqual([first_holder, "Example Co."], list(copyright_holders(text)))

class UndeclaredDataTests(unittest.TestCase):
    """Quên khai thì đỏ, thử trên một kho git tạm."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        write(self.root, "NOTICE", NO_THIRD_PARTY)
        write(self.root, "LICENSE", "Copyright (c) 2026 Đơn vị mẫu")
        self.declare()

    def declare(self, bundled=(), own=("NOTICE", "LICENSE", "provenance.json")):
        write(self.root, "provenance.json", {"bundled": list(bundled), "first_party_data": list(own)})

    def assert_error(self, start):
        errors = data_errors(self.root)
        self.assertTrue(any(error.startswith(start) for error in errors), errors)

    def test_a_clean_repo_passes(self):
        self.assertEqual(data_errors(self.root), [])

    def test_an_undeclared_data_file_fails_wherever_it_sits(self):
        for name in ("shared/rules/kho.json", "data/kho.json", "scripts/kho.csv", "tests/fixtures/kho.json", "kho"):
            with self.subTest(name=name):
                write(self.root, name, {"entries": ["không ghi nguồn gì"]})
                self.assert_error(f"file dữ liệu chưa khai: {name}")
                (self.root / name).unlink()

    def test_a_data_file_under_another_license_is_not_our_own(self):
        """Giới hạn: tệp `.md`, `.py` chép ngoài chỉ ghi tên giấy phép khác (không có dòng bản quyền hay lời
        cấp phép MIT) thì ca không nhận ra."""
        for name, content in (
            ("a.json", {"license": "CC-BY-4.0"}), ("b.json", {"meta": {"license": "Apache-2.0"}}),
            ("c.json", {"license": "MIT License"}), ("d.json", {"license": {"name": "GPL-3.0"}}),
            ("e.yaml", "license: CC-BY-SA-4.0\n"), ("f.cff", "title: x\nlicense: \"Apache-2.0\"\n"),
        ):
            with self.subTest(name=name):
                write(self.root, name, content)
                self.declare(own=("NOTICE", "LICENSE", "provenance.json", name))
                self.assert_error(f"giấy phép khác MIT mà khai là của nhà: {name}")
                (self.root / name).unlink()
                self.declare()

    def test_mit_and_the_library_list_are_not_flagged(self):
        write(self.root, "a.json", {"license": "MIT"})
        write(self.root, "b.cff", "license: MIT\n")
        write(self.root, "provenance.json", {
            "bundled": [], "runtime_optional": [{"name": "x", "license": "Apache-2.0"}],
            "first_party_data": ["NOTICE", "LICENSE", "provenance.json", "a.json", "b.cff"]})
        self.assertEqual(data_errors(self.root), [])

    def test_the_library_list_exemption_covers_nothing_else(self):
        write(self.root, "provenance.json", {
            "bundled": [], "extra": {"license": "CC-BY-4.0"},
            "first_party_data": ["NOTICE", "LICENSE", "provenance.json"]})
        self.assert_error("giấy phép khác MIT mà khai là của nhà: provenance.json")

    def test_a_file_forced_past_gitignore_is_still_seen(self):
        write(self.root, ".gitignore", "kin/\n")
        write(self.root, "kin/kho.json", {})
        subprocess.run(["git", "-C", str(self.root), "add", "-f", "kin/kho.json"], check=True)
        self.assert_error("file dữ liệu chưa khai: kin/kho.json")

    def test_third_party_marks_are_not_excused_by_calling_the_file_our_own(self):
        for name, content in (
            ("a.json", {"attribution": {}}), ("b.json", {"entries": [{"thanh_ngu": "x"}]}),
            ("c.json", {"source_repo": "x"}), ("d.md", "Copyright (c) 2025 Someone Else"),
            ("e.md", "© 2025 Someone Else"), ("f.py", "# copyright 2019-2025 someone else"),
            ("g.md", "Permission is hereby granted"), ("h.md", "© Someone Else"),
        ):
            with self.subTest(name=name):
                write(self.root, name, content)
                self.declare(own=("NOTICE", "LICENSE", "provenance.json",
                                  *([name] if name.endswith(".json") else [])))
                self.assert_error(f"có dấu của bên thứ ba mà chưa khai: {name}")
                (self.root / name).unlink()
                self.declare()

    def test_notice_and_bundled_must_agree(self):
        write(self.root, "NOTICE", "không nói gì")
        self.assert_error("NOTICE và bundled nói khác nhau")
        item = sample_entry(self.root)
        self.declare(bundled=[item])
        write(self.root, "NOTICE", SAMPLE_PATH)
        self.assertEqual(data_errors(self.root), [])
        write(self.root, "NOTICE", f"{SAMPLE_PATH}\n{NO_THIRD_PARTY}")
        self.assert_error("NOTICE và bundled nói khác nhau")

    def test_the_two_lists_stay_apart_and_name_real_files(self):
        item = sample_entry(self.root)
        write(self.root, "NOTICE", SAMPLE_PATH)
        self.declare(bundled=[item], own=("NOTICE", "LICENSE", "provenance.json", SAMPLE_PATH))
        self.assert_error("vừa khai của nhà vừa khai bên thứ ba")
        (self.root / SAMPLE_PATH).unlink()
        write(self.root, "NOTICE", NO_THIRD_PARTY)
        self.declare(own=("NOTICE", "LICENSE", "provenance.json", "khong-co.json"))
        self.assert_error("khai mà không có file: khong-co.json")

    def test_a_git_failure_is_an_error_not_a_skip(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / ".git").write_text("gitdir: khong-co", encoding="utf-8")
            with self.assertRaises(subprocess.CalledProcessError):
                tracked_files(Path(folder))


class RemovedCorpusTests(unittest.TestCase):
    def test_nothing_still_points_at_the_removed_idiom_list(self):
        allowed = {"CHANGELOG.md", "tests/shared/test_provenance.py"}
        hits = []
        for name in tracked_files(ROOT):
            if name in allowed:
                continue
            try:
                text = (ROOT / name).read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "idioms" in name or "idioms" in text:
                hits.append(name)
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
