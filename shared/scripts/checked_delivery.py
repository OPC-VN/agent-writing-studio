"""Kiểm tra hồ sơ theo bản thảo và lưu biên nhận cho đúng tệp Word đã đọc lại."""
from __future__ import annotations

import importlib.util
import io
import json
import re
from bisect import bisect_left
from pathlib import Path
from typing import Any, Callable, Iterable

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
    record = json.loads(data)
    if not isinstance(record, dict):
        raise ValueError(f"Hồ sơ không hợp lệ {path.name}")
    return record


def check_reviews(folder: Path, plan: dict, text: str) -> None:
    content = ed.content_hash(text)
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


def check_origin(folder: Path, plan: dict, provenance: Path) -> dict:
    record = read_record(provenance, plan["provenance_sha256"])
    if "layout" in record:
        raise ValueError("Hồ sơ đầu vào đã có layout. Hãy dùng bản tự khai trước khi giao Word")
    meta = read_record(folder / "draft.meta.json", record["draft_meta_sha256"])
    validate_schema("provenance", record)
    validate_schema("draft", meta)
    if "document" in record:
        raise ValueError("Dùng bản tự khai trước xuất, hồ sơ này đã gắn với tệp khác")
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
    with path.open("xb") as stream:
        try:
            stream.write(data)
            stream.flush()
        except OSError:
            stream.close()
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
                marker = "-" if block["loai"] == "gach_dau_dong" else block.get("ky_hieu")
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


def _het_cum(chu, dau):
    cuoi = dau + 1
    while cuoi < len(chu) and chu[cuoi] == chu[dau]:
        cuoi += 1
    return cuoi


def _dau_nhan_goc(chu, dau, cuoi, *, mo):
    """Kiểm ngữ cảnh hai phía của một cụm sao hoặc gạch dưới."""
    trai = chu[dau - 1] if dau else ""
    phai = chu[cuoi:cuoi + 1]
    if chu[dau] == "_" and trai.isalnum() and phai.isalnum():
        return False
    if chu[dau] == "*" and trai.isdigit() and phai.isdigit():
        return False
    trong, ngoai = (phai, trai) if mo else (trai, phai)
    return bool(trong and not trong.isspace() and (trong.isalnum() or not ngoai.isalnum()))


def _lien_ket_goc(chu):
    """Đánh chỉ số đích cân bằng ngoặc trong từ, rồi kiểm tiêu đề trong nháy."""
    labels = list(re.finditer(r"(?<!!)\[[^\[\]]*\]\(", chu))
    if not labels:
        return {}
    end_of_target = [len(chu)] * (len(chu) + 1)
    closing_parens = []
    for i in range(len(chu) - 1, -1, -1):
        char = chu[i]
        if char.isspace():
            closing_parens.clear()
            end_of_target[i] = i
        elif char == ")":
            closing_parens.append(i)
            end_of_target[i] = i
        elif char == "(":
            end_of_target[i] = end_of_target[closing_parens.pop() + 1] if closing_parens else -1
        else:
            end_of_target[i] = end_of_target[i + 1]
    links = {}
    title_ends = {}
    for label in labels:
        start = label.end()
        end = end_of_target[start]
        if not start < end < len(chu):
            continue
        if chu[end] == ")":
            close = end
        else:
            if end not in title_ends:
                title = re.compile(r"""[ \t]+(?:"[^"]*"|'[^']*')\)""").match(chu, end)
                title_ends[end] = title.end() - 1 if title else None
            close = title_ends[end]
        if close is not None:
            links[label.start()] = (start - 2, end, close)
    return links


def _moc_inline_goc(chu):
    """Tách các vùng không được dùng làm dấu đóng nhấn."""
    links = _lien_ket_goc(chu)
    code_runs = {}
    for run in re.finditer(r"\x60+", chu):
        code_runs.setdefault(run.end() - run.start(), []).append(run.start())
    atoms = {}
    marks = {}
    i = 0
    while i < len(chu):
        mark = chu[i]
        if mark == "\\" and i + 1 < len(chu):
            atoms[i] = ("giu", i + 2, i, i + 2)
            i += 2
        elif mark == "\x60":
            end = _het_cum(chu, i)
            candidates = code_runs.get(end - i, ())
            later = bisect_left(candidates, end)
            if later < len(candidates):
                close = candidates[later]
                atoms[i] = ("ma", close + end - i, end, close)
                i = close + end - i
            else:
                i = end
        elif i in links:
            label_end, dest_end, close = links[i]
            atoms[i] = ("lien_ket", close + 1, label_end, dest_end)
            i = close + 1
        elif mark in "*_":
            end = _het_cum(chu, i)
            if end - i <= 3:
                marks[i] = end
            i = end
        else:
            i += 1
    return atoms, marks


