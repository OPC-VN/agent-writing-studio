#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_docx.py — Markdown ➜ .docx theo quy cách văn bản tiếng Việt.

VÌ SAO CÓ FILE NÀY. Studio làm việc bằng Markdown, nhưng **bản giao cho người đọc mặc định là
`.docx`**: giảng viên, biên tập viên và người quản lý nhận bài bằng Word, không bằng `.md`. Harness
trên máy đọc được docx (markitdown/pandoc) nhưng **không tạo được docx đúng quy cách Việt** — nên
phần tạo nằm ở đây, cạnh các script khác của studio.

Mọi bản dùng khổ A4 dọc. Kiểu mặc định dùng Times New Roman 13pt · giãn dòng 1,5 · lề trên/dưới
2cm, trái 3cm, phải 2cm · heading đậm cỡ 16/15/14. Chọn `--layout nd30` để dùng kiểu chữ và số trang
theo Nghị định 30; thân bài giữ nguyên số khoản và ký hiệu điểm.

Cách chạy:

    python export_docx.py bai.md --out "C:/thu-muc-du-an"
    python export_docx.py bai.md --out "C:/thu-muc/ten-ban-giao.docx" --provenance ca/polished.provenance.json
    python export_docx.py bai.md --provenance ca/polished.provenance.json      # không --out → ô exports

`--out` nhận **thư mục** (đặt tên file theo tên file nguồn) hoặc **đường dẫn `.docx`** cụ thể.

GIAO CHỈ VÀO HAI CHỖ (0.5.0). Có `--out` → thư mục dự án đó: docx + sidecar, và **một dòng
`DELIVERY`** nối vào `PROJECT.md` của thư mục đó (studio, ngày, file, sha256, mã phòng `NN.MM` khi
đường nằm dưới `NN_<TÊN>/MM_<TÊN>`). Không có `--out` → ô `exports` (`station.py`, thứ tự 5 bậc;
không đặt trạm thì `workspaces/out/` trong repo). Đích nằm trong trạm mà ngoài `out/` (xưởng `work/`,
`corpus/`…) hoặc nằm trong cây source của repo → **từ chối trước khi ghi bất cứ thứ gì**. Riêng
Ô `dev_cases` (vùng UAT/QA của sprint) được nhận như một thư mục dự án thử.
`--provenance` chỉ định hồ sơ nguồn gốc. Chế độ giao đủ hồ sơ đặt biên nhận cạnh Word.
Bản xem trước bỏ hồ sơ khai toàn bộ do người viết, hồ sơ JSON không đọc được hoặc có tỷ lệ
không hợp lệ. Bỏ hồ sơ `author-only` kể cả khi không khai tỷ lệ.
Hồ sơ khác không khai tỷ lệ được chép nguyên byte khi là đối tượng JSON hợp lệ
và phần `origin`, nếu có, là đối tượng.

PHẦN MARKDOWN KIỂU MẶC ĐỊNH: frontmatter YAML (bỏ qua), heading
`#`…`###` (sâu hơn quy về mức 3), đoạn văn, danh sách gạch đầu dòng và danh sách đánh số, trích dẫn
`>`, khối code ```…``` (giữ nguyên văn, KHÔNG diễn giải), và inline `**đậm**`, `*nghiêng*`, `` `mã` ``,
`[chữ](đường-dẫn)`.

Kiểu `nd30` in nguyên liên kết, dấu mã nội dòng, gạch dưới và dấu trích dẫn. Chỉ định dạng
cặp sao hợp lệ theo quy tắc của kiểu này. Hàng rào mã bị từ chối trước khi ghi Word.

GIỚI HẠN ĐÃ BIẾT, ghi ra để không ai đọc nhầm: **bảng Markdown không được dựng thành bảng Word** —
dòng `| … |` đi ra ở dạng đoạn nguyên văn, đọc được nhưng không đẹp. Bài giao có bảng thì dùng
pandoc, hoặc dựng bảng trong Word sau. Ảnh, footnote và HTML thô cũng không được dịch.

