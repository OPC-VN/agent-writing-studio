"""Mười sáu tình huống biên tập và giao Word, toàn bộ dữ liệu đều tự tạo."""
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shared.scripts import export_docx as word


ROOT = Path(__file__).resolve().parents[2]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.src = self.home / "final.md"
        self.text = "# AI trong dạy học\n\nBài tập về AI.\n\nCó AI hỗ trợ soạn bài."
        self.src.write_bytes(self.text.encode())
        self.target = self.home / "reader" / "paper.docx"
        self.prov = self.home / "polished.provenance.json"
        self.manifest = self.home / "review-manifest.json"
        self.meta = self.home / "draft.meta.json"
        dump(self.meta, {"schema_version": "1.0", "genre": "essay", "outline_approved": True,
                         "profile_used": None, "model": {"name": "Test writer"},
                         "structure_id": "mo_than_ket", "outline_depth_reached": 3,
                         "machine_written_spans": [{"sentence_id": "s1", "origin": "machine"}]})
        self.origin = {
            "schema_version": "1.0", "genre": "essay",
            "model": {"name": "Test writer", "role": "Soạn câu chữ"},
            "origin": {"sentences_total": 1, "machine_pct": 100,
                       "machine_edited_pct": 0, "human_pct": 0},
            "draft_meta_sha256": digest(self.meta.read_bytes()),
            "stylometric_polish": True, "forensics_score_seen": False,
        }
        dump(self.prov, self.origin)
        h = digest(self.src.read_bytes())
        self.plan = {
            "writing_mode": "ai-drafting", "author": "Tác giả mẫu",
            "claims": [], "edits": [],
            "inventory": [{"location": "P1", "action": "keep", "reason": "Đặt vấn đề cho lớp."}],
            "contributions": {"thesis": "author", "drafting": "ai", "approval": "pending"},
            "approved_outline_ref": "outline.md", "policy": "permitted",
            "review_limit": 3, "rounds_used": 2, "open_issues": [],
            "reviews": {}, "source_sha256": h, "provenance_sha256": digest(self.prov.read_bytes()),
        }
        for key in ("critique", "reading"):
            file = self.home / (key + ".json")
            report = {"source_sha256": h, "summary": "Bài tập đo năng lực tự làm."}
            if key == "critique":
                report.update(schema_version="1.0", genre="essay", blind_referee=True,
                              criteria_scores=[{"id": "evidence", "score": 70,
                                                "question": "Có ví dụ?", "evidence": "Bài tập"}],
                              lenses_run=["claim_check"], findings=[], must_fix=[],
                              limitations=["Chưa thử trong lớp."])
            else:
                report.update(blind=True, open_issues=[], reader_decision="Thử bài tập")
            dump(file, report)
            self.plan["reviews"][key] = digest(file.read_bytes())
        (self.home / "outline.md").write_text("Mục đích bài tập", encoding="utf-8")
        self.plan["outline_sha256"] = digest((self.home / "outline.md").read_bytes())
        dump(self.manifest, self.plan)

    def review(self):
        path = ROOT / "shared/scripts/editorial.py"
        self.assertTrue(path.is_file(), "Thiếu bước kiểm tra nội dung theo phiên bản")
        return load(path)

    def deliver(self, mode="document-only", *extra):
        dump(self.manifest, self.plan)
        args = [str(self.src), "--out", str(self.target), "--review", str(self.manifest),
                "--delivery", mode, "--provenance", str(self.prov), *map(str, extra)]
        output = io.StringIO()
        with contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            try:
                status = word.main(args)
            except SystemExit as exc:
                self.fail(f"Thiếu chế độ xuất đã kiểm tra ({exc.code}): {output.getvalue()}")
        self.message = output.getvalue()
        return status


