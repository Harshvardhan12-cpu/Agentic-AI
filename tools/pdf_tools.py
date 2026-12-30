"""PDF text extraction and Gemini summarization tools using PyMuPDF."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf  # PyMuPDF
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

from tools._paths import (
    PathSecurityError,
    get_unique_path,
    resolve_approved_location,
    resolve_reports_path,
)

load_dotenv()

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_EXTRACTED_CHARS = 60_000


def extract_llm_text(content: Any) -> str:
    """Extract clean plain/markdown text from LangChain/Gemini response content."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") == "thinking":
                    continue
                text_val = part.get("text")
                if isinstance(text_val, str) and text_val.strip():
                    parts.append(text_val.strip())
            elif hasattr(part, "text") and isinstance(getattr(part, "text"), str):
                text_val = part.text.strip()
                if text_val:
                    parts.append(text_val)
            elif isinstance(part, str) and part.strip():
                parts.append(part.strip())
        return "\n\n".join(parts).strip()
    return str(content).strip()


def normalize_report_tags(tags: list[str] | tuple[str, ...] | None) -> list[str]:
    """Normalize, sanitize, and deduplicate report tags while preserving order."""
    if not tags:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in tags:
        tag = "".join(c if c.isalnum() or c in {"-", "_"} else "-" for c in str(raw).strip().lower())
        tag = "-".join(part for part in tag.split("-") if part).strip("_")
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
    return cleaned


