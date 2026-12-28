"""Ca kiểm biên tập và giao Word bằng dữ liệu tự tạo."""
import contextlib
import datetime
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from shared.scripts import export_docx as word
from tests.shared.test_docx_frame import sample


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
        self.fill_home(Path(tmp.name))

    def fill_home(self, home):
        self.home = home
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

    def test_khuon_bien_nhan_nhan_layout_nd30_va_ma_khung_hop_le(self):
        from jsonschema import Draft202012Validator

        schema = json.loads((ROOT / "shared/schemas/provenance.schema.json").read_bytes())
        validator = Draft202012Validator(schema)
        self.assertTrue(validator.is_valid(self.origin))
        for layout in ({}, {"name": "default"}, {"name": "nd30", "data_sha256": "0" * 63},
                       {"name": "nd30", "khong_biet": 1}):
            with self.subTest(layout=layout):
                self.assertFalse(validator.is_valid(dict(self.origin, layout=layout)))
        self.assertTrue(validator.is_valid(dict(self.origin, layout={"name": "nd30"})))
        self.assertTrue(validator.is_valid(dict(self.origin, layout={"name": "nd30", "data_sha256": "0" * 64})))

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


class FramedCase(Case):
    def prepare(self, kind="cong-van", *, data=None, text=None, genre="administrative", structure=None):
        self.frame = self.home / "layout-data.json"
        self.data = sample(kind) if data is None else data
        dump(self.frame, self.data)
        body = text if text is not None else "Họp vào sáng thứ Hai.\n\n3. Cử đại diện."
        if text is None and kind == "quyet-dinh":
            body = "Căn cứ nội quy;\n\nQUYẾT ĐỊNH:\n\nĐiều 1. Có hiệu lực.\n3. Cử đại diện."
        self.src.write_bytes(body.encode("utf-8"))
        meta = json.loads(self.meta.read_bytes())
        dump(self.meta, dict(meta, genre=genre, structure_id=structure or kind))
        self.origin.update(genre=genre, draft_meta_sha256=digest(self.meta.read_bytes()))
        self.update_origin()
        self.plan.update(source_sha256=self.review().content_hash(body),
                         layout_data_sha256=digest(self.frame.read_bytes()))
        for name in ("reading", "critique"):
            path = self.home / f"{name}.json"
            report = dict(json.loads(path.read_bytes()), source_sha256=self.plan["source_sha256"])
            if name == "reading":
                report["layout_data_sha256"] = self.plan["layout_data_sha256"]
            self.update_review(name, report)

    def update_origin(self):
        dump(self.prov, self.origin)
        self.plan["provenance_sha256"] = digest(self.prov.read_bytes())

    def update_review(self, name, report):
        path = self.home / f"{name}.json"
        dump(path, report)
        self.plan["reviews"][name] = digest(path.read_bytes())


