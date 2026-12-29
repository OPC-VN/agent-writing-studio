"""Kiểm tra hồ sơ theo bản thảo và lưu biên nhận cho đúng tệp Word đã đọc lại."""
from __future__ import annotations

import importlib.util
import io
import json
import re
from pathlib import Path
from typing import Any, Callable, Iterable
from unicodedata import category
from zipfile import BadZipFile, ZipFile

_SPEC = importlib.util.spec_from_file_location("editorial", Path(__file__).with_name("editorial.py"))
ed = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ed)


def validate_schema(name: str, data: dict) -> None:
    from jsonschema import Draft202012Validator

    path = Path(__file__).resolve().parents[1] / "schemas" / f"{name}.schema.json"
    error = next(Draft202012Validator(json.loads(path.read_bytes())).iter_errors(data), None)
    if error:
        raise ValueError(f"{name} không hợp lệ tại {error.json_path} ({error.validator})")


def read_record(path: Path, expected: str) -> dict:
    data = path.read_bytes()
    if ed.digest(data) != expected:
        raise ValueError(f"Mã kiểm tra không khớp {path.name}")
    return decode_record(path, data)


def decode_record(path: Path, data: bytes) -> dict:
    def unique_object(pairs):
        record = {}
        for key, value in pairs:
            if key in record:
                raise TuChoi(f"{path.name} có khóa lặp {key!r}")
            record[key] = value
        return record

    record = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(record, dict):
        raise ValueError(f"Hồ sơ không hợp lệ {path.name}")
    return record


def check_frame_hash(record: dict, name: str, expected: str | None) -> None:
    field = "layout_data_sha256"
    if expected is None:
        if field in record:
            raise TuChoi(f"{name} có {field} nhưng lệnh giao thiếu khung")
    elif record.get(field) != expected:
        raise TuChoi(f"{name} thiếu hoặc lệch {field}. Hãy đọc duyệt đúng tệp khung rồi giao lại")


def check_reviews(folder: Path, plan: dict, content: str, frame_hash: str | None) -> None:
    limit, used = plan["review_limit"], plan["rounds_used"]
    if type(limit) is not int or type(used) is not int or not 1 <= used <= limit:
        raise ValueError("Chưa kiểm hoặc vượt số lượt đã duyệt")
    if plan["open_issues"] != []:
        raise ValueError("Còn vấn đề chưa xử lý, chỉ xuất xem trước")
    for name in ("critique", "reading"):
        report = read_record(folder / f"{name}.json", plan["reviews"][name])
        if report["source_sha256"] != content or not report["summary"].strip():
            raise ValueError(f"{name} chưa kiểm bản hiện tại")
        if name == "critique":
            validate_schema("critique", report)
            if report["blind_referee"] is not True:
                raise ValueError("Cần phản biện độc lập")
        elif (report.get("blind") is not True or not report.get("reader_decision", "").strip()
              or report.get("open_issues") != []):
            raise ValueError("Thiếu kết quả đọc độc lập")
        else:
            check_frame_hash(report, "reading.json", frame_hash)
        if report.get("must_fix") or report.get("open_issues"):
            raise ValueError(f"{name} còn việc cần sửa")
    if plan["source_sha256"] != content:
        raise ValueError("Nội dung khác bản đã kiểm")
    if plan["writing_mode"] != "author-only":
        outline = (folder / plan["approved_outline_ref"]).resolve()
        if not outline.is_relative_to(folder.resolve()) or not outline.is_file():
            raise ValueError("Thiếu dàn ý đã duyệt trong thư mục ca")
        if ed.digest(outline.read_bytes()) != plan["outline_sha256"]:
            raise ValueError("Dàn ý đã đổi")
    issues = ed.review_issues(plan)
    if issues:
        raise ValueError("\n".join(issues))


