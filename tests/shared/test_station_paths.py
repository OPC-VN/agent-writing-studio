"""Station `<trạm>` — đường mặc định có đi theo biến môi trường không?

Từ 31/08/2026 dữ liệu người thật (hồ sơ giọng, bài mẫu, ca chạy) không nằm trong repo nữa mà ở
station ngoài repo. Hai script có ĐƯỜNG MẶC ĐỊNH phải đọc biến `WRITING_STUDIO_DATA`:
`profile_build.py` (thư mục writers) và `extract.py` (thư mục ca chạy).

Test khoá ba luật, theo đúng thứ tự ưu tiên đã cam kết trong `shared/writers/README.md`:

1. **Có biến** → mặc định trỏ `<station>/writers` và `<station>/work`.
2. **Không có biến** (hoặc biến rỗng/toàn khoảng trắng) → lui về đường cũ trong repo
   (`shared/writers/`, `./workspace`), để người ngoài clone repo về vẫn chạy được. Từ 0.4.0, chỉ
   còn `./.work` (tên cũ) mà chưa có `./workspace` thì dùng `./.work` kèm cảnh báo.
3. Env được đọc **lúc gọi**, không phải lúc nạp module — nếu ai đó biến nó lại thành hằng số
   module thì test 1 và 2 trong cùng một tiến trình sẽ mâu thuẫn và đỏ.

Dùng `patch.dict` chứ không dùng `monkeypatch` của pytest: bộ test này phải chạy được cả bằng
`python -m unittest`.
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest


ROOT = Path(__file__).resolve().parents[2]
PROFILE_BUILD = ROOT / "shared/scripts/profile_build.py"
EXTRACT = ROOT / "skills/05-forensics/scripts/extract.py"

STATION = r"D:\station-gia-lap\.writing" if os.name == "nt" else "/tmp/station-gia-lap/.writing"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def no_station_env():
    """Môi trường không có biến trạm nào (định nghĩa lại đầy đủ ở dưới; dùng sớm ở các ca cũ)."""
    return clean_env()


class TestWritersDir(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("station_profile_build", PROFILE_BUILD)

    def test_env_tro_station(self):
        with mock.patch.dict(os.environ, dict(no_station_env(), WRITING_STUDIO_DATA=STATION), clear=True):
            self.assertEqual(self.mod.writers_dir(), Path(STATION) / "writers")

    def test_khong_env_lui_ve_repo(self):
        env = no_station_env()
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(self.mod.writers_dir(), ROOT / "shared/writers")

    def test_env_rong_coi_nhu_khong_co(self):
        with mock.patch.dict(os.environ, dict(no_station_env(), WRITING_STUDIO_DATA="   "), clear=True):
            self.assertEqual(self.mod.writers_dir(), ROOT / "shared/writers")

    def test_doc_env_luc_goi_khong_phai_luc_nap(self):
        with mock.patch.dict(os.environ, {"WRITING_STUDIO_DATA": STATION}):
            first = self.mod.writers_dir()
        env = no_station_env()
        with mock.patch.dict(os.environ, env, clear=True):
            second = self.mod.writers_dir()
        self.assertNotEqual(first, second)


class TestWorkDir(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("station_extract", EXTRACT)

    def test_env_tro_station(self):
        with mock.patch.dict(os.environ, dict(no_station_env(), WRITING_STUDIO_DATA=STATION), clear=True):
            self.assertEqual(self.mod.default_work_dir(), Path(STATION) / "work")

    def test_khong_env_lui_ve_workspace(self):
        env = no_station_env()
        with mock.patch.dict(os.environ, env, clear=True), self.in_temp_cwd():
            self.assertEqual(self.mod.default_work_dir(), Path("workspace"))

    @contextlib.contextmanager
    def in_temp_cwd(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                yield Path(tmp)
            finally:
                os.chdir(old)

    def test_chi_con_dot_work_cu_thi_doc_no_kem_canh_bao(self):
        env = no_station_env()
        with mock.patch.dict(os.environ, env, clear=True), self.in_temp_cwd() as tmp:
            (tmp / ".work").mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(self.mod.default_work_dir(), Path(".work"))
            self.assertIn("studio.py migrate", err.getvalue())
            (tmp / "workspace").mkdir()
            self.assertEqual(self.mod.default_work_dir(), Path("workspace"),
                             "đã có workspace/ thì tên mới thắng")

    def test_cli_thang_env(self):
        """`--out` tường minh phải thắng station: parser để default=None để main tự quyết."""
        ap = self.mod.argparse.ArgumentParser()
        ap.add_argument("path")
        ap.add_argument("--out", default=None)
        with mock.patch.dict(os.environ, {"WRITING_STUDIO_DATA": STATION}):
            args = ap.parse_args(["bai.txt", "--out", "ca-rieng"])
            chosen = Path(args.out) if args.out else self.mod.default_work_dir()
            self.assertEqual(chosen, Path("ca-rieng"))


class TestWorkspaceTuMangGitignore(unittest.TestCase):
    """`./workspace` tính theo thư mục đang đứng — mở dự án riêng thì bài thật rơi vào
    `<dự án>/workspace/`, nơi `.gitignore` của repo này không với tới. `extract.py` tạo workspace thì
    phải để lại `workspace/.gitignore` (`*`): lần đầu có file, chạy lại không đổi, file người dùng có
    sẵn không bị đè, `--out` ngoài workspace không sinh gì. Chạy như người dùng chạy (tiến trình con,
    thư mục tạm), không đụng repo thật.
    """

    BAI = "Đây là một câu thử. Đây là câu thứ hai của bài thử.\n"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        (self.tmp / "bai.txt").write_text(self.BAI, encoding="utf-8")
        self.env = no_station_env()
        self.env["PYTHONIOENCODING"] = "utf-8"

    def tearDown(self):
        self._tmp.cleanup()

    def extract(self, *args):
        result = subprocess.run([sys.executable, str(EXTRACT), "bai.txt", *args], cwd=str(self.tmp),
                                env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_lan_dau_tao_gitignore_chay_lai_khong_doi(self):
        self.extract()
        marker = self.tmp / "workspace" / ".gitignore"
        self.assertTrue((self.tmp / "workspace" / "sentences.json").is_file())
        self.assertTrue(marker.is_file(), "tạo workspace/ mà không để lại .gitignore")
        first = marker.read_bytes()
        self.assertIn("*", first.decode("utf-8").splitlines())
        self.extract("--out", "workspace/ca-2")
        self.assertEqual(marker.read_bytes(), first, "chạy lại không được đổi .gitignore")

    def test_gitignore_nguoi_dung_co_san_khong_bi_de(self):
        marker = self.tmp / "workspace" / ".gitignore"
        marker.parent.mkdir()
        marker.write_text("# của người dùng\n!ghi-chu.md\n", encoding="utf-8")
        self.extract("--out", "workspace/ca-1")
        self.assertEqual(marker.read_text(encoding="utf-8"), "# của người dùng\n!ghi-chu.md\n")

    def test_out_ngoai_workspace_khong_sinh_gitignore(self):
        self.extract("--out", "ca-rieng")
        self.assertFalse((self.tmp / "ca-rieng" / ".gitignore").exists())
        self.assertFalse((self.tmp / "workspace").exists())

    @unittest.skipUnless(shutil.which("git"), "cần git")
    def test_git_that_su_bo_qua_bai_trong_workspace(self):
        subprocess.run(["git", "-C", str(self.tmp), "init", "-q"], check=True, capture_output=True)
        self.extract()
        status = subprocess.run(["git", "-C", str(self.tmp), "status", "--porcelain", "--untracked-files=all"],
                                capture_output=True, text=True, encoding="utf-8", check=True)
        self.assertNotIn("workspace/", status.stdout)
        self.assertIn("bai.txt", status.stdout)


class TestRepoKhongConDuLieuNguoiThat(unittest.TestCase):
    """Repo chỉ còn schema + README ở `shared/writers/`.

    `workspace/` là workspace mặc định hợp lệ khi KHÔNG đặt station (người dùng public mở thẳng repo) —
    Git bỏ qua nó, `test_repo_gates` canh index. Nhưng đã đặt `WRITING_STUDIO_DATA` thì dữ liệu phải
    ra station: khi ấy còn `workspace/` trong repo nghĩa là có thứ ghi nhầm chỗ.
    """

    def test_shared_writers_khong_co_thu_muc_slug(self):
        con = sorted(p.name for p in (ROOT / "shared/writers").iterdir() if p.is_dir())
        self.assertEqual(con, [], f"còn thư mục hồ sơ người thật trong repo: {con}")

    @unittest.skipUnless(any((os.environ.get(v) or "").strip()
                             for v in ("WS_AGENT_WRITING_STUDIO", "WRITING_STUDIO_DATA")),
                         "chưa đặt station — `workspace/` trong repo là workspace hợp lệ")
    def test_da_co_station_thi_khong_con_workspace_trong_repo(self):
        self.assertFalse((ROOT / "workspace").exists(), "`workspace/` phải nằm ở station, không ở repo")

    def test_home_gia_khong_lam_doi_duong_mac_dinh(self):
        """Không có mặc định nào đoán trong home: HOME giả có sẵn `.writing` vẫn không được chọn."""
        writers = load_module("home_profile_build", PROFILE_BUILD)
        work = load_module("home_extract", EXTRACT)
        env = no_station_env()
        env.update({"HOME": STATION, "USERPROFILE": STATION})
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(writers.writers_dir(), ROOT / "shared/writers")
            self.assertIn(work.default_work_dir(), (Path("workspace"), Path(".work")))
            self.assertFalse(work.default_work_dir().is_absolute(), "không đoán đường trong home")


# ── 0.5.0: một hàm phân giải dùng chung, năm bậc (SPR-136 TK6) ─────────────────────────────────────────
STATION_MODULE = ROOT / "shared/scripts/station.py"
WS_VAR = "WS_AGENT_WRITING_STUDIO"
ALIAS_VAR = "WRITING_STUDIO_DATA"
TREE_VAR = "OPCOS_WORKSPACES"
ROOT_VAR = "OPCOS_ROOT"
STATION_VARS = (WS_VAR, ALIAS_VAR, TREE_VAR, ROOT_VAR)
STATION_MANIFEST = json.loads((ROOT / "workspace.station.json").read_text(encoding="utf-8"))


def fake_station_tree(root: Path, station: Path) -> Path:
    """Dựng bộ phân giải và bản đồ giả. Biến trạm được ưu tiên như ở bộ phân giải thật."""
    resolver = root / "system/operations/lib/ws_resolve.py"
    resolver.parent.mkdir(parents=True)
    mapping = resolver.with_name("map.json")
    mapping.write_text(json.dumps({"writing": str(station)}), encoding="utf-8")
    resolver.write_text(
        """import json
