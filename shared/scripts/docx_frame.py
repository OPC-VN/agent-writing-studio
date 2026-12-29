"""Đọc dữ liệu thể thức và sắp chữ theo hàng, ô của hai bảng khung Word."""
import importlib.util
import json
import re
from datetime import date
from pathlib import Path
from typing import NamedTuple
from unicodedata import category, normalize

if __package__:
    from . import checked_delivery as CHECKED
else:
    _CHECKED_SPEC = importlib.util.spec_from_file_location(
        "checked_delivery", Path(__file__).with_name("checked_delivery.py")
    )
    CHECKED = importlib.util.module_from_spec(_CHECKED_SPEC)
    _CHECKED_SPEC.loader.exec_module(CHECKED)
TuChoi = CHECKED.TuChoi

_DOCUMENT_TYPES = {
    "cong-van": "CÔNG VĂN", "to-trinh": "TỜ TRÌNH",
    "quyet-dinh": "QUYẾT ĐỊNH", "bien-ban": "BIÊN BẢN",
}
_APPLIES = ("mandatory", "adapted", "voluntary")
_AUTHORITIES = ("TM.", "Q.", "KT.", "TL.", "TUQ.")
_AUTHORITY_PREFIXES = tuple(authority.casefold() for authority in _AUTHORITIES)
_ROLE_PAIRS = (("TM.", "KT."), ("TL.", "KT."))
_LABELS = {
    "document_type": "loại văn bản", "applies": "nhóm áp dụng",
    "parent_org": "cơ quan chủ quản", "org": "cơ quan ban hành", "number": "số văn bản",
    "symbol": "ký hiệu", "place": "địa danh", "date": "ngày ban hành", "subject": "trích yếu",
    "signer_roles": "tư cách ký", "signer_title": "chức vụ người ký", "signer_name": "họ tên người ký",
    "recorder_name": "họ tên thư ký", "to_superior": "tờ trình gửi cấp trên",
    "addressees": "nơi kính gửi", "issuing_authority": "thẩm quyền ban hành", "recipients": "nơi nhận",
    "national_header": "Quốc hiệu", "motto": "Tiêu ngữ",
}
_REQUIRED = ("document_type", "applies", "parent_org", "org", "symbol", "subject", "signer_name", "recipients")
_BY_TYPE = {
    "cong-van": ("place", "signer_roles", "signer_title", "addressees"),
    "to-trinh": ("place", "signer_roles", "signer_title", "to_superior"),
    "quyet-dinh": ("place", "signer_roles", "signer_title", "issuing_authority"),
    "bien-ban": ("recorder_name",),
}
_OPTIONAL = {"bien-ban": ("signer_roles", "signer_title"),
             "cong-van": ("date",), "to-trinh": ("date",), "quyet-dinh": ("date",)}
_NEEDS_DOCUMENT_TYPE = ("place", "date", "recorder_name", "issuing_authority", "to_superior")
_NATIONAL_HEADER = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"
_MOTTO = "Độc lập - Tự do - Hạnh phúc"


class FrameLine(NamedTuple):
    field: str
    text: str


Cell = tuple[FrameLine, ...]
Table = tuple[tuple[Cell, ...], ...]


class FrameData(NamedTuple):
    """Một hàng có một ô trải ngang hoặc hai ô theo thứ tự trái, phải."""

    document_type: str | None
    header: Table
    footer: Table
    warnings: tuple[str, ...]


class _JsonObject(list):
    """Giữ cặp khoá và giá trị cho tới khi biết đường dẫn của ô."""


def _json_value(value, path=""):
    if isinstance(value, _JsonObject):
        data = {}
        for key, item in value:
            key_path = f"{path}.{key}" if path else key
            if key in data:
                raise TuChoi(f"Ô {key_path!r} lặp khoá. Hãy chỉ khai ô này một lần")
            data[key] = _json_value(item, key_path)
        return data
    if isinstance(value, list):
        return [_json_value(item, f"{path}[{i}]") for i, item in enumerate(value, 1)]
    return value


