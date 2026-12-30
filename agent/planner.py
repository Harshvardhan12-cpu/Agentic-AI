"""Intent understanding and task planning using LangChain Pydantic structured output."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Literal, Optional

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field, ValidationError

from tools.pdf_tools import extract_llm_text

load_dotenv()

logger = logging.getLogger(__name__)
DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


class IntentSchema(BaseModel):
    """Structured representation of user intent extracted from natural language."""

    intent: Literal[
        "create_project",
        "organize_files",
        "find_duplicates",
        "summarize_pdfs",
        "scan_files",
        "general_task",
    ] = Field(description="Primary high-level intent category.")
    goal: str = Field(description="Concise 1-sentence summary of the user's goal.")
    target_folder_hint: Literal[
        "desktop", "downloads", "documents", "workspace", "custom", "none"
    ] = Field(default="none", description="Target OS or workspace folder hint.")
    target_directory: Optional[str] = Field(
        default=None, description="Explicit directory path if mentioned, else null."
    )
    project_name: str = Field(
        default="", description="Project folder name if creating a project, else empty string."
    )
    project_type: str = Field(
        default="",
        description="Project type (e.g. react, react_auth, python, flask, fastapi) if applicable.",
    )
    required_tools: list[str] = Field(
        default_factory=list, description="Ordered list of tool names needed."
    )
    requires_approval: bool = Field(
        default=False,
        description="True if files will be moved, organized, renamed, or modified.",
    )


class PlanStepParams(BaseModel):
    """Concrete tool parameters for a planned step (Gemini schema compatible)."""

    folder: Optional[str] = None
    recursive: Optional[bool] = None
    include_duplicates: Optional[bool] = None
    project_name: Optional[str] = None
    project_type: Optional[str] = None
    location: Optional[str] = None
    pdf_path: Optional[str] = None
    report_format: Optional[str] = None
    source: Optional[str] = None
    destination_folder: Optional[str] = None
    new_name: Optional[str] = None
    name: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None
    filename_stem: Optional[str] = None


class PlanStepSchema(BaseModel):
    """Single step in the agent execution plan."""

    id: int = Field(description="1-based step index.")
    description: str = Field(description="Concise human-readable subtask description.")
    tool: Literal[
        "scan_directory",
        "categorize_files",
        "find_duplicate_files",
        "organize_folder",
        "create_directory",
        "move_file",
        "rename_file",
        "generate_file_report",
        "create_project",
        "extract_pdf_text",
        "summarize_document",
        "find_and_summarize_pdfs",
        "generate_report",
    ] = Field(description="Tool name to execute.")
    params: PlanStepParams = Field(default_factory=PlanStepParams)


class ExecutionPlanSchema(BaseModel):
    """Ordered multi-step execution plan."""

    steps: list[PlanStepSchema] = Field(description="Ordered list of subtasks.")


INTENT_SYSTEM_PROMPT = """You are the Intent Understanding module of AutoPilot AI.
Analyze the user's natural-language instruction and extract structured intent.

Available tools you may list in required_tools:
- scan_directory, categorize_files, find_duplicate_files, organize_folder,
  create_directory, move_file, rename_file, generate_file_report,
  create_project, extract_pdf_text, summarize_document, find_and_summarize_pdfs, generate_report.

Guidelines:
- If the user asks to create a project (e.g. "Create a React project named first_project"),
  set intent="create_project", extract project_name and project_type, and include "create_project".
- If the user mentions Desktop, Downloads, or Documents, set target_folder_hint accordingly.
- Set requires_approval=true whenever files will be moved, organized, renamed, or modified.
"""

PLANNER_SYSTEM_PROMPT = """You are the Task Planning & Tool Selection module of AutoPilot AI.
Decompose the user's instruction into an ordered list of concrete subtasks using ONLY the available tools.

