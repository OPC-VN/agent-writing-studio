"""Soi quy cách chữ trong Markdown và trả vị trí trên văn bản NFC.

Dòng có dấu mã chưa khép được nêu riêng. Dòng giữa hai dòng mã lẻ có thể
ghép nhầm hai dấu thành một cặp. Dấu mục mơ hồ có thể làm lọt một ngoặc
thừa hoặc thiếu. Các dạng b1), 7b), ii) không tính là dấu mục. Chưa hỗ trợ
phân số liền đơn vị (1/2kg) và ghép nháy kép qua nhiều đoạn.
"""

import argparse
import importlib.util
import json
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import NamedTuple


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from shared.scripts import vi_numbers as NUMBERS
from shared.scripts import text_format_markdown as markdown

RULES_PATH = ROOT / "shared/rules/vi-text-rules.json"
_COUNTERS_SPEC = importlib.util.spec_from_file_location(
    "forensics_counters", ROOT / "skills/05-forensics/scripts/counters.py",
)
COUNTERS = importlib.util.module_from_spec(_COUNTERS_SPEC)
_COUNTERS_SPEC.loader.exec_module(COUNTERS)

_HIDDEN = markdown.HIDDEN
_DIACRITICS = re.compile(r"[^\W\d_][\u0300-\u036f]+")
_METADATA_KEY = r"""(?:[\w][\w.-]*|"[^"]+"|'[^']+')"""
_YAML_FIELD = re.compile(rf"{_METADATA_KEY}[ \t]*:(?=[ \t]|$)")
_TOML_FIELD = re.compile(rf"{_METADATA_KEY}[ \t]*=[ \t]*\S")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")
_PAIRS = re.compile(r"[()\[\]{}“”]")
_CLOSE_TO_OPEN = dict(zip("]}”", "[{“"))
_DANGLING_CODE = "có dấu ` chưa khép trong dòng"
_CODE_BLOCK = "khối mã"
_RANGE_NUMBER = r"[+-]?[0-9]+(?:[.,][0-9]+)?"
_RANGE_CONTENT = rf"{_RANGE_NUMBER}\s*(?:[–;]\s*|,\s+){_RANGE_NUMBER}"
_HALF_OPEN = re.compile(rf"\[{_RANGE_CONTENT}\)|\({_RANGE_CONTENT}\]")
_PUNCTUATION = re.compile(r"[,.;:!?]")
_SPACES = re.compile(r"[ \t]+")
_SERIAL_BLANK = re.compile(r"^[ \t]*(?:Số:|(?P<mark>\*{1,3}|_{1,3})Số(?::(?P=mark)|(?P=mark):))(?P<slot> +)/", re.I)
_PLACE_DATE = re.compile(r"[ \t]+ngày( +)tháng( +)năm\b", re.I)
_TABLE_DIVIDER = re.compile(r":?-+:?")
_DATE = re.compile(r"(?<![\w/-])([0-9]{2})([/\-])([0-9]{2})\2([0-9]{4})(?![\w/-])")
_UNIT = re.compile(r"(?:mm|cm|km|mg|kg|ml|ha|kWh|kW|°C)(?!\w)")
_LEAD_CHARS = " \t#*->_\"'“”‘’()[]|•·"
_SENTENCE_END = ".!?…"
_BASIS_LABELS = {"law": "luật", "convention": "thông lệ", "technical": "kỹ thuật"}
_GENERAL_RULES = {
    "space-before-punctuation", "missing-space-after-punctuation", "double-space",
    "unbalanced-pair", "decomposed-diacritics", "mixed-tone-placement",
    "mixed-thousands-separator", "mixed-date-format", "unit-spacing",
}


class Line(NamedTuple):
    number: int
    text: str
    visible: str
    decomposed: tuple[int, ...]
    table: bool
    context: str = ""


class Spot(NamedTuple):
    rule: str
    line: int
    start: int
    end: int


# Mỗi hồ sơ có thể thêm phép soi trên các dòng đã chuẩn bị chung.
_PROFILE_CHECKS = {"general": ()}


