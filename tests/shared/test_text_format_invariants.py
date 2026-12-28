"""Các phép đối chiếu nhận văn bản trực tiếp, không cần đường dẫn ngoài repo."""

import re
import unittest
from datetime import date
from itertools import product
from pathlib import Path

from shared.scripts.text_format import check


CORPUS = Path(__file__).with_name("fixtures") / "text_format"
CHECKED = date(2026, 12, 27)
PROBE = "Dừng !"
PROBE_RULE = "space-before-punctuation"
LOCAL_RULES = {
    PROBE_RULE, "missing-space-after-punctuation", "double-space",
    "decomposed-diacritics", "unit-spacing",
}

# Nhận dạng độc lập các dòng cấu trúc để dựng văn bản đối chiếu.
_ITEM = re.compile(r"[ \t]*(?:[-+*]|[0-9]{1,9}[.)]|[A-Za-zđĐ]\))[ \t]+")
_FENCE = re.compile(r"([`]{3,}|~{3,})(.*)")
_FIELD = re.compile(r'''(?:[\w.-]+|"[^"]+"|'[^']+')[ \t]*((?:[:](?=[ \t]|$))|=)''')
_DIVIDER = re.compile(r":?-+:?")
_HORIZONTAL_RULE = re.compile(r"(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,}")


def _lines(text):
    return text.removeprefix("\ufeff").splitlines()


def _metadata_end(lines):
    if len(lines) < 2:
        return 0
    opening = lines[0].rstrip(" \t")
    if opening not in ("---", "+++") or (opening == "---" and not lines[1].strip()):
        return 0
    closers = {opening, "..."} if opening == "---" else {opening}
    field_seen = False
    for index, raw in enumerate(lines[1:], 1):
        if raw.rstrip(" \t") in closers:
            return index + 1 if field_seen else 0
        stripped = raw.strip()
        field = _FIELD.match(stripped)
        if field and (field[1] == ":" or opening == "+++"):
            field_seen = True
        elif stripped and not raw.startswith((" ", "\t", "#", "- ", "-\t")):
            return 0
    return 0


def _item_prefix(line):
    end = 0
    while match := _ITEM.match(line, end):
        end = match.end()
    return end


def _fence_open(line):
    marker = _FENCE.fullmatch(line)
    return marker if marker and (marker[1][0] == "~" or "`" not in marker[2]) else None


def _structural_lines(lines):
    """Chỉ loại các dòng cấu trúc, không nhìn findings hay coverage của bộ soi."""
    meta_end = _metadata_end(lines)
    excluded = set(range(1, meta_end + 1))
    fence = ""
    fence_indent = 0
    list_indents = []
    indented = False
    for number, line in enumerate(lines[meta_end:], meta_end + 1):
        if fence:
            excluded.add(number)
            marker = _FENCE.fullmatch(line[fence_indent:].lstrip(" "))
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = ""
            continue
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        while list_indents and indent < list_indents[-1]:
            list_indents.pop()
        container = list_indents[-1] if list_indents else 0
        after_break = number == 1 or not lines[number - 2].strip() or number - 1 in excluded
        leading = line[container:indent]
        indented = (leading.startswith("    ") or leading.startswith("\t") and not container) and (
            indented or after_break
        )
        if indented:
            excluded.add(number)
            continue
        prefix = _item_prefix(line) if indent - container <= 3 and "\t" not in leading else 0
        if prefix:
            list_indents.append(prefix)
        content = line[prefix or container:].lstrip(" \t")
        if content.startswith(">"):
            excluded.add(number)
            continue
        marker = _fence_open(content)
        if marker:
            excluded.add(number)
            fence = marker[1]
            fence_indent = prefix or container
            continue
        cells = line.strip().removeprefix("|").removesuffix("|").split("|")
        if "|" in line and all(_DIVIDER.fullmatch(cell.strip()) for cell in cells):
            excluded.add(number)
    return excluded


def _findings(text):
    return check(text, today=CHECKED)["findings"]


def _has_dangling_code(line):
    opening_size, escape_end = 0, -1
    for token in re.finditer(r"\\+|`+", line):
        if token[0][0] == "\\":
            escape_end = token.end() if len(token[0]) % 2 else -1
        elif opening_size == len(token[0]):
            opening_size = 0
        elif not opening_size and token.start() != escape_end:
            opening_size = len(token[0])
    return bool(opening_size)


def _assert_code_skip(result, number, line):
    reported = any(span["reason"] == "có dấu ` chưa khép trong dòng" and span["start"] <= number <= span["end"]
                   for span in result["coverage"]["skipped"])
    if reported != _has_dangling_code(line):
        raise AssertionError(f"Sai lý do chưa soi ở dòng {number}: {line!r}")
    if reported and any(hit["line"] == number for hit in result["findings"]):
        raise AssertionError(f"Dòng {number} vừa có lời báo vừa được nêu là chưa soi")


def _local_hits(findings, locations, pipe_lines):
    hits = []
    for hit in findings:
        line, rule = hit["line"], hit["rule"]
        if rule not in LOCAL_RULES or line not in locations:
            continue
        if rule == "double-space" and line in pipe_lines:
            continue
        original, indent = locations[line]
        hits.append((rule, original, hit["column"] + indent))
    return sorted(hits)


