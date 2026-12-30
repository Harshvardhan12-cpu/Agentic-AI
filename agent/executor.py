"""Subtask executor dispatching planned steps to reusable AutoPilot AI tools."""

from __future__ import annotations

from typing import Any

from tools.file_tools import (
    categorize_files,
    create_directory,
    find_duplicate_files,
    generate_file_report,
    move_file,
    organize_folder,
    rename_file,
    scan_directory,
)
from tools.pdf_tools import (
    extract_pdf_text,
    find_and_summarize_pdfs,
    generate_report,
    summarize_document,
)
from tools.project_tools import create_project

APPROVAL_GATED_TOOLS = {"organize_folder", "move_file", "rename_file"}

TOOL_REGISTRY = {
    "scan_directory": lambda p, _: scan_directory(
        folder=p.get("folder", ""),
        recursive=bool(p.get("recursive", False)),
    ),
    "scan_folder": lambda p, _: scan_directory(
        folder=p.get("folder", ""),
        recursive=bool(p.get("recursive", False)),
    ),
    "categorize_files": lambda p, _: categorize_files(
        folder=p.get("folder", ""),
    ),
    "find_duplicate_files": lambda p, _: find_duplicate_files(
        folder=p.get("folder", ""),
        recursive=bool(p.get("recursive", False)),
    ),
    "organize_folder": lambda p, approved: organize_folder(
        folder=p.get("folder", ""),
        confirm=approved,
    ),
    "create_directory": lambda p, _: create_directory(
        folder=p.get("folder", ""),
        name=p.get("name", ""),
    ),
    "move_file": lambda p, approved: move_file(
        source=p.get("source", ""),
        destination_folder=p.get("destination_folder", ""),
        confirm=approved,
    ),
    "rename_file": lambda p, approved: rename_file(
        source=p.get("source", ""),
        new_name=p.get("new_name", ""),
        confirm=approved,
    ),
    "generate_file_report": lambda p, _: generate_file_report(
        folder=p.get("folder", ""),
        include_duplicates=bool(p.get("include_duplicates", True)),
    ),
    "create_project": lambda p, _: create_project(
        project_name=p.get("project_name", ""),
        project_type=p.get("project_type", "python"),
        location=p.get("location", "workspace"),
    ),
    "extract_pdf_text": lambda p, _: extract_pdf_text(
        pdf_path=p.get("pdf_path", ""),
    ),
    "summarize_document": lambda p, _: summarize_document(
        pdf_path=p.get("pdf_path", ""),
        report_format=p.get("report_format", "md"),
    ),
    "summarize_pdf": lambda p, _: summarize_document(
        pdf_path=p.get("pdf_path", ""),
        report_format=p.get("report_format", "md"),
    ),
    "find_and_summarize_pdfs": lambda p, _: find_and_summarize_pdfs(
        folder=p.get("folder", ""),
        report_format=p.get("report_format", "md"),
    ),
    "generate_report": lambda p, _: generate_report(
        title=p.get("title", "AutoPilot AI Report"),
        content=p.get("content", ""),
        filename_stem=p.get("filename_stem", "agent_report"),
        report_format=p.get("report_format", "md"),
    ),
}


def execute_subtask(
    step: dict[str, Any],
    selected_directory: str = "",
    approved: bool = False,
) -> dict[str, Any]:
    """Execute a single planned subtask and return a structured execution record."""
    tool_name = str(step.get("tool", "")).strip()
    params = dict(step.get("params") or {})
    description = step.get("description", tool_name)

    # Inject selected_directory if the planner omitted folder/location
    if selected_directory:
        if tool_name in {
            "scan_directory",
            "scan_folder",
            "categorize_files",
            "find_duplicate_files",
            "organize_folder",
            "generate_file_report",
            "find_and_summarize_pdfs",
        } and not params.get("folder"):
            params["folder"] = selected_directory
        elif tool_name == "create_project" and not params.get("location"):
            params["location"] = selected_directory

    handler = TOOL_REGISTRY.get(tool_name)
    if handler is None:
        return {
            "id": step.get("id"),
            "name": description,
            "tool": tool_name,
            "status": "failed",
            "output": {"status": "error", "error": f"Unknown tool: '{tool_name}'"},
        }

    try:
        output = handler(params, approved)
        raw_status = str(output.get("status", "error")).lower()
        if raw_status in {"success", "no_extractable_text"}:
            task_status = "completed"
        elif raw_status == "confirmation_required":
            task_status = "pending_approval"
        else:
            task_status = "failed"

        return {
            "id": step.get("id"),
            "name": description,
            "tool": tool_name,
            "status": task_status,
            "output": output,
        }
    except Exception as exc:
        return {
            "id": step.get("id"),
            "name": description,
            "tool": tool_name,
            "status": "failed",
            "output": {"status": "error", "error": str(exc)},
        }
