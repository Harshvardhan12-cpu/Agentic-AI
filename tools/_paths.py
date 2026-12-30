"""Cross-platform path-safety, dynamic workspace, and approved-directory helpers."""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path

# Project root is the parent of the tools/ directory
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent


def get_default_base_dir() -> Path:
    """Return the cross-platform default AutoPilotAI directory inside user Documents."""
    return Path.home() / "Documents" / "AutoPilotAI"


def get_default_workspace_dir() -> Path:
    """Return the default workspace directory (overridable via AUTOPILOT_WORKSPACE_DIR)."""
    env_ws = os.getenv("AUTOPILOT_WORKSPACE_DIR", "").strip()
    if env_ws:
        return Path(env_ws).expanduser().resolve()
    return (get_default_base_dir() / "workspace").resolve()


def get_default_reports_dir() -> Path:
    """Return the default reports directory (overridable via AUTOPILOT_REPORTS_DIR)."""
    env_rep = os.getenv("AUTOPILOT_REPORTS_DIR", "").strip()
    if env_rep:
        return Path(env_rep).expanduser().resolve()
    return (get_default_base_dir() / "reports").resolve()


WORKSPACE_DIR: Path = get_default_workspace_dir()
REPORTS_DIR: Path = get_default_reports_dir()


class PathSecurityError(ValueError):
    """Raised when a requested path escapes a permitted root or targets a system folder."""


def _approved_dirs_file() -> Path:
    return REPORTS_DIR / "approved_dirs.json"


def _blocked_system_roots() -> list[Path]:
    """Return OS system directories that must never be modified."""
    system = platform.system().lower()
    if system == "windows":
        win_dir = Path(os.environ.get("SystemRoot", "C:\\Windows")).resolve()
        prog_files = Path(os.environ.get("ProgramFiles", "C:\\Program Files")).resolve()
        prog_files_x86 = Path(
            os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
        ).resolve()
        prog_data = Path(os.environ.get("ProgramData", "C:\\ProgramData")).resolve()
        return [win_dir, prog_files, prog_files_x86, prog_data]

    return [
        Path("/bin"),
        Path("/sbin"),
        Path("/usr"),
        Path("/etc"),
        Path("/lib"),
        Path("/System"),
        Path("/Library"),
    ]


def is_system_directory(target: Path) -> bool:
    """Return True if target is a drive root or OS system directory."""
    resolved = target.resolve()
    # Block filesystem / drive roots like C:\ or /
    if resolved == resolved.parent:
        return True

    for sys_root in _blocked_system_roots():
        try:
            if resolved == sys_root or resolved.is_relative_to(sys_root):
                return True
        except OSError:
            continue
    return False


def ensure_base_directories() -> None:
    """Ensure permitted default workspace and reports directories exist."""
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def load_approved_directories() -> list[Path]:
    """Load user-approved directories (always includes WORKSPACE_DIR)."""
    ensure_base_directories()
    approved: list[Path] = [WORKSPACE_DIR.resolve()]
    reg_file = _approved_dirs_file()
    if reg_file.exists():
        try:
            raw_list = json.loads(reg_file.read_text(encoding="utf-8"))
            if isinstance(raw_list, list):
                for item in raw_list:
                    p = Path(str(item)).expanduser().resolve()
                    if p.exists() and p.is_dir() and not is_system_directory(p) and p not in approved:
                        approved.append(p)
        except (OSError, json.JSONDecodeError):
            pass
    return approved


def register_approved_directory(directory: str | Path) -> Path:
    """Validate and persist a user-selected directory from the local folder picker."""
    ensure_base_directories()
    resolved = Path(directory).expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise PathSecurityError(f"Selected folder does not exist: '{resolved}'.")
    if is_system_directory(resolved):
        raise PathSecurityError(
            f"Access denied: '{resolved}' is a protected system directory."
        )

    existing = load_approved_directories()
    if resolved not in existing:
        existing.append(resolved)
        custom_only = [str(p) for p in existing if p != WORKSPACE_DIR.resolve()]
        _approved_dirs_file().write_text(json.dumps(custom_only, indent=2), encoding="utf-8")

    return resolved


def resolve_safe_path(relative_or_abs_path: str | Path, base_dir: Path) -> Path:
    """
    Resolve a user-provided path and ensure it stays strictly inside base_dir.

    Prevents path traversal (e.g., '../', absolute paths outside base_dir,
    or symlink escapes).
    """
    base_resolved = base_dir.resolve()
    raw = str(relative_or_abs_path).strip()

    if not raw or raw in {".", "./", ".\\"}:
        return base_resolved

    base_name = base_resolved.name
    normalized_raw = raw.replace("\\", "/")
    if normalized_raw == base_name:
        return base_resolved
    if normalized_raw.startswith(f"{base_name}/"):
        raw = normalized_raw[len(base_name) + 1 :]

    candidate = Path(raw)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        resolved = (base_resolved / candidate).resolve()

    if not resolved.is_relative_to(base_resolved):
        raise PathSecurityError(
            f"Access denied: '{relative_or_abs_path}' resolves outside permitted directory '{base_resolved}'."
        )

    return resolved


def resolve_approved_location(location: str | Path = "") -> Path:
    """
    Resolve a project location against WORKSPACE_DIR or any user-approved directory.

    Rejects arbitrary unapproved filesystem paths and system directories.
    """
    ensure_base_directories()
    raw = str(location).strip()
    if not raw or raw.lower() in {"workspace", "default", "."}:
        return WORKSPACE_DIR.resolve()

    candidate = Path(raw).expanduser()
    if candidate.is_absolute():
        resolved = candidate.resolve()
        if is_system_directory(resolved):
            raise PathSecurityError(
                f"Access denied: '{resolved}' is a protected system directory."
            )
        for approved in load_approved_directories():
            if resolved == approved or resolved.is_relative_to(approved):
                return resolved
        raise PathSecurityError(
            f"Access denied: '{resolved}' has not been selected via the folder picker or workspace."
        )

    return resolve_safe_path(raw, WORKSPACE_DIR)


def resolve_workspace_path(path: str | Path = "") -> Path:
    """Resolve a path strictly inside WORKSPACE_DIR."""
    ensure_base_directories()
    return resolve_safe_path(path, WORKSPACE_DIR)


def resolve_reports_path(path: str | Path = "") -> Path:
    """Resolve a path strictly inside REPORTS_DIR."""
    ensure_base_directories()
    return resolve_safe_path(path, REPORTS_DIR)


def get_unique_path(target_path: Path) -> Path:
    """
    Return a non-colliding path if target_path already exists.

    Example: report.md -> report (1).md -> report (2).md
    """
    if not target_path.exists():
        return target_path

    stem = target_path.stem
    suffix = target_path.suffix
    parent = target_path.parent
    counter = 1

    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