def format_report_document(
    title: str,
    body_content: str,
    report_format: str = "md",
    report_type: str = "general",
    status: str = "completed",
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> tuple[str, list[str]]:
    """Format a structured Markdown or TXT report with frontmatter and visible report tags."""
    fmt = report_format.lower().strip().lstrip(".")
    if fmt not in {"md", "txt"}:
        fmt = "md"

    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    clean_type = (report_type or "general").strip().lower().replace(" ", "-")
    clean_status = (status or "completed").strip().lower().replace(" ", "-")
    normalized_tags = normalize_report_tags([clean_type, clean_status, *(tags or [])])
    meta_items = dict(metadata or {})

    if fmt == "md":
        safe_title = title.replace('"', '\\"')
        frontmatter_lines = [
            "---",
            f'title: "{safe_title}"',
            f'report_type: "{clean_type}"',
            f'status: "{clean_status}"',
            f'generated_at: "{ts}"',
            "tags:",
            *[f"  - {tag}" for tag in normalized_tags],
            "---",
            "",
        ]
        tag_badges = " ".join(f"`{tag}`" for tag in normalized_tags)
        meta_rows = [
            f"| **Type** | `{clean_type}` |",
            f"| **Status** | `{clean_status}` |",
            f"| **Generated** | {ts} |",
        ]
        for key, val in meta_items.items():
            meta_rows.append(f"| **{key}** | {val} |")

        header_lines = [
            f"# {title}",
            "",
            f"**Tags:** {tag_badges}",
            "",
            "| Field | Value |",
            "| --- | --- |",
            *meta_rows,
            "",
            body_content.strip(),
            "",
        ]
        return "\n".join(frontmatter_lines + header_lines), normalized_tags

    tag_line = ", ".join(normalized_tags)
    txt_header = [
        title,
        f"Type: {clean_type}",
        f"Status: {clean_status}",
        f"Generated: {ts}",
        f"Tags: {tag_line}",
    ]
    for key, val in meta_items.items():
        txt_header.append(f"{key}: {val}")
    txt_header.extend(["", body_content.strip(), ""])
    return "\n".join(txt_header), normalized_tags


def parse_report_metadata(text: str, fallback_title: str = "Report") -> dict[str, Any]:
    """Extract frontmatter tags, type, status, title, and timestamp from a report file."""
    title = fallback_title
    report_type = "general"
    status = "completed"
    generated_at = ""
    tags: list[str] = []

    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        in_tags = False
        for line in lines[1:]:
            stripped = line.strip()
            if stripped == "---":
                break
            if stripped.startswith("tags:"):
                in_tags = True
                inline = stripped[5:].strip()
                if inline.startswith("[") and inline.endswith("]"):
                    tags.extend(p.strip().strip("\"'") for p in inline[1:-1].split(",") if p.strip())
                    in_tags = False
                continue
            if in_tags:
                if stripped.startswith("- "):
                    tags.append(stripped[2:].strip().strip("\"'"))
                    continue
                in_tags = False
            if ":" in stripped:
                key, val = stripped.split(":", 1)
                key = key.strip().lower()
                val = val.strip().strip("\"'")
                if key == "title" and val:
                    title = val
                elif key == "report_type" and val:
                    report_type = val
                elif key == "status" and val:
                    status = val
                elif key == "generated_at" and val:
                    generated_at = val
    else:
        for line in lines[:20]:
            stripped = line.strip()
            if stripped.startswith("# ") and title == fallback_title:
                title = stripped[2:].strip()
            elif stripped.startswith("- **Generated:**"):
                generated_at = stripped.split(":**", 1)[1].strip()
            elif stripped.startswith("Tags:"):
                tags.extend(p.strip() for p in stripped[5:].split(",") if p.strip())

    if not tags:
        lower_name = fallback_title.lower()
        if "summary" in lower_name:
            report_type = "pdf-summary"
            tags = ["pdf-summary", "document-ai"]
        elif "execution" in lower_name:
            report_type = "execution-report"
            tags = ["execution-report"]
        elif "file_organization" in lower_name or "file_report" in lower_name:
            report_type = "file-report"
            tags = ["file-report"]
        else:
            tags = [report_type]

    return {
        "title": title,
        "report_type": report_type,
        "status": status,
        "generated_at": generated_at,
        "tags": normalize_report_tags(tags),
    }


def extract_pdf_text(pdf_path: str | Path) -> dict[str, Any]:
    """
    Extract text from a PDF inside the permitted workspace using PyMuPDF.

    Handles scanned or image-only PDFs (no extractable text) gracefully.
    """
    try:
        resolved_pdf = resolve_approved_location(pdf_path)
    except PathSecurityError as exc:
        return {"status": "error", "error": str(exc), "text": "", "page_count": 0}

    if not resolved_pdf.exists() or not resolved_pdf.is_file():
        return {
            "status": "error",
            "error": f"PDF file not found in workspace: '{pdf_path}'.",
            "text": "",
            "page_count": 0,
        }

    if resolved_pdf.suffix.lower() != ".pdf":
        return {
            "status": "error",
            "error": f"File is not a PDF: '{resolved_pdf.name}'.",
            "text": "",
            "page_count": 0,
        }

    try:
        pages_text: list[str] = []
        with pymupdf.open(resolved_pdf) as doc:
            page_count = len(doc)
            for idx, page in enumerate(doc, start=1):
                page_text = (page.get_text("text") or "").strip()
                if page_text:
                    pages_text.append(f"--- Page {idx} ---\n{page_text}")

        combined_text = "\n\n".join(pages_text).strip()
        if not combined_text:
            return {
                "status": "no_extractable_text",
                "pdf_path": str(resolved_pdf),
                "filename": resolved_pdf.name,
                "page_count": page_count,
                "extracted_chars": 0,
                "text": "",
                "message": (
                    f"'{resolved_pdf.name}' contains {page_count} page(s) but no extractable text. "
                    "It appears to be a scanned or image-only PDF."
                ),
            }

        return {
            "status": "success",
            "pdf_path": str(resolved_pdf),
            "filename": resolved_pdf.name,
            "page_count": page_count,
            "extracted_chars": len(combined_text),
            "text": combined_text,
        }
    except Exception as exc:  # PyMuPDF raises RuntimeError/ValueError on corrupt PDFs
        return {
            "status": "error",
            "pdf_path": str(resolved_pdf),
            "filename": resolved_pdf.name,
            "page_count": 0,
            "text": "",
            "error": f"Failed to read PDF '{resolved_pdf.name}': {exc}",
        }


def _generate_gemini_summary(text: str, filename: str) -> str:
    """Send extracted PDF text to Gemini 2.5 Flash for structured summarization."""
    api_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY (or GOOGLE_API_KEY) is not set in environment variables. "
            "Configure it in .env before running PDF summarization."
        )

    llm = ChatGoogleGenerativeAI(
        model=DEFAULT_GEMINI_MODEL,
        google_api_key=api_key,
        temperature=0.2,
    )

    truncated_note = ""
    payload_text = text
    if len(text) > MAX_EXTRACTED_CHARS:
        payload_text = text[:MAX_EXTRACTED_CHARS]
        truncated_note = f"\n\n[Note: Document truncated to first {MAX_EXTRACTED_CHARS} characters.]"

    prompt = (
        f"Summarize the following PDF document ('{filename}') clearly and concisely.\n"
        "Include:\n"
        "1. Executive Overview\n"
        "2. Key Points & Findings\n"
        "3. Actionable Takeaways or Conclusions\n\n"
        f"Document Content:\n{payload_text}{truncated_note}"
    )

    response = llm.invoke(prompt)
    return extract_llm_text(getattr(response, "content", response))


