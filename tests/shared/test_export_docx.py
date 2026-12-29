"""`shared/scripts/export_docx.py` — bản giao ra Word có đúng quy cách không?

Hai tầng, tách rời có chủ đích:

1. **Parser** — thuần Python, chạy được cả trên máy chưa cài `python-docx`. Đây là chỗ dễ hỏng im
   lặng nhất: nuốt frontmatter nhầm, ăn mất một sao của `***`, hoặc **diễn giải chữ trong khối
   code** (code là vùng bảo vệ của trục 4 — sửa khéo trong đó là sửa sai).
2. **Quy cách** — Times New Roman 13pt, giãn dòng 1,5, lề 2/2/3/2 cm, heading đậm 14–16. Kiểm bằng
   cách dựng thật một `Document` rồi đọc lại thuộc tính, không tin vào hằng số trong nguồn: hằng số
   đúng mà quên áp vào section thì file giao ra vẫn sai lề.

Tầng 2 `skipUnless` khi thiếu `python-docx` — thư viện là **tuỳ chọn** theo README, nên test đỏ vì
môi trường thiếu thư viện là test nói dối về code.
"""

import contextlib
import errno
import hashlib
import io
import importlib.util
import json
import re
import tempfile
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tests.shared.test_docx_frame import sample


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "shared/scripts/export_docx.py"