def assert_line_isolation(text):
    """Bất biến 1. So dòng, cột, mã sau khi tách dòng và quy chiếu về bài gốc."""
    lines = _lines(text)
    excluded = _structural_lines(lines)
    original, separated_locations, pipes, separated_pipes = {}, {}, set(), set()
    separated = ["Mở đầu bài.", ""]
    for number, raw in enumerate(lines, 1):
        line = raw.lstrip()
        if not line or number in excluded or line.startswith(">") or _fence_open(line):
            continue
        original[number] = (number, 0)
        new_number = len(separated) + 1
        separated_locations[new_number] = (number, len(raw) - len(line))
        separated.extend((line, ""))
        if "|" in raw:
            pipes.add(number)
            separated_pipes.add(new_number)
    root_result = check(text, today=CHECKED)
    separated_result = check("\n".join(separated), today=CHECKED)
    for new_number, (number, _) in separated_locations.items():
        _assert_code_skip(root_result, number, lines[number - 1])
        _assert_code_skip(separated_result, new_number, separated[new_number - 1])
    root_hits = _local_hits(root_result["findings"], original, pipes)
    separated_hits = _local_hits(separated_result["findings"], separated_locations, separated_pipes)
    if root_hits != separated_hits:
        raise AssertionError(f"Tách dòng đổi lời báo cục bộ: {root_hits!r} != {separated_hits!r}")