def _invalid_json_constant(_value):
    raise ValueError("Hằng số ngoài JSON")


def _normalized_text(text):
    return " ".join(normalize("NFC", text).split())


def _one_line(value, field, *, allow_empty=False):
    if not isinstance(value, str):
        raise TuChoi(f"Ô {field} sai kiểu. Hãy khai bằng chuỗi chữ")
    if any(char in "\ufffe\uffff" or category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in value):
        raise TuChoi(f"Ô {field} chứa tab, dấu xuống dòng hoặc ký tự không dùng được. Hãy viết một dòng chữ")
    text = _normalized_text(value)
    if not text and not allow_empty:
        raise TuChoi(f"Ô {field} không có chữ. Hãy viết một dòng có chữ")
    return text


def _signing_text(value, field):
    text = _one_line(value, field)
    if text.casefold().startswith(_AUTHORITY_PREFIXES):
        raise TuChoi(f"Ô {field} mở đầu bằng tiền tố ký. Hãy khai tiền tố trong authority")
    return text


def _choice(value, field, choices):
    value = _one_line(value, field)
    if value not in choices:
        raise TuChoi(f"Ô {field} không hợp lệ. Hãy chọn một trong: {', '.join(choices)}")
    return value


def _signer_roles(value):
    if not isinstance(value, list):
        raise TuChoi("Ô signer_roles (tư cách ký) phải là danh sách. Hãy dùng [] khi không có tiền tố ký")
    if len(value) > 2:
        raise TuChoi("Ô signer_roles có quá hai tầng. Hãy khai đúng cặp TM. + KT. hoặc TL. + KT.")
    for i, role in enumerate(value, 1):
        path = f"signer_roles[{i}]"
        if not isinstance(role, dict):
            raise TuChoi(f"Ô {path} sai kiểu. Hãy khai authority và principal cho tầng {i}")
        for key in role.keys() - {"authority", "principal"}:
            raise TuChoi(f"Ô {path}.{key!r} không được dùng. Hãy chỉ khai authority và principal")
        if "authority" not in role:
            raise TuChoi(f"Thiếu {path}.authority. Tầng {i} ký theo tư cách nào? Hãy điền tiền tố ký")
        role["authority"] = _choice(role["authority"], f"{path}.authority (tầng {i})", _AUTHORITIES)
        if "principal" not in role:
            principal = "tập thể được thay mặt" if role["authority"] == "TM." else "người đứng đầu"
            raise TuChoi(f"Thiếu {path}.principal. Tầng {i} ghi {principal} nào? Hãy điền tên hoặc chức vụ tương ứng")
        role["principal"] = _signing_text(role["principal"], f"{path}.principal (tầng {i})")
    if len(value) == 2 and tuple(role["authority"] for role in value) not in _ROLE_PAIRS:
        raise TuChoi("Ô signer_roles có cặp không hợp lệ. Hãy khai đúng cặp TM. + KT. hoặc TL. + KT.")


def _clean_list(value, field):
    if not isinstance(value, list):
        raise TuChoi(f"Ô {field} sai kiểu. Hãy khai một danh sách, mỗi nơi một chuỗi chữ")
    result = []
    for i, item in enumerate(value, 1):
        path = f"{field}[{i}]"
        text = _one_line(item, path)
        # Gọt dấu tách mục, giữ dấu nối gắn liền với chữ.
        text = re.sub(r"^(?:[.;]\s*|-\s+)+", "", text)
        end = len(text.rstrip())
        cut = end
        while cut and (text[cut - 1] in ".;" or
                       (text[cut - 1] == "-" and cut > 1 and text[cut - 2].isspace())):
            cut -= 1
            while cut and text[cut - 1].isspace():
                cut -= 1
        if cut != end:
            text = text[:cut]
        if not text:
            raise TuChoi(f"Ô {path} không có chữ. Hãy khai tên nơi nhận hoặc nơi kính gửi")
        result.append(text)
    return result


