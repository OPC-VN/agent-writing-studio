"""Phân giải gốc dữ liệu (station) của xưởng viết — một chỗ cho `studio.py`, `profile_build.py`, `extract.py`.

Thứ tự (0.5.0), dừng ở bậc đầu tiên có giá trị:

1. `--station <đường>` trên dòng lệnh;
2. `WS_AGENT_WRITING_STUDIO` — tên biến chuẩn của cây trạm dùng chung (`WS_<TÊN REPO>`);
3. `WRITING_STUDIO_DATA` — **bí danh** cũ, vẫn chạy, `doctor` nhắc đổi tên;
4. có biến gốc hệ thống hoặc `OPCOS_WORKSPACES` → hỏi bộ phân giải trạm của hệ điều phối;
5. không có gì → `("repo", None)`: người gọi dùng thư mục trong repo như trước (`workspace/`,
   `shared/writers/`).

Biến rỗng hay toàn khoảng trắng coi như không đặt. Biến là đường **tương đối** thì báo lỗi, không đoán:
đường tương đối đổi nghĩa theo thư mục đang đứng, và đoán sai là ghi bài người thật vào chỗ lạ.
Biến được đọc **lúc gọi**, không lúc nạp module. Chỉ dùng thư viện chuẩn.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

STUDIO_KEY = "agent-writing-studio"
STATION_ENV = "WS_AGENT_WRITING_STUDIO"
ALIAS_ENV = "WRITING_STUDIO_DATA"
ROOT_ENV = "OPCOS_ROOT"
WORKSPACES_ENV = "OPCOS_WORKSPACES"
STUDIOS_DIR = "_STUDIOS"
REPO = "repo"
CLI = "--station"


class StationError(ValueError):
    """Không phân giải được trạm. Người gọi báo lỗi và dừng trước khi ghi."""


class StationResolverError(StationError):
    """Thông điệp nguyên văn từ stderr của bộ phân giải trạm."""


def _env_dir(name: str) -> Path | None:
    value = (os.environ.get(name) or "").strip()
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise StationError(f"{name}={value!r} là đường tương đối — đặt đường tuyệt đối "
                           f"(vd. thư mục trạm đầy đủ), hoặc bỏ biến để dùng workspace trong repo")
    return path


def _shared_station() -> tuple[str, Path] | None:
    source = ROOT_ENV
    root = _env_dir(source)
    if root is None:
        source = WORKSPACES_ENV
        tree = _env_dir(source)
        if tree is None:
            return None
        root = tree.parent

    resolver = root / "system/operations/lib/ws_resolve.py"
    if not resolver.is_file():
        raise StationError(f"WS_BAD_CONFIG: không tìm thấy bộ phân giải trạm {resolver}")
    manifest = Path(__file__).resolve().parents[2] / "workspace.station.json"
    env = os.environ.copy()
    # Hỏi đích mặc định kể cả khi đang kiểm một bí danh cũ đã được chọn ở bậc trước.
    for name in (STATION_ENV, ALIAS_ENV):
        env.pop(name, None)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(
            [sys.executable, str(resolver), "station", STUDIO_KEY, "--manifest", str(manifest)],
            capture_output=True, encoding="utf-8", env=env,
        )
    except OSError as error:
        raise StationError(f"WS_BAD_CONFIG: không chạy được bộ phân giải trạm {resolver}: {error}") from error
    if result.returncode != 0:
        raise StationResolverError(result.stderr)
    lines = result.stdout.splitlines()
    if len(lines) != 1 or not Path(lines[0]).is_absolute():
        raise StationError(f"WS_BAD_CONFIG: bộ phân giải trạm {resolver} không trả một đường tuyệt đối")
    return source, Path(lines[0])


def resolve_station(station_arg: str | None = None) -> tuple[str, Path | None]:
    """(nguồn, gốc trạm). Nguồn là `--station`, tên biến đã dùng, hoặc `repo` (gốc `None`)."""
    if station_arg and station_arg.strip():
        return CLI, Path(station_arg.strip()).expanduser()
    for name in (STATION_ENV, ALIAS_ENV):
        path = _env_dir(name)
        if path is not None:
            return name, path
    return _shared_station() or (REPO, None)


def moved_alias(source: str, root: Path | None) -> Path | None:
    """Trạm đã dời mà tiến trình còn bí danh cũ: bí danh trỏ chỗ không còn, trạm trong cây chung có thật.

    Trả gốc trạm chung để báo người dùng; `None` khi không phải ca đó. Ca này mà chạy `install` sẽ dựng
    lại thư mục cũ rỗng — tách đôi trạm — nên `install` từ chối và doctor không khuyên `install`.
    """
    if source != ALIAS_ENV or root is None or root.exists():
        return None
    resolved = _shared_station()
    return resolved[1] if resolved is not None and resolved[1].is_dir() else None


def _same_place(a: Path, b: Path) -> bool:
    """Cùng một thư mục thật — đi qua junction/symlink, không phân biệt hoa thường trên Windows."""
    def norm(p: Path) -> str:
        return os.path.normcase(os.path.realpath(str(p)))
    return norm(a) == norm(b)


def _has_cases(workspace: Path) -> bool:
    """`workspace/` trong repo còn ca (bất cứ thứ gì ngoài `.gitignore` nó tự mang)."""
    try:
        return any(child.name != ".gitignore" for child in workspace.iterdir())
    except OSError:
        return False


def station_warnings(source: str, root: Path | None, repo_workspace: Path) -> list[str]:
    """Cảnh báo cho `doctor`. Không ném lỗi; biến hỏng đã được `resolve_station` báo."""
    warnings = []
    if source == ALIAS_ENV:
        warnings.append(f"đang dùng biến cũ {ALIAS_ENV} — đổi sang {STATION_ENV} (cùng giá trị); "
                        f"biến cũ vẫn chạy tới khi bạn gỡ")
    try:
        new, alias = _env_dir(STATION_ENV), _env_dir(ALIAS_ENV)
    except StationError:
        new = alias = None
    if new is not None and alias is not None and not _same_place(new, alias):
        warnings.append(f"{STATION_ENV} và {ALIAS_ENV} lệch nhau (hai thư mục khác nhau) — đang dùng "
                        f"{STATION_ENV}; sửa hoặc gỡ {ALIAS_ENV} để ca không bị tách đôi")
    if source != REPO and repo_workspace.is_dir() and _has_cases(repo_workspace):
        warnings.append(f"workspace trong repo ({repo_workspace.name}/) vẫn còn ca nhưng trạm đang ở nơi "
                        f"khác — ca cũ không tự dời; chép sang trạm hoặc giữ nguyên nếu cố ý")
    return warnings