class EditorialTests(Case):
    def test_01_old_review_does_not_approve_rewrite(self):
        self.src.write_text("Đoạn mới.\n\nLập luận khác.", encoding="utf-8")
        self.plan["source_sha256"] = digest(self.src.read_bytes())
        self.assertNotEqual(0, self.deliver())
        self.assertIn("critique", self.message)
        self.assertFalse(self.target.exists())
        self.assertTrue(word.phan_tich_markdown(self.src.read_text(encoding="utf-8")))

    def test_02_change_of_certainty(self):
        ed = self.review()
        before = "Tôi mong học viên giải thích được."
        after = "Tôi biết học viên đã hiểu."
        self.assertEqual("02-cowriter:round2", ed.meaning_route(before, after))
        self.assertIsNone(ed.meaning_route(before, "Tôi mong học viên tự giải thích được."))
        self.assertEqual("02-cowriter:round2", ed.meaning_route("A", "B", "scope"))

    def test_03_lesson_plan_is_not_observation(self):
        ed = self.review()
        claim = {"kind": "experience", "basis": "lesson-plan", "text": "Học viên đã gọi điện."}
        self.assertIn("experience", ed.claim_issues([claim]))
        self.assertFalse(ed.claim_issues([dict(claim, kind="example")]))
        self.assertFalse(ed.claim_issues([dict(claim, basis="author-confirmed", locator="ghi âm 01")]))

    def test_04_author_voice(self):
        ed = self.review()
        result = ed.scan("Mai gọi cho lớp. Mai kiểm tra lại.", "Mai")
        self.assertEqual([1], result["voice"])
        self.assertFalse(ed.scan("Mai gọi cho lớp rồi kiểm tra lại.", "Mai")["voice"])
        self.assertEqual("Mai", result["address"])

    def test_05_functional_repetition(self):
        text = "Vì sao?\n\nNghiên cứu A cho biết.\n\nNên làm gì?\n\n" \
               "Thế nào?\n\nKhảo sát B kết luận.\n\nKhi nào đổi?"
        findings = self.review().scan(text)["sequences"]
        self.assertEqual([[1, 2, 3], [4, 5, 6]], [f["paragraphs"] for f in findings])
        self.assertTrue(all(f["reason"] for f in findings))

    def test_06_references_outside_lists(self):
        text = "- Tìm\n- Đọc\n- Soạn\n\n- Dừng\n- Giữ\n- Mở rộng\n\n## Tài liệu tham khảo\n"
        text += "\n".join(f"{i}. Nguồn {i}" for i in range(1, 8))
        self.assertEqual([3, 3], self.review().scan(text)["lists"])
        counters = load(ROOT / "skills/05-forensics/scripts/counters.py")
        self.assertEqual([3, 3], counters.analyse(text)["G1_khuon_hinh_thuc"]["bullet_symmetry"]["blocks"])

    def test_07_only_real_unsupported_claim(self):
        claims = [{"kind": "source", "locator": "Bài A, bảng 2"},
                  {"kind": "result", "text": "Tăng 12%", "source_index": 0},
                  {"kind": "example", "text": "Giả sử 15%"},
                  {"kind": "identifier", "text": "10.1234/xx"},
                  {"kind": "result", "text": "Tăng 45%"}]
        self.assertEqual({"result": [4]}, self.review().claim_issues(claims))

    def test_08_unchanged_factor(self):
        ed = self.review()
        arms = [{"store": "common", "assistant": False}, {"store": "common", "assistant": True}]
        self.assertIn("store", ed.unmeasured(arms, ["store", "assistant"]))
        self.assertEqual([], ed.unmeasured(arms, ["assistant"]))

    def test_09_pilot_default_hold(self):
        ed = self.review()
        good = dict(cost=True, independent=True, evidence=True, updates=True, incident="clear")
        self.assertEqual("advance", ed.decision(good))
        for change in ({"incident": "open"}, {"independent": None}, {"cost": False}):
            self.assertEqual("hold", ed.decision({**good, **change}))
        self.assertEqual("stop", ed.decision({**good, "incident": "critical"}))
        self.assertEqual("hold", ed.decision({}))

    def test_10_rerun_archives_resolved_warning(self):
        polish = load(ROOT / "skills/04-humanizer/scripts/polish_check.py")
        diff = self.home / "polish.diff.json"
        dump(diff, {"facts_added": [], "facts_removed": [], "edits": [],
                    "warnings": ["Nhắc riêng"], "metadata": {"stylometric_polish": True}})
        args = ["--before", str(self.src), "--after", str(self.src), "--diff", str(diff)]
        with contextlib.redirect_stdout(io.StringIO()):
            polish.main(args)
            self.assertIn("Không có bản tự khai", diff.read_text(encoding="utf-8"))
            polish.main(args + ["--provenance", str(self.prov)])
        result = json.loads(diff.read_bytes())
        self.assertIn("Nhắc riêng", result["warnings"])
        self.assertNotIn("Không có bản tự khai", str(result["warnings"]))
        self.assertIn("Không có bản tự khai", str(result["warning_history"]))