def _normalise_line(raw: str) -> tuple[str, tuple[int, ...]]:
    normalized = unicodedata.normalize("NFC", raw)
    if normalized == raw:
        return raw, ()
    positions = []
    previous = column = 0
    for match in _DIACRITICS.finditer(raw):
        column += len(unicodedata.normalize("NFC", raw[previous:match.start()]))
        original = match[0]
        composed = unicodedata.normalize("NFC", original)
        if composed[0] != original[0] and unicodedata.name(composed[0], "").startswith("LATIN "):
            positions.append(column)
        column += len(composed)
        previous = match.end()
    return normalized, tuple(positions)


def _front_matter_end(lines: list[str]) -> int:
    if len(lines) < 2:
        return 0
    opening = lines[0].rstrip(" \t")
    if opening not in ("---", "+++") or (opening == "---" and not lines[1].strip()):
        return 0
    closers = {"---", "..."} if opening == "---" else {"+++"}
    has_field = False
    for index, raw in enumerate(lines[1:], 1):
        line = raw.strip()
        if raw.rstrip(" \t") in closers:
            return index if has_field else 0
        if _YAML_FIELD.match(line) or (opening == "+++" and _TOML_FIELD.match(line)):
            has_field = True
        elif line and not (raw.startswith((" ", "\t")) or line.startswith(("- ", "-\t", "#"))):
            return 0
    return 0


def _table_separator(text: str) -> bool:
    if "|" not in text:
        return False
    cells = text.strip().removeprefix("|").removesuffix("|").split("|")
    return all(_TABLE_DIVIDER.fullmatch(cell.strip()) for cell in cells)


def _paragraphs(raw_lines: list[str], ignore: tuple[str, ...], reasons: dict[int, str]) -> tuple[list[list[Line]], int]:
    ignored = markdown.ignore_patterns(ignore)
    front_end = _front_matter_end(raw_lines)
    fence = ""
    fence_indent = 0
    fence_line = 0
    list_indents = []
    indented_list_code = False
    table = False
    paragraph = []
    paragraphs = []
    for index, raw in enumerate(raw_lines):
        reason = ""
        quoted = raw.lstrip().startswith(">")
        if front_end and index <= front_end:
            reason = "phần đầu tệp"
        elif fence:
            reason = _CODE_BLOCK
            marker = None if quoted else _FENCE.match(raw, fence_indent)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = ""
        elif quoted:
            reason = "trích dẫn"
        elif raw.strip():
            indent = len(raw) - len(raw.lstrip(" \t"))
            while list_indents and indent < list_indents[-1]:
                list_indents.pop()
            container = list_indents[-1] if list_indents else 0
            leading = raw[container:indent]
            after_blank = index > 0 and not raw_lines[index - 1].strip()
            indented_list_code = bool(container and leading.startswith("    ") and (indented_list_code or after_blank))
            if indented_list_code:
                reason = "mã thụt lề"
            else:
                position = 0
                if len(leading) <= 3 and "\t" not in leading:
                    while item := markdown.list_item(raw, position):
                        position = item.end()
                        list_indents.append(position)
                fence_indent = list_indents[-1] if list_indents else 0
                marker = _FENCE.match(raw, fence_indent)
                if position and raw[position:].startswith(">"):
                    reason = "trích dẫn"
                elif marker and (marker[1][0] != "`" or "`" not in marker[2]):
                    reason = _CODE_BLOCK
                    fence = marker[1]
                    fence_line = index + 1
                elif not list_indents and not paragraph and raw.startswith(("    ", "\t")):
                    reason = "mã thụt lề"
        if reason or not raw.strip():
            if reason:
                reasons[index + 1] = reason
            if paragraph:
                paragraphs.append(_prepare_paragraph(paragraph, ignored, reasons))
                paragraph = []
            table = False
            continue
        # Dòng phân cách bảng xác nhận cả bảng có hoặc không có dấu | ở mép.
        explicit_row = raw.lstrip().startswith("|")
        next_is_separator = index + 1 < len(raw_lines) and "|" in raw and _table_separator(raw_lines[index + 1])
        table = "|" in raw and bool(table or explicit_row or next_is_separator)
        normalized, decomposed = _normalise_line(raw)
        visible = normalized
        if table and _table_separator(raw):
            reasons[index + 1] = "dòng phân cách bảng"
            visible = _HIDDEN * len(normalized)
        paragraph.append(Line(index + 1, normalized, visible, decomposed, table))
    if paragraph:
        paragraphs.append(_prepare_paragraph(paragraph, ignored, reasons))
    return paragraphs, fence_line if fence else 0


