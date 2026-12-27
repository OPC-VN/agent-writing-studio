#!/usr/bin/env python3
"""Render a Vietnamese forensic review report from evidence JSON.

The renderer does not detect AI writing. It only presents evidence already
created by the agent-led reading workflow.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator
except ImportError as error:  # pragma: no cover - depends on optional script environment
    raise RuntimeError(
        "report.py cần jsonschema; cài requirements-dev.txt trước khi dùng renderer tùy chọn."
    ) from error


BANDS = [
    (60, "🔴 ƯU TIÊN KIỂM TRA"),
    (30, "🟡 NÊN XEM TRONG NGỮ CẢNH"),
    (0, "⚪ ÍT DẤU HIỆU"),
]
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
REQUIRED_VERDICT_FIELDS = {
    "review_priority",
    "review_priority_range",
    "ai_signal_coverage",
    "label",
    "confidence",
    "limitations",
}
REQUIRED_FINDING_FIELDS = {
    "id",
    "rule_id",
    "group",
    "tier",
    "stability",
    "location",
    "quoted_text",
    "severity",
    "evidence",
    "counterevidence",
    "suggested_fix",
    "verification_question",
    "genre_basis",
}
REQUIRED_LOCATION_FIELDS = {"section", "paragraph_index", "sentence_id", "quote_anchor"}
SCORED_LABELS = {"low_signal", "worth_reviewing", "priority_check"}
GENRES_DIR = Path(__file__).resolve().parents[3] / "shared/genres"


def band(score: float) -> str:
    for lower_bound, label in BANDS:
        if score >= lower_bound:
            return label
    return BANDS[-1][1]


def _escape_markdown(value: Any) -> str:
    text = str(value)
    text = text.replace("\\", "\\\\")
    for character in ("`", "*", "_", "[", "]", "(", ")", "<", ">", "#", "!", "|"):
        text = text.replace(character, "\\" + character)
    return text


def _inline(value: Any) -> str:
    return re.sub(r"\s+", " ", _escape_markdown(value)).strip()


def _blockquote(value: Any) -> str:
    lines = str(value).splitlines() or [""]
    return "\n".join("> " + _escape_markdown(line) for line in lines)


def _range_text(value_range: dict[str, Any] | None) -> str:
    if not value_range:
        return "chưa cung cấp khoảng"
    status = "đã hiệu chỉnh" if value_range.get("calibrated") else "chưa hiệu chỉnh"
    return (
        f"{_inline(value_range.get('low', '?'))}–{_inline(value_range.get('high', '?'))}, "
        f"{_inline(status)}"
    )


RESULT_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "assets" / "result.schema.json"
RESULT_SCHEMA = json.loads(RESULT_SCHEMA_PATH.read_text(encoding="utf-8"))
RESULT_VALIDATOR = Draft202012Validator(RESULT_SCHEMA)


def _calibration(evidence: dict[str, Any]) -> tuple[bool, bool]:
    """(Tiếng Việt, có hồ sơ thể loại). Chưa có hồ sơ hiệu chỉnh máy đọc cho ngôn ngữ khác."""
    document = evidence["document"]
    language = document["language"].strip().lower()
    if not re.fullmatch(r"[a-z]{2,3}([-_][a-z0-9]+)*", language):
        raise SystemExit("TỪ CHỐI RENDER: language phải là mã như vi, en, ja.")
    vietnamese = re.split(r"[-_]", language)[0] in ("vi", "vie")
    # So với tên file có sẵn, không ghép `genre` vào đường dẫn.
    slugs = {path.stem for path in GENRES_DIR.glob("*.md")} - {"_schema"}
    has_profile = document["genre"].strip().lower() in slugs
    return vietnamese, has_profile


def _check_calibration_profile(evidence: dict[str, Any]) -> None:
    label = evidence["verdict"].get("label")
    vietnamese, has_profile = _calibration(evidence)
    if label == "insufficient_calibration" and vietnamese and has_profile:
        raise SystemExit(
            "TỪ CHỐI RENDER: thể loại này đã có hồ sơ, phải chấm hoặc trả insufficient_evidence."
        )
    if label not in SCORED_LABELS:
        return
    if not vietnamese:
        raise SystemExit(
            "TỪ CHỐI RENDER: chưa có hồ sơ hiệu chỉnh dạng máy đọc được cho cặp ngôn ngữ và "
            "thể loại này; dùng insufficient_calibration."
        )
    if not has_profile:
        raise SystemExit(
            "TỪ CHỐI RENDER: chưa có hồ sơ hiệu chỉnh, hoặc `genre` chưa phải tên file trong "
            "`shared/genres/` (ví dụ `commentary`); dùng insufficient_calibration."
        )


NO_HUMAN_CHECK_YET = (
    "Chưa có người thật tra nguồn thì KHÔNG tự ghi `checked_by_human: true`: ghi `status` đúng kết quả đã tra "
    "(`not_found`, `ambiguous`, `service_unavailable`); chưa tra thì bỏ mục đó khỏi `citations[]` và ghi vào "
    "giới hạn. Hạ nhãn theo S (chưa có hồ sơ hiệu chỉnh thì `insufficient_calibration`). Chỉ ghi `true` khi "
    "người dùng nói rõ ai đã tra nguồn nào. `report.md` cũ, nếu có, là của lần trước, đừng giao."
)


def _human_checked_sources(evidence: dict[str, Any]) -> list[dict[str, Any]]:
    """Mục `citations[]` mang trạng thái bịa nguồn và được ghi là đã có người tra tay."""
    citations = evidence.get("citations")
    return [
        citation
        for citation in (citations if isinstance(citations, list) else [])
        if isinstance(citation, dict)
        and citation.get("status") == "verified_fabrication"
        and citation.get("checked_by_human") is True
    ]


def _check_fabrication_evidence(evidence: dict[str, Any]) -> None:
    """Nhãn bịa nguồn đã xác minh chỉ in được khi có nguồn đã người tra tay. Schema không buộc điều này."""
    if (evidence.get("verdict") or {}).get("label") != "verified_fabrication":
        return
    sources = _human_checked_sources(evidence)
    if not sources:
        raise SystemExit(
            "TỪ CHỐI RENDER: nhãn verified_fabrication cần ít nhất một mục `citations[]` có "
            "`status: verified_fabrication` và `checked_by_human: true`. " + NO_HUMAN_CHECK_YET
        )
    if any(not isinstance(item.get("raw"), str) or not item["raw"].strip() for item in sources):
        raise SystemExit(
            "TỪ CHỐI RENDER: mục nguồn đã người kiểm phải ghi `raw` là nguồn nào, không để rỗng. "
            + NO_HUMAN_CHECK_YET
        )


def _check_ranges(verdict: dict[str, Any]) -> None:
    for field, score in (
        ("review_priority_range", verdict["review_priority"]),
        ("ai_signal_coverage", verdict["ai_signal_coverage"]["percent"]),
    ):
        interval = verdict[field]
        for bound in ("low", "high"):
            if bound not in interval:
                raise SystemExit(f"TỪ CHỐI RENDER: {field} thiếu cận {bound}.")
        if interval["low"] > interval["high"]:
            raise SystemExit(f"TỪ CHỐI RENDER: {field} có cận dưới lớn hơn cận trên.")
        if not interval["low"] <= score <= interval["high"]:
            raise SystemExit(f"TỪ CHỐI RENDER: {field} có điểm nằm ngoài khoảng.")


def _shows_scores(evidence: dict[str, Any]) -> bool:
    label = evidence["verdict"]["label"]
    if label == "verified_fabrication":
        return all(_calibration(evidence))
    return label in SCORED_LABELS


def _validate_render_contract(evidence: dict[str, Any]) -> None:
    verdict = evidence.get("verdict")
    if not isinstance(verdict, dict):
        raise SystemExit("TỪ CHỐI RENDER: schema lỗi tại verdict: phải là object JSON.")
    if verdict.get("label") == "insufficient_evidence" and evidence.get("findings"):
        raise SystemExit("TỪ CHỐI RENDER: insufficient_evidence không được đi kèm findings.")
    _check_fabrication_evidence(evidence)
    schema_errors = sorted(
        RESULT_VALIDATOR.iter_errors(evidence),
        key=lambda error: [str(part) for part in error.absolute_path],
    )
    if schema_errors:
        error = schema_errors[0]
        path = ".".join(str(part) for part in error.absolute_path) or "$"
        refusal = f"TỪ CHỐI RENDER: schema lỗi tại {path}: {error.message}"
        # Lời khuôn «thiếu checked_by_human» đọc như bảo điền vào: phải kèm luật không tự điền.
        if path.startswith("citations") and "checked_by_human" in f"{path} {error.message}":
            refusal += f". {NO_HUMAN_CHECK_YET}"
        raise SystemExit(refusal)
    _check_calibration_profile(evidence)
    if _shows_scores(evidence):
        _check_ranges(verdict)
    missing_verdict = sorted(REQUIRED_VERDICT_FIELDS - verdict.keys())
    if missing_verdict:
        raise SystemExit(
            "TỪ CHỐI RENDER: thiếu verdict fields: " + ", ".join(missing_verdict)
        )
    if not verdict.get("limitations"):
        raise SystemExit(
            "TỪ CHỐI RENDER: verdict.limitations rỗng. "
            "Báo cáo không nêu giới hạn là báo cáo gây hiểu nhầm."
        )
    for index, finding in enumerate(evidence.get("findings") or [], start=1):
        missing = sorted(REQUIRED_FINDING_FIELDS - finding.keys())
        if missing:
            raise SystemExit(
                f"TỪ CHỐI RENDER: finding {index} thiếu fields: " + ", ".join(missing)
            )
        empty = [
            field
            for field in REQUIRED_FINDING_FIELDS - {"location"}
            if finding.get(field) in (None, "")
        ]
        if empty:
            raise SystemExit(
                f"TỪ CHỐI RENDER: finding {index} có field rỗng: " + ", ".join(sorted(empty))
            )
        location = finding.get("location") or {}
        missing_location = sorted(REQUIRED_LOCATION_FIELDS - location.keys())
        if missing_location:
            raise SystemExit(
                f"TỪ CHỐI RENDER: finding {index} thiếu location fields: "
                + ", ".join(missing_location)
            )


def _render_finding(
    lines: list[str], finding: dict[str, Any], with_severity: bool = True
) -> None:
    location = finding.get("location", {})
    section = location.get("section", "?")
    paragraph = location.get("paragraph_index", "?")
    lines.append(
        f"### {_inline(finding.get('id', '?'))} · §{_inline(section)} · đoạn {_inline(paragraph)} · "
        f"{_inline(finding.get('group', '?'))}"
        + (f" · `{_inline(finding.get('severity', '?'))}`" if with_severity else "")
        + "\n"
    )
    lines.append(_blockquote(finding.get("quoted_text", "")) + "\n")
    lines.append(f"- **Dấu hiệu:** {_inline(finding.get('evidence', ''))}")
    lines.append(f"- **Phản chứng:** {_inline(finding.get('counterevidence', ''))}")
    lines.append(f"- **Cách sửa:** {_inline(finding.get('suggested_fix', ''))}")
    lines.append(f"- **Câu hỏi xác minh:** {_inline(finding.get('verification_question', ''))}")
    lines.append(
        f"- **Cơ sở thể loại:** `{_inline(finding.get('genre_basis', '?'))}` · "
        f"rule `{_inline(finding.get('rule_id', '?'))}` · {_inline(finding.get('tier', '?'))}/"
        f"{_inline(finding.get('stability', '?'))}\n"
    )


def render(evidence: dict[str, Any]) -> str:
    _validate_render_contract(evidence)
    verdict = evidence["verdict"]
    limitations = verdict.get("limitations")

    document = evidence["document"]
    lines: list[str] = []
    add = lines.append
    score = verdict["review_priority"]
    label = verdict.get("label")
    unscored = label == "insufficient_calibration"
    no_score = not _shows_scores(evidence)
    # Chỉ hai nhãn này được khuyên trao đổi với tác giả.
    asks_author = label in {"priority_check", "verified_fabrication"}

    add("# Báo cáo rà soát dấu hiệu AI trong văn bản\n")
    add(
        "> **Đây không phải kết luận về tác giả và không phải xác suất AI.** "
        + (
            "Chưa có mốc so sánh cho loại bài này: nhận xét dưới đây chỉ là gợi ý đọc lại, "
            "có thể là nét bình thường của ngôn ngữ hoặc thể loại.\n"
            if unscored
            else "Các chỉ số chỉ giúp xếp thứ tự phần cần đọc lại, hỏi nguồn hoặc vấn đáp.\n"
            if asks_author
            else "Các chỉ số chỉ giúp xếp thứ tự phần cần đọc lại.\n"
        )
    )
    add(
        f"- **Tài liệu:** `{_inline(str(document.get('sha256', '?'))[:16])}…` · "
        f"thể loại `{_inline(document.get('genre', '?'))}` · "
        f"ngôn ngữ `{_inline(document.get('language', '?'))}`"
        + (" · ⚠️ OCR" if document.get("ocr") else "")
    )
    if unscored:
        add("- **S và C:** chưa tính, vì chưa có hồ sơ hiệu chỉnh cho ngôn ngữ và thể loại này")
    elif label == "verified_fabrication" and no_score:
        add("- **S và C:** không in, vì chưa có hồ sơ hiệu chỉnh cho ngôn ngữ và thể loại này")
    elif not no_score:
        add(f"- **S — điểm dấu hiệu:** **{_inline(score)}/100** — {_inline(band(score))}")
        add(f"- **Khoảng S:** {_range_text(verdict.get('review_priority_range'))}")

    coverage = verdict.get("ai_signal_coverage") or {}
    if coverage and not (unscored or no_score):
        calibrated = (verdict.get("review_priority_range") or {}).get("calibrated")
        add(
            f"- **C — độ phủ dấu hiệu:** **{_inline(coverage.get('percent', '?'))}%** "
            f"(khoảng {_inline(coverage['low'])}–"
            f"{_inline(coverage['high'])}%"
            + ("" if calibrated is True else ", chưa hiệu chỉnh")
            + ")"
        )
        add(
            f"- **Phép đếm C:** {_inline(coverage.get('flag_count', '?'))} FLAG + "
            f"0,4 × {_inline(coverage.get('note_count', '?'))} NOTE / "
            f"{_inline(coverage.get('eligible_sentence_count', '?'))} câu hợp lệ"
        )
    add(
        f"- **Nhãn:** `{_inline(verdict.get('label', '?'))}` · "
        f"**độ tin cậy:** `{_inline(verdict.get('confidence', '?'))}`\n"
    )
    if label == "verified_fabrication":
        add("Nguồn không tồn tại là lỗi dẫn chứng, không nói ai viết.\n")
        # «Được ghi là»: máy không biết ai đã điền ô người kiểm.
        add("## Nguồn được ghi là đã có người kiểm\n")
        for source in _human_checked_sources(evidence):
            add(f"- {_inline(source['raw'])}")
        add("")

    if verdict.get("label") == "insufficient_evidence":
        add("## Dừng đánh giá\n")
        add("Không đủ cơ sở để tạo nhận định. Xem lý do ở mục Giới hạn.\n")
        add("## Giới hạn của báo cáo\n")
        for limitation in limitations:
            add(f"- {_inline(limitation)}")
        return "\n".join(lines)

    group_scores = verdict.get("group_scores") or {}
    if group_scores and not no_score:
        add("## Điểm theo nhóm\n")
        add("| Nhóm | Điểm sau trần |")
        add("|---|---:|")
        for group, group_score in group_scores.items():
            add(f"| {_inline(group)} | {_inline(group_score)} |")
        add("")

    findings = sorted(
        evidence.get("findings") or [],
        key=lambda item: (
            0 if unscored else SEVERITY_ORDER.get(item.get("severity"), 9),
            item.get("location", {}).get("paragraph_index", 10**9),
        ),
    )
    add(f"## Findings cần xem lại ({len(findings)})\n")
    if not findings:
        add("_Không có finding đủ hợp đồng bằng chứng._\n")
    for finding in findings:
        _render_finding(lines, finding, with_severity=not unscored)

    if findings:
        add("## Dấu hiệu ngược lại cần giữ trong quyết định\n")
        for finding in findings:
            add(
                f"- `{_inline(finding.get('id', '?'))}`: "
                f"{_inline(finding.get('counterevidence', ''))}"
            )
        add("")

        questions = [item.get("verification_question") for item in findings]
        questions = [question for question in questions if question][:5]
        add(
            "## Câu hỏi trao đổi với tác giả\n"
            if asks_author
            else "## Câu hỏi để tự kiểm khi đọc lại (chưa gửi tác giả)\n"
        )
        for question in questions:
            add(f"- {_inline(question)}")
        add("")

    if evidence.get("unsourced_numbers"):
        add("## Con số chưa có nguồn\n")
        add(
            "Đề nghị tác giả trưng nguồn; đây là bước xác minh, không phải cáo buộc.\n"
            if asks_author
            else "Danh sách để đọc lại, không phải cáo buộc.\n"
        )
        for item in evidence["unsourced_numbers"][:25]:
            add(
                f"- `{_inline(item.get('value', ''))}` tại "
                f"`{_inline(item.get('sentence_id', ''))}`: {_inline(item.get('context', ''))}"
            )
        add("")

    add("## Giới hạn của báo cáo\n")
    for limitation in limitations:
        add(f"- {_inline(limitation)}")
    add("\n---\n")
    if unscored:
        add("*Không dùng báo cáo này để kết luận nguồn gốc, yêu cầu giải trình hay kỷ luật.*")
    elif asks_author:
        add(
            "*Không dùng báo cáo này làm căn cứ kỷ luật độc lập. Bước tiếp theo phù hợp là "
            "đọc lại trong ngữ cảnh, xin nguồn/bản nháp và trao đổi với tác giả.*"
        )
    else:
        add(
            "*Không dùng báo cáo này làm căn cứ kỷ luật độc lập. Bước tiếp theo: "
            "đọc lại trong ngữ cảnh, chưa thông báo tác giả."
            + (" Không lưu hồ sơ nghi vấn.*" if label == "low_signal" else "*")
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence")
    parser.add_argument("--out", default="-")
    args = parser.parse_args()
    path = Path(args.evidence)
    if path.is_dir():
        path = path / "evidence.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    markdown = render(evidence)
    if args.out == "-":
        sys.stdout.reconfigure(encoding="utf-8")
        print(markdown)
    else:
        Path(args.out).write_text(markdown, encoding="utf-8")
        print(f"-> {args.out}")


if __name__ == "__main__":
    main()
