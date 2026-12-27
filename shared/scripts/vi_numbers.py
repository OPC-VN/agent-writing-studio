"""Cách đọc số dùng chung cho phép so nội dung và phép soi quy cách."""

import re
from typing import NamedTuple


NUMBER_RX = re.compile(r"\d+(?:[.,/]\d+)*%?")
_GROUPED_RX = re.compile(r"[1-9]\d{0,2}(?:([.,])\d{3})(?:\1\d{3})*")


class NumberPart(NamedTuple):
    value: str
    keep_literal: bool
    thousands_separator: str | None = None
    is_numeric: bool = True


def read_number_part(part: str) -> NumberPart:
    """Trả khóa so số và dấu nhóm nghìn khi có ít nhất hai nhóm sau dấu."""
    grouped = _GROUPED_RX.fullmatch(part)
    if grouped:
        mark = grouped[1]
        if part.count(mark) == 1:
            # Cách đọc cũ phân biệt 1.000 và 1,000. Cả hai đều chưa đủ để suy ra kiểu ghi.
            if mark == ",":
                return NumberPart(part, True)
            return NumberPart(part.replace(mark, ""), False)
        return NumberPart(part.replace(mark, ""), False, mark)

    marks = re.findall(r"[.,]", part)
    if not marks:
        return NumberPart(part, False)
    whole, _, fraction = part.rpartition(marks[-1])
    if len(marks) == 1 and len(fraction) == 3 and len(whole) > 3:
        return NumberPart(part, True)

    separator = None
    if len(marks) > 1:
        head = _GROUPED_RX.fullmatch(whole)
        if not head or head[1] == marks[-1]:
            return NumberPart(part, True, is_numeric=False)
        if len(fraction) == 3:
            return NumberPart(part, True)
        if len(marks) > 2:
            separator = head[1]
        whole = whole.replace(head[1], "")
    if marks[-1] == "," or len(marks) > 1:
        fraction = fraction.rstrip("0")
    return NumberPart(f"{whole}.{fraction}" if fraction else whole, False, separator)
