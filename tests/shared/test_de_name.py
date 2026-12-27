"""Hàng rào de-name — phần public của repo không được mang tên riêng repo nguồn.

Luật một câu: repo này chưng cất PHƯƠNG PHÁP rồi tự viết lại bằng tiếng Việt; sổ nguồn
(lấy gì, không lấy gì, SHA đã pin) sống ở xưởng, KHÔNG nằm trong repo. Test này là hàng
rào chống tên bò ngược vào qua một lần "cải tiến" sau này — thay cho bộ test provenance
cũ vốn đọc `upstream.json` và `vendor-notes/` đã dời đi.

Ngoại lệ DUY NHẤT: `skills/04-humanizer/assets/idioms.json` là nguồn duy nhất ta MANG
DỮ LIỆU. License MIT bắt buộc giữ copyright notice + permission notice khi phân phối, nên
tên nguồn ở file đó là NGHĨA VỤ PHÁP LÝ, không phải lựa chọn — và test dưới đây bắt nó
phải còn.
"""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

# Cây public: thứ được clone/cài. `docs/plans` và `docs/results` là nhật ký làm việc nội bộ —
# từ v0.1.2 chúng bị `.gitignore` chặn khỏi repo, nhưng vẫn nằm trên đĩa máy tác giả (và chính
# chúng ghi lại quá trình de-name, nên có tên nguồn). Loại ra để test đo đúng cây public.
# `commands/` vào hàng rào từ v0.1.1: nó cũng được clone/cài, nên cũng phải sạch tên nguồn.
PUBLIC_DIRS = ("skills", "shared", "docs", "commands", ".github",
               ".claude-plugin", ".codex-plugin")
PUBLIC_FILES = ("README.md", "README.vi.md", "GUIDE.md", "GUIDE.vi.md", "NOTICE", "provenance.json",
                "AGENTS.md", ".claude/CLAUDE.md",
                "studio.py", "CHANGELOG.md", "CITATION.cff")
EXCLUDED_PREFIXES = ("docs/plans/", "docs/results/")
SCANNED_SUFFIXES = {".md", ".json", ".py", ".txt", ".yaml", ".yml"}

# Ngoại lệ pháp lý: file mang DỮ LIỆU cấp phép MIT, notice bắt buộc phải ở lại.
MIT_DATA_FILE = "skills/04-humanizer/assets/idioms.json"

# Needle được ĐẢO CHUỖI (s[::-1]) rồi giải lúc chạy — để chính file test này không bày
# tên nguồn ra cây public. Muốn đọc: python -c "print('<needle>'[::-1])".
_d = lambda s: s[::-1]

# Slug repo nguồn đầy đủ — dạng `owner/repo` (đã đảo).
BANNED_SLUGS = tuple(
    _d(s)
    for s in (
        "rezinamuh/redalb",
        "polsitna/ikaZlaS",
        "cirbaf/relsseimleinad",
        "mrots/lavo-drofnats",
        "krowemarf-gnitirw-levon/mtgl-YAL",
        "retfard-peed/nietsdlogdnomis",
        "anitap/ahwsved",
        "mirtpols/idahnashedeyes",
        "levonotua/hcraeseRsuoN",
        "slliks/sciporhtna",
        "ycallaf-lacigol/PLNlasuac",
        "iv-llepsnuh/5ce1",
    )
)

# Tên trần đủ đặc thù (đã đảo). KHÔNG cấm "humanizer" trần (tên trục 4 hợp lệ),
# không cấm "storm"/"fabric" trần (`verified_fabrication` là thuật ngữ của repo).
BANNED_BARE = tuple(
    _d(s)
    for s in (
        "polsitna",
        "mirtpols",
        "anitap",
        "retfard-peed",
        "levonotua",
        "PLNlasuac",
        "redalb",
        "DIVIV",
        "LMeR",
        "krowemarf-gnitirw-levon",
        "ycallaf-lacigol",
        "iv-llepsnuh",
        "gnirohtuaoc-cod",
    )
)