def _cap_nhan_goc(chu, marks):
    """Từ phải sang trái, lưu dấu đóng kế tiếp cho từng độ dài 1–3.

    Một cụm mở bên trong có cặp thì nhảy qua cặp đó. Các vị trí đóng được
    tra bằng chỉ số đã tính, kể cả khi một cụm đóng ba dấu có hai phần.
    """
    pairs = {}
    size = len(chu)
    for mark in "*_":
        runs = {start: end for start, end in marks.items() if chu[start] == mark}
        if not runs:
            continue
        run_ends = {i: end for start, end in runs.items() for i in range(start, end)}
        next_close = [[-1] * (size + 1) for _ in range(3)]
        for i in range(size - 1, -1, -1):
            end = run_ends.get(i)
            if end is None:
                for row in next_close:
                    row[i] = row[i + 1]
                continue
            width = end - i
            close_here = _dau_nhan_goc(chu, i, end, mo=False)
            nested = next_close[width - 1][end] if _dau_nhan_goc(chu, i, end, mo=True) else -1
            jump = nested + width if nested >= 0 else end
            for length, row in enumerate(next_close, start=1):
                row[i] = i if close_here and length <= width else row[jump]
        for start, end in runs.items():
            if _dau_nhan_goc(chu, start, end, mo=True):
                close = next_close[end - start - 1][end]
                if close >= 0:
                    pairs[start] = (end, close, close + end - start)
    return pairs


def _chu_inline_goc(chu, lines, tien_to_dich_in, depth=0):
    """Chiếu ký tự nguồn theo danh sách bỏ cho phép, giữ số dòng từng ký tự."""
    if depth >= 16:
        return list(zip(chu, lines))
    atoms, marks = _moc_inline_goc(chu)
    pairs = _cap_nhan_goc(chu, marks) if marks else {}
    out = []
    i = 0
    while i < len(chu):
        if i in atoms:
            kind, end, first, last = atoms[i]
            if kind == "lien_ket":
                out.extend(_chu_inline_goc(chu[i + 1:first], lines[i + 1:first], tien_to_dich_in, depth + 1))
                dest_start = first + 2
                if chu[dest_start:last].startswith(tien_to_dich_in):
                    out.extend(zip(chu[dest_start - 1:last], lines[dest_start - 1:last]))
                    out.append((")", lines[end - 1]))
            else:
                out.extend(zip(chu[first:last], lines[first:last]))
            i = end
        elif i in pairs:
            first, last, i = pairs[i]
            out.extend(_chu_inline_goc(chu[first:last], lines[first:last], tien_to_dich_in, depth + 1))
        else:
            out.append((chu[i], lines[i]))
            i += 1
    return out


def _rao_goc(line):
    text = line.lstrip(" \t")
    if text.startswith(("~~~", "\x60\x60\x60")):
        end = _het_cum(text, 0)
        return text[:end], text[end:].strip()
    return "", ""


def _dau_dong_goc(line, dau_gach=None):
    """Cho phép bỏ dấu đầu tiêu đề/trích dẫn và chuẩn hóa gạch đầu dòng."""
    heading_end = len(line) - len(line.lstrip("#"))
    if 1 <= heading_end <= 6 and line[heading_end:heading_end + 1] and line[heading_end].isspace():
        return "heading", line[heading_end:], ""
    text = line.lstrip(" \t")
    while text.startswith(">") and (len(text) == 1 or text[1] in " \t>"):
        text = text[1:].lstrip(" \t")
    if text != line.lstrip(" \t"):
        return "trich_dan", text, ""
    if len(text) > 1 and text[0] in "-*+" and text[1].isspace():
        rest = text[1:].lstrip()
        if text[0] != "+" or not rest[:1].isdigit():
            dau = text[0] if dau_gach is None else dau_gach
            return "gach_dau_dong", f"{dau} {rest}", ""
    words = text.split(maxsplit=1)
    if words:
        marker = words[0].removeprefix("**").removesuffix("**")
        if ((marker.endswith((".", ")")) and marker[:-1].isdecimal())
                or (len(marker) == 2 and marker[0] in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzĐđ"
                    and marker[1] == ")")):
            return "khoan_diem", line, marker
    return "doan", line, ""


def _duong_ke_goc(value):
    return len(value) >= 3 and value[0] in "-_*" and len(set(value)) == 1


def khoang_dong_word(blocks: Iterable[dict]) -> list[tuple[int | None, int | None]]:
    """Chỉ lấy mốc dòng, không lấy chữ hoặc kiểu khối từ bộ đọc để đối chiếu."""
    return [(block.get("dong_dau"), block.get("dong_cuoi")) for block in blocks]


KIEM_CHU_WORD_ND30 = {
    "tim_than_bai": dau_than_bai_nd30,
    "dau_gach": "-",
    "in_ky_hieu_khoan": True,
    "tien_to_dich_in": ("http://", "https://", "mailto:"),
}


