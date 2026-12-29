"""`commands/` — bảy lệnh chạy lẻ từng bước có đúng hợp đồng không?

Lệnh là **cửa vào hẹp**: người dùng gõ `/agent-writing-studio:03-critique` là muốn chạy ĐÚNG một bước,
không phải khởi động lại cả chuỗi. Ba thứ hỏng thì hỏng im lặng, nên bị khoá ở đây:

1. **`description` phải là tiếng Anh** — đó là câu harness đọc để định tuyến (luật ngôn ngữ tài liệu:
   frontmatter tiếng Anh, thân tiếng Việt). Một dòng mô tả tiếng Việt vẫn "chạy" nhưng định tuyến kém.
2. **Mỗi lệnh phải nói rõ đầu vào của nó ở đâu và thiếu thì làm gì** — không thì agent sẽ tự phỏng
   vấn lại, tự bịa bối cảnh, tự chạy lại chuỗi; đúng thứ lệnh sinh ra để tránh.
3. **`list` không được chép cứng bảng** — bảng chép cứng + bảy file lệnh = hai nguồn sự thật,
   lệch nhau ngay lần sửa đầu.
"""

import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
COMMANDS = ROOT / "commands"

# Thứ tự chuỗi công việc. Từ v0.1.2 năm lệnh trong chuỗi mang SỐ TRỤC ở đầu tên, nên `ls commands/`
# đã tự sắp đúng thứ tự chạy; `deliver-docx` (bàn giao) và `list` (tra cứu) đứng ngoài trục.
CHUOI = ("01-context", "02-draft", "03-critique", "04-humanize", "05-audit", "deliver-docx")
MONG_DOI = set(CHUOI) | {"list"}

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
# Dấu tiếng Việt: đủ để bắt một `description` lỡ viết bằng tiếng Việt.
DAU_TIENG_VIET = re.compile(r"[ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậéèẻẽẹíìỉĩịóòỏõọúùủũụýỳỷỹỵ]")


def doc(ten):
    return (COMMANDS / f"{ten}.md").read_text(encoding="utf-8")


def frontmatter(text):
    khop = FRONTMATTER.match(text)
    assert khop, "file lệnh phải mở đầu bằng frontmatter YAML"
    return khop.group(1)


class BoLenhTests(unittest.TestCase):
    def test_dung_bay_lenh_khong_thua_khong_thieu(self):
        # Mọi `*.md` trong `commands/` là một lệnh (Claude Code biến từng file thành `/agent-writing-studio:<tên>`).
        tren_dia = {path.stem for path in COMMANDS.glob("*.md")}
        self.assertEqual(tren_dia, MONG_DOI)

    def test_bang_lenh_cho_nguoi_doc_nam_ngoai_commands(self):
        # README trong `commands/` thành lệnh rác `/agent-writing-studio:README` và làm `validate --strict` đỏ.
        self.assertFalse((COMMANDS / "README.md").exists(), "README trong commands/ bị nạp thành một lệnh")
        self.assertTrue((COMMANDS.parent / "docs" / "commands.md").is_file(), "thiếu docs/commands.md cho người dùng")


class FrontmatterTests(unittest.TestCase):
    def test_moi_lenh_co_description(self):
        for ten in sorted(MONG_DOI):
            with self.subTest(lenh=ten):
                self.assertRegex(frontmatter(doc(ten)), r"(?m)^description: \S")

    def test_description_viet_bang_tieng_anh(self):
        """Frontmatter là thứ harness đọc để định tuyến — giữ tiếng Anh, thân bài tiếng Việt."""
        for ten in sorted(MONG_DOI):
            with self.subTest(lenh=ten):
                dong = [
                    d for d in frontmatter(doc(ten)).splitlines() if d.startswith("description:")
                ][0]
                self.assertIsNone(
                    DAU_TIENG_VIET.search(dong), f"{ten}.md: `description` đang viết tiếng Việt"
                )

    def test_moi_lenh_co_argument_hint(self):
        for ten in sorted(MONG_DOI):
            with self.subTest(lenh=ten):
                self.assertRegex(frontmatter(doc(ten)), r"(?m)^argument-hint: \S")

    def test_than_bai_viet_tieng_viet(self):
        for ten in sorted(MONG_DOI):
            with self.subTest(lenh=ten):
                than = doc(ten)[FRONTMATTER.match(doc(ten)).end():]
                self.assertIsNotNone(DAU_TIENG_VIET.search(than), f"{ten}.md: thân bài không phải tiếng Việt")


