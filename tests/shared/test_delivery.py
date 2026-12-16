"""Khung trạm studio và bước giao `--out` (0.5.0, FR3 của SPR-136).

Hai hợp đồng, hỏng thì hỏng im lặng nên khoá ở đây:

1. **`install` bổ sung khung, không ghi đè.** Trạm nằm dưới `_STUDIOS/` thì có thêm `INDEX.md` và
   `station.json` (`repoKey`, `version`). Thứ đã có — kể cả `station.json` người dùng sửa tay, kể cả
   bố cục con cũ `corpus/`, `writers/` — giữ nguyên byte. Chạy lần hai không đổi gì.
2. **Bước giao chỉ ghi vào hai chỗ.** Có `--out` → thư mục dự án đó (bản giao + sidecar + một dòng
   `DELIVERY` trong `PROJECT.md`, sha256 khớp file thật). Không có `--out` → `out/` của trạm. Đích nằm
   trong trạm mà ngoài `out/`, hay nằm trong cây source của repo → từ chối, **không ghi gì cả**.

Mọi ca dùng trạm giả trong thư mục tạm và gỡ đủ biến trạm của máy (máy dev có thể đặt sẵn
biến cây trạm chung): quên gỡ là bài thử ghi vào trạm thật.
"""

import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tests.shared.test_station_paths import fake_station_tree


ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "studio.py"
SCRIPT = ROOT / "shared" / "scripts" / "export_docx.py"


def load_export():
    spec = importlib.util.spec_from_file_location("export_docx_giao", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


XD = load_export()
# Tên biến lấy từ resolver dùng chung — không chép tên cây trạm chung vào file test.
STATION_VARS = (XD.STATION.STATION_ENV, XD.STATION.ALIAS_ENV, XD.STATION.WORKSPACES_ENV, XD.STATION.ROOT_ENV)
WORKSPACES_VAR = XD.STATION.WORKSPACES_ENV

try:  # thư viện tuỳ chọn — giống test_export_docx
    import docx as _docx  # noqa: F401

    CO_DOCX = True
except ImportError:  # pragma: no cover - phụ thuộc môi trường
    CO_DOCX = False


def manifest_version():
    return json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in STATION_VARS}
    env.update(extra)
    return env