def check_origin(folder: Path, plan: dict, provenance: Path, *, document_type: str | None = None) -> dict:
    record = read_record(provenance, plan["provenance_sha256"])
    if "layout" in record:
        raise ValueError("Hồ sơ đầu vào đã có layout. Hãy dùng bản tự khai trước khi giao Word")
    meta = read_record(folder / "draft.meta.json", record["draft_meta_sha256"])
    validate_schema("provenance", record)
    validate_schema("draft", meta)
    if "document" in record:
        raise ValueError("Dùng bản tự khai trước xuất, hồ sơ này đã gắn với tệp khác")
    if document_type is not None:
        if record["genre"] != "administrative" or meta["genre"] != "administrative":
            raise TuChoi("Khung yêu cầu genre: administrative trong bản tự khai")
        if meta.get("structure_id") != document_type:
            raise TuChoi(f"structure_id trong bản tự khai phải khớp document_type của khung ({document_type})")
    if (meta["genre"] != record["genre"] or record.get("writing_mode", plan["writing_mode"]) != plan["writing_mode"]
            or record.get("source_sha256", plan["source_sha256"]) != plan["source_sha256"]
            or record.get("contributions", plan["contributions"]) != plan["contributions"]):
        raise ValueError("Hồ sơ đóng góp không khớp")
    if meta.get("writing_mode", plan["writing_mode"]) != plan["writing_mode"]:
        raise ValueError("Chế độ viết trong bản tự khai khác kế hoạch giao")
    context = folder / "context.json"
    if context.is_file():
        declared = json.loads(context.read_bytes())
        if declared.get("writing_mode", plan["writing_mode"]) != plan["writing_mode"]:
            raise ValueError("Chế độ viết trong context.json khác kế hoạch giao")
    if plan["writing_mode"] != "author-only" and not meta["outline_approved"]:
        raise ValueError("Chưa duyệt dàn ý")
    origin = record["origin"]
    rates = [origin[k] for k in ("machine_pct", "machine_edited_pct", "human_pct")]
    if (any(type(x) not in (float, int) or not 0 <= x <= 100 for x in rates)
            or abs(sum(rates) - 100) > 0.1 or origin.get("undeclared_sentences", 0)
            or type(origin["sentences_total"]) is not int or origin["sentences_total"] < 1):
        raise ValueError("Tỷ lệ hoặc độ phủ câu chưa hợp lệ")
    spans = meta["machine_written_spans"]
    if not isinstance(spans, list) or len(spans) > origin["sentences_total"]:
        raise ValueError("Bản tự khai có số câu không hợp lệ")
    total = origin["sentences_total"]
    machine = sum(s["origin"] == "machine" for s in spans)
    counts = (machine, len(spans) - machine, total - len(spans))
    if (len({s["sentence_id"] for s in spans}) != len(spans)
            or any(abs(100 * count / total - rate) > 0.05 for count, rate in zip(counts, rates))):
        raise ValueError("Hồ sơ câu và tỷ lệ nguồn gốc mâu thuẫn")
    if not record["model"]["name"].strip() or not record["genre"].strip():
        raise ValueError("Thiếu nguồn gốc")
    mode = plan["writing_mode"]
    roles = plan["contributions"]
    if not roles["thesis"].strip() or not roles["approval"].strip():
        raise ValueError("Chưa khai vai trò")
    if mode == "author-only":
        if spans or record["stylometric_polish"] is not False or roles["drafting"] != "author":
            raise ValueError("Bản tác giả có dấu chỉnh sửa chưa giải quyết")
    elif mode not in {"ai-drafting", "co-writing"} or roles["drafting"] != (
        "ai" if mode == "ai-drafting" else "mixed"
    ) or not spans or record["stylometric_polish"] is not True:
        raise ValueError("Chế độ viết không khớp hồ sơ")
    return record


def check_author_confirmation(plan: Any, text: str) -> None:
    if not isinstance(plan, dict) or plan.get("writing_mode") != "author-only":
        return
    confirmation = plan.get("author_confirmation")
    if (not isinstance(confirmation, dict)
            or confirmation.get("no_machine_written_or_edited_sentences") is not True):
        raise ValueError(
            "Thiếu xác nhận hợp lệ trong author_confirmation. Hãy hỏi tác giả xác nhận không câu nào "
            "do máy viết hay sửa, rồi ghi xác nhận cùng mã băm của bản giao."
        )
    if confirmation.get("source_sha256") != ed.content_hash(text):
        raise ValueError(
            "author_confirmation.source_sha256 không khớp bản giao. "
            "Hãy xin tác giả xác nhận lại đúng nội dung này rồi ghi mã băm mới."
        )


def validate_request(plan: dict, mode: str, original: str | None, text: str) -> None:
    policy = plan["policy"]
    if policy not in ("required", "permitted", "unknown"):
        raise ValueError("Chưa xác định chính sách giao")
    if mode != "full" and policy == "unknown":
        raise ValueError("Chưa xác định điều kiện công bố, hãy giao đủ hồ sơ")
    if mode == "author-original" and plan["writing_mode"] != "author-only":
        raise ValueError("Chỉ áp dụng cho chế độ tác giả tự viết")
    if plan["writing_mode"] == "author-only":
        if not original:
            raise ValueError("Thiếu bản gốc")
        data = Path(original).read_bytes()
        if ed.digest(data) != plan["original_sha256"] or ed.content_hash(
            data.decode("utf-8")
        ) != ed.content_hash(text):
            raise ValueError("Khác bản gốc, giữ nguyên và tách đề xuất chỉnh sửa")
    if not plan["author"].strip():
        raise ValueError("Thiếu tên tác giả đã xác nhận")


def save_new(path: Path, data: bytes) -> None:
    """Không ghi đè bản đã giao, kể cả khi hai tác vụ chọn cùng tên."""
    stream = path.open("xb")
    try:
        with stream as target:
            target.write(data)
            target.flush()
    except OSError:
        path.unlink(missing_ok=True)
        raise


def co_dinh_doan(blocks: Iterable[dict]) -> list[dict]:
    """Giữ cùng các mẩu chữ cho các lượt đọc dự kiến và dựng tài liệu."""
    return [dict(block, doan=list(block["doan"]))
            if "doan" in block and not isinstance(block["doan"], list) else block
            for block in blocks]


