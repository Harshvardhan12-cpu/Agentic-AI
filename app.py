"""FastAPI backend entry point for AutoPilot AI."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.workflow import run_agent_workflow
from tools._paths import (
    PathSecurityError,
    REPORTS_DIR,
    WORKSPACE_DIR,
    ensure_base_directories,
    get_unique_path,
    register_approved_directory,
    resolve_reports_path,
    resolve_workspace_path,
)
from tools.file_tools import organize_folder, scan_workspace_folder
from tools.pdf_tools import parse_report_metadata, summarize_pdf
from tools.project_tools import create_project, list_workspace_locations
from tools.verification import (
    verify_files_moved,
    verify_folders_created,
    verify_project_files,
    verify_reports_generated,
)

load_dotenv()
ensure_base_directories()

HISTORY_FILE: Path = REPORTS_DIR / "task_history.json"

app = FastAPI(title="AutoPilot AI Backend", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentExecuteRequest(BaseModel):
    instruction: str = Field(..., min_length=1)
    selected_directory: str = ""
    approved: bool = False


class AuthorizeFolderRequest(BaseModel):
    folder_path: str = Field(..., min_length=1)


class OrganizeRequest(BaseModel):
    folder: str = ""
    confirm: bool = True


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=1)
    project_type: str = "python"
    location: str = "workspace"


def _load_history() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _record_task(
    instruction: str,
    status: str,
    summary: str,
    plan: list[Any] | None = None,
    tools_called: list[str] | None = None,
    completed_operations: list[str] | None = None,
    errors: list[str] | None = None,
    duration_ms: int = 0,
) -> None:
    history = _load_history()
    history.insert(
        0,
        {
            "id": str(uuid.uuid4()),
            "instruction": instruction,
            "status": status,
            "summary": summary,
            "plan": plan or [],
            "tools_called": tools_called or [],
            "completed_operations": completed_operations or [],
            "errors": errors or [],
            "duration_ms": duration_ms,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        },
    )
    HISTORY_FILE.write_text(json.dumps(history[:200], indent=2), encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "AutoPilot AI"}


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    history = _load_history()
    total = len(history)
    successful = sum(
        1 for item in history if str(item.get("status", "")).lower() in {"completed", "success"}
    )
    failed = sum(
        1 for item in history if str(item.get("status", "")).lower() == "failed"
    )
    return {
        "total_tasks": total,
        "successful_tasks": successful,
        "failed_tasks": failed,
        "recent_activities": history[:8],
    }


@app.post("/api/agent/authorize-folder")
def authorize_folder(payload: AuthorizeFolderRequest) -> dict[str, Any]:
    try:
        approved_path = register_approved_directory(payload.folder_path)
        return {"status": "success", "path": str(approved_path)}
    except PathSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/agent/execute")
def execute_agent(payload: AgentExecuteRequest) -> dict[str, Any]:
    instruction = payload.instruction.strip()
    if not instruction:
        raise HTTPException(status_code=400, detail="Instruction cannot be empty.")

    started = time.perf_counter()
    try:
        result = run_agent_workflow(
            instruction=instruction,
            selected_directory=payload.selected_directory,
            approved=payload.approved,
        )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - started) * 1000)
        _record_task(
            instruction=instruction,
            status="failed",
            summary=str(exc)[:240],
            errors=[str(exc)],
            duration_ms=duration_ms,
        )
        raise HTTPException(status_code=500, detail=f"Agent workflow error: {exc}")
    duration_ms = round((time.perf_counter() - started) * 1000)

    status = result.get("status", "failed")
    agent_response = result.get("agent_response", "")
    final_result = result.get("final_result") or result.get("error") or "No output."
    plan = result.get("plan", [])
    tasks = result.get("tasks", [])
    tool_results = result.get("tool_results", [])
    tools_required = result.get("tools_required", [])
    completed_ops = result.get("completed_operations", [])
    failed_ops = result.get("failed_operations", [])
    if result.get("error"):
        failed_ops = [result["error"], *failed_ops]

    # Record completed or failed runs (skip intermediate approval pauses until finished)
    if status not in {"approval_required", "folder_access_required"}:
        _record_task(
            instruction=instruction,
            status=status,
            summary=(agent_response or final_result)[:240],
            plan=[s.get("description", str(s)) if isinstance(s, dict) else str(s) for s in plan],
            tools_called=tools_required,
            completed_operations=completed_ops,
            errors=failed_ops,
            duration_ms=duration_ms,
        )

    if status == "failed" and result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])

    completed = sum(1 for t in tasks if t.get("status") == "completed")
    progress = round((completed / len(tasks)) * 100) if tasks else 0

    return {
        "status": status,
        "intent": result.get("intent", {}),
        "selected_directory": result.get("selected_directory", ""),
        "requested_directory": result.get("requested_directory", ""),
        "plan": plan,
        "tools_required": tools_required,
        "tasks": tasks,
        "tool_results": tool_results,
        "completed_operations": completed_ops,
        "failed_operations": failed_ops,
        "progress": progress,
        "approval_required": bool(result.get("approval_required", False)),
        "approval_preview": result.get("approval_preview", {}),
        "verifications": result.get("verifications", []),
        "report_path": result.get("report_path", ""),
        "report_type": result.get("report_type", ""),
        "report_tags": result.get("report_tags", []),
        "retry_count": result.get("retry_count", 0),
        "duration_ms": duration_ms,
        "agent_response": agent_response,
        "final_result": final_result,
    }


@app.get("/api/files/list")
def list_files(folder: str = Query(default="")) -> dict[str, Any]:
    result = scan_workspace_folder(folder)
    if result.get("status") != "success":
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to scan folder."))
    return result


@app.post("/api/files/organize")
def organize_files(payload: OrganizeRequest) -> dict[str, Any]:
    result = organize_folder(folder=payload.folder, confirm=payload.confirm)
    status = result.get("status")
    if status == "error":
        raise HTTPException(status_code=400, detail=result.get("error", "Organization failed."))

    if payload.confirm and status in {"success", "partial_success"}:
        ver_folders = verify_folders_created(result.get("created_folders", []))
        ver_moves = verify_files_moved(result.get("moved_files", []))
        summary = result.get("message", "Organized workspace files.")
        _record_task(
            f"Organize folder: {payload.folder or 'workspace'}",
            "completed" if status == "success" else "failed",
            summary,
        )
        result["verification"] = {
            "folders": ver_folders,
            "moves": ver_moves,
        }

    return result


@app.post("/api/documents/summarize")
async def summarize_documents(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="No PDF files uploaded.")

    uploads_dir = resolve_workspace_path("uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)

    summaries: list[dict[str, Any]] = []
    for upload in files:
        safe_name = Path(upload.filename or "document.pdf").name
        if not safe_name.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Only PDF files are supported: {safe_name}")

        dest = get_unique_path(uploads_dir / safe_name)
        content = await upload.read()
        dest.write_bytes(content)

        res = summarize_pdf(dest, report_format="md")
        if res.get("status") == "success":
            ver = verify_reports_generated([res["report_path"]])
            summaries.append(
                {
                    "filename": safe_name,
                    "summary": res["summary"],
                    "report_path": res["report_path"],
                    "report_type": res.get("report_type", "pdf-summary"),
                    "tags": res.get("tags", []),
                    "verified": ver["verified"],
                }
            )
            _record_task(
                f"Summarize PDF: {safe_name}",
                "completed" if ver["verified"] else "failed",
                f"Saved report to {res['report_path']}",
            )
        elif res.get("status") == "no_extractable_text":
            summaries.append(
                {
                    "filename": safe_name,
                    "summary": res.get("message", "No extractable text found (scanned PDF)."),
                    "verified": False,
                }
            )
            _record_task(
                f"Summarize PDF: {safe_name}",
                "failed",
                res.get("message", "No extractable text found."),
            )
        else:
            err_msg = res.get("error", "Summarization failed.")
            _record_task(f"Summarize PDF: {safe_name}", "failed", err_msg)
            raise HTTPException(status_code=500, detail=err_msg)

    return {"summaries": summaries}


def _open_native_folder_dialog() -> str:
    """Open a local OS folder selection dialog via tkinter."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        selected = filedialog.askdirectory(
            initialdir=str(WORKSPACE_DIR),
            title="Select Project Location",
        )
        return selected or ""
    finally:
        root.destroy()


