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

import importlib.util
import os
from contextvars import ContextVar
from functools import cache
from pathlib import Path
from types import ModuleType

STATION_ENV = "WS_AGENT_WRITING_STUDIO"
ALIAS_ENV = "WRITING_STUDIO_DATA"
ROOT_ENV = "OPCOS_ROOT"
WORKSPACES_ENV = "OPCOS_WORKSPACES"
STUDIOS_DIR = "_STUDIOS"
REPO = "repo"
CLI = "--station"
RESOLVER = Path(__file__).resolve().parents[2] / "scripts" / "station_resolve.py"
_RESOLVER_ENV: ContextVar[dict[str, str] | None] = ContextVar("station_resolver_env", default=None)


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


class _ResolverOS:
    """Chỉ bộ phân giải thấy các biến đã mở rộng dấu ngã của lời gọi hiện tại."""

    @property
    def environ(self):
        env = _RESOLVER_ENV.get()
        return os.environ if env is None else env

    def __getattr__(self, name):
        return getattr(os, name)


@cache
def _load_resolver(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location("_writing_station_resolver", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"không nạp được {path}")
    resolver = importlib.util.module_from_spec(spec)
    # Nạp mà không ghi bộ nhớ đệm bytecode vào repo khi chỉ xem trước.
    exec(compile(path.read_bytes(), str(path), "exec"), vars(resolver))
    resolver.os = _ResolverOS()
    return resolver


def _resolve(command: str, key: str | None = None, *, station: Path | None = None,
             shared: bool = False, allow_missing: bool = False) -> Path:
    env = None
    if shared:
        for name in (ROOT_ENV, WORKSPACES_ENV):
            value = (os.environ.get(name) or "").strip()
            if value.startswith("~"):
                if env is None:
                    env = os.environ.copy()
                env[name] = str(Path(value).expanduser())
    try:
        resolver = _load_resolver(RESOLVER)
    except (ImportError, OSError, SyntaxError) as error:
        raise StationError(f"WS_BAD_CONFIG: không nhận được đường từ {RESOLVER}: {error}") from error

    token = _RESOLVER_ENV.set(env)
    try:
        if command == "root":
            return resolver.resolve_root(station=station, ignore_station_env=shared)
        if command == "init":
            return resolver.init_station(station=station, ignore_station_env=shared)
        return resolver.resolve_slot(key, station=station, ignore_station_env=shared)
    except resolver.StationError as error:
        diagnostic = getattr(error, "stderr", f"{error}\n")
        lines = diagnostic.splitlines()
        missing = "WS_SLOT_MISSING: chưa có thư mục "
        if not (allow_missing and error.code == 3 and lines and lines[-1].startswith(missing)):
            raise StationResolverError(diagnostic) from error
        # Bộ phân giải đã kiểm đường. Người gọi tự tạo thư mục sau khi kiểm đích.
        path = lines[-1].removeprefix(missing)
        if "\x00" in path or not Path(path).is_absolute():
            raise StationError(f"WS_BAD_CONFIG: bộ phân giải trạm {RESOLVER} không trả một đường tuyệt đối") from error
        return Path(path)
    finally:
        _RESOLVER_ENV.reset(token)


def _shared_source() -> str | None:
    return next((name for name in (ROOT_ENV, WORKSPACES_ENV) if _env_dir(name) is not None), None)


def _select_station(station_arg: str | None = None) -> tuple[str, Path | None]:
    if station_arg and station_arg.strip():
        return CLI, Path(station_arg.strip()).expanduser().absolute()
    for name in (STATION_ENV, ALIAS_ENV):
        path = _env_dir(name)
        if path is not None:
            return name, path
    shared = _shared_source()
    return shared or REPO, None


def resolve_station(station_arg: str | None = None) -> tuple[str, Path | None]:
    """(nguồn, gốc trạm). Nguồn là `--station`, tên biến đã dùng, hoặc `repo` (gốc `None`)."""
    source, root = _select_station(station_arg)
    if source == REPO:
        return source, None
    return source, _resolve("root", station=root, shared=source in (ROOT_ENV, WORKSPACES_ENV))


def resolve_slot(key: str, selection: tuple[str, Path | None] | None = None) -> Path | None:
    """Trả đường ô đã kiểm, hoặc `None` để người gọi dùng layout standalone của xưởng."""
    source, root = _select_station() if selection is None else selection
    shared = source in (ROOT_ENV, WORKSPACES_ENV)
    if root is None and (selection is not None or not shared):
        return None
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