def _prepare_paragraph(lines: list[Line], ignored: tuple[re.Pattern, ...], reasons: dict[int, str]) -> list[Line]:
    prepared = []
    for line in lines:
        code = markdown.mask_inline_code(line.visible)
        if code is None:
            reasons[line.number] = _DANGLING_CODE
            hidden = _HIDDEN * len(line.text)
            prepared.append(line._replace(visible=hidden, context=hidden))
            continue
        markup = markdown.mask_inline_markup(code)
        context = markdown.unmark_emphasis(markdown.mask_quotes(markup))
        prepared.append(line._replace(context=context, visible=markdown.mask_ignored(line.text, context, ignored)))
    return prepared


def _blank_slots(text: str) -> set[int]:
    serial = _SERIAL_BLANK.match(text)
    if serial:
        return {serial.start("slot")}
    place, _, tail = text.partition(",")
    date_slots = _PLACE_DATE.match(tail)
    if date_slots:
        words = place.strip(" *\t").split()
        if words and all(word[0].isupper() or word in {"phố", "thị", "xã"} for word in words):
            offset = len(place) + 1
            return {offset + date_slots.start(1), offset + date_slots.start(2)}
    return set()


def _space_findings(line: Line):
    text, visible, context = line.text, line.visible, line.context
    slots = _blank_slots(text)
    first_char = max(len(text) - len(text.lstrip()), markdown.padding_end(text))
    for match in _SPACES.finditer(text):
        start, end = match.span()
        if start < first_char or end == len(text) or visible[start] == _HIDDEN:
            continue
        if end - start > 1 and not line.table and start not in slots:
            yield Spot("double-space", line.number, start, end)
        mark = context[end]
        after = text[end + 1:end + 2]
        if mark == "." and (after.isalnum() or after == "."):
            continue
        if mark == ":" and after.isdigit():
            continue
        if mark in ",.;:!?" and not text[start - 1].isspace():
            yield Spot("space-before-punctuation", line.number, start, end + 1)

    for match in _PUNCTUATION.finditer(visible):
        index = match.start()
        if not 0 < index < len(text) - 1 or not (context[index - 1].isalpha() and context[index + 1].isalpha()):
            continue
        if match[0] == ":" or (match[0] == "." and not _sentence_period(context, index)):
            continue
        yield Spot("missing-space-after-punctuation", line.number, index + 1, index + 2)


def _sentence_period(text: str, index: int) -> bool:
    if not (text[index + 1].isupper() and text[index + 2:index + 3].islower()):
        return False
    start = index
    while start and text[start - 1].isalpha():
        start -= 1
    return index - start >= 2 and text[start:index].islower()


def _is_order_marker(text: str, close: int) -> bool:
    if close == 0:
        return False
    start = close - 1
    if text[start].isdecimal():
        if start and text[start - 1].isdecimal():
            start -= 1
    elif not text[start].isalpha():
        return False
    return start == 0 or text[start - 1].isspace() or text[start - 1] in "–-(*_"


def _pair_findings(lines: list[Line]):
    opened: list[tuple[str, Spot]] = []
    round_open: list[Spot] = []
    cao = 0
    for line in lines:
        exempt = set()
        for interval in _HALF_OPEN.finditer(line.context):
            exempt.update((interval.start(), interval.end() - 1))
        for match in _PAIRS.finditer(line.visible):
            start = match.start()
            if start in exempt:
                continue
            mark = match[0]
            spot = Spot("unbalanced-pair", line.number, start, start + 1)
            if mark == "(":
                round_open.append(spot)
                cao += 1
            elif mark == ")":
                order = _is_order_marker(line.text, start)
                if not cao and not order:
                    yield spot
                    continue
                if round_open:
                    round_open.pop()
                after = line.text[start + 1:start + 2]
                # Dấu mục mơ hồ lấy dấu mở khỏi ngăn xếp nhưng giữ khả năng có một dấu đóng nữa.
                if cao and not (order and (after.isspace() or after in ("", ",", ";"))):
                    cao -= 1
            elif mark not in _CLOSE_TO_OPEN:
                opened.append((mark, spot))
            elif opened and opened[-1][0] == _CLOSE_TO_OPEN[mark]:
                opened.pop()
            else:
                yield spot
    yield from round_open
    yield from (spot for _, spot in opened)