Tool parameter guidelines:
- scan_directory: folder, recursive
- categorize_files: folder
- find_duplicate_files: folder, recursive
- organize_folder: folder
- create_directory: folder, name
- move_file: source, destination_folder
- rename_file: source, new_name
- generate_file_report: folder, include_duplicates
- create_project: project_name, project_type (python|flask|fastapi|react|react_auth|langchain|data_science), location
- extract_pdf_text: pdf_path
- summarize_document: pdf_path, report_format ("md")
- find_and_summarize_pdfs: folder, report_format ("md")
- generate_report: title, content, filename_stem, report_format ("md")

Rules:
- Use the provided Selected Directory for "folder" or "location" when applicable.
- For instructions like "Organize my Desktop... Also identify duplicates", include find_duplicate_files BEFORE organize_folder and generate_file_report AFTER.
- Never invent shell commands.
"""


def _get_llm(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    api_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY (or GOOGLE_API_KEY) is not configured. Add it to your .env file."
        )
    return ChatGoogleGenerativeAI(
        model=DEFAULT_GEMINI_MODEL,
        google_api_key=api_key,
        temperature=temperature,
    )


def resolve_hint_to_path(hint: str) -> Path | None:
    """Resolve standard OS folder hints cross-platform using Path.home()."""
    normalized = hint.strip().lower()
    home = Path.home()
    mapping = {
        "desktop": home / "Desktop",
        "downloads": home / "Downloads",
        "documents": home / "Documents",
    }
    return mapping.get(normalized)


def understand_intent(instruction: str, selected_directory: str = "") -> dict[str, Any]:
    """
    Use Gemini + LangChain Pydantic structured output to understand user intent.

    Logs the raw response if structured parsing fails instead of failing silently.
    """
    llm = _get_llm(temperature=0.0)
    structured_llm = llm.with_structured_output(IntentSchema, include_raw=True)
    prompt = (
        f"{INTENT_SYSTEM_PROMPT}\n\n"
        f"Selected Directory: {selected_directory or 'None provided'}\n"
        f"User Instruction: {instruction}"
    )

    try:
        result = structured_llm.invoke(prompt)
    except Exception as exc:
        logger.exception("LLM invocation failed during intent understanding: %s", exc)
        raise RuntimeError(f"Intent understanding LLM call failed: {exc}") from exc

    raw_msg = result.get("raw") if isinstance(result, dict) else None
    parsed = result.get("parsed") if isinstance(result, dict) else result
    parsing_error = result.get("parsing_error") if isinstance(result, dict) else None

    if parsing_error is not None or parsed is None:
        raw_content = getattr(raw_msg, "content", raw_msg)
        logger.error(
            "Intent structured output failed. Error=%s | Raw response=%r",
            parsing_error,
            raw_content,
        )
        raise RuntimeError(
            f"Model returned invalid structured intent ({parsing_error}). "
            "Check backend logs for raw response."
        )

    if isinstance(parsed, BaseModel):
        return parsed.model_dump()
    try:
        return IntentSchema.model_validate(parsed).model_dump()
    except ValidationError as exc:
        logger.error("Intent schema validation failed: %s | parsed=%r", exc, parsed)
        raise RuntimeError(f"Intent validation failed: {exc}") from exc


def create_execution_plan(
    instruction: str,
    selected_directory: str = "",
    intent: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Use Gemini + LangChain Pydantic structured output to build the execution plan.
    """
    llm = _get_llm(temperature=0.1)
    structured_llm = llm.with_structured_output(ExecutionPlanSchema, include_raw=True)
    prompt = (
        f"{PLANNER_SYSTEM_PROMPT}\n\n"
        f"Selected Directory: {selected_directory or 'workspace'}\n"
        f"Parsed Intent: {json.dumps(intent or {})}\n"
        f"User Instruction: {instruction}"
    )

    try:
        result = structured_llm.invoke(prompt)
    except Exception as exc:
        logger.exception("LLM invocation failed during task planning: %s", exc)
        raise RuntimeError(f"Task planning LLM call failed: {exc}") from exc

    raw_msg = result.get("raw") if isinstance(result, dict) else None
    parsed = result.get("parsed") if isinstance(result, dict) else result
    parsing_error = result.get("parsing_error") if isinstance(result, dict) else None

    if parsing_error is not None or parsed is None:
        raw_content = getattr(raw_msg, "content", raw_msg)
        logger.error(
            "Plan structured output failed. Error=%s | Raw response=%r",
            parsing_error,
            raw_content,
        )
        raise RuntimeError(
            f"Model returned invalid execution plan ({parsing_error}). "
            "Check backend logs for raw response."
        )

    plan_obj = (
        parsed
        if isinstance(parsed, ExecutionPlanSchema)
        else ExecutionPlanSchema.model_validate(parsed)
    )

    normalized: list[dict[str, Any]] = []
    for idx, step in enumerate(plan_obj.steps, start=1):
        clean_params = {
            k: v for k, v in step.params.model_dump().items() if v is not None
        }
        normalized.append(
            {
                "id": step.id or idx,
                "description": step.description,
                "tool": step.tool,
                "params": clean_params,
            }
        )
    return normalized


