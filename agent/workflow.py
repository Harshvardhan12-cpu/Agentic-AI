"""LangGraph state machine for AutoPilot AI autonomous workflows."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from agent.executor import execute_subtask
from agent.planner import (
    create_execution_plan,
    resolve_hint_to_path,
    synthesize_agent_response,
    understand_intent,
)
from tools._paths import WORKSPACE_DIR, load_approved_directories
from tools.pdf_tools import generate_report
from tools.verification import (
    verify_files_moved,
    verify_folders_created,
    verify_project_files,
    verify_reports_generated,
)


class AgentState(TypedDict, total=False):
    instruction: str
    intent: dict[str, Any]
    selected_directory: str
    requested_directory: str
    plan: list[dict[str, Any]]
    tools_required: list[str]
    tasks: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    completed_operations: list[str]
    failed_operations: list[str]
    verifications: list[dict[str, Any]]
    approval_required: bool
    approval_preview: dict[str, Any]
    approved: bool
    retry_count: int
    report_path: str
    report_type: str
    report_tags: list[str]
    agent_response: str
    final_result: str
    status: str
    error: str


def intent_understanding_node(state: AgentState) -> AgentState:
    """Understand user intent and verify whether target folder access is authorized."""
    instruction = state["instruction"]
    selected_dir = (state.get("selected_directory") or "").strip()

    try:
        intent = understand_intent(instruction, selected_directory=selected_dir)
    except Exception as exc:
        return {
            "status": "failed",
            "error": f"Intent understanding failed: {exc}",
            "final_result": f"Intent understanding failed: {exc}",
        }

    hint = str(intent.get("target_folder_hint", "none")).lower()
    if not selected_dir and hint in {"desktop", "downloads", "documents"}:
        hinted_path = resolve_hint_to_path(hint)
        if hinted_path is not None:
            approved_dirs = load_approved_directories()
            is_authorized = any(
                hinted_path.resolve() == d or hinted_path.resolve().is_relative_to(d)
                for d in approved_dirs
            )
            if not is_authorized:
                return {
                    "intent": intent,
                    "requested_directory": str(hinted_path),
                    "status": "folder_access_required",
                    "final_result": (
                        f"Access to '{hinted_path}' has not been authorized yet. "
                        "Please authorize or browse for the folder to continue."
                    ),
                }
            selected_dir = str(hinted_path)

    return {
        "intent": intent,
        "selected_directory": selected_dir or str(WORKSPACE_DIR),
        "retry_count": state.get("retry_count", 0),
        "status": "intent_understood",
    }


def _route_after_intent(state: AgentState) -> Literal["task_planning", "__end__"]:
    if state.get("status") in {"failed", "folder_access_required"}:
        return "__end__"
    return "task_planning"


def task_planning_node(state: AgentState) -> AgentState:
    """Decompose the instruction into an ordered multi-step plan and select tools."""
    try:
        plan = create_execution_plan(
            instruction=state["instruction"],
            selected_directory=state.get("selected_directory", ""),
            intent=state.get("intent"),
        )
        tools_required = list(
            dict.fromkeys(step["tool"] for step in plan if step.get("tool"))
        )
        return {
            "plan": plan,
            "tools_required": tools_required,
            "status": "planned",
        }
    except Exception as exc:
        return {
            "plan": [],
            "tools_required": [],
            "tasks": [],
            "status": "failed",
            "error": f"Task planning failed: {exc}",
            "final_result": f"Task planning failed: {exc}",
        }


def _route_after_planning(state: AgentState) -> Literal["tool_execution", "__end__"]:
    if state.get("status") == "failed":
        return "__end__"
    return "tool_execution"


def tool_execution_node(state: AgentState) -> AgentState:
    """Execute planned tools, pausing for human approval when required."""
    selected_dir = state.get("selected_directory", "")
    approved = bool(state.get("approved", False))
    results: list[dict[str, Any]] = []
    completed_ops: list[str] = []
    failed_ops: list[str] = []
    pending_preview: dict[str, Any] = {}

    for step in state.get("plan", []):
        res = execute_subtask(step, selected_directory=selected_dir, approved=approved)
        results.append(res)

        if res["status"] == "completed":
            completed_ops.append(res["name"])
        elif res["status"] == "pending_approval":
            pending_preview = res.get("output") or {}
            return {
                "tasks": results,
                "completed_operations": completed_ops,
                "failed_operations": failed_ops,
                "approval_required": True,
                "approval_preview": pending_preview,
                "status": "approval_required",
                "final_result": pending_preview.get(
                    "message", "User approval is required before modifying files."
                ),
            }
        else:
            failed_ops.append(f"{res['name']}: {res.get('output', {}).get('error', 'Failed')}")

    return {
        "tasks": results,
        "tool_results": [
            {"tool": r.get("tool"), "status": r.get("status"), "output": r.get("output")}
            for r in results
        ],
        "completed_operations": completed_ops,
        "failed_operations": failed_ops,
        "approval_required": False,
        "status": "executed",
    }


def _route_after_execution(state: AgentState) -> Literal["result_verification", "__end__"]:
    if state.get("status") == "approval_required":
        return "__end__"
    return "result_verification"


def result_verification_node(state: AgentState) -> AgentState:
    """Verify tool outputs using tools/verification.py."""
    tasks = state.get("tasks", [])
    verifications: list[dict[str, Any]] = []

    for task in tasks:
        tool = task.get("tool")
        output = task.get("output") or {}
        if task.get("status") != "completed":
            continue

        if tool == "organize_folder":
            if output.get("created_folders"):
                verifications.append(verify_folders_created(output["created_folders"]))
            if output.get("moved_files"):
                verifications.append(verify_files_moved(output["moved_files"]))
        elif tool in {"summarize_document", "summarize_pdf", "find_and_summarize_pdfs", "generate_file_report", "generate_report"}:
            if output.get("report_path"):
                verifications.append(verify_reports_generated([output["report_path"]]))
        elif tool == "create_project" and output.get("project_path"):
            verifications.append(
                verify_project_files(output["project_path"], output.get("created_files", []))
            )

    all_tasks_ok = bool(tasks) and all(t.get("status") == "completed" for t in tasks)
    all_verified = all(v.get("verified", False) for v in verifications) if verifications else all_tasks_ok

    return {
        "verifications": verifications,
        "status": "verified" if (all_tasks_ok and all_verified) else "verification_failed",
    }


def retry_execution_node(state: AgentState) -> AgentState:
    """Increment retry counter before re-running failed verification/execution."""
    return {
        "retry_count": state.get("retry_count", 0) + 1,
        "status": "retrying",
    }


def _route_after_verification(
    state: AgentState,
) -> Literal["retry_execution", "final_report"]:
    if (
        state.get("status") == "verification_failed"
        and state.get("retry_count", 0) < 1
        and state.get("tasks")
    ):
        return "retry_execution"
    return "final_report"


def final_report_node(state: AgentState) -> AgentState:
    """Synthesize a natural-language AI response from actual tool results and save report."""
    tasks = state.get("tasks", [])
    verifications = state.get("verifications", [])
    failed_ops = state.get("failed_operations", [])

    final_status = "completed" if state.get("status") == "verified" else "failed"

    agent_response = synthesize_agent_response(
        instruction=state["instruction"],
        selected_directory=state.get("selected_directory", ""),
        tasks=tasks,
        verifications=verifications,
    )

    lines = [
        f"**Instruction:** {state['instruction']}",
        f"**Directory:** `{state.get('selected_directory', '')}`",
        f"**Final Status:** {final_status}",
        "",
        "### Agent Response",
        agent_response,
        "",
        "### Execution Steps",
    ]
    for t in tasks:
        lines.append(f"- {t['name']} (`{t['tool']}`) — **{t['status']}**")

    if verifications:
        lines.extend(["", "### Verification"])
        for v in verifications:
            lines.append(f"- {v['explanation']}")

    if failed_ops:
        lines.extend(["", "### Errors"])
        for err in failed_ops:
            lines.append(f"- {err}")

    tools_used = [t.get("tool", "") for t in tasks if t.get("tool")]
    report_content = "\n".join(lines)
    report_res = generate_report(
        title="AutoPilot AI Execution Report",
        content=report_content,
        filename_stem="autopilot_execution_report",
        report_format="md",
        tags=["execution-report", final_status, *tools_used],
        report_type="execution-report",
        status=final_status,
        metadata={
            "Directory": f"`{state.get('selected_directory', '')}`",
            "Tasks Executed": len(tasks),
        },
    )
    report_path = report_res.get("report_path", "")
    report_tags = report_res.get("tags", [])
    report_type = report_res.get("report_type", "execution-report")

    if report_path:
        lines.extend(["", f"Completion Report: {report_path}"])

    return {
        "status": final_status,
        "retry_count": state.get("retry_count", 0),
        "report_path": report_path,
        "report_type": report_type,
        "report_tags": report_tags,
        "agent_response": agent_response,
        "final_result": "\n".join(lines),
    }


def _build_workflow():
    graph = StateGraph(AgentState)
    graph.add_node("intent_understanding", intent_understanding_node)
    graph.add_node("task_planning", task_planning_node)
    graph.add_node("tool_execution", tool_execution_node)
    graph.add_node("result_verification", result_verification_node)
    graph.add_node("retry_execution", retry_execution_node)
    graph.add_node("final_report", final_report_node)

    graph.add_edge(START, "intent_understanding")
    graph.add_conditional_edges("intent_understanding", _route_after_intent)
    graph.add_conditional_edges("task_planning", _route_after_planning)
    graph.add_conditional_edges("tool_execution", _route_after_execution)
    graph.add_conditional_edges("result_verification", _route_after_verification)
    graph.add_edge("retry_execution", "tool_execution")
    graph.add_edge("final_report", END)

    return graph.compile()


_COMPILED_WORKFLOW = _build_workflow()


def run_agent_workflow(
    instruction: str,
    selected_directory: str = "",
    approved: bool = False,
) -> AgentState:
    """Run the full LangGraph agent workflow."""
    return _COMPILED_WORKFLOW.invoke(
        {
            "instruction": instruction,
            "selected_directory": selected_directory,
            "approved": approved,
        }
    )