def _validate_fields(data):
    for field, value in data.items():
        if field not in _LABELS or field in {"national_header", "motto"}:
            raise TuChoi(f"Ô {field!r} không có trong dữ liệu khung. Hãy sửa tên ô hoặc bỏ ô này")
        if field == "document_type":
            data[field] = _choice(value, field, _DOCUMENT_TYPES)
        elif field == "applies":
            data[field] = _choice(value, field, _APPLIES)
        elif field == "to_superior":
            if not isinstance(value, bool):
                raise TuChoi("Ô to_superior sai kiểu. Hãy khai true nếu gửi cấp trên hoặc false nếu không gửi")
        elif field in {"addressees", "recipients"}:
            data[field] = _clean_list(value, field)
        elif field == "signer_roles":
            _signer_roles(value)
        elif field == "signer_title":
            data[field] = _signing_text(value, field)
        elif field != "parent_org" or value is not None:
            data[field] = _one_line(value, field, allow_empty=field in {"number", "date"})

    if data.get("number") and not re.fullmatch(r"0[1-9]|[1-9][0-9]+", data["number"]):
        raise TuChoi("Ô number (số văn bản) sai quy cách. Hãy để rỗng hoặc ghi số như 05, 10, 115")
    if data.get("date"):
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", data["date"]):
                raise ValueError
            date.fromisoformat(data["date"])
        except ValueError as error:
            raise TuChoi("Ô date (ngày ban hành) không hợp lệ. Hãy ghi ngày có thật dạng yyyy-mm-dd hoặc để rỗng") from error


def _required_fields(data):
    kind = data.get("document_type")
    required = _REQUIRED + _BY_TYPE.get(kind, ())
    if kind == "to-trinh" and data.get("to_superior") is True:
        required += ("addressees",)
    if kind:
        allowed = set(required) | {"number", *_OPTIONAL[kind]}
        if kind == "to-trinh" and "to_superior" not in data:
            allowed.add("addressees")
        for field in data:
            if field not in allowed:
                raise TuChoi(f"Ô {field} ({_LABELS[field]}) không dùng cho văn bản này. Hãy bỏ ô này")
    return required


_ARCHIVE = re.compile(r"Lưu\s*:\s*VT(?=\s*[,(/]|\s+[0-9]|$)(.*)", re.IGNORECASE)
_COPY_COUNT = re.compile(r"\(\s*[0-9]+(?:\s+bản)?\s*\)|\b[0-9]+\s+bản\b|\s[0-9]+$", re.IGNORECASE)


def _recipient_messages(data):
    recipients = data.get("recipients", [])
    archive_at_end = _ARCHIVE.fullmatch(recipients[-1]) if recipients else None
    requirements = {}
    if data.get("addressees") and (not recipients or recipients[0].casefold() != "như trên"):
        requirements["Như trên"] = 'Hãy đặt «Như trên» đầu danh sách nơi nhận khi có «Kính gửi»'
    if not archive_at_end:
        requirements["Lưu: VT"] = 'Hãy đặt «Lưu: VT» cuối danh sách nơi nhận'

    warnings = []
    archive = next((match for item in reversed(recipients) if (match := _ARCHIVE.fullmatch(item))), None)
    tail = archive[1] if archive else ""
    if data.get("document_type") == "bien-ban" and not re.search(r"\bHồ sơ\b", tail, re.IGNORECASE):
        warnings.append("Ô recipients (nơi nhận biên bản) thiếu «Hồ sơ». Hãy thêm sau «Lưu: VT»")
    count = _COPY_COUNT.search(tail)
    units = _COPY_COUNT.sub("", tail)
    if not any(part.strip(" /()") and part.strip(" /()").casefold() != "hồ sơ"
               for part in units.split(",")):
        warnings.append("Ô recipients (nơi nhận) thiếu chữ viết tắt của đơn vị soạn thảo. Hãy bổ sung ở dòng lưu")
    if not count:
        warnings.append("Ô recipients (nơi nhận) thiếu số bản lưu. Hãy bổ sung ở dòng lưu")
    return requirements, warnings


