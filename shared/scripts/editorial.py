"""Kiểm tra bằng chứng đã khai. Gợi ý về câu chữ luôn cần người đọc đối chiếu."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

REFERENCES = re.compile(
    r"(?im)^[ \t]*(?:#{1,6}\s*)?(?:\*\*)?(?:tài liệu tham khảo|references|bibliography)"
    r"(?:\*\*)?[ \t]*:?[ \t]*$"
)
LIST = re.compile(r"^\s*(?:[-•*+]|\d+[.)]|[a-z][.)])\s+")
EVIDENCE = re.compile(r"nghiên cứu|khảo sát|thí nghiệm|theo |cộng sự|\(\d{4}\)", re.I)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def content_hash(text: str) -> str:
    return digest(text.replace("\r\n", "\n").replace("\r", "\n").encode())


def body(text: str) -> str:
    """Chỉ dùng cho phân tích nhịp văn. Không cắt bản dùng để đối chiếu."""
    return REFERENCES.split(text, maxsplit=1)[0]


def list_lengths(text: str) -> list[int]:
    lengths = []
    length = 0
    for line in body(text).splitlines() + [""]:
        if LIST.match(line):
            length += 1
        elif length:
            lengths.append(length)
            length = 0
    return lengths


def scan(text: str, address: str = "") -> dict:
    """Tìm đoạn cần đọc lại. Không áp hạn mức cho ngôi xưng hay câu hỏi."""
    address = address.strip()
    paragraphs = re.split(r"\n\s*\n", body(text).strip())
    voice, sequences, roles = [], [], []
    for i, paragraph in enumerate(paragraphs, 1):
        if paragraph.startswith(("#", ">", "~~~", chr(96) * 3)) or LIST.match(paragraph):
            roles.clear()
            continue
        if address and len(re.findall(r"(?<!\w)" + re.escape(address) + r"(?!\w)", paragraph)) > 1:
            voice.append(i)
        roles.append("ask" if "?" in paragraph else "source" if EVIDENCE.search(paragraph) else "other")
        if roles[-3:] == ["ask", "source", "ask"]:
            sequences.append({"paragraphs": [i - 2, i - 1, i],
                              "reason": "Câu hỏi sau dẫn chứng có làm đổi quyết định của người đọc?"})
    return {"address": address, "voice": voice, "sequences": sequences, "lists": list_lengths(text)}


def meaning_route(before: str, after: str, change: str = "unchanged") -> str | None:
    """Chặn sửa đổi nghĩa đã khai và một số chuyển mức chắc chắn đáng rà."""
    tentative = r"\b(mong|hy vọng|kỳ vọng|ước tính|dự kiến|có thể|giả sử|liên hệ với)\b"
    certain = r"\b(biết|chắc chắn|khẳng định|đã hiểu|thực tế|chứng minh|dẫn đến|dẫn tới)\b"
    if change != "unchanged" or (
        re.search(tentative, before, re.I) and not re.search(tentative, after, re.I)
        and re.search(certain, after, re.I)
    ):
        return "02-cowriter:round2"
    return None


def claim_issues(claims: list[dict]) -> dict[str, list[int]]:
    """Mỗi dẫn chứng kế thừa phải trỏ tới nguồn đã định vị, không suy từ số đứng cạnh."""
    missing: dict[str, list[int]] = {}
    for index, claim in enumerate(claims):
        kind = claim.get("kind")
        located = bool((claim.get("locator") or "").strip())
        if kind == "result":
            ref = claim.get("source_index")
            if type(ref) is int and 0 <= ref < index:
                source = claims[ref]
                located |= source.get("kind") == "source" and bool((source.get("locator") or "").strip())
        elif kind == "experience":
            located &= claim.get("basis") in ("author-confirmed", "observed")
        elif kind in ("example", "identifier", "proposal", "interpretation", "counterexample"):
            continue
        elif kind != "source":
            raise ValueError("Loại dẫn chứng chưa xác định")
        if not located:
            missing.setdefault(kind, []).append(index)
    return missing


def unmeasured(arms: list[dict], factors: list[str]) -> list[str]:
    return [f for f in factors if not arms or any(a.get(f) is None for a in arms)
            or all(a[f] == arms[0][f] for a in arms)]


def decision(results: dict) -> str:
    if results.get("incident") == "critical":
        return "stop"
    if results.get("incident") == "clear" and all(
        results.get(key) is True for key in ("independent", "cost", "updates", "evidence")
    ):
        return "advance"
    return "hold"


def review_issues(review: dict) -> list[str]:
    issues = []
    missing = claim_issues(review.get("claims", []))
    if missing:
        issues.append(f"Chưa đủ căn cứ theo chỉ số trong claims {missing}")
    pilot = review.get("pilot")
    if pilot is not None:
        if not pilot.get("factors") or not pilot.get("arms"):
            raise ValueError("Thiếu mục tiêu hoặc nhóm so sánh")
        gaps = unmeasured(pilot["arms"], pilot["factors"])
        if gaps:
            issues.append(f"Cần phép so sánh riêng hoặc thu hẹp kết luận về {gaps}")
        action = decision(pilot.get("results", {}))
        if pilot.get("recommendation") != action:
            issues.append(f"Kiểm tra lại kiến nghị thí điểm, quy tắc cho kết quả {action}")
    for edit in review.get("edits", []):
        route = meaning_route(edit["before"], edit["after"], edit["meaning"])
        if route:
            issues.append(f"{route} — {edit['before']} → {edit['after']}")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description="Rà nội dung sau khi đã khóa bản đọc độc lập")
    parser.add_argument("source", type=Path)
    parser.add_argument("--address", default="")
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    text = args.source.read_text(encoding="utf-8")
    report = {"source_sha256": content_hash(text), **scan(text, args.address)}
    if args.review:
        report["issues"] = review_issues(json.loads(args.review.read_bytes()))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