@app.get("/api/projects/locations")
def get_project_locations() -> dict[str, Any]:
    return {
        "default_workspace": str(WORKSPACE_DIR),
        "locations": list_workspace_locations(),
    }


@app.post("/api/projects/browse")
def browse_project_location() -> dict[str, Any]:
    try:
        selected = _open_native_folder_dialog()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Folder picker could not be opened on this system: {exc}",
        )

    if not selected:
        return {"status": "cancelled", "path": ""}

    try:
        approved_path = register_approved_directory(selected)
    except PathSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "status": "success",
        "path": str(approved_path),
        "locations": list_workspace_locations(),
    }


@app.post("/api/projects/create")
def create_new_project(payload: ProjectCreateRequest) -> dict[str, Any]:
    res = create_project(payload.name, payload.project_type, payload.location)
    if res.get("status") != "success":
        _record_task(
            f"Create {payload.project_type} project: {payload.name}",
            "failed",
            res.get("error", "Project creation failed."),
        )
        raise HTTPException(status_code=400, detail=res.get("error", "Project creation failed."))

    ver = verify_project_files(res["project_path"], res.get("created_files", []))
    _record_task(
        f"Create {payload.project_type} project: {payload.name}",
        "completed" if ver["verified"] else "failed",
        res.get("message", "Project created."),
    )
    return {
        "name": res["project_name"],
        "path": res["project_path"],
        "created_files": res["created_files"],
        "verification": ver,
    }


