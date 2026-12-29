"""Ca hẹp cho dữ liệu khung, chạy độc lập với Word."""
from codecs import BOM_UTF8
import json
import re
import unittest
from pathlib import Path
from time import perf_counter
from unicodedata import normalize

from shared.scripts import docx_frame as frame, export_docx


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
    def test_list_suffix_matches_original_and_finishes_long_item(self):
        items = ["A", "A ; B . ;", "- A -", "A-", "A - - ; ", "A—", "A .-",
                 "A ; - B ;x", "A\u00a0-\u00a0;.", "A- . ;", "; . - A", "A ; --",
                 "A ; -; - .", "A - -x", "A . -   "]
        expected = []
        for item in items:
            text = re.sub(r"^(?:[.;]\s*|-\s+)+", "", frame._one_line(item, "recipients"))
            expected.append(re.sub(r"(?:\s*[.;]|\s+-)+\s*$", "", text))
        self.assertEqual(expected, frame._clean_list(items, "recipients"))

        long_item = "a" + " ;" * 8192 + " x"
        start = perf_counter()
        self.assertEqual([long_item], frame._clean_list([long_item], "recipients"))
        self.assertLess(perf_counter() - start, 1.0)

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

    def test_text_is_normalized_before_validation_and_rendering(self):
        original = dict(sample(), signer_roles=[dict(authority="KT.", principal="Giám đốc khu")])
        def spaced(text):
            return normalize("NFD", "\u00a0 " + text.replace(" ", "  \u2003") + "   ")

        padded = {field: spaced(value) if isinstance(value, str) else value for field, value in original.items()}
        for field in ("addressees", "recipients"):
            padded[field] = list(map(spaced, original[field]))
        padded["signer_roles"] = [{key: spaced(value) for key, value in original["signer_roles"][0].items()}]
        for preview in (False, True):
            with self.subTest(preview=preview):
                self.assertEqual(read(padded, preview=preview), read(original, preview=preview))
        for value in ("Chủ tọa ", "CHỦ TOẠ", spaced("Chủ toạ")):
            with self.subTest(value=value):
                lines = frame.expected_lines(read(dict(sample("bien-ban"), signer_title=value)))
                self.assertEqual([line for line in lines if line in {"CHỦ TỌA", "CHỦ TOẠ"}],
                                 [" ".join(normalize("NFC", value).upper().split())])

    def test_chair_uses_declared_title_without_changing_role_lines(self):
        roles = [dict(authority="TM.", principal="Hội đồng"), dict(authority="KT.", principal="Trưởng ban")]
        data = dict(sample("bien-ban"), signer_roles=roles)
        for title, expected in ((None, ["CHỦ TỌA"]), ("Giám đốc", ["CHỦ TỌA", "GIÁM ĐỐC"]),
                                ("#> Chủ toạ*", ["#> CHỦ TOẠ*"]), ("Chủ tọa*", ["CHỦ TỌA*"])):
            with self.subTest(title=title):
                values = data if title is None else dict(data, signer_title=title)
                footer = read(values).footer
                chair = [line.text for row in footer[:2] for line in row[1]]
                self.assertEqual(chair, [expected[0], "TM. HỘI ĐỒNG", "KT. TRƯỞNG BAN",
                                         *expected[1:], "Mai Thanh Trúc"])

    def test_each_text_field_preserves_added_characters_or_reports_its_validation(self):
        # Ô lựa chọn, tiền tố ký, số và ngày có quy cách khép kín. Trong bản giao, «Như trên»
        # phải đứng nguyên ở đầu nơi nhận. Dấu đầu mục và ;/. ở biên được kiểm riêng ở ca dấu câu.
        constrained = {"document_type", "applies", "number", "date", "authority"}
        output_fields = {"symbol": "number", "place": "date", "addressees": "addressee",
                         "recipients": "recipient", "principal": "signer_roles"}

        def cells(layout):
            return [list(cell) for table in (layout.header, layout.footer) for row in table for cell in row]

        def assert_layout(layout, expected):
            self.assertEqual(cells(layout), expected)
            lines = frame.expected_lines(layout)
            self.assertEqual(lines, [line.text for cell in expected for line in cell])
            return lines

        addresses = (("addressees", "Kính gửi:"), ("addressee", "- Ban Cây Xanh;"), ("addressee", "- Ban Hoa Đồi."))
        header_tail = {
            "cong-van": ((("subject", "V/v Lịch sinh hoạt"),), (), addresses),
            "to-trinh": ((("document_type", "TỜ TRÌNH"), ("subject", "Lịch sinh hoạt")), addresses),
            "quyet-dinh": ((("document_type", "QUYẾT ĐỊNH"), ("subject", "Lịch sinh hoạt")),
                           (("issuing_authority", "GIÁM ĐỐC TRUNG TÂM SUỐI MÂY"),)),
            "bien-ban": ((("document_type", "BIÊN BẢN"), ("subject", "Lịch sinh hoạt")),),
        }
        number_lines = {
            "cong-van": ("Số: 05/SM-VT", "Số: 115/SM-VT"),
            "to-trinh": ("Số: 05/TTr-SM", "Số: 115/TTr-SM"),
            "quyet-dinh": ("Số: 05/QĐ-SM", "Số: 115/QĐ-SM"),
            "bien-ban": ("Số: 05/BB-SM", "Số: 115/BB-SM"),
        }
        for kind, acting in [*((kind, False) for kind in header_tail), ("cong-van", True)]:
            roles = [dict(authority="Q.", principal="Trưởng ban")] if acting else [
                dict(authority="TM.", principal="Hội đồng"), dict(authority="KT.", principal="Trưởng ban"),
            ]
            data = dict(sample(kind), signer_roles=roles)
            signature = (("signer_roles", "TM. HỘI ĐỒNG"), ("signer_roles", "KT. TRƯỞNG BAN"))
            name = ("signer_name", "Mai Thanh Trúc")
            recipients = ("recipients", "Nơi nhận:")
            if kind == "bien-ban":
                data["signer_title"] = "Chủ toạ"
                data["recipients"].insert(0, "Ban Cây Xanh")
                footer = ((("recorder_title", "THƯ KÝ"),), (("signer_title", "CHỦ TOẠ"), *signature),
                          (("recorder_name", "Lâm Minh Vân"),), (name,),
                          (recipients, ("recipient", "- Ban Cây Xanh;"), ("recipient", "- Lưu: VT, Hồ sơ, HC (02).")))
            else:
                first_recipient = "- Như Điều 3;" if kind == "quyet-dinh" else "- Như trên;"
                signer = (("signer_roles", "Q. TRƯỞNG BAN"), name) if acting else (
                    *signature, ("signer_title", "GIÁM ĐỐC"), name,
                )
                footer = ((recipients, ("recipient", first_recipient), ("recipient", "- Lưu: VT, HC (02).")), signer)
            if kind == "to-trinh":
                data.update(to_superior=True, addressees=["Ban Cây Xanh"], recipients=["Như trên", *data["recipients"]])
            if "addressees" in data:
                data["addressees"].append("Ban Hoa Đồi")
            baseline = [[frame.FrameLine(*line) for line in cell] for cell in (
                (("parent_org", "HỘI ĐỒI SIM"), ("org", "TRUNG TÂM SUỐI MÂY")),
                (("national_header", "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"), ("motto", "Độc lập - Tự do - Hạnh phúc")),
                (("number", number_lines[kind][0]),),
                () if kind == "bien-ban" else (("date", "Hà Nội, ngày 01 tháng 02 năm 2026"),),
                *header_tail[kind], *footer,
            )]
            alternate = baseline.copy()
            alternate[2] = [frame.FrameLine("number", number_lines[kind][1])]
            alternate_data = dict(data, number="115")
            if kind != "bien-ban":
                alternate[3] = [frame.FrameLine("date", "Hà Nội, ngày 04 tháng 3 năm 2026")]
                alternate_data["date"] = "2026-03-04"
            for values, expected in ((data, baseline), (alternate_data, alternate)):
                for preview in (False, True):
                    with self.subTest(kind=kind, acting=acting, number=values["number"], preview=preview):
                        assert_layout(read(values, preview=preview), expected)
            fields = [(key, value, None) for key, value in data.items() if isinstance(value, str)]
            for key in ("addressees", "recipients"):
                fields.extend((key, value, index) for index, value in enumerate(data.get(key, ())))
            fields.extend((key, value, index) for index, role in enumerate(roles) for key, value in role.items())
            for key, value, index in fields:
                for suffix in "*#_†¹":
                    for preview in (False, True):
                        with self.subTest(kind=kind, acting=acting, field=key, index=index, suffix=suffix, preview=preview):
                            supplied = value + suffix
                            if key in {"addressees", "recipients"}:
                                items = data[key].copy()
                                items[index] = supplied
                                modified = dict(data, **{key: items})
                            elif key in {"authority", "principal"}:
                                updated_roles = roles.copy()
                                updated_roles[index] = dict(roles[index], **{key: supplied})
                                modified = dict(data, signer_roles=updated_roles)
                            else:
                                modified = dict(data, **{key: supplied})
                            if key in constrained or (key == "recipients" and value == "Như trên" and not preview):
                                with self.assertRaisesRegex(frame.TuChoi, key):
                                    read(modified, preview=preview)
                                continue
                            expected = [cell.copy() for cell in baseline]
                            hidden_title = acting and key == "signer_title"  # Q. in principal thay chức danh riêng.
                            if not hidden_title:
                                field = output_fields.get(key, key)
                                positions = [(cell, offset) for cell, lines in enumerate(expected)
                                             for offset, line in enumerate(lines) if line.field == field
                                             and (value in line.text or value.upper() in line.text)]
                                self.assertEqual(len(positions), 1, positions)
                                cell, offset = positions[0]
                                line = expected[cell][offset].text
                                printed = line.replace(value, supplied, 1) if value in line else line.replace(value.upper(), supplied.upper(), 1)
                                expected[cell][offset] = frame.FrameLine(field, printed)
                                if kind == "bien-ban" and key == "signer_title" and suffix != "*":
                                    # Các dấu còn lại làm chức danh khác khóa của nhãn chủ tọa mặc định.
                                    expected[cell][offset] = frame.FrameLine(field, "CHỦ TỌA")
                                    expected[cell].append(frame.FrameLine(field, printed))
                                if key == "recipients" and value == "Như trên":
                                    expected[cell].insert(offset, frame.FrameLine(field, "[CẦN ĐIỀN: Như trên]"))
                            lines = assert_layout(read(modified, preview=preview), expected)
                            self.assertEqual(sum(line.count(text) for line in lines for text in {supplied, supplied.upper()}),
                                             0 if hidden_title else 1)

    def test_rejects_xml_noncharacters_and_signing_prefixes(self):
        for preview in (False, True):
            for invalid in ("\ufffe", "\uffff"):
                with self.subTest(invalid=invalid, preview=preview), self.assertRaisesRegex(frame.TuChoi, "org"):
                    read(dict(sample(), org=f"Tên {invalid} thử"), preview=preview)
            for prefix in ("tm.", "q.", "kt.", "tl.", "tuq."):
                for name in (f"{prefix}Trưởng phòng", f" {prefix.upper()} Trưởng phòng"):
                    for field, changes in (("signer_title", {"signer_title": name}),
                                           ("principal", {"signer_roles": [dict(authority="KT.", principal=name)]})):
                        with self.subTest(field=field, name=name, preview=preview), self.assertRaisesRegex(
                                frame.TuChoi, f"{field}.*authority"):
                            read(dict(sample(), **changes), preview=preview)

    def test_preview_preserves_every_remaining_printable_field(self):
        common = ("document_type", "applies", "parent_org", "org", "symbol", "subject", "signer_name", "recipients")
        additional = {
            "cong-van": ("place", "signer_roles", "signer_title", "addressees"),
            "to-trinh": ("place", "signer_roles", "signer_title", "to_superior", "addressees"),
            "quyet-dinh": ("place", "signer_roles", "signer_title", "issuing_authority"),
            "bien-ban": ("recorder_name",),
        }
        for kind, required in additional.items():
            data = sample(kind)
            if kind != "bien-ban":
                data["signer_roles"] = [dict(authority="KT.", principal="Trưởng ban Suối Ngàn")]
            else:
                data["signer_title"] = "Chủ toạ"
            if kind == "to-trinh":
                data.update(to_superior=True, addressees=["Ban Cây Xanh", "Ban Hoa Đồi"],
                            recipients=["Như trên", *data["recipients"]])
            for removed in (*common, *required):
                with self.subTest(kind=kind, removed=removed):
                    incomplete = {key: val for key, val in data.items() if key != removed}
                    if removed == "document_type":
                        omitted = incomplete.keys() & {"place", "date", "recorder_name", "issuing_authority", "to_superior"}
                        with self.assertRaises(frame.TuChoi) as error:
                            read(incomplete, preview=True)
                        for field in {*omitted, "document_type"}:
                            self.assertIn(field, str(error.exception))
                        incomplete = {key: val for key, val in incomplete.items() if key not in omitted}
                    self.assert_prints_supplied_fields(incomplete)
            if kind != "bien-ban":
                self.assert_prints_supplied_fields(dict(data, signer_roles=[dict(authority="Q.", principal="Trưởng ban")]))

    def assert_prints_supplied_fields(self, data):
        lines = "\n".join(frame.expected_lines(read(data, preview=True))).casefold()
        kind = data.get("document_type")
        for field, value in data.items():
            # Hai ô chỉ điều khiển cách dựng. Chức danh Q. do principal in.
            if field in {"applies", "to_superior"} or value is None:
                continue
            if field == "signer_title" and any(role["authority"] == "Q." for role in data.get("signer_roles", [])):
                continue
            if field == "document_type":
                value = {"cong-van": "V/v", "to-trinh": "Tờ trình", "quyet-dinh": "Quyết định", "bien-ban": "Biên bản"}[value]
            elif field == "date":
                value = "ngày 01 tháng 02 năm 2026"
            elif field == "signer_roles":
                value = [f"{role['authority']} {role['principal']}" for role in value]
            for text in value if isinstance(value, list) else [value]:
                self.assertIn(text.casefold(), lines, field)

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
        self.assertIn("Kính gửi: Ban Cây Xanh", lines)

    def test_number_and_date(self):
        for number, date, date_line in (("05", "2026-02-01", "ngày 01 tháng 02 năm 2026"),
                                        ("115", "2024-02-29", "ngày 29 tháng 02 năm 2024"),
                                        ("10", "2026-03-01", "ngày 01 tháng 3 năm 2026"),
                                        ("", "", "ngày     tháng     năm    ")):
            with self.subTest(number=number, date=date):
                lines = frame.expected_lines(read(dict(sample("to-trinh"), number=number, date=date)))
                self.assertIn(f"Số: {number or '    '}/TTr-SM", lines)
                self.assertIn(f"Hà Nội, {date_line}", lines)
        data = sample("to-trinh")
        self.assertEqual(read(dict(data, number=" \u00a0 ", date=" \u2003 ")), read(dict(data, number="", date="")))
        for key, values in (("number", ("5", "005", "0", "00", "٠٥", 5)),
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
        self.assertIn("Kính gửi: Ban Cây Xanh", frame.expected_lines(read(sample())))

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
                    self.assertEqual(footer[:5], ["THƯ KÝ", "CHỦ TỌA", "Lâm Minh Vân",
                                                  "Mai Thanh Trúc", "Nơi nhận:"])
                else:
                    self.assertEqual(header[5], "Hà Nội, ngày 01 tháng 02 năm 2026")
                    self.assertEqual(footer[0], "Nơi nhận:")
                    if kind == "cong-van":
                        self.assertEqual(header[6:8], ["V/v Lịch sinh hoạt", "Kính gửi: Ban Cây Xanh"])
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
    def check_body(self, text, data):
        blocks = export_docx.phan_tich_markdown(text, layout="nd30")
        frame.check_body_duplicates(text, data, blocks=blocks)

    def test_number_and_date_recognize_dashes_and_skip_unfilled_frame_lines(self):
        data = read(sample())
        for dash in "-‐‑‒–—−":
            for text, field in ((f"Bà Rịa {dash} Vũng Tàu, ngày 01 tháng 02 năm 2026", "date"),
                                (f"Số: 05/SM{dash}VT", "number"), (f"- Số 05/SM{dash}VT", "number")):
                with self.subTest(text=text), self.assertRaisesRegex(frame.TuChoi, rf"dòng 1.*{field}"):
                    self.check_body(text, data)
        partial = {key: value for key, value in sample().items() if key not in {"place", "symbol"}}
        self.check_body("Số: 05/[CẦN ĐIỀN: ký hiệu]\n\n[CẦN ĐIỀN: địa danh], ngày 01 tháng 02 năm 2026",
                        read(partial, preview=True))

    def test_each_kind_has_true_and_false_examples(self):
        cases = {
            "number": (["# **Số:** 05/TTr-SM", "Số 5 / TTr-SM", "Số:     /QĐ-ABC",
                        "Số: ……/QĐ-ABC", "Số: .../QĐ-ABC", "Số ___/CV-A", "Số: 05", "* Số: 05"],
                       ["Số liệu quý 3", "Số 5 đường A", "Số 12/2 đường B", "Số tiền: 50/100", "Số 05"]),
            "addressees": (["**Kính gửi** Ban Cây Xanh", "Kính gửi:", "Kính gửi", "Kính gửi các sở, ngành",
                             "> Kính gửi: Sở A", "- Kính gửi: Sở A", "Kính gửi: các sở, ngành."],
                            ["Kính gửi lời cảm ơn.", "Kính gửi Ban Cây Xanh!", "Kính gửi hàng tháng bằng thư."]),
            "recipients": (["## Nơi nhận:", "Nơi nhận", "Nơi nhận Phòng A", "Nơi nhận như trên",
                            "Nơi nhận NHƯ ĐIỀU 3", "Nơi nhận như trên.", "- Lưu: VT, HC (02)."],
                           ["Nơi nhận hàng tại kho", "Nơi nhận hồ sơ đã chuyển.",
                            "Nơi nhận Công văn số 05 là Phòng Kế hoạch."]),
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
        data = read(sample())
        for kind, (positive, negative) in cases.items():
            for line in positive:
                with self.subTest(kind=kind, line=line), self.assertRaisesRegex(frame.TuChoi, rf"dòng 1.*{kind}"):
                    self.check_body(line, data)
            for line in negative:
                with self.subTest(kind=kind, line=line):
                    self.check_body(line, data)

    def test_body_errors_keep_source_line_numbers_and_field_names(self):
        raw = dict(sample("quyet-dinh"), signer_roles=[dict(authority="KT.", principal="Chủ nhiệm")])
        data = read(raw, preview=True)
        for line, field in (("**Số** 05/QĐ-SM", "number"), ("**Giám đốc**", "signer_title"),
                            ("KT. Chủ nhiệm", "signer_roles"), ("Mai Thanh Trúc", "signer_name"),
                            ("Trung tâm   Suối Mây", "org"), ("HỘI ĐỒI SIM", "parent_org"),
                            ("Lịch sinh hoạt", "subject"),
                            ("Giám đốc Trung tâm Suối Mây", "issuing_authority")):
            with self.subTest(line=line), self.assertRaisesRegex(frame.TuChoi, rf"dòng 4.*{field}"):
                self.check_body(f"\nMột câu.\r\n\r\n{line}\n", data)
        self.check_body("# QUYẾT ĐỊNH:\n\nGiám đốc đã ký.\n\n05\n\n2026-02-01", data)

    def test_scan_uses_dn5_physical_lines_and_nfc(self):
        data = read(sample())
        start = "---\r\ntitle: Ví dụ\r\n# Kính gửi: Dữ liệu khai\r\n---\r\nMột câu\u2028tiếp câu.\r\n"
        self.check_body(start, data)
        for line, field in (("Kính gửi: các sở, ngành", "addressees"), ("Mai Thanh Trúc", "signer_name")):
            with self.subTest(line=line), self.assertRaisesRegex(frame.TuChoi, rf"dòng 6.*{field}"):
                self.check_body(start + normalize("NFD", line), data)
        with self.assertRaisesRegex(export_docx.TuChoi, "phần khai đầu tệp sai tại dòng 2"):
            self.check_body("---\nTiêu đề: Mẫu\n---\n", data)

    def test_scan_whole_lists_only(self):
        data = read(dict(sample(), addressees=["Phòng Kế hoạch", "Phòng Kỹ thuật", "Phòng Điều phối"],
                         recipients=["Như trên", "Ban Cây Xanh", "Lưu: VT, HC (02)"]))
        for text, position in (("A\n\n- Như trên;\n- Ban Cây Xanh.\n- Lưu: VT, HC (02).", "dòng 3.*recipients"),
                               ("A\n\n1. Phòng Kế hoạch;\n2. Phòng Kỹ thuật.\n3. Phòng Điều phối.", "dòng 3.*addressees"),
                               ("A\n\n1. Lưu: VT, HC (02).", "dòng 3.*recipients")):
            with self.subTest(text=text), self.assertRaisesRegex(frame.TuChoi, position):
                self.check_body(text, data)
        self.check_body("---\n# Kính gửi: B\ntitle: Mẫu\n---\nĐoạn thân bài.", data)
        self.check_body("Các đơn vị phối hợp gồm:\n- Phòng Kế hoạch;\n- Phòng Kỹ thuật.", data)
        self.check_body("- Phòng Điều phối;\n- Phòng Kế hoạch;\n- Phòng Kỹ thuật.", data)