@unittest.skipUnless(importlib.util.find_spec("docx"), "Cần python-docx để đọc lại tệp")
class FramedDeliveryTests(FramedCase):
    def framed(self, mode="full"):
        return self.deliver(mode, "--layout", "nd30", "--layout-data", self.frame)

    def assert_refused(self, diagnostic, *, framed=True):
        status = self.framed() if framed else self.deliver("full")
        self.assertEqual(2, status, self.message)
        self.assertIn(diagnostic, self.message)
        self.assertFalse(self.target.parent.exists())
        self.assertFalse((self.home / "deliveries").exists())

    def test_context_frame_preview_reading_forensics_and_delivery(self):
        # Mô phỏng các phiếu người đọc ghi, rồi chạy công cụ xem trước, giám định và giao thật.
        from shared.scripts.scoring import score_evidence

        form = sample()
        slots = dict(Q01="applies", Q02="document_type", Q03="org", Q04="parent_org",
                     Q05="number", Q06="symbol", Q07="place", Q08="date", Q09="subject",
                     Q11="signer_roles", Q13="signer_title", Q14="signer_name", Q17="addressees",
                     Q18="recipients")
        context_path = self.home / "context.json"
        dump(context_path, {
            "schema_version": "1.0", "genre": "administrative", "writing_mode": "ai-drafting",
            "intent": {"task": "Soạn công văn mời dự sinh hoạt.",
                       "thesis_one_sentence": "Mời cử đại diện dự buổi sinh hoạt.",
                       "answers": [{"question": question, "answer": json.dumps(form[slot], ensure_ascii=False),
                                    "source": "user"} for question, slot in slots.items()]},
            "audience": {"nguoi_doc_chinh": "Ban Cây Xanh"}, "brain_pointers": [], "constraints": [],
        })
        context = json.loads(context_path.read_bytes())
        answers = context["intent"]["answers"]
        self.assertTrue(all(answer["source"] in ("user", "document") for answer in answers))
        frame = {slots[item["question"]]: json.loads(item["answer"]) for item in answers}
        self.assertEqual(frame, form)
        self.frame = self.home / "layout-data.json"
        frame_bytes = (json.dumps(frame, ensure_ascii=False, indent=2).replace("\n", "\r\n") + "\r\n").encode("utf-8")
        self.frame.write_bytes(frame_bytes)

        original_reading = self.home / "reading.json"
        original_reading.rename(self.home / "draft-reading.json")
        body = "Mời cử đại diện dự buổi sinh hoạt vào sáng thứ Hai."
        self.src.write_bytes(body.encode("utf-8"))
        preview = self.home / "preview.docx"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, word.main([str(self.src), "--out", str(preview),
                                           "--layout", "nd30", "--layout-data", str(self.frame)]))
        self.assertTrue(preview.is_file())
        self.assertFalse(original_reading.exists())

        meta = json.loads(self.meta.read_bytes())
        dump(self.meta, dict(meta, genre=context["genre"], structure_id=frame["document_type"]))
        self.origin.update(genre=context["genre"], draft_meta_sha256=digest(self.meta.read_bytes()))
        self.update_origin()
        content_hash, frame_hash = self.review().content_hash(body), digest(frame_bytes)
        self.plan.update(source_sha256=content_hash, layout_data_sha256=frame_hash)
        critique = json.loads((self.home / "critique.json").read_bytes())
        self.update_review("critique", dict(critique, source_sha256=content_hash, genre=context["genre"]))
        self.update_review("reading", {"source_sha256": content_hash, "layout_data_sha256": frame_hash,
                                       "summary": "Công văn mời dự sinh hoạt.", "open_issues": [], "blind": True,
                                       "reader_decision": "Cử đại diện dự buổi sinh hoạt."})
        locked = original_reading.read_bytes()
        dump(self.manifest, self.plan)

        forensic_path = self.home / "forensic-reading.json"
        forensic_reading = {"sealed_before_counters": True, "sentences": [{"id": "s0001", "label": "PLAIN"}],
                            "group_scores": dict(G1=0, G2=0, G3=0, G4=0), "limitations": ["Dữ liệu mẫu."]}
        dump(forensic_path, forensic_reading)
        self.assertTrue(forensic_path.is_file(), "Thiếu phiếu giám định trước khi giao")
        saved_reading = json.loads(forensic_path.read_bytes())
        self.assertEqual(saved_reading, forensic_reading)
        rules = json.loads((ROOT / "shared/rules/forensics-scoring-v3.json").read_bytes())
        score = score_evidence(saved_reading, genre=context["genre"], rules=rules)
        self.assertIsNotNone(score, "Thiếu kết quả chấm trước khi giao")
        self.assertEqual(score["genre"], "administrative")
        self.assertEqual(score["label"], "low_signal")
        self.assertEqual(score["review_priority"], 0)
        self.assertEqual(score["ai_signal_coverage"]["eligible_sentence_count"], 1)
        self.assertEqual(score["ai_signal_coverage"]["percent"], 0)
        self.assertEqual(original_reading.read_bytes(), locked)

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, word.main([str(self.src), "--out", str(self.target),
                                           "--review", str(self.manifest), "--provenance", str(self.prov),
                                           "--layout", "nd30", "--layout-data", str(self.frame)]))
        receipt = json.loads(self.target.with_suffix(".provenance.json").read_bytes())
        self.assertEqual(receipt["layout"], {"name": "nd30", "data_sha256": frame_hash})
        self.assertEqual(original_reading.read_bytes(), locked)
        self.assertEqual(self.frame.read_bytes(), frame_bytes)

    def test_documented_frame_json_validates_and_exports_preview(self):
        guide = ROOT / "skills/05-forensics/references/06-final-reading.md"
        sample_json, = re.findall(r"(?ms)^```json\n(.*?)^```$", guide.read_text(encoding="utf-8"))
        data = json.loads(sample_json)
        word.CHECKED.validate_schema("layout-data", data)
        self.assertEqual(data["document_type"], "cong-van")
        self.assertEqual(data["number"], "05")
        self.assertEqual(data["date"], "")
        frame = self.home / "layout-data.json"
        frame.write_text(sample_json, encoding="utf-8")
        title = data["signer_title"]
        continuation = f"{data['org']} chịu trách nhiệm tổ chức buổi sinh hoạt."
        cases = (
            ("Mời cử đại diện dự buổi sinh hoạt.", 0, "Đã xuất:"),
            (f"{title}\nchịu trách nhiệm tổ chức buổi sinh hoạt.", 0, "Nhắc: dòng 1"),
            (f"{title}\n\nMời cử đại diện dự buổi sinh hoạt.", 2, "dòng 1 trùng ô"),
            (f"{title}\n{continuation}", 2, "dòng 1 trùng ô"),
            (f"{title} {continuation}", 0, "Đã xuất:"),
        )
        for index, (body, status, feedback) in enumerate(cases, start=1):
            with self.subTest(body=body):
                self.src.write_text(body, encoding="utf-8")
                preview = self.home / f"preview-{index}.docx"
                message = io.StringIO()
                with contextlib.redirect_stdout(message), contextlib.redirect_stderr(message):
                    result = word.main([str(self.src), "--out", str(preview), "--layout", "nd30",
                                        "--layout-data", str(frame)])
                self.assertEqual(result, status, message.getvalue())
                self.assertIn(feedback, message.getvalue())
                if feedback == "Đã xuất:":
                    self.assertNotIn("Nhắc: dòng 1", message.getvalue())
                self.assertEqual(preview.is_file(), status == 0)

    def test_four_framed_deliveries_match_receipts_and_keep_one_empty_tail(self):
        from docx import Document
        from docx.oxml.ns import qn

        for kind in ("cong-van", "to-trinh", "quyet-dinh", "bien-ban"):
            with self.subTest(kind=kind):
                self.prepare(kind)
                self.target = self.home / kind / "paper.docx"
                self.assertEqual(0, self.framed(), self.message)
                key = digest(self.target.read_bytes())
                receipt = self.home / "deliveries" / f"{key}.json"
                self.assertEqual(receipt.read_bytes(), self.target.with_suffix(".provenance.json").read_bytes())
                data = json.loads(receipt.read_bytes())
                self.assertEqual({"file": "paper.docx", "sha256": key}, data["document"])
                self.assertEqual({"name": "nd30", "data_sha256": digest(self.frame.read_bytes())}, data["layout"])
                doc = Document(self.target)
                self.assertEqual(self.data["subject"], doc.core_properties.title)
                self.assertEqual(["tbl", *(["p"] * (len(doc.paragraphs) - 1)), "tbl", "p", "sectPr"],
                                 [node.tag.split("}")[-1] for node in doc.element.body])
                self.assertEqual([""], [p.text for p in doc.paragraphs if not p.text])
                self.assertEqual(qn("w:tbl"), doc.paragraphs[-1]._p.getprevious().tag)
                self.assertFalse(doc.element.xpath(".//w:t[contains(., 'BẢN XEM TRƯỚC, CHƯA KIỂM')]"))
                for section in doc.sections:
                    self.assertTrue(section.footer.is_linked_to_previous)
                    self.assertTrue(section.first_page_footer.is_linked_to_previous)

    def test_framed_document_only_keeps_internal_receipt(self):
        self.prepare()
        self.assertEqual(0, self.framed("document-only"), self.message)
        key = digest(self.target.read_bytes())
        data = json.loads((self.home / "deliveries" / f"{key}.json").read_bytes())
        self.assertEqual(digest(self.frame.read_bytes()), data["layout"]["data_sha256"])
        self.assertFalse(self.target.with_suffix(".provenance.json").exists())

    def test_framed_receipt_uses_content_hash_for_crlf_and_bom(self):
        content_hash = self.review().content_hash
        for label, text in (
            ("crlf", "Lời mở.\r\n\r\nHọp vào sáng thứ Hai."),
            ("bom", "\ufeffLời mở.\r\rHọp vào sáng thứ Ba."),
        ):
            with self.subTest(label=label):
                self.prepare(text=text)
                self.target = self.home / label / "paper.docx"
                self.assertEqual(0, self.framed(), self.message)
                key = digest(self.target.read_bytes())
                receipt = json.loads((self.home / "deliveries" / f"{key}.json").read_bytes())
                self.assertEqual(content_hash(text), receipt["source_sha256"])
                self.assertEqual(receipt, json.loads(self.target.with_suffix(".provenance.json").read_bytes()))
                if label == "bom":
                    self.assertNotEqual(content_hash(text.removeprefix("\ufeff")), receipt["source_sha256"])

    def test_framed_delivery_refuses_one_changed_character_after_review(self):
        text = "\ufeffLời mở.\r\n\r\nHọp ở phòng A."
        self.prepare(text=text)
        self.src.write_bytes(text.replace("phòng A", "phòng B").encode("utf-8"))
        self.assert_refused("critique chưa kiểm bản hiện tại")

    def test_review_binds_both_hashes_to_frame_bytes(self):
        for change in ("signer_name", "missing_manifest", "missing_reading", "wrong_reading",
                       "unframed_manifest", "unframed_invalid_manifest", "unframed_reading"):
            with self.subTest(change=change):
                self.prepare()
                reading = json.loads((self.home / "reading.json").read_bytes())
                if change == "signer_name":
                    dump(self.frame, dict(self.data, signer_name="Tên người khác"))
                elif change in ("missing_manifest", "unframed_reading"):
                    del self.plan["layout_data_sha256"]
                elif change in ("missing_reading", "unframed_manifest", "unframed_invalid_manifest"):
                    del reading["layout_data_sha256"]
                    if change == "unframed_invalid_manifest":
                        self.plan["layout_data_sha256"] = None
                else:
                    reading["layout_data_sha256"] = "0" * 64
                self.update_review("reading", reading)
                self.assert_refused("layout_data_sha256", framed=not change.startswith("unframed_"))

    def test_frame_and_source_read_once_and_disk_replacement_during_render_is_ignored(self):
        from docx import Document

        self.prepare(text="\ufeff# Họp vào sáng thứ Hai.\r\n\r\nCử đại diện.")
        reviewed = self.plan["layout_data_sha256"]
        original_read = Path.open
        original_render = word.dung_tai_lieu
        reads = {self.frame: 0, self.src: 0}

        def count(path, mode="r", *args, **kwargs):
            if path in reads and mode.startswith("r"):
                reads[path] += 1
            return original_read(path, mode, *args, **kwargs)

        def replace_on_disk(blocks, *args, **kwargs):
            dump(self.frame, dict(self.data, signer_name="Tên chưa được duyệt"))
            return original_render(blocks, *args, **kwargs)

        with patch.object(Path, "open", count), patch.object(word, "dung_tai_lieu", replace_on_disk):
            self.assertEqual(0, self.framed(), self.message)
        self.assertEqual({self.frame: 1, self.src: 1}, reads)
        doc = Document(self.target)
        self.assertEqual("Họp vào sáng thứ Hai.", doc.paragraphs[0].text)
        self.assertIn(self.data["signer_name"], doc.tables[-1].cell(0, 1).text)
        receipt = json.loads(self.target.with_suffix(".provenance.json").read_bytes())
        self.assertEqual(reviewed, receipt["layout"]["data_sha256"])
        self.assertEqual(self.review().content_hash(self.src.read_text(encoding="utf-8")), receipt["source_sha256"])

    def test_renderer_cannot_replace_frame_data(self):
        self.prepare()
        render = word.dung_tai_lieu
        changes = []

        def mutate(blocks, *args, frame, **kwargs):
            doc = render(blocks, *args, frame=frame, **kwargs)
            owner = type(frame)
            original = owner.header
            header = (((), ()), *frame.header[1:])
            changed = patch.object(owner, "header", property(
                lambda item: header if item is frame else original.__get__(item, owner)))
            changed.start()
            self.addCleanup(changed.stop)
            changes.append(frame)
            return doc

        with patch.object(word, "dung_tai_lieu", mutate):
            self.assert_refused("đổi dữ liệu khung")
        self.assertEqual(1, len(changes))

    def test_genre_and_structure_must_match_frame(self):
        for genre, structure, diagnostic in (("essay", "cong-van", "administrative"),
                                              ("administrative", "to-trinh", "structure_id")):
            with self.subTest(genre=genre, structure=structure):
                self.prepare(genre=genre, structure=structure)
                self.assert_refused(diagnostic)

    def test_missing_fields_and_body_rules_apply_to_delivery(self):
        required = dict(sample("to-trinh"), to_superior=True)
        for data, body, diagnostic in (
            (required, None, "addressees"),
            (dict(sample(), recipients=[]), None, "recipients"),
            (dict(sample(), recipients=["Lưu: VT"]), None, "Như trên"),
            (dict(sample(), recipients=["Như trên"]), None, "Lưu"),
            (sample(), "Họp vào sáng thứ Hai.\n\nSố: 05", "dòng 3"),
            (sample("quyet-dinh"), "Có hiệu lực.", "QUYẾT ĐỊNH:"),
        ):
            with self.subTest(diagnostic=diagnostic):
                self.prepare(data["document_type"], data=data, text=body)
                self.assert_refused(diagnostic)
                self.assertNotIn("Lưu ý:", self.message)

    def test_checked_frame_records_delivery_and_warns_after_success(self):
        self.prepare(data=dict(sample(), applies="voluntary", recipients=["Tổ thư ký"]),
                     text="Đề nghị\n** Giám đốc **\nchịu trách nhiệm.")
        self.target.parent.mkdir()
        note = self.target.parent / "PROJECT.md"
        note.write_bytes(b"# Project\n")
        dump(self.manifest, self.plan)
        messages = []

        def announce(message):
            self.assertTrue(self.target.is_file())
            self.assertTrue(self.target.with_suffix(".provenance.json").is_file())
            self.assertIn("DELIVERY", note.read_text(encoding="utf-8"))
            messages.append(message)

        with patch.object(word, "REPO_ROOT", self.home / "source"):
            word.giao(self.src, self.target, str(self.prov), quy_cach={"layout": "nd30"},
                      review=str(self.manifest), layout_data=self.frame, thong_bao=announce)
        self.assertTrue(any("Như trên" in message for message in messages), messages)
        self.assertTrue(any("dòng 2" in message for message in messages), messages)

    def test_provenance_cannot_supply_layout(self):
        self.prepare()
        self.origin["layout"] = {"name": "nd30", "data_sha256": self.plan["layout_data_sha256"]}
        self.update_origin()
        self.assert_refused("đầu vào đã có layout")

    def test_framed_body_rejects_invisible_characters_before_parse(self):
        for body, code in (
            ("Mức \u202e000.01\u202c áp dụng.", "202E"),
            ("Số: 05/SM-\u200bVT", "200B"),
            ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT \u200bNAM", "200B"),
            ("Một\u2028hai.", "2028"), ("Một\u2029hai.", "2029"), ("Một\x85hai.", "0085"),
        ):
            with self.subTest(code=code, body=body):
                self.prepare(text="\ufeffLời mở.\r\n\r\n" + body)
                self.assert_refused(f"dòng 3 có ký tự U+{code}")
                self.assertIn("xóa", self.message)

    def test_checked_json_rejects_duplicate_keys_in_all_five_records(self):
        cases = (
            ("review-manifest", "layout_data_sha256"),
            ("reading", "layout_data_sha256"),
            ("critique", "summary"),
            ("polished.provenance", "machine_pct"),
            ("draft.meta", "sentence_id"),
        )
        for name, field in cases:
            with self.subTest(record=name):
                self.prepare()
                path = self.home / f"{name}.json"
                token = f'"{field}":'.encode("utf-8")

                def duplicate(raw):
                    self.assertIn(token, raw)
                    return raw.replace(token, token + b"null, " + token, 1)

                if path == self.manifest:
                    read_bytes = Path.read_bytes

                    def read(file):
                        raw = read_bytes(file)
                        return duplicate(raw) if file == path else raw

                    with patch.object(Path, "read_bytes", read):
                        self.assert_refused("khóa lặp")
                else:
                    raw = duplicate(path.read_bytes())
                    path.write_bytes(raw)
                    if path == self.prov:
                        self.plan["provenance_sha256"] = digest(raw)
                    elif path == self.meta:
                        self.origin["draft_meta_sha256"] = digest(raw)
                        self.update_origin()
                    else:
                        self.plan["reviews"][name] = digest(raw)
                    self.assert_refused("khóa lặp")
                self.assertIn(field, self.message)

    def refuse_rendered(self, change, diagnostic, *, framed=True):
        render = word.dung_tai_lieu
        calls = []

        def changed(blocks, *args, **kwargs):
            doc = render(blocks, *args, **kwargs)
            change(doc)
            calls.append(True)
            return doc

        with patch.object(word, "dung_tai_lieu", changed):
            self.assert_refused(diagnostic, framed=framed)
        self.assertEqual([True], calls)

    def test_rejects_extra_empty_paragraphs(self):
        self.prepare()
        for change in (
            lambda doc: doc.tables[-1]._tbl.addprevious(doc.add_paragraph()._p),
            lambda doc: doc.add_paragraph(),
        ):
            with self.subTest(change=change):
                self.refuse_rendered(change, "cấu trúc thân")

    def test_rejects_changed_table_structure_before_text(self):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        self.prepare()

        def swap_cells(doc):
            row = doc.tables[0].rows[0]._tr
            left, right = row.tc_lst
            right.addnext(left)

        def merge_vertical(doc):
            tc = doc.tables[0].cell(0, 0)._tc
            merge = OxmlElement("w:vMerge")
            merge.set(qn("w:val"), "restart")
            tc.get_or_add_tcPr().append(merge)

        for label, change, diagnostic in (
            ("extra", lambda doc: doc.add_table(1, 1), "cấu trúc thân"),
            ("missing", lambda doc: doc.element.body.remove(doc.tables[0]._tbl), "cấu trúc thân"),
            ("wrong place", lambda doc: doc.tables[0]._tbl.addnext(doc.tables[1]._tbl), "cấu trúc thân"),
            ("nested", lambda doc: doc.tables[0].cell(0, 0).add_table(1, 1), "cấu trúc hai bảng"),
            ("cells swapped", swap_cells, "hai bảng"),
            ("horizontal merge", lambda doc: doc.tables[0].rows[0].cells[0].merge(
                doc.tables[0].rows[0].cells[1]), "cấu trúc hai bảng"),
            ("vertical merge", merge_vertical, "cấu trúc hai bảng"),
            ("extra row", lambda doc: doc.tables[0].add_row(), "cấu trúc hai bảng"),
            ("extra paragraph", lambda doc: doc.tables[0].cell(0, 0).add_paragraph(), "cấu trúc hai bảng"),
        ):
            with self.subTest(label=label):
                self.refuse_rendered(change, diagnostic)

    def test_unframed_word_rejects_tables(self):
        self.refuse_rendered(lambda doc: doc.add_table(1, 1), "bảng", framed=False)

    def test_unframed_word_rejects_table_in_generic_xml_part(self):
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part
        from docx.oxml.ns import nsdecls

        def change(doc):
            xml = f'<w:footnotes {nsdecls("w")}><w:footnote><w:tbl/></w:footnote></w:footnotes>'
            part = Part(PackURI("/word/footnotes.xml"),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
                        xml.encode("utf-8"), doc.part.package)
            doc.part.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes")

        self.refuse_rendered(change, "bảng", framed=False)

    def test_unframed_word_checks_xml_extension_case_insensitively(self):
        from zipfile import ZipFile

        from docx.document import Document
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part
        from docx.oxml.ns import nsdecls
        from lxml import etree

        save = Document.save
        part_name = "/word/footnotes.FNX"
        content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"

        def add_table(doc):
            xml = (f'<w:footnotes {nsdecls("w")}><w:footnote><w:tbl><w:tr><w:tc><w:p><w:r>'
                   '<w:t>Chữ trong bảng</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:footnote></w:footnotes>')
            part = Part(PackURI(part_name), content_type, xml.encode("utf-8"), doc.part.package)
            doc.part.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes")

        def save_with_lowercase_extension(doc, target):
            buffer = io.BytesIO()
            save(doc, buffer)
            with ZipFile(buffer) as original, ZipFile(target, "w") as revised:
                for name in original.namelist():
                    data = original.read(name)
                    if name == "[Content_Types].xml":
                        root = etree.fromstring(data)
                        override, = (node for node in root if node.get("PartName") == part_name)
                        root.remove(override)
                        namespace = etree.QName(root).namespace
                        etree.SubElement(root, f"{{{namespace}}}Default", Extension="fnx", ContentType=content_type)
                        data = etree.tostring(root)
                    revised.writestr(name, data)

        with patch.object(Document, "save", save_with_lowercase_extension):
            self.refuse_rendered(add_table, "bảng", framed=False)

    def test_framed_word_rejects_hidden_text_and_numbering_in_active_styles(self):
        from docx.enum.style import WD_STYLE_TYPE
        from docx.oxml import OxmlElement

        self.prepare()

        def change(doc, target, tag):
            styles = doc.styles
            if target == "defaults":
                props = styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr")[0]
            else:
                style = styles[target] if target != "table" else doc.tables[0].style
                if target == "table":
                    parent = styles.add_style("Khung gốc", WD_STYLE_TYPE.TABLE)
                    style.base_style = parent
                    style = parent
                props = (style.element.get_or_add_pPr() if tag == "numPr"
                         else style.element.get_or_add_rPr())
            props.append(OxmlElement(f"w:{tag}"))

        for target, tag in (("defaults", "vanish"), ("Normal", "numPr"),
                            ("Header", "webHidden"), ("Footer", "specVanish"), ("table", "vanish")):
            with self.subTest(target=target, tag=tag):
                self.refuse_rendered(lambda doc: change(doc, target, tag), tag)

    def test_framed_word_rejects_hidden_or_fixed_height_row(self):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        self.prepare()
        for tag in ("hidden", "trHeight"):
            with self.subTest(tag=tag):
                def change(doc):
                    prop = OxmlElement(f"w:{tag}")
                    if tag == "trHeight":
                        prop.set(qn("w:hRule"), "exact")
                        prop.set(qn("w:val"), "20")
                    doc.tables[1].rows[0]._tr.trPr.append(prop)

                self.refuse_rendered(change, f"bảng cuối, hàng 1")

    def test_framed_word_checks_only_row_properties_for_style_hidden_and_exact_height(self):
        from docx.enum.style import WD_STYLE_TYPE
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        for tag in ("hidden", "trHeight"):
            with self.subTest(tag=tag):
                self.prepare(text=f"Họp theo mẫu {tag}.")
                self.target = self.home / tag / "paper.docx"

                def change(doc):
                    style = doc.styles.add_style("Khung đang dùng", WD_STYLE_TYPE.TABLE)
                    doc.tables[0].style = style
                    if tag == "trHeight":
                        parent = doc.styles.add_style("Khung kế thừa", WD_STYLE_TYPE.TABLE)
                        style.base_style = parent
                        style = parent
                    props = OxmlElement("w:trPr")
                    prop = OxmlElement(f"w:{tag}")
                    if tag == "trHeight":
                        prop.set(qn("w:hRule"), "exact")
                        prop.set(qn("w:val"), "20")
                    props.append(prop)
                    style.element.append(props)

                self.refuse_rendered(change, tag)

        self.prepare(text="Họp với kiểu chữ ẩn khỏi danh sách.")
        self.target = self.home / "style-hidden" / "paper.docx"
        render = word.dung_tai_lieu

        def hide_style(blocks, *args, **kwargs):
            doc = render(blocks, *args, **kwargs)
            doc.styles["Normal"].element.append(OxmlElement("w:hidden"))
            return doc

        with patch.object(word, "dung_tai_lieu", hide_style):
            self.assertEqual(0, self.framed(), self.message)

    def test_framed_word_rejects_locked_page_or_even_odd_headers(self):
        from docx.oxml.ns import qn

        self.prepare()

        def locked_page(doc):
            hdr = doc.sections[0].header._element
            hdr.xpath(".//w:fldChar")[0].set(qn("w:fldLock"), "true")
            hdr.xpath(".//w:t")[0].text = "999"

        for change, diagnostic in (
            (locked_page, "PAGE"),
            (lambda doc: setattr(doc.settings, "odd_and_even_pages_header_footer", True), "evenAndOddHeaders"),
        ):
            with self.subTest(diagnostic=diagnostic):
                self.refuse_rendered(change, diagnostic)

    def test_close_failure_leaves_no_word_or_receipts(self):
        self.prepare()
        open_path = Path.open
        written_sizes = []

        class FailingClose:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self.stream

            def __exit__(self, *_error):
                written_sizes.append(self.stream.tell())
                self.stream.close()
                raise OSError("Lỗi đóng Word mô phỏng")

        def open_with_close_error(path, mode="r", *args, **kwargs):
            stream = open_path(path, mode, *args, **kwargs)
            return FailingClose(stream) if path == self.target and mode == "xb" else stream

        with patch.object(Path, "open", open_with_close_error):
            self.assertEqual(1, self.framed(), self.message)
        self.assertEqual(1, len(written_sizes))
        self.assertGreater(written_sizes[0], 0)
        self.assertIn("Lỗi đóng Word mô phỏng", self.message)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.target.with_suffix(".provenance.json").exists())
        self.assertEqual([], list((self.home / "deliveries").iterdir()))

    def test_project_write_failure_reports_delivered_paths_and_manual_line(self):
        self.prepare()
        self.target.parent.mkdir()
        project = self.target.parent / "PROJECT.md"
        project.write_bytes(b"# Project\n")
        with patch.object(word, "REPO_ROOT", self.home / "source"), patch.object(
            word, "ghi_delivery", side_effect=OSError("Lỗi ghi mô phỏng")
        ):
            self.assertEqual(1, self.framed(), self.message)
        key = digest(self.target.read_bytes())
        internal = self.home / "deliveries" / f"{key}.json"
        sidecar = self.target.with_suffix(".provenance.json")
        self.assertEqual(internal.read_bytes(), sidecar.read_bytes())
        self.assertEqual(b"# Project\n", project.read_bytes())
        for path in (self.target, internal, sidecar, project):
            self.assertIn(str(path.resolve()), self.message)
        self.assertIn("Chưa xác nhận đã ghi đủ dòng DELIVERY", self.message)
        day = datetime.date.today().isoformat()
        self.assertIn(word.dong_delivery(self.target.name, key, day, None), self.message)

    def test_project_close_error_distinguishes_complete_and_partial_delivery_line(self):
        for complete in (True, False):
            with self.subTest(complete=complete):
                self.prepare(text=f"Nội dung ca đóng tệp {complete}.")
                self.target = self.home / str(complete) / "paper.docx"
                self.target.parent.mkdir()
                project = self.target.parent / "PROJECT.md"
                project.write_bytes(b"# Project\n")

                class FailingClose:
                    def __init__(self, stream):
                        self.stream = stream

                    def __enter__(self):
                        return self

                    def write(self, data):
                        return self.stream.write(data if complete else data[:len(data) // 2])

                    def __exit__(self, *_error):
                        self.stream.close()
                        raise OSError("Lỗi đóng PROJECT.md mô phỏng")

                def open_project(name, mode="r", *args, **kwargs):
                    stream = open(name, mode, *args, **kwargs)
                    return FailingClose(stream) if Path(name) == project and mode == "a" else stream

                with patch.object(word, "REPO_ROOT", self.home / "source"), patch.object(
                    word, "open", open_project, create=True
                ):
                    self.assertEqual(1, self.framed(), self.message)
                key = digest(self.target.read_bytes())
                internal = self.home / "deliveries" / f"{key}.json"
                sidecar = self.target.with_suffix(".provenance.json")
                self.assertEqual(internal.read_bytes(), sidecar.read_bytes())
                line = word.dong_delivery(self.target.name, key, datetime.date.today().isoformat(), None)
                payload = line + "\n"
                appended = project.read_text(encoding="utf-8").removeprefix("# Project\n")
                self.assertEqual(payload if complete else payload[:len(payload) // 2], appended)
                for path in (self.target, internal, sidecar, project):
                    self.assertIn(str(path.resolve()), self.message)
                self.assertIn("Chưa xác nhận đã ghi đủ dòng DELIVERY", self.message)
                self.assertIn("Nếu đã có đủ dòng dưới đây thì không cần sửa", self.message)
                self.assertIn("Nếu chưa có thì thêm dòng này", self.message)
                self.assertIn("Nếu có dòng dở thì thay bằng dòng này", self.message)
                self.assertIn(line, self.message)

    def test_framed_word_rejects_one_space_changed_during_render(self):
        self.prepare(text="Họp vào sáng thứ Hai.")
        self.refuse_rendered(lambda doc: setattr(doc.paragraphs[0], "text", "Họp  vào sáng thứ Hai."),
                             "Word khác nội dung dự kiến")

    def test_framed_word_rejects_title_changed_during_save(self):
        from docx.document import Document

        self.prepare()
        save = Document.save

        def change_title(doc, target):
            doc.core_properties.title += "?"
            return save(doc, target)

        with patch.object(Document, "save", change_title):
            self.assert_refused("Tiêu đề Word lệch subject")

    def test_frame_text_error_locates_both_tables_without_showing_text(self):
        self.prepare()
        for index, location, column in ((0, "đầu", 0), (1, "cuối", 1)):
            with self.subTest(table=location):
                def change(doc):
                    doc.tables[index].cell(0, column).paragraphs[0].text = "Chữ riêng mô phỏng"

                self.refuse_rendered(change, f"bảng {location}, hàng 1, ô {column + 1}")
                self.assertIn("dựng lại", self.message)
                self.assertNotIn("Chữ riêng mô phỏng", self.message)

    def test_rejects_word_text_outside_approved_stories(self):
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls

        self.prepare()

        def add_part(doc, plural, element):
            xml = f'<w:{plural} {nsdecls("w")}><w:{element}><w:p><w:r><w:t>Chữ lạ</w:t>'
            xml += f'</w:r></w:p></w:{element}></w:{plural}>'
            kind = f"application/vnd.openxmlformats-officedocument.wordprocessingml.{plural}+xml"
            part = Part(PackURI(f"/word/{plural}.xml"), kind, xml.encode("utf-8"), doc.part.package)
            doc.part.relate_to(part, f"http://schemas.openxmlformats.org/officeDocument/2006/relationships/{plural}")

        def hidden(doc, markup):
            doc.paragraphs[0]._p.append(parse_xml(f'<w:r {nsdecls("w", "a")}>{markup}</w:r>'))

        for label, change in (
            ("normal footer", lambda doc: doc.sections[0].footer.add_paragraph("Chữ lạ")),
            ("footer numbering", lambda doc: doc.sections[0].footer.add_paragraph(style="List Number")),
            ("first footer", lambda doc: doc.sections[0].first_page_footer.add_paragraph("Chữ lạ")),
            ("even footer", lambda doc: doc.sections[0].even_page_footer.add_paragraph("Chữ lạ")),
            ("first header", lambda doc: doc.sections[0].first_page_header.add_paragraph("Chữ lạ")),
            ("normal header", lambda doc: doc.sections[0].header.paragraphs[0].add_run("Chữ lạ")),
            ("even header", lambda doc: doc.sections[0].even_page_header.add_paragraph("Chữ lạ")),
            ("footnote", lambda doc: add_part(doc, "footnotes", "footnote")),
            ("endnote", lambda doc: add_part(doc, "endnotes", "endnote")),
            ("comment", lambda doc: add_part(doc, "comments", "comment")),
            ("textbox", lambda doc: hidden(doc, "<w:pict><w:txbxContent><w:p><w:r><w:t>Chữ lạ</w:t>"
                                            "</w:r></w:p></w:txbxContent></w:pict>")),
            ("drawing", lambda doc: hidden(doc, "<w:drawing><a:t>Chữ lạ</a:t></w:drawing>")),
            ("content control", lambda doc: hidden(doc, "<w:sdt><w:sdtContent><w:r><w:t>Chữ lạ</w:t>"
                                                   "</w:r></w:sdtContent></w:sdt>")),
            ("tracked insert", lambda doc: hidden(doc, "<w:ins><w:r><w:t>Chữ lạ</w:t></w:r></w:ins>")),
            ("tracked delete", lambda doc: hidden(doc, "<w:del><w:r><w:delText>Chữ lạ</w:delText></w:r></w:del>")),
        ):
            with self.subTest(label=label):
                self.refuse_rendered(change, "vùng chữ")

    def test_rejects_preview_banner_in_delivered_word(self):
        self.prepare(text="BẢN XEM TRƯỚC, CHƯA KIỂM\n\nHọp vào sáng thứ Hai.")
        self.assert_refused("BẢN XEM TRƯỚC, CHƯA KIỂM")

    def test_rejects_word_text_changes_in_frame_and_body(self):
        self.prepare()
        for locate, text, diagnostic in (
            (lambda doc: doc.tables[0].cell(0, 0).paragraphs[0], "Tên khác", "hai bảng"),
            (lambda doc: doc.paragraphs[0], "Họp vào sáng thứ Ba.", "dòng 1"),
            (lambda doc: doc.paragraphs[1], "4. Cử đại diện.", "dòng 3"),
        ):
            with self.subTest(text=text):
                self.refuse_rendered(lambda doc: setattr(locate(doc), "text", text), diagnostic)

    def test_two_signing_authorities_bind_second_principal_and_printed_kt(self):
        roles = [{"authority": "TM.", "principal": "Hội đồng"},
                 {"authority": "KT.", "principal": "Giám đốc"}]
        self.prepare(data=dict(sample(), signer_roles=roles, signer_title="Phó giám đốc"))
        changed = [roles[0], dict(roles[1], principal="Chủ tịch")]
        dump(self.frame, dict(self.data, signer_roles=changed))
        self.assert_refused("layout_data_sha256")

        dump(self.frame, self.data)
        def change_kt(doc):
            para = next(p for p in doc.tables[1].cell(0, 1).paragraphs if p.text.startswith("KT."))
            para.text = "KT. CHỦ TỊCH"

        self.refuse_rendered(change_kt, "hai bảng")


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

    def test_author_only_refuses_frame_after_confirmation_in_every_mode(self):
        frame = self.home / "layout-data.json"
        dump(frame, sample())
        for mode in ("author-original", "full", "document-only"):
            with self.subTest(mode=mode):
                args = ("--original", self.original, "--layout", "nd30", "--layout-data", frame)
                self.plan.pop("author_confirmation", None)
                self.assertEqual(2, self.deliver(mode, *args), self.message)
                self.assertIn("author_confirmation", self.message)
                self.confirm()
                self.assertEqual(2, self.deliver(mode, *args), self.message)
                self.assertIn("khung", self.message)
                self.assertIn("author-only", self.message)
                self.assertFalse(self.target.parent.exists())
                self.assertFalse((self.home / "deliveries").exists())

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