@app.get("/api/history")
def get_history() -> dict[str, Any]:
    return {"tasks": _load_history()}


@app.get("/api/reports")
def list_reports() -> dict[str, Any]:
    """List generated Markdown/TXT reports in REPORTS_DIR with parsed metadata tags."""
    ensure_base_directories()
    items: list[dict[str, Any]] = []
    for entry in sorted(
        REPORTS_DIR.iterdir(),
        key=lambda p: p.stat().st_mtime if p.exists() else 0,
        reverse=True,
    ):
        if not entry.is_file() or entry.suffix.lower() not in {".md", ".txt"}:
            continue
        try:
            text = entry.read_text(encoding="utf-8", errors="replace")
            meta = parse_report_metadata(text, fallback_title=entry.stem)
            stat = entry.stat()
            items.append(
                {
                    "filename": entry.name,
                    "path": str(entry),
                    "format": entry.suffix.lstrip(".").lower(),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    ),
                    "title": meta["title"],
                    "report_type": meta["report_type"],
                    "status": meta["status"],
                    "generated_at": meta["generated_at"],
                    "tags": meta["tags"],
                }
            )
        except OSError:
            continue

    return {"reports": items}


@app.get("/api/reports/{filename}")
def get_report_content(filename: str) -> dict[str, Any]:
    """Read a specific generated report inside REPORTS_DIR safely."""
    safe_name = Path(filename).name
    if safe_name != filename or Path(safe_name).suffix.lower() not in {".md", ".txt"}:
        raise HTTPException(status_code=400, detail="Invalid report filename.")

    try:
        target = resolve_reports_path(safe_name)
    except PathSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"Report not found: {safe_name}")

    content = target.read_text(encoding="utf-8", errors="replace")
    meta = parse_report_metadata(content, fallback_title=target.stem)
    return {
        "filename": target.name,
        "path": str(target),
        "format": target.suffix.lstrip(".").lower(),
        "content": content,
        **meta,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