def snapshot(folder: Path) -> dict:
    """Đường tương đối → (băm, mtime) của mọi file: so trước/sau để chứng minh «không đổi gì»."""
    return {str(p.relative_to(folder)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in sorted(folder.rglob("*")) if p.is_file()}


# ── 1. install dựng khung ────────────────────────────────────────────────────────────────────────

class InstallSkeletonTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        home = self.tmp / "home"
        home.mkdir()
        self.env = clean_env(HOME=str(home), USERPROFILE=str(home), PYTHONIOENCODING="utf-8")
        self.station = self.tmp / "workspaces" / "_STUDIOS" / "agent-writing-studio"
        (self.station / "corpus").mkdir(parents=True)
        (self.station / "writers" / "tac-gia").mkdir(parents=True)
        self.canary = self.station / "writers" / "tac-gia" / "voice.md"
        self.canary.write_text("hồ sơ giọng của người dùng", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def install(self, *args, env=None):
        return subprocess.run([sys.executable, str(STUDIO), "install", *args], capture_output=True, text=True,
                              encoding="utf-8", env=env or self.env, cwd=str(self.tmp))

    def test_tram_duoi_studios_duoc_bo_sung_du_khung(self):
        result = self.install("--station", str(self.station))
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("work", "out", "corpus"):
            self.assertTrue((self.station / name).is_dir(), name)
        meta = json.loads((self.station / "station.json").read_text(encoding="utf-8"))
        self.assertEqual(meta, {"repoKey": "agent-writing-studio", "version": manifest_version()})
        index = (self.station / "INDEX.md").read_text(encoding="utf-8")
        for needle in ("work/", "out/", "corpus/", "--out"):
            self.assertIn(needle, index)

    def test_bo_cuc_con_cu_giu_nguyen(self):
        self.install("--station", str(self.station))
        self.assertEqual(self.canary.read_text(encoding="utf-8"), "hồ sơ giọng của người dùng")
        self.assertTrue((self.station / "writers").is_dir())

    def test_chay_hai_lan_khong_doi_gi(self):
        self.install("--station", str(self.station))
        before = snapshot(self.station)
        again = self.install("--station", str(self.station))
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(snapshot(self.station), before)
        self.assertIn("giữ nguyên", again.stdout)
        self.assertNotIn("đã tạo", again.stdout)

    def test_station_json_nguoi_dung_sua_tay_khong_bi_ghi_de(self):
        custom = '{"repoKey": "agent-writing-studio", "version": "0.0.1", "note": "tay"}\n'
        (self.station / "station.json").write_text(custom, encoding="utf-8")
        self.install("--station", str(self.station))
        self.assertEqual((self.station / "station.json").read_text(encoding="utf-8"), custom)

    def test_tram_ngoai_studios_khong_them_index_hay_station_json(self):
        plain = self.tmp / "tram-rieng"
        result = self.install("--station", str(plain))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((plain / "work").is_dir())
        self.assertFalse((plain / "INDEX.md").exists())
        self.assertFalse((plain / "station.json").exists())

    def test_dry_run_khong_tao_gi(self):
        result = self.install("--station", str(self.station), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sẽ tạo", result.stdout)
        self.assertIn("station.json", result.stdout)
        self.assertFalse((self.station / "station.json").exists())
        self.assertFalse((self.station / "INDEX.md").exists())

    def test_cay_tram_chung_tu_tim_duong_studios(self):
        fake_station_tree(self.tmp, self.station)
        env = dict(self.env, **{WORKSPACES_VAR: str(self.tmp / "workspaces")})
        result = self.install(env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.station / "station.json").is_file())


# ── 2. mã phòng và dòng DELIVERY (hàm thuần) ────────────────────────────────────────────────────

class MaPhongTests(unittest.TestCase):
    GOC = Path(tempfile.gettempdir()) / "ws-goc"

    def test_phong_va_nhom_thanh_ma_co_dau_cham(self):
        path = self.GOC / "03_MARKETING" / "_PROJECTS" / "acme" / "202612_bai" / "01_CAMPAIGNS"
        self.assertEqual(XD.ma_phong(path, self.GOC), "03.01")

    def test_chi_co_phong(self):
        self.assertEqual(XD.ma_phong(self.GOC / "10_ACADEMY" / "_PROJECTS" / "acme", self.GOC), "10")

    def test_khong_nam_duoi_phong_nao(self):
        self.assertIsNone(XD.ma_phong(self.GOC / "khach" / "du-an", self.GOC))

    def test_thu_muc_thang_nam_khong_bi_nham_la_phong(self):
        self.assertIsNone(XD.ma_phong(self.GOC / "202612_BAI" / "x", self.GOC))

    def test_thu_muc_danh_so_phia_tren_cay_tram_khong_tinh(self):
        """F4: ổ `01_DATA/…/02_X` ở trên gốc cây trạm không phải phòng."""
        goc = Path(tempfile.gettempdir()) / "01_DATA" / "khach" / "02_X"
        self.assertEqual(XD.ma_phong(goc / "03_MARKETING" / "01_C", goc), "03.01")

    def test_khong_co_goc_hay_ngoai_goc_thi_khong_co_ma(self):
        path = self.GOC / "03_MARKETING" / "01_C"
        self.assertIsNone(XD.ma_phong(path, None))
        self.assertIsNone(XD.ma_phong(Path(tempfile.gettempdir()) / "khac" / "03_MARKETING", self.GOC))

    def test_dong_delivery_du_truong(self):
        dong = XD.dong_delivery("bai.docx", "ab" * 32, "2026-12-04", "03.01")
        self.assertTrue(dong.startswith("- DELIVERY;"))
        for needle in ("studio=agent-writing-studio", "date=2026-12-04", "file=bai.docx",
                       "sha256=" + "ab" * 32, "code=03.01"):
            self.assertIn(needle, dong)
        self.assertIn("code=-", XD.dong_delivery("bai.docx", "ab" * 32, "2026-12-04", None))

    def test_ghi_delivery_tao_project_md_va_khong_nhan_doi_dong_trung(self):
        with tempfile.TemporaryDirectory() as tmp:
            du_an = Path(tmp)
            dong = XD.dong_delivery("bai.docx", "cd" * 32, "2026-12-04", None)
            XD.ghi_delivery(du_an, dong)
            XD.ghi_delivery(du_an, dong)
            text = (du_an / "PROJECT.md").read_text(encoding="utf-8")
            self.assertEqual(text.count("- DELIVERY;"), 1)

    def test_ghi_delivery_giu_kieu_xuong_dong_crlf(self):
        """F2: nối thêm, không ghi đè — file CRLF của người dùng giữ nguyên byte phần cũ."""
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "PROJECT.md"
            project.write_bytes("# Dự án\r\nKhách: ACME\r\n".encode("utf-8"))
            XD.ghi_delivery(Path(tmp), XD.dong_delivery("bai.docx", "aa" * 32, "2026-12-04", None))
            data = project.read_bytes()
            self.assertTrue(data.startswith("# Dự án\r\nKhách: ACME\r\n".encode("utf-8")))
            self.assertTrue(data.endswith(b"code=-\r\n"))
            self.assertNotIn(b"\n- DELIVERY", data.replace(b"\r\n", b""))

    def test_ghi_delivery_giu_noi_dung_cu(self):
        with tempfile.TemporaryDirectory() as tmp:
            du_an = Path(tmp)
            (du_an / "PROJECT.md").write_text("# Dự án\n\nKhách: ACME", encoding="utf-8")
            XD.ghi_delivery(du_an, XD.dong_delivery("bai.docx", "ef" * 32, "2026-12-04", None))
            text = (du_an / "PROJECT.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Dự án\n\nKhách: ACME\n"))
            self.assertEqual(text.count("- DELIVERY;"), 1)


# ── 3. bước giao: hai chỗ được ghi, mọi chỗ khác bị từ chối ─────────────────────────────────────

class GiaoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.station = self.tmp / "tram"
        (self.station / "work" / "ca").mkdir(parents=True)
        self.nguon = self.station / "work" / "ca" / "polished.md"
        self.nguon.write_text("# Bài\n\nMột đoạn.\n", encoding="utf-8")
        self.sidecar = self.station / "work" / "ca" / "polished.provenance.json"
        self.sidecar.write_text('{"machine_written_spans": []}', encoding="utf-8")
        env = clean_env(WS_AGENT_WRITING_STUDIO=str(self.station))
        self._env = mock.patch.dict(os.environ, env, clear=True)
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._tmp.cleanup()

    def test_mac_dinh_la_out_cua_tram(self):
        self.assertEqual(XD.mac_dinh_out(), self.station / "out")

    def test_khong_tram_thi_out_trong_workspace_cua_repo(self):
        with mock.patch.dict(os.environ, clean_env(), clear=True):
            self.assertEqual(XD.mac_dinh_out(), ROOT / "workspace" / "out")

    def test_dich_trong_tram_ngoai_out_bi_tu_choi_khong_ghi_gi(self):
        dich = self.station / "work" / "ca"
        before = snapshot(self.station)
        with self.assertRaises(XD.TuChoi):
            XD.giao(self.nguon, dich, provenance=self.sidecar)
        self.assertEqual(snapshot(self.station), before)

    def test_dev_cua_tram_la_dich_du_an_thu_hop_le(self):
        """`_dev/` là vùng UAT/QA trong khung trạm chung — SC5 chạy ca thử ở đó."""
        XD.kiem_dich(self.station / "_dev" / "du-an-thu" / "bai.docx")  # không ném

    def test_dev_cases_tuy_chinh_dieu_khien_vung_giao_thu(self):
        key = "WS_AGENT_WRITING_STUDIO__SLOT_DEV_CASES"
        area = self.station / "thu-moi"
        with mock.patch.dict(os.environ, {key: str(area)}):
            XD.kiem_dich(area / "du-an" / "bai.docx")
            self.assertTrue(XD.la_thu_muc_du_an(area / "du-an"))
            with self.assertRaises(XD.TuChoi):
                XD.kiem_dich(self.station / "_dev" / "du-an" / "bai.docx")
        self.assertFalse(area.exists(), "kiểm tra đích chưa được tạo thư mục")

    def test_dich_trong_cay_source_repo_bi_tu_choi(self):
        dich = ROOT / "docs" / "giao-thu-khong-duoc-ghi"
        with self.assertRaises(XD.TuChoi):
            XD.giao(self.nguon, dich)
        self.assertFalse(dich.exists())

    def test_dich_workspace_out_cua_repo_khong_bi_coi_la_source(self):
        with mock.patch.dict(os.environ, clean_env(), clear=True):
            XD.kiem_dich(ROOT / "workspace" / "out" / "bai.docx")  # không ném

    def test_project_md_khong_phai_utf8_thi_tu_choi_truoc_khi_ghi_docx(self):
        """F3: không được giao dở — có docx mà thiếu dòng DELIVERY."""
        du_an = self.tmp / "khach" / "du-an"
        du_an.mkdir(parents=True)
        (du_an / "PROJECT.md").write_bytes("# Dự án".encode("utf-16"))
        with self.assertRaises(XD.TuChoi):
            XD.giao(self.nguon, du_an)
        self.assertFalse((du_an / "polished.docx").exists())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_thu_muc_rieng_khong_phai_du_an_thi_khong_de_project_md(self):
        """Review TK10 (NS2): `--out D:/thu-muc-cua-toi` chỉ nhận docx, không thêm file lạ."""
        rieng = self.tmp / "thu-muc-cua-toi"
        dich, dong = XD.giao(self.nguon, rieng, provenance=self.sidecar)
        self.assertTrue(dich.is_file())
        self.assertIsNone(dong)
        self.assertFalse((rieng / "PROJECT.md").exists())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_cli_thu_muc_rieng_bao_khong_ghi_delivery(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = XD.main([str(self.nguon), "--out", str(self.tmp / "thu-muc-cua-toi")])
        self.assertEqual(code, 0)
        self.assertIn("Không ghi dòng DELIVERY", out.getvalue())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_thu_muc_rieng_da_co_project_md_thi_van_noi_dong(self):
        rieng = self.tmp / "thu-muc-cua-toi"
        rieng.mkdir()
        (rieng / "PROJECT.md").write_text("# Dự án\n", encoding="utf-8")
        _, dong = XD.giao(self.nguon, rieng, hom_nay="2026-12-04")
        self.assertIn(dong, (rieng / "PROJECT.md").read_text(encoding="utf-8"))

    def test_cli_tu_choi_tra_ma_2(self):
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = XD.main([str(self.nguon), "--out", str(self.station / "corpus")])
        self.assertEqual(code, 2)
        self.assertIn("Từ chối", err.getvalue())

    def test_bien_tram_tuong_doi_thi_cli_tu_choi(self):
        err = io.StringIO()
        bien_hong = mock.patch.dict(os.environ, {XD.STATION.STATION_ENV: "tram-tuong-doi"})
        with bien_hong, redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = XD.main([str(self.nguon), "--out", str(self.tmp / "du-an")])
        self.assertEqual(code, 2)
        self.assertFalse((self.tmp / "du-an").exists())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_out_tro_dung_out_cua_tram_thi_khong_coi_la_du_an(self):
        dich, dong = XD.giao(self.nguon, self.station / "out")
        self.assertEqual(dich, self.station / "out" / "polished.docx")
        self.assertIsNone(dong)
        self.assertFalse((self.station / "out" / "PROJECT.md").exists())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_out_du_an_ghi_docx_sidecar_va_mot_dong_delivery_sha_khop(self):
        os.environ[WORKSPACES_VAR] = str(self.tmp / "ws")
        du_an = self.tmp / "ws" / "03_MARKETING" / "_PROJECTS" / "acme" / "202612_bai" / "01_CAMPAIGNS"
        dich, dong = XD.giao(self.nguon, du_an, provenance=self.sidecar, hom_nay="2026-12-04")
        self.assertEqual(dich, du_an / "polished.docx")
        self.assertTrue((du_an / "polished.provenance.json").is_file())
        sha = hashlib.sha256(dich.read_bytes()).hexdigest()
        text = (du_an / "PROJECT.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("- DELIVERY;"), 1)
        self.assertIn(f"sha256={sha}", text)
        self.assertIn("code=03.01", text)
        self.assertIn("date=2026-12-04", text)
        self.assertEqual(dong, text.strip().splitlines()[-1])

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_out_la_file_docx_thi_project_md_o_thu_muc_cha(self):
        os.environ[WORKSPACES_VAR] = str(self.tmp / "khach")
        du_an = self.tmp / "khach" / "du-an"
        dich, _ = XD.giao(self.nguon, du_an / "ban-giao.docx", hom_nay="2026-12-04")
        self.assertEqual(dich.name, "ban-giao.docx")
        self.assertIn("file=ban-giao.docx", (du_an / "PROJECT.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_khong_out_ghi_vao_out_cua_tram_khong_tao_project_md(self):
        dich, dong = XD.giao(self.nguon, None, provenance=self.sidecar)
        self.assertEqual(dich, self.station / "out" / "polished.docx")
        self.assertIsNone(dong)
        self.assertEqual(list(self.station.rglob("PROJECT.md")), [])

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_cli_khong_out_in_duong_tuyet_doi(self):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = XD.main([str(self.nguon), "--provenance", str(self.sidecar)])
        self.assertEqual(code, 0)
        self.assertIn(str((self.station / "out" / "polished.docx").resolve()), out.getvalue())

    @unittest.skipUnless(CO_DOCX, "cần python-docx")
    def test_cli_co_out_in_dong_delivery(self):
        os.environ[WORKSPACES_VAR] = str(self.tmp / "khach")
        du_an = self.tmp / "khach" / "du-an"
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = XD.main([str(self.nguon), "--out", str(du_an), "--provenance", str(self.sidecar)])
        self.assertEqual(code, 0)
        self.assertIn("DELIVERY", out.getvalue())
        self.assertIn("PROJECT.md", out.getvalue())


if __name__ == "__main__":
    unittest.main()