def _placeholder(label):
    return f"[CẦN ĐIỀN: {label}]"


def _field_line(data, field, *, uppercase=False, prefix=""):
    text = data.get(field)
    if text is None:
        text = _placeholder(_LABELS[field])
    elif uppercase:
        text = text.upper()
    return FrameLine(field, prefix + text)


def _date_line(data):
    place = _field_line(data, "place").text
    if data.get("date"):
        day = date.fromisoformat(data["date"])
        month = f"{day.month:02d}" if day.month <= 2 else str(day.month)
        return f"{place}, ngày {day.day:02d} tháng {month} năm {day.year:04d}"
    return f"{place}, ngày     tháng     năm    "


def _bullet_lines(field, items):
    return tuple(FrameLine(field, f"- {item}{';' if i < len(items) else '.'}")
                 for i, item in enumerate(items, 1))


def _header(data, missing):
    kind = data.get("document_type")
    org = (_field_line(data, "org", uppercase=True),)
    if "parent_org" not in data or data["parent_org"] is not None:
        org = (_field_line(data, "parent_org", uppercase=True), *org)
    national = (FrameLine("national_header", _NATIONAL_HEADER), FrameLine("motto", _MOTTO))
    symbol = _field_line(data, "symbol").text
    number = (FrameLine("number", f"Số: {data.get('number') or '    '}/{symbol}"),)
    location = (FrameLine("date", _date_line(data)),) if kind and kind != "bien-ban" else ()
    rows = [(org, national), (number, location)]
    if kind == "cong-van":
        rows.append(((_field_line(data, "subject", prefix="V/v "),), ()))
    else:
        label = _DOCUMENT_TYPES.get(kind, _placeholder(_LABELS["document_type"]))
        rows.append(((FrameLine("document_type", label), _field_line(data, "subject")),))
    if kind == "quyet-dinh":
        rows.append(((_field_line(data, "issuing_authority", uppercase=True),),))
    addresses = data.get("addressees", [])
    if len(addresses) == 1:
        rows.append(((FrameLine("addressees", f"Kính gửi: {addresses[0]}"),),))
    elif addresses:
        rows.append(((FrameLine("addressees", "Kính gửi:"), *_bullet_lines("addressee", addresses)),))
    elif "addressees" in missing:
        rows.append(((FrameLine("addressees", f"Kính gửi: {_placeholder(_LABELS['addressees'])}"),),))
    for field in ("applies", "to_superior"):
        if field in missing:
            rows.append(((_field_line(data, field),),))
    return tuple(rows)


def _signature(data, missing, *, chair_title=None):
    roles = data.get("signer_roles", [])
    lines = [FrameLine("signer_roles", f"{role['authority']} {role['principal'].upper()}") for role in roles]
    if "signer_roles" in missing:
        lines.append(_field_line(data, "signer_roles"))
    title = data.get("signer_title", "")
    if "signer_title" in missing:
        lines.append(_field_line(data, "signer_title"))
    elif title and title != chair_title and not any(role["authority"] == "Q." for role in roles):
        lines.append(_field_line(data, "signer_title", uppercase=True))
    lines.append(_field_line(data, "signer_name"))
    return tuple(lines)


def _footer(data, missing, marked):
    recipients = [FrameLine("recipients", "Nơi nhận:")]
    if "recipients" in missing:
        recipients.append(_field_line(data, "recipients"))
    if "Như trên" in marked:
        recipients.append(FrameLine("recipient", _placeholder("Như trên")))
    recipients.extend(_bullet_lines("recipient", data.get("recipients", [])))
    if "Lưu: VT" in marked:
        recipients.append(FrameLine("recipient", _placeholder("Lưu: VT")))
    if data.get("document_type") == "bien-ban":
        recorder_title = FrameLine("recorder_title", "THƯ KÝ")
        label = "CHỦ TỌA"
        title = data.get("signer_title", "")
        chair_title = title if _comparison_key(title) == _comparison_key(label) else None
        chair = (FrameLine("signer_title", (chair_title or label).upper()),
                 *_signature(data, missing, chair_title=chair_title))
        # Họ tên nằm ở hàng riêng để hai bên ngang nhau dù khối chức vụ dài khác nhau.
        return (((recorder_title,), chair[:-1]), ((_field_line(data, "recorder_name"),), chair[-1:]),
                (tuple(recipients),))
    return ((tuple(recipients), _signature(data, missing)),)