def _sentence_initial(text: str, start: int, content_start: int, initial: bool) -> bool:
    # Chỉ lùi qua dấu đứng ngay trước âm tiết, không cắt cả tiền tố của dòng.
    while start > content_start and text[start - 1] in _LEAD_CHARS:
        start -= 1
    return initial if start <= content_start else text[start - 1] in _SENTENCE_END


def _tone_styles(line: Line, initial: bool):
    item = markdown.list_item(line.text)
    content_start = item.end() if item else 0
    for start, end, kind in COUNTERS.tone_mark_spans(line.visible):
        if not line.text[start].isupper() or _sentence_initial(line.text, start, content_start, initial or item is not None):
            yield kind, Spot("mixed-tone-placement", line.number, start, end)


def _date_styles(line: Line):
    for match in _DATE.finditer(line.context):
        if _HIDDEN in line.visible[match.start():match.end()]:
            continue
        day, separator, month, year = match.groups()
        try:
            date(int(year), int(month), int(day))
        except ValueError:
            continue
        yield separator, Spot("mixed-date-format", line.number, *match.span())


def _number_findings(line: Line, thousands: dict[str, list[Spot]]):
    context = line.context
    for match in NUMBERS.NUMBER_RX.finditer(context):
        start, end = match.span()
        if _HIDDEN in line.visible[start:end] or (start and _word_char(context[start - 1])):
            continue
        token = match[0]
        if "/" in token:
            continue
        reading = NUMBERS.read_number_part(token.removesuffix("%"))
        unit = _UNIT.match(context, end) if not token.endswith("%") else None
        if unit and reading.is_numeric and _HIDDEN not in line.visible[end:unit.end()]:
            yield Spot("unit-spacing", line.number, *unit.span())
        suffix = context[end:end + 1]
        currency = suffix in ("đ", "₫") and not _word_char(context[end + 1:end + 2])
        if reading.thousands_separator and (unit or currency or not _word_char(suffix)):
            thousands[reading.thousands_separator].append(Spot("mixed-thousands-separator", line.number, start, end))


def _word_char(char: str) -> bool:
    return char.isalnum() or char == "_"


def _minority(styles: dict[str, list[Spot]]) -> list[Spot]:
    if len(styles) < 2:
        return []
    return min(styles.values(), key=lambda spots: (len(spots), -spots[0].line, -spots[0].start))


def _general_findings(paragraphs: list[list[Line]], reasons: dict[int, str], unchecked_pairs: list[tuple[int, int]]):
    tones, dates, thousands = defaultdict(list), defaultdict(list), defaultdict(list)
    for lines in paragraphs:
        if any(reasons.get(line.number) == _DANGLING_CODE for line in lines):
            unchecked_pairs.append((lines[0].number, lines[-1].number))
        else:
            yield from _pair_findings(lines)
        initial = True
        for line in lines:
            was_initial = initial
            tail = line.text.rstrip(_LEAD_CHARS + "}")
            initial = bool(tail and tail[-1] in _SENTENCE_END)
            if reasons.get(line.number) == _DANGLING_CODE:
                continue
            for column in line.decomposed:
                if line.visible[column] != _HIDDEN:
                    yield Spot("decomposed-diacritics", line.number, column, column + 1)
            yield from _space_findings(line)
            yield from _number_findings(line, thousands)
            for style, spot in _tone_styles(line, was_initial):
                tones[style].append(spot)
            for style, spot in _date_styles(line):
                dates[style].append(spot)
    for styles in (tones, dates, thousands):
        yield from _minority(styles)


def _profile_checks(profile: str) -> tuple:
    if profile not in _PROFILE_CHECKS:
        raise ValueError(f"Hồ sơ {profile} chưa hỗ trợ.")
    return _PROFILE_CHECKS[profile]


def _unique_entries(entries: list[dict]) -> dict:
    result = {}
    for entry in entries:
        key = entry["id"]
        if key in result:
            raise ValueError(f"Mã trùng {key}.")
        result[key] = entry
    return result