Mã thoát: 0 = xong · 1 = lỗi (thiếu `python-docx`, không thấy file nguồn, `--out` sai kiểu) ·
2 = từ chối (đích ngoài hai chỗ được giao, hoặc biến trạm hỏng).
"""
import argparse
import datetime
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from functools import partial
from pathlib import Path
from unicodedata import category

EXIT_OK, EXIT_LOI, EXIT_TU_CHOI = 0, 1, 2
STUDIO = "agent-writing-studio"
REPO_ROOT = Path(__file__).resolve().parents[2]

# Phân giải trạm dùng chung với studio.py, profile_build.py, extract.py — một hàm, một thứ tự.
_STATION_SPEC = importlib.util.spec_from_file_location("writing_station", Path(__file__).with_name("station.py"))
STATION = importlib.util.module_from_spec(_STATION_SPEC)
_STATION_SPEC.loader.exec_module(STATION)

_CHECKED_SPEC = importlib.util.spec_from_file_location(
    "checked_delivery", Path(__file__).with_name("checked_delivery.py")
)
CHECKED = importlib.util.module_from_spec(_CHECKED_SPEC)
_CHECKED_SPEC.loader.exec_module(CHECKED)
TuChoi = CHECKED.TuChoi

QUY_CACH = {
    "layout": "default",
    "font": "Times New Roman",
    "co_chu": 13,
    "gian_dong": 1.5,
    "le_tren_cm": 2.0,
    "le_duoi_cm": 2.0,
    "le_trai_cm": 3.0,
    "le_phai_cm": 2.0,
    # Heading đậm, cỡ nằm trong khoảng 14–16 — mức 1 to nhất.
    "co_heading": {1: 16, 2: 15, 3: 14},
    "font_ma": "Consolas",
}

# ---------------------------------------------------------------- parser

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
GACH_DAU_DONG = re.compile(r"^\s*([-*+])\s+(.*)$")
DANH_SO = re.compile(r"^\s*(\d+[.)])\s+(.*)$")
DIEM = re.compile(r"^\s*([A-Za-zĐđ]\))(?:\s+(.*)|$)")
TRICH_DAN = re.compile(r"^\s*>\s?(.*)$")
DUONG_KE = re.compile(r"^\s*(-{3,}|_{3,}|\*{3,})\s*$")
RAO_CODE = re.compile(r"^\s*(```|~~~)")

INLINE = re.compile(
    r"(?P<ma>`[^`\n]+`)"
    # `(?!\*)` để `**đậm và *nghiêng***` không dừng ở hai sao đầu của cụm ba sao rồi bỏ rơi một sao.
    r"|(?P<dam>\*\*(?P<dam_trong>.+?)\*\*(?!\*)|__(?P<dam_trong2>.+?)__(?!_))"
    r"|(?P<nghieng>\*(?P<nghieng_trong>[^*\n]+?)\*|_(?P<nghieng_trong2>[^_\n]+?)_)"
    r"|(?P<lien_ket>\[(?P<lk_chu>[^\]]*)\]\((?P<lk_dich>[^)\s]*)[^)]*\))",
)

ND_SAO = re.compile(r"\*+")
ND_RAO = re.compile(r"^(?:`{3,}|~~~)")
ND_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
ND_SAO_TRUOC_TIEU_DE = re.compile(r"^\*{1,2}#{1,6}\s")
ND_DANH_SACH = re.compile(r"^(?:\*{1,2})?(\d+[.)]|[A-Za-zĐđ]\)|[-+*])(?:\*{1,2})?(?=\s|$)")
ND_DIEU = re.compile(r"^Điều \d+\.")
ND_QUYET_DINH = "QUYẾT ĐỊNH:"
ND_NGOAC_MO = "([{«“‘"
ND_NGOAC_DONG = ")]}»”’"
ND_DAU_NGAT = ".,;:!?…"
ND_NHAY_THANG = "\"'"


class Doan:
    """Một mẩu chữ liền mạch cùng kiểu — đơn vị nhỏ nhất mà docx gọi là `run`."""

    __slots__ = ("chu", "dam", "nghieng", "ma")

    def __init__(self, chu, dam=False, nghieng=False, ma=False):
        self.chu = chu
        self.dam = dam
        self.nghieng = nghieng
        self.ma = ma

    def as_tuple(self):
        return (self.chu, self.dam, self.nghieng, self.ma)

    def __eq__(self, other):
        if isinstance(other, Doan):
            return self.as_tuple() == other.as_tuple()
        if isinstance(other, tuple):
            return self.as_tuple() == other
        return NotImplemented

    def __repr__(self):
        return f"Doan{self.as_tuple()!r}"


def chia_inline(chu, dam=False, nghieng=False, ma=False, sau=0):
    """Tách một dòng thành các `Doan` theo dấu đậm/nghiêng/mã/liên kết.

    Đệ quy để `**câu *nhấn* trong đậm**` giữ được cả hai kiểu; `sau` chặn đệ quy vô hạn nếu
    một mẫu bệnh hoạn nào đó khớp rỗng.
    """
    if not chu:
        return []
    if sau > 4:
        return [Doan(chu, dam, nghieng, ma)]

    ket_qua = []
    vi_tri = 0
    for khop in INLINE.finditer(chu):
        if khop.start() > vi_tri:
            ket_qua.append(Doan(chu[vi_tri:khop.start()], dam, nghieng, ma))
        if khop.group("ma"):
            ket_qua.append(Doan(khop.group("ma").strip("`"), dam, nghieng, True))
        elif khop.group("dam"):
            trong = khop.group("dam_trong") or khop.group("dam_trong2") or ""
            ket_qua += chia_inline(trong, True, nghieng, ma, sau + 1)
        elif khop.group("nghieng"):
            trong = khop.group("nghieng_trong") or khop.group("nghieng_trong2") or ""
            ket_qua += chia_inline(trong, dam, True, ma, sau + 1)
        else:
            ket_qua += chia_inline(khop.group("lk_chu") or "", dam, nghieng, ma, sau + 1)
            dich = khop.group("lk_dich") or ""
            if dich.startswith(("http://", "https://", "mailto:")):
                ket_qua.append(Doan(f" ({dich})", dam, nghieng, ma))
        vi_tri = khop.end()
    if vi_tri < len(chu):
        ket_qua.append(Doan(chu[vi_tri:], dam, nghieng, ma))
    return [doan for doan in ket_qua if doan.chu]


def _het_frontmatter(dong_list):
    """Trả chỉ số bắt đầu thân bài, giữ vị trí các dòng của tệp gốc."""
    if dong_list and dong_list[0].strip() == "---":
        for so, dong in enumerate(dong_list[1:], start=1):
            if dong.strip() in ("---", "..."):
                return so + 1
    return 0


def chia_khoi_markdown(van_ban, *, tach_diem=True, kiem_frontmatter=False):
    """Tách khối Markdown cùng số dòng gốc (từ 1) và ký hiệu danh sách.

    Khối `code` giữ nguyên văn trong `chu`. Kiểu cũ nhập điểm vào đoạn trước khi phân tích inline.
    """
    if kiem_frontmatter:
        return _chia_khoi_nd30(van_ban)
    dong_list = van_ban.replace("\r\n", "\n").split("\n")
    bat_dau = _het_frontmatter(dong_list)
    khoi = []
    dem_doan = []
    dau_doan = cuoi_doan = 0
    dau_code = None
    dem_code = []

    def them_khoi(loai, dau, cuoi, **noi_dung):
        khoi.append({"loai": loai, "muc": 0, "dong_dau": dau, "dong_cuoi": cuoi, **noi_dung})

    def chot_doan():
        if dem_doan:
            them_khoi("doan", dau_doan, cuoi_doan, doan=chia_inline(" ".join(dem_doan)))
            dem_doan.clear()

    mau_danh_sach = [("gach_dau_dong", GACH_DAU_DONG), ("danh_so", DANH_SO)]
    if tach_diem:
        mau_danh_sach.append(("diem", DIEM))

    for so, dong in enumerate(dong_list[bat_dau:], start=bat_dau + 1):
        if RAO_CODE.match(dong):
            if dau_code is not None:
                them_khoi("code", dau_code, so, chu="\n".join(dem_code))
                dem_code.clear()
                dau_code = None
            else:
                chot_doan()
                dau_code = so
            continue
        if dau_code is not None:
            dem_code.append(dong)
            continue

        if not dong.strip() or DUONG_KE.match(dong):
            chot_doan()
            continue

        khop = HEADING.match(dong)
        if khop:
            chot_doan()
            muc = min(len(khop.group(1)), 3)
            them_khoi("heading", so, so, muc=muc, doan=chia_inline(khop.group(2).strip()))
            continue

        khop = TRICH_DAN.match(dong)
        if khop:
            chot_doan()
            them_khoi("trich_dan", so, so, doan=chia_inline(khop.group(1).strip()))
            continue

        for loai, mau in mau_danh_sach:
            if khop := mau.match(dong):
                chot_doan()
                them_khoi(loai, so, so, ky_hieu=khop.group(1), doan=chia_inline((khop.group(2) or "").strip()))
                break
        else:
            if not dem_doan:
                dau_doan = so
            cuoi_doan = so
            dem_doan.append(dong.strip())

    if dau_code is not None and dem_code:
        cuoi_code = len(dong_list) - (dong_list[-1] == "")
        them_khoi("code", dau_code, cuoi_code, chu="\n".join(dem_code))
    chot_doan()
    return khoi


def _dau_sao_nd30(chu, dau, cuoi):
    trai = chu[dau - 1:dau] if dau else ""
    phai = chu[cuoi:cuoi + 1]
    ngoai_mo = not trai or trai.isspace() or trai in ND_NGOAC_MO + ND_NHAY_THANG
    ngoai_dong = not phai or phai.isspace() or category(phai).startswith("P")
    mo = bool(phai and not phai.isspace() and phai not in ND_NGOAC_DONG + ND_DAU_NGAT)
    if phai and phai in ND_NHAY_THANG:
        mo = not trai or trai.isspace()
    dong = bool(trai and not trai.isspace() and trai not in ND_NGOAC_MO)
    if trai and trai in ND_NHAY_THANG:
        dong = not phai or phai.isspace() or phai in ND_DAU_NGAT + ND_NGOAC_DONG
    return ngoai_mo and mo, ngoai_dong and dong


def _chia_inline_nd30(cac_dong, dong_dau):
    dong = [d.strip() for d in cac_dong]
    chu = " ".join(dong)
    vi_tri = [so for so, text in enumerate(dong, start=dong_dau) for _ in text + " "]
    doan = []
    moc = iter(ND_SAO.finditer(chu))
    sao = next(moc, None)
    vi_tri_chu = 0
    while sao:
        dau, cuoi = sao.span()
        tiep = next(moc, None)
        rong = cuoi - dau
        if 2 <= rong <= 3:
            mo, dong_duoc = _dau_sao_nd30(chu, dau, cuoi)
            if mo and tiep and len(tiep[0]) == rong and _dau_sao_nd30(chu, *tiep.span())[1]:
                if dau > vi_tri_chu:
                    doan.append(Doan(chu[vi_tri_chu:dau]))
                doan.append(Doan(chu[cuoi:tiep.start()], dam=True, nghieng=rong == 3))
                vi_tri_chu = tiep.end()
                sao = next(moc, None)
                continue
            if mo or dong_duoc:
                raise TuChoi(f"cụm sao không thành cặp tại dòng {vi_tri[dau]}. "
                             "Hãy ghép hai cụm cùng số sao hoặc bỏ dấu nhấn")
        sao = tiep
    if vi_tri_chu < len(chu):
        doan.append(Doan(chu[vi_tri_chu:]))
    return doan


def _chu_ranh_gioi_nd30(dong):
    return " ".join(dong.replace("*", "").split())


def _dau_khoi_nd30(dong):
    sach = dong.lstrip()
    if khop := ND_HEADING.match(sach):
        return "heading", len(khop[1]), khop[2], None
    if khop := ND_DANH_SACH.match(sach):
        dau = khop[1]
        if dau not in "-+*":
            return ("danh_so" if dau[0].isdigit() else "diem"), 0, sach, dau
        if khop.end() < len(sach) and not (dau == "*" and sach.startswith("**")):
            return "gach_dau_dong", 0, sach, dau
    if ND_DIEU.match(_chu_ranh_gioi_nd30(sach)):
        return "dieu", 0, sach, None
    return "doan", 0, sach, None


def _khoi_noi_dung_nd30(loai, muc, dong_dau, dong_cuoi, cac_dong, ky_hieu):
    doan = _chia_inline_nd30(cac_dong, dong_dau)
    khoi = {"loai": "doan" if loai == "dieu" else loai, "muc": muc,
            "dong_dau": dong_dau, "dong_cuoi": dong_cuoi, "doan": doan}
    if ky_hieu is not None:
        if not doan or not doan[0].chu.startswith(ky_hieu):
            khoi["loai"] = "doan"
            return khoi
        khoi.update(ky_hieu=ky_hieu, ky_hieu_dam=doan[0].dam, ky_hieu_nghieng=doan[0].nghieng)
        doan[0].chu = doan[0].chu[len(ky_hieu):].lstrip()
        if not doan[0].chu:
            doan.pop(0)
            if doan:
                doan[0].chu = doan[0].chu.lstrip()
    return khoi


def _ngat_nd30(dong):
    value = dong.strip()
    return not value or (len(value) >= 3 and value[0] in "-*" and len(set(value)) == 1)


def _bao_sao_don_nd30(van_ban, giu_nguyen=False, *, thong_bao):
    dong_list = van_ban.replace("\r\n", "\n").split("\n")
    bat_dau = 0 if giu_nguyen else CHECKED.dau_than_bai_nd30(dong_list)
    so_dong = []
    for so, dong in enumerate(dong_list[bat_dau:], start=bat_dau + 1):
        if _ngat_nd30(dong):
            continue
        sach = dong.lstrip()
        co_gach = sach.startswith("*") and sach[1:2].isspace()
        if any(len(sao[0]) == 1 and (not co_gach or sao.start() != 0) for sao in ND_SAO.finditer(sach)):
            so_dong.append(so)
    if so_dong:
        danh_sach = ", ".join(str(so) for so in so_dong[:5])
        if len(so_dong) > 5:
            danh_sach += ", …"
        thong_bao(f"Lưu ý: {len(so_dong)} dòng có dấu * đơn được in nguyên trong Word (dòng {danh_sach}). "
                  "Kiểu nd30 không đổi *chữ* thành chữ nghiêng.")


def _chia_khoi_nd30(van_ban):
    dong_list = van_ban.replace("\r\n", "\n").split("\n")
    danh_sach = {"danh_so", "diem", "gach_dau_dong"}
    i = CHECKED.dau_than_bai_nd30(dong_list)
    for so in range(i, len(dong_list)):
        if ND_SAO_TRUOC_TIEU_DE.match(dong_list[so].lstrip()):
            raise TuChoi(f"dấu sao trước tiêu đề tại dòng {so + 1}. "
                         "Hãy bỏ dấu sao trước # hoặc viết # **Tên mục**")
    khoi = []
    while i < len(dong_list):
        dong = dong_list[i]
        dau = i
        i += 1
        if _ngat_nd30(dong):
            continue
        if ND_RAO.match(dong.lstrip()):
            raise TuChoi(f"hàng rào mã tại dòng {i}. Hãy bỏ hàng rào và viết mã thành chữ nguyên văn")
        loai, muc, chu, ky_hieu = _dau_khoi_nd30(dong)
        cac_dong = [chu]
        while loai != "heading" and i < len(dong_list):
            tiep = dong_list[i]
            if (_ngat_nd30(tiep) or ND_RAO.match(tiep.lstrip())
                    or _dau_khoi_nd30(tiep)[0] != "doan"
                    or ((loai in danh_sach or loai == "dieu")
                        and _chu_ranh_gioi_nd30(tiep) == ND_QUYET_DINH)):
                break
            cac_dong.append(tiep)
            i += 1
        khoi.append(_khoi_noi_dung_nd30(loai, muc, dau + 1, i, cac_dong, ky_hieu))
    return khoi



def phan_tich_markdown(van_ban, *, layout="default"):
    """Kiểu mặc định giữ cấu trúc và cách ghép đoạn cũ."""
    if layout == "nd30":
        return chia_khoi_markdown(van_ban, kiem_frontmatter=True)
    khoi = chia_khoi_markdown(van_ban, tach_diem=False)
    return [{ten: gia_tri for ten, gia_tri in muc.items() if ten not in ("dong_dau", "dong_cuoi")}
            for muc in khoi]


# ---------------------------------------------------------------- dựng docx

THIEU_THU_VIEN = (
    "Thiếu thư viện `python-docx`. Cài rồi chạy lại:\n"
    "    pip install python-docx\n"
    "Script này không có đường vòng: docx là định dạng nhị phân, không ghi tay được."
)


def _nap_docx():
    """Nạp python-docx muộn để parser vẫn import/test được trên máy chưa cài thư viện."""
    try:
        import docx
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError as loi:  # pragma: no cover - phụ thuộc môi trường
        raise RuntimeError(THIEU_THU_VIEN) from loi
    return docx, WD_ALIGN_PARAGRAPH, qn, Cm, Pt


def _dat_font(run, qn, Pt, ten_font, co_chu, dam=False, nghieng=False):
    run.font.name = ten_font
    run.font.size = Pt(co_chu)
    run.bold = dam
    run.italic = nghieng
    # Word đọc `w:eastAsia` riêng; không đặt thì dấu tiếng Việt có thể rơi sang font khác.
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), ten_font)


def _so_trang_nd30(phan, canh_giua, qn, Pt, font):
    from docx.oxml import OxmlElement

    phan.different_first_page_header_footer = True
    header = phan.header.paragraphs[0]
    header.alignment = canh_giua
    header.paragraph_format.first_line_indent = Pt(0)
    header.paragraph_format.space_after = Pt(0)
    header.paragraph_format.line_spacing = 1.0
    def chen_moc(loai):
        moc = OxmlElement("w:fldChar")
        moc.set(qn("w:fldCharType"), loai)
        if loai == "begin":
            moc.set(qn("w:dirty"), "true")
        header.add_run()._element.append(moc)

    chen_moc("begin")
    lenh = OxmlElement("w:instrText")
    lenh.set(qn("xml:space"), "preserve")
    lenh.text = r" PAGE \* Arabic "
    run = header.add_run()
    _dat_font(run, qn, Pt, font, 14)
    run._element.append(lenh)
    chen_moc("separate")
    # Trang đầu được ẩn. Word tính lại kết quả cho từng trang khi dàn trang.
    _dat_font(header.add_run("2"), qn, Pt, font, 14)
    chen_moc("end")


def dung_tai_lieu(khoi, quy_cach=None, *, layout=None):
    """Danh sách khối ➜ đối tượng `Document` đã áp quy cách. Không ghi đĩa."""
    ghi_de = quy_cach or {}
    if layout is not None and "layout" in ghi_de and layout != ghi_de["layout"]:
        raise TuChoi("layout và quy_cach['layout'] mâu thuẫn. Hãy chọn cùng một kiểu")
    layout = ghi_de.get("layout", QUY_CACH["layout"]) if layout is None else layout
    if layout not in ("default", "nd30"):
        raise TuChoi(f"layout không hợp lệ: {layout}")
    nd30 = layout == "nd30"
    quy_cach = {**QUY_CACH, **({"co_chu": 14} if nd30 else {}), "layout": layout}
    if nd30:
        # ACCEPTANCE TK7 cho số đo cụ thể, không nêu khoảng cho khóa ghi đè.
        for ten, gia_tri in ghi_de.items():
            if ten not in quy_cach or quy_cach[ten] != gia_tri:
                raise TuChoi(f"nd30 không cho ghi đè {ten}. Hãy dùng quy cách TK7")
    else:
        quy_cach.update(ghi_de)
    khoi = CHECKED.co_dinh_doan(khoi)
    docx, WD_ALIGN_PARAGRAPH, qn, Cm, Pt = _nap_docx()

    tai_lieu = docx.Document()
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)
    tai_lieu.core_properties.created = now
    tai_lieu.core_properties.modified = now

    binh_thuong = tai_lieu.styles["Normal"]
    binh_thuong.font.name = quy_cach["font"]
    binh_thuong.font.size = Pt(quy_cach["co_chu"])
    binh_thuong.element.get_or_add_rPr().get_or_add_rFonts().set(
        qn("w:eastAsia"), quy_cach["font"]
    )
    binh_thuong.paragraph_format.line_spacing = quy_cach["gian_dong"]
    if nd30:
        binh_thuong.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        binh_thuong.paragraph_format.first_line_indent = Cm(1.27)
        binh_thuong.paragraph_format.space_after = Pt(6)

    for phan in tai_lieu.sections:
        phan.page_width = Cm(21)
        phan.page_height = Cm(29.7)
        phan.top_margin = Cm(quy_cach["le_tren_cm"])
        phan.bottom_margin = Cm(quy_cach["le_duoi_cm"])
        phan.left_margin = Cm(quy_cach["le_trai_cm"])
        phan.right_margin = Cm(quy_cach["le_phai_cm"])
        if nd30:
            _so_trang_nd30(phan, WD_ALIGN_PARAGRAPH.CENTER, qn, Pt, quy_cach["font"])

    for muc, chu in zip(khoi, CHECKED.chu_than_bai(khoi, layout)):
        loai = muc["loai"]
        if loai == "literal":
            tai_lieu.add_paragraph(chu)
            continue
        if loai == "code":
            doan_van = tai_lieu.add_paragraph()
            if not nd30:
                doan_van.paragraph_format.line_spacing = 1.0
            run = doan_van.add_run(chu)
            font = quy_cach["font"] if nd30 else quy_cach["font_ma"]
            co_chu = quy_cach["co_chu"] if nd30 else quy_cach["co_chu"] - 1
            _dat_font(run, qn, Pt, font, co_chu)
            continue

        if nd30:
            doan_van = tai_lieu.add_paragraph()
            co_chu = quy_cach["co_chu"]
            dam_mac_dinh, nghieng_mac_dinh = loai == "heading", loai == "trich_dan"
            # Giữ định dạng inline, lấy phần ký hiệu được thêm từ cùng chữ dùng để đối chiếu.
            do_dai_noi_dung = sum(len(doan.chu) for doan in muc["doan"])
            ky_hieu = chu[:len(chu) - do_dai_noi_dung]
            if ky_hieu:
                _dat_font(doan_van.add_run(ky_hieu), qn, Pt, quy_cach["font"], co_chu,
                          dam=muc.get("ky_hieu_dam", False), nghieng=muc.get("ky_hieu_nghieng", False))
        elif loai == "heading":
            doan_van = tai_lieu.add_paragraph()
            co_chu = quy_cach["co_heading"][muc["muc"]]
            dam_mac_dinh, nghieng_mac_dinh = True, False
            doan_van.alignment = WD_ALIGN_PARAGRAPH.LEFT
        elif loai == "gach_dau_dong":
            doan_van = tai_lieu.add_paragraph(style="List Bullet")
            co_chu, dam_mac_dinh, nghieng_mac_dinh = quy_cach["co_chu"], False, False
        elif loai == "danh_so":
            doan_van = tai_lieu.add_paragraph(style="List Number")
            co_chu, dam_mac_dinh, nghieng_mac_dinh = quy_cach["co_chu"], False, False
        elif loai == "trich_dan":
            doan_van = tai_lieu.add_paragraph()
            doan_van.paragraph_format.left_indent = Cm(1.0)
            co_chu, dam_mac_dinh, nghieng_mac_dinh = quy_cach["co_chu"], False, True
        else:
            doan_van = tai_lieu.add_paragraph()
            doan_van.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            co_chu, dam_mac_dinh, nghieng_mac_dinh = quy_cach["co_chu"], False, False

        doan_van.paragraph_format.line_spacing = quy_cach["gian_dong"]
        for phan_chu in muc["doan"]:
            run = doan_van.add_run(phan_chu.chu)
            _dat_font(
                run,
                qn,
                Pt,
                quy_cach["font_ma"] if phan_chu.ma and not nd30 else quy_cach["font"],
                co_chu,
                dam=phan_chu.dam or dam_mac_dinh,
                nghieng=phan_chu.nghieng or nghieng_mac_dinh,
            )
    return tai_lieu


def duong_dan_dich(nguon, out):
    """`--out` là thư mục hay là file? Thư mục thì lấy tên theo file nguồn."""
    dich = Path(out)
    if dich.suffix.lower() == ".docx":
        return dich
    if dich.suffix:
        raise ValueError(
            f"`--out` phải là thư mục hoặc đường dẫn kết thúc bằng .docx, nhận được: {out}"
        )
    return dich / (Path(nguon).stem + ".docx")


# Thư mục phòng/nhóm theo chuẩn workspaces: hai chữ số, gạch dưới, tên CHỮ HOA (`03_MARKETING`).
# Thư mục tháng `202612_bai` không khớp vì có sáu chữ số.
PHONG = re.compile(r"^(\d{2})_[A-Z][A-Z0-9_]*$")


def ma_phong(thu_muc, goc=None):
    """Mã phòng: `NN.MM` khi có phòng rồi nhóm, `NN` khi chỉ có phòng, None khi không có.

    Chỉ xét phần đường **dưới gốc cây trạm chung** `goc` — thư mục đánh số ở phía trên cây (ổ dữ liệu
    `01_DATA/…`) không phải phòng. Không có `goc`, hay đường nằm ngoài nó → None (ghi `code=-`).
    """
    if goc is None or not _ben_trong(thu_muc, goc):
        return None
    tuong_doi = Path(os.path.realpath(str(thu_muc))).relative_to(Path(os.path.realpath(str(goc))))
    ma = [khop.group(1) for khop in (PHONG.match(phan) for phan in tuong_doi.parts) if khop]
    if not ma:
        return None
    return ".".join(ma[:2])


def dong_delivery(ten_file, sha256, ngay, ma):
    """Một dòng `DELIVERY` của `PROJECT.md`: trường cách nhau bằng `; ` để tên file có dấu cách vẫn đọc được."""
    return (f"- DELIVERY; studio={STUDIO}; date={ngay}; file={ten_file}; sha256={sha256}; "
            f"code={ma or '-'}")


def ghi_delivery(thu_muc_du_an, dong):
    """Nối `dong` vào `<dự án>/PROJECT.md`; chưa có file thì tạo; dòng trùng y hệt thì không nhân đôi."""
    project = Path(thu_muc_du_an) / "PROJECT.md"
    if not project.is_file():
        project.write_text("# PROJECT\n\n" + dong + "\n", encoding="utf-8", newline="\n")
        return project
    cu = doc_project(project)
    if dong in cu.splitlines():
        return project
    xuong_dong = "\r\n" if "\r\n" in cu else "\n"  # giữ kiểu xuống dòng của file người dùng
    with open(project, "a", encoding="utf-8", newline="") as tep:
        tep.write(("" if cu.endswith(("\n", "\r")) else xuong_dong) + dong + xuong_dong)
    return project


def doc_project(project):
    """Đọc `PROJECT.md` (giữ nguyên `\r\n`); không phải UTF-8 → `TuChoi`, để bước giao dừng TRƯỚC khi ghi docx."""
    try:
        with open(project, encoding="utf-8", newline="") as tep:
            return tep.read()
    except UnicodeDecodeError:
        raise TuChoi(f"{project} không phải UTF-8 — không nối được dòng DELIVERY; lưu lại file dạng UTF-8 "
                     f"rồi giao lại") from None




def goc_cay_tram():
    """Gốc cây trạm chung (biến đọc lúc gọi); không đặt → None."""
    gia_tri = os.environ.get(STATION.WORKSPACES_ENV, "").strip()
    return Path(gia_tri) if gia_tri and Path(gia_tri).is_absolute() else None


def mac_dinh_out():
    """Ô `exports`; không đặt trạm thì `workspaces/out/` trong repo (Git bỏ qua)."""
    return STATION.resolve_slot("exports") or REPO_ROOT / "workspaces" / "out"


def _ben_trong(duong, goc):
    duong = os.path.normcase(os.path.realpath(str(duong)))
    goc = os.path.normcase(os.path.realpath(str(goc)))
    try:
        return os.path.commonpath([duong, goc]) == goc
    except ValueError:  # khác ổ đĩa trên Windows
        return False


def kiem_dich(dich_docx):
    """Đích có thuộc một trong hai chỗ được ghi không? Ném `TuChoi` kèm lý do nếu không."""
    out = mac_dinh_out()
    trong_out = _ben_trong(dich_docx, out)
    if _ben_trong(dich_docx, REPO_ROOT):
        if trong_out and any(_ben_trong(dich_docx, REPO_ROOT / name) for name in ("workspaces", ".work")):
            return
        raise TuChoi(f"đích {dich_docx} nằm trong cây source của repo — giao vào thư mục dự án, "
                     f"hoặc bỏ --out để ghi vào {out}")
    if trong_out:
        return
    selection = STATION.resolve_station()
    _, tram = selection
    dev_cases = STATION.resolve_slot("dev_cases", selection)
    if dev_cases is not None and _ben_trong(dich_docx, dev_cases):
        return  # vùng UAT/QA của sprint trong trạm: được dùng như một thư mục dự án thử
    if tram is not None and _ben_trong(dich_docx, tram):
        raise TuChoi(f"đích {dich_docx} nằm trong trạm {tram} nhưng ngoài out/ — các ô work, corpus… là xưởng "
                     f"của agent; bỏ --out để ghi vào {out}")


def la_thu_muc_du_an(thu_muc):
    """Thư mục dự án = có `PROJECT.md`, nằm trong cây trạm chung, hoặc trong ô `dev_cases`.

    Thư mục thường của người dùng (`--out D:/thu-muc-cua-toi`) không phải thư mục dự án: giao docx vào
    đó mà không đẻ thêm `PROJECT.md` người dùng không hề yêu cầu.
    """
    if (Path(thu_muc) / "PROJECT.md").is_file():
        return True
    goc = goc_cay_tram()
    if goc is not None and _ben_trong(thu_muc, goc):
        return True
    dev_cases = STATION.resolve_slot("dev_cases")
    return dev_cases is not None and _ben_trong(thu_muc, dev_cases)


def giao(nguon, out=None, provenance=None, hom_nay=None, quy_cach=None, *,
         review=None, delivery="full", original=None, thong_bao=None):
    """Giao một bản: kiểm đích → xuất docx (+ sidecar) → dòng `DELIVERY` khi có thư mục dự án.

    Trả `(đường docx, dòng DELIVERY hoặc None)`. Không `--out` → `out/` của trạm, không ghi `PROJECT.md`.
    """
    co_du_an = out is not None
    dich = duong_dan_dich(nguon, out if co_du_an else mac_dinh_out())
    kiem_dich(dich)
    if co_du_an and _ben_trong(dich, mac_dinh_out()):
        co_du_an = False  # `--out` trỏ đúng out/ của trạm: không phải thư mục dự án
    if co_du_an and not la_thu_muc_du_an(dich.parent):
        co_du_an = False  # thư mục riêng của người dùng: chỉ giao docx, không tự tạo PROJECT.md
    if co_du_an and (dich.parent / "PROJECT.md").is_file():
        doc_project(dich.parent / "PROJECT.md")  # hỏng thì dừng ở đây, chưa ghi gì
    if review:
        layout = (quy_cach or {}).get("layout", QUY_CACH["layout"])
        render = partial(dung_tai_lieu, quy_cach=quy_cach) if quy_cach else dung_tai_lieu
        bao_sao_don = None
        if layout == "nd30" and thong_bao is not None:
            bao_sao_don = partial(_bao_sao_don_nd30, thong_bao=thong_bao)
        CHECKED.publish(Path(nguon), dich, provenance, review, delivery, original,
                        render, phan_tich_markdown, layout=layout, bao_sao_don=bao_sao_don)
    elif delivery != "full" or original:
        raise TuChoi("Chế độ này cần --review")
    else:
        dich = xuat(nguon, dich, provenance, quy_cach, thong_bao=thong_bao)
    if not co_du_an:
        return dich, None
    sha = hashlib.sha256(dich.read_bytes()).hexdigest()
    ngay = hom_nay or datetime.date.today().isoformat()
    dong = dong_delivery(dich.name, sha, ngay, ma_phong(dich.parent, goc_cay_tram()))
    ghi_delivery(dich.parent, dong)
    return dich, dong


class _LoiJsonProvenance(ValueError):
    """Lỗi JSON kèm lý do cố định, không chứa dữ liệu trong hồ sơ."""


def _ho_so_khong_lap_khoa(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise _LoiJsonProvenance("tệp JSON có khóa lặp")
    return record


def _tu_choi_so_khong_huu_han(_value):
    raise _LoiJsonProvenance("tệp JSON có giá trị số không hữu hạn")


def _ly_do_bo_provenance_xem_truoc(record):
    toan_bo_nguoi_viet = (
        "Tỷ lệ nguồn gốc chưa được xác nhận nên bản xem trước bỏ hồ sơ khai toàn bộ câu do người viết."
    )
    if not isinstance(record, dict):
        return "Bản xem trước bỏ hồ sơ vì tệp không chứa một đối tượng JSON."
    if record.get("writing_mode") == "author-only":
        return toan_bo_nguoi_viet

    origin = record.get("origin", {})
    if not isinstance(origin, dict):
        return "Bản xem trước bỏ hồ sơ vì phần nguồn gốc không có dạng đối tượng JSON."
    rates = [origin[key] for key in ("machine_pct", "machine_edited_pct", "human_pct") if key in origin]
    if any(not isinstance(rate, Decimal) or not rate.is_finite() or not 0 <= rate <= 100 for rate in rates):
        return "Bản xem trước bỏ hồ sơ vì tỷ lệ nguồn gốc phải là số hữu hạn từ 0 đến 100."
    if rates and "human_pct" not in origin:
        return "Bản xem trước bỏ hồ sơ vì thiếu tỷ lệ câu do người viết."
    if origin.get("human_pct") == 100:
        return toan_bo_nguoi_viet
    return None


def _provenance_xem_truoc(provenance, *, thong_bao=None):
    """Bỏ hồ sơ xem trước khai toàn bộ do người viết, có JSON lỗi hoặc tỷ lệ không hợp lệ."""
    if not provenance:
        return None
    try:
        data = Path(provenance).read_bytes()
    except OSError as loi:
        if loi.filename is None:
            loi.filename = str(provenance)
        raise
    try:
        record = json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_ho_so_khong_lap_khoa,
            parse_constant=_tu_choi_so_khong_huu_han,
            parse_int=Decimal,
            parse_float=Decimal,
        )
    except _LoiJsonProvenance as error:
        ly_do = f"Bản xem trước bỏ hồ sơ vì {error}."
    except (ValueError, InvalidOperation, RecursionError):
        ly_do = "Bản xem trước bỏ hồ sơ vì tệp không phải JSON hợp lệ."
    else:
        if isinstance(record, dict) and "layout" in record:
            raise TuChoi("hồ sơ đầu vào đã có layout. Hãy dùng bản tự khai trước khi giao Word")
        ly_do = _ly_do_bo_provenance_xem_truoc(record)
        if ly_do is None:
            return data
    if thong_bao is not None:
        thong_bao(ly_do)
    return None


def xuat(nguon, out, provenance=None, quy_cach=None, *, thong_bao=None):
    """Xuất Word xem trước, chép hồ sơ đủ điều kiện và trả đường dẫn Word."""
    nguon = Path(nguon)
    van_ban = nguon.read_text(encoding="utf-8")
    layout = (quy_cach or {}).get("layout", QUY_CACH["layout"])
    data = _provenance_xem_truoc(provenance, thong_bao=thong_bao) if layout == "nd30" else None
    khoi = phan_tich_markdown(van_ban, layout=layout)
    word_da_kiem = None
    if layout == "nd30":
        khoi = CHECKED.co_dinh_doan(khoi)
        with io.BytesIO() as buffer:
            dung_tai_lieu(khoi, quy_cach).save(buffer)
            from docx import Document

            checked_doc = Document(buffer)
            actual = [p.text for p in checked_doc.paragraphs]
            CHECKED.kiem_chu_word(van_ban, actual, CHECKED.khoang_dong_word(khoi),
                                  dinh_dang=CHECKED.dinh_dang_word(checked_doc), **CHECKED.KIEM_CHU_WORD_ND30)
            word_da_kiem = buffer.getvalue()
    dich = duong_dan_dich(nguon, out)
    sidecar = dich.with_suffix(".provenance.json")
    if layout != "nd30":
        data = _provenance_xem_truoc(provenance, thong_bao=thong_bao)
    dich.parent.mkdir(parents=True, exist_ok=True)
    if dich.exists() or sidecar.exists():
        raise TuChoi("Tên bản xuất đã tồn tại, hãy chọn tên mới")
    with dich.open("xb") as target:
        if word_da_kiem is None:
            dung_tai_lieu(khoi, quy_cach).save(target)
        else:
            target.write(word_da_kiem)

    if data is not None:
        sidecar.write_bytes(data)
    if layout == "nd30" and thong_bao is not None:
        _bao_sao_don_nd30(van_ban, thong_bao=thong_bao)
    return dich


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    bo_doc = argparse.ArgumentParser(
        description="Markdown ➜ .docx theo quy cách văn bản tiếng Việt."
    )
    bo_doc.add_argument("nguon", help="file .md cần xuất")
    bo_doc.add_argument(
        "--out",
        default=None,
        help="thư mục dự án (ghi thêm dòng DELIVERY vào PROJECT.md), hoặc đường dẫn .docx cụ thể; "
             "bỏ trống → out/ của trạm",
    )
    bo_doc.add_argument(
        "--provenance",
        default=None,
        help="hồ sơ nguồn gốc; bản xem trước bỏ hồ sơ khai toàn bộ do người viết "
             "hoặc có định dạng hay tỷ lệ không hợp lệ",
    )
    bo_doc.add_argument("--review", help="review-manifest.json cho bản đã kiểm")
    bo_doc.add_argument("--original", help="bản gốc khi tác giả tự viết")
    bo_doc.add_argument("--layout", choices=("default", "nd30"), default=QUY_CACH["layout"],
                        help="kiểu Word, mặc định là default")
    bo_doc.add_argument("--delivery", choices=("full", "document-only", "author-original"),
                        default="full", help="cách giao tệp, mặc định gồm hồ sơ nguồn gốc")
    tham_so = bo_doc.parse_args(argv)

    nguon = Path(tham_so.nguon)
    if not nguon.is_file():
        print(f"Không thấy file nguồn: {nguon}", file=sys.stderr)
        return EXIT_LOI
    try:
        if tham_so.provenance and not Path(tham_so.provenance).is_file():
            print(f"Không thấy sidecar provenance: {tham_so.provenance}", file=sys.stderr)
            return EXIT_LOI
        dich, dong = giao(nguon, tham_so.out, tham_so.provenance,
                          quy_cach={"layout": tham_so.layout}, review=tham_so.review,
                          delivery=tham_so.delivery, original=tham_so.original, thong_bao=print)
    except (TuChoi, STATION.StationError) as loi:
        print(f"Từ chối: {loi}.", file=sys.stderr)
        return EXIT_TU_CHOI
    except (RuntimeError, ValueError, OSError, KeyError, TypeError, AttributeError, ImportError) as loi:
        if (isinstance(loi, OSError) and loi.filename and tham_so.provenance
                and Path(loi.filename) == Path(tham_so.provenance)):
            print(f"Không đọc được hồ sơ nguồn gốc: {tham_so.provenance}", file=sys.stderr)
        else:
            print(str(loi), file=sys.stderr)
        return EXIT_LOI

    print(f"Đã xuất: {dich.resolve()}")
    if tham_so.review:
        key = hashlib.sha256(dich.read_bytes()).hexdigest()
        print("Hồ sơ nội bộ:", Path(tham_so.review).resolve().parent / "deliveries" / (key + ".json"))
    else:
        print("Chuyển định dạng, chưa xác nhận phản biện bản này.")
    if dong:
        print(f"Đã ghi vào {(dich.parent / 'PROJECT.md').resolve()}:\n  {dong}")
    elif tham_so.out:
        print("Không ghi dòng DELIVERY: thư mục này không phải thư mục dự án (chưa có PROJECT.md, "
              "ngoài cây trạm chung).")
    if tham_so.review and tham_so.delivery != "full":
        print("Bản đọc Word, lưu hồ sơ riêng theo chính sách đã khai.")
    elif tham_so.provenance:
        sidecar = dich.with_suffix(".provenance.json")
        if sidecar.is_file():
            print(f"Sidecar provenance: {sidecar.resolve()}")
    else:
        print(
            "⚠️  Đây là bản xem trước, không có hồ sơ nguồn gốc đi kèm. Khi giao có kiểm, dùng `--review` và "
            "`--provenance`; chỉ chế độ `full` đặt bản sao cạnh Word. Bài ngoài không có `draft.meta.json` "
            "thì không tạo file này; hãy nói rõ bài đã qua biên tập máy."
        )
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