def load_layout_data(raw: bytes, *, preview: bool = False) -> FrameData:
    """Kiểm byte gốc ở mức giao hoặc xem trước, trả khung đã xếp chữ và lời nhắc."""
    try:
        source = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise TuChoi("Tệp dữ liệu khung không phải UTF-8. Hãy lưu lại dưới dạng UTF-8") from error
    try:
        parsed = json.loads(source, object_pairs_hook=_JsonObject, parse_constant=_invalid_json_constant)
        data = _json_value(parsed)
    except TuChoi:
        raise
    except (ValueError, RecursionError) as error:
        raise TuChoi("Tệp dữ liệu khung không phải JSON hợp lệ. Hãy sửa cú pháp JSON") from error
    if not isinstance(data, dict):
        raise TuChoi("Tệp dữ liệu khung sai kiểu. Hãy khai một đối tượng JSON gồm các ô của khung")
    _validate_fields(data)
    if preview and "document_type" not in data:
        unused = [field for field in _NEEDS_DOCUMENT_TYPE if field in data]
        if unused:
            raise TuChoi(f"Chưa thể in các ô {', '.join(unused)}. Hãy khai document_type (loại văn bản)")
    required = _required_fields(data)
    missing = [field for field in required if field not in data
               or (field in {"addressees", "recipients"} and not data[field])]
    recipient_requirements, warnings = _recipient_messages(data)
    mandatory = data.get("applies") == "mandatory"
    marked = recipient_requirements if mandatory else {}
    if not mandatory:
        warnings[:0] = [f"Ô recipients (nơi nhận). {message}" for message in recipient_requirements.values()]
    if not preview and (missing or marked):
        fields = [f"{field} ({_LABELS[field]})" for field in missing]
        messages = [f"Thiếu ô bắt buộc: {', '.join(fields)}. Hãy khai đủ các ô này"] if fields else []
        if "parent_org" in missing:
            messages.append("Cơ quan chủ quản trực tiếp là cơ quan nào? Hãy khai null nếu không có")
        if "signer_roles" in missing:
            messages.append("Người ký ký theo tư cách nào? Hãy khai [] khi không có tiền tố ký")
        messages.extend(f"Ô recipients (nơi nhận). {message}" for message in marked.values())
        raise TuChoi(". ".join(messages))

    header = _header(data, missing)
    footer = _footer(data, missing, marked)
    return FrameData(data.get("document_type"), header, footer, tuple(warnings))


def _lines(data):
    for table in (data.header, data.footer):
        for row in table:
            for cell in row:
                yield from cell


def expected_lines(data: FrameData) -> list[str]:
    """Đọc lần lượt từng hàng và ô của hai bảng, từ trái sang phải."""
    return [line.text for line in _lines(data)]


_BLANK_SLOT = r"[.…_]+"
_DASHES = "-‐‑‒–—−"
_SYMBOL_SEGMENT = rf"[\w.{re.escape(_DASHES)}]+"
_NUMBER_LINE = re.compile(
    rf"Số(?:\s*:?\s*(?:(?:[0-9]+|{_BLANK_SLOT})\s*)?/\s*{_SYMBOL_SEGMENT}(?:/{_SYMBOL_SEGMENT})*|\s*:\s*[0-9]+)",
    re.IGNORECASE,
)
_DATE_LINE = re.compile(
    rf"([^,]+),\s*ngày(?:\s+(?:[0-9]{{1,2}}|{_BLANK_SLOT}))?"
    rf"\s+tháng(?:\s+(?:[0-9]{{1,2}}|{_BLANK_SLOT}))?\s+năm(?:\s+(?:[0-9]{{4}}|{_BLANK_SLOT}))?",
    re.IGNORECASE,
)
_LOCALITY_PREFIX = re.compile(r"^(?:(?:thành phố|thị xã|thị trấn|đặc khu|tổ dân phố|khu phố|"
                              r"tỉnh|huyện|quận|phường|xã|thôn|ấp|bản)\s+)", re.IGNORECASE)
