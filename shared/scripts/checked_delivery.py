"""Kiểm tra hồ sơ theo bản thảo và lưu biên nhận cho đúng tệp Word đã đọc lại."""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from typing import Any, Callable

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
        blocks = parse(text)
    expected = chu_than_bai(blocks, layout)
    if not expected or not any(line.strip() for line in expected):
        raise ValueError("Không có nội dung để giao")
    doc = render(blocks)
    doc.core_properties.author = plan["author"].strip()
    doc.core_properties.title = expected[0][:255]
    buffer = io.BytesIO()
    doc.save(buffer)
    actual = [p.text for p in Document(buffer).paragraphs]
    if actual != expected:
        raise ValueError("Word khác nội dung dự kiến")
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