def _load_rules(profile: str) -> tuple[dict, dict, int]:
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    try:
        interval = data["review_after_days"]
        sources = _unique_entries(data["sources"])
        catalog = _unique_entries(data["rules"])
        rules = {}
        for key, rule in catalog.items():
            source = sources[rule["source"]]
            if type(rule["checkable"]) is not bool:
                raise ValueError(f"checkable phải là giá trị đúng hoặc sai ở {key}.")
            if rule["basis"] == "law":
                if source.get("confidence") != "official":
                    raise ValueError(f"Nguồn của {key} phải có nhãn official.")
                if source.get("status") != "in_force":
                    raise ValueError(f"Nguồn của {key} phải có status in_force.")
                if not rule.get("locator") or not all(source.get(field) for field in ("number", "scope", "url")):
                    raise ValueError(f"Thiếu căn cứ hoặc phạm vi áp dụng cho {key}.")
            if rule["profile"] in ("general", profile) and rule["checkable"]:
                rules[key] = rule
        if type(interval) is not int or interval <= 0 or not rules:
            raise ValueError("Thiếu quy tắc hoặc kỳ kiểm lại không hợp lệ.")
        missing = _GENERAL_RULES.difference(rules)
        if missing:
            raise ValueError(f"Thiếu quy tắc {', '.join(sorted(missing))}.")
        for rule in rules.values():
            source = sources[rule["source"]]
            if rule["basis"] not in _BASIS_LABELS or not isinstance(rule["message"], str) or not rule["message"].strip():
                raise ValueError(f"Nhãn hoặc lời báo không hợp lệ cho {rule['id']}.")
            date.fromisoformat(source["checked_at"])
            if not source["title"]:
                raise ValueError("Nguồn thiếu tên.")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Bảng quy tắc hỏng. {error}") from error
    return rules, sources, interval


def _reminders(rules: dict, sources: dict, interval: int, today: date) -> list[str]:
    active = dict.fromkeys(rule["source"] for rule in rules.values())
    reminders = []
    for source_id in active:
        source = sources[source_id]
        checked = date.fromisoformat(source["checked_at"])
        if (today - checked).days > interval:
            name = source.get("number") or source["title"]
            reminders.append(f"Kiểm lại nguồn {name} (kiểm lần cuối ngày {checked.isoformat()}).")
    return reminders


def _scan_coverage(raw_lines: list[str], lines: dict[int, Line], reasons: dict[int, str]) -> dict:
    """Đếm theo mặt nạ cuối cùng. Lý do cấu trúc chỉ dùng để giải thích."""
    total = scanned = 0
    skipped = []
    active = None
    for number, raw in enumerate(raw_lines, 1):
        if not raw.strip():
            if active and reasons.get(number) == active["reason"]:
                active["end"] = number
            continue
        total += 1
        line = lines.get(number)
        if line and any(char != _HIDDEN and not char.isspace() for char in line.visible):
            scanned += 1
            active = None
            continue
        reason = reasons.get(number, "nội dung được che trong đoạn")
        if active and active["reason"] == reason:
            active["end"] = number
        else:
            active = {"start": number, "end": number, "reason": reason}
            skipped.append(active)
    return {"scanned": scanned, "total": total, "skipped": skipped}


def _line_range(start: int, end: int) -> str:
    return str(start) if start == end else f"{start}–{end}"


def _print_coverage(coverage: dict, fence_line: int) -> None:
    print(f"Đã soi {coverage['scanned']} trên {coverage['total']} dòng có chữ.")
    by_reason = defaultdict(list)
    for span in coverage["skipped"]:
        start, end, reason = span["start"], span["end"], span["reason"]
        if reason == _DANGLING_CODE:
            continue
        if reason == _CODE_BLOCK and fence_line:
            end = min(end, fence_line - 1)
        if start <= end:
            by_reason[reason].append(_line_range(start, end))
    if by_reason:
        details = "; ".join(f"{reason} ở dòng {', '.join(ranges)}" for reason, ranges in by_reason.items())
        print(f"Bỏ qua theo quy định: {details}. Nếu đó là văn của bạn, hãy tự đọc lại.")