def chu_than_bai(blocks: list[dict], layout: str = "default") -> list[str]:
    """Chữ của từng đoạn trong Word, gồm ký hiệu gõ thành chữ ở kiểu nd30."""
    paragraphs = []
    for block in blocks:
        if "chu" in block:
            paragraphs.append(block["chu"])
        else:
            marker = None
            if layout == "nd30":
                marker = block.get("ky_hieu")
                if block["loai"] == "gach_dau_dong" and marker == "*":
                    marker = "-"
            chu = "".join(run.chu for run in block["doan"])
            paragraphs.append(" ".join(filter(None, (marker, chu))))
    return paragraphs


class TuChoi(ValueError):
    """Từ chối trước khi tạo tệp giao hoặc tệp xem trước."""


def dau_than_bai_nd30(lines: list[str]) -> int:
    """Chỉ bỏ đầu tệp khi đã kiểm cấu trúc phần khai DN5."""
    if not lines or lines[0].strip() != "---":
        return 0
    stop = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if stop is None:
        return 0
    has_key = False
    first_text = first_bad = None
    for number, line in enumerate(lines[1:stop], start=2):
        if not line.strip():
            continue
        if first_text is None:
            first_text = number
        if re.fullmatch(r"[A-Za-z0-9_-]+:(?:[ \t].*)?", line):
            has_key = True
        elif not line.lstrip().startswith("#") and not (has_key and line.startswith((" ", "\t", "- "))):
            if first_bad is None:
                first_bad = number
    bad_line = first_bad if has_key else first_text
    if bad_line is not None:
        raise TuChoi(f"phần khai đầu tệp sai tại dòng {bad_line}. Hãy dùng khóa ASCII dạng "
                     "khoa: gia tri, hoặc đưa dòng nội dung ra sau dấu đóng phần khai")
    return stop + 1


def dinh_dang_word(doc) -> list[bytes]:
    """Mỗi ký tự Word mang bit đậm và nghiêng hiệu lực."""
    from docx.oxml.ns import qn
    from docx.text.run import Run

    defaults = doc.styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr")
    mac_dinh = 0
    for bit, tag in ((1, "w:b"), (2, "w:i")):
        el = defaults[0].find(qn(tag)) if defaults else None
        if el is not None and el.get(qn("w:val")) not in ("0", "off", "false"):
            mac_dinh |= bit

    cache = {}

    def bit_kieu(style):
        if style is None:
            return 0
        key = (style.type, style.style_id)
        if key not in cache:
            font = style.font
            # Các thuộc tính đậm/nghiêng trong kiểu là thuộc tính đảo.
            cache[key] = bit_kieu(style.base_style) ^ (int(bool(font.bold)) | int(bool(font.italic)) << 1)
        return cache[key]

    result = []
    for para in doc.paragraphs:
        para_bits = mac_dinh ^ bit_kieu(para.style)
        bits = bytearray()
        fragments = []
        for item in para.iter_inner_content():
            for run in (item,) if isinstance(item, Run) else item.runs:
                mask = para_bits ^ bit_kieu(run.style)
                for bit, value in ((1, run.bold), (2, run.italic)):
                    if value is not None:
                        mask = (mask | bit) if value else (mask & ~bit)
                fragments.append(run.text)
                bits.extend(bytes((mask,)) * len(run.text))
        # Đọc thiếu mẩu định dạng thì không lấy nó làm bằng chứng bỏ sao.
        result.append(bytes(bits) if "".join(fragments) == para.text else bytes(len(para.text)))
    return result


def _dau_dong_goc(line):
    """Nhận vị trí ký hiệu từ chữ nguồn, không dùng phân loại của bộ đọc."""
    text = line.lstrip()
    hashes = len(text) - len(text.lstrip("#"))
    if 1 <= hashes <= 6 and text[hashes:hashes + 1].isspace():
        return "heading", 0, "#" * hashes
    start = len(text) - len(text.lstrip("*"))
    if not 1 <= start <= 2 or text[start:start + 1].isspace():
        start = 0
    body = text[start:]
    words = body.split(maxsplit=1)
    if words:
        token = words[0]
        stars = len(token) - len(token.rstrip("*"))
        marker = token[:-stars] if 1 <= stars <= 2 and token != "*" else token
        if marker in ("-", "*", "+") and body[len(token):len(token) + 1].isspace():
            return "gach", start, marker
        if marker.endswith((".", ")")) and marker[:-1].isdecimal():
            return "khoan", start, marker
        if len(marker) == 2 and marker[1] == ")" and marker[0] in (
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzĐđ"
        ):
            return "diem", start, marker
    words = text.replace("*", "").split(maxsplit=2)
    if len(words) >= 2 and words[0] == "Điều":
        so, dau, _ = words[1].partition(".")
        if dau and so.isdecimal():
            return "dieu", 0, ""
    return "doan", 0, ""


def _cum_sao_goc(chu, i):
    end = i + 1
    while end < len(chu) and chu[end] == "*":
        end += 1
    return end


def _co_the_nhan_goc(chu, dau, cuoi, *, mo):
    left = chu[dau - 1] if dau else ""
    right = chu[cuoi:cuoi + 1]
    open_chars = ("(", "[", "{", "«", "“", "‘")
    close_chars = (")", "]", "}", "»", "”", "’")
    stops = (".", ",", ";", ":", "!", "?", "…")
    quotes = ('"', "'")
    if mo:
        if left and not left.isspace() and left not in open_chars + quotes:
            return False
        if right in quotes:
            return not left or left.isspace()
        return bool(right and not right.isspace() and right not in close_chars + stops)
    if right and not right.isspace() and not category(right).startswith("P"):
        return False
    if not left or left.isspace() or left in open_chars:
        return False
    if left in quotes:
        return not right or right.isspace() or right in stops + close_chars
    return True


