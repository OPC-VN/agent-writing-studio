"""Giữ cách chọn nguồn dữ liệu của xưởng viết, lấy đường trạm và ô từ bộ phân giải Contract v2.

Thứ tự, dừng ở bậc đầu tiên có giá trị:

1. `--station <đường>` trên dòng lệnh;
2. `WS_AGENT_WRITING_STUDIO` — tên biến chuẩn của cây trạm dùng chung (`WS_<TÊN REPO>`);
3. `WRITING_STUDIO_DATA` — **bí danh** cũ, vẫn chạy, `doctor` nhắc đổi tên;
4. có biến gốc hệ thống hoặc `OPCOS_WORKSPACES` → hỏi bộ phân giải trạm của hệ điều phối;
5. không có gì → `("repo", None)`: người gọi dùng thư mục trong repo như trước (`workspaces/`,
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

STATION_ENV = "WS_AGENT_WRITING_STUDIO"
ALIAS_ENV = "WRITING_STUDIO_DATA"
ROOT_ENV = "OPCOS_ROOT"
WORKSPACES_ENV = "OPCOS_WORKSPACES"
STUDIOS_DIR = "_STUDIOS"
REPO = "repo"
CLI = "--station"
RESOLVER = Path(__file__).resolve().parents[2] / "scripts" / "station_resolve.py"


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


def _resolve(*args: str, station: Path | None = None, shared: bool = False,
             allow_missing: bool = False) -> Path:
    env = os.environ.copy()
    command = [sys.executable, "-B", str(RESOLVER), *args]
    if station is not None:
        command.extend((CLI, str(station)))
    if shared:
        for name in (STATION_ENV, ALIAS_ENV):
            env.pop(name, None)
        # Giữ cách mở rộng dấu ngã của các biến trạm trong Studio.
        for name in (ROOT_ENV, WORKSPACES_ENV):
            value = (env.get(name) or "").strip()
            if value.startswith("~"):
                env[name] = str(Path(value).expanduser())
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", env=env, timeout=70,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        raise StationError(f"WS_BAD_CONFIG: không nhận được đường từ {RESOLVER}: {error}") from error
    # Bộ phân giải đã kiểm đường trước khi báo thiếu thư mục. Giữ đường ấy cho
    # xem trước, kiểm đích giao và người gọi tự tạo thư mục sau khi kiểm.
    missing = "WS_SLOT_MISSING: chưa có thư mục "
    errors = result.stderr.splitlines()
    if allow_missing and result.returncode == 3 and errors and errors[-1].startswith(missing):
        lines = [errors[-1].removeprefix(missing)]
    elif result.returncode == 0:
        lines = result.stdout.splitlines()
    else:
        raise StationResolverError(result.stderr)
    if len(lines) != 1 or "\x00" in lines[0] or not Path(lines[0]).is_absolute():
        raise StationError(f"WS_BAD_CONFIG: bộ phân giải trạm {RESOLVER} không trả một đường tuyệt đối")
    return Path(lines[0])


def _shared_source() -> str | None:
    return next((name for name in (ROOT_ENV, WORKSPACES_ENV) if _env_dir(name) is not None), None)


def resolve_station(station_arg: str | None = None) -> tuple[str, Path | None]:
    """(nguồn, gốc trạm). Nguồn là `--station`, tên biến đã dùng, hoặc `repo` (gốc `None`)."""
    if station_arg and station_arg.strip():
        return CLI, _resolve("root", station=Path(station_arg.strip()).expanduser().absolute())
    for name in (STATION_ENV, ALIAS_ENV):
        path = _env_dir(name)
        if path is not None:
            return name, _resolve("root", station=path)
    shared = _shared_source()
    if shared is not None:
        return shared, _resolve("root", shared=True)
    return REPO, None


def resolve_slot(key: str, selection: tuple[str, Path | None] | None = None) -> Path | None:
    """Trả đường ô đã kiểm, hoặc `None` để người gọi dùng layout standalone của xưởng."""
    source, root = selection if selection is not None else resolve_station()
    if root is None:
        return None
    shared = source in (ROOT_ENV, WORKSPACES_ENV)
    return _resolve("slot", key, station=None if shared else root, shared=shared, allow_missing=True)


def moved_alias(source: str, root: Path | None) -> Path | None:
    """Trạm đã dời mà tiến trình còn bí danh cũ: bí danh trỏ chỗ không còn, trạm trong cây chung có thật.

    Trả gốc trạm chung để báo người dùng; `None` khi không phải ca đó. Ca này mà chạy `install` sẽ dựng
    lại thư mục cũ rỗng — tách đôi trạm — nên `install` từ chối và doctor không khuyên `install`.
    """
    if source != ALIAS_ENV or root is None or root.exists():
        return None
    if _shared_source() is None:
        return None
    replacement = _resolve("root", shared=True)
    return replacement if replacement.is_dir() else None


def _same_place(a: Path, b: Path) -> bool:
    """Cùng một thư mục thật — đi qua junction/symlink, không phân biệt hoa thường trên Windows."""
    def norm(p: Path) -> str:
        return os.path.normcase(os.path.realpath(str(p)))
    return norm(a) == norm(b)


def _has_cases(workspace: Path) -> bool:
    """`workspaces/` trong repo còn ca (bất cứ thứ gì ngoài `.gitignore` nó tự mang)."""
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
