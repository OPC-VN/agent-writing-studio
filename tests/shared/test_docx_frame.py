"""Ca hẹp cho dữ liệu khung, chạy độc lập với Word."""
from codecs import BOM_UTF8
import json
import unittest
from pathlib import Path
from unicodedata import normalize

from shared.scripts import docx_frame as frame


def sample(kind="cong-van"):
    data = dict(document_type=kind, applies="mandatory", parent_org="Hội Đồi Sim",
                org="Trung tâm Suối Mây", number="05", symbol="SM-VT",
                place="Hà Nội", date="2026-02-01", subject="Lịch sinh hoạt",
                signer_roles=[], signer_title="Giám đốc", signer_name="Mai Thanh Trúc",
                recipients=["Lưu: VT, HC (02)"])
    if kind == "cong-van":
        data.update(addressees=["Ban Cây Xanh"], recipients=["Như trên", *data["recipients"]])
    elif kind == "to-trinh":
        data.update(to_superior=False, symbol="TTr-SM")
    elif kind == "quyet-dinh":
        data.update(issuing_authority="Giám đốc Trung tâm Suối Mây", symbol="QĐ-SM",
                    recipients=["Như Điều 3", *data["recipients"]])
    else:
        for key in ("place", "date", "signer_roles", "signer_title"):
            del data[key]
        data.update(recorder_name="Lâm Minh Vân", symbol="BB-SM",
                    recipients=["Lưu: VT, Hồ sơ, HC (02)"])
    return data


def read(data, *, preview=False):
    return frame.load_layout_data(json.dumps(data).encode("utf-8"),
                                  preview=preview)


