"""Nhận các vùng cú pháp cần miễn soi, giữ nguyên vị trí ký tự."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable


HIDDEN = "\0"
_LIST_ITEM = re.compile(r"[ \t]*(?:[-+*]|[0-9]{1,9}[.)]|[A-Za-z]\))(?=[ \t]|$)[ \t]*")
_FOOTNOTE = re.compile(r"[ \t]*\[\^[^\s\[\]]+\]:[ \t]+")
_BACKTICKS = re.compile(r"`+")
_LINK_MARKS = re.compile(r"\\.|[\[\]()]")
_LINK_DESTINATION = re.compile(r"<[^<>]*>|[^\s<>]+")
_LINK_TITLE = re.compile(r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\))""")
_WEB_LABELS = r"(?:[a-z0-9_-]+\.)+"
_DOMAIN_SUFFIX = r"com|org|net|edu|gov|vn|io|info"
_URL_START = re.compile(rf"(?<![\w.-])(?:https?://|ftp://|www\.|{_WEB_LABELS}(?:{_DOMAIN_SUFFIX})(?=/))", re.I)
_URL_BODY = re.compile(r'[^\s\0<>"“”`\[\]]+')
_WEB_NAME = re.compile(
    rf"(?<![\w.-]){_WEB_LABELS}(?:{_DOMAIN_SUFFIX}|"
    r"md|txt|docx?|xlsx?|csv|pdf|json|html?|png|jpe?g|webp|zip|py|js)(?![\w-])", re.I,
)
_HTML = re.compile(
    r"""&(?:[A-Za-z][A-Za-z0-9]*|\#[0-9]+|\#[xX][0-9A-Fa-f]+);|"""
    r"""</?[A-Za-z][\w:-]*(?=[ \t/>])(?:[^<>"']|"[^<>"]*"|'[^<>']*')*>""",
)
_EMOTICON = re.compile(r"(?<!\S)[:;=][\-^']?[()DPpOo/\\|*](?!\w)")
_QUOTE = re.compile(r'\\[^\n]|["“”]')
_DOLLAR = re.compile(r"\\.|\$+")
_UNDERSCORES = re.compile(r"_+")


def list_item(text: str, start: int = 0) -> re.Match | None:
    return _LIST_ITEM.match(text, start)


def padding_end(text: str) -> int:
    marker = list_item(text) or _FOOTNOTE.match(text)
    return marker.end() if marker else 0


def ignore_patterns(entries) -> tuple[re.Pattern, ...]:
    phrases = dict.fromkeys(unicodedata.normalize("NFC", entry.strip()) for entry in entries)
    return tuple(re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)") for phrase in phrases if phrase)


def _hide(chars: list[str], start: int, end: int) -> None:
    chars[start:end] = [HIDDEN] * (end - start)


def mask_ignored(text: str, context: str, patterns: tuple[re.Pattern, ...]) -> str:
    if not patterns:
        return context
    chars = list(context)
    for pattern in patterns:
        for match in pattern.finditer(text):
            _hide(chars, *match.span())
    return "".join(chars)


def _escaped(text: str, start: int) -> bool:
    end = start
    while start and text[start - 1] == "\\":
        start -= 1
    return (end - start) % 2 == 1


def mask_inline_code(text: str) -> str:
    runs = list(_BACKTICKS.finditer(text))
    if not runs:
        return text
    next_by_length = {}
    ends = {}
    for run in reversed(runs):
        size = len(run[0])
        if size in next_by_length:
            ends[run.start()] = next_by_length[size]
        next_by_length[size] = run.end()
    covered = 0
    chars = list(text)
    for run in runs:
        start = run.start()
        if start >= covered and start in ends and not _escaped(text, start):
            # Bên trong code, dấu gạch chéo ngược không vô hiệu hóa backtick đóng.
            covered = ends[start]
            chars[start:covered] = (HIDDEN if char != "\n" else char for char in text[start:covered])
    return "".join(chars)