class HopDongThanBaiTests(unittest.TestCase):
    def test_lenh_goi_lai_cung_tro_ve_mot_luat_xu_ly_phieu(self):
        link = "../shared/references/review-followup.md"
        for ten in ("01-context", "02-draft", "04-humanize"):
            with self.subTest(lenh=ten):
                self.assertIn(f"]({link})", doc(ten))
        self.assertTrue((COMMANDS / link).is_file())

    def test_lenh_cham_chi_mo_dung_ban_va_tra_nguyen_van_gioi_han(self):
        command = doc("03-critique")
        self.assertIn("Về bản thảo và chỉ mục câu, trước khi khóa điểm chỉ mở bản được chọn để chấm và chỉ mục của chính bản đó.", command)
        self.assertIn("Chép nguyên văn từng mục trong `limitations[]`", command)

    def test_lenh_viet_cap_nhat_dan_y_truoc_khi_viet(self):
        draft = doc("02-draft")
        self.assertIn("đổi trạng thái trong `outline.md` thành đã duyệt trước khi viết", draft)
        self.assertIn("references/01-three-layer-outline.md#3-cổng-duyệt", draft)

    def test_tom_tat_lenh_viet_nhap_neu_ten_day_du_cua_lenh_boi_canh(self):
        tom_tat = doc("02-draft").split("## Tóm tắt cho `/agent-writing-studio:list`", 1)[1]
        self.assertIn(f"`/agent-writing-studio:{CHUOI[0]}`", tom_tat)

    def test_moi_lenh_nhan_arguments(self):
        for ten in sorted(MONG_DOI):
            with self.subTest(lenh=ten):
                self.assertIn("$ARGUMENTS", doc(ten))

    def test_lenh_trong_chuoi_noi_ro_thu_muc_ca(self):
        for ten in CHUOI:
            with self.subTest(lenh=ten):
                text = doc(ten)
                self.assertIn("scripts/station_resolve.py\" slot work", text)
                self.assertIn("workspaces/", text, f"{ten}.md thiếu đường lui khi chưa đặt station")

    def test_tram_duoc_dinh_nghia_mot_cho(self):
        """`<trạm>` trong các lệnh là gốc station theo 5 bậc — `list.md` nói thứ tự và cách hỏi `doctor`."""
        text = doc("list")
        for needle in ("`<trạm>`", "WS_AGENT_WRITING_STUDIO", "WRITING_STUDIO_DATA", "scripts/station_resolve.py\" root",
                       "data-source"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_lenh_trong_chuoi_deu_co_o_tom_tat_cho_danh_sach(self):
        """`list` đọc đúng khối này; thiếu nó là bảng thủng một dòng."""
        for ten in CHUOI:
            with self.subTest(lenh=ten):
                text = doc(ten)
                self.assertIn("## Tóm tắt cho `/agent-writing-studio:list`", text)
                for nhan in ("**Trục:**", "**Làm gì:**", "**Cần đầu vào:**", "**Ra file:**"):
                    self.assertIn(nhan, text, f"{ten}.md thiếu dòng {nhan}")

    def test_lenh_can_buoc_truoc_deu_chi_ra_lenh_sinh_ra_dau_vao(self):
        """Thiếu artifact thì nói thiếu gì + lệnh nào tạo ra nó, KHÔNG tự chạy lại cả chuỗi."""
        for ten in ("02-draft", "03-critique", "04-humanize", "05-audit", "deliver-docx"):
            with self.subTest(lenh=ten):
                text = doc(ten)
                self.assertRegex(
                    text,
                    r"/agent-writing-studio:(01-context|02-draft|03-critique|04-humanize)",
                    f"{ten}.md không chỉ ra lệnh sinh ra đầu vào của nó",
                )

    def test_khong_lenh_nao_tu_chay_lai_ca_chuoi(self):
        for ten in CHUOI:
            with self.subTest(lenh=ten):
                self.assertIn("## Chỉ làm đúng bước này", doc(ten))


class DanhSachTests(unittest.TestCase):
    def test_danh_sach_doc_dong_khong_chep_cung_bang(self):
        text = doc("list")
        bang = [d for d in text.splitlines() if d.lstrip().startswith("|")]
        self.assertEqual(bang, [], "`list.md` đang chép cứng bảng thay vì đọc file lệnh anh em")

    def test_danh_sach_noi_ro_doc_tu_dau(self):
        text = doc("list")
        self.assertIn("`## Tóm tắt cho /agent-writing-studio:list`", text.replace("**", ""))
        self.assertIn("cùng thư mục", text)


class LenhGiaoDocxTests(unittest.TestCase):
    def test_dau_vao_tach_ban_giao_co_kiem_va_ban_xem_truoc(self):
        dau_vao = doc("deliver-docx").split("## Đầu vào", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(
            dau_vao,
            r"(?m)^- Có `--review`.*thiếu.*review-manifest\.json.*--provenance.*dừng.*không xuất",
        )
        self.assertRegex(
            dau_vao,
            r"(?m)^- Không có `--review`.*chỉ.*bản xem trước.*cảnh báo.*[Kk]hông coi.*bản giao",
        )

    def test_tro_dung_script_export_docx(self):
        text = doc("deliver-docx")
        self.assertIn("shared/scripts/export_docx.py", text)
        self.assertTrue((ROOT / "shared/scripts/export_docx.py").is_file())

    def test_noi_ro_ban_giao_nam_o_thu_muc_nguoi_dung(self):
        """Quyết định 31/08/2026: `.writing` là xưởng của agent, không phải chỗ người dùng vào lấy bài."""
        text = doc("deliver-docx")
        self.assertIn("--provenance", text)
        self.assertIn("xưởng cục bộ của agent", text)

    def test_giao_noi_ro_out_delivery_va_hai_cho(self):
        """0.5.0: `--out` là thư mục dự án → dòng `DELIVERY` trong `PROJECT.md`; ngoài hai chỗ bị từ chối."""
        for ten in ("deliver-docx", "04-humanize"):
            with self.subTest(lenh=ten):
                text = doc(ten)
                for needle in ("--out", "DELIVERY", "PROJECT.md", "ô `exports`"):
                    self.assertIn(needle, text)
        self.assertIn("hai chỗ", doc("deliver-docx"))


class TrungTenSkillTests(unittest.TestCase):
    def test_lenh_trung_ten_skill_thi_mo_ta_bat_dau_bang_use_when(self):
        # Danh mục của Claude hiện mô tả lệnh, không hiện mô tả skill trùng tên.
        trung = sorted(ten for ten in MONG_DOI if (ROOT / "skills" / ten / "SKILL.md").is_file())
        self.assertIn("03-critique", trung)
        for ten in trung:
            with self.subTest(lenh=ten):
                mo_ta = yaml.safe_load(frontmatter(doc(ten)))["description"]
                self.assertTrue(mo_ta.startswith("Use when "), mo_ta)


if __name__ == "__main__":
    unittest.main()
