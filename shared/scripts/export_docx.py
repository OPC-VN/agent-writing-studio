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

PHẦN MARKDOWN ĐƯỢC HIỂU (parser tự viết, không thêm phụ thuộc): frontmatter YAML (bỏ qua), heading
`#`…`###` (sâu hơn quy về mức 3), đoạn văn, danh sách gạch đầu dòng và danh sách đánh số, trích dẫn
`>`, khối code ```…``` (giữ nguyên văn, KHÔNG diễn giải), và inline `**đậm**`, `*nghiêng*`, `` `mã` ``,
`[chữ](đường-dẫn)`.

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
from pathlib import Path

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

# Kiểu nd30 tách mã, liên kết và dấu nhấn trước khi ghép cặp. INLINE cũ giữ nguyên.
ND_INLINE = re.compile(
    r"(?P<thoat>\\.)"
    r"|(?<!`)(?P<rao_inline>`+)(?!`)(?P<ma_nd>.+?)(?<!`)(?P=rao_inline)(?!`)"
    r'|(?<!!)\[(?P<nhan>[^\[\]]*)\]\((?P<dich>[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)'
    r'''(?:[ \t]+(?:"[^"]*"|'[^']*'))?\)'''
    r"|(?P<nhan_manh>\*+|_+)"
)
ND_RAO = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
ND_TRICH_DAN = re.compile(r"^[ \t]*(?:>(?=[ \t>]|$)[ \t]*)+(.*)$")
ND_KHOAN_DIEM = re.compile(r"^(?:\*\*)?(\d+[.)]|[A-Za-zĐđ]\))(?:\*\*)?(?=[ \t]|$)")
ND_DIEU = re.compile(r"^Điều[ \t]+\d+\.")
ND_QUYET_DINH = {"QUYẾT ĐỊNH:", "**QUYẾT ĐỊNH:**", "__QUYẾT ĐỊNH:__"}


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


def _ghep_dau_nhan_nd30(chu):
    """Ghép với cụm mở gần nhất, không đọc dấu nằm trong mã hay liên kết."""
    moc = {}
    mo = []
    for khop in ND_INLINE.finditer(chu):
        dau, cuoi = khop.span()
        if khop.group("nhan_manh") is None:
            moc[dau] = (cuoi, 0, 0, khop)
            continue
        ky_tu = chu[dau]
        trai = chu[dau - 1] if dau else ""
        phai = chu[cuoi:cuoi + 1]
        if (cuoi - dau > 3 or (ky_tu == "_" and trai.isalnum() and phai.isalnum())
                or (ky_tu == "*" and trai.isdigit() and phai.isdigit())):
            continue
        mo_duoc = phai and not phai.isspace() and (phai.isalnum() or not trai.isalnum())
        dong_duoc = trai and not trai.isspace() and (trai.isalnum() or not phai.isalnum())
        if dong_duoc:
            while dau < cuoi:
                vi_tri = next((i for i in range(len(mo) - 1, -1, -1) if mo[i][0] == ky_tu), None)
                if vi_tri is None:
                    break
                _, dau_mo, cuoi_mo = mo[vi_tri]
                so_dau = min(cuoi - dau, cuoi_mo - dau_mo)
                dam, nghieng = int(so_dau >= 2), int(so_dau != 2)
                moc[cuoi_mo - so_dau] = (cuoi_mo, dam, nghieng, None)
                moc[dau] = (dau + so_dau, -dam, -nghieng, None)
                del mo[vi_tri:]
                if dau_mo < cuoi_mo - so_dau:
                    mo.append((ky_tu, dau_mo, cuoi_mo - so_dau))
                dau += so_dau
        if mo_duoc and dau < cuoi:
            mo.append((ky_tu, dau, cuoi))
    return moc


def _chia_inline_nd30(chu, dam=False, nghieng=False, sau=0):
    if not chu:
        return []
    if sau >= 16:
        return [Doan(chu, dam, nghieng)]
    doan = []
    cuoi = 0
    for dau, (het, tang_dam, tang_nghieng, khop) in sorted(_ghep_dau_nhan_nd30(chu).items()):
        if dau > cuoi:
            doan.append(Doan(chu[cuoi:dau], bool(dam), bool(nghieng)))
        if khop is None:
            dam += tang_dam
            nghieng += tang_nghieng
        elif khop.group("ma_nd") is not None:
            doan.append(Doan(khop.group("ma_nd"), bool(dam), bool(nghieng), True))
        elif khop.group("nhan") is not None:
            doan.extend(_chia_inline_nd30(khop.group("nhan"), bool(dam), bool(nghieng), sau + 1))
            dich = khop.group("dich")
            if dich.startswith(("http://", "https://", "mailto:")):
                doan.append(Doan(f" ({dich})", bool(dam), bool(nghieng)))
        else:
            doan.append(Doan(khop.group(), bool(dam), bool(nghieng)))
        cuoi = het
    if cuoi < len(chu):
        doan.append(Doan(chu[cuoi:], bool(dam), bool(nghieng)))
    return doan