def _incomplete_summary(
    raw_lines: list[str], coverage: dict, fence_line: int, unchecked_pairs: list[tuple[int, int]], hits: int,
) -> str:
    code_ranges = [(span["start"], span["end"]) for span in coverage["skipped"] if span["reason"] == _DANGLING_CODE]
    details, actions = [], []
    missing = 0
    if code_ranges:
        ranges = ", ".join(_line_range(start, end) for start, end in code_ranges)
        details.append(f"{ranges} ({_DANGLING_CODE})")
        missing += sum(bool(raw.strip()) for start, end in code_ranges for raw in raw_lines[start - 1:end])
        actions.append("sửa dấu ` ở các dòng này" if hits else "thêm hoặc bỏ dấu ` cho đủ cặp trên từng dòng đó")
    if fence_line:
        details.append(f"{_line_range(fence_line, len(raw_lines))} (khối mã mở ở dòng {fence_line} chưa đóng)")
        missing += sum(bool(raw.strip()) for raw in raw_lines[fence_line - 1:])
        actions.append("thêm dòng đóng khối mã")
    if not details:
        return ""
    scanned = coverage["scanned"]
    lead = (f"Có {hits} lời báo ở {scanned} dòng đã soi, và" if hits else
            f"Chưa thấy lỗi ở {scanned} dòng đã soi, nhưng")
    summary = f"CHƯA SOI HẾT BÀI. {lead} còn {missing} dòng chưa soi: {'; '.join(details)}."
    if unchecked_pairs:
        ranges = ", ".join(_line_range(start, end) for start, end in unchecked_pairs)
        summary += f" Chưa kiểm cặp ngoặc và nháy ở dòng {ranges}."
    action = " và ".join(actions)
    if hits:
        summary += f" Bạn hãy xem {hits} lời báo ở trên, {action}, rồi chạy lại vì có thể còn lỗi khác."
    else:
        summary += f" Bạn hãy {action}, rồi chạy lại."
    if code_ranges:
        summary += " Nếu đoạn mã bị ngắt sang dòng sau, hãy viết nó trọn trên một dòng."
    return summary


def check(text: str, profile: str = "general", ignore=(), today: date | None = None) -> dict:
    """Trả các lời báo, phần đã soi và lời nhắc mà không ghi gì vào bài."""
    result, _ = _check(text, profile, ignore, today)
    return result


def _check(text: str, profile: str, ignore, today: date | None = None, *, conclude=False) -> tuple[dict, int]:
    extra_checks = _profile_checks(profile)
    rules, sources, interval = _load_rules(profile)
    reminders = _reminders(rules, sources, interval, today or date.today())
    raw_lines = text.removeprefix("\ufeff").splitlines()
    reasons = {}
    paragraphs, fence_line = _paragraphs(raw_lines, tuple(ignore), reasons)
    lines = {line.number: line for paragraph in paragraphs for line in paragraph}
    unchecked_pairs = []
    spots = list(_general_findings(paragraphs, reasons, unchecked_pairs))
    for scanner in extra_checks:
        spots.extend(scanner(paragraphs))
    findings = []
    for spot in sorted(spots, key=lambda item: (item.line, item.start, item.rule)):
        try:
            rule = rules[spot.rule]
        except KeyError as error:
            raise ValueError(f"Bảng quy tắc thiếu {spot.rule}.") from error
        findings.append({
            "rule": spot.rule, "basis": rule["basis"], "line": spot.line, "column": spot.start + 1,
            "excerpt": lines[spot.line].text[spot.start:spot.end], "message": rule["message"],
        })
    coverage = _scan_coverage(raw_lines, lines, reasons)
    summary = _incomplete_summary(raw_lines, coverage, fence_line, unchecked_pairs, len(findings))
    if summary:
        reminders.append(summary)
    elif conclude and not findings:
        reminders.append(
            f"Đã soi đủ {coverage['scanned']} dòng cần soi, không thấy lỗi quy cách chữ. "
            "Bạn vẫn cần tự đọc lại chính tả và nội dung, vì công cụ không kiểm hai phần này."
        )
    return {"findings": findings, "coverage": coverage, "reminders": reminders}, fence_line


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Soi quy cách chữ trong tệp Markdown.", allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument("--profile", choices=("general", "administrative"), default="general")
    parser.add_argument("--ignore-file", type=Path, help="Mỗi dòng một từ hoặc cụm từ không soi.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        _profile_checks(args.profile)
        text = args.file.read_text(encoding="utf-8-sig")
        ignore = args.ignore_file.read_text(encoding="utf-8-sig").splitlines() if args.ignore_file else ()
        result, fence_line = _check(text, args.profile, ignore, conclude=True)
    except (OSError, ValueError) as error:
        print(f"Không thể soi quy cách chữ. {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for item in result["findings"]:
            print(f"{item['line']}:{item['column']} [{_BASIS_LABELS[item['basis']]}] "
                  f"{item['excerpt']!r} — {item['message']}")
        _print_coverage(result["coverage"], fence_line)
        for reminder in result["reminders"]:
            print(reminder)
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