def kiem_chu_word(text: str, actual: list[str], line_ranges: list[tuple[int | None, int | None]], *,
                  tim_than_bai: Callable[[list[str]], int] | None = None,
                  dau_gach: str | None = None, in_ky_hieu_khoan: bool = True,
                  tien_to_dich_in: tuple[str, ...] = ()) -> None:
    """So bài gốc với chữ đọc lại từ Word. Khoảng dòng tính từ 1 và gồm hai đầu.

    dau_gach=None giữ dấu gốc, chuỗi rỗng dùng khi dấu do Word tự hiển thị.
    Chỉ in thêm địa chỉ liên kết có tiền tố được truyền vào.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    next_line = (tim_than_bai(lines) if tim_than_bai else 0) + 1

    def tu_choi(line):
        raise TuChoi(f"Word khác nội dung dự kiến theo bài gốc tại dòng {line}. "
                     "Hãy kiểm tra dấu Markdown hoặc viết rõ dòng đó trong nguồn")

    def kiem_khoang_trong(stop):
        for number in range(next_line, stop):
            value = lines[number - 1].strip()
            # Dòng trống và đường kẻ lặp ít nhất ba ký tự cùng loại được bỏ.
            if value and not _duong_ke_goc(value):
                tu_choi(number)

    for index, (first, last) in enumerate(line_ranges):
        if type(first) is not int or type(last) is not int or not next_line <= first <= last <= len(lines):
            tu_choi(next_line)
        kiem_khoang_trong(first)
        if index >= len(actual):
            tu_choi(first)
        paragraph = actual[index]
        marker = ""
        fence, info = _rao_goc(lines[first - 1])
        if fence:
            # Chỉ bỏ hàng rào đúng cặp và một tên ngôn ngữ trên hàng mở.
            if len(info.split()) > 1:
                tu_choi(first)
            code_end = len(lines)
            for number in range(first + 1, len(lines) + 1):
                close, trailing = _rao_goc(lines[number - 1])
                if close.startswith(fence) and not trailing:
                    code_end = number - 1
                    break
            if last != min(code_end + 1, len(lines)):
                tu_choi(first)
            source = [(char, number) for number in range(first + 1, code_end + 1) for char in lines[number - 1]]
        else:
            first_kind, first_text, marker = _dau_dong_goc(lines[first - 1], dau_gach)
            for number in range(first + 1, last + 1):
                line = lines[number - 1]
                value = line.strip()
                if (first_kind in ("heading", "trich_dan") or not value or _duong_ke_goc(value)
                        or _rao_goc(line)[0] or _dau_dong_goc(line)[0] != "doan"):
                    tu_choi(number)
            chunks = [first_text, *lines[first:last]]
            original = " ".join(chunks)
            positions = [number for number, chunk in enumerate(chunks, start=first) for _ in chunk + " "]
            source = _chu_inline_goc(original, positions, tien_to_dich_in)
        significant = [(char, number) for char, number in source if not char.isspace()]
        if marker and not in_ky_hieu_khoan and "".join(char for char, _ in significant[:len(marker)]) == marker:
            significant = significant[len(marker):]
        visible = [char for char in paragraph if not char.isspace()]
        for i, (char, number) in enumerate(significant):
            if i >= len(visible) or visible[i] != char:
                tu_choi(number)
        if len(visible) > len(significant):
            tu_choi(last)
        next_line = last + 1
    kiem_khoang_trong(len(lines) + 1)
    if len(actual) > len(line_ranges):
        tu_choi(min(next_line, len(lines)))


def publish(source: Path, destination: Path, provenance: str | None, manifest: str,
            mode: str, original: str | None, render: Callable, parse: Callable, *,
            layout: str = "default") -> None:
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
    plan = json.loads(Path(manifest).read_bytes())
    text = source.read_text(encoding="utf-8")
    check_author_confirmation(plan, text)
    validate_schema("review-manifest", plan)
    validate_request(plan, mode, original, text)
    check_reviews(folder, plan, text)
    record = check_origin(folder, plan, Path(provenance))
    from docx import Document

    # Giữ cả ký hiệu, tiêu đề, địa chỉ liên kết và chú thích ở chế độ nguyên văn.
    if plan["writing_mode"] == "author-only":
        blocks = [{"loai": "literal", "chu": line} for line in text.split("\n")]
    else:
        blocks = co_dinh_doan(parse(text, layout=layout))
    expected = chu_than_bai(blocks, layout)
    kiem_nguon = layout == "nd30" and plan["writing_mode"] != "author-only"
    co_noi_dung = any(line.strip() for line in expected)
    if not kiem_nguon and not co_noi_dung:
        raise ValueError("Không có nội dung để giao")
    doc = render(blocks, layout=layout)
    doc.core_properties.author = plan["author"].strip()
    if expected:
        doc.core_properties.title = expected[0][:255]
    buffer = io.BytesIO()
    doc.save(buffer)
    checked_doc = Document(buffer)
    actual = [p.text for p in checked_doc.paragraphs]
    if kiem_nguon:
        kiem_chu_word(text, actual, khoang_dong_word(blocks), **KIEM_CHU_WORD_ND30)
    if not co_noi_dung:
        raise ValueError("Không có nội dung để giao")
    if actual != expected:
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
