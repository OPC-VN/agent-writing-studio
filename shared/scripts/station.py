"""Phân giải gốc dữ liệu (station) của xưởng viết — một chỗ cho `studio.py`, `profile_build.py`, `extract.py`.

Thứ tự (0.5.0), dừng ở bậc đầu tiên có giá trị:

1. `--station <đường>` trên dòng lệnh;
2. `WS_AGENT_WRITING_STUDIO` — tên biến chuẩn của cây trạm dùng chung (`WS_<TÊN REPO>`);
3. `WRITING_STUDIO_DATA` — **bí danh** cũ, vẫn chạy, `doctor` nhắc đổi tên;
4. `OPCOS_WORKSPACES` có đặt → `<OPCOS_WORKSPACES>/_STUDIOS/agent-writing-studio` (luật hậu tố `-studio`
   của cây trạm chung; repo không gọi công cụ ngoài để tra đường);
5. không có gì → `("repo", None)`: người gọi dùng thư mục trong repo như trước (`workspace/`,
   `shared/writers/`).

Biến rỗng hay toàn khoảng trắng coi như không đặt. Biến là đường **tương đối** thì báo lỗi, không đoán:
đường tương đối đổi nghĩa theo thư mục đang đứng, và đoán sai là ghi bài người thật vào chỗ lạ.
Biến được đọc **lúc gọi**, không lúc nạp module. Chỉ dùng thư viện chuẩn.
"""

from __future__ import annotations

import os
from pathlib import Path

STUDIO_KEY = "agent-writing-studio"
STATION_ENV = "WS_AGENT_WRITING_STUDIO"
ALIAS_ENV = "WRITING_STUDIO_DATA"
WORKSPACES_ENV = "OPCOS_WORKSPACES"
STUDIOS_DIR = "_STUDIOS"
REPO = "repo"
CLI = "--station"


class StationError(ValueError):
    """Biến trạm đặt sai (đường tương đối). Người gọi in lỗi và thoát, không đoán."""


def _env_dir(name: str) -> Path | None:
    value = (os.environ.get(name) or "").strip()
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise StationError(f"{name}={value!r} là đường tương đối — đặt đường tuyệt đối "
                           f"(vd. thư mục trạm đầy đủ), hoặc bỏ biến để dùng workspace trong repo")
    return path


def resolve_station(station_arg: str | None = None) -> tuple[str, Path | None]:
    """(nguồn, gốc trạm). Nguồn là `--station`, tên biến đã dùng, hoặc `repo` (gốc `None`)."""
    if station_arg and station_arg.strip():
        return CLI, Path(station_arg.strip()).expanduser()
    for name in (STATION_ENV, ALIAS_ENV):
        path = _env_dir(name)
        if path is not None:
            return name, path
    tree = _env_dir(WORKSPACES_ENV)
    if tree is not None:
        return WORKSPACES_ENV, tree / STUDIOS_DIR / STUDIO_KEY
    return REPO, None


def moved_alias(source: str, root: Path | None) -> Path | None:
    """Trạm đã dời mà tiến trình còn bí danh cũ: bí danh trỏ chỗ không còn, trạm trong cây chung có thật.

    Trả gốc trạm chung để báo người dùng; `None` khi không phải ca đó. Ca này mà chạy `install` sẽ dựng
    lại thư mục cũ rỗng — tách đôi trạm — nên `install` từ chối và doctor không khuyên `install`.
    """
    if source != ALIAS_ENV or root is None or root.exists():
        return None
    tree = _env_dir(WORKSPACES_ENV)
    shared = tree / STUDIOS_DIR / STUDIO_KEY if tree is not None else None
    return shared if shared is not None and shared.is_dir() else None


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