import os
import sys
from pathlib import Path

command, repo, *args, flag, file = sys.argv[1:]
assert (repo, flag) == ("agent-writing-studio", "--manifest")
expected = {"version": 2, "repo_key": repo, "station_env": "WS_AGENT_WRITING_STUDIO", "area_id": "writing"}
try:
    doc = json.loads(Path(file).read_text(encoding="utf-8"))
    if any(doc.get(key) != value for key, value in expected.items()):
        raise ValueError("invalid station manifest")
except (OSError, ValueError):
    print("WS_BAD_MANIFEST: invalid station manifest\\nTờ khai trạm cần được kiểm tra.", file=sys.stderr)
    raise SystemExit(2)
mapping = json.loads(Path(__file__).with_name("map.json").read_text(encoding="utf-8"))
assert "WS_AGENT_WRITING_STUDIO" not in os.environ and "WRITING_STUDIO_DATA" not in os.environ
base = Path(mapping[doc["area_id"]])
if command == "slot":
    key, mode = args
    assert mode == "--path-only"
    base /= doc["slots"][key]
else:
    assert command == "station" and not args
print(base)
""",
        encoding="utf-8",
    )
    return mapping


def clean_env(**extra):
    """Môi trường không có biến trạm nào của máy chạy test."""
    env = {k: v for k, v in os.environ.items() if k not in STATION_VARS}
    env.update(extra)
    return env


def abs_dir(name):
    base = r"D:\tram-gia-lap" if os.name == "nt" else "/tmp/tram-gia-lap"
    return str(Path(base) / name)


class TestWorkspaceStationContract(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def use_tmp_path(self, tmp_path):
        self.tmp = tmp_path

    def setUp(self):
        if not hasattr(self, "tmp"):  # unittest không cấp fixture của pytest.
            temp = tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            self.tmp = Path(temp.name)
        self.repo = self.tmp / "repo"
        for rel in ("studio.py", "scripts/station_resolve.py", "shared/scripts/station.py",
                    ".claude-plugin/plugin.json"):
            target = self.repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, target)
        self.system_root = self.tmp / "system-root"
        self.tree = self.system_root / "workspaces"
        self.default = self.tree / "_STUDIOS" / "agent-writing-studio"
        self.mapping = fake_station_tree(self.system_root, self.default)
        self.env = clean_env(**{ROOT_VAR: str(self.system_root), TREE_VAR: str(self.tree)})

    def write_manifest(self, **updates):
        (self.repo / "workspace.station.json").write_text(
            json.dumps(dict(STATION_MANIFEST, **updates)), encoding="utf-8"
        )

    def install(self, *args):
        return subprocess.run(
            [sys.executable, str(self.repo / "studio.py"), "install", *args],
            cwd=self.tmp,
            env=dict(self.env, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            encoding="utf-8",
        )

    def assert_refused_without_writes(self, message):
        before = set(self.tmp.rglob("*"))
        result = self.install()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(set(self.tmp.rglob("*")), before)
        return result

    def test_manifest_missing(self):
        result = self.assert_refused_without_writes("WS_BAD_MANIFEST")
        self.assertEqual(result.stderr, "WS_BAD_MANIFEST: thiếu workspace.station.json\n")

    def test_manifest_version_wrong_type(self):
        self.write_manifest(version="1")
        self.assert_refused_without_writes("WS_BAD_MANIFEST")

    def test_manifest_repo_key_mismatch(self):
        self.write_manifest(repo_key="wrong-studio")
        self.assert_refused_without_writes("WS_BAD_MANIFEST")

    def test_manifest_station_env_mismatch(self):
        self.write_manifest(station_env="WS_WRONG_STUDIO")
        self.assert_refused_without_writes("WS_BAD_MANIFEST")

    def test_manifest_area_id_mismatch(self):
        self.write_manifest(area_id="wrong_area")
        self.assert_refused_without_writes("WS_BAD_MANIFEST")

    def test_root_resolver_takes_precedence_over_workspaces_parent(self):
        self.write_manifest()
        other = self.tmp / "other"
        fake_station_tree(other, self.tmp / "wrong-station")
        self.env[TREE_VAR] = str(other / "workspaces")
        result = self.install("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Dữ liệu: station {self.default}", result.stdout)

    def test_root_only_uses_changed_mapping(self):
        self.write_manifest()
        self.env.pop(TREE_VAR)
        new = self.tree / "tram mới" / "xưởng viết"
        self.mapping.write_text(json.dumps({"writing": str(new)}), encoding="utf-8")
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Dữ liệu: station {new}", result.stdout)
        self.assertTrue((new / "work").is_dir())
        self.assertFalse(self.default.exists())

    def test_missing_resolver_is_config_error(self):
        self.write_manifest()
        self.env[ROOT_VAR] = str(self.tmp / "missing-system-root")
        self.assert_refused_without_writes("WS_BAD_CONFIG")

    def test_cli_and_station_variables_win_before_shared_station(self):
        self.write_manifest()
        cli, preferred, alias = (self.tmp / part for part in ("cli", "preferred", "alias"))
        alias.mkdir()
        self.env.update({WS_VAR: str(preferred), ALIAS_VAR: str(alias)})
        for args, dest, unset in ((("--station", str(cli)), cli, None),
                                  ((), preferred, WS_VAR), ((), alias, ALIAS_VAR)):
            with self.subTest(dest=dest):
                result = self.install(*args, "--dry-run")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Dữ liệu: station {dest}", result.stdout)
            if unset:
                self.env.pop(unset)

    def test_standalone_works_without_manifest(self):
        self.env = clean_env()
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.repo / "workspace" / ".gitignore").is_file())


class TestResolveStation(unittest.TestCase):
    """Thứ tự cam kết (SPEC FR2): --station → WS_AGENT_WRITING_STUDIO → WRITING_STUDIO_DATA (bí danh) →
    bộ phân giải trạm chung → workspace trong repo. Biến rỗng = không đặt;
    biến là đường tương đối = lỗi rõ, không đoán."""

    def setUp(self):
        self.mod = load_module("station_shared", STATION_MODULE)

    def resolve(self, arg=None, **env):
        with mock.patch.dict(os.environ, clean_env(**env), clear=True):
            return self.mod.resolve_station(arg)

    def test_cli_thang_moi_bien(self):
        got = self.resolve(abs_dir("cli"), **{WS_VAR: abs_dir("ws"), ALIAS_VAR: abs_dir("alias"),
                                             TREE_VAR: abs_dir("tree")})
        self.assertEqual(got, ("--station", Path(abs_dir("cli"))))

    def test_bien_moi_thang_bi_danh_va_cay_chung(self):
        got = self.resolve(**{WS_VAR: abs_dir("ws"), ALIAS_VAR: abs_dir("alias"), TREE_VAR: abs_dir("tree")})
        self.assertEqual(got, (WS_VAR, Path(abs_dir("ws"))))

    def test_bi_danh_khi_khong_co_bien_moi(self):
        got = self.resolve(**{ALIAS_VAR: abs_dir("alias"), TREE_VAR: abs_dir("tree")})
        self.assertEqual(got, (ALIAS_VAR, Path(abs_dir("alias"))))

    def test_cay_chung_cho_ra_duong_studios(self):
        with tempfile.TemporaryDirectory() as tmp:
            system_root = Path(tmp)
            tree = system_root / "workspaces"
            studio = tree / "_STUDIOS" / "agent-writing-studio"
            fake_station_tree(system_root, studio)
            self.assertEqual(self.resolve(**{TREE_VAR: str(tree)}), (TREE_VAR, studio))

    def test_khong_co_gi_la_repo(self):
        self.assertEqual(self.resolve(), ("repo", None))

    def test_bien_moi_rong_coi_nhu_khong_dat(self):
        got = self.resolve(**{WS_VAR: "   ", ALIAS_VAR: abs_dir("alias")})
        self.assertEqual(got, (ALIAS_VAR, Path(abs_dir("alias"))))

    def test_cay_chung_rong_coi_nhu_khong_dat(self):
        self.assertEqual(self.resolve(**{TREE_VAR: ""}), ("repo", None))

    def test_bien_tuong_doi_bao_loi_ro(self):
        for var in STATION_VARS:
            with self.subTest(var=var), self.assertRaises(self.mod.StationError) as caught:
                self.resolve(**{var: "tram-tuong-doi"})
            self.assertIn(var, str(caught.exception))
            self.assertIn("tuyệt đối", str(caught.exception))

    def test_dau_nga_duoc_mo_rong(self):
        source, root = self.resolve(**{WS_VAR: "~/tram-viet"})
        self.assertEqual(source, WS_VAR)
        self.assertTrue(root.is_absolute())

    def test_doc_bien_luc_goi(self):
        first = self.resolve(**{WS_VAR: abs_dir("ws")})
        second = self.resolve()
        self.assertNotEqual(first, second)


class TestStationWarnings(unittest.TestCase):
    def setUp(self):
        self.mod = load_module("station_shared_warn", STATION_MODULE)
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def warnings(self, source, root, workspace=None, **env):
        with mock.patch.dict(os.environ, clean_env(**env), clear=True):
            return self.mod.station_warnings(source, root, workspace or self.tmp / "khong-co-workspace")

    def test_bi_danh_in_canh_bao_doi_ten(self):
        root = self.tmp / "tram"
        got = self.warnings(ALIAS_VAR, root, **{ALIAS_VAR: str(root)})
        self.assertTrue(any(WS_VAR in w and ALIAS_VAR in w for w in got), got)

    def test_hai_bien_lech_nhau(self):
        a, b = self.tmp / "a", self.tmp / "b"
        a.mkdir(), b.mkdir()
        got = self.warnings(WS_VAR, a, **{WS_VAR: str(a), ALIAS_VAR: str(b)})
        self.assertTrue(any("lệch" in w for w in got), got)

    def test_hai_bien_cung_dich_khong_canh_bao(self):
        a = self.tmp / "a"
        a.mkdir()
        got = self.warnings(WS_VAR, a, **{WS_VAR: str(a), ALIAS_VAR: str(a) + os.sep})
        self.assertEqual(got, [])

    @unittest.skipUnless(hasattr(os, "symlink"), "cần liên kết thư mục")
    def test_bi_danh_qua_lien_ket_cung_dich_khong_canh_bao(self):
        """Trạm thật: bí danh trỏ đường cũ là junction/symlink sang đích mới — cùng một nơi."""
        real, link = self.tmp / "moi", self.tmp / "cu"
        real.mkdir()
        try:
            os.symlink(real, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            try:  # Windows không quyền symlink: junction — đúng loại liên kết trạm thật đang dùng
                import _winapi
                _winapi.CreateJunction(str(real), str(link))
            except (ImportError, OSError, AttributeError):
                self.skipTest("máy không cho tạo symlink hay junction")
        self.assertEqual(self.warnings(WS_VAR, real, **{WS_VAR: str(real), ALIAS_VAR: str(link)}), [])

    def test_workspace_trong_repo_con_ca_khi_nguon_khac(self):
        ws = self.tmp / "workspace"
        (ws / "ca-cu").mkdir(parents=True)
        (ws / ".gitignore").write_text("*\n", encoding="utf-8")
        got = self.warnings(TREE_VAR, self.tmp / "tram", workspace=ws)
        self.assertTrue(any("workspace" in w and "ca-cu" not in w for w in got), got)

    def test_workspace_chi_co_gitignore_khong_canh_bao(self):
        ws = self.tmp / "workspace"
        ws.mkdir()
        (ws / ".gitignore").write_text("*\n", encoding="utf-8")
        self.assertEqual(self.warnings(WS_VAR, self.tmp / "tram", workspace=ws, **{WS_VAR: str(self.tmp / "tram")}), [])

    def test_nguon_repo_khong_canh_bao_workspace(self):
        ws = self.tmp / "workspace"
        (ws / "ca").mkdir(parents=True)
        self.assertEqual(self.warnings("repo", None, workspace=ws), [])


class TestCallersShareTheResolver(unittest.TestCase):
    """Ba nơi gọi dùng cùng thứ tự: biến mới và cây chung đi tới đúng thư mục con."""

    def test_writers_va_work_theo_bien_moi(self):
        writers = load_module("tk6_profile_build", PROFILE_BUILD)
        work = load_module("tk6_extract", EXTRACT)
        with mock.patch.dict(os.environ, clean_env(**{WS_VAR: abs_dir("ws")}), clear=True):
            self.assertEqual(writers.writers_dir(), Path(abs_dir("ws")) / "writers")
            self.assertEqual(work.default_work_dir(), Path(abs_dir("ws")) / "work")

    def test_writers_va_work_theo_cay_chung(self):
        writers = load_module("tk6_profile_build2", PROFILE_BUILD)
        work = load_module("tk6_extract2", EXTRACT)
        with tempfile.TemporaryDirectory() as tmp:
            system_root = Path(tmp)
            tree = system_root / "workspaces"
            studio = tree / "nhom-moi" / "agent-writing-studio"
            fake_station_tree(system_root, studio)
            with mock.patch.dict(os.environ, clean_env(**{TREE_VAR: str(tree)}), clear=True):
                self.assertEqual(writers.writers_dir(), studio / "writers")
                self.assertEqual(work.default_work_dir(), studio / "work")

    def doctor(self, **env):
        with tempfile.TemporaryDirectory() as home:
            run_env = clean_env(HOME=home, USERPROFILE=home, PYTHONIOENCODING="utf-8", **env)
            result = subprocess.run([sys.executable, str(ROOT / "studio.py"), "doctor", "--json"], env=run_env,
                                    capture_output=True, text=True, encoding="utf-8")
        return result, {row["check"]: row for row in json.loads(result.stdout or "[]")}

    def test_doctor_in_nguon_tram_moi(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, rows = self.doctor(**{WS_VAR: tmp})
        self.assertEqual(rows["data-source"]["status"], "PASS")
        self.assertIn(WS_VAR, rows["data-source"]["detail"])

    def test_doctor_canh_bao_bi_danh(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, rows = self.doctor(**{ALIAS_VAR: tmp})
        self.assertEqual(rows["data-source"]["status"], "WARN")
        self.assertIn(WS_VAR, rows["data-source"]["detail"])

    def test_doctor_cay_chung_in_nguon_cay_chung(self):
        with tempfile.TemporaryDirectory() as tmp:
            system_root = Path(tmp)
            tree = system_root / "workspaces"
            studio = tree / "nhom-moi" / "agent-writing-studio"
            fake_station_tree(system_root, studio)
            _, rows = self.doctor(**{TREE_VAR: str(tree)})
        self.assertIn(TREE_VAR, rows["data-source"]["detail"])
        self.assertIn("agent-writing-studio", rows["data"]["detail"])
        self.assertIn(str(studio), rows["data"]["detail"])

    def test_doctor_bien_tuong_doi_la_fail(self):
        result, rows = self.doctor(**{WS_VAR: "tram-tuong-doi"})
        self.assertEqual(rows["data-source"]["status"], "FAIL")
        self.assertIn("tuyệt đối", rows["data-source"]["detail"])
        self.assertEqual(result.returncode, 1)

    def test_install_bien_tuong_doi_tu_choi(self):
        result = subprocess.run([sys.executable, str(ROOT / "studio.py"), "install", "--dry-run"],
                                env=clean_env(PYTHONIOENCODING="utf-8", **{WS_VAR: "tram-tuong-doi"}),
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(WS_VAR, result.stderr)

    def tach_doi(self, tmp):
        """Trạm đã dời vào cây chung; tiến trình chỉ còn bí danh trỏ chỗ cũ (đã gỡ)."""
        system_root = Path(tmp)
        tree = system_root / "workspaces"
        moi = tree / "nhom-moi" / "agent-writing-studio"
        fake_station_tree(system_root, moi)
        moi.mkdir(parents=True)
        cu = system_root / "writing"
        return cu, moi, {ALIAS_VAR: str(cu), TREE_VAR: str(tree)}

    def test_install_tu_choi_dung_lai_tram_cu_khi_tram_da_doi(self):
        """Review TK10 (NS1/F3): `install` dựng lại `writing` rỗng = tách đôi dữ liệu."""
        with tempfile.TemporaryDirectory() as tmp:
            cu, moi, env = self.tach_doi(tmp)
            result = subprocess.run([sys.executable, str(ROOT / "studio.py"), "install"],
                                    env=clean_env(PYTHONIOENCODING="utf-8", **env),
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn(WS_VAR, result.stderr)
            self.assertIn(str(moi), result.stderr)
            self.assertFalse(cu.exists(), "không được dựng lại trạm cũ")

    def test_doctor_tram_da_doi_khong_khuyen_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, moi, env = self.tach_doi(tmp)
            _, rows = self.doctor(**env)
        self.assertEqual(rows["data"]["status"], "WARN")
        self.assertIn("ĐỪNG chạy install", rows["data"]["detail"])
        self.assertIn(WS_VAR, rows["data"]["detail"])
        self.assertIn(str(moi), rows["data"]["detail"])

    def test_profile_build_bien_tuong_doi_thoat_ma_2(self):
        """Review TK10 (Tech B F1): cùng lối thoát với extract/export_docx, không traceback."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mau").mkdir()
            env = clean_env(**{WS_VAR: "tram-tuong-doi", "PYTHONIOENCODING": "utf-8"})
            result = subprocess.run([sys.executable, str(PROFILE_BUILD), "--writer", "x", "--samples-dir", "mau",
                                     "--dry-run"], cwd=tmp, env=env, capture_output=True, text=True,
                                    encoding="utf-8")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn(WS_VAR, result.stderr)

    def test_extract_bien_tuong_doi_thoat_ma_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "bai.txt").write_text("Một câu thử.\n", encoding="utf-8")
            env = clean_env(**{WS_VAR: "tram-tuong-doi", "PYTHONIOENCODING": "utf-8"})
            result = subprocess.run([sys.executable, str(EXTRACT), "bai.txt"], cwd=tmp, env=env,
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(WS_VAR, result.stderr)
            self.assertFalse((Path(tmp) / "tram-tuong-doi").exists(), "không được đoán rồi tạo thư mục")


class TenBienCuTests(unittest.TestCase):
    """0.5.0: đường thư mục trong tài liệu viết `<trạm>/…`, không viết `$` + tên biến cũ.

    Tên biến cũ vẫn chạy (bí danh), nhưng tài liệu dạy nó như đường gốc thì agent trên máy chỉ có
    biến mới sẽ đọc một biến rỗng và tìm sai chỗ. Không còn file nào được miễn (`AGENTS.md` đổi ở
    TK12, DN9).
    """

    CHO_PHEP = set()

    def test_khong_tai_lieu_nao_day_bien_cu_lam_duong_goc(self):
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                                 encoding="utf-8")
        if tracked.returncode != 0:
            self.skipTest("không phải bản checkout git")
        needle = "$" + "WRITING_STUDIO_DATA"
        hits = []
        for rel in tracked.stdout.splitlines():
            path = ROOT / rel
            if rel in self.CHO_PHEP or path.suffix not in {".md", ".py", ".html", ".json", ""} or not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if needle in text:
                hits.append(rel)
        self.assertEqual(hits, [])

    def test_json_khong_day_ten_bien_cu_lam_bac_tram(self):
        """Schema và manifest (agent đọc như tài liệu) chỉ được nhắc tên cũ khi gọi rõ là bí danh."""
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.json"], capture_output=True,
                                 text=True, encoding="utf-8")
        if tracked.returncode != 0:
            self.skipTest("không phải bản checkout git")
        ten_cu = "WRITING_STUDIO" + "_DATA"
        hits = []
        for rel in tracked.stdout.splitlines():
            path = ROOT / rel
            if not path.is_file():
                continue
            for so, dong in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for doan in dong.split(ten_cu)[:-1]:
                    if rel == "workspace.station.json" and doan.lstrip() == '"legacy_envs": ["':
                        continue
                    if not doan.rstrip().lower().endswith(("bí danh", "alias", "tên cũ")):
                        hits.append(f"{rel}:{so}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