def assert_dangling_mark_stays_local(text, *, max_lines=20):
    """Bất biến 2. Chèn dấu lẻ ở đầu, giữa, cuối nội dung; so mọi dòng khác."""
    lines = _lines(text)
    excluded = _structural_lines(lines)
    candidates = [
        number for number, line in enumerate(lines, 1)
        if number not in excluded and line.strip() and not _HORIZONTAL_RULE.fullmatch(line.strip())
    ]
    if len(candidates) > max_lines:
        candidates = [candidates[index * len(candidates) // max_lines] for index in range(max_lines)]
    baseline = [(hit["rule"], hit["line"], hit["column"]) for hit in _findings(text) if hit["rule"] in LOCAL_RULES]
    for number in candidates:
        line = lines[number - 1]
        body_start = _item_prefix(line) or len(line) - len(line.lstrip())
        # Giữ nguyên tiền tố Markdown của hàng, tiêu đề và mục danh sách.
        marker = re.match(r"(?:\|[ \t]*|#{1,6}[ \t]+)", line[body_start:])
        if marker:
            body_start += marker.end()
        body_end = len(line.rstrip())
        if line.rstrip().endswith("|"):
            body_end -= 1
        wanted = [hit for hit in baseline if hit[1] != number]
        for offset in sorted({body_start, (body_start + body_end) // 2, body_end}):
            if offset < body_start:
                continue
            for mark in ('`', '"', '“'):
                changed = lines.copy()
                changed[number - 1] = line[:offset] + mark + line[offset:]
                if _structural_lines(changed) != excluded:
                    continue
                result = check("\n".join(changed), today=CHECKED)
                if mark == '`':
                    _assert_code_skip(result, number, changed[number - 1])
                actual = [
                    (hit["rule"], hit["line"], hit["column"]) for hit in result["findings"]
                    if hit["rule"] in LOCAL_RULES and hit["line"] != number
                ]
                if actual != wanted:
                    raise AssertionError(f"Dấu {mark!r} ở {number}:{offset + 1} lan sang dòng khác: {wanted!r} != {actual!r}")


def assert_eof_probe_is_visible(text):
    """Bất biến 4. Vị trí lỗi do câu dò cố định, không suy ra từ bộ soi."""
    lines = _lines(text)
    article = "\n".join((*lines, "", PROBE)) if lines else PROBE
    number = len(lines) + 2 if lines else 1
    result = check(article, today=CHECKED)
    if any(
        (hit["rule"], hit["line"], hit["column"]) == (PROBE_RULE, number, 5)
        for hit in result["findings"]
    ):
        return
    for note in result["reminders"]:
        fence = re.match(r"^CHƯA SOI HẾT BÀI\..*\(khối mã mở ở dòng (\d+) chưa đóng\)", note)
        if fence and any(span["reason"] == "khối mã" and span["start"] <= int(fence[1]) <= number == span["end"]
                         for span in result["coverage"]["skipped"]):
            return
    raise AssertionError(f"Mất câu dò ở {number}:5 và không có lời nhắc hàng rào mã chưa đóng tới dòng đó")


CROSS_LINE_CASES = (
    ("RF121 bảng", "| Mục |\n| --- |\n| “Đầu |\n| Dừng ! |\n| Cuối” |", 4, 7),
    ("RF122 mục d và đ", "d) Mở `\nđ) Dừng ! `", 2, 8),
    ("RF127 đường ngang", "Mở `\n***\nDừng ! `", 3, 5),
    ("RF102 nháy mở mới", 'Mở "quên.\nDừng !\nNói "a  b" xong.', 2, 5),
    ("RF102 nháy ghép xuyên dòng", 'Mở "quên.\nDừng !\nCuối".', 2, 5),
)

BLOCKS = (
    "# Báo cáo",
    "### Một mục ###",
    "Một đoạn.\nDòng nối tiếp.",
    "“Lời  trích !”",
    '"Lời  trích !"',
    "Giữ `chờ !`.",
    "Giữ ``chứa ` một dấu``.",
    "[Nguồn](https://example.org/)",
    "![Ảnh](./anh.png)",
    "- Mục cha\n  - Mục con",
    "1. Mục cha\n   1. Mục con",
    "d) Mục trước\nđ) Mục sau",
    "- ~~~text\n  Chờ !\n  ~~~",
    "1. - ```md\n     Dừng !\n     ```",
    "```text\nChờ !\n```",
    "~~~~\n~~~\n~~~~",
    "    Chờ !\n    Nội dung.",
    "- Mục\n\n      Mã !\n\n  Văn xuôi.",
    "> Trích dẫn !\n> Dòng sau !",
    "---",
    "***",
    "___",
    "| Tên | Giá |\n| --- | --- |\n| Vật | 1 |",
    "Tên | Giá\n--- | ---\nVật | 1",
    "---\ntitle: Báo cáo\n---",
)


class TextFormatInvariantTests(unittest.TestCase):
    def test_local_findings_survive_line_isolation(self):
        for case, article, _, _ in CROSS_LINE_CASES:
            with self.subTest(case=case):
                assert_line_isolation(article)
        for path in sorted(CORPUS.rglob("*.md")):
            with self.subTest(path=path.relative_to(CORPUS)):
                assert_line_isolation(path.read_text(encoding="utf-8"))
        for index, block in enumerate(BLOCKS):
            with self.subTest(block=index):
                assert_line_isolation(block)

    def test_dangling_marks_do_not_change_other_lines(self):
        for case, article, _, _ in CROSS_LINE_CASES:
            with self.subTest(case=case):
                assert_dangling_mark_stays_local(article)
        for path in sorted(CORPUS.rglob("*.md")):
            with self.subTest(path=path.relative_to(CORPUS)):
                assert_dangling_mark_stays_local(path.read_text(encoding="utf-8"))
        for index, block in enumerate(BLOCKS):
            with self.subTest(block=index):
                assert_dangling_mark_stays_local(block)

    def test_cross_line_examples_have_the_witness_at_the_known_column(self):
        for case, article, number, column in CROSS_LINE_CASES:
            with self.subTest(case=case):
                result = check(article, today=CHECKED)
                actual = [(hit["rule"], hit["line"], hit["column"]) for hit in result["findings"]
                          if hit["rule"] in LOCAL_RULES]
                if case.startswith(("RF122", "RF127")):
                    self.assertEqual(actual, [])
                    for skipped in (1, number):
                        _assert_code_skip(result, skipped, article.splitlines()[skipped - 1])
                else:
                    self.assertEqual(actual, [(PROBE_RULE, number, column)])

    def test_probes_between_all_pairs_of_blocks_are_scanned(self):
        for (first_index, first), (second_index, second) in product(enumerate(BLOCKS), repeat=2):
            with self.subTest(first=first_index, second=second_index):
                article = f"{first}\n\n{PROBE}\n\n{second}\n\n{PROBE}"
                first_probe = len(first.splitlines()) + 2
                second_probe = first_probe + len(second.splitlines()) + 3
                actual = {(hit["rule"], hit["line"], hit["column"]) for hit in _findings(article)}
                self.assertTrue({(PROBE_RULE, first_probe, 5), (PROBE_RULE, second_probe, 5)} <= actual)

    def test_eof_probe_on_locked_corpus_and_blocks(self):
        for path in sorted(CORPUS.rglob("*.md")):
            with self.subTest(path=path.relative_to(CORPUS)):
                assert_eof_probe_is_visible(path.read_text(encoding="utf-8"))
        for index, block in enumerate((*BLOCKS, "Tiêu đề.\n\n~~~\nChưa đóng.")):
            with self.subTest(block=index):
                assert_eof_probe_is_visible(block)

    def test_line_masks_and_order_marker_regressions(self):
        for case, article, expected in (
            ("RF125", "- > Chờ !\nDừng !", [(PROBE_RULE, 2, 5)]),
            ("RF126", "Nội dung  lệch |", [("double-space", 1, 9)]),
            ("RF130", "(xem điểm a) của công văn này) Dừng !", [(PROBE_RULE, 1, 36)]),
            ("RF131", "Giá $5 rồi dừng ! Còn 100$.", [(PROBE_RULE, 1, 16)]),
            ("RF132", "Gõ `mở. Dừng ! Rồi gõ `lưu`.", []),
            ("ngoặc lồng", "(xem quy chế (mục 8) và phụ lục) Dừng !", [(PROBE_RULE, 1, 38)]),
        ):
            with self.subTest(case=case):
                result = check(article, today=CHECKED)
                self.assertEqual([(hit["rule"], hit["line"], hit["column"]) for hit in result["findings"]], expected)
                if case == "RF132":
                    _assert_code_skip(result, 1, article)