def _so_doan_word(nguon, lines, word, flags, sau_ky_hieu, bo_dau_nhan, tu_choi):
    j = 0
    trim = len(word) - len(word.lstrip())
    word = word.strip()
    flags = flags[trim:trim + len(word)]

    def so_phan(first, last, mask=0):
        nonlocal j
        for i in range(first, last):
            char = nguon[i]
            if i == sau_ky_hieu:
                while j < len(word) and word[j].isspace():
                    j += 1
                if char.isspace():
                    continue
            if char.isspace():
                if i and nguon[i - 1].isspace():
                    continue
                if j >= len(word) or not word[j].isspace():
                    tu_choi(lines[i])
                while j < len(word) and word[j].isspace():
                    j += 1
            else:
                if j >= len(word) or char != word[j] or (mask and (j >= len(flags) or flags[j] & mask != mask)):
                    tu_choi(lines[i])
                j += 1

    i = 0
    while bo_dau_nhan and (start := nguon.find("*", i)) >= 0:
        so_phan(i, start)
        end = _cum_sao_goc(nguon, start)
        width = end - start
        closing = nguon.find("*", end) if 2 <= width <= 3 else -1
        close_end = _cum_sao_goc(nguon, closing) if closing >= 0 else -1
        opens = 2 <= width <= 3 and _co_the_nhan_goc(nguon, start, end, mo=True)
        if opens and closing >= 0 and close_end - closing == width and _co_the_nhan_goc(
            nguon, closing, close_end, mo=False
        ):
            if word[j:j + width] == nguon[start:end]:
                so_phan(start, close_end)
            else:
                so_phan(end, closing, 1 if width == 2 else 3)
            i = close_end
        else:
            if 2 <= width <= 3 and (opens or _co_the_nhan_goc(nguon, start, end, mo=False)):
                tu_choi(lines[start])
            so_phan(start, end)
            i = end
    so_phan(i, len(nguon))
    if j != len(word):
        tu_choi(lines[-1])


def khoang_dong_word(blocks: Iterable[dict]) -> list[tuple[int | None, int | None]]:
    """Chỉ lấy mốc dòng, không lấy chữ hoặc kiểu khối từ bộ đọc để đối chiếu."""
    return [(block.get("dong_dau"), block.get("dong_cuoi")) for block in blocks]


KIEM_CHU_WORD_ND30 = {
    "tim_than_bai": dau_than_bai_nd30,
    "dau_gach": "-",
    "in_ky_hieu_khoan": True,
    "bo_dau_tieu_de": True,
    "bo_dau_nhan": True,
    "ky_tu_ke": "-*",
}


def kiem_chu_word(text: str, actual: list[str], line_ranges: list[tuple[int | None, int | None]], *,
                  dinh_dang: list[bytes] | None = None,
                  tim_than_bai: Callable[[list[str]], int] | None = None,
                  dau_gach: str | None = None, in_ky_hieu_khoan: bool = True,
                  bo_dau_tieu_de: bool = True, bo_dau_nhan: bool = True,
                  ky_tu_ke: str = "-*") -> None:
    """Đi song song chữ nguồn và chữ Word, mốc dòng từ 1 và gồm hai đầu."""
    lines = text.replace("\r\n", "\n").split("\n")
    next_line = (tim_than_bai(lines) if tim_than_bai else 0) + 1
    flags = dinh_dang if dinh_dang is not None else [b""] * len(actual)

    def tu_choi(line):
        raise TuChoi(f"Word khác nội dung dự kiến theo bài gốc tại dòng {line}. "
                     "Hãy kiểm tra ranh giới đoạn, ký hiệu và định dạng chữ ở dòng đó")

    def ke_ngang(value):
        return len(value) >= 3 and value[0] in ky_tu_ke and len(set(value)) == 1

    def kiem_dong(number):
        value = lines[number - 1].lstrip()
        stars = len(value) - len(value.lstrip("*"))
        if 1 <= stars <= 2:
            after_stars = value[stars:]
            hashes = len(after_stars) - len(after_stars.lstrip("#"))
            if 1 <= hashes <= 6 and after_stars[hashes:hashes + 1].isspace():
                raise TuChoi(f"dấu sao trước tiêu đề tại dòng {number}. "
                             "Hãy bỏ dấu sao trước # hoặc viết # **Tên mục**")
        if value.startswith(("~~~", "\x60\x60\x60")):
            raise TuChoi(f"hàng rào mã tại dòng {number}. Hãy bỏ hàng rào và viết mã thành chữ nguyên văn")
        return value.rstrip()

    def kiem_khoang_trong(stop):
        for number in range(next_line, stop):
            value = kiem_dong(number)
            if value and not ke_ngang(value):
                tu_choi(number)

    for index, (first, last) in enumerate(line_ranges):
        if type(first) is not int or type(last) is not int or not next_line <= first <= last <= len(lines):
            tu_choi(next_line)
        kiem_khoang_trong(first)
        kiem_dong(first)
        if index >= len(actual) or index >= len(flags):
            tu_choi(first)
        dau = lines[first - 1].lstrip()
        kind, pos, marker = _dau_dong_goc(dau)
        for number in range(first + 1, last + 1):
            value = kiem_dong(number)
            if (kind == "heading" or not value or ke_ngang(value) or _dau_dong_goc(value)[0] != "doan"
                    or (kind in ("gach", "khoan", "diem", "dieu")
                        and value.replace("*", "").split() == ["QUYẾT", "ĐỊNH:"])):
                tu_choi(number)
        sau_ky_hieu = -1
        if kind == "heading" and bo_dau_tieu_de:
            dau = dau[:pos] + dau[pos + len(marker):].lstrip()
        elif kind in ("gach", "khoan", "diem"):
            if kind == "gach" and marker == "*" and dau_gach is not None:
                dau = dau[:pos] + dau_gach + dau[pos + 1:]
                marker = dau_gach
            if kind in ("khoan", "diem") and not in_ky_hieu_khoan and pos == 0:
                dau = dau[len(marker):].lstrip()
            else:
                sau_ky_hieu = pos + len(marker)
                while dau[sau_ky_hieu:sau_ky_hieu + 1] == "*":
                    sau_ky_hieu += 1
        chunks = [dau.strip(), *(line.strip() for line in lines[first:last])]
        nguon = " ".join(chunks)
        positions = [n for n, chunk in enumerate(chunks, first) for _ in chunk + " "]
        _so_doan_word(nguon, positions, actual[index], flags[index], sau_ky_hieu, bo_dau_nhan, tu_choi)
        next_line = last + 1
    kiem_khoang_trong(len(lines) + 1)
    if len(actual) > len(line_ranges):
        tu_choi(min(next_line, len(lines)))