def summarize_pdf(
    pdf_path: str | Path,
    report_format: str = "md",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """
    Extract text from a workspace PDF, summarize via Gemini, and save to reports/.

    Args:
        pdf_path: Path to the PDF inside workspace/.
        report_format: 'md' (Markdown) or 'txt' (plain text).
        tags: Optional extra tags to attach to the generated report.
    """
    extraction = extract_pdf_text(pdf_path)
    if extraction["status"] != "success":
        return extraction

    fmt = report_format.lower().strip().lstrip(".")
    if fmt not in {"md", "txt"}:
        fmt = "md"

    filename = extraction["filename"]
    try:
        summary_text = _generate_gemini_summary(extraction["text"], filename)
    except Exception as exc:
        return {
            "status": "error",
            "pdf_path": extraction["pdf_path"],
            "filename": filename,
            "page_count": extraction["page_count"],
            "error": f"Gemini summarization failed: {exc}",
        }

    stem = Path(filename).stem
    try:
        report_target = get_unique_path(resolve_reports_path(f"{stem}_summary.{fmt}"))
        report_content, report_tags = format_report_document(
            title=f"PDF Summary: {filename}",
            body_content=f"## Summary\n\n{summary_text}" if fmt == "md" else summary_text,
            report_format=fmt,
            report_type="pdf-summary",
            status="completed",
            tags=["pdf-summary", "document-ai", "gemini", *(tags or [])],
            metadata={
                "Source File": f"`{filename}`" if fmt == "md" else filename,
                "Pages": extraction["page_count"],
                "Extracted Characters": extraction["extracted_chars"],
            },
        )
        report_target.write_text(report_content, encoding="utf-8")
    except (PathSecurityError, OSError) as exc:
        return {
            "status": "error",
            "pdf_path": extraction["pdf_path"],
            "filename": filename,
            "summary": summary_text,
            "error": f"Failed to write report: {exc}",
        }

    return {
        "status": "success",
        "pdf_path": extraction["pdf_path"],
        "filename": filename,
        "page_count": extraction["page_count"],
        "extracted_chars": extraction["extracted_chars"],
        "summary": summary_text,
        "report_path": str(report_target),
        "report_type": "pdf-summary",
        "tags": report_tags,
    }


def summarize_multiple_pdfs(
    pdf_paths: list[str | Path],
    report_format: str = "md",
) -> dict[str, Any]:
    """Summarize multiple PDFs and return per-file results."""
    results = [summarize_pdf(path, report_format=report_format) for path in pdf_paths]
    succeeded = [r for r in results if r.get("status") == "success"]
    return {
        "status": "success" if len(succeeded) == len(results) else "partial_success",
        "total": len(results),
        "succeeded": len(succeeded),
        "results": results,
    }


# Clean alias for agent tool selection
summarize_document = summarize_pdf


def generate_report(
    title: str,
    content: str,
    filename_stem: str = "agent_report",
    report_format: str = "md",
    tags: list[str] | None = None,
    report_type: str = "general",
    status: str = "completed",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Save a structured Markdown or TXT report inside reports/ with metadata tags."""
    fmt = report_format.lower().strip().lstrip(".")
    if fmt not in {"md", "txt"}:
        fmt = "md"
    safe_stem = "".join(c if c.isalnum() or c in {"-", "_"} else "_" for c in filename_stem).strip("_") or "agent_report"

    try:
        report_path = get_unique_path(resolve_reports_path(f"{safe_stem}.{fmt}"))
        body, report_tags = format_report_document(
            title=title,
            body_content=content,
            report_format=fmt,
            report_type=report_type,
            status=status,
            tags=tags,
            metadata=metadata,
        )
        report_path.write_text(body, encoding="utf-8")
        return {
            "status": "success",
            "report_path": str(report_path),
            "report_type": report_type,
            "report_status": status,
            "tags": report_tags,
        }
    except (PathSecurityError, OSError) as exc:
        return {"status": "error", "error": f"Failed to write report: {exc}"}


def find_and_summarize_pdfs(folder: str = "", report_format: str = "md") -> dict[str, Any]:
    """Find all PDF files in an approved directory, summarize them, and save a combined report."""
    try:
        target_dir = resolve_approved_location(folder)
    except PathSecurityError as exc:
        return {"status": "error", "error": str(exc)}

    if not target_dir.exists() or not target_dir.is_dir():
        return {"status": "error", "error": f"Folder not found: '{folder}'."}

    pdfs = sorted(target_dir.glob("*.pdf"), key=lambda p: p.name.lower())
    if not pdfs:
        return {
            "status": "success",
            "folder": str(target_dir),
            "pdf_count": 0,
            "results": [],
            "message": f"No PDF files found in '{target_dir}'.",
        }

    per_file = summarize_multiple_pdfs([str(p) for p in pdfs], report_format=report_format)
    sections = [f"Found **{len(pdfs)}** PDF file(s) in `{target_dir}`:\n"]
    for item in per_file["results"]:
        name = item.get("filename", "PDF")
        if item.get("status") == "success":
            sections.append(f"## {name}\n\n{item.get('summary', '')}\n")
        else:
            sections.append(f"## {name}\n\n_{item.get('message') or item.get('error')}_\n")

    combined = generate_report(
        title=f"PDF Collection Report ({target_dir.name})",
        content="\n".join(sections),
        filename_stem=f"{target_dir.name}_pdf_report",
        report_format=report_format,
        tags=["pdf-summary", "pdf-collection", "batch"],
        report_type="pdf-collection",
        status="completed",
        metadata={
            "Directory": f"`{target_dir}`" if report_format == "md" else str(target_dir),
            "PDF Count": len(pdfs),
        },
    )
    return {
        "status": "success" if combined.get("status") == "success" else "partial_success",
        "folder": str(target_dir),
        "pdf_count": len(pdfs),
        "results": per_file["results"],
        "report_path": combined.get("report_path"),
        "tags": combined.get("tags", []),
        "report_type": combined.get("report_type", "pdf-collection"),
    }