class TestLayoutData(unittest.TestCase):
    def test_raw_json_validation(self):
        for raw, field in ((b'\xff', 'UTF-8'), (b'{', 'JSON'), (b'[]', 'đối tượng'),
                           (b'{"org":"A","org":"B"}', 'org'),
                           (b'{"signer_roles":[{"principal":"A","principal":"B"}]}',
                            r'signer_roles\[1\]\.principal'),
                           (b'{"number":Infinity}', 'JSON')):
            with self.subTest(raw=raw), self.assertRaisesRegex(frame.TuChoi, field):
                frame.load_layout_data(raw, preview=True)

    def test_accepts_one_leading_utf8_bom(self):
        plain = json.dumps(sample(), ensure_ascii=False).encode("utf-8")
        marked = BOM_UTF8 + plain
        self.assertEqual(frame.load_layout_data(marked), frame.load_layout_data(plain))
        self.assertEqual(marked, BOM_UTF8 + plain)
        with self.assertRaisesRegex(frame.TuChoi, "JSON"):
            frame.load_layout_data(BOM_UTF8 + marked)

    def test_wrong_data_is_rejected_in_both_modes(self):
        for key, value in (("unknown", "A"), ("org", 1), ("org", "  \u00a0 "),
                           ("subject", "A\nB"), ("subject", "A\tB"),
                           ("subject", "A\x7fB"), ("subject", "A\u2028B"),
                           ("subject", "A\u202eB"), ("subject", "\ud800"),
                           ("parent_org", ""), ("recipients", "Lưu: VT"),
                           ("recipients", [None]), ("addressees", ["- ;."]),
                           ("applies", "other"), ("document_type", "other")):
            for preview in (False, True):
                with self.subTest(key=key, value=value, preview=preview):
                    with self.assertRaisesRegex(frame.TuChoi, key):
                        read(dict(sample(), **{key: value}), preview=preview)

    def test_missing_fields_are_aggregated_and_preview_is_marked(self):
        data = sample()
        for key in ("parent_org", "org", "applies", "signer_roles", "subject", "addressees"):
            del data[key]
        with self.assertRaises(frame.TuChoi) as caught:
            read(data)
        for key in ("parent_org", "org", "applies", "signer_roles", "subject", "addressees"):
            self.assertIn(key, str(caught.exception))
        text = "\n".join(frame.expected_lines(read(data, preview=True)))
        for label in ("cơ quan chủ quản", "cơ quan ban hành", "nhóm áp dụng", "tư cách ký",
                      "trích yếu", "nơi kính gửi"):
            self.assertIn(f"[CẦN ĐIỀN: {label}]", text)

    def test_forbidden_fields_and_to_superior(self):
        illegal = {
            "cong-van": {"recorder_name": None, "issuing_authority": "A", "to_superior": False},
            "to-trinh": {"issuing_authority": "A", "recorder_name": "A", "addressees": []},
            "quyet-dinh": {"addressees": [], "recorder_name": "A", "to_superior": False},
            "bien-ban": {"date": "", "place": "A", "addressees": [], "issuing_authority": "A",
                         "to_superior": False},
        }
        for kind, fields in illegal.items():
            for key, value in fields.items():
                with self.subTest(kind=kind, key=key), self.assertRaisesRegex(frame.TuChoi, key):
                    read(dict(sample(kind), **{key: value}), preview=True)
        for value in ("false", 0, None):
            with self.subTest(value=value), self.assertRaisesRegex(frame.TuChoi, "to_superior"):
                read(dict(sample("to-trinh"), to_superior=value))
        data = sample("to-trinh")
        self.assertFalse(any(line.startswith("Kính gửi") for line in frame.expected_lines(read(data))))
        data["to_superior"] = True
        with self.assertRaisesRegex(frame.TuChoi, "addressees"):
            read(data)
        self.assertIn("Kính gửi: [CẦN ĐIỀN: nơi kính gửi]",
                      frame.expected_lines(read(data, preview=True)))
        with self.assertRaisesRegex(frame.TuChoi, "to_superior"):
            read({key: value for key, value in data.items() if key != "to_superior"})
        del data["to_superior"]
        data.update(addressees=["Ban Cây Xanh"], recipients=["Như trên", "Lưu: VT, HC (02)"])
        lines = frame.expected_lines(read(data, preview=True))
        self.assertIn("[CẦN ĐIỀN: tờ trình gửi cấp trên]", lines)
        self.assertIn("Kính gửi: Ban Cây Xanh.", lines)

    def test_number_and_date(self):
        for number, date, date_line in (("05", "2026-02-01", "ngày 01 tháng 02 năm 2026"),
                                        ("115", "2024-02-29", "ngày 29 tháng 02 năm 2024"),
                                        ("10", "2026-03-01", "ngày 01 tháng 3 năm 2026"),
                                        ("", "", "ngày     tháng     năm    ")):
            with self.subTest(number=number, date=date):
                lines = frame.expected_lines(read(dict(sample("to-trinh"), number=number, date=date)))
                self.assertIn(f"Số: {number or '    '}/TTr-SM", lines)
                self.assertIn(f"Hà Nội, {date_line}", lines)
        for key, values in (("number", ("5", "005", "0", "00", "٠٥", 5, "05 ")),
                            ("date", ("2026-02-30", "2025-02-29", "2026-2-01", "0000-01-01"))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaisesRegex(frame.TuChoi, key):
                    read(dict(sample(), **{key: value}), preview=True)

    def test_signature_roles(self):
        cases = [((), ["GIÁM ĐỐC"]), (("Q.",), ["Q. CHỨC VỤ 1"]),
                 *(((role,), [f"{role} CHỨC VỤ 1", "GIÁM ĐỐC"])
                   for role in ("KT.", "TL.", "TUQ.", "TM.")),
                 *(((role, "KT."), [f"{role} CHỨC VỤ 1", "KT. CHỨC VỤ 2", "GIÁM ĐỐC"])
                   for role in ("TM.", "TL."))]
        for authorities, expected in cases:
            with self.subTest(authorities=authorities):
                roles = [dict(authority=role, principal=f"Chức vụ {i}")
                         for i, role in enumerate(authorities, 1)]
                data = read(dict(sample(), parent_org=None, signer_roles=roles))
                self.assertEqual(frame.expected_lines(data)[-(len(expected) + 1):],
                                 [*expected, "Mai Thanh Trúc"])
        for kind in ("cong-van", "to-trinh", "quyet-dinh", "bien-ban"):
            with self.subTest(kind=kind), self.assertRaisesRegex(frame.TuChoi, "signer_roles"):
                read(dict(sample(kind), signer_roles=None), preview=True)
        data = dict(sample(), signer_roles=[dict(authority="Q.", principal="Giám đốc")])
        del data["signer_title"]
        with self.assertRaisesRegex(frame.TuChoi, "signer_title"):
            read(data)
        self.assertIn("[CẦN ĐIỀN: chức vụ người ký]", frame.expected_lines(read(data, preview=True)))

    def test_invalid_role_combinations_and_missing_fields(self):
        for pair in (("KT.", "TM."), ("TUQ.", "KT."), ("Q.", "KT."), ("TM.", "KT.", "TL.")):
            with self.subTest(pair=pair), self.assertRaisesRegex(frame.TuChoi, r'TM\..*KT\..*TL\..*KT\.'):
                read(dict(sample(), signer_roles=[dict(authority=a, principal="A") for a in pair]))
        for authorities in (("KT.",), ("TM.", "KT."), ("TL.", "KT.")):
            for index in range(len(authorities)):
                for key in ("authority", "principal"):
                    roles = [dict(authority=a, principal="A") for a in authorities]
                    del roles[index][key]
                    with self.subTest(roles=roles), self.assertRaisesRegex(
                            frame.TuChoi, rf"signer_roles\[{index + 1}\]\.{key}"):
                        read(dict(sample(), signer_roles=roles), preview=True)

    def test_list_punctuation_is_added_once(self):
        data = dict(sample(), addressees=["- Ban Cây Xanh;", ".- Xưởng A.B.-Tây; - ."],
                    recipients=["- Như trên;", "- Phòng C.;", ";- Lưu: VT, HC (02)."])
        lines = frame.expected_lines(read(data))
        self.assertEqual(lines[7:13], ["Kính gửi:", "- Ban Cây Xanh;", "- Xưởng A.B.-Tây.",
                                      "Nơi nhận:", "- Như trên;", "- Phòng C;"])
        self.assertIn("- Lưu: VT, HC (02).", lines)
        self.assertIn("Kính gửi: Ban Cây Xanh.", frame.expected_lines(read(sample())))

    def test_recipient_rules_by_applies(self):
        for recipients in (["Phòng G"], ["Lưu: VT, HC (02)", "Như trên", "Phòng G"]):
            with self.subTest(recipients=recipients):
                data = dict(sample(), recipients=recipients)
                with self.assertRaisesRegex(frame.TuChoi, "Như trên.*Lưu: VT"):
                    read(data)
                lines = frame.expected_lines(read(data, preview=True))
                self.assertIn("[CẦN ĐIỀN: Như trên]", lines)
                self.assertIn("[CẦN ĐIỀN: Lưu: VT]", lines)
                for applies in ("adapted", "voluntary"):
                    checked = read(dict(data, applies=applies))
                    self.assertTrue(any("Như trên" in warning for warning in checked.warnings))
                    self.assertTrue(any("Lưu: VT" in warning for warning in checked.warnings))
                    self.assertFalse(any("CẦN ĐIỀN" in line for line in frame.expected_lines(checked)))
        checked = read(dict(sample("bien-ban"), recipients=["Lưu: VT"]))
        for field in ("Hồ sơ", "đơn vị soạn thảo", "số bản lưu"):
            self.assertTrue(any(field in warning for warning in checked.warnings))
        self.assertEqual(read(sample("quyet-dinh")).warnings, ())

    def test_header_footer_order(self):
        for kind in ("cong-van", "to-trinh", "quyet-dinh", "bien-ban"):
            with self.subTest(kind=kind):
                data = read(sample(kind))
                header, footer = [[line.text for row in table for cell in row for line in cell]
                                  for table in (data.header, data.footer)]
                self.assertEqual(header[:5], ["HỘI ĐỒI SIM", "TRUNG TÂM SUỐI MÂY",
                                              "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
                                              "Độc lập - Tự do - Hạnh phúc",
                                              f"Số: 05/{sample(kind)['symbol']}"])
                self.assertEqual([len(row) for row in data.header[:2]], [2, 2])
                self.assertEqual(frame.expected_lines(data), header + footer)
                if kind == "bien-ban":
                    self.assertEqual(header[5:], ["BIÊN BẢN", "Lịch sinh hoạt"])
                    self.assertEqual(footer[:5], ["THƯ KÝ", "Lâm Minh Vân", "CHỦ TỌA",
                                                  "Mai Thanh Trúc", "Nơi nhận:"])
                else:
                    self.assertEqual(header[5], "Hà Nội, ngày 01 tháng 02 năm 2026")
                    self.assertEqual(footer[0], "Nơi nhận:")
                    if kind == "cong-van":
                        self.assertEqual(header[6:8], ["V/v Lịch sinh hoạt", "Kính gửi: Ban Cây Xanh."])
                    elif kind == "quyet-dinh":
                        self.assertEqual(header[6:], ["QUYẾT ĐỊNH", "Lịch sinh hoạt",
                                                      "GIÁM ĐỐC TRUNG TÂM SUỐI MÂY"])
                    else:
                        self.assertEqual(header[6:], ["TỜ TRÌNH", "Lịch sinh hoạt"])

    def test_schema_matches_deliverable_examples_and_is_declared(self):
        from jsonschema import Draft202012Validator

        root = Path(__file__).resolve().parents[2]
        name = "shared/schemas/layout-data.schema.json"
        schema = json.loads((root / name).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for kind in ("cong-van", "to-trinh", "quyet-dinh", "bien-ban"):
            self.assertTrue(validator.is_valid(sample(kind)), kind)
        self.assertFalse(validator.is_valid(dict(sample("bien-ban"), date="")))
        self.assertFalse(validator.is_valid(dict(sample("to-trinh"), to_superior=True)))
        self.assertFalse(validator.is_valid(dict(sample(), org="A\n")))
        provenance = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
        self.assertIn(name, provenance["first_party_data"])


class TestDuplicateLines(unittest.TestCase):
    def test_each_kind_has_true_and_false_examples(self):
        cases = {
            "number": (["# **Số:** 05/TTr-SM", "Số 5 / TTr-SM", "Số:     /QĐ-ABC",
                        "Số: ……/QĐ-ABC", "Số: .../QĐ-ABC", "Số ___/CV-A", "Số: 05", "* Số: 05"],
                       ["Số liệu quý 3", "Số 5 đường A", "Số 12/2 đường B", "Số tiền: 50/100", "Số 05"]),
            "addressees": (["**Kính gửi** Ban Cây Xanh", "Kính gửi:", "Kính gửi", "Kính gửi các sở, ngành",
                             "> Kính gửi: Sở A", "- Kính gửi: Sở A", "Kính gửi: các sở, ngành."],
                            ["Kính gửi lời cảm ơn.", "Kính gửi Ban Cây Xanh!", "Kính gửi hàng tháng bằng thư."]),
            "recipients": (["## Nơi nhận:", "Nơi nhận", "Nơi nhận Phòng A"],
                           ["Nơi nhận hàng ở cuối phố.", "Nơi nhận hồ sơ đã chuyển."]),
            "subject": (["**V/v** tổ chức họp", "+ V/v: đề nghị"], ["V/văn bản", "Ghi chú V/v họp"]),
            "date": (["*Thành phố Hồ Chí Minh, ngày 01 tháng 02 năm 2026*",
                      "Hà Nội, ngày     tháng     năm    ", "Hà Nội, ngày ... tháng ... năm 2026",
                      "Hà Nội, ngày … tháng … năm …"],
                     ["Tại Hà Nội, ngày 01 tháng 02 năm 2026 đã có mưa.",
                      "Báo cáo lập tại Hà Nội, ngày 01 tháng 02 năm 2026"]),
            "national_header": (["CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
                                 "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM"],
                                ["Thông tin về Cộng hòa Xã hội Chủ nghĩa Việt Nam"]),
            "motto": (["Độc lập - Tự do - Hạnh phúc", "Độc lập – Tự do — Hạnh phúc"],
                      ["Chúc Độc lập - Tự do - Hạnh phúc."]),
            "document_type": (["# **QUYẾT ĐỊNH**", "TỜ TRÌNH", "BIÊN BẢN", "CÔNG VĂN"],
                              ["**QUYẾT ĐỊNH:**", "BIÊN BẢN HỌP ĐỊNH KỲ", "Tờ trình này"]),
        }
        for kind, (positive, negative) in cases.items():
            for line in positive:
                with self.subTest(kind=kind, line=line):
                    self.assertEqual(frame.frame_line_kind(line), kind)
            for line in negative:
                with self.subTest(kind=kind, line=line):
                    self.assertIsNone(frame.frame_line_kind(line))

    def test_body_errors_keep_source_line_numbers_and_field_names(self):
        raw = dict(sample("quyet-dinh"), signer_roles=[dict(authority="KT.", principal="Chủ nhiệm")])
        data = read(raw, preview=True)
        for line, field in (("**Số** 05/QĐ-SM", "number"), ("**Giám đốc**", "signer_title"),
                            ("KT. Chủ nhiệm", "signer_roles"), ("Mai Thanh Trúc", "signer_name"),
                            ("Trung tâm   Suối Mây", "org"), ("HỘI ĐỒI SIM", "parent_org"),
                            ("Lịch sinh hoạt", "subject"),
                            ("Giám đốc Trung tâm Suối Mây", "issuing_authority")):
            with self.subTest(line=line), self.assertRaisesRegex(frame.TuChoi, rf"dòng 4.*{field}"):
                frame.check_body_duplicates(f"\nMột câu.\r\n\r\n{line}\n", data)
        frame.check_body_duplicates("# QUYẾT ĐỊNH:\n\nGiám đốc đã ký.\n\n05\n\n2026-02-01", data)

    def test_scan_uses_dn5_physical_lines_and_nfc(self):
        data = read(sample())
        start = "---\r\ntitle: Ví dụ\r\n# Kính gửi: Dữ liệu khai\r\n---\r\nMột câu\u2028tiếp câu.\r\n"
        frame.check_body_duplicates(start, data)
        for line, field in (("Kính gửi các sở, ngành", "addressees"), ("Mai Thanh Trúc", "signer_name")):
            with self.subTest(line=line), self.assertRaisesRegex(frame.TuChoi, rf"dòng 6.*{field}"):
                frame.check_body_duplicates(start + normalize("NFD", line), data)
        with self.assertRaisesRegex(frame.TuChoi, "phần khai đầu tệp sai tại dòng 2"):
            frame.check_body_duplicates("---\nTiêu đề: Mẫu\n---\n", data)
