#!/usr/bin/env python3
"""agent-writing-studio — doctor · install · update · uninstall · migrate.

Chạy bằng Python 3.10 trở lên, **chỉ thư viện chuẩn**, trên Windows và macOS (Linux cũng được):

    python studio.py doctor              # kiểm, không sửa gì
    python studio.py install [--station PATH] [--host claude] [--dry-run]
    python studio.py update  [--yes]     # git pull --ff-only, từ chối khi checkout có sửa dở
    python studio.py uninstall [--host claude]
    python studio.py migrate [--undo] [--yes]   # dời `workspace/` hay `.work/` (tên cũ) → `workspaces/`, xem trước mặc định

Repo này không có engine: skill là văn bản agent đọc, script trong `shared/` và `skills/*/scripts/`
chỉ là lớp kiểm chứng. Vì vậy bộ vòng đời cố ý mỏng:

- **install** chỉ dựng thư mục dữ liệu (workspace `workspaces/` trong repo, hoặc station ngoài repo khi
  có `--station` hay biến trạm `WS_AGENT_WRITING_STUDIO`) rồi **in** lệnh đăng ký plugin cho host. Nó không tự sửa
  cấu hình của Claude, Codex hay Antigravity — người dùng hoặc agent chạy lệnh in ra, sau khi đọc.
- **uninstall** chỉ in lệnh gỡ plugin. Nó **không bao giờ xoá dữ liệu**: `workspaces/`, station và kho
  tri thức là của người dùng.
- **migrate** đổi tên workspace cũ `workspace/` (trước 0.8.0) hay `.work/` (trước 0.4.0) thành `workspaces/`
  bằng MỘT lần đổi tên thư mục, ghi nhật ký vào `workspaces/.studio-migrate.json` để `migrate --undo` trả lại. Không `--yes` thì
  chỉ in kế hoạch. Có cả hai thư mục thì từ chối — không tự gộp dữ liệu của người dùng.
- **doctor** báo từng dòng `PASS` / `WARN` / `FAIL` / `NOT_CHECKED`. Thiếu thư viện tuỳ chọn là
  `WARN`, không phải `FAIL`; thứ không kiểm được thì nói `NOT_CHECKED`, không tô xanh.

Mã thoát: 0 = không có `FAIL` · 1 = có `FAIL` · 2 = từ chối làm (tham số sai, checkout có sửa dở,
đích ghi nằm trong cây source).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "agent-writing-studio"
MIN_PYTHON = (3, 10)

# Phân giải trạm dùng chung với profile_build.py, extract.py — một hàm, một thứ tự (0.5.0).
_STATION_SPEC = importlib.util.spec_from_file_location("writing_station", ROOT / "shared" / "scripts" / "station.py")
STATION = importlib.util.module_from_spec(_STATION_SPEC)
_STATION_SPEC.loader.exec_module(STATION)
STATION_ENV = STATION.STATION_ENV          # WS_AGENT_WRITING_STUDIO
ALIAS_ENV = STATION.ALIAS_ENV              # WRITING_STUDIO_DATA — bí danh cũ
WORKSPACES_ENV = STATION.WORKSPACES_ENV
KNOWLEDGE_ENV = "WRITING_STUDIO_KNOWLEDGE"

WORKSPACE = ROOT / "workspaces"
# Tên workspace cũ: `workspace/` (trước 0.8.0), `.work/` (trước 0.4.0). Còn đọc làm đường lùi
# (doctor báo WARN) cho tới khi người dùng chạy `migrate`; không bao giờ tự dời hay tự xoá.
# Tên cũ đang dùng = tên đầu tiên còn là thư mục; không còn cái nào thì là `workspace/`.
LEGACY_WORKSPACES = (ROOT / "workspace", ROOT / ".work")
LEGACY_WORKSPACE = next((p for p in LEGACY_WORKSPACES if p.is_dir()), LEGACY_WORKSPACES[0])
JOURNAL_NAME = ".studio-migrate.json"
STATION_SLOTS = ("work", "exports", "corpus")
# Trạm nằm trong cây trạm chung (`<...>/_STUDIOS/<tên repo>`) thì có thêm khung chung của cây đó:
# mục lục và tờ khai repo. Chỉ tạo khi chưa có — người dùng sửa tay thì giữ nguyên.
STUDIOS_DIR = STATION.STUDIOS_DIR
STATION_INDEX = """# agent-writing-studio — trạm