_PREFIXED_LINES = {"kính gửi": "addressees", "nơi nhận": "recipients"}
_LABEL_LINE = re.compile(r"^(kính gửi|nơi nhận)(?= |:|$)")
_RECIPIENT_REFERENCE = re.compile(r"như (?:trên|điều)\b")
ND_LIST_MARKER = re.compile(r"^(?:\*{1,2})?(\d+[.)]|[A-Za-zĐđ]\)|[-+*])(?:\*{1,2})?(?=\s|$)")
_EXACT_FIELDS = {"parent_org", "org", "subject", "issuing_authority", "signer_title", "signer_roles",
                 "signer_name", "recorder_title", "recorder_name"}
# Ba vần mở oa, oe, uy theo quy tắc trong counters.py, giữ nguyên phụ âm đầu qu.
_OPEN_TONE = re.compile(r"(?<!q)(?:o[àáảãạèéẻẽẹ]|u[ỳýỷỹỵ])(?![^\W_])")
_OLD_TONE = dict(zip("àáảãạèéẻẽẹỳýỷỹỵ", "òa óa ỏa õa ọa òe óe ỏe õe ọe ùy úy ủy ũy ụy".split()))


def _visible_text(text):
    return _normalized_text(text.replace("*", "")).lstrip(" #>")


def _comparison_key(text):
    return _OPEN_TONE.sub(lambda match: _OLD_TONE[match[0][-1]], _visible_text(text).casefold())


def _number_or_date_key(key):
    return re.sub(r"^số\s*:\s*", "số ", key)


_NATIONAL_HEADER_KEY = _comparison_key(_NATIONAL_HEADER)


def frame_line_kind(text: str, *, weak_label: bool = True) -> str | None:
    """Tên ô mà dòng này trông giống. `weak_label` nhận cả nhãn thiếu dấu hai chấm."""
    key = _comparison_key(text)
    if _NUMBER_LINE.fullmatch(key) and (":" in key or key.rsplit("/", 1)[-1].lstrip()[:1].isalpha()):
        return "number"
    if re.match(r"lưu\s*:\s*vt", key):
        return "recipients"
    if label := _LABEL_LINE.match(key):
        tail = key[label.end():].lstrip()
        field = _PREFIXED_LINES[label[0]]
        if tail.startswith(":"):
            return field
        if weak_label:
            if not tail or (field == "addressees" and not tail.endswith((".", "!"))):
                return field
            if field == "recipients" and (_RECIPIENT_REFERENCE.match(tail) or (
                _visible_text(text)[label.end():].lstrip()[:1].isupper() and not tail.endswith((".", "!", "?", "…"))
            )):
                return field
    if re.match(r"v/v(?:\s|:|$)", key):
        return "subject"
    if _DATE_LINE.fullmatch(key):
        locality = _LOCALITY_PREFIX.sub("", _visible_text(text).partition(",")[0].strip()).split()
        if locality and all(word[0].isupper() or word.isdecimal() or not word.strip(_DASHES) for word in locality):
            return "date"
    if key == _NATIONAL_HEADER_KEY:
        return "national_header"
    if re.fullmatch(r"độc lập\s*[-‐‑‒–—−]\s*tự do\s*[-‐‑‒–—−]\s*hạnh phúc", key):
        return "motto"
    return None