def load_module():
    spec = importlib.util.spec_from_file_location("export_docx", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


XD = load_module()

MAU_SAO_IN_NGUYEN_ND30 = (
    "(**) và (**)", 'Ký tự "**" hoặc "**"', "«**» và «**»", "**, ** và **",
    "x ** y ** z", "a**2 + b**2", "0071**889", "** Ghi chú", "*** Ghi chú",
)
MAU_NGUYEN_VAN_ND30 = (
    "Mục có dấu (*) là bắt buộc, riêng mục (*) ở phụ lục được miễn.",
    'Ký tự "*" hoặc "*"',
    "Giá (*) chưa gồm thuế; (**) theo quý.",
    "0071**889", "0071****889", "2 ** 3", "mật khẩu ****",
    "(2+3)*4*(5+6)", "2*x*3", "10 * 20 * 30", "10 *20* 30",
    "2 ⋅ *3* ⋅ 4", "10 ＋ *20* ＋ 30", "a *b* c", "SL *ĐG* HS", "x ≤ *y* ≤ z", "*Căn cứ Luật A;*",
    "Khoản [1](không áp dụng cho A).", "[1](<50%)", "HS_01_2026",
    "https://example.invalid/_mau_/HS_01.pdf", "_van_thu_@example.invalid", ">= 50", "______",
    "Giữ \\dấu | và " + chr(96) + "mã" + chr(96) + ".",
    *MAU_SAO_IN_NGUYEN_ND30,
)
MAU_ND30 = (
    *((bai, [(bai, "", "")]) for bai in MAU_NGUYEN_VAN_ND30),
    ("Doanh thu năm 2026 **tăng** 15% so với kế hoạch.",
     [("Doanh thu năm 2026 tăng 15% so với kế hoạch.", "tăng", "")]),
    ("(**quan trọng**)", [("(quan trọng)", "quan trọng", "")]),
    ("*nghiêng*,", [("*nghiêng*,", "", "")]),
    ("***cả hai***.", [("cả hai.", "cả hai", "cả hai")]),
    ("**Điều 1.** Phạm vi", [("Điều 1. Phạm vi", "Điều 1.", "")]),
    ("**a)** Một\n**b) Hai**", [("a) Một", "a)", ""), ("b) Hai", "b) Hai", "")]),
    ("+ **500.000** đồng", [("+ 500.000 đồng", "500.000", "")]),
    ("1. Nhiệm vụ\n**Điều 2.** Thi hành",
     [("1. Nhiệm vụ", "", ""), ("Điều 2. Thi hành", "Điều 2.", "")]),
    ("QUYẾT ĐỊNH:\n**Điều 1.** Thành lập",
     [("QUYẾT ĐỊNH:", "QUYẾT ĐỊNH:", ""), ("Điều 1. Thành lập", "Điều 1.", "")]),
    ("Điều 1. Phạm vi\n1.\u00a0Nội dung", [("Điều 1. Phạm vi", "Điều 1.", ""), ("1. Nội dung", "", "")]),
    *(("**" + chu + "**", [(chu, chu, "")]) for chu in (
        "5.000₫", "-5%", "+3.395", "≥ 20", "#8", '"Về việc A"', chr(96) + "mã" + chr(96),
    )),
    ("(**5.000₫**)", [("(5.000₫)", "5.000₫", "")]),
    ("**80 %**, ", [("80 %,", "80 %", "")]),
    ("***≥ 20***", [("≥ 20", "≥ 20", "≥ 20")]),
    ("* Ghi chú", [("- Ghi chú", "", "")]),
    ("1. Nhiệm vụ\n** Ghi chú", [("1. Nhiệm vụ ** Ghi chú", "", "")]),
    ("# **Mục**", [("Mục", "Mục", "")]),
    ("*#8*", [("*#8*", "", "")]),
    ("1. Nội dung\n**QUYẾT ĐỊNH**:\nĐiều 1. A",
     [("1. Nội dung", "", ""), ("QUYẾT ĐỊNH:", "QUYẾT ĐỊNH:", ""), ("Điều 1. A", "Điều 1.", "")]),
    ("1. Nội dung\n**QUYẾT\u00a0ĐỊNH**:\nĐiều 1. A",
     [("1. Nội dung", "", ""), ("QUYẾT\u00a0ĐỊNH:", "QUYẾT\u00a0ĐỊNH:", ""), ("Điều 1. A", "Điều 1.", "")]),
    ("A\nĐiều **2.** Hiệu lực", [("A", "", ""), ("Điều 2. Hiệu lực", "Điều 2.", "")]),
    ("A\n**Điều** 2. Hiệu lực", [("A", "", ""), ("Điều 2. Hiệu lực", "Điều 2.", "")]),
    ("A\nĐiều 2 . A", [("A Điều 2 . A", "", "")]),
    ("A\n* Điều 1. A\n* QUYẾT ĐỊNH:", [("A", "", ""), ("- Điều 1. A", "", ""), ("- QUYẾT ĐỊNH:", "", "")]),
    ("Điều 1. Mức 2 * 3\n*1.* Giữ ký hiệu", [("Điều 1. Mức 2 * 3", "Điều 1.", ""), ("*1.* Giữ ký hiệu", "", "")]),
)
MAU_SAO_TRUOC_TIEU_DE = (
    ("*# *Mục 1**", 1), ("**# *Nội dung***", 1), ("*# Mục*", 1), ("**# Mục**", 1),
    ("Lời đầu.\n **######\u00a0Mục", 2),
)
MAU_ND30_TU_CHOI = (
    ("Dòng đầu.\n" + chr(96) * 3 + "HS_01" + chr(96) * 3, 2),
    ("~~~", 1),
    ("Dòng đầu.\n\n**mở mà không đóng", 3),
    ("**a *b* c**", 1),
    ('(**"Về việc A"**)', 1),
    ('**"Về việc A"**-', 1),
    ("A\n*Điều 2.* Hiệu lực", 2),
    ("A\n** Điều 2. Hiệu lực", 2),
    ("A\n\n** QUYẾT ĐỊNH: **", 3),
    ("Căn cứ văn bản.\nQUYẾT ĐỊNH:\nLời thường.", 2),
    ("Căn cứ văn bản.\n**QUYẾT ĐỊNH**:\nLời thường.", 2),
    *MAU_SAO_TRUOC_TIEU_DE,
)
BAI_BAO_SAO_DON = ("---\ntitle: Mẫu *không tính*\n---\n* Gạch\n***\n"
                   "A *b* và *c*.\nDấu *.\n**Đậm**.\nC *d*.\nD *e*.\nE *f*.\nF *g*.")
BAO_SAO_DON = ("Lưu ý: 6 dòng có dấu * đơn được in nguyên trong Word (dòng 6, 7, 9, 10, 11, …). "
               "Kiểu nd30 không đổi *chữ* thành chữ nghiêng.")


def chu_va_nhan_word(document):
    return [(p.text, "".join(r.text for r in p.runs if r.bold).strip(),
             "".join(r.text for r in p.runs if r.italic).strip()) for p in document.paragraphs]


class KiemChuWordTests(unittest.TestCase):
    def test_nguyen_van_du_va_thieu_chu_trong_nam_mau(self):
        for bai, khoang, du, thieu, dong in (
            ("---\ntitle: Mẫu\n---\nĐơn vị A.", [(4, 4)], "Đơn vị A.", "Đơn vị.", 4),
            ("[1](không áp dụng cho A)", [(1, 1)], "[1](không áp dụng cho A)", "[1]", 1),
            ("Mã HS_01_2026.", [(1, 1)], "Mã HS_01_2026.", "Mã HS012026.", 1),
            ("Số 10 * 20 * 30.", [(1, 1)], "Số 10 * 20 * 30.", "Số 10 20 30.", 1),
        ):
            with self.subTest(bai=bai):
                params = {"tim_than_bai": XD.CHECKED.dau_than_bai_nd30}
                XD.CHECKED.kiem_chu_word(bai, [du], khoang, **params)
                with self.assertRaisesRegex(XD.TuChoi, rf"dòng {dong}"):
                    XD.CHECKED.kiem_chu_word(bai, [thieu], khoang, **params)
        # Quy tắc 3 từ chối cả khi Word giữ đủ chữ của kiểu hàng rào cũ.
        bai = "~~~text\nmã\n~~~ có chữ\nsau\n~~~"
        for word in (bai, "mã\nsau"):
            with self.subTest(word=word), self.assertRaisesRegex(XD.TuChoi, "dòng 1"):
                XD.CHECKED.kiem_chu_word(bai, [word], [(1, 5)])

    def test_quy_tac_ky_hieu_word_truyen_bang_tham_so(self):
        bai = "* Mục\n3. Khoản [mẫu](https://example.invalid)."
        khoang = [(1, 1), (2, 2)]
        XD.CHECKED.kiem_chu_word(bai, ["• Mục", "Khoản [mẫu](https://example.invalid)."], khoang,
                                dau_gach="•", in_ky_hieu_khoan=False)
        XD.CHECKED.kiem_chu_word(bai, ["- Mục", "3. Khoản [mẫu](https://example.invalid)."], khoang,
                                dau_gach="-")
        with self.assertRaises(XD.TuChoi):
            XD.CHECKED.kiem_chu_word(bai, ["- Mục", "Khoản [mẫu](https://example.invalid)."], khoang,
                                    dau_gach="•", in_ky_hieu_khoan=False)


try:  # thư viện tuỳ chọn — xem docstring
    import docx as _docx  # noqa: F401

    CO_DOCX = True
except ImportError:  # pragma: no cover - phụ thuộc môi trường
    CO_DOCX = False


MAU = """---
title: không phải nội dung
---

# Tiêu đề

Đoạn một
nối dòng mềm.

- gạch đầu dòng
1. đánh số

> trích dẫn

```python
x = 1  # ** đây không phải chữ đậm **
```
"""


class ParserTests(unittest.TestCase):
    def test_bo_frontmatter_yaml(self):
        loai = [khoi["loai"] for khoi in XD.phan_tich_markdown(MAU)]
        self.assertEqual(loai[0], "heading")
        chu = " ".join(
            doan.chu
            for khoi in XD.phan_tich_markdown(MAU)
            for doan in khoi.get("doan", [])
        )
        self.assertNotIn("không phải nội dung", chu)

    def test_nhan_dung_sau_loai_khoi(self):
        loai = [khoi["loai"] for khoi in XD.phan_tich_markdown(MAU)]
        self.assertEqual(
            loai,
            ["heading", "doan", "gach_dau_dong", "danh_so", "trich_dan", "code"],
        )

    def test_dong_mem_gop_thanh_mot_doan(self):
        doan = [k for k in XD.phan_tich_markdown(MAU) if k["loai"] == "doan"][0]
        self.assertEqual(doan["doan"][0].chu, "Đoạn một nối dòng mềm.")

    def test_heading_sau_hon_ba_muc_quy_ve_muc_ba(self):
        khoi = XD.phan_tich_markdown("##### rất sâu\n")
        self.assertEqual(khoi[0]["muc"], 3)

    def test_khoi_code_giu_nguyen_van_khong_dien_giai(self):
        code = [k for k in XD.phan_tich_markdown(MAU) if k["loai"] == "code"][0]
        self.assertIn("** đây không phải chữ đậm **", code["chu"])

    def test_dam_va_nghieng_long_nhau(self):
        doan = XD.chia_inline("Câu **đậm và *nghiêng*** rồi.")
        self.assertIn(("đậm và ", True, False, False), [d.as_tuple() for d in doan])
        self.assertIn(("nghiêng", True, True, False), [d.as_tuple() for d in doan])

    def test_ma_inline_va_lien_ket(self):
        doan = XD.chia_inline("dùng `lệnh` xem [trang](https://vi.dụ) nhé")
        bo = [d.as_tuple() for d in doan]
        self.assertIn(("lệnh", False, False, True), bo)
        self.assertIn(("trang", False, False, False), bo)
        self.assertIn((" (https://vi.dụ)", False, False, False), bo)

    def test_lien_ket_noi_bo_khong_bi_dan_duong_dan_vao_van(self):
        """URL ngoài thì in ra cho người đọc tra được; đường dẫn file nội bộ thì vô nghĩa với họ."""
        doan = XD.chia_inline("xem [tài liệu](docs/ARCHITECTURE.md)")
        self.assertNotIn("docs/ARCHITECTURE.md", " ".join(d.chu for d in doan))


class ChiaKhoiTests(unittest.TestCase):
    def test_dong_goc_va_ky_hieu_goc(self):
        bai = "---\r\ntitle: Mẫu\r\n...\r\n\r\n03. Khoản\r\na) Một\r\nb) Hai\r\nđ) Ba\r\n\r\n```\r\nmã\r\n```"
        khoi = XD.chia_khoi_markdown(bai)
        self.assertEqual([(k["dong_dau"], k["dong_cuoi"], k.get("ky_hieu")) for k in khoi],
                         [(5, 5, "03."), (6, 6, "a)"), (7, 7, "b)"), (8, 8, "đ)"), (10, 12, None)])
        self.assertEqual([k["loai"] for k in khoi], ["danh_so", "diem", "diem", "diem", "code"])

    def test_mac_dinh_noi_diem_va_giu_cac_o_cu(self):
        bai = "Mở đầu **đậm\na) một\nb) hai**\n1. Số\na) ba\nb) bốn"
        self.assertEqual(XD.phan_tich_markdown(bai), [
            {"loai": "doan", "muc": 0, "doan": [("Mở đầu ", False, False, False),
                                                ("đậm a) một b) hai", True, False, False)]},
            {"loai": "danh_so", "muc": 0, "doan": [("Số", False, False, False)], "ky_hieu": "1."},
            {"loai": "doan", "muc": 0, "doan": [("a) ba b) bốn", False, False, False)]},
        ])

    def test_can_cu_xuong_dong_mem(self):
        khoi = XD.chia_khoi_markdown("Căn cứ văn bản số 1\ncủa đơn vị;\n\nTheo đề nghị của đơn vị.")
        self.assertEqual([(k["dong_dau"], k["dong_cuoi"]) for k in khoi], [(1, 2), (4, 4)])
        self.assertEqual(khoi[0]["doan"], [("Căn cứ văn bản số 1 của đơn vị;", False, False, False)])

    def test_quyet_dinh_tach_theo_ranh_gioi_khoi(self):
        for bai, mong_doi in (
            ("# Điều 1\nQUYẾT ĐỊNH:", ["Điều 1", "QUYẾT ĐỊNH:"]),
            ("QUYẾT ĐỊNH:\n# Điều 1", ["QUYẾT ĐỊNH:", "Điều 1"]),
            ("**QUYẾT ĐỊNH:**\n1. Nội dung", ["QUYẾT ĐỊNH:", "Nội dung"]),
            ("1. Nội dung\nQUYẾT ĐỊNH:", ["Nội dung", "QUYẾT ĐỊNH:"]),
            ("QUYẾT ĐỊNH:\nđoạn thường", ["QUYẾT ĐỊNH: đoạn thường"]),
            ("đoạn thường\n**QUYẾT ĐỊNH:**", ["đoạn thường QUYẾT ĐỊNH:"]),
            ("## QUYẾT ĐỊNH:\nđoạn thường", ["QUYẾT ĐỊNH:", "đoạn thường"]),
        ):
            with self.subTest(bai=bai):
                khoi = XD.chia_khoi_markdown(bai)
                self.assertEqual(["".join(d.chu for d in k["doan"]) for k in khoi], mong_doi)


class DuongDanDichTests(unittest.TestCase):
    def test_out_la_thu_muc_thi_lay_ten_theo_nguon(self):
        self.assertEqual(
            XD.duong_dan_dich("ca/polished.md", "C:/nguoi-dung/bai"),
            Path("C:/nguoi-dung/bai/polished.docx"),
        )

    def test_out_la_file_docx_thi_giu_nguyen(self):
        self.assertEqual(
            XD.duong_dan_dich("ca/polished.md", "C:/nguoi-dung/ban-giao.docx"),
            Path("C:/nguoi-dung/ban-giao.docx"),
        )

    def test_out_co_duoi_khac_thi_bao_loi_thay_vi_doan(self):
        with self.assertRaises(ValueError):
            XD.duong_dan_dich("ca/polished.md", "C:/nguoi-dung/ban-giao.pdf")


class ThieuThuVienTests(unittest.TestCase):
    def test_thong_bao_thieu_thu_vien_chi_ro_cach_cai(self):
        self.assertIn("pip install python-docx", XD.THIEU_THU_VIEN)


@unittest.skipUnless(CO_DOCX, "cần python-docx (thư viện tuỳ chọn)")
class QuyCachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tai_lieu = XD.dung_tai_lieu(XD.phan_tich_markdown(MAU))

    def test_le_dung_chuan_van_ban_viet(self):
        phan = self.tai_lieu.sections[0]
        self.assertAlmostEqual(phan.top_margin.cm, 2.0, places=2)
        self.assertAlmostEqual(phan.bottom_margin.cm, 2.0, places=2)
        self.assertAlmostEqual(phan.left_margin.cm, 3.0, places=2)
        self.assertAlmostEqual(phan.right_margin.cm, 2.0, places=2)

    def test_font_co_chu_va_gian_dong_mac_dinh(self):
        binh_thuong = self.tai_lieu.styles["Normal"]
        self.assertEqual(binh_thuong.font.name, "Times New Roman")
        self.assertEqual(binh_thuong.font.size.pt, 13)
        self.assertEqual(binh_thuong.paragraph_format.line_spacing, 1.5)

    def test_moi_doan_deu_duoc_ap_gian_dong(self):
        """Style Normal đúng chưa đủ: `List Bullet` mang paragraph_format riêng và sẽ đè lên."""
        for doan_van in self.tai_lieu.paragraphs:
            if doan_van.runs and doan_van.runs[0].font.name != "Consolas":
                self.assertEqual(doan_van.paragraph_format.line_spacing, 1.5)

    def test_heading_dam_va_co_chu_trong_khoang_14_16(self):
        heading = self.tai_lieu.paragraphs[0].runs[0]
        self.assertTrue(heading.bold)
        self.assertEqual(heading.font.size.pt, 16)
        for co_chu in XD.QUY_CACH["co_heading"].values():
            self.assertGreaterEqual(co_chu, 14)
            self.assertLessEqual(co_chu, 16)

    def test_danh_sach_dung_style_cua_word(self):
        style = [p.style.name for p in self.tai_lieu.paragraphs]
        self.assertIn("List Bullet", style)
        self.assertIn("List Number", style)


@unittest.skipUnless(CO_DOCX, "cần python-docx để đọc lại tệp")
class LayoutTests(unittest.TestCase):
    def xem_truoc(self, bai, layout, ho_so=None):
        with tempfile.TemporaryDirectory() as tam:
            tam = Path(tam)
            nguon = tam / "bai.md"
            nguon.write_text(bai, encoding="utf-8")
            dich = tam / "xem-truoc" / "bai.docx"
            args = [str(nguon), "--out", str(dich), "--layout", layout]
            if ho_so is not None:
                provenance = tam / "provenance.json"
                provenance.write_text(json.dumps(ho_so), encoding="utf-8")
                args += ["--provenance", str(provenance)]
            output = io.StringIO()
            with patch.object(XD, "REPO_ROOT", tam / "source"), \
                    patch.object(XD.STATION, "resolve_station", return_value=("none", None)), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                try:
                    code = XD.main(args)
                except SystemExit as loi:
                    self.fail(f"Không chạy được lệnh xem trước ({loi.code}): {output.getvalue()}")
            data = dich.read_bytes() if dich.is_file() else None
            return code, output.getvalue(), data, dich.parent.exists()

    def test_hai_kieu_deu_a4_doc(self):
        from docx.enum.section import WD_ORIENT

        for layout in ("default", "nd30"):
            with self.subTest(layout=layout):
                phan = XD.dung_tai_lieu(XD.phan_tich_markdown(MAU), {"layout": layout}).sections[0]
                self.assertAlmostEqual(phan.page_width.mm, 210, places=1)
                self.assertAlmostEqual(phan.page_height.mm, 297, places=1)
                self.assertEqual(phan.orientation, WD_ORIENT.PORTRAIT)

    def test_xem_truoc_default_khong_goi_kiem_chu_word(self):
        with patch.object(XD.CHECKED, "kiem_chu_word", create=True,
                          side_effect=AssertionError("Kiểu mặc định gọi phép kiểm")) as kiem:
            code, message, _, _ = self.xem_truoc(MAU, "default")
        self.assertEqual(code, 0, message)
        kiem.assert_not_called()

    def test_xem_truoc_nd30_kiem_chu_doc_lai_truoc_khi_tao_dich(self):
        save = _docx.document.Document.save

        def mat_chu_khi_luu(doc, target):
            doc.paragraphs[0].text = "Khoản."
            save(doc, target)

        with patch.object(_docx.document.Document, "save", mat_chu_khi_luu):
            code, message, data, co_thu_muc = self.xem_truoc("Khoản của Sở A.", "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 1", message)
        self.assertIsNone(data)
        self.assertFalse(co_thu_muc)

    def test_nd30_bang_dap_an_xem_truoc(self):
        for bai, want in MAU_ND30:
            with self.subTest(bai=bai):
                code, message, data, _ = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 0, message)
                self.assertEqual(chu_va_nhan_word(_docx.Document(io.BytesIO(data))), want)

    def test_nd30_bang_tu_choi_xem_truoc(self):
        for bai, dong in MAU_ND30_TU_CHOI:
            with self.subTest(bai=bai):
                code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {dong}", message)
                self.assertIn("Hãy", message)
                if (bai, dong) in MAU_SAO_TRUOC_TIEU_DE:
                    self.assertIn("# **Tên mục**", message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_xem_truoc_bao_sao_don_dung_dong_va_chi_o_nd30(self):
        for bai, layout, want in (
            (BAI_BAO_SAO_DON, "nd30", [BAO_SAO_DON]),
            (BAI_BAO_SAO_DON, "default", []),
            ("---\ntitle: *Mẫu*\n---\n* Gạch\n***\n**Đậm**.", "nd30", []),
            ("a *b* c", "nd30", ["Lưu ý: 1 dòng có dấu * đơn được in nguyên trong Word (dòng 1). "
                                  "Kiểu nd30 không đổi *chữ* thành chữ nghiêng."]),
        ):
            with self.subTest(layout=layout, bai=bai):
                code, message, _, _ = self.xem_truoc(bai, layout)
                self.assertEqual(code, 0, message)
                self.assertEqual([line for line in message.splitlines() if line.startswith("Lưu ý:")], want)

    def test_kiem_word_bat_bo_doc_gia_bo_sao_don_hoac_dau_tieu_de(self):
        for bai, doan, cuoi, dong, hint in (
            ("a *b* c", [XD.Doan("a "), XD.Doan("b", nghieng=True), XD.Doan(" c")], 1, 1, "Hãy"),
            ("*# Mục*", [XD.Doan("Mục", nghieng=True)], 1, 1, "# **Tên mục**"),
            ("A\n*# Mục*", [XD.Doan("A Mục", nghieng=True)], 2, 2, "# **Tên mục**"),
        ):
            with self.subTest(bai=bai):
                khoi = [{"loai": "doan", "muc": 0, "dong_dau": 1, "dong_cuoi": cuoi, "doan": doan}]
                with patch.object(XD, "chia_khoi_markdown", return_value=khoi):
                    code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {dong}", message)
                self.assertIn(hint, message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_kiem_word_tu_choi_bo_cum_sao_nguyen_van(self):
        for bai in MAU_SAO_IN_NGUYEN_ND30:
            if len(re.findall(r"\*+", bai)) < 2:
                continue
            with self.subTest(bai=bai):
                khoi = [{"loai": "doan", "muc": 0, "dong_dau": 1, "dong_cuoi": 1,
                         "doan": [XD.Doan(bai.replace("*", ""), dam=True)]}]
                with patch.object(XD, "chia_khoi_markdown", return_value=khoi):
                    code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 2, message)
                self.assertIn("dòng 1", message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_kiem_word_bat_mat_sao_mat_khoang_trang_va_gop_dieu(self):
        from docx.document import Document

        for bai, sai, gop, nghieng, dong in (
            ("(2+3)*4*(5+6)", "(2+3)4(5+6)", False, True, 1),
            ("**Đậm**", "Đậm", False, False, 1),
            ("*nghiêng*", "*nghiêng", False, True, 1),
            ("Hai chữ", "Haichữ", False, False, 1),
            ("Haichữ", "Hai chữ", False, False, 1),
            ("1. Nhiệm vụ\nĐiều 2. Thi hành", "1. Nhiệm vụ Điều 2. Thi hành", True, False, 2),
        ):
            with self.subTest(bai=bai, sai=sai):
                save = Document.save

                def lam_sai(doc, target):
                    doc.paragraphs[0].text = ""
                    doc.paragraphs[0].add_run(sai).italic = nghieng
                    save(doc, target)

                khoi = [{"loai": "doan", "muc": 0, "doan": [XD.Doan(bai)], "dong_dau": 1, "dong_cuoi": 2}]
                with contextlib.ExitStack() as stack:
                    if gop:
                        stack.enter_context(patch.object(XD, "chia_khoi_markdown", return_value=khoi))
                    stack.enter_context(patch.object(Document, "save", lam_sai))
                    code, message, doc, co_thu_muc = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {dong}", message)
                self.assertIsNone(doc)
                self.assertFalse(co_thu_muc)

    def test_kiem_word_nhan_dam_hieu_luc_tu_kieu_doan(self):
        from docx.document import Document

        save = Document.save

        def dinh_dang(doc, target):
            doc.styles["Normal"].font.bold = True
            doc.paragraphs[0].runs[0].bold = None
            save(doc, target)

        with patch.object(Document, "save", dinh_dang):
            code, message, _, _ = self.xem_truoc("**Căn cứ**", "nd30")
        self.assertEqual(code, 0, message)

    def test_dung_tai_lieu_tu_choi_layout_lech_va_quy_cach_nd30_sai(self):
        with self.assertRaisesRegex(XD.TuChoi, "layout"):
            XD.dung_tai_lieu([], {"layout": "default"}, layout="nd30")
        for field, value in (("co_chu", 10), ("le_trai_cm", 1), ("font", "Calibri"),
                             ("gian_dong", 2), ("co_heading", {1: 16}), ("font_ma", "Calibri")):
            with self.subTest(field=field):
                with self.assertRaisesRegex(XD.TuChoi, field):
                    XD.dung_tai_lieu([], {"layout": "nd30", field: value})

    def test_nd30_doc_va_kiem_nhanh_voi_bon_mau_chua_dong(self):
        # Hai mốc nhỏ cũng cho phép thấy lỗi tốc độ mà chưa cần đợi mẫu 20.000 ký tự.
        mau = [
            ("gạch dưới 800", " _a" * 800),
            ("sao 1600", " * a" * 1600),
            ("sao", " * a" * 5000),
            ("gạch dưới", " _a" * 6667),
            ("mã", "".join(" " + chr(96) * n + "a" for n in range(1, 199))),
            ("ngoặc vuông", " [a" * 6667),
            ("297 dòng tổng hợp, ngắn", "\n".join(["Mẫu " + " * a _b" * 14] * 297)),
            ("297 dòng tổng hợp, dài", "\n".join(["Mẫu " + " * a _b" * 28] * 297)),
        ]
        for ten, bai in mau:
            start = time.perf_counter()
            code, message, _, _ = self.xem_truoc(bai, "nd30")
            elapsed = time.perf_counter() - start
            print(f"{ten}: {len(bai)} ký tự trong {elapsed:.3f} giây")
            self.assertEqual(code, 0, message)
            self.assertLess(elapsed, 5, f"{ten}: {len(bai)} ký tự mất {elapsed:.3f} giây")

    def test_default_khop_xml_tu_b7a7687_ngoai_kho_giay(self):
        bai = MAU + "\n03. *Khoản*\na) Một\nb) Hai\nđ) Ba\n8. Dùng `mã` và **chữ đậm**.\n"
        bo_dem = io.BytesIO()
        XD.dung_tai_lieu(iter(XD.phan_tich_markdown(bai))).save(bo_dem)
        with ZipFile(bo_dem) as doc:
            document = doc.read("word/document.xml")
            pg_size = re.search(rb"<w:pgSz[^>]*/>", document)[0]
            self.assertEqual(pg_size, b'<w:pgSz w:w="11906" w:h="16838"/>')
            document = document.replace(pg_size, re.sub(rb' w:[wh]="[0-9]+"', b"", pg_size), 1)
            self.assertEqual(hashlib.sha256(document).hexdigest(),
                             "64b080eb81d04a4346647fa069d91e29f4bb1042230203994c915cdb84982e7a")
            self.assertEqual(hashlib.sha256(doc.read("word/styles.xml")).hexdigest(),
                             "dbf0ecd0f304f2f72f09807f165d99c9fc6933c2f9563be0fd7880ef7b633d6b")

    def test_nd30_quy_cach_va_truong_so_trang(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        code, message, data, _ = self.xem_truoc(MAU.split("\n" + chr(96) * 3, 1)[0], "nd30")
        self.assertEqual(code, 0, message)
        tai_lieu = _docx.Document(io.BytesIO(data))
        phan = tai_lieu.sections[0]
        for le, mm in ((phan.top_margin, 20), (phan.bottom_margin, 20),
                       (phan.left_margin, 30), (phan.right_margin, 20)):
            self.assertAlmostEqual(le.mm, mm, places=1)
        normal = tai_lieu.styles["Normal"]
        self.assertEqual(normal.font.name, "Times New Roman")
        self.assertEqual(normal.font.size.pt, 14)
        fmt = normal.paragraph_format
        self.assertEqual(normal.paragraph_format.alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertAlmostEqual(fmt.first_line_indent.mm, 12.7, places=1)
        self.assertEqual(fmt.space_after.pt, 6)
        self.assertEqual(fmt.line_spacing, 1.5)
        for para in tai_lieu.paragraphs:
            self.assertEqual(para.style.name, "Normal")
            for run in para.runs:
                self.assertEqual(run.font.name, "Times New Roman")
                self.assertEqual(run.font.size.pt, 14)
        self.assertTrue(phan.different_first_page_header_footer)
        self.assertFalse(phan.first_page_header._element.xpath(".//w:instrText"))
        self.assertLess(phan.header_distance, phan.top_margin)
        header = phan.header.paragraphs[0]
        self.assertEqual(header.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertEqual(header.paragraph_format.first_line_indent.mm, 0)
        fields = header._p.xpath(".//w:instrText")
        self.assertEqual([field.text.strip() for field in fields], [r"PAGE \* Arabic"])
        field_run = next(run for run in header.runs if fields[0] in run._element)
        self.assertEqual(field_run.font.size.pt, 14)
        self.assertEqual(field_run.font.name, "Times New Roman")
        self.assertEqual([node.get(_docx.oxml.ns.qn("w:fldCharType"))
                          for node in header._p.xpath(".//w:fldChar")], ["begin", "separate", "end"])
        ket_qua = next(run for run in header.runs if run.text == "2")
        self.assertEqual(ket_qua.font.size.pt, 14)

    def test_nd30_diem_lien_nhau_va_khoan_nhay_so_in_nguyen_ky_hieu(self):
        bai = "3. **Khoản ba**\na) Một\nb) Hai\nđ) Ba\n8) Khoản tám\na)\nb)\nđ)"
        code, message, data, _ = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 0, message)
        paras = _docx.Document(io.BytesIO(data)).paragraphs
        self.assertEqual([p.text for p in paras],
                         ["3. Khoản ba", "a) Một", "b) Hai", "đ) Ba", "8) Khoản tám", "a)", "b)", "đ)"])
        self.assertTrue(any(run.bold and run.text == "Khoản ba" for run in paras[0].runs))
        self.assertTrue(all(p.style.name == "Normal" and p._p.xpath("./w:pPr/w:numPr") == [] for p in paras))

    def test_nd30_gach_dau_dong_in_dau_tru_va_giu_ky_hieu_goc_trong_khoi(self):
        bai = "* Một\n+ Hai\n- Ba"
        self.assertEqual([k["ky_hieu"] for k in XD.chia_khoi_markdown(bai)], ["*", "+", "-"])
        code, message, data, _ = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 0, message)
        paras = _docx.Document(io.BytesIO(data)).paragraphs
        self.assertEqual([p.text for p in paras], ["- Một", "+ Hai", "- Ba"])

    def test_dn5_xem_truoc_tu_choi_dong_sai_dau_tien(self):
        for phan_khai, dong_sai in (
            ("title: Mẫu\n# Ghi chú\nVăn bản thường.", 4),
            ("title: Mẫu\n# Ghi chú\nKính gửi: Sở A", 4),
            ("title: Mẫu\n# Ghi chú\nSố: 05/QĐ-ABC", 4),
            ("# Ghi chú\n- mục chưa có khóa\ntitle: Mẫu", 3),
            ("# Ghi chú\n  dòng thụt chưa có khóa\ntitle: Mẫu", 3),
        ):
            with self.subTest(phan_khai=phan_khai):
                bai = f"---\n{phan_khai}\nDòng sai sau.\n---\nThân bài."
                code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30", {"stylometric_polish": True})
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {dong_sai}", message)
                self.assertIn("Hãy", message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_dn5_khong_co_khoa_bao_dong_khong_trong_dau_tien(self):
        for bai in ("---\n# Quyết định về việc A\n---\nThân.",
                    "---\n \t\n# Quyết định về việc A\nSố: 05/QĐ-ABC\n...\nThân."):
            with self.subTest(bai=bai):
                code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30", {"stylometric_polish": True})
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {bai.splitlines().index('# Quyết định về việc A') + 1}", message)
                self.assertIn("Hãy", message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_dn5_phan_khai_chi_co_dong_trong_van_duoc_cat(self):
        code, message, data, _ = self.xem_truoc("---\n \t\n\n---\nThân.", "nd30")
        self.assertEqual(code, 0, message)
        self.assertEqual([p.text for p in _docx.Document(io.BytesIO(data)).paragraphs], ["Thân."])

    def test_dn5_khai_dau_tep_that_duoc_cat(self):
        bai = "---\n# Ghi chú\n\ntitle: Mẫu\na_2-b:\n- Mục\n  ghi chú\n...\nThân bài."
        for layout in ("nd30", "default"):
            with self.subTest(layout=layout):
                code, message, data, _ = self.xem_truoc(bai, layout)
                self.assertEqual(code, 0, message)
                self.assertEqual([p.text for p in _docx.Document(io.BytesIO(data)).paragraphs], ["Thân bài."])

    def test_dn5_mac_dinh_van_cat_dau_tep_nhu_cu(self):
        for dong in ("Văn bản thường.", "Kính gửi: Sở A", "Số: 05/QĐ-ABC"):
            with self.subTest(dong=dong):
                code, message, data, _ = self.xem_truoc(f"---\n{dong}\n---\nThân bài.", "default")
                self.assertEqual(code, 0, message)
                self.assertEqual([p.text for p in _docx.Document(io.BytesIO(data)).paragraphs], ["Thân bài."])

    def test_xem_truoc_tu_choi_ho_so_co_layout(self):
        code, message, data, co_thu_muc = self.xem_truoc(MAU, "nd30", {"layout": {"name": "nd30"}})
        self.assertEqual(code, 2, message)
        self.assertIn("layout", message)
        self.assertIsNone(data)
        self.assertFalse(co_thu_muc)

    def assert_nd30(self, bai, expected):
        code, message, data, _ = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 0, message)
        paras = _docx.Document(io.BytesIO(data)).paragraphs
        self.assertEqual([p.text for p in paras], expected)
        return paras

    def test_nd30_lien_ket_chi_bo_dich_dung_cu_phap(self):
        bai = ('[1](không áp dụng cho A), [mục](noi-bo "Tiêu đề"), '
               "[ngoài](https://example.invalid), [thư](mailto:a@example.invalid).")
        self.assert_nd30(bai, [bai])

    def test_nd30_dau_nhan_hop_le_va_dau_trong_so_ma(self):
        bai = "HS_01_2026, 10 * 20 * 30, 2*3*4, * mở* và _đóng _. **Đậm và *nghiêng***, _đúng_."
        code, message, _, _ = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 1", message)

    def test_nd30_hang_rao_ma_chi_dong_dung_loai_va_do_dai(self):
        rao = chr(96)
        bai = f"{rao * 4}python\n{rao * 3}\n~~~\n{rao * 4} có chữ\nv = 42\n{rao * 5}\nSau."
        code, message, _, _ = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 1", message)

    def test_nd30_diem_va_khoan_dam_giu_dinh_dang(self):
        bai = "**a)** Một\n**b) Hai**\n**3.** Ba\n**8. Tám**"
        paras = self.assert_nd30(bai, ["a) Một", "b) Hai", "3. Ba", "8. Tám"])
        self.assertEqual(["".join(r.text for r in p.runs if r.bold).strip() for p in paras],
                         ["a)", "b) Hai", "3.", "8. Tám"])
        self.assertEqual([k["ky_hieu"] for k in XD.phan_tich_markdown(bai, layout="nd30")],
                         ["a)", "b)", "3.", "8."])

    def test_nd30_dong_noi_cung_khoi_va_dung_o_ranh_gioi(self):
        bai = ("3. Khoản **dài\nviết tiếp**\na) Điểm\nnối điểm\n* Mục\nnối mục\n"
               "**QUYẾT ĐỊNH:**\n8. Khoản tám\nĐiều 2. Hiệu lực\n\nĐoạn riêng.")
        paras = self.assert_nd30(bai, ["3. Khoản dài viết tiếp", "a) Điểm nối điểm", "- Mục nối mục",
                                      "QUYẾT ĐỊNH:", "8. Khoản tám", "Điều 2. Hiệu lực", "Đoạn riêng."])
        self.assertTrue(any(r.bold and r.text == "dài viết tiếp" for r in paras[0].runs))
        self.assertEqual([(k["dong_dau"], k["dong_cuoi"]) for k in XD.phan_tich_markdown(bai, layout="nd30")],
                         [(1, 2), (3, 4), (5, 6), (7, 7), (8, 8), (9, 9), (11, 11)])

    def test_nd30_dau_so_sanh_va_so_tien_co_dau_cong(self):
        self.assert_nd30(">= 50\n+ 500.000 đồng\n\n> Trích\n>> Lồng\n+ gạch",
                         [">= 50", "+ 500.000 đồng", "> Trích >> Lồng", "+ gạch"])

    def test_xem_truoc_bat_khoi_mat_dong_va_sua_chu(self):
        bai = "---\ntitle: Kiểm\n---\nMã «AB/17».\n\nGiữ nguyên 48%."
        khoi = XD.phan_tich_markdown(bai, layout="nd30")
        for loi, dong in (("bỏ khối", 6), ("sửa chữ", 4), ("thêm chữ", 4), ("đảo chữ", 4)):
            with self.subTest(loi=loi):
                sai = {
                    "bỏ khối": khoi[:1],
                    "sửa chữ": [dict(khoi[0], doan=[XD.Doan("Mã «AB/71».")]), khoi[1]],
                    "thêm chữ": [dict(khoi[0], doan=[XD.Doan("Mã «AB/17». Thêm.")]), khoi[1]],
                    "đảo chữ": list(reversed(khoi)),
                }[loi]
                with patch.object(XD, "chia_khoi_markdown", return_value=sai):
                    code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
                self.assertEqual(code, 2, message)
                self.assertIn(f"dòng {dong}", message)
                self.assertIn("Hãy", message)
                self.assertIsNone(data)
                self.assertFalse(co_thu_muc)

    def test_xem_truoc_bat_khi_chi_mat_dau_lap_lai(self):
        bai = "Biểu thức 2*3*4 và mã HS_01_2026."
        khoi = XD.phan_tich_markdown(bai, layout="nd30")
        with patch.object(XD, "chia_khoi_markdown", return_value=[
            dict(khoi[0], doan=[XD.Doan("Biểu thức 234 và mã HS_01_2026.")])
        ]):
            code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 1", message)
        self.assertIsNone(data)
        self.assertFalse(co_thu_muc)

    def test_xem_truoc_khong_cho_phep_bien_dau_rai_hai_doan_thanh_cap_nhan(self):
        bai = "*Đoạn một.\n\nĐoạn hai.*"
        khoi_gia = [{"loai": "doan", "muc": 0, "dong_dau": 1, "dong_cuoi": 3,
                     "doan": [XD.Doan("Đoạn một. Đoạn hai.", nghieng=True)]}]
        with patch.object(XD, "chia_khoi_markdown", return_value=khoi_gia):
            code, message, data, co_thu_muc = self.xem_truoc(bai, "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 2", message)
        self.assertIsNone(data)
        self.assertFalse(co_thu_muc)

    def test_nd30_doc_ma_inline_va_khong_ghep_dau_nhan_xuyen_ma(self):
        dau_ma = chr(96)
        bai = f"*Mở rời {dau_ma}a*b_c{dau_ma}, cuối."
        self.assert_nd30(bai, [bai])

    def test_nd30_tu_choi_hang_rao_co_thong_tin_ngoai_ten_ngon_ngu(self):
        rao = chr(96) * 3
        code, message, data, co_thu_muc = self.xem_truoc(f"{rao}python linenos\nx = 1\n{rao}", "nd30")
        self.assertEqual(code, 2, message)
        self.assertIn("dòng 1", message)
        self.assertIsNone(data)
        self.assertFalse(co_thu_muc)

    def test_dung_tai_lieu_nhan_doan_la_bo_lap_mot_lan(self):
        for layout in ("default", "nd30"):
            with self.subTest(layout=layout):
                blocks = XD.phan_tich_markdown("3. **Ba**", layout=layout)
                blocks[0]["doan"] = iter(blocks[0]["doan"])
                doc = XD.dung_tai_lieu(blocks, {"layout": layout})
                self.assertEqual(doc.paragraphs[0].text, "3. Ba" if layout == "nd30" else "Ba")
                self.assertTrue(any(r.bold and r.text == "Ba" for r in doc.paragraphs[0].runs))

    def test_xem_truoc_nd30_kiem_chu_khong_lam_can_bo_lap(self):
        bai = "3. **Khoản ba**"
        blocks = XD.phan_tich_markdown(bai, layout="nd30")
        blocks[0]["doan"] = iter(blocks[0]["doan"])
        with patch.object(XD, "chia_khoi_markdown", return_value=blocks):
            paras = self.assert_nd30(bai, ["3. Khoản ba"])
        self.assertTrue(any(run.bold and run.text == "Khoản ba" for run in paras[0].runs))


@unittest.skipUnless(CO_DOCX, "cần python-docx (thư viện tuỳ chọn)")
@dataclass
class KetQuaKhung:
    code: int
    message: str
    word: bytes | None
    reads: int


@unittest.skipUnless(CO_DOCX, "cần python-docx để đọc lại tệp")
class FrameWordTests(unittest.TestCase):
    def export(self, bai, data, *, layout="nd30", review=False, provenance=None, project=False):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            target = root / "out" / "bai.docx"
            case = root / "case"
            if review:
                from tests.shared.test_editorial_delivery import FramedCase, dump

                case.mkdir()
                fixture = FramedCase()
                fixture.fill_home(case)
                fixture.prepare(data["document_type"], data=data, text=bai)
                dump(fixture.manifest, fixture.plan)
                source, frame = fixture.src, fixture.frame
                records = ["--review", str(fixture.manifest), "--provenance", str(fixture.prov)]
            else:
                source = root / "bai.md"
                source.write_text(bai, encoding="utf-8")
                frame = root / "khung.json"
                if data is not None:
                    frame.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))
                records = ["--review", review] if review == "" else []
            args = [str(source), "--out", str(target), "--layout", layout, "--layout-data", str(frame), *records]
            if provenance is not None:
                record = root / "source.provenance.json"
                record.write_text(json.dumps(provenance), encoding="utf-8")
                args += ["--provenance", str(record)]
            project_note = target.parent / "PROJECT.md"
            if project:
                target.parent.mkdir()
                project_note.write_bytes(b"# Project\n")
            output = io.StringIO()
            reads = 0
            read_bytes = Path.read_bytes

            def doc_byte(path):
                nonlocal reads
                if path == frame:
                    reads += 1
                return read_bytes(path)

            with patch.object(XD, "REPO_ROOT", root / "source"), \
                    patch.object(XD.STATION, "resolve_station", return_value=("none", None)), \
                    patch.object(Path, "read_bytes", doc_byte), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                try:
                    code = XD.main(args)
                except SystemExit as error:
                    code = error.code
            delivered = bool(review) and code == 0
            self.assertEqual(delivered, (case / "deliveries").exists())
            self.assertEqual(delivered, target.with_suffix(".provenance.json").exists())
            if project and not delivered:
                self.assertEqual(project_note.read_bytes(), b"# Project\n")
            if code:
                self.assertFalse(target.exists(), output.getvalue())
                if not project:
                    self.assertFalse(target.parent.exists(), output.getvalue())
            return KetQuaKhung(code, output.getvalue(), target.read_bytes() if target.exists() else None, reads)

    def test_four_frames_round_trip_and_structure(self):
        from docx.table import _Cell

        for kind in ("cong-van", "to-trinh", "quyet-dinh", "bien-ban"):
            data = sample(kind)
            if kind in {"cong-van", "to-trinh"}:
                data.update(addressees=["Ban Cây Xanh", "Ban Hoa Đồi"],
                            recipients=["Như trên", "Lưu: VT, HC (02)"])
                if kind == "to-trinh":
                    data["to_superior"] = True
            bai = "Nội dung sinh hoạt.\n\nHẹn gặp vào sáng thứ Hai."
            if kind == "quyet-dinh":
                bai = "Căn cứ nội quy;\n\nQUYẾT ĐỊNH:\n\nĐiều 1. Có hiệu lực."
            if kind == "bien-ban":
                bai = ("Bắt đầu lúc 08 giờ.\n\nĐịa điểm tại phòng số 4.\n\nThành phần gồm ba tổ.\n\n"
                       "Chủ trì điều hành theo chương trình.\n\nThư ký ghi ý kiến.\n\n"
                       "Nội dung gồm kế hoạch tuần.\n\nKết thúc lúc 10 giờ ngày 15 tháng 12 năm 2026.")
            with self.subTest(kind=kind):
                result = self.export(bai, data)
                self.assertEqual(result.code, 0, result.message)
                self.assertEqual(result.reads, 1)
                doc = _docx.Document(io.BytesIO(result.word))
                expect = XD.FRAME.expected_lines(XD.FRAME.load_layout_data(json.dumps(data).encode("utf-8")))
                actual = [p.text for table in doc.tables for row in table.rows
                          for tc in row._tr.tc_lst for p in _Cell(tc, table).paragraphs if p.text]
                self.assertEqual(actual, expect)
                tags = [node.tag.split("}")[-1] for node in doc.element.body]
                self.assertEqual(tags, ["tbl", *(["p"] * (len(doc.paragraphs) - 1)), "tbl", "p", "sectPr"])
                self.assertEqual(doc.paragraphs[-1].text, "")
                self.assertEqual([p.text for p in doc.paragraphs[:-1]], bai.split("\n\n"))
                self.assertEqual([p.paragraph_format.keep_with_next for p in doc.paragraphs[-3:-1]], [True, True])
                for section in doc.sections:
                    for footer in (section.first_page_footer, section.footer):
                        self.assertEqual(footer.paragraphs[0].text, "BẢN XEM TRƯỚC, CHƯA KIỂM")

    def test_frame_xml_and_long_lines(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
        from docx.oxml.ns import qn
        from docx.table import _Cell

        prefix = "Ban Điều phối Phát triển Cây xanh và Bảo tồn Cảnh quan Suối Mây "
        body = "\n\n".join(f"Nội dung thứ {i}." for i in range(1, 9))
        for role in ("TM.", "TL."):
            with self.subTest(role=role):
                data = dict(sample("to-trinh"), org=prefix * 2 + "Khu B",
                            parent_org=prefix + "Khu A", place="Thành phố Hồ Chí Minh", date="2026-12-15",
                            to_superior=True, addressees=["Ban Cây Xanh", "Ban Hoa Đồi"],
                            recipients=["Như trên", "Lưu: VT, HC (02)"],
                            signer_roles=[dict(authority=role, principal=prefix + "Khu C"),
                                          dict(authority="KT.", principal="Trưởng phòng")])
                result = self.export(body, data)
                self.assertEqual(result.code, 0, result.message)
                doc = _docx.Document(io.BytesIO(result.word))
                header, footer = doc.tables
                self.assertGreaterEqual(header.columns[1].width.mm, 100)
                for table in doc.tables:
                    self.assertFalse(table.autofit)
                    self.assertEqual(len(table._tbl.xpath("./w:tblPr/w:tblBorders/*[@w:val='nil']")), 6)
                    for row in table.rows:
                        self.assertAlmostEqual(sum(_Cell(tc, table).width.mm for tc in row._tr.tc_lst), 160, places=1)
                left, right = header.rows[0].cells
                self.assertEqual([p.text for p in left.paragraphs if p.text],
                                 [data["parent_org"].upper(), data["org"].upper()])
                margin = left._tc.xpath("./w:tcPr/w:tcMar/w:right")[0]
                self.assertGreaterEqual(int(margin.get(qn("w:w"))), 114)
                number, day = (cell.paragraphs[0] for cell in header.rows[1].cells)
                self.assertEqual(number.paragraph_format.space_before, day.paragraph_format.space_before)
                self.assertEqual(day.text, "Thành phố Hồ Chí Minh, ngày 15 tháng 12 năm 2026")
                self.assertEqual(len(header._tbl.xpath(".//w:pBdr/*[@w:val='single']")), 3)
                for p, size, bold, italic, align in (
                    (left.paragraphs[0], 13, False, False, Align.CENTER),
                    (left.paragraphs[1], 13, True, False, Align.CENTER),
                    (right.paragraphs[0], 13, True, False, Align.CENTER),
                    (right.paragraphs[1], 14, True, False, Align.CENTER),
                    (number, 13, False, False, Align.CENTER), (day, 13, False, True, Align.CENTER),
                    (footer.cell(0, 0).paragraphs[0], 12, True, True, Align.LEFT),
                    (footer.cell(0, 0).paragraphs[1], 11, False, False, Align.LEFT),
                    (footer.cell(0, 1).paragraphs[0], 14, True, False, Align.CENTER),
                ):
                    self.assertEqual(p.alignment, align)
                    self.assertTrue(all((r.font.size.pt, r.bold, r.italic) == (size, bold, italic) for r in p.runs))
                self.assertEqual(right.paragraphs[0].paragraph_format.line_spacing, 1)
                self.assertEqual(left.paragraphs[0].paragraph_format.line_spacing, 1)
                self.assertTrue(all(row._tr.xpath("./w:trPr/w:cantSplit") for row in footer.rows))
                self.assertEqual([p.text for p in footer.cell(0, 1).paragraphs if p.text],
                                 [f"{role} {data['signer_roles'][0]['principal'].upper()}", "KT. TRƯỞNG PHÒNG",
                                  "GIÁM ĐỐC", data["signer_name"]])

    def test_spacing_around_frame_header_and_minutes_recipients(self):
        for kind, sent_up, last_text in (
            ("cong-van", False, "Kính gửi: Ban Cây Xanh"),
            ("to-trinh", True, "- Ban Hoa Đồi."),
            ("to-trinh", False, ""),
            ("quyet-dinh", False, "GIÁM ĐỐC TRUNG TÂM SUỐI MÂY"),
            ("bien-ban", False, ""),
        ):
            data = sample(kind)
            if sent_up:
                data.update(to_superior=True, addressees=["Ban Cây Xanh", "Ban Hoa Đồi"],
                            recipients=["Như trên", *data["recipients"]])
            bai = "QUYẾT ĐỊNH:\n\nĐiều 1. Có hiệu lực." if kind == "quyet-dinh" else "Một đoạn."
            result = self.export(bai, data)
            self.assertEqual(result.code, 0, result.message)
            doc = _docx.Document(io.BytesIO(result.word))
            header, footer = doc.tables
            end = header.rows[-1].cells[0].paragraphs[-1]
            self.assertEqual(end.text, last_text)
            if not last_text:
                self.assertTrue(end._p.xpath("./w:pPr/w:pBdr/w:top"))
            with self.subTest(kind=kind, sent_up=sent_up, position="sau bảng đầu"):
                self.assertEqual(end.paragraph_format.space_after.pt, 12)
            if kind != "cong-van":
                title = header.rows[2].cells[0].paragraphs[0]
                with self.subTest(kind=kind, position="trước tên loại"):
                    self.assertEqual(title.paragraph_format.space_before.pt, 12)
            recipients = footer.rows[-1].cells[0].paragraphs[0]
            self.assertEqual(recipients.text, "Nơi nhận:")
            with self.subTest(kind=kind, position="trước nơi nhận"):
                self.assertEqual(recipients.paragraph_format.space_before.pt, 12 if kind == "bien-ban" else 0)

    def test_minutes_signer_names_share_one_row(self):
        for title in ("Chủ tọa", "Trưởng phòng Kho và Quản lý tư liệu lưu trữ khu vực Suối Mây"):
            with self.subTest(title=title):
                result = self.export("Một đoạn.", dict(sample("bien-ban"), signer_title=title))
                self.assertEqual(result.code, 0, result.message)
                footer = _docx.Document(io.BytesIO(result.word)).tables[1]
                names = [[p for p in cell.paragraphs] for cell in footer.rows[1].cells]
                self.assertEqual([[p.text for p in cell] for cell in names], [["Lâm Minh Vân"], ["Mai Thanh Trúc"]])
                self.assertEqual({cell[0].paragraph_format.space_before.pt for cell in names}, {60})
                self.assertTrue(all(p.paragraph_format.keep_with_next
                                    for row in footer.rows[:2] for cell in row.cells for p in cell.paragraphs))

    def test_minutes_two_level_signature_and_missing_names_keep_rows(self):
        roles = [dict(authority="TM.", principal="Hội đồng"), dict(authority="KT.", principal="Trưởng ban")]
        full = dict(sample("bien-ban"), signer_roles=roles)
        for missing, expected in ((None, ["Lâm Minh Vân", "Mai Thanh Trúc"]),
                                  ("recorder_name", [None, "Mai Thanh Trúc"]), ("signer_name", ["Lâm Minh Vân", None])):
            with self.subTest(missing=missing):
                result = self.export("Một đoạn.", {key: value for key, value in full.items() if key != missing})
                self.assertEqual(result.code, 0, result.message)
                rows = _docx.Document(io.BytesIO(result.word)).tables[1].rows
                self.assertEqual(len(rows), 3)
                self.assertEqual([p.text for p in rows[0].cells[0].paragraphs], ["THƯ KÝ"])
                self.assertEqual([p.text for p in rows[0].cells[1].paragraphs],
                                 ["CHỦ TỌA", "TM. HỘI ĐỒNG", "KT. TRƯỞNG BAN"])
                for cell, name in zip(rows[1].cells, expected):
                    text, = [p.text for p in cell.paragraphs]
                    self.assertTrue(text.startswith("[CẦN ĐIỀN:") if name is None else text == name, text)
                self.assertTrue(all(row._tr.xpath("./w:trPr/w:cantSplit") for row in rows))
                self.assertTrue(all(p.paragraph_format.keep_with_next
                                    for row in rows[:2] for cell in row.cells for p in cell.paragraphs))

    def test_submission_to_one_superior_has_no_final_period(self):
        data = dict(sample("to-trinh"), to_superior=True, addressees=["Ban Cây Xanh"],
                    recipients=["Như trên", "Lưu: VT, HC (02)"])
        result = self.export("Một đoạn.", data)
        self.assertEqual(result.code, 0, result.message)
        header = _docx.Document(io.BytesIO(result.word)).tables[0]
        self.assertEqual(header.rows[-1].cells[0].paragraphs[-1].text, "Kính gửi: Ban Cây Xanh")

    def test_frame_cli_failure_order_and_preview_warnings(self):
        data = sample()
        for options, bai, value, message, reads in (
            ({"layout": "default"}, "Nội dung.", data, "--layout nd30", 0),
            ({}, "Nội dung.", None, "--layout-data", 1),
            ({}, "Nội dung.", b"{", "JSON", 1),
            ({}, "Nội dung.\n\n> Kính gửi: Sở A", data, "dòng 3", 1),
            ({}, "Nội dung.", sample("quyet-dinh"), "QUYẾT ĐỊNH:", 1),
            ({"review": True}, "Nội dung.", dict(data, recipients=[]), "recipients", 1),
            ({"review": True}, "Nội dung.\n\nSố: 05", data, "dòng 3", 1),
        ):
            with self.subTest(options=options, message=message):
                result = self.export(bai, value, **options)
                self.assertEqual(result.code, 2, result.message)
                self.assertIn(message, result.message)
                self.assertIsNone(result.word)
                self.assertEqual(result.reads, reads)
        for bai, applies in (("", "mandatory"), ("Một đoạn.", "voluntary")):
            with self.subTest(bai=bai):
                result = self.export(bai, dict(data, applies=applies, recipients=["Ban Cây Xanh"]))
                self.assertEqual(result.code, 0, result.message)
                doc = _docx.Document(io.BytesIO(result.word))
                if bai:
                    self.assertTrue(doc.paragraphs[0].paragraph_format.keep_with_next)
                    self.assertIn("Như trên", result.message)
                else:
                    self.assertEqual([p.text for p in doc.paragraphs], [""])
                    self.assertIn("[CẦN ĐIỀN: Như trên]", doc.tables[1].cell(0, 0).text)

    def test_decision_format_and_stars_in_both_nd30_modes(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH as Align

        layout_tests = LayoutTests()
        for heading, printed in (("QUYẾT ĐỊNH:", "QUYẾT ĐỊNH:"), ("**QUYẾT ĐỊNH**:", "QUYẾT ĐỊNH:"),
                                 ("## QUYẾT ĐỊNH:", "QUYẾT ĐỊNH:"), ("QUYẾT\nĐỊNH:", "QUYẾT ĐỊNH:"),
                                 ("QUYẾT  ĐỊNH:", "QUYẾT  ĐỊNH:"), ("**QUYẾT\u00a0ĐỊNH:**", "QUYẾT\u00a0ĐỊNH:")):
            bai = ("Căn cứ ghi chú độc lập.\n\nLời mở.\n\nCăn cứ quy chế;\ntrong nội bộ.\n\n"
                   f"Theo đề nghị của tổ thư ký.\n\n{heading}\n\nĐiều **1.** Mức 2 * 3.\n"
                   "3. Khoản đầu.\n5. Khoản khác.\n\nĐiều 2. Hiệu lực.\n1. Khoản đầu.\n\n*1.* Giữ nguyên.")
            for framed in (False, True):
                with self.subTest(heading=heading, framed=framed):
                    if framed:
                        result = self.export(bai, sample("quyet-dinh"))
                        code, message, word = result.code, result.message, result.word
                    else:
                        code, message, word, _ = layout_tests.xem_truoc(bai, "nd30")
                    self.assertEqual(code, 0, message)
                    doc = _docx.Document(io.BytesIO(word))
                    rows = chu_va_nhan_word(doc)
                    self.assertEqual(rows[:6], [
                        ("Căn cứ ghi chú độc lập.", "", ""), ("Lời mở.", "", ""),
                        ("Căn cứ quy chế; trong nội bộ.", "", "Căn cứ quy chế; trong nội bộ."),
                        ("Theo đề nghị của tổ thư ký.", "", "Theo đề nghị của tổ thư ký."),
                        (printed, printed, ""), ("Điều 1. Mức 2 * 3.", "Điều 1.", ""),
                    ])
                    self.assertEqual(doc.paragraphs[4].alignment, Align.CENTER)
                    self.assertAlmostEqual(doc.paragraphs[5].paragraph_format.first_line_indent.mm, 12.7)
                    self.assertEqual([p.text for p in doc.paragraphs[6:11]],
                                     ["3. Khoản đầu.", "5. Khoản khác.", "Điều 2. Hiệu lực.",
                                      "1. Khoản đầu.", "*1.* Giữ nguyên."])
        for bai, line, fix in (("Lời đầu.\nQUYẾT ĐỊNH:", 2, "dòng trống"),
                               ("*QUYẾT ĐỊNH:*\n\nĐiều 1. A", 1, "bỏ dấu sao"),
                               ("QUYẾT ĐỊNH:\n\nĐiều 1.* A", 3, "bỏ dấu sao"),
                               ("*Căn cứ quy chế;*\n\nQUYẾT ĐỊNH:", 1, "bỏ dấu sao"),
                               ("*Theo đề nghị của tổ;\n\nQUYẾT ĐỊNH:", 1, "bỏ dấu sao")):
            with self.subTest(bai=bai):
                result = self.export(bai, sample("quyet-dinh"))
                for code, message in (layout_tests.xem_truoc(bai, "nd30")[:2], (result.code, result.message)):
                    self.assertEqual(code, 2, message)
                    self.assertIn(f"dòng {line}", message)
                    self.assertIn(fix, message)

        code, message, word, _ = layout_tests.xem_truoc("Căn cứ quy chế;\n\n* QUYẾT ĐỊNH:", "nd30")
        self.assertEqual(code, 0, message)
        doc = _docx.Document(io.BytesIO(word))
        self.assertEqual(chu_va_nhan_word(doc), [("Căn cứ quy chế;", "", ""), ("- QUYẾT ĐỊNH:", "", "")])
        self.assertNotEqual(doc.paragraphs[1].alignment, Align.CENTER)

    def test_unframed_xml_matches_tk7(self):
        bai = "# Ghi chú\n\nMột đoạn có **chữ đậm** và dấu * nguyên.\n\n3. Khoản đầu\na) Điểm giữ nguyên.\n"
        for layout, want in (
            ("default", ("1be40ed04b99fab85cde95093547a2fc6a1f294226a777e9788f1ddb21b6326b",
                         "dbf0ecd0f304f2f72f09807f165d99c9fc6933c2f9563be0fd7880ef7b633d6b")),
            ("nd30", ("e850facd1cc1a5b81365a4a3f9d60703336dfab5278f7370baf295e7a18185c1",
                      "ce09fa9a8568142df796c475c4b4d60cf99fa2d0dd58d39ec0731d51c664ac57")),
        ):
            with self.subTest(layout=layout), io.BytesIO() as buffer:
                XD.dung_tai_lieu(XD.phan_tich_markdown(bai, layout=layout), layout=layout).save(buffer)
                with ZipFile(buffer) as doc:
                    self.assertEqual(tuple(hashlib.sha256(doc.read(name)).hexdigest()
                                           for name in ("word/document.xml", "word/styles.xml")), want)

    def test_duplicate_scan_reads_printable_blocks_and_preserves_prose(self):
        data = dict(sample(), addressees=["Phòng Kế hoạch", "Phòng Kỹ thuật nội bộ", "Phòng Điều phối"])
        for bai, diagnostic in (
            ("Nội dung.\n\nKính\ngửi: **Sở A**.", "dòng 3.*addressees"),
            ("\ufeffKính gửi: Sở A", "dòng 1.*addressees"),
            ("\ufeff**Kính gửi:** Sở A", "dòng 1.*addressees"),
            ("Nội dung.\n\n- Phòng Kế hoạch;\n- Phòng Kỹ thuật\n  nội bộ;\n- Phòng Điều phối.", "dòng 3.*addressees"),
            ("Nội dung.\n\n- Lưu:\n  VT, HC (02).", "dòng 3.*recipients"),
            ("Nội dung.\n\n- Như\n  trên;\n- Lưu: VT, HC (02).", "dòng 3.*recipients"),
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, data)
                self.assertEqual(result.code, 2, result.message)
                self.assertRegex(result.message, diagnostic)
        bai = ("Nơi nhận Công văn số 05 là Phòng Kế hoạch.\n\nNơi nhận hàng tại kho.\n\n"
               "Các đơn vị phối hợp gồm:\n- Phòng Kế hoạch;\n- Phòng Kỹ thuật.")
        result = self.export(bai, data)
        self.assertEqual(result.code, 0, result.message)
        result = self.export("\ufeffNội dung.", data)
        self.assertEqual(result.code, 0, result.message)
        self.assertEqual(_docx.Document(io.BytesIO(result.word)).paragraphs[0].text, "Nội dung.")

    def test_framed_bom_is_removed_once_before_the_parser_and_word_check(self):
        data = dict(sample(), addressees=["Phòng Kế hoạch", "Phòng Kỹ thuật"])
        for bai, diagnostic in (
            ("\ufeff- Phòng Kế\n  hoạch;\n- Phòng Kỹ thuật.", "dòng 1.*addressees"),
            ("\ufeff- Kính\ngửi: Ban Cây Xanh.", "dòng 1.*addressees"),
            ("\ufeff---\nTiêu đề: Mẫu\n---\nMột câu.", "phần khai đầu tệp sai tại dòng 2"),
            ("\ufeff---\ntitle: Mẫu\n---\nSố: 05/SM-VT", "dòng 4.*number"),
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, data, review=bai.startswith("\ufeff-"))
                self.assertEqual(result.code, 2, result.message)
                self.assertRegex(result.message, diagnostic)
        for bai, printed in (("\ufeff---\ntitle: Mẫu\n  Số: 05/SM-VT\n---\nMột câu.", "Một câu."),
                             ("\ufeffMột câu.", "Một câu.")):
            with self.subTest(bai=bai):
                result = self.export(bai, data)
                self.assertEqual(result.code, 0, result.message)
                self.assertEqual(_docx.Document(io.BytesIO(result.word)).paragraphs[0].text, printed)
        code, message, word, _ = LayoutTests().xem_truoc("\ufeffMột câu.", "nd30")
        self.assertEqual(code, 0, message)
        self.assertEqual(_docx.Document(io.BytesIO(word)).paragraphs[0].text, "\ufeffMột câu.")

    def test_preview_rejects_invisible_characters_in_framed_body(self):
        for char in ("\ufeff", "\u200b", "\u202e", "\u2028", "\u2029", "\x85"):
            with self.subTest(char=ord(char)):
                result = self.export("\ufeffSố: 05/SM-" + char + "VT", sample())
                self.assertEqual(2, result.code, result.message)
                self.assertIn(f"dòng 1 có ký tự U+{ord(char):04X}", result.message)
                self.assertIn("xóa", result.message)

    def test_duplicate_groups_use_one_key_and_preserve_named_list_members(self):
        data = dict(sample(), signer_name="Trần Thị Mẫu")
        for bai, khung, diagnostic in (
            ("Chủ toạ", dict(sample("bien-ban"), signer_title="Chủ tọa"), "dòng 1.*signer_title"),
            ("Kế hoạch\n5*", dict(sample("to-trinh"), subject="Kế hoạch 5*"), "dòng 1.*subject"),
            ("# **Uỷ\u00a0ban  Hoà Khoẻ**", dict(data, org="Ủy ban Hòa Khỏe"), "dòng 1.*org"),
            ("- Uỷ ban;\n- Tổ\n  Hoà Bình.", dict(data, addressees=["Ủy ban", "Tổ Hòa Bình"]), "dòng 1.*addressees"),
            ("GIÁM ĐỐC\nTrần Thị Mẫu", data, "dòng 1.*signer_title"),
            ("Nơi nhận như\ntrên", data, "dòng 1.*recipients"),
            ("1. Kính gửi: Phòng Kế hoạch.", data, "dòng 1.*addressees"),
            ("1. Lưu: VT; HC (02).", data, "dòng 1.*recipients"),
            ("- Lưu: VT - HC (02).", data, "dòng 1.*recipients"),
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, khung)
                self.assertEqual(result.code, 2, result.message)
                self.assertRegex(result.message, diagnostic)
        for bai in (
            "Thành phần dự họp:\n1. Trần Thị Mẫu\n2. Giám đốc\n3. Trung tâm Suối Mây",
            "Thành phần dự họp:\n1. Đại diện là\n   Trần Thị Mẫu",
            "1. Nơi nhận Công văn số 05 là\nPhòng Kế hoạch.",
            "1. Kính gửi lời cảm ơn tới các đơn vị\nđã phối hợp.",
            "Nơi nhận Công văn số 05 là\nPhòng Kế hoạch.",
            "Kính gửi lời cảm ơn tới các đơn vị\nđã phối hợp.",
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, data)
                self.assertEqual(result.code, 0, result.message)

    def test_weak_duplicate_inside_sentence_warns_in_order_and_keeps_body(self):
        for bai, printed, hints in (
            ("Chuyển văn bản về\nTrung tâm Suối Mây\nđể tổng hợp.",
             "Chuyển văn bản về Trung tâm Suối Mây để tổng hợp.", [(2, "org (cơ quan ban hành)")]),
            ("Giám đốc\nchịu trách nhiệm thi hành văn bản này.",
             "Giám đốc chịu trách nhiệm thi hành văn bản này.", [(1, "signer_title (chức vụ người ký)")]),
            ("Biên bản\nđược lập thành hai bản có giá trị như nhau.",
             "Biên bản được lập thành hai bản có giá trị như nhau.", [(1, "document_type (loại văn bản)")]),
            ("Xin cảm ơn\nGIÁM ĐỐC\nMai Thanh Trúc", "Xin cảm ơn GIÁM ĐỐC Mai Thanh Trúc",
             [(2, "signer_title (chức vụ người ký)"), (3, "signer_name (họ tên người ký)")]),
            ("**Nội dung trước.**\n**Giám đốc**\n**chịu trách nhiệm.**",
             "Nội dung trước. Giám đốc chịu trách nhiệm.", [(2, "signer_title (chức vụ người ký)")]),
        ):
            expected = [f"Nhắc: dòng {line} của thân bài giống ô {field} mà khung đã in. "
                        "Nếu là chép thừa thì bỏ dòng này" for line, field in hints]
            for review in (False, True):
                with self.subTest(bai=bai, review=review):
                    result = self.export(bai, sample(), review=review)
                    self.assertEqual(result.code, 0, result.message)
                    self.assertEqual([line for line in result.message.splitlines() if line.startswith("Nhắc:")], expected)
                    if review:
                        self.assertIn("Hồ sơ nội bộ", result.message)
                    doc = _docx.Document(io.BytesIO(result.word))
                    self.assertEqual([p.text for p in doc.paragraphs], [printed, ""])

    def test_duplicate_rejection_overrides_sentence_warnings(self):
        data = sample()
        for bai, khung, diagnostic in (
            ("**GIÁM ĐỐC**", data, "dòng 1.*signer_title"),
            ("GIÁM ĐỐC\nMai Thanh Trúc", data, "dòng 1.*signer_title"),
            ("Trân trọng.\nGIÁM ĐỐC\nMai Thanh Trúc", data, "dòng 2.*signer_title"),
            ("**Trân trọng!**\nGIÁM ĐỐC\nMai Thanh Trúc", data, "dòng 2.*signer_title"),
            ("Kế hoạch\n5*", dict(sample("to-trinh"), subject="Kế hoạch 5*"), "dòng 1.*subject"),
            ("Giám đốc\nchịu trách nhiệm.", dict(data, subject="Giám đốc chịu trách nhiệm."), "dòng 1.*subject"),
            ("Chuyển văn bản về\nTrung tâm Suối Mây\nđể tổng hợp.\n\nKính gửi: Sở A.\n\n**GIÁM ĐỐC**",
             data, "dòng 5.*addressees"),
        ):
            for review in (False, True):
                with self.subTest(bai=bai, review=review):
                    result = self.export(bai, khung, review=review)
                    self.assertEqual(result.code, 2, result.message)
                    self.assertRegex(result.message, diagnostic)
                    self.assertNotIn("Nhắc:", result.message)

    def test_sentence_warnings_only_for_framed_weak_duplicates_outside_lists(self):
        for bai in ("Thành phần dự họp:\n1. Đại diện là\n   Mai Thanh Trúc\n2. Giám đốc", "Nội dung sinh hoạt."):
            with self.subTest(bai=bai):
                result = self.export(bai, sample())
                self.assertEqual(result.code, 0, result.message)
                self.assertNotIn("Nhắc:", result.message)
        bai = "Giám đốc\nchịu trách nhiệm thi hành văn bản này."
        for layout in ("default", "nd30"):
            with self.subTest(layout=layout):
                code, message, word, _ = LayoutTests().xem_truoc(bai, layout)
                self.assertEqual(code, 0, message)
                self.assertNotIn("Nhắc:", message)
                doc = _docx.Document(io.BytesIO(word))
                self.assertEqual([p.text for p in doc.paragraphs], [bai.replace("\n", " ")])

    def test_duplicate_scan_uses_published_block_structure_and_strong_error_fallback(self):
        data = sample()
        for bai, diagnostic in (
            ("** GIÁM ĐỐC **\nVăn phòng", "dòng 1.*signer_title"),
            ("Giám đốc\nchịu trách nhiệm.\n\nKính gửi: A\n\n** Điều 1. ** A", "dòng 4.*addressees"),
            ("Giám đốc\nchịu trách nhiệm.\n\n1. Kính gửi: A\n\n** Điều 1. ** A", "dòng 4.*addressees"),
            ("Giám đốc\nchịu trách nhiệm.\n\nNơi nhận như trên\n\n** Điều 1. ** A", "dòng 6.*bỏ dấu sao"),
            ("---\nTiêu đề: Mẫu\n---\nMột câu.", "phần khai đầu tệp sai tại dòng 2"),
        ):
            for review in (False, True):
                with self.subTest(bai=bai, review=review):
                    result = self.export(bai, data, review=review)
                    self.assertEqual(result.code, 2, result.message)
                    self.assertRegex(result.message, diagnostic)
                    self.assertNotIn("Nhắc:", result.message)
        bai = "Đề nghị\n** Giám đốc **\nchịu trách nhiệm."
        result = self.export(bai, data)
        self.assertEqual(result.code, 0, result.message)
        self.assertEqual([line for line in result.message.splitlines() if line.startswith("Nhắc:")], [
            "Nhắc: dòng 2 của thân bài giống ô signer_title (chức vụ người ký) mà khung đã in. "
            "Nếu là chép thừa thì bỏ dòng này",
        ])
        doc = _docx.Document(io.BytesIO(result.word))
        self.assertEqual(doc.paragraphs[0].text, bai.replace("\n", " "))

    def test_decision_text_inside_list_is_not_a_merged_heading(self):
        for marker in ("*", "-", "+", "1."):
            bai = f"{marker} QUYẾT ĐỊNH:\n  áp dụng từ hôm nay."
            for framed in (False, True):
                with self.subTest(marker=marker, framed=framed):
                    if framed:
                        result = self.export(bai, sample())
                        code, message, word = result.code, result.message, result.word
                    else:
                        code, message, word, _ = LayoutTests().xem_truoc(bai, "nd30")
                    self.assertEqual(code, 0, message)
                    doc = _docx.Document(io.BytesIO(word))
                    printed_marker = "-" if marker == "*" else marker
                    self.assertEqual(chu_va_nhan_word(doc)[0], (f"{printed_marker} QUYẾT ĐỊNH: áp dụng từ hôm nay.", "", ""))

    def test_article_stars_use_list_structure_before_checking_text(self):
        for bai, printed, bold in (("* Điều 1. Phạm vi áp dụng", "- Điều 1. Phạm vi áp dụng", ""),
                                   ("* **Điều 1.** Phạm vi", "- Điều 1. Phạm vi", "Điều 1."),
                                   ("- Điều 1. Phạm vi", "- Điều 1. Phạm vi", "")):
            for tail in ("", "\n  áp dụng từ hôm nay."):
                for framed in (False, True):
                    with self.subTest(bai=bai, tail=tail, framed=framed):
                        code, message, word = self.export_nd30_with_optional_frame(bai + tail, framed)
                        self.assertEqual(code, 0, message)
                        doc = _docx.Document(io.BytesIO(word))
                        self.assertEqual(chu_va_nhan_word(doc)[0], (printed + tail.replace("\n  ", " "), bold, ""))
        for bai in ("*Điều 1.* A", "** Điều 1. ** A", "** QUYẾT ĐỊNH: **",
                    "# *Điều 1.* A", "## ** Điều 1. ** A", "## ** QUYẾT ĐỊNH: **", "*# Mục*", "**# Mục**"):
            for framed in (False, True):
                with self.subTest(bai=bai, framed=framed):
                    code, message, _ = self.export_nd30_with_optional_frame("Nội dung.\n\n" + bai, framed)
                    self.assertEqual(code, 2, message)
                    self.assertIn("dòng 3", message)

    def export_nd30_with_optional_frame(self, bai, framed):
        if framed:
            result = self.export(bai, sample())
            return result.code, result.message, result.word
        return LayoutTests().xem_truoc(bai, "nd30")[:3]

    def test_empty_comparison_keys_do_not_match_blank_lines_or_shorten_lists(self):
        data = dict(sample(), subject="*", addressees=["*", "Ban A", "Ban B"])
        for bai in ("Nội dung.\n", "Nội dung.\n\n- Ban A;\n- Ban B.",
                    "Nội dung.\n\n- *\n- Ban A;\n- Ban B."):
            with self.subTest(bai=bai):
                result = self.export(bai, data)
                self.assertEqual(result.code, 0, result.message)
                self.assertNotIn("Nhắc:", result.message)

    def test_framed_chair_keeps_literal_marks_and_tone_placement(self):
        data = dict(sample("bien-ban"), signer_title="#> Chủ toạ*")
        result = self.export("Nội dung.", data)
        self.assertEqual(result.code, 0, result.message)
        doc = _docx.Document(io.BytesIO(result.word))
        self.assertEqual(doc.tables[1].cell(0, 1).text.splitlines()[0], "#> CHỦ TOẠ*")

    def test_number_date_and_archive_distinguish_frame_from_prose(self):
        data = dict(sample(), place="Bà Rịa - Vũng Tàu", symbol="SM–VT")
        unusual = dict(data, number="12", symbol="3A", place="Bà Rịa & Vũng Tàu")
        for bai, khung, field in (
            ("Bà Rịa - Vũng Tàu, ngày 01 tháng 02 năm 2026", data, "date"),
            ("Số: 05/SM–VT", data, "number"), ("- Số 05/SM–VT", data, "number"),
            ("Số 12/3A", unusual, "number"), ("1. Số\n   12/3A", unusual, "number"),
            ("Bà Rịa & Vũng Tàu, ngày 01 tháng 02 năm 2026", unusual, "date"),
            ("- Bà Rịa & Vũng Tàu,\n  ngày 01 tháng 02 năm 2026", unusual, "date"),
            ("Số 05/SM-VT", data, "number"), ("Số: 12/3", data, "number"),
            ("Số 12/3A/Tổ-1", data, "number"),
            ("- Lưu: VT02", data, "recipients"), ("Lưu: VTHC", data, "recipients"),
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, khung)
                self.assertEqual(result.code, 2, result.message)
                self.assertRegex(result.message, rf"dòng 1.*{field}")
        for bai in (
            "Cuộc họp tại Hà Nội, ngày 01 tháng 02 năm 2026 theo kế hoạch.",
            "Địa điểm họp:\nSố 12/3\nđường Hoa Mai, phường An Bình.", "- Số 12/3", "Số 12/3A",
            "Số 12/Tổ-1/3A", "Lưu: Vật tư tại kho.",
        ):
            with self.subTest(bai=bai):
                result = self.export(bai, data)
                self.assertEqual(result.code, 0, result.message)

    def test_incorrect_printed_decision_heading_or_article_is_refused(self):
        for bai, line, hint in (("## ** QUYẾT ĐỊNH: **", 1, "**QUYẾT ĐỊNH:**"),
                                ("QUYẾT ĐỊNH:\n\n** Điều 1. ** Hiệu lực", 3, "bỏ dấu sao")):
            with self.subTest(bai=bai):
                result = self.export(bai, sample("quyet-dinh"))
                self.assertEqual(result.code, 2, result.message)
                if line is not None:
                    self.assertIn(f"dòng {line}", result.message)
                self.assertIn(hint, result.message)

    def test_preview_never_records_delivery_or_accepts_old_delivery_provenance(self):
        data = sample()
        for review in (False, ""):
            with self.subTest(review=review):
                result = self.export("Một đoạn.", data, project=True, review=review)
                self.assertEqual(result.code, 0, result.message)
        for field in ("document", "layout"):
            for origin in ({}, {"origin": {"human_pct": 100}}, {"writing_mode": "author-only"}):
                with self.subTest(field=field, origin=origin):
                    result = self.export("Một đoạn.", data, provenance={**origin, field: {}}, project=True)
                    self.assertEqual(result.code, 2, result.message)
                    self.assertIn(field, result.message)
        result = self.export("Một đoạn.", dict(data, org="Tên \uffff thử"))
        self.assertEqual(result.code, 2, result.message)
        self.assertIn("org", result.message)

    def test_does_not_write_if_readback_changes_frame_or_body(self):
        save = _docx.document.Document.save
        for part, message in (("frame", "Chữ hai bảng Word lệch"), ("body", "dòng 1"),
                              ("tail", "đoạn rỗng cuối tệp")):
            def corrupt(doc, target):
                if part == "frame":
                    doc.tables[0].cell(0, 0).paragraphs[0].text = "Tên khác"
                else:
                    doc.paragraphs[0 if part == "body" else -1].text = "Chữ khác"
                save(doc, target)

            with self.subTest(part=part), patch.object(_docx.document.Document, "save", corrupt):
                result = self.export("Một đoạn.", sample())
                self.assertEqual(result.code, 2, result.message)
                self.assertIn(message, result.message)
                self.assertIsNone(result.word)


@unittest.skipUnless(CO_DOCX, "cần python-docx (thư viện tuỳ chọn)")
class ChayThatTests(unittest.TestCase):
    def test_xuat_ra_file_that_va_chep_sidecar_provenance(self):
        with tempfile.TemporaryDirectory() as tam:
            tam = Path(tam)
            nguon = tam / "polished.md"
            nguon.write_text(MAU, encoding="utf-8")
            sidecar = tam / "polished.provenance.json"
            sidecar.write_text('{"stylometric_polish": true}\n', encoding="utf-8")

            dich = XD.xuat(nguon, tam / "ban-giao", provenance=sidecar)

            self.assertTrue(dich.is_file(), "không ghi được file docx")
            self.assertEqual(dich.name, "polished.docx")
            self.assertGreater(dich.stat().st_size, 0)
            self.assertTrue(
                (dich.parent / "polished.provenance.json").is_file(),
                "sidecar provenance phải nằm CẠNH bản giao, không ở lại thư mục ca",
            )

    def test_loi_nhac_thieu_sidecar_khong_xui_tao_file_cho_bai_ngoai(self):
        with tempfile.TemporaryDirectory() as tam:
            tam = Path(tam)
            nguon = tam / "bai.md"
            nguon.write_text(MAU, encoding="utf-8")
            ra = io.StringIO()
            with contextlib.redirect_stdout(ra):
                self.assertEqual(0, XD.main([str(nguon), "--out", str(tam / "giao" / "bai.docx")]))
            self.assertIn("Bài ngoài không có `draft.meta.json` thì không tạo file này; "
                          "hãy nói rõ bài đã qua biên tập máy.", ra.getvalue())


class PreviewProvenanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.sidecar = self.folder / "preview.provenance.json"

    def preview_sidecar(self, payload):
        self.sidecar.write_bytes(payload)
        return XD._provenance_xem_truoc(self.sidecar)

    def test_preview_provenance_rejects_unreadable_or_ambiguous_json(self):
        for payload in (
            b'{"origin":{},}', b'[]', b'null', b'"sample"', b'\xff',
            b'{"origin":{"human_pct":40,"human_pct":100}}',
            b'{"origin":{"human_pct":100,"human_pct":40}}',
            b'{"origin":{"human_pct":100},"origin":{"human_pct":40}}',
            b'\xef\xbb\xbf{"origin":{"human_pct":100,"human_pct":40}}',
            b'\xef\xbb\xbf{"origin":{"human_pct":"100 %"}}',
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(self.preview_sidecar(payload))

    def test_preview_provenance_rejects_an_invalid_origin_or_missing_human_share(self):
        for payload in (
            b'{"origin":null}', b'{"origin":[]}', b'{"origin":false}',
            b'{"origin":"sample"}', b'{"origin":{"machine_pct":10}}',
            b'{"origin":{"machine_edited_pct":10}}',
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(self.preview_sidecar(payload))

    def test_preview_provenance_validates_each_share_as_a_finite_number_in_range(self):
        values = ("100.0%", "100 %", "100", True, None, float("nan"), float("inf"), -float("inf"), -1, 101)
        for key in ("machine_pct", "machine_edited_pct", "human_pct"):
            for value in values:
                with self.subTest(key=key, value=value):
                    origin = {"human_pct": 40, key: value}
                    payload = json.dumps({"origin": origin}).encode("utf-8")
                    self.assertIsNone(self.preview_sidecar(payload))
        self.assertIsNone(self.preview_sidecar(b'{"origin":{"human_pct":-1e-999}}'))

    def test_preview_provenance_rejects_author_only_or_an_entirely_human_share(self):
        for payload in (
            b'{"writing_mode":"author-only"}', b'{"writing_mode":"author-only","origin":{"human_pct":40}}',
            b'{"origin":{"human_pct":100}}', b'{"origin":{"human_pct":100.0}}',
            b'\xef\xbb\xbf{"origin":{"human_pct":100}}',
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(self.preview_sidecar(payload))

    def test_preview_provenance_preserves_eligible_bytes_including_a_bom(self):
        for payload in (
            b'{"stylometric_polish": true}\r\n', b'{"origin":{}}',
            b'{"origin":{"human_pct":0}}',
            b'{"origin":{"human_pct":99.99999999999999999999}}',
            b'\xef\xbb\xbf{ "origin": { "machine_pct": 20, "machine_edited_pct": 10, "human_pct": 70 } }\r\n',
        ):
            with self.subTest(payload=payload):
                self.assertEqual(payload, self.preview_sidecar(payload))

    @unittest.skipUnless(CO_DOCX, "cần python-docx để xuất Word")
    def test_preview_provenance_cli_writes_word_and_explains_each_omission(self):
        source = self.folder / "mau.md"
        source.write_text("# Mẫu", encoding="utf-8")
        cases = (
            (b'{"private_text":"NO_PRINT_THIS",}', "JSON hợp lệ"),
            (b'[]', "đối tượng JSON"),
            (b'{"private_text":1,"private_text":2}', "khóa lặp"),
            (b'{"origin":null}', "phần nguồn gốc"),
            (b'{"origin":{"human_pct":true}}', "tỷ lệ nguồn gốc"),
            (b'{"origin":{"human_pct":NaN}}', "không hữu hạn"),
            (b'{"origin":{"machine_pct":10}}', "thiếu tỷ lệ câu do người viết"),
            (b'{"origin":{"human_pct":100}}', "toàn bộ câu do người viết"),
            (b'{"writing_mode":"author-only"}', "toàn bộ câu do người viết"),
        )
        for case_id, (payload, reason) in enumerate(cases):
            with self.subTest(reason=reason):
                self.sidecar.write_bytes(payload)
                target = self.folder / f"mau-{case_id}.docx"
                message = io.StringIO()
                with contextlib.redirect_stdout(message), contextlib.redirect_stderr(message):
                    result = XD.main([str(source), "--out", str(target), "--provenance", str(self.sidecar)])
                self.assertEqual(0, result, message.getvalue())
                self.assertTrue(target.is_file())
                self.assertFalse(target.with_suffix(".provenance.json").exists())
                self.assertIn(reason, message.getvalue())
                self.assertEqual(1, sum("bỏ hồ sơ" in line.lower() for line in message.getvalue().splitlines()))
                self.assertNotIn("NO_PRINT_THIS", message.getvalue())


    def test_cli_missing_provenance_refuses_before_writing(self):
        source = self.folder / "mau.md"
        source.write_text("# Mẫu", encoding="utf-8")
        for mode, extra in (
            ("preview", []),
            ("review", ["--review", str(self.folder / "review-manifest.json")]),
        ):
            with self.subTest(mode=mode):
                target = self.folder / mode / "mau.docx"
                error = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(error):
                    result = XD.main([str(source), "--out", str(target),
                                      "--provenance", str(self.sidecar), *extra])
                self.assertEqual(XD.EXIT_LOI, result, error.getvalue())
                self.assertIn("Không thấy sidecar provenance", error.getvalue())
                self.assertFalse(target.parent.exists())



    @unittest.skipUnless(CO_DOCX, "cần python-docx để phát hiện đường xuất nhầm")
    def test_missing_provenance_aborts_xuat_and_giao_before_writing(self):
        source = self.folder / "mau.md"
        source.write_text("# Mẫu", encoding="utf-8")
        for exporter in (XD.xuat, XD.giao):
            with self.subTest(exporter=exporter.__name__):
                target = self.folder / exporter.__name__ / "mau.docx"
                with self.assertRaises(FileNotFoundError):
                    exporter(source, target, provenance=self.sidecar)
                self.assertFalse(target.parent.exists())

    @unittest.skipUnless(CO_DOCX, "cần python-docx để phát hiện đường xuất nhầm")
    def test_cli_unreadable_provenance_refuses_before_writing(self):
        source = self.folder / "mau.md"
        source.write_text("# Mẫu", encoding="utf-8")
        self.sidecar.write_text("{}", encoding="utf-8")
        target = self.folder / "preview" / "mau.docx"
        read_bytes = Path.read_bytes

        def read(file):
            if file == self.sidecar:
                raise PermissionError(errno.EACCES, "Permission denied")
            return read_bytes(file)

        error = io.StringIO()
        with patch.object(Path, "read_bytes", read):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(error):
                result = XD.main([str(source), "--out", str(target), "--provenance", str(self.sidecar)])
        self.assertEqual(XD.EXIT_LOI, result, error.getvalue())
        self.assertIn("Không đọc được hồ sơ nguồn gốc", error.getvalue())
        self.assertEqual(1, len(error.getvalue().splitlines()))
        self.assertFalse(target.parent.exists())

if __name__ == "__main__":
    unittest.main()
