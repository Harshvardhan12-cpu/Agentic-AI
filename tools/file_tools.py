"""Safe filesystem scanning, categorization, duplicate detection, and organization tools."""

from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools._paths import (
    PathSecurityError,
    get_unique_path,
    resolve_approved_location,
)
from tools.pdf_tools import generate_report

CATEGORY_EXTENSIONS: dict[str, set[str]] = {
    "PDFs": {".pdf"},
    "Images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".ico", ".tiff"},
    "Documents": {
        ".txt",
        ".md",
        ".doc",
        ".docx",
        ".rtf",
        ".odt",
        ".csv",
        ".xlsx",
        ".xls",
        ".ppt",
        ".pptx",
    },
    "Code": {
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".html",
        ".css",
        ".json",
        ".yaml",
        ".yml",
        ".sql",
        ".sh",
        ".java",
        ".cpp",
        ".c",
        ".h",
        ".go",
        ".rs",
    },
}

ALL_CATEGORIES: tuple[str, ...] = ("PDFs", "Images", "Documents", "Code", "Others")


def classify_extension(extension: str) -> str:
    """Map a file extension (e.g. '.pdf') to a target category folder name."""
    ext = extension.lower().strip()
    for category, extensions in CATEGORY_EXTENSIONS.items():
        if ext in extensions:
            return category
    return "Others"


def scan_directory(folder: str = "", recursive: bool = False) -> dict[str, Any]:
    """
    Scan files inside a permitted workspace or user-approved directory.

    Skips subdirectories (unless recursive=True) and '.gitkeep' markers.
    """
    try:
        target_dir = resolve_approved_location(folder)
        if not target_dir.exists():
            return {
                "status": "error",
                "error": f"Folder does not exist: '{folder or '.'}'.",
                "folder": str(target_dir),
                "files": [],
            }
        if not target_dir.is_dir():
            return {
                "status": "error",
                "error": f"Path is not a directory: '{folder}'.",
                "folder": str(target_dir),
                "files": [],
            }

        iterator = target_dir.rglob("*") if recursive else target_dir.iterdir()
        detected_folders: list[dict[str, str]] = []
        detected_files: list[dict[str, Any]] = []
        for entry in sorted(iterator, key=lambda p: p.name.lower()):
            if entry.is_dir():
                detected_folders.append(
                    {
                        "name": entry.name,
                        "path": str(entry),
                    }
                )
            elif entry.is_file() and entry.name != ".gitkeep":
                category = classify_extension(entry.suffix)
                detected_files.append(
                    {
                        "name": entry.name,
                        "path": str(entry),
                        "extension": entry.suffix.lower(),
                        "category": category,
                        "type": category,
                        "size": entry.stat().st_size,
                    }
                )

        return {
            "status": "success",
            "folder": str(target_dir),
            "total_folders": len(detected_folders),
            "folder_names": [f["name"] for f in detected_folders],
            "folders": detected_folders,
            "total_files": len(detected_files),
            "file_names": [f["name"] for f in detected_files],
            "files": detected_files,
            "message": (
                f"Scanned '{target_dir}': found {len(detected_folders)} folder(s) "
                f"and {len(detected_files)} file(s)."
            ),
        }
    except PathSecurityError as exc:
        return {"status": "error", "error": str(exc), "files": []}
    except OSError as exc:
        return {"status": "error", "error": f"Filesystem error: {exc}", "files": []}


# Preserve existing public name for backward compatibility
scan_workspace_folder = scan_directory


def categorize_files(folder: str = "") -> dict[str, Any]:
    """Group detected files in an approved directory by category."""
    scan_res = scan_directory(folder)
    if scan_res["status"] != "success":
        return scan_res

    grouped: dict[str, list[dict[str, Any]]] = {cat: [] for cat in ALL_CATEGORIES}
    for f in scan_res["files"]:
        grouped.setdefault(f["category"], []).append(f)

    counts = {cat: len(items) for cat, items in grouped.items() if items}
    return {
        "status": "success",
        "folder": scan_res["folder"],
        "total_files": scan_res["total_files"],
        "counts": counts,
        "categories": grouped,
    }


