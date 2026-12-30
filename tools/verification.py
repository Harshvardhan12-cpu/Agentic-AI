"""Independent post-execution verification tools for AutoPilot AI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools._paths import REPORTS_DIR, WORKSPACE_DIR, load_approved_directories


def _is_within_permitted_roots(path: Path) -> bool:
    """Ensure verification checks stay within approved workspace, user-selected dirs, or reports/."""
    resolved = path.resolve()
    if resolved.is_relative_to(REPORTS_DIR.resolve()):
        return True
    return any(
        resolved == root or resolved.is_relative_to(root)
        for root in load_approved_directories()
    )


def _format_verification_result(checks: list[dict[str, Any]], context: str) -> dict[str, Any]:
    """Build a standardized verification response from individual check results."""
    if not checks:
        return {
            "verified": False,
            "status": "failed",
            "explanation": f"No items provided to verify for {context}.",
            "checks": [],
        }

    failed = [c for c in checks if not c["passed"]]
    if failed:
        reasons = "; ".join(c["detail"] for c in failed)
        return {
            "verified": False,
            "status": "failed",
            "explanation": f"{context} verification failed ({len(failed)}/{len(checks)}): {reasons}",
            "checks": checks,
        }

    return {
        "verified": True,
        "status": "passed",
        "explanation": f"{context} verified successfully ({len(checks)}/{len(checks)} checks passed).",
        "checks": checks,
    }


def verify_folders_created(folder_paths: list[str | Path]) -> dict[str, Any]:
    """Verify that each expected folder exists and is a directory inside permitted roots."""
    checks: list[dict[str, Any]] = []
    for raw_path in folder_paths:
        path = Path(raw_path)
        if not _is_within_permitted_roots(path):
            checks.append(
                {
                    "target": str(path),
                    "passed": False,
                    "detail": f"Folder outside permitted directories: {path}",
                }
            )
            continue

        exists_dir = path.exists() and path.is_dir()
        checks.append(
            {
                "target": str(path),
                "passed": exists_dir,
                "detail": "Folder exists" if exists_dir else f"Missing folder: {path}",
            }
        )

    return _format_verification_result(checks, "Folders")


def verify_files_moved(move_records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Verify that files exist at their destination paths and were removed from source paths.

    Each record should contain 'source' and 'destination'.
    """
    checks: list[dict[str, Any]] = []
    for record in move_records:
        src = Path(record.get("source", ""))
        dest = Path(record.get("destination", ""))

        if not _is_within_permitted_roots(dest):
            checks.append(
                {
                    "target": str(dest),
                    "passed": False,
                    "detail": f"Destination outside permitted workspace: {dest}",
                }
            )
            continue

        dest_ok = dest.exists() and dest.is_file()
        src_gone = not src.exists() if str(src) else True
        passed = dest_ok and src_gone

        if passed:
            detail = f"Moved to {dest.name}"
        elif not dest_ok:
            detail = f"Destination file missing: {dest}"
        else:
            detail = f"Source file still exists at original location: {src}"

        checks.append({"target": str(dest), "passed": passed, "detail": detail})

    return _format_verification_result(checks, "File moves")


def verify_reports_generated(report_paths: list[str | Path]) -> dict[str, Any]:
    """Verify that each generated report exists inside reports/ and is non-empty."""
    checks: list[dict[str, Any]] = []
    for raw_path in report_paths:
        path = Path(raw_path)
        if not path.resolve().is_relative_to(REPORTS_DIR.resolve()):
            checks.append(
                {
                    "target": str(path),
                    "passed": False,
                    "detail": f"Report outside reports/ directory: {path}",
                }
            )
            continue

        exists = path.exists() and path.is_file()
        non_empty = exists and path.stat().st_size > 0
        passed = exists and non_empty

        if passed:
            detail = f"Report exists ({path.stat().st_size} bytes)"
        elif not exists:
            detail = f"Report missing: {path}"
        else:
            detail = f"Report is empty: {path}"

        checks.append({"target": str(path), "passed": passed, "detail": detail})

    return _format_verification_result(checks, "Generated reports")


def verify_project_files(
    project_path: str | Path,
    expected_files: list[str | Path],
) -> dict[str, Any]:
    """Verify that a scaffolded project directory and all its expected files exist."""
    project_dir = Path(project_path)
    if not _is_within_permitted_roots(project_dir):
        return _format_verification_result(
            [
                {
                    "target": str(project_dir),
                    "passed": False,
                    "detail": f"Project outside permitted workspace: {project_dir}",
                }
            ],
            "Project files",
        )

    if not project_dir.exists() or not project_dir.is_dir():
        return _format_verification_result(
            [
                {
                    "target": str(project_dir),
                    "passed": False,
                    "detail": f"Project directory missing: {project_dir}",
                }
            ],
            "Project files",
        )

    checks: list[dict[str, Any]] = []
    for raw_file in expected_files:
        file_path = Path(raw_file)
        if not file_path.is_absolute():
            file_path = project_dir / file_path

        exists = file_path.exists() and file_path.is_file()
        checks.append(
            {
                "target": str(file_path),
                "passed": exists,
                "detail": "File exists" if exists else f"Missing project file: {file_path.name}",
            }
        )

    return _format_verification_result(checks, "Project files")