# Tên riêng của CHỦ REPO và thương hiệu của người đó. Khác nhóm trên ở chỗ: nhóm trên chặn tên
# repo NGUỒN bò vào, nhóm này chặn tên NGƯỜI bò vào. Cây public phải dùng được cho bất kỳ ai,
# nên slug ví dụ là `writer-a`, không phải tên thật. Tác quyền ở LICENSE/CITATION và mục liên hệ
# của README là hợp lệ và không nằm trong danh sách này.
BANNED_PERSONAL = tuple(
    _d(s)
    for s in (
        "neyugn-cud",
        "iboT",
        "ssalCAPMOC",
        "IAgnuCcoH",
        # Đường kho tri thức của chủ repo (thêm 14/09/2026): repo chỉ được nói "kho tri thức cá nhân".
        "anosrep_10",
        "fles_00",
        "ia-neyugncud",
        "atad_eciov",
    )
)

# Con trỏ sang sổ nguồn đã dời khỏi repo.
BANNED_POINTERS = ("vendor-notes/", "upstream.json", "06-distill-repo")

BANNED = tuple(BANNED_SLUGS) + tuple(BANNED_BARE) + tuple(BANNED_PERSONAL) + tuple(BANNED_POINTERS)

# Sổ nguồn phải KHÔNG còn trong repo (đã dời ra khỏi repo 31/08/2026).
MOVED_OUT = (
    "upstream.json",
    "vendor-notes",
    "skills/05-forensics/references/06-distill-repo.md",
    "skills/04-humanizer/scripts/build_thanh_ngu.py",
)

CATALOG_CODE = re.compile(r"^studio:catalog#\d+$")