@unittest.skipUnless(importlib.util.find_spec("docx"), "Cần python-docx để đọc lại tệp")
class DeliveryTests(Case):
    def read(self):
        import docx
        return docx.Document(self.target)

    def receipt(self):
        key = digest(self.target.read_bytes())
        path = self.home / "deliveries" / (key + ".json")
        receipt = json.loads(path.read_bytes())
        self.assertEqual(key, receipt["document"]["sha256"])
        return receipt

    def doi_bai_da_duyet(self, text):
        self.src.write_text(text, encoding="utf-8")
        source_sha = self.review().content_hash(text)
        self.plan["source_sha256"] = source_sha
        for key in ("critique", "reading"):
            path = self.home / f"{key}.json"
            dump(path, dict(json.loads(path.read_bytes()), source_sha256=source_sha))
            self.plan["reviews"][key] = digest(path.read_bytes())

    def test_nd30_bang_dap_an_va_tu_choi_khi_giao(self):
        from tests.shared.test_export_docx import MAU_ND30, MAU_ND30_TU_CHOI, MAU_SAO_TRUOC_TIEU_DE, chu_va_nhan_word

        for i, (bai, want) in enumerate(MAU_ND30):
            with self.subTest(bai=bai):
                self.target = self.home / f"mau-{i}" / "paper.docx"
                self.doi_bai_da_duyet(bai)
                self.assertEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
                self.assertEqual(chu_va_nhan_word(self.read()), want)
        before = set(self.home.glob("deliveries/*.json"))
        for i, (bai, dong) in enumerate(MAU_ND30_TU_CHOI):
            with self.subTest(bai=bai):
                self.target = self.home / f"tu-choi-{i}" / "paper.docx"
                self.doi_bai_da_duyet(bai)
                self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
                self.assertIn(f"dòng {dong}", self.message)
                self.assertIn("Hãy", self.message)
                if (bai, dong) in MAU_SAO_TRUOC_TIEU_DE:
                    self.assertIn("# **Tên mục**", self.message)
                self.assertFalse(self.target.parent.exists())
                self.assertEqual(set(self.home.glob("deliveries/*.json")), before)

    def test_giao_bao_sao_don_dung_dong_va_chi_o_nd30(self):
        from tests.shared.test_export_docx import BAI_BAO_SAO_DON, BAO_SAO_DON

        self.doi_bai_da_duyet(BAI_BAO_SAO_DON)
        for layout, want in (("nd30", [BAO_SAO_DON]), ("default", [])):
            with self.subTest(layout=layout):
                self.target = self.home / f"canh-bao-{layout}" / "paper.docx"
                self.assertEqual(0, self.deliver("full", "--layout", layout), self.message)
                self.assertEqual([line for line in self.message.splitlines() if line.startswith("Lưu ý:")], want)

    def test_giao_bat_bo_doc_gia_bo_sao_don_hoac_dau_tieu_de(self):
        for bai, doan, cuoi, dong, hint in (
            ("a *b* c", [word.Doan("a "), word.Doan("b", nghieng=True), word.Doan(" c")], 1, 1, "Hãy"),
            ("*# Mục*", [word.Doan("Mục", nghieng=True)], 1, 1, "# **Tên mục**"),
            ("A\n*# Mục*", [word.Doan("A Mục", nghieng=True)], 2, 2, "# **Tên mục**"),
        ):
            with self.subTest(bai=bai):
                self.doi_bai_da_duyet(bai)
                khoi = [{"loai": "doan", "muc": 0, "dong_dau": 1, "dong_cuoi": cuoi, "doan": doan}]
                with patch.object(word, "chia_khoi_markdown", return_value=khoi):
                    self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
                self.assertIn(f"dòng {dong}", self.message)
                self.assertIn(hint, self.message)
                self.assertFalse(self.target.parent.exists())
                self.assertFalse((self.home / "deliveries").exists())

    def test_publish_default_nhan_ham_python_mot_doi_so(self):
        self.doi_bai_da_duyet("3. *Khoản ba.*")
        dump(self.manifest, self.plan)
        word.CHECKED.publish(self.src, self.target, str(self.prov), str(self.manifest), "full", None,
                             lambda b: word.dung_tai_lieu(b), lambda t: word.phan_tich_markdown(t))
        self.assertEqual(["Khoản ba."], [p.text for p in self.read().paragraphs])
        self.assertTrue(self.read().paragraphs[0].runs[0].italic)
        self.assertNotIn("layout", self.receipt())

    def test_publish_goi_thang_hai_ham_that_o_ca_hai_layout(self):
        for layout in ("default", "nd30"):
            with self.subTest(layout=layout):
                self.target = self.home / f"truc-tiep-{layout}" / "paper.docx"
                self.doi_bai_da_duyet("3. **Khoản ba.**")
                dump(self.manifest, self.plan)
                word.CHECKED.publish(self.src, self.target, str(self.prov), str(self.manifest),
                                     "full", None, word.dung_tai_lieu, word.phan_tich_markdown, layout=layout)
                text = "3. Khoản ba." if layout == "nd30" else "Khoản ba."
                self.assertEqual([text], [p.text for p in self.read().paragraphs])
                self.assertEqual(self.receipt().get("layout"), {"name": "nd30"} if layout == "nd30" else None)

    def test_giao_tu_choi_bo_doc_gia_bo_cum_sao_nguyen_van(self):
        from tests.shared.test_export_docx import MAU_SAO_IN_NGUYEN_ND30

        for bai in MAU_SAO_IN_NGUYEN_ND30:
            if bai.count("**") < 2:
                continue
            with self.subTest(bai=bai):
                self.doi_bai_da_duyet(bai)
                khoi = [{"loai": "doan", "muc": 0, "dong_dau": 1, "dong_cuoi": 1,
                         "doan": [word.Doan(bai.replace("*", ""), dam=True)]}]
                with patch.object(word, "chia_khoi_markdown", return_value=khoi):
                    self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
                self.assertIn("dòng 1", self.message)
                self.assertFalse(self.target.parent.exists())
                self.assertFalse((self.home / "deliveries").exists())

    def test_nd30_giao_tu_choi_quy_cach_sai_truoc_bien_nhan(self):
        dump(self.manifest, self.plan)
        with self.assertRaisesRegex(word.TuChoi, "co_chu|le_trai_cm"):
            word.giao(self.src, self.target, self.prov, review=self.manifest,
                      quy_cach={"layout": "nd30", "co_chu": 10, "le_trai_cm": 1})
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_nd30_giao_co_kiem_giu_khoan_va_bien_nhan(self):
        self.doi_bai_da_duyet("3. Khoản ba\na) Một\nb) Hai\n8. Khoản tám.")
        self.assertEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
        document = self.read()
        self.assertEqual(["3. Khoản ba", "a) Một", "b) Hai", "8. Khoản tám."],
                         [p.text for p in document.paragraphs])
        self.assertEqual(14, document.styles["Normal"].font.size.pt)
        receipt = self.receipt()
        self.assertEqual({"name": "nd30"}, receipt["layout"])
        self.assertEqual(receipt, json.loads(self.target.with_suffix(".provenance.json").read_bytes()))

    def test_default_bien_nhan_cu_khong_co_layout(self):
        self.assertEqual(0, self.deliver("full", "--layout", "default"), self.message)
        self.assertNotIn("layout", self.receipt())

    def test_nd30_giao_co_kiem_chuan_hoa_dau_dong_va_giu_so_khoan(self):
        self.doi_bai_da_duyet("3. Khoản ba\n* Một\n+ Hai\n- Ba\nđ) Điểm.")
        self.assertEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertEqual(["3. Khoản ba", "- Một", "+ Hai", "- Ba", "đ) Điểm."],
                         [p.text for p in self.read().paragraphs])
        self.assertEqual({"name": "nd30"}, self.receipt()["layout"])

    def test_khuon_bien_nhan_chi_nhan_layout_nd30_khong_khung(self):
        from jsonschema import Draft202012Validator

        schema = json.loads((ROOT / "shared/schemas/provenance.schema.json").read_bytes())
        validator = Draft202012Validator(schema)
        self.assertTrue(validator.is_valid(self.origin))
        for layout in ({}, {"name": "default"}, {"name": "nd30", "data_sha256": "0" * 64},
                       {"name": "nd30", "khong_biet": 1}):
            with self.subTest(layout=layout):
                self.assertFalse(validator.is_valid(dict(self.origin, layout=layout)))
        self.assertTrue(validator.is_valid(dict(self.origin, layout={"name": "nd30"})))

    def test_tu_choi_ho_so_dau_vao_co_layout(self):
        dump(self.prov, dict(self.origin, layout={"name": "nd30"}))
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())
        self.assertNotEqual(0, self.deliver("full"), self.message)
        self.assertIn("layout", self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_word_va_chu_du_kien_theo_ham_chia_khoi(self):
        self.doi_bai_da_duyet("7. Đoạn thay thế.")
        khoi_gia = [{"loai": "danh_so", "muc": 0, "dong_dau": 1, "dong_cuoi": 1,
                     "ky_hieu": "7.", "doan": [word.Doan("Đoạn  thay thế.")]}]
        with patch.object(word, "chia_khoi_markdown", return_value=khoi_gia, create=True):
            self.assertEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertEqual(["7. Đoạn  thay thế."], [p.text for p in self.read().paragraphs])

    def test_giao_nd30_bat_bo_doc_bo_chu_trong_cung_mot_khoi(self):
        bai = "# **Quyết định**\n\nHệ số H7×K2 chỉ áp dụng cho tổ B."
        self.doi_bai_da_duyet(bai)
        khoi = word.phan_tich_markdown(bai, layout="nd30")
        khoi[1]["doan"] = [word.Doan("Hệ số H7K2 chỉ áp dụng cho tổ B.")]
        with patch.object(word, "chia_khoi_markdown", return_value=khoi):
            self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertIn("dòng 3", self.message)
        self.assertIn("Hãy", self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_publish_truyen_layout_cho_hai_ham_va_bat_ban_dung_lech(self):
        self.doi_bai_da_duyet("Giữ nguyên nội dung.")
        dump(self.manifest, self.plan)
        layouts = []

        def parse(text, *, layout="default"):
            layouts.append(layout)
            return word.phan_tich_markdown(text, layout=layout)

        def render(blocks, *, layout="default"):
            layouts.append(layout)
            return word.dung_tai_lieu(blocks, {"layout": "default"})

        with self.assertRaisesRegex(ValueError, "kiểu.*nd30"):
            word.CHECKED.publish(self.src, self.target, str(self.prov), str(self.manifest),
                                 "full", None, render, parse, layout="nd30")
        self.assertEqual(["nd30", "nd30"], layouts)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_nd30_giao_van_ban_hanh_chinh_dai_du_chu(self):
        bai = (
            "---\ntitle: Mẫu\n---\n# Quyết định về việc áp dụng tỷ lệ\n\n"
            "Căn cứ Điều 5 Luật số 05/2026/QH15 ngày 01/01/2026;\n\n"
            "Căn cứ văn bản số 08/QĐ-ABC ngày 02/02/2026\ncủa đơn vị đề xuất;\n\n"
            "Theo đề nghị của bộ phận chuyên môn.\n\n**QUYẾT ĐỊNH:**\n"
            "Điều 1. Phạm vi và đối tượng\n"
            "**3.** Áp dụng với mã HS_01_2026 và nhóm «Thử nghiệm».\n"
            "a) Hệ số 2*3*4 và tỷ lệ 12,5%.\n"
            "Tỷ lệ này áp dụng từ ngày 03/03/2026.\n"
            "**đ) Nhóm còn lại** dùng 10 * 20 * 30 và giữ [1](không áp dụng cho A).\n"
            "Điều 2. Hiệu lực\n"
            "8. Đơn vị thực hiện theo [quy trình](huong-dan.md \"Hướng dẫn\") từ ngày 05/03/2026.\n"
            "   * Biểu mẫu số 01/BB-ABC.\n"
            "   + Đính kèm căn cứ và hồ sơ.\n"
        )
        self.doi_bai_da_duyet(bai)
        self.assertEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertEqual([p.text for p in self.read().paragraphs], [
            "Quyết định về việc áp dụng tỷ lệ",
            "Căn cứ Điều 5 Luật số 05/2026/QH15 ngày 01/01/2026;",
            "Căn cứ văn bản số 08/QĐ-ABC ngày 02/02/2026 của đơn vị đề xuất;",
            "Theo đề nghị của bộ phận chuyên môn.",
            "QUYẾT ĐỊNH:", "Điều 1. Phạm vi và đối tượng",
            "3. Áp dụng với mã HS_01_2026 và nhóm «Thử nghiệm».",
            "a) Hệ số 2*3*4 và tỷ lệ 12,5%. Tỷ lệ này áp dụng từ ngày 03/03/2026.",
            "đ) Nhóm còn lại dùng 10 * 20 * 30 và giữ [1](không áp dụng cho A).",
            "Điều 2. Hiệu lực",
            '8. Đơn vị thực hiện theo [quy trình](huong-dan.md "Hướng dẫn") từ ngày 05/03/2026.',
            "- Biểu mẫu số 01/BB-ABC.", "+ Đính kèm căn cứ và hồ sơ.",
        ])

    def test_giao_nd30_tu_choi_khi_word_lam_mat_so_khoan(self):
        self.doi_bai_da_duyet("3. Khoản ba.")
        dung_tai_lieu = word.dung_tai_lieu

        def mat_so(khoi, quy_cach=None, *, layout=None):
            doc = dung_tai_lieu(khoi, quy_cach, layout=layout)
            doc.paragraphs[0].text = "Khoản ba."
            return doc

        with patch.object(word, "dung_tai_lieu", mat_so):
            self.assertNotEqual(0, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertIn("Word khác nội dung dự kiến", self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_giao_nd30_kiem_chu_tu_word_da_doc_lai(self):
        from docx.document import Document

        self.doi_bai_da_duyet("Khoản của Sở A.")
        save = Document.save

        def mat_chu_khi_luu(doc, target):
            doc.paragraphs[0].text = "Khoản."
            save(doc, target)

        with patch.object(Document, "save", mat_chu_khi_luu):
            self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertIn("dòng 1", self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_giao_default_khong_goi_kiem_chu_word(self):
        with patch.object(word.CHECKED, "kiem_chu_word", create=True,
                          side_effect=AssertionError("Kiểu mặc định gọi phép kiểm")) as kiem:
            self.assertEqual(0, self.deliver("full", "--layout", "default"), self.message)
        kiem.assert_not_called()

    def test_dn5_giao_co_kiem_tu_choi_ma_2_khong_tao_tep(self):
        for dong in ("Văn bản thường.", "Kính gửi: Sở A", "Số: 05/QĐ-ABC"):
            with self.subTest(dong=dong):
                self.doi_bai_da_duyet(f"---\ntitle: Mẫu\n{dong}\nDòng sai sau.\n...\nThân bài.")
                self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
                self.assertIn("dòng 3", self.message)
                self.assertIn("Hãy", self.message)
                self.assertFalse(self.target.parent.exists())
                self.assertFalse((self.home / "deliveries").exists())

    def test_dn5_giao_co_kiem_tu_choi_tieu_de_khong_co_khoa(self):
        self.doi_bai_da_duyet("---\n# Quyết định về việc A\n---\nThân.")
        self.assertEqual(2, self.deliver("full", "--layout", "nd30"), self.message)
        self.assertIn("dòng 2", self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_11_document_only_preserves_receipt(self):
        self.assertEqual(0, self.deliver(), self.message)
        self.assertEqual([self.target], list(self.target.parent.iterdir()))
        receipt = self.receipt()
        self.assertEqual("author", receipt["contributions"]["thesis"])
        self.assertEqual(self.origin["model"], receipt["model"])
        self.assertEqual(self.origin["origin"], receipt["origin"])

    def test_12_disclosure_and_subject_retained(self):
        self.plan.update(policy="required", disclosure="Có AI hỗ trợ soạn bài.")
        self.assertEqual(0, self.deliver(), self.message)
        self.assertEqual(["AI trong dạy học", "Bài tập về AI.", self.plan["disclosure"]],
                         [p.text for p in self.read().paragraphs])
        self.plan.update(disclosure="Công bố khác")
        self.target = self.target.with_name("second.docx")
        self.assertNotEqual(0, self.deliver())
        self.assertFalse(self.target.exists())

    def test_13_author_original_rejects_new_sentence(self):
        original = self.home / "original.md"
        original.write_text("Đoạn gốc.\n\n| a | b |\n\n[^1]: Nguồn", encoding="utf-8")
        before = original.read_bytes()
        self.plan.update(writing_mode="author-only", original_sha256=digest(before))
        self.plan["author_confirmation"] = {
            "no_machine_written_or_edited_sentences": True, "source_sha256": self.plan["source_sha256"],
        }
        self.assertNotEqual(0, self.deliver("author-original", "--original", original))
        self.assertIn("bản gốc", self.message)
        self.assertEqual(before, original.read_bytes())
        self.assertFalse(self.target.exists())

    def test_14_approval_does_not_reclassify(self):
        self.plan["contributions"]["approval"] = "approved"
        self.plan["author"] = "Người duyệt"
        self.assertEqual(0, self.deliver("full"), self.message)
        self.assertEqual(self.plan["author"], self.read().core_properties.author)
        delivered = json.loads(self.target.with_suffix(".provenance.json").read_bytes())
        self.assertEqual(self.origin["origin"], delivered["origin"])
        self.assertEqual(self.receipt(), delivered)

    def test_15_missing_or_mismatched_record(self):
        self.prov.unlink()
        self.assertNotEqual(0, self.deliver())
        dump(self.prov, dict(self.origin, genre="other"))
        self.assertNotEqual(0, self.deliver())
        dump(self.prov, self.origin)
        dump(self.meta, {})
        self.assertNotEqual(0, self.deliver())
        self.assertFalse(self.target.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_16_real_timestamp(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        self.assertEqual(0, word.main([str(self.src), "--out", str(self.target)]))
        props = self.read().core_properties
        for value in (props.created, props.modified):
            self.assertLess(abs((value.replace(tzinfo=datetime.timezone.utc) - now).total_seconds()), 30)

    def test_native_original_retains_references(self):
        original = self.home / "original.md"
        self.src.write_bytes("# Mẫu\n\n| Số | Giá trị |\n| 1 | 8% |\n\n[^1]: [Nguồn](https://example.org)".encode())
        original.write_bytes(self.src.read_bytes())
        self.plan.update(writing_mode="author-only", original_sha256=digest(original.read_bytes()),
                         source_sha256=digest(self.src.read_bytes()))
        self.plan["author_confirmation"] = {
            "no_machine_written_or_edited_sentences": True, "source_sha256": self.plan["source_sha256"],
        }
        self.plan["contributions"]["drafting"] = "author"
        for name in ("reading", "critique"):
            path = self.home / f"{name}.json"
            dump(path, {**json.loads(path.read_bytes()), "source_sha256": self.plan["source_sha256"]})
            self.plan["reviews"][name] = digest(path.read_bytes())
        dump(self.meta, {**json.loads(self.meta.read_bytes()), "machine_written_spans": []})
        self.origin["origin"].update(machine_pct=0, human_pct=100)
        self.origin.update(writing_mode="author-only", stylometric_polish=False,
                           draft_meta_sha256=digest(self.meta.read_bytes()))
        dump(self.prov, self.origin)
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())
        self.assertEqual(0, self.deliver("author-original", "--original", original), self.message)
        text = "\n".join(p.text for p in self.read().paragraphs)
        for token in ("8%", "[^1]", "https://example.org"):
            self.assertIn(token, text)
        self.assertFalse(self.receipt()["stylometric_polish"])

    def test_author_only_record_needs_no_outline_claims(self):
        original = self.home / "original.md"
        original.write_bytes(self.src.read_bytes())
        self.plan.update(writing_mode="author-only", original_sha256=digest(original.read_bytes()))
        self.plan["author_confirmation"] = {
            "no_machine_written_or_edited_sentences": True, "source_sha256": self.plan["source_sha256"],
        }
        self.plan["contributions"].update(drafting="author", approval="approved")
        dump(self.meta, {"schema_version": "1.0", "genre": "essay", "writing_mode": "author-only",
                         "machine_written_spans": [], "model": {"name": "Test writer"}, "profile_used": None})
        self.origin["origin"].update(machine_pct=0, human_pct=100)
        self.origin.update(writing_mode="author-only", stylometric_polish=False,
                           draft_meta_sha256=digest(self.meta.read_bytes()))
        dump(self.prov, self.origin)
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())
        self.assertEqual(0, self.deliver("author-original", "--original", original), self.message)

    def test_record_mode_differs_from_delivery_plan(self):
        dump(self.meta, {"schema_version": "1.0", "genre": "essay", "writing_mode": "author-only",
                         "machine_written_spans": [], "model": {"name": "Test writer"}, "profile_used": None})
        self.origin["draft_meta_sha256"] = digest(self.meta.read_bytes())
        dump(self.prov, self.origin)
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())
        checked = load(ROOT / "shared/scripts/checked_delivery.py")
        with self.assertRaisesRegex(ValueError, "Chế độ viết trong bản tự khai khác kế hoạch giao"):
            checked.check_origin(self.home, self.plan, self.prov)

    def test_context_mode_differs_from_delivery_plan(self):
        checked = load(ROOT / "shared/scripts/checked_delivery.py")
        context = self.home / "context.json"
        for same in ({"genre": "essay"}, {"writing_mode": "ai-drafting"}):
            with self.subTest(context=same):
                dump(context, same)
                checked.check_origin(self.home, self.plan, self.prov)
        dump(context, {"writing_mode": "co-writing"})
        with self.assertRaisesRegex(ValueError, "Chế độ viết trong context.json khác kế hoạch giao"):
            checked.check_origin(self.home, self.plan, self.prov)

    def test_author_only_needs_the_authors_confirmation(self):
        for relative, needle in (
                ("skills/02-cowriter/references/06-continuity.md",
                 "Chỉ khai vậy khi tác giả xác nhận không câu nào do máy viết hay sửa; có câu máy thì dùng "
                 "`co-writing` hoặc `ai-drafting`; chưa rõ thì hỏi."),
                ("skills/01-context-architect/references/06-authorship.md",
                 "chỉ chọn `author-only` khi tác giả xác nhận không câu nào do máy viết hay sửa")):
            with self.subTest(file=relative):
                self.assertIn(needle, (ROOT / relative).read_text(encoding="utf-8"))

    def test_holds_and_conflicts(self):
        for override in ({"open_issues": ["Nguồn"]}, {"rounds_used": 4}, {"review_limit": 0},
                         {"policy": "unknown"}, {"policy": "required"}, {"policy": "wrong"},
                         {"claims": [{"kind": "result", "text": "18%"}]},
                         {"edits": [{"before": "A", "after": "B", "meaning": "scope"}]},
                         {"pilot": {"arms": [{"a": 1}, {"a": 1}], "factors": ["a"],
                                    "results": {}, "recommendation": "advance"}},
                         {"author": "  "}, {"approved_outline_ref": "missing.md"}):
            with self.subTest(override=override):
                previous = self.plan
                self.plan = {**previous, **override}
                self.assertNotEqual(0, self.deliver(), self.message)
                self.assertFalse(self.target.exists())
                self.plan = previous
        self.assertEqual(0, self.deliver(), self.message)
        before = self.target.read_bytes()
        self.assertNotEqual(0, self.deliver())
        self.assertEqual(before, self.target.read_bytes())

    def test_weak_review_and_missing_inventory_rejected(self):
        previous = self.plan.pop("inventory")
        self.assertNotEqual(0, self.deliver(), "Phải rà toàn bài trước khi giao")
        self.plan["inventory"] = previous
        path = self.home / "critique.json"
        dump(path, {"summary": "Được", "source_sha256": self.plan["source_sha256"]})
        self.plan["reviews"]["critique"] = digest(path.read_bytes())
        self.assertNotEqual(0, self.deliver())
        self.assertFalse(self.target.exists())

    def test_receipt_conflict(self):
        self.origin["document"] = {"file": "old.docx", "sha256": "0" * 64}
        dump(self.prov, self.origin)
        self.plan.update(provenance_sha256=digest(self.prov.read_bytes()))
        self.assertNotEqual(0, self.deliver(), "Không dùng hồ sơ đã gắn tệp Word khác")

    def test_source_count_and_disclosure(self):
        self.plan.update(policy="required", disclosure="AI")
        self.assertNotEqual(0, self.deliver())
        self.plan.update(policy="permitted")
        self.origin["origin"]["sentences_total"] = 100
        dump(self.prov, self.origin)
        self.plan.update(provenance_sha256=digest(self.prov.read_bytes()))
        self.assertNotEqual(0, self.deliver())

    def test_no_preview_overwrite(self):
        self.assertEqual(0, self.deliver("full"), self.message)
        self.assertNotEqual(0, word.main([str(self.src), "--out", str(self.target)]))
        self.receipt()


@unittest.skipUnless(importlib.util.find_spec("docx"), "Cần python-docx để đọc lại tệp")
class AuthorConfirmationTests(Case):
    def setUp(self):
        super().setUp()
        self.original = self.home / "original.md"
        self.prepare_author_only()

    def prepare_author_only(self):
        content = self.review().content_hash(self.src.read_text(encoding="utf-8"))
        self.original.write_bytes(self.src.read_bytes())
        self.plan.update(writing_mode="author-only", source_sha256=content,
                         original_sha256=digest(self.original.read_bytes()))
        self.plan["contributions"]["drafting"] = "author"
        self.plan.pop("outline_sha256", None)
        self.plan.pop("approved_outline_ref", None)
        for name in ("reading", "critique"):
            path = self.home / f"{name}.json"
            dump(path, dict(json.loads(path.read_bytes()), source_sha256=content))
            self.plan["reviews"][name] = digest(path.read_bytes())
        dump(self.meta, {"schema_version": "1.0", "genre": "essay", "writing_mode": "author-only",
                         "machine_written_spans": [], "model": {"name": "Test writer"}, "profile_used": None})
        self.origin["origin"].update(machine_pct=0, human_pct=100)
        self.origin.update(writing_mode="author-only", stylometric_polish=False, source_sha256=content,
                           draft_meta_sha256=digest(self.meta.read_bytes()))
        dump(self.prov, self.origin)
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())

    def confirm(self, statement=True, source_sha256=None):
        self.plan["author_confirmation"] = {
            "no_machine_written_or_edited_sentences": statement,
            "source_sha256": self.plan["source_sha256"] if source_sha256 is None else source_sha256,
        }

    def test_author_only_nd30_giu_nguyen_tung_dong_va_khong_cat_dau_tep(self):
        from docx import Document

        text = "---\nKính gửi: Sở A\nSố: 05/QĐ-ABC\n...\n\n# **Chữ gốc**\n3. Khoản\na) Điểm  \n"
        self.src.write_text(text, encoding="utf-8")
        self.prepare_author_only()
        self.confirm()
        self.assertEqual(0, self.deliver("author-original", "--original", self.original,
                                         "--layout", "nd30"), self.message)
        document = Document(self.target)
        self.assertEqual(text.split("\n"), [p.text for p in document.paragraphs])
        self.assertEqual(14, document.styles["Normal"].font.size.pt)

    def assert_refused_without_writing(self, advice, mode="author-original"):
        self.assertNotEqual(0, self.deliver(mode, "--original", self.original), self.message)
        self.assertIn("author_confirmation", self.message)
        self.assertIn(advice, self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_author_confirmation_missing_even_when_other_reviews_accept(self):
        for mode in ("author-original", "full", "document-only"):
            with self.subTest(mode=mode):
                self.assert_refused_without_writing("Hãy hỏi tác giả", mode)

    def test_author_confirmation_rejects_pending_empty_and_false(self):
        for statement in ("pending", "", False, "true"):
            with self.subTest(statement=statement):
                self.confirm(statement)
                self.assert_refused_without_writing("Hãy hỏi tác giả")
        self.plan["author_confirmation"] = "pending"
        self.assert_refused_without_writing("Hãy hỏi tác giả")

    def test_author_confirmation_rejects_a_wrong_hash(self):
        self.confirm(source_sha256="0" * 64)
        self.assert_refused_without_writing("xác nhận lại")

    def test_author_confirmation_expires_after_content_changes(self):
        self.confirm()
        with self.src.open("a", encoding="utf-8") as stream:
            stream.write("\n\nMột câu mới.")
        self.prepare_author_only()
        self.assert_refused_without_writing("xác nhận lại")

    def test_author_confirmation_accepts_the_exact_confirmed_text(self):
        self.plan["contributions"]["approval"] = "approved"
        self.confirm()
        self.assertEqual(0, self.deliver("author-original", "--original", self.original), self.message)
        self.assertTrue(self.target.is_file())
        key = digest(self.target.read_bytes())
        receipt = json.loads((self.home / "deliveries" / f"{key}.json").read_bytes())
        self.assertEqual(self.plan["author_confirmation"]["source_sha256"], receipt["source_sha256"])
        self.assertEqual(100, receipt["origin"]["human_pct"])

    def test_author_confirmation_manifest_condition_preserves_other_modes(self):
        from jsonschema import Draft202012Validator

        schema = json.loads((ROOT / "shared/schemas/review-manifest.schema.json").read_bytes())
        validator = Draft202012Validator(schema)
        self.assertFalse(validator.is_valid(self.plan))
        self.confirm()
        self.assertTrue(validator.is_valid(self.plan))
        self.plan.pop("author_confirmation")
        for mode in ("co-writing", "ai-drafting"):
            with self.subTest(mode=mode):
                self.assertTrue(validator.is_valid(dict(self.plan, writing_mode=mode,
                    approved_outline_ref="outline.md", outline_sha256="0" * 64)))

    def test_author_confirmation_preview_omits_the_human_only_sidecar(self):
        for mode in ("author-only", None):
            with self.subTest(mode=mode):
                self.target = self.target.with_name(f"preview-{mode}.docx")
                record = dict(self.origin)
                if mode is None:
                    record.pop("writing_mode")
                dump(self.prov, record)
                message = io.StringIO()
                with contextlib.redirect_stdout(message):
                    status = word.main([str(self.src), "--out", str(self.target),
                                        "--provenance", str(self.prov)])
                self.assertEqual(0, status, message.getvalue())
                self.assertTrue(self.target.is_file())
                self.assertFalse(self.target.with_suffix(".provenance.json").exists())
                self.assertIn("Tỷ lệ nguồn gốc chưa được xác nhận", message.getvalue())
                self.assertFalse((self.home / "deliveries").exists())