def _dau_khoi_nd30(dong):
    if khop := HEADING.match(dong):
        return "heading", min(len(khop[1]), 3), khop[2], None
    if khop := ND_TRICH_DAN.match(dong):
        return "trich_dan", 0, khop[1], None
    if khop := GACH_DAU_DONG.match(dong):
        dau, chu = khop.groups()
        if not (dau == "+" and chu.lstrip()[:1].isdigit()):
            return "gach_dau_dong", 0, chu, dau
    sach = dong.lstrip()
    if khop := ND_KHOAN_DIEM.match(sach):
        dau = khop[1]
        return ("danh_so" if dau[0].isdigit() else "diem"), 0, sach, dau
    return "doan", 0, sach, None


def _khoi_noi_dung_nd30(loai, muc, dong_dau, dong_cuoi, cac_dong, ky_hieu):
    doan = _chia_inline_nd30(" ".join(d.strip() for d in cac_dong))
    khoi = {"loai": loai, "muc": muc, "dong_dau": dong_dau, "dong_cuoi": dong_cuoi, "doan": doan}
    if loai in ("danh_so", "diem"):
        # Điểm/khoản có thể đậm riêng ký hiệu hoặc đậm cả nội dung.
        if not doan or not doan[0].chu.startswith(ky_hieu):
            khoi["loai"] = "doan"  # Dấu đậm đứng đầu không có cặp đóng hợp lệ.
            return khoi
        khoi["ky_hieu_dam"] = doan[0].dam
        doan[0].chu = doan[0].chu[len(ky_hieu):].lstrip()
        while doan and not doan[0].chu:
            doan.pop(0)
            if doan:
                doan[0].chu = doan[0].chu.lstrip()
    if ky_hieu is not None:
        khoi["ky_hieu"] = ky_hieu
    return khoi


def _chia_khoi_nd30(van_ban):
    dong_list = van_ban.replace("\r\n", "\n").split("\n")
    danh_sach = {"danh_so", "diem", "gach_dau_dong"}
    i = CHECKED.dau_than_bai_nd30(dong_list)
    khoi = []
    while i < len(dong_list):
        dong = dong_list[i]
        dau = i
        i += 1
        if not dong.strip() or DUONG_KE.match(dong):
            continue
        if rao := ND_RAO.match(dong):
            dau_rao = rao[1]
            dong_dong = re.compile(rf"^[ \t]*{dau_rao[0]}{{{len(dau_rao)},}}[ \t]*$")
            while i < len(dong_list) and not dong_dong.fullmatch(dong_list[i]):
                i += 1
            ma = "\n".join(dong_list[dau + 1:i])
            i = min(i + 1, len(dong_list))
            khoi.append({"loai": "code", "muc": 0, "dong_dau": dau + 1, "dong_cuoi": i, "chu": ma})
            continue
        loai, muc, chu, ky_hieu = _dau_khoi_nd30(dong)
        cac_dong = [chu]
        if loai in danh_sach or loai == "doan":
            while i < len(dong_list):
                tiep = dong_list[i]
                if (not tiep.strip() or (loai in danh_sach and tiep.strip() in ND_QUYET_DINH)
                        or ND_DIEU.match(tiep.lstrip())
                        or DUONG_KE.match(tiep) or ND_RAO.match(tiep) or _dau_khoi_nd30(tiep)[0] != "doan"):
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


def dung_tai_lieu(khoi, quy_cach=None):
    """Danh sách khối ➜ đối tượng `Document` đã áp quy cách. Không ghi đĩa."""
    layout = (quy_cach or {}).get("layout", QUY_CACH["layout"])
    nd30 = layout == "nd30"
    quy_cach = {**QUY_CACH, **({"co_chu": 14} if nd30 else {}), **(quy_cach or {})}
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
                          dam=muc.get("ky_hieu_dam", False))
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
        CHECKED.publish(Path(nguon), dich, provenance, review, delivery, original,
                        lambda blocks, *, layout: dung_tai_lieu(blocks, {**(quy_cach or {}), "layout": layout}),
                        phan_tich_markdown, layout=layout)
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
    khoi = phan_tich_markdown(van_ban, layout=layout)
    word_da_kiem = None
    if layout == "nd30":
        khoi = CHECKED.co_dinh_doan(khoi)
        with io.BytesIO() as buffer:
            dung_tai_lieu(khoi, quy_cach).save(buffer)
            from docx import Document

            actual = [p.text for p in Document(buffer).paragraphs]
            CHECKED.kiem_chu_word(van_ban, actual, CHECKED.khoang_dong_word(khoi), **CHECKED.KIEM_CHU_WORD_ND30)
            word_da_kiem = buffer.getvalue()
    dich = duong_dan_dich(nguon, out)
    sidecar = dich.with_suffix(".provenance.json")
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