def load_frame_module():
    # docx_frame dùng phép so thân bài của mô-đun này. Chỉ nạp khi publish đã chạy.
    if __package__:
        from . import docx_frame
        return docx_frame
    spec = importlib.util.spec_from_file_location("docx_frame", Path(__file__).with_name("docx_frame.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def khoi_bai_khung(text, parse, frame_api, frame):
    for number, line in enumerate(text.split("\n"), 1):
        for char in line:
            if category(char) in {"Cf", "Zl", "Zp"} or char == "\x85":
                raise TuChoi(f"Thân bài dòng {number} có ký tự U+{ord(char):04X}. Hãy xóa rồi thử lại")
    try:
        blocks = parse(text, layout="nd30")
    except TuChoi:
        frame_api.check_body_duplicates(text, frame)
        raise
    warnings = frame_api.check_body_duplicates(text, frame, blocks=blocks)
    if frame.document_type == "quyet-dinh" and not any(k.get("quyet_dinh") for k in blocks):
        raise TuChoi("Quyết định thiếu dòng «QUYẾT ĐỊNH:». Hãy thêm dòng này đứng riêng, cách đoạn thường bằng dòng trống")
    return blocks, warnings


def expected_frame_table(rows, *, heading, document_type):
    """Chốt chữ từng đoạn, gồm đoạn giữ đường kẻ và ô trống của mẫu."""
    dividers = {"org", "motto"}
    if heading and document_type != "cong-van":
        dividers.add("subject")
    return tuple(
        tuple(tuple(text for field, line in cell
                    for text in ((line, "") if field in dividers else (line,))) or ("",) for cell in row)
        for row in rows
    )


def frame_table_paragraphs(table, expected, name):
    from docx.oxml.ns import qn

    error = f"Word sai cấu trúc hai bảng của khung ở bảng {name}"
    advice = ". Hãy dựng lại Word hoặc báo lỗi công cụ"
    if ([child.tag for child in table] != [qn("w:tblPr"), qn("w:tblGrid"), *[qn("w:tr")] * len(expected)]
            or [child.tag for child in table.tblGrid] != [qn("w:gridCol")] * 2
            or table.tblPr.find(qn("w:bidiVisual")) is not None):
        raise TuChoi(error + advice)
    result = []
    for number, (row, expected_row) in enumerate(zip(table.tr_lst, expected), 1):
        row_error = f"{error}, hàng {number}"
        if ([child.tag for child in row] != [qn("w:trPr"), *[qn("w:tc")] * len(expected_row)]
                or row.trPr.xpath("./w:gridBefore | ./w:gridAfter | ./w:hidden | ./w:trHeight[@w:hRule='exact']")):
            raise TuChoi(row_error + advice)
        cells = []
        for column, (cell, expected_cell) in enumerate(zip(row.tc_lst, expected_row), 1):
            cell_error = f"{row_error}, ô {column}"
            if [child.tag for child in cell] != [qn("w:tcPr"), *[qn("w:p")] * len(expected_cell)]:
                raise TuChoi(cell_error + advice)
            span = cell.tcPr.xpath("./w:gridSpan")
            if (cell.tcPr.xpath("./w:hMerge | ./w:vMerge")
                    or [item.get(qn("w:val")) for item in span] != (["2"] if len(expected_row) == 1 else [])):
                raise TuChoi(cell_error + advice)
            cells.append(tuple(cell.p_lst))
        result.append(tuple(cells))
    return tuple(result)


def page_header_only(header):
    from docx.oxml.ns import qn

    tokens = []
    for paragraph in header:
        if paragraph.tag != qn("w:p"):
            return False
        for child in paragraph:
            if child.tag == qn("w:pPr"):
                continue
            if child.tag != qn("w:r"):
                return False
            tokens.extend((node.tag, node) for node in child if node.tag != qn("w:rPr"))
        if tokens and paragraph is not header[-1]:
            return False
    if not tokens:
        return True
    field = qn("w:fldChar")
    if [tag for tag, _ in tokens] != [field, qn("w:instrText"), field, qn("w:t"), field]:
        return False
    begin, instruction, separate, number, end = (node for _, node in tokens)
    return ([node.get(qn("w:fldCharType")) for node in (begin, separate, end)] == ["begin", "separate", "end"]
            and (instruction.text or "").split() == ["PAGE", r"\*", "Arabic"]
            and re.fullmatch(r"[0-9]+", number.text or "") is not None)


def check_word_stories(buffer, document_part=None):
    """Đọc mọi phần XML có thể chứa chữ, kể cả phần không còn nối với thân tệp."""
    from docx.oxml.ns import qn
    from lxml import etree

    error = "Word chứa vùng chữ ngoài nội dung được duyệt"
    forbidden = {qn(f"w:{name}") for name in (
        "sdt", "txbxContent", "drawing", "pict", "object", "ins", "del", "delText",
        "delInstrText", "moveFrom", "moveTo", "altChunk", "subDoc", "sym", "numPr",
        "vanish", "webHidden", "specVanish",
    )}
    text_tags = {qn("w:t"), qn("w:instrText"), qn("m:t"), qn("a:t")}
    story_tags = {qn(f"w:{name}") for name in ("document", "hdr", "ftr", "footnotes", "endnotes", "comments")}
    paragraph_children = {qn("w:pPr"), qn("w:r")}
    run_children = {qn(f"w:{tag}") for tag in ("rPr", "t", "br", "cr", "tab")}
    body_properties = {qn(f"w:{tag}") for tag in ("pStyle", "rStyle", "sectPr")}
    margin_styles = {qn("w:hdr"): "Header", qn("w:ftr"): "Footer"}
    banner = "BẢN XEM TRƯỚC, CHƯA KIỂM"
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with ZipFile(buffer) as package:
        entries = package.namelist()
        if len(set(entries)) != len(entries):
            raise TuChoi("Gói Word chứa phần trùng tên")
        types = etree.fromstring(package.read("[Content_Types].xml"), parser)
        xml_parts = {node.get("PartName", "").lstrip("/") for node in types
                     if node.get("ContentType", "").endswith(("+xml", "/xml"))}
        xml_extensions = {node.get("Extension", "").casefold() for node in types
                          if node.get("ContentType", "").endswith(("+xml", "/xml"))}
        xml_extensions.add("xml")
        for name in entries:
            if name not in xml_parts and name.rpartition(".")[2].casefold() not in xml_extensions:
                continue
            root = etree.fromstring(package.read(name), parser)
            if root.tag == qn("w:hdr"):
                for paragraph in root.iter(qn("w:p")):
                    has_page = any((node.text or "").split()[:1] == ["PAGE"]
                                   for node in paragraph.iter(qn("w:instrText")))
                    if has_page and any(qn("w:fldLock") in node.attrib for node in paragraph.iter(qn("w:fldChar"))):
                        raise TuChoi("Trường PAGE trong Word có fldLock. Hãy dựng lại Word")
                for field in root.iter(qn("w:fldSimple")):
                    if field.get(qn("w:instr"), "").split()[:1] == ["PAGE"] and qn("w:fldLock") in field.attrib:
                        raise TuChoi("Trường PAGE trong Word có fldLock. Hãy dựng lại Word")
            if document_part is None:
                if next(root.iter(qn("w:tbl")), None) is not None:
                    raise TuChoi("Word không khung chứa bảng ngoài nội dung đã duyệt")
                continue
            if root.tag not in story_tags:
                continue
            for paragraph in root.iter(qn("w:p")):
                if banner in "".join(node.text or "" for node in paragraph.iter() if node.tag in text_tags):
                    raise TuChoi(f"Word chứa dấu «{banner}»")
            if any(node.tag in forbidden for node in root.iter()):
                raise TuChoi(error)
            if name == document_part:
                for paragraph in root.iter(qn("w:p")):
                    if (any(child.tag not in paragraph_children for child in paragraph)
                            or any(node.tag not in run_children for run in paragraph.findall(qn("w:r")) for node in run)
                            or any(node.tag in body_properties for node in paragraph.iter())):
                        raise TuChoi(error)
                continue
            if any(node.get(qn("w:val")) != margin_styles.get(root.tag) for node in root.iter(qn("w:pStyle"))):
                raise TuChoi(error)
            if root.tag == qn("w:hdr") and page_header_only(root):
                continue
            if root.tag == qn("w:hdr") or any(
                (node.tag in text_tags and node.text) or node.tag in {qn("w:fldChar"), qn("w:fldSimple")}
                for node in root.iter()
            ):
                raise TuChoi(error)


def check_framed_styles(doc):
    from docx.oxml.ns import qn

    styles = doc.styles.element
    forbidden = {qn(f"w:{tag}"): tag for tag in ("vanish", "webHidden", "specVanish", "numPr")}
    by_id = {style.get(qn("w:styleId")): style for style in styles.findall(qn("w:style"))}
    active = ["Normal", "Header", "Footer", *(table.style.style_id for table in doc.tables)]
    active.extend(name for name, style in by_id.items() if style.get(qn("w:default")) in {"1", "true", "on"})
    defaults = styles.find(qn("w:docDefaults"))
    selected = [defaults] if defaults is not None else []
    seen = set()
    while active:
        name = active.pop()
        if name in seen or name not in by_id:
            continue
        seen.add(name)
        style = by_id[name]
        selected.append(style)
        parent = style.find(qn("w:basedOn"))
        if parent is not None:
            active.append(parent.get(qn("w:val")))
    for style in selected:
        for prop in style.iter():
            if prop.tag in forbidden:
                raise TuChoi(f"Kiểu Word có thuộc tính {forbidden[prop.tag]}. Hãy dựng lại Word")
        for row in style.iter(qn("w:trPr")):
            if row.find(qn("w:hidden")) is not None:
                raise TuChoi("Kiểu Word có w:hidden trong trPr. Hãy dựng lại Word")
            if any(height.get(qn("w:hRule")) == "exact" for height in row.findall(qn("w:trHeight"))):
                raise TuChoi("Kiểu Word có w:trHeight cố định trong trPr. Hãy dựng lại Word")


def check_framed_word(doc, buffer, body_expected, frame_expected):
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph

    body = doc.element.body
    body_tags = [qn("w:tbl"), *[qn("w:p")] * len(body_expected), qn("w:tbl"), qn("w:p"), qn("w:sectPr")]
    paragraphs = doc.paragraphs
    if ([child.tag for child in body] != body_tags or paragraphs[-1].text
            or any(not paragraph.text.strip() for paragraph in paragraphs[:-1])):
        raise TuChoi("Word sai cấu trúc thân bài hoặc đoạn rỗng cuối tệp")
    names = ("đầu", "cuối")
    tables = tuple(frame_table_paragraphs(table._tbl, expected, name)
                   for table, expected, name in zip(doc.tables, frame_expected, names))
    check_framed_styles(doc)
    check_word_stories(buffer, str(doc.part.partname).lstrip("/"))
    for table, expected_table, name in zip(tables, frame_expected, names):
        for number, (row, expected_row) in enumerate(zip(table, expected_table), 1):
            for column, (cell, expected_cell) in enumerate(zip(row, expected_row), 1):
                if tuple(Paragraph(p, doc._body).text for p in cell) != expected_cell:
                    raise TuChoi(f"Chữ hai bảng Word lệch nội dung khung ở bảng {name}, hàng {number}, ô {column}. "
                                 "Hãy dựng lại Word hoặc báo lỗi công cụ")
    return [p.text for p in paragraphs[:-1]]


def publish(source: Path, destination: Path, provenance: str | None, manifest: str,
            mode: str, original: str | None, render: Callable, parse: Callable, *,
            layout: str = "default", bao_sao_don: Callable[[str, bool], None] | None = None,
            frame: bytes | None = None) -> tuple[str, ...] | None:
    if mode not in {"full", "document-only", "author-original"}:
        raise ValueError("Chế độ giao không hợp lệ")
    if not provenance:
        raise ValueError("Thiếu hồ sơ nguồn gốc")
    folder = Path(manifest).resolve().parent
    if destination.resolve().parent == folder or folder.is_relative_to(destination.parent.resolve()):
        raise ValueError("Tách thư mục giao khỏi hồ sơ làm việc")
    sidecar = destination.with_suffix(".provenance.json")
    if destination.exists() or sidecar.exists():
        raise ValueError("Đích đã có bản giao, chọn tên phiên bản mới")
    manifest_path = Path(manifest)
    plan = decode_record(manifest_path, manifest_path.read_bytes())
    source_bytes = source.read_bytes()
    text = source_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    check_author_confirmation(plan, text)
    frame_hash = ed.digest(frame) if frame is not None else None
    if isinstance(plan, dict):
        if frame is not None and plan.get("writing_mode") == "author-only":
            raise TuChoi("Chế độ author-only không giao kèm khung")
        check_frame_hash(plan, "review-manifest", frame_hash)
    validate_schema("review-manifest", plan)
    document_type, frame_expected, title = None, None, None
    if frame is not None:
        if layout != "nd30":
            raise TuChoi("Khung thể thức chỉ dùng với --layout nd30")
        frame_api = load_frame_module()
        frame_data = frame_api.load_layout_data(frame, preview=False)
        document_type = frame_data.document_type
        frame_expected = (
            expected_frame_table(frame_data.header, heading=True, document_type=document_type),
            expected_frame_table(frame_data.footer, heading=False, document_type=document_type),
        )
        subject, = (line.text for row in frame_data.header for cell in row for line in cell if line.field == "subject")
        title = (subject.removeprefix("V/v ") if document_type == "cong-van" else subject)[:255]
    content = ed.content_hash(text)
    validate_request(plan, mode, original, text)
    check_reviews(folder, plan, content, frame_hash)
    record = check_origin(folder, plan, Path(provenance), document_type=document_type)
    from docx import Document
    from lxml.etree import XMLSyntaxError

    # Giữ cả ký hiệu, tiêu đề, địa chỉ liên kết và chú thích ở chế độ nguyên văn.
    giu_nguyen = plan["writing_mode"] == "author-only"
    layout_args = {} if layout == "default" else {"layout": layout}
    warnings = ()
    if giu_nguyen:
        blocks = [{"loai": "literal", "chu": line} for line in text.split("\n")]
    elif frame is not None:
        text = text.removeprefix("\ufeff")
        parsed, notices = khoi_bai_khung(text, parse, frame_api, frame_data)
        blocks = co_dinh_doan(parsed)
        warnings = (*(f"Lưu ý: {message}" for message in frame_data.warnings), *notices)
    else:
        blocks = co_dinh_doan(parse(text, **layout_args))
    expected = tuple(chu_than_bai(blocks, layout))
    kiem_nguon = layout == "nd30" and not giu_nguyen
    line_ranges = khoang_dong_word(blocks) if kiem_nguon else ()
    co_noi_dung = any(line.strip() for line in expected)
    if not kiem_nguon and not co_noi_dung:
        raise ValueError("Không có nội dung để giao")
    if frame is None:
        doc = render(blocks, **layout_args)
    else:
        doc = render(blocks, **layout_args, frame=frame_data, preview=False)
        after = (frame_data.document_type, frame_data.header, frame_data.footer, frame_data.warnings)
        if after != tuple(frame_api.load_layout_data(frame, preview=False)):
            raise TuChoi("Hàm dựng đã đổi dữ liệu khung")
    doc.core_properties.author = plan["author"].strip()
    if title is not None:
        doc.core_properties.title = title
    elif expected:
        doc.core_properties.title = expected[0][:255]
    buffer = io.BytesIO()
    doc.save(buffer)
    try:
        checked_doc = Document(buffer)
        if checked_doc.settings.odd_and_even_pages_header_footer:
            raise TuChoi("Word bật evenAndOddHeaders. Hãy tắt đầu trang chẵn riêng rồi dựng lại Word")
        if frame is None:
            check_word_stories(buffer)
            actual = [p.text for p in checked_doc.paragraphs]
        else:
            actual = check_framed_word(checked_doc, buffer, expected, frame_expected)
            if checked_doc.core_properties.title != title:
                raise TuChoi("Tiêu đề Word lệch subject đã duyệt")
    except (BadZipFile, XMLSyntaxError) as error:
        raise TuChoi("Không đọc lại được gói Word để kiểm nội dung") from error
    if kiem_nguon:
        formatting = dinh_dang_word(checked_doc)
        if frame is not None:
            formatting.pop()  # Đã kiểm đúng một đoạn rỗng sau bảng cuối.
        kiem_chu_word(text, actual, line_ranges, dinh_dang=formatting, **KIEM_CHU_WORD_ND30)
    if not co_noi_dung:
        raise ValueError("Không có nội dung để giao")
    if tuple(actual) != expected:
        raise ValueError("Word khác nội dung dự kiến")
    if layout == "nd30" and not all(
        part.different_first_page_header_footer and not part.header.is_linked_to_previous
        and any((field.text or "").split() == ["PAGE", r"\*", "Arabic"]
                for field in part.header._element.xpath(".//w:instrText"))
        for part in checked_doc.sections
    ):
        raise ValueError("Word không được dựng theo kiểu nd30")
    if plan["policy"] == "required":
        disclosure = plan.get("disclosure", "").strip()
        if not disclosure or not any(line.strip() == disclosure and block["loai"] in ("doan", "literal")
                                     for line, block in zip(actual, blocks)):
            raise ValueError("Thiếu nội dung công bố bắt buộc trong Word")
    data = buffer.getvalue()
    key = ed.digest(data)
    record.update(document={"file": destination.name, "sha256": key},
                  contributions=plan["contributions"], writing_mode=plan["writing_mode"],
                  source_sha256=plan["source_sha256"], reviews=plan["reviews"])
    if layout == "nd30":
        record["layout"] = {"name": layout}
        if frame_hash is not None:
            record["layout"]["data_sha256"] = frame_hash
    validate_schema("provenance", record)
    receipt = json.dumps(record, indent=2, ensure_ascii=False).encode("utf-8")
    archive = folder / "deliveries"
    if archive.resolve().parent != folder or archive.resolve() == destination.parent.resolve():
        raise ValueError("Đích lưu hồ sơ không hợp lệ")
    archive.mkdir(exist_ok=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    internal = archive / f"{key}.json"
    created: list[Path] = []
    try:
        for path, payload in [(internal, receipt), (destination, data)]:
            save_new(path, payload)
            created.append(path)
        if mode == "full":
            save_new(sidecar, receipt)
            created.append(sidecar)
    except OSError:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    if layout == "nd30" and bao_sao_don is not None:
        bao_sao_don(text, giu_nguyen)
    return warnings if frame is not None else None