def _sha256_file(path: Path) -> str:
    """Compute SHA-256 hash of a file in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicate_files(folder: str = "", recursive: bool = False) -> dict[str, Any]:
    """
    Identify duplicate files by SHA-256 content hash inside an approved directory.

    Never deletes duplicate files automatically; reports them for user review.
    """
    scan_res = scan_directory(folder, recursive=recursive)
    if scan_res["status"] != "success":
        return scan_res

    by_size: dict[int, list[Path]] = {}
    for file_info in scan_res["files"]:
        p = Path(file_info["path"])
        by_size.setdefault(file_info["size"], []).append(p)

    duplicates: list[dict[str, Any]] = []
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_hash: dict[str, list[str]] = {}
        for path in candidates:
            try:
                file_hash = _sha256_file(path)
                by_hash.setdefault(file_hash, []).append(str(path))
            except OSError:
                continue

        for file_hash, paths in by_hash.items():
            if len(paths) > 1:
                duplicates.append(
                    {
                        "hash": file_hash[:12],
                        "size_bytes": size,
                        "count": len(paths),
                        "files": paths,
                    }
                )

    return {
        "status": "success",
        "folder": scan_res["folder"],
        "total_files_scanned": scan_res["total_files"],
        "duplicate_groups": duplicates,
        "duplicate_group_count": len(duplicates),
        "message": (
            f"Found {len(duplicates)} duplicate file group(s) in '{scan_res['folder']}'. "
            "No files were deleted."
        ),
    }


def create_directory(folder: str, name: str) -> dict[str, Any]:
    """Safely create a subdirectory inside an approved directory."""
    cleaned = name.strip()
    if not cleaned or any(sep in cleaned for sep in ("/", "\\", ":", "..")):
        return {"status": "error", "error": f"Invalid directory name: '{name}'."}
    try:
        parent_dir = resolve_approved_location(folder)
        target = (parent_dir / cleaned).resolve()
        if not target.is_relative_to(parent_dir):
            raise PathSecurityError("Directory resolves outside approved parent.")
        existed = target.exists()
        target.mkdir(parents=True, exist_ok=True)
        return {
            "status": "success",
            "path": str(target),
            "already_existed": existed,
            "message": f"Directory ready at '{target}'.",
        }
    except (PathSecurityError, OSError) as exc:
        return {"status": "error", "error": str(exc)}


def move_file(source: str, destination_folder: str, confirm: bool = False) -> dict[str, Any]:
    """Move a single file into an approved destination folder (requires confirm=True)."""
    try:
        src = resolve_approved_location(source)
        dest_dir = resolve_approved_location(destination_folder)
        if not src.exists() or not src.is_file():
            return {"status": "error", "error": f"Source file not found: '{source}'."}
        if not confirm:
            return {
                "status": "confirmation_required",
                "requires_confirmation": True,
                "source": str(src),
                "destination": str(dest_dir / src.name),
                "message": f"Confirmation required to move '{src.name}' to '{dest_dir}'.",
            }
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = get_unique_path(dest_dir / src.name)
        shutil.move(str(src), str(dest))
        return {
            "status": "success",
            "source": str(src),
            "destination": str(dest),
            "renamed": dest.name != src.name,
        }
    except (PathSecurityError, OSError) as exc:
        return {"status": "error", "error": str(exc)}


def rename_file(source: str, new_name: str, confirm: bool = False) -> dict[str, Any]:
    """Safely rename a file within its approved directory (requires confirm=True)."""
    cleaned = new_name.strip()
    if not cleaned or any(sep in cleaned for sep in ("/", "\\", ":", "..")):
        return {"status": "error", "error": f"Invalid filename: '{new_name}'."}
    try:
        src = resolve_approved_location(source)
        if not src.exists() or not src.is_file():
            return {"status": "error", "error": f"File not found: '{source}'."}
        dest = src.parent / cleaned
        if dest.exists():
            return {"status": "error", "error": f"Target filename already exists: '{dest.name}'."}
        if not confirm:
            return {
                "status": "confirmation_required",
                "requires_confirmation": True,
                "source": str(src),
                "destination": str(dest),
                "message": f"Confirmation required to rename '{src.name}' to '{cleaned}'.",
            }
        src.rename(dest)
        return {"status": "success", "source": str(src), "destination": str(dest)}
    except (PathSecurityError, OSError) as exc:
        return {"status": "error", "error": str(exc)}


def generate_file_report(folder: str = "", include_duplicates: bool = True) -> dict[str, Any]:
    """Generate a Markdown report in reports/ summarizing categories and duplicates."""
    cat_res = categorize_files(folder)
    if cat_res["status"] != "success":
        return cat_res

    dup_res = find_duplicate_files(folder) if include_duplicates else {"duplicate_groups": []}
    groups = dup_res.get("duplicate_groups", [])

    lines = [
        "## Category Breakdown",
        "",
    ]
    if cat_res["counts"]:
        for cat, count in cat_res["counts"].items():
            lines.append(f"- **{cat}:** {count} file(s)")
    else:
        lines.append("- No files found.")

    if include_duplicates:
        lines.extend(["", f"## Duplicate File Groups ({len(groups)})", ""])
        if groups:
            for idx, grp in enumerate(groups, start=1):
                lines.append(f"### Group {idx} (hash `{grp['hash']}`, {grp['size_bytes']} bytes)")
                for p in grp["files"]:
                    lines.append(f"- `{p}`")
        else:
            lines.append("No duplicate files detected.")

    tags = ["file-report", "workspace-scan"]
    if groups:
        tags.append("duplicates")

    report_res = generate_report(
        title="Workspace File & Duplicate Report",
        content="\n".join(lines),
        filename_stem="file_organization_report",
        report_format="md",
        tags=tags,
        report_type="file-report",
        status="completed",
        metadata={
            "Directory": f"`{cat_res['folder']}`",
            "Total Files": cat_res["total_files"],
            "Duplicate Groups": len(groups),
        },
    )
    if report_res.get("status") != "success":
        return report_res

    return {
        "status": "success",
        "report_path": report_res["report_path"],
        "report_type": report_res.get("report_type", "file-report"),
        "tags": report_res.get("tags", tags),
        "folder": cat_res["folder"],
        "total_files": cat_res["total_files"],
        "duplicate_groups": groups,
    }


def organize_folder(folder: str = "", confirm: bool = False) -> dict[str, Any]:
    """
    Organize files inside a permitted workspace or approved folder into categorized subfolders.

    Requires confirm=True before moving any existing files.
    """
    scan_result = scan_directory(folder)
    if scan_result["status"] != "success":
        return scan_result

    target_dir = Path(scan_result["folder"])
    files = scan_result["files"]

    if not files:
        return {
            "status": "success",
            "requires_confirmation": False,
            "folder": str(target_dir),
            "total_files": 0,
            "created_folders": [],
            "moved_files": [],
            "planned_moves": [],
            "message": "No files found to organize.",
        }

    planned_moves: list[dict[str, str]] = []
    categories_needed: set[str] = set()

    for file_info in files:
        src = Path(file_info["path"])
        category = file_info["category"]
        categories_needed.add(category)
        dest_dir = target_dir / category
        planned_moves.append(
            {
                "source": str(src),
                "destination": str(dest_dir / src.name),
                "category": category,
                "filename": src.name,
            }
        )

    if not confirm:
        return {
            "status": "confirmation_required",
            "requires_confirmation": True,
            "folder": str(target_dir),
            "total_files": len(files),
            "categories_to_create": sorted(categories_needed),
            "planned_moves": planned_moves,
            "moved_files": [],
            "created_folders": [],
            "message": (
                f"Confirmation required before moving {len(files)} file(s) in '{target_dir.name}'. "
                "Re-run with confirm=True to execute."
            ),
        }

    created_folders: list[str] = []
    moved_files: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for category in sorted(categories_needed):
        cat_dir = target_dir / category
        try:
            existed = cat_dir.exists()
            cat_dir.mkdir(parents=True, exist_ok=True)
            if not existed:
                created_folders.append(str(cat_dir))
        except OSError as exc:
            errors.append({"folder": str(cat_dir), "error": str(exc)})

    for item in planned_moves:
        src = Path(item["source"])
        dest_dir = target_dir / item["category"]
        if not dest_dir.exists():
            errors.append({"source": str(src), "error": f"Destination folder missing: {dest_dir}"})
            continue

        dest = get_unique_path(dest_dir / src.name)
        try:
            shutil.move(str(src), str(dest))
            moved_files.append(
                {
                    "source": str(src),
                    "destination": str(dest),
                    "category": item["category"],
                    "renamed": dest.name != src.name,
                }
            )
        except OSError as exc:
            errors.append({"source": str(src), "error": str(exc)})

    overall_status = "success" if not errors else ("partial_success" if moved_files else "error")

    return {
        "status": overall_status,
        "requires_confirmation": False,
        "folder": str(target_dir),
        "total_files": len(files),
        "created_folders": created_folders,
        "moved_files": moved_files,
        "errors": errors,
        "message": (
            f"Organized {len(moved_files)} of {len(files)} file(s) into "
            f"{len(categories_needed)} category folder(s)."
        ),
    }