RESPONSE_SYSTEM_PROMPT = """You are the Assistant Response Generator for AutoPilot AI.
Generate a clear, helpful natural-language response to the user's instruction based STRICTLY on the actual tool execution results provided below.

Rules:
- Use ONLY facts, folder names, file names, counts, paths, and statuses present in the tool results.
- NEVER invent, guess, or fabricate any folder name, file name, count, or result.
- If the user asked to list/name folders or files, list the exact names clearly (e.g., numbered list) and state the exact total count.
- If a folder is empty or 0 matching items were found, state that clearly.
- If a tool failed, explain the actual error message clearly.
"""


def _deterministic_fallback_response(instruction: str, tasks: list[dict[str, Any]]) -> str:
    """Format actual tool results deterministically if the LLM response call fails."""
    lines = [f"Results for: {instruction}", ""]
    for task in tasks:
        output = task.get("output") or {}
        if output.get("message"):
            lines.append(output["message"])
        if output.get("folder_names"):
            lines.append(f"Folders ({output.get('total_folders', len(output['folder_names']))}):")
            for idx, name in enumerate(output["folder_names"], start=1):
                lines.append(f"{idx}. {name}")
        if output.get("file_names"):
            lines.append(f"Files ({output.get('total_files', len(output['file_names']))}):")
            for idx, name in enumerate(output["file_names"][:50], start=1):
                lines.append(f"{idx}. {name}")
        if output.get("error"):
            lines.append(f"Error: {output['error']}")
        lines.append("")
    return "\n".join(lines).strip()


def synthesize_agent_response(
    instruction: str,
    selected_directory: str,
    tasks: list[dict[str, Any]],
    verifications: list[dict[str, Any]] | None = None,
) -> str:
    """Pass actual tool outputs to Gemini to produce an accurate natural-language answer."""
    compact_results = []
    for t in tasks:
        output = dict(t.get("output") or {})
        # Keep payload concise while preserving full folder_names / file_names / counts
        if isinstance(output.get("files"), list) and len(output["files"]) > 50:
            output["files"] = output["files"][:50]
            output["files_truncated"] = True
        compact_results.append(
            {
                "step": t.get("name"),
                "tool": t.get("tool"),
                "status": t.get("status"),
                "output": output,
            }
        )

    prompt = (
        f"{RESPONSE_SYSTEM_PROMPT}\n\n"
        f"User Instruction: {instruction}\n"
        f"Target Directory: {selected_directory}\n"
        f"Actual Tool Results:\n{json.dumps(compact_results, indent=2, default=str)}\n\n"
        f"Verifications:\n{json.dumps(verifications or [], indent=2, default=str)}"
    )

    try:
        llm = _get_llm(temperature=0.1)
        response = llm.invoke(prompt)
        cleaned = extract_llm_text(getattr(response, "content", response))
        return cleaned or _deterministic_fallback_response(instruction, tasks)
    except Exception as exc:
        logger.warning("LLM response synthesis failed, using deterministic fallback: %s", exc)
        return _deterministic_fallback_response(instruction, tasks)