Mục lục trạm (do `python studio.py install` tạo một lần; sửa tay được, install không ghi đè).

| Thư mục | Chứa |
|---|---|
| `work/` | thư mục ca `<slug>/` — xưởng của agent, mỗi bài một thư mục |
| `out/` | bản giao khi lệnh giao không có `--out` |
| `corpus/` | bài mẫu, tư liệu đối chiếu cho trục 5 |
| `writers/`, `audiences/` | hồ sơ giọng, chân dung độc giả (khi không dùng kho tri thức riêng) |

Bản giao cho một dự án đi thẳng vào thư mục dự án (`--out`), kèm một dòng `DELIVERY` trong
`PROJECT.md` của dự án đó — không nằm lại trong trạm.
"""

AXES = ("01-context-architect", "02-cowriter", "03-critique", "04-humanizer", "05-forensics")
SUB_SKILLS = ("05a-reading", "05b-scoring", "05c-reporting", "05d-calibration")
COMMANDS = ("01-context", "02-draft", "03-critique", "04-humanize", "05-audit", "deliver-docx", "list")
GENRE_COUNT = 10

VERSION_FILES = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json")
MARKETPLACE = ".claude-plugin/marketplace.json"
CITATION = "CITATION.cff"

OPTIONAL_LIBS = (
    ("jsonschema", "jsonschema", "kiểm schema của docs/samples/ và test"),
    ("yaml", "PyYAML", "đọc hồ sơ thể loại, dựng hồ sơ giọng"),
    ("underthesea", "underthesea", "tách từ tiếng Việt cho bộ đếm (thiếu thì đo ở mức âm tiết)"),
    ("docx", "python-docx", "giao bản .docx"),
)

HOSTS = ("claude", "codex", "antigravity", "claude-desktop")

EXIT_OK, EXIT_FAIL, EXIT_REFUSED = 0, 1, 2
PASS, WARN, FAIL, NOT_CHECKED = "PASS", "WARN", "FAIL", "NOT_CHECKED"


# ── phân giải đường dữ liệu ─────────────────────────────────────────────────────────────

def env_path(name: str) -> Path | None:
    value = (os.environ.get(name) or "").strip()
    return Path(value).expanduser() if value else None


def workspace_state() -> str:
    """Trạng thái hai thư mục workspace trong repo: `fresh` · `new` · `legacy` · `both`."""
    new, old = WORKSPACE.exists(), LEGACY_WORKSPACE.is_dir()
    if new and old:
        return "both"
    if old:
        return "legacy"
    return "new" if new else "fresh"


def resolve_data(station_arg: str | None = None) -> tuple[str, Path]:
    """(chế độ, gốc dữ liệu). Thứ tự ở `shared/scripts/station.py`: --station → WS_AGENT_WRITING_STUDIO →
    WRITING_STUDIO_DATA (bí danh) → bộ phân giải trạm chung → workspace trong repo.

    Workspace trong repo là `workspaces/`; chỉ khi repo còn tên cũ (`workspace/` hay `.work/`) mà CHƯA có
    `workspaces/` thì đọc thư mục cũ — chế độ `legacy`, doctor báo WARN và chỉ lệnh `migrate`.
    Không có mặc định nào đoán trong thư mục home. Biến trạm là đường tương đối → `STATION.StationError`.
    """
    _, station = STATION.resolve_station(station_arg)
    return _data_at(station)


def _data_at(station: Path | None) -> tuple[str, Path]:
    if station is not None:
        return "station", station
    if workspace_state() == "legacy":
        return "legacy", LEGACY_WORKSPACE
    return "workspace", WORKSPACE


def resolve_knowledge() -> tuple[str | None, Path | None]:
    path = env_path(KNOWLEDGE_ENV)
    return (KNOWLEDGE_ENV, path) if path else (None, None)


def inside_source_tree(path: Path) -> bool:
    """Đích ghi nằm trong cây source mà không phải workspace (mới hay cũ) ⇒ từ chối."""
    try:
        resolved = path.resolve()
        resolved.relative_to(ROOT)
    except ValueError:
        return False
    for allowed in (WORKSPACE, *LEGACY_WORKSPACES):
        try:
            resolved.relative_to(allowed.resolve())
            return False
        except ValueError:
            continue
    return True


MIGRATE_HINT = "chạy `python studio.py migrate` (xem trước) rồi `python studio.py migrate --yes`"
BOTH_HINT = (f"repo có cả `workspaces/` lẫn `{LEGACY_WORKSPACE.name}/` (tên cũ) — studio không tự gộp. Hỏi người dùng giữ "
             "bên nào, chuyển tay các ca cần giữ rồi xoá bên còn lại (xem docs/troubleshooting.md)")


# ── doctor ──────────────────────────────────────────────────────────────────────────────

def manifest_versions(root: Path = ROOT) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for rel in VERSION_FILES:
        found[rel] = json.loads((root / rel).read_text(encoding="utf-8")).get("version")
    market = json.loads((root / MARKETPLACE).read_text(encoding="utf-8"))
    for plugin in market.get("plugins") or []:
        found[f"{MARKETPLACE}#{plugin.get('name')}"] = plugin.get("version")
    match = re.search(r"(?m)^version:\s*\"?([^\"\s]+)\"?\s*$",
                      (root / CITATION).read_text(encoding="utf-8"))
    found[CITATION] = match.group(1) if match else None
    return found


def check_python():
    ok = sys.version_info[:2] >= MIN_PYTHON
    version = ".".join(map(str, sys.version_info[:3]))
    return (PASS if ok else FAIL, "python",
            version if ok else f"{version} — cần {MIN_PYTHON[0]}.{MIN_PYTHON[1]} trở lên")


def check_layout():
    missing = [f"skills/{a}/SKILL.md" for a in AXES if not (ROOT / "skills" / a / "SKILL.md").is_file()]
    missing += [f"skills/05-forensics/{s}/SKILL.md" for s in SUB_SKILLS
                if not (ROOT / "skills" / "05-forensics" / s / "SKILL.md").is_file()]
    missing += [f"commands/{c}.md" for c in COMMANDS if not (ROOT / "commands" / f"{c}.md").is_file()]
    if missing:
        return FAIL, "repo", "thiếu " + ", ".join(missing)
    return PASS, "repo", f"{len(AXES) + len(SUB_SKILLS)} skill · {len(COMMANDS)} lệnh"


def check_manifests():
    try:
        found = manifest_versions()
    except (OSError, ValueError) as error:
        return FAIL, "manifest", f"không đọc được: {error}"
    values = set(found.values())
    if None in values or len(values) != 1:
        return FAIL, "manifest", "phiên bản lệch: " + json.dumps(found, ensure_ascii=False)
    return PASS, "manifest", f"{values.pop()} ở {len(found)} chỗ khai"


def check_genres():
    genres = sorted(p for p in (ROOT / "shared" / "genres").glob("*.md") if not p.name.startswith("_"))
    if len(genres) != GENRE_COUNT:
        return FAIL, "genres", f"có {len(genres)} hồ sơ, cần {GENRE_COUNT}"
    if importlib.util.find_spec("yaml") is None:
        return NOT_CHECKED, "genres", f"{len(genres)} hồ sơ; chưa có PyYAML nên chưa đọc thử khối yaml"
    import yaml

    broken = []
    for path in genres:
        blocks = re.findall(r"(?ms)^```yaml\r?\n(.*?)^```", path.read_text(encoding="utf-8"))
        try:
            if not blocks:
                raise ValueError("không có khối yaml")
            for block in blocks:
                yaml.safe_load(block)
        except (ValueError, yaml.YAMLError):
            broken.append(path.name)
    if broken:
        return FAIL, "genres", "khối yaml hỏng: " + ", ".join(broken)
    return PASS, "genres", f"{len(genres)} hồ sơ đọc được"


def check_samples():
    folder = ROOT / "docs" / "samples"
    pairs = (("context.json", "context.schema.json"), ("critique.expected.json", "critique.schema.json"))
    missing = [name for name, _ in pairs if not (folder / name).is_file()]
    if missing or not (folder / "bai-mau.md").is_file():
        return FAIL, "samples", "thiếu " + ", ".join(missing or ["bai-mau.md"])
    if importlib.util.find_spec("jsonschema") is None:
        return NOT_CHECKED, "samples", "chưa có jsonschema nên chưa kiểm schema"
    from jsonschema import Draft202012Validator

    problems = []
    for name, schema_name in pairs:
        schema = json.loads((ROOT / "shared" / "schemas" / schema_name).read_text(encoding="utf-8"))
        data = json.loads((folder / name).read_text(encoding="utf-8"))
        errors = list(Draft202012Validator(schema).iter_errors(data))
        if errors:
            problems.append(f"{name}: {errors[0].message[:80]}")
    if problems:
        return FAIL, "samples", "; ".join(problems)
    return PASS, "samples", "bài mẫu + context + critique kỳ vọng hợp lệ theo schema (offline)"


def check_data_source():
    """Dòng nguồn trạm: bậc nào của thứ tự phân giải đã thắng, kèm mọi cảnh báo lệch/bí danh."""
    try:
        source, root = STATION.resolve_station()
    except STATION.StationError as error:
        return FAIL, "data-source", str(error)
    warnings = STATION.station_warnings(source, root, WORKSPACE)
    label = "workspace trong repo (không đặt biến trạm nào)" if source == STATION.REPO else source
    if warnings:
        return WARN, "data-source", f"{label} — " + "; ".join(warnings)
    return PASS, "data-source", label


def check_data():
    if workspace_state() == "both":
        return FAIL, "data", BOTH_HINT
    try:
        source, station = STATION.resolve_station()
        mode, root = _data_at(station)
        moved = STATION.moved_alias(source, station)
    except STATION.StationError as error:
        return FAIL, "data", str(error)
    if mode == "legacy":
        return WARN, "data", f"đang đọc {root} (tên cũ trước 0.4.0) — {MIGRATE_HINT}"
    if mode == "workspace":
        return PASS, "data", f"workspace {root} (mặc định; Git bỏ qua) — đặt {STATION_ENV} nếu muốn station riêng"
    if moved is not None:
        return WARN, "data", (f"bí danh {STATION.ALIAS_ENV} trỏ {root} không còn; trạm đã dời tới {moved} — "
                              f"đặt {STATION.STATION_ENV} (hoặc gỡ bí danh) rồi mở terminal mới; ĐỪNG chạy install")
    if not root.is_dir():
        return WARN, "data", f"station {root} chưa tồn tại — chạy `python studio.py install`"
    try:
        targets = [STATION.resolve_slot(key, (source, station)) for key in STATION_SLOTS]
    except STATION.StationError as error:
        return FAIL, "data", str(error).strip()
    missing = [str(path) for path in targets if not path.is_dir()]
    if missing:
        return WARN, "data", f"station {root} thiếu {', '.join(missing)} — chạy `python studio.py install`"
    return PASS, "data", f"station {root}"


def check_knowledge():
    name, path = resolve_knowledge()
    if not name:
        return NOT_CHECKED, "knowledge", f"không có kho tri thức (tuỳ chọn; đặt {KNOWLEDGE_ENV} nếu có)"
    if not path.is_dir():
        return WARN, "knowledge", f"{name} trỏ tới thư mục không tồn tại"
    return PASS, "knowledge", f"{KNOWLEDGE_ENV} đã đặt"


def check_optional_libs():
    rows = []
    for module, package, purpose in OPTIONAL_LIBS:
        if importlib.util.find_spec(module) is None:
            rows.append((WARN, f"lib:{package}", f"chưa cài — tuỳ chọn, dùng để {purpose}"))
        else:
            rows.append((PASS, f"lib:{package}", "có"))
    return rows


def check_claude_plugin():
    """Đọc sổ plugin của Claude Code (chỉ đọc). Không có sổ ⇒ NOT_CHECKED, không đoán."""
    ledger = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    if not ledger.is_file():
        return NOT_CHECKED, "host:claude", "chưa thấy Claude Code trên máy này"
    try:
        data = json.loads(ledger.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return NOT_CHECKED, "host:claude", "không đọc được sổ plugin của Claude Code"
    plugins = data.get("plugins", data) if isinstance(data, dict) else {}
    installs = [entry for key, entries in plugins.items() if key.split("@")[0] == NAME
                for entry in (entries if isinstance(entries, list) else [entries])]
    if not installs:
        return NOT_CHECKED, "host:claude", "plugin chưa cài cho Claude Code — xem `python studio.py install`"
    wanted = manifest_versions()[VERSION_FILES[0]]
    have = sorted({str(entry.get("version")) for entry in installs if isinstance(entry, dict)})
    if have == [wanted]:
        return PASS, "host:claude", f"plugin {wanted}"
    return WARN, "host:claude", (f"plugin đang ở {', '.join(have)}, repo ở {wanted} — "
                                 f"chạy `claude plugin update {NAME}@{NAME}`")


def doctor_rows():
    rows = [check_python(), check_layout(), check_manifests(), check_genres(), check_samples(),
            check_data_source(), check_data(), check_knowledge()]
    rows += check_optional_libs()
    rows.append(check_claude_plugin())
    rows.append((NOT_CHECKED, "host:codex", "kiểm bằng lệnh plugin của Codex đang cài (xem GUIDE, mục Codex)"))
    return rows


def cmd_doctor(args) -> int:
    rows = doctor_rows()
    if args.json:
        print(json.dumps([{"status": s, "check": c, "detail": d} for s, c, d in rows],
                         ensure_ascii=False, indent=2))
    else:
        for status, check, detail in rows:
            print(f"{status:<12} {check:<22} {detail}")
    return EXIT_FAIL if any(status == FAIL for status, _, _ in rows) else EXIT_OK


# ── lệnh host (chỉ in, không chạy) ──────────────────────────────────────────────────────

def host_steps(host: str, action: str) -> list[str]:
    market = NAME
    ref = f"{NAME}@{market}"
    if host == "claude":
        return {
            "install": [
                "# Cài cố định (nạp từ GitHub, bản đã phát hành):",
                f"claude plugin marketplace add OPC-VN/{NAME}",
                f"claude plugin install {ref}",
                "# Hoặc chạy thẳng từ checkout này, mỗi phiên một lần:",
                f'claude --plugin-dir "{ROOT}"',
            ],
            "update": [f"claude plugin marketplace update {market}", f"claude plugin update {ref}"],
            "uninstall": [f"claude plugin uninstall {ref}"],
        }[action]
    if host == "codex":
        return [
            "# Codex đọc .codex-plugin/plugin.json (skills: ./skills/).",
            "# Lệnh plugin khác nhau theo bản Codex — xem `codex plugin --help`, rồi làm theo GUIDE.md, mục Codex.",
        ]
    if host == "antigravity":
        return ["# Antigravity: mở chính thư mục repo; agent đọc AGENTS.md → skills/<trục>/SKILL.md."]
    return ["# Claude Desktop (tab chat) không nạp skill từ repo — dùng Claude Code, Codex hoặc Antigravity."]


# Workspace tự mang `.gitignore` (`*`): repo khác, hay bản sao không có `.gitignore` gốc, vẫn không
# commit nhầm bài người thật. Cùng nội dung với `skills/05-forensics/scripts/extract.py`.
WORKSPACE_GITIGNORE = "# agent-writing-studio: bài trong workspaces/ là dữ liệu người thật — Git bỏ qua.\n*\n"


def write_workspace_gitignore(folder: Path) -> None:
    """Ghi `<folder>/.gitignore` nếu chưa có; không bao giờ ghi đè (chế độ `x`)."""
    try:
        with (folder / ".gitignore").open("x", encoding="utf-8") as handle:
            handle.write(WORKSPACE_GITIGNORE)
    except FileExistsError:
        pass
    except OSError as error:
        print(f"  cảnh báo    không ghi được {folder / '.gitignore'} ({error})", file=sys.stderr)


def station_skeleton(root: Path) -> dict[Path, str]:
    """File khung của trạm trong `_STUDIOS/`: đường → nội dung (chỉ dùng khi file chưa có).

    `station.json.version` là phiên bản **lúc dựng khung**, không cập nhật theo bản cài sau đó.
    """
    version = json.loads((ROOT / VERSION_FILES[0]).read_text(encoding="utf-8")).get("version")
    meta = json.dumps({"repoKey": NAME, "version": version}, ensure_ascii=False, indent=2) + "\n"
    return {root / "INDEX.md": STATION_INDEX, root / "station.json": meta}


def cmd_install(args) -> int:
    try:
        source, station = STATION.resolve_station(args.station)
        mode, root = _data_at(station)
        moved = STATION.moved_alias(source, station)
    except STATION.StationResolverError as error:
        sys.stderr.write(str(error))
        return EXIT_REFUSED
    except STATION.StationError as error:
        print(f"Từ chối: {error}.", file=sys.stderr)
        return EXIT_REFUSED
    if moved is not None:
        print(f"Từ chối: bí danh {STATION.ALIAS_ENV} trỏ {root} không còn, còn trạm đã dời tới {moved}. "
              f"Dựng lại {root} sẽ tách đôi dữ liệu. Đặt {STATION.STATION_ENV}={moved} (hoặc gỡ bí danh) "
              f"rồi mở terminal mới.", file=sys.stderr)
        return EXIT_REFUSED
    if mode == "station" and inside_source_tree(root):
        print(f"Từ chối: station {root} nằm trong cây source của repo. Chọn thư mục ngoài repo, "
              f"hoặc bỏ --station để dùng workspace {WORKSPACE}.", file=sys.stderr)
        return EXIT_REFUSED
    if mode != "station" and workspace_state() == "both":
        print(f"Từ chối: {BOTH_HINT}.", file=sys.stderr)
        return EXIT_REFUSED
    if mode == "legacy":
        # Không dựng `workspaces/` cạnh tên cũ: làm vậy là tự đẻ ra trạng thái hai thư mục.
        print(f"Dữ liệu: workspace cũ {root} (tên trước 0.4.0) — giữ nguyên, không tạo gì.")
        print(f"  Đổi sang tên mới `workspaces/`: {MIGRATE_HINT}.")
        targets = []
    elif mode == "workspace":
        targets = [root]
        print(f"Dữ liệu: {mode} {root}")
    else:
        try:
            targets = [STATION.resolve_slot(key, (source, station)) for key in STATION_SLOTS]
        except STATION.StationResolverError as error:
            sys.stderr.write(str(error))
            return EXIT_REFUSED
        except STATION.StationError as error:
            print(f"Từ chối: {error}.", file=sys.stderr)
            return EXIT_REFUSED
        for target in targets:
            if inside_source_tree(target):
                print(f"Từ chối: ô dữ liệu {target} nằm trong cây source của repo.", file=sys.stderr)
                return EXIT_REFUSED
        print(f"Dữ liệu: {mode} {root}")
    skeleton = station_skeleton(root) if mode == "station" and root.parent.name == STUDIOS_DIR else {}
    for target in targets:
        if target.is_dir():
            print(f"  giữ nguyên  {target}")
        elif args.dry_run:
            print(f"  sẽ tạo      {target}")
        else:
            target.mkdir(parents=True, exist_ok=True)
            if mode == "workspace":
                write_workspace_gitignore(target)
            print(f"  đã tạo      {target}")
    for target, content in skeleton.items():
        if target.exists():
            print(f"  giữ nguyên  {target}")
        elif args.dry_run:
            print(f"  sẽ tạo      {target}")
        else:
            target.write_text(content, encoding="utf-8", newline="\n")
            print(f"  đã tạo      {target}")
    print(f"\nĐăng ký với {args.host} — chạy các lệnh dưới (installer không tự sửa cấu hình host):")
    for line in host_steps(args.host, "install"):
        print(f"  {line}")
    print("\nKiểm lại: python studio.py doctor")
    return EXIT_OK


def git(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *argv], capture_output=True, text=True,
                          encoding="utf-8")


def cmd_update(args) -> int:
    if not (ROOT / ".git").exists():
        print("Không phải bản checkout git — cập nhật qua plugin của host:", file=sys.stderr)
        for line in host_steps("claude", "update"):
            print(f"  {line}", file=sys.stderr)
        return EXIT_REFUSED
    status = git("status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:
        print(f"git status lỗi: {status.stderr.strip()}", file=sys.stderr)
        return EXIT_REFUSED
    if status.stdout.strip():
        print("Từ chối cập nhật: checkout có sửa dở chưa commit. Không reset, không stash thay bạn —"
              " commit hoặc cất thay đổi rồi chạy lại.", file=sys.stderr)
        return EXIT_REFUSED
    if not args.yes:
        print("Sẽ chạy: git pull --ff-only (thêm --yes để chạy). Sau đó cập nhật plugin của host:")
        for line in host_steps("claude", "update"):
            print(f"  {line}")
        return EXIT_OK
    pulled = git("pull", "--ff-only")
    print(pulled.stdout.strip() or pulled.stderr.strip())
    if pulled.returncode != 0:
        return EXIT_FAIL
    if workspace_state() == "legacy":
        print(f"Repo còn workspace tên cũ `{LEGACY_WORKSPACE.name}/` — {MIGRATE_HINT}.")
    print("Tiếp theo — cập nhật plugin của host rồi mở phiên mới:")
    for line in host_steps("claude", "update"):
        print(f"  {line}")
    return EXIT_OK


def cmd_uninstall(args) -> int:
    print(f"Gỡ khỏi {args.host} — chạy các lệnh dưới:")
    for line in host_steps(args.host, "uninstall"):
        print(f"  {line}")
    try:
        mode, root = resolve_data()
    except STATION.StationError as error:
        mode, root = "station (biến hỏng)", error
    print(f"\nDữ liệu KHÔNG bị đụng: {mode} {root}"
          + (f"; kho tri thức {resolve_knowledge()[1]}" if resolve_knowledge()[0] else "")
          + ". Muốn xoá dữ liệu thì tự xoá, sau khi đã sao lưu.")
    return EXIT_OK


def count_files(folder: Path) -> int:
    return sum(1 for path in folder.rglob("*") if path.is_file())


def rename_or_report(source: Path, target: Path) -> bool:
    try:
        source.rename(target)
        return True
    except OSError as error:
        print(f"Không đổi tên được ({error}) — không có gì thay đổi. Đóng file đang mở trong thư mục "
              "rồi chạy lại.", file=sys.stderr)
        return False


def cmd_migrate(args) -> int:
    """Dời tên cũ (`workspace/`, `.work/`) → `workspaces/` (hoặc ngược lại với --undo) bằng một lần đổi tên thư mục."""
    journal = WORKSPACE / JOURNAL_NAME
    if any(env_path(name) for name in (STATION_ENV, ALIAS_ENV, STATION.ROOT_ENV, WORKSPACES_ENV)):
        print("Ghi chú: biến trạm đang đặt — migrate chỉ đổi tên thư mục trong repo, không đụng station.")
    if args.undo:
        return undo_migrate(args, journal)
    state = workspace_state()
    if state == "both":
        print(f"Từ chối: {BOTH_HINT}.", file=sys.stderr)
        return EXIT_REFUSED
    if state != "legacy":
        print(f"Không có {LEGACY_WORKSPACE} — không có gì để dời.")
        return EXIT_OK
    files = count_files(LEGACY_WORKSPACE)
    cases = sum(1 for p in LEGACY_WORKSPACE.iterdir() if p.is_dir())
    print(f"Sẽ đổi tên {LEGACY_WORKSPACE} → {WORKSPACE}: {files} file, {cases} thư mục ca. "
          "Một lần đổi tên thư mục — không chép, không xoá.")
    if not args.yes:
        print("Đây là bản xem trước — thêm --yes để chạy thật. Hoàn tác sau đó: "
              "`python studio.py migrate --undo --yes`.")
        return EXIT_OK
    if not rename_or_report(LEGACY_WORKSPACE, WORKSPACE):
        return EXIT_FAIL
    version_file = ROOT / VERSION_FILES[0]
    record = {"schema": 1, "action": "rename", "from": LEGACY_WORKSPACE.name, "to": WORKSPACE.name,
              "files": files, "cases": cases,
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "studio_version": manifest_versions()[VERSION_FILES[0]] if version_file.is_file() else None}
    try:
        journal.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as error:
        WORKSPACE.rename(LEGACY_WORKSPACE)
        print(f"Không ghi được nhật ký ({error}) — đã đổi tên ngược lại, không có gì thay đổi.",
              file=sys.stderr)
        return EXIT_FAIL
    moved = count_files(WORKSPACE) - 1  # trừ chính file nhật ký
    if moved != files:
        print(f"Cảnh báo: sau khi dời đếm được {moved} file, trước khi dời là {files}.", file=sys.stderr)
        return EXIT_FAIL
    print(f"Đã dời {files} file sang {WORKSPACE}. Nhật ký: {journal}.\n"
          "Hoàn tác: `python studio.py migrate --undo --yes`.")
    return EXIT_OK


def undo_migrate(args, journal: Path) -> int:
    if not journal.is_file():
        print(f"Không có nhật ký {journal} — không có lần migrate nào để hoàn tác.", file=sys.stderr)
        return EXIT_REFUSED
    try:
        record = json.loads(journal.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Nhật ký hỏng, không hoàn tác: {error}", file=sys.stderr)
        return EXIT_REFUSED
    names = {p.name: p for p in LEGACY_WORKSPACES}
    if not isinstance(record, dict) or record.get("from") not in names or record.get("to") != WORKSPACE.name:
        print("Nhật ký không phải của lần dời tên cũ → workspaces/ — không hoàn tác.", file=sys.stderr)
        return EXIT_REFUSED
    legacy = names[record["from"]]
    if legacy.exists():
        print(f"Từ chối hoàn tác: {legacy} đã tồn tại.", file=sys.stderr)
        return EXIT_REFUSED
    print(f"Hoàn tác: đổi tên {WORKSPACE} → {legacy} ({count_files(WORKSPACE) - 1} file; "
          f"lần dời lúc {record.get('at', '?')}). Ca tạo sau lần dời cũng đi theo.")
    if not args.yes:
        print("Đây là bản xem trước — thêm --yes để chạy thật.")
        return EXIT_OK
    if not rename_or_report(WORKSPACE, legacy):
        return EXIT_FAIL
    (legacy / JOURNAL_NAME).unlink()
    print(f"Đã trả lại {legacy}. Bản này vẫn đọc được nó; doctor báo WARN cho tới khi migrate lại.")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="studio.py", description="agent-writing-studio lifecycle")
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="kiểm, không sửa gì")
    doctor.add_argument("--json", action="store_true", help="in dạng JSON cho máy đọc")
    install = sub.add_parser("install", help="dựng thư mục dữ liệu + in lệnh đăng ký host")
    install.add_argument("--station", help=f"station ngoài repo (mặc định: ${STATION_ENV}, ${ALIAS_ENV}, "
                                           "bộ phân giải trạm chung, rồi workspaces/)")
    install.add_argument("--host", choices=HOSTS, default="claude")
    install.add_argument("--dry-run", action="store_true", help="chỉ in, không tạo gì")
    update = sub.add_parser("update", help="git pull --ff-only khi checkout sạch")
    update.add_argument("--yes", action="store_true", help="chạy thật thay vì chỉ in")
    uninstall = sub.add_parser("uninstall", help="in lệnh gỡ plugin; không xoá dữ liệu")
    uninstall.add_argument("--host", choices=HOSTS, default="claude")
    migrate = sub.add_parser("migrate", help="dời workspace cũ (workspace/, .work/) → workspaces/ (mặc định chỉ xem trước)")
    migrate.add_argument("--yes", action="store_true", help="chạy thật thay vì chỉ in kế hoạch")
    migrate.add_argument("--undo", action="store_true", help="hoàn tác theo nhật ký của lần dời trước")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_:
        return EXIT_REFUSED if exit_.code else EXIT_OK
    return {"doctor": cmd_doctor, "install": cmd_install, "update": cmd_update,
            "uninstall": cmd_uninstall, "migrate": cmd_migrate}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