def _first_duplicate(rows, exact, number_and_date, *, whole_block=False, lists=(), sentence_lines=frozenset()):
    keys = [_comparison_key(text) for _, text, _ in rows]
    items = tuple((key.rstrip(" ;.") or None) if row[2] else None for row, key in zip(rows, keys)) if lists else ()
    notices = []
    for index, ((number, text, is_item), key) in enumerate(zip(rows, keys)):
        if not key:
            continue
        for field, expected in lists:
            if items[index:index + len(expected)] == expected:
                return (number, field), notices
        field = number_and_date.get(_number_or_date_key(key)) or frame_line_kind(text, weak_label=whole_block and not is_item)
        if field:
            return (number, field), notices
        if not is_item and (field := exact.get(key)):
            if number not in sentence_lines:
                return (number, field), notices
            notices.append((number, field))
    return None, notices


def check_body_duplicates(body: str, data: FrameData, *, blocks=None) -> tuple[str, ...]:
    """So dòng nguồn và đoạn Word. Chỉ trả lời nhắc khi không có dòng bị từ chối."""
    exact = {_comparison_key(text): "document_type" for text in _DOCUMENT_TYPES.values()}
    number_and_date = {}
    lists = {"addressee": [], "recipient": []}
    for line in _lines(data):
        if line.field in {"number", "date"} and "[CẦN ĐIỀN" not in line.text and (key := _comparison_key(line.text)):
            number_and_date[_number_or_date_key(key)] = line.field
        if line.field in lists and line.text.startswith("- "):
            lists[line.field].append(_comparison_key(line.text[2:]).rstrip(" ;.") or None)
        if line.field in _EXACT_FIELDS and "[CẦN ĐIỀN: " not in line.text:
            text = line.text.removeprefix("V/v ") if line.field == "subject" and data.document_type == "cong-van" else line.text
            if key := _comparison_key(text):
                exact.setdefault(key, line.field)
    lists = [(field, tuple(lists[item])) for item, field in (("addressee", "addressees"), ("recipient", "recipients"))
             if len(lists[item]) >= 2 and all(lists[item])]
    lines = body.replace("\r\n", "\n").split("\n")
    source, printed, sentence_lines = [], [], set()
    if blocks is None:
        exact = {}
        try:
            start = CHECKED.dau_than_bai_nd30(lines)
        except TuChoi:
            return ()  # Giữ lỗi phân tích phần khai do bộ đọc đã báo.
        for number, text in enumerate(lines[start:], start + 1):
            text = text.lstrip()
            source.append((number, text, False))
            if marker := ND_LIST_MARKER.match(text):
                source.append((number, text[marker.end():], False))
        blocks = ()
    for block, text in zip(blocks, CHECKED.chu_than_bai(blocks, "nd30")):
        start, end = block["dong_dau"], block["dong_cuoi"]
        marker = block.get("ky_hieu")
        raw_lines = lines[start - 1:end]
        if marker is not None:
            raw_lines[0] = raw_lines[0].partition(marker)[2]
            text = text.partition(" ")[2]
        elif start < end:
            text_lines = [line.replace("*", "").strip() for line in raw_lines]
            for number, (before, after) in enumerate(zip(text_lines, text_lines[1:]), start):
                if after[:1].islower():
                    sentence_lines.add(number)
                if not before.endswith((".", "!", "?", "…")):
                    sentence_lines.add(number + 1)
        source.extend((number, line, marker is not None) for number, line in enumerate(raw_lines, start))
        printed.append((start, text, marker is not None))
    source_match, notices = _first_duplicate(source, exact, number_and_date, sentence_lines=sentence_lines)
    printed_match, _ = _first_duplicate(printed, exact, number_and_date, whole_block=True, lists=lists)
    matches = (source_match, printed_match)
    first = min((match for match in matches if match is not None), key=lambda match: match[0], default=None)
    if first is not None:
        number, field = first
        label = _LABELS.get(field, "chức danh thư ký")
        raise TuChoi(f"Thân bài có dòng {number} trùng ô {field} ({label}) của khung. "
                     "Hãy bỏ dòng này trong thân bài vì khung đã in")
    return tuple(f"Nhắc: dòng {number} của thân bài giống ô {field} ({_LABELS.get(field, 'chức danh thư ký')}) "
                 "mà khung đã in. Nếu là chép thừa thì bỏ dòng này" for number, field in notices)