def public_files():
    seen = []
    for name in PUBLIC_FILES:
        path = ROOT / name
        if path.is_file():
            seen.append(path)
    for folder in PUBLIC_DIRS:
        for path in sorted((ROOT / folder).rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SCANNED_SUFFIXES:
                continue
            relative = path.relative_to(ROOT).as_posix()
            if relative.startswith(EXCLUDED_PREFIXES):
                continue
            seen.append(path)
    return seen


# Mỗi tài liệu phương pháp giữ đúng một dòng ghi nguồn, ngay dưới tiêu đề. Việc rút gọn nào chạm tài
# liệu nào thì thêm vào đây.
SOURCE_LINE = "Nguồn phương pháp: bộ luật của studio; sổ xưởng (ngoài repo)."
# Giá trị là câu riêng đứng ngay trước dòng nguồn, nếu tài liệu có.
METHOD_FILES = {
    "skills/01-context-architect/references/01-brief-interview.md": (),
    "skills/01-context-architect/references/02-reader-testing.md": (),
    "skills/01-context-architect/references/04-voice-calibration.md": (),
    "skills/02-cowriter/references/01-three-layer-outline.md": (),
    "skills/02-cowriter/references/02-revise-evaluate-keep-loop.md": (
        "Sơ đồ ba bước là kiến thức chung của ngành, viết lại bằng lời của repo.",
    ),
    "skills/03-critique/references/01-lenses.md": (),
    "skills/03-critique/references/02-fallacies-13-vi.md": (
        "Chỉ tên 13 loại là thuật ngữ chung của logic học; định nghĩa, ví dụ và phản chứng tự biên bằng tiếng Việt.",
    ),
    "skills/03-critique/references/03-blind-referee.md": (),
    "skills/04-humanizer/references/01-two-pass-process.md": (),
    "skills/04-humanizer/references/03-anti-overcorrection.md": (),
}

# Skill đã rút gọn thì không còn lời kể lịch sử của xưởng.
NARRATIVE_FREE_DIRS = ("skills/01-context-architect", "skills/02-cowriter", "skills/03-critique",
                       "skills/04-humanizer", "skills/05-forensics")
HISTORY_NARRATIVE = re.compile(
    r"Phase \d|lượt vá|cổng cũ|\b[Cc]a 20\d\d-|plan\.md|lượt tìm trên|\(rà \d\d/\d\d/\d{4}\)"
    r"|ca-mau-|đợt xây|ca thật ngày|nhật ký cổng|phiên soạn", re.IGNORECASE
)
# Sổ số đo giữ mã ca vì đó là khoá của datum; mọi dạng lời kể khác vẫn bị bắt trong sổ.
CASE_ID_LEDGER = "skills/05-forensics/05d-calibration/references/01-corpus-log.md"


class TrimmedSkillTests(unittest.TestCase):
    def test_every_method_file_keeps_its_source_line(self):
        for relative, before in METHOD_FILES.items():
            with self.subTest(path=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("bộ luật của studio", text)
                self.assertIn("sổ xưởng", text)
                expected = ["", *before, SOURCE_LINE]
                self.assertEqual(text.splitlines()[1:1 + len(expected)], expected)
                self.assertEqual(text.count("bộ luật của studio"), 1, "chỉ một dòng nguồn mỗi file")
                self.assertEqual(text.count("sổ xưởng"), 1, "chỉ một dòng nguồn mỗi file")

    def test_rules_inside_the_trimmed_passages_survive(self):
        """Đoạn vừa rút gọn còn chở luật: ghim nguyên câu, không ghim cụm rời."""
        kept = {
            "01-brief-interview.md": (
                "Câu hỏi **không do skill nghĩ ra**. Skill đọc `intent_questions[]` ở `§1` của hồ sơ thể loại "
                "và hỏi đúng từng câu ở đó."
            ),
            "02-reader-testing.md": "cho họ đọc dàn ý, thu về **đúng ba câu hỏi họ sẽ hỏi**.",
            "03-knowledge-bridge.md": (
                "Schema không chặn ba đường dưới đây, nên tự giữ:",
                "**Trích dẫn này có tên người, số tiền, số điện thoại, địa chỉ, mã số nào không?** Có thì cắt.",
            ),
        }
        kept = {f"skills/01-context-architect/references/{name}": value for name, value in kept.items()}
        cowriter = "skills/02-cowriter/references/"
        kept.update({
            cowriter + "02-revise-evaluate-keep-loop.md": (
                "**Đây là luật đang chạy**: `shared/genres/novel.md` khai `three_chapter_selfcheck` trong "
                "`lenses[]` ở `§3`, nên với truyện dài trục 2 phải chạy mục này."
            ),
            cowriter + "03-provenance-self-declaration.md": (
                "Bản tự khai là dữ liệu gốc duy nhất để đo trục 5, và cho người dùng biết mình đang nộp cái gì."
            ),
            cowriter + "04-anti-llm-patterns.md": (
                "và chưa mục nào được xác nhận — dùng để **nhận ra khuôn khi mình sắp viết nó**, không dùng để "
                "buộc tội văn bản của ai.",
                "không được tự suy ra danh sách khuôn cho bốn thể loại này.",
            ),
        })
        critique = "skills/03-critique/references/"
        kept.update({
            critique + "01-lenses.md": "Dành riêng cho truyện dài kỳ.",
            critique + "03-blind-referee.md": (
                "Luật gốc: **người chấm không được nhận câu hỏi mớm, và không được biết phần nào do máy viết, "
                "trước khi chấm xong.** Đây là luật quan trọng nhất của trục 3; hồ sơ thể loại bật nó bằng "
                "`blind_referee: true` ở §3."
            ),
            critique + "04-rubric-samples.md": (
                "Bốn mức band dưới đây lấy từ bản đăng lại, chưa đối chiếu với trang chính chủ; có barem của "
                "nhiệm vụ thì dùng barem đó.",
                "- **IELTS:** đọc từ bản đăng lại, chưa đối chiếu trên tên miền chính chủ.",
                "- **Nghị luận xã hội THPT:** chưa có số điểm từng tiêu chí; đọc đáp án chính thức của năm đang "
                "dùng trước khi ghi số.",
                "- **Luận văn:** các con số của Thông tư 23/2021/TT-BGDĐT đọc qua bản tổng hợp, chưa đọc nguyên "
                "văn điều khoản.",
                "Chưa đối chiếu nguồn gốc thì không xoá các dòng này và không tự ghi số điểm.",
                "với luận văn, khoá luận và đồ án, **hỏi phiếu chấm trước**.",
            ),
        })
        humanizer = "skills/04-humanizer/references/"
        kept.update({
            humanizer + "01-two-pass-process.md": (
                "Điều kiện nguồn gốc, thứ tự nạp và luật không xem điểm trục 5: theo `SKILL.md`.",
                "Ghi vào `source_declared.how` của `polish.diff.json` là `draft_meta` hay `user_declared` (người dùng "
                "nói bài tự viết, nhờ mô hình viết rồi sửa, hay của học viên và họ được phép biên tập). Không có khai "
                "báo thì dừng và hỏi.",
            ),
            humanizer + "02-protected-zones.md": (
                "**Vì sao:** ở ranh này \"tốt cho người đọc\" và \"ít bị máy chấm để ý\" trùng nhau, "
                "`polish.diff.json` không tách được. Vòng viết lại có outline, `context.json` và người duyệt; "
                "biên tập câu chữ thì không."
            ),
            humanizer + "03-anti-overcorrection.md": (
                "Không sửa câu nào vì các mẫu này.",
                "Không dịch danh sách tiếng Anh sang để điền. **Không ai được điền vào ô đó bằng trực giác.**",
                "(c) Không rơi vào (a) lẫn (b) → **giữ** và ghi vào `warnings[]` cho tác giả tự quyết.",
                "rơi vào (a) — giữ.",
            ),
            humanizer + "04-error-fix-map.md": (
                "| Câu đệm / rỗng | `T03`, `T23`, `T24` | Ở thể loại mà `genre_baseline` của `T23` kê tên, chỉ sửa khi "
                "cụm đệm thay cho một phép đối lập thật |",
                "| Danh từ hoá dày | `T13` | Trùng counter `NOMINAL`. Có `genre_baseline`; đọc mục 5 của "
                "`03-anti-overcorrection.md` trước khi coi là lỗi |",
            ),
            humanizer + "05-spelling.md": (
                "Từ điển hunspell tiếng Việt đã kiểm mang điều khoản **GPLv2**, đưa vào sẽ kéo nghĩa vụ cấp phép "
                "sang cả repo. Vì vậy không vendor một dòng nào, không rút danh sách từ, không sinh file dẫn xuất "
                "từ nó.",
                "Muốn kiểm chính tả thì người dùng tự cài trên máy mình",
                "Trục 4 **không tự cài gì**, không tải từ điển về, và không nhắc lại đề nghị này nếu người dùng đã "
                "từ chối một lần.",
            ),
        })
        for name, sentences in kept.items():
            path = ROOT / name
            flat = " ".join(path.read_text(encoding="utf-8").split())
            for sentence in (sentences,) if isinstance(sentences, str) else sentences:
                with self.subTest(path=name, sentence=sentence[:40]):
                    self.assertIn(sentence, flat)

    def test_trimmed_skills_tell_no_history(self):
        for folder in NARRATIVE_FREE_DIRS:
            paths = sorted((ROOT / folder).rglob("*.md"))
            self.assertTrue(paths, f"{folder} quét rỗng")
            for path in paths:
                with self.subTest(path=path.relative_to(ROOT).as_posix()):
                    found = HISTORY_NARRATIVE.findall(path.read_text(encoding="utf-8"))
                    if path.relative_to(ROOT).as_posix() == CASE_ID_LEDGER:
                        found = [hit for hit in found if hit.lower() != "ca-mau-"]
                    self.assertEqual(found, [])


class DeNameFenceTests(unittest.TestCase):
    def test_the_fence_actually_scans_something(self):
        """Hàng rào quét rỗng thì luôn xanh — và xanh vì lý do sai."""
        files = public_files()
        self.assertGreater(len(files), 50, "Cây public quét được quá ít file, hàng rào vô nghĩa")
        names = {p.relative_to(ROOT).as_posix() for p in files}
        self.assertIn("README.md", names)
        self.assertIn(MIT_DATA_FILE, names)
        self.assertIn("shared/rules/vi-ai-tells.json", names)

    def test_no_source_repo_name_in_the_public_tree(self):
        hits = []
        for path in public_files():
            relative = path.relative_to(ROOT).as_posix()
            content = path.read_text(encoding="utf-8")
            lowered = content.lower()
            for needle in BANNED:
                if needle.lower() not in lowered:
                    continue
                # Ngoại lệ MIT: notice bắt buộc của kho thành ngữ.
                if relative == MIT_DATA_FILE and needle in (_d("DIVIV"), _d("LMeR")):
                    continue
                line = next(
                    (
                        f"{n}: {text.strip()[:90]}"
                        for n, text in enumerate(content.splitlines(), 1)
                        if needle.lower() in text.lower()
                    ),
                    "?",
                )
                hits.append(f"{relative} :: {needle!r} @ {line}")
        self.assertEqual(hits, [], "Tên repo nguồn còn trong cây public:\n" + "\n".join(hits))

    def test_source_ledger_left_the_repo(self):
        for relative in MOVED_OUT:
            with self.subTest(path=relative):
                self.assertFalse(
                    (ROOT / relative).exists(),
                    f"{relative} phải dời về sổ xưởng, không ở trong repo public",
                )

    def test_mit_data_file_keeps_its_notice(self):
        """Không giữ notice là VI PHẠM LICENSE, không phải một lựa chọn sạch hơn."""
        data = json.loads((ROOT / MIT_DATA_FILE).read_text(encoding="utf-8"))
        self.assertIn("attribution", data, "idioms.json thiếu khối attribution")
        attribution = data["attribution"]
        for key in ("source_repo", "license", "copyright_notice", "license_notice"):
            self.assertIn(key, attribution, f"attribution thiếu {key} — MIT bắt buộc giữ")
            self.assertTrue(str(attribution[key]).strip(), f"attribution: {key} rỗng")
        self.assertEqual(attribution["license"], "MIT")
        self.assertIn("Copyright", attribution["copyright_notice"])
        self.assertIn("Permission is hereby granted", attribution["license_notice"])

    def test_tells_registry_uses_internal_catalog_codes(self):
        data = json.loads((ROOT / "shared/rules/vi-ai-tells.json").read_text(encoding="utf-8"))
        seen_catalog = 0
        allowed_prefixes = ("studio:catalog#", "counters.py:", "docs/results/")
        for entry in data["entries"]:
            for source in entry.get("source", []):
                with self.subTest(tell=entry["id"], source=source):
                    self.assertTrue(
                        source.startswith(allowed_prefixes),
                        f"source {source!r} không thuộc dạng nội bộ nào được phép",
                    )
                    if CATALOG_CODE.match(source):
                        seen_catalog += 1
        for excluded in data["excluded_patterns"]:
            source = excluded["source"]
            with self.subTest(excluded=excluded["name"]):
                self.assertTrue(
                    CATALOG_CODE.match(source),
                    f"excluded_patterns source phải là mã nội bộ, thấy {source!r}",
                )
                seen_catalog += 1
        self.assertGreaterEqual(seen_catalog, 35, "Mã nội bộ studio:catalog# bị mất khi de-name")

    def test_tells_provenance_names_no_repo(self):
        data = json.loads((ROOT / "shared/rules/vi-ai-tells.json").read_text(encoding="utf-8"))
        provenance = data["provenance"]
        self.assertTrue(provenance.strip())
        lowered = provenance.lower()
        for needle in BANNED:
            self.assertNotIn(needle.lower(), lowered, f"provenance còn nhắc {needle!r}")
        self.assertIn("sổ xưởng", lowered)


if __name__ == "__main__":
    unittest.main()