def _link_spans(text: str):
    if "](" not in text:
        return
    labels, parens = [], []
    links, closing = {}, {}
    for mark in _LINK_MARKS.finditer(text):
        pos = mark.start()
        char = mark[0]
        if char == "[":
            labels.append(pos)
        elif char == "]" and labels:
            label = labels.pop()
            if text[pos + 1:pos + 2] == "(":
                links[pos + 1] = label
        elif char == "(":
            parens.append(pos)
        elif char == ")" and parens:
            opening = parens.pop()
            if opening in links:
                closing[opening] = pos + 1
    covered = 0
    for start, label in links.items():
        if start < covered or start not in closing:
            continue
        covered = closing[start]
        body = text[start + 1:covered - 1].strip()
        if body:
            target = _LINK_DESTINATION.match(body)
            if target is None:
                continue
            rest = body[target.end():]
            if rest and (not rest[0].isspace() or not _LINK_TITLE.fullmatch(rest.strip())):
                continue
        if label and text[label - 1] == "!" and not _escaped(text, label - 1):
            yield label - 1, label
        yield start, covered


def _url_spans(text: str):
    scanned = 0
    for start in _URL_START.finditer(text):
        if start.start() < scanned:
            continue
        body = _URL_BODY.match(text, start.end())
        if not body:
            continue
        scanned = body.end()
        end = scanned
        parens = []
        for index in range(start.end(), end):
            char = text[index]
            if char == "(":
                parens.append(index)
            elif char == ")":
                if not parens:
                    end = index
                    break
                parens.pop()
        if parens:
            end = parens[0]
        end = start.end() + len(text[start.end():end].rstrip(".,;:!?"))
        yield start.start(), end


def _math_spans(text: str):
    opening = None
    for match in _DOLLAR.finditer(text):
        if match[0] != "$":
            continue
        index = match.start()
        before, after = text[index - 1:index], text[index + 1:index + 2]
        can_close = before and not before.isspace() and not after.isdigit()
        if opening is not None and can_close:
            yield opening, index + 1
            opening = None
        elif after and not after.isspace() and (not before or not before.isalnum()):
            opening = index


def mask_inline_markup(text: str) -> str:
    chars = list(text)
    for spans in (_url_spans, _link_spans):
        for start, end in spans(text):
            _hide(chars, start, end)
    for pattern in (_WEB_NAME, _HTML, _EMOTICON):
        for match in pattern.finditer(text):
            _hide(chars, *match.span())
    for start, end in _math_spans("".join(chars)):
        _hide(chars, start, end)
    return "".join(chars)


def mask_quotes(text: str, straight_breaks: Iterable[int] = ()) -> str:
    curves = []
    straight = None
    changes = defaultdict(int)
    breaks = iter(straight_breaks)
    boundary = next(breaks, None)
    for match in _QUOTE.finditer(text):
        quote = match[0]
        index = match.start()
        while boundary is not None and boundary <= index:
            straight = None
            boundary = next(breaks, None)
        start = None
        if quote == '"':
            before, after = text[index - 1:index], text[index + 1:index + 2]
            right_content = after and not after.isspace() and after not in ".,;:!?)]}”"
            left_boundary = not before or before.isspace() or before in "([{=:;,.!?—–“*_"
            can_open = right_content and left_boundary
            can_close = bool(before and not before.isspace() and not after.isalnum())
            closes_before_emphasis = straight is not None and can_close and after in ("*", "_")
            if can_open and not closes_before_emphasis:
                straight = index
            elif can_close and straight is not None:
                start, straight = straight, None
        elif quote == "“":
            curves.append(index)
        elif quote == "”" and curves:
            start = curves.pop()
        if start is not None:
            changes[start] += 1
            changes[match.end()] -= 1
    if not changes:
        return text
    depth = 0
    masked = []
    for index, char in enumerate(text):
        depth += changes.get(index, 0)
        masked.append(HIDDEN if depth and char != "\n" else char)
    return "".join(masked)


def _word_char(char: str) -> bool:
    return char == "_" or char.isalnum()


def unmark_emphasis(text: str) -> str:
    chars = list(text)
    openings = {}
    for match in _UNDERSCORES.finditer(text):
        start, end = match.span()
        size = end - start
        if size > 2:
            continue
        before, after = text[start - 1:start], text[end:end + 1]
        boundary_left = not _word_char(before)
        boundary_right = not _word_char(after)
        if size in openings and boundary_right and before and not before.isspace():
            opening = openings.pop(size)
            chars[opening:opening + size] = " " * size
            chars[start:end] = " " * size
        elif boundary_left and after and not after.isspace():
            openings[size] = start
    return "".join(chars)
