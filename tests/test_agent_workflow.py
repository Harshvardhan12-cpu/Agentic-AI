"""End-to-end LangGraph workflow tests for AutoPilot AI agent scenarios."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz

from agent import workflow
from tools import _paths, file_tools, pdf_tools, project_tools, verification


class TestAgentWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.workspace = self.root / "Documents" / "AutoPilotAI" / "workspace"
        self.reports = self.root / "Documents" / "AutoPilotAI" / "reports"
        self.desktop = self.root / "Desktop"
        self.downloads = self.root / "Downloads"
        self.college = self.root / "College"
        self.documents = self.root / "Documents"

        for d in (self.workspace, self.reports, self.desktop, self.downloads, self.college):
            d.mkdir(parents=True, exist_ok=True)

        self.patchers = [
            patch.object(_paths, "WORKSPACE_DIR", self.workspace),
            patch.object(_paths, "REPORTS_DIR", self.reports),
            patch.object(workflow, "WORKSPACE_DIR", self.workspace),
            patch.object(project_tools, "WORKSPACE_DIR", self.workspace),
            patch.object(verification, "WORKSPACE_DIR", self.workspace),
            patch.object(verification, "REPORTS_DIR", self.reports),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self) -> None:
        for p in self.patchers:
            p.stop()
        self.temp_dir.cleanup()

    def test_1_organize_desktop_requires_auth_then_approval_then_verifies(self) -> None:
        (self.desktop / "notes.txt").write_text("hi", encoding="utf-8")
        (self.desktop / "pic.png").write_bytes(b"\x89PNG")

        intent = {"goal": "Organize Desktop", "target_folder_hint": "desktop", "requires_approval": True}
        plan = [
            {"id": 1, "description": "Organize Desktop files", "tool": "organize_folder", "params": {"folder": str(self.desktop)}},
            {"id": 2, "description": "Generate file report", "tool": "generate_file_report", "params": {"folder": str(self.desktop)}},
        ]

        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "resolve_hint_to_path", return_value=self.desktop), \
             patch.object(workflow, "create_execution_plan", return_value=plan):
            # Step 1: Desktop not yet authorized
            res1 = workflow.run_agent_workflow("Organize my Desktop by file type.")
            self.assertEqual(res1["status"], "folder_access_required")

            # Authorize Desktop, then run without approval -> pauses for HITL approval
            _paths.register_approved_directory(self.desktop)
            res2 = workflow.run_agent_workflow("Organize my Desktop by file type.", selected_directory=str(self.desktop), approved=False)
            self.assertEqual(res2["status"], "approval_required")

            # Approve -> executes, verifies, generates completion report
            res3 = workflow.run_agent_workflow("Organize my Desktop by file type.", selected_directory=str(self.desktop), approved=True)
            self.assertEqual(res3["status"], "completed")
            self.assertTrue((self.desktop / "Documents" / "notes.txt").exists())
            self.assertTrue((self.desktop / "Images" / "pic.png").exists())
            self.assertTrue(Path(res3["report_path"]).exists())

    def test_2_find_duplicates_in_downloads(self) -> None:
        _paths.register_approved_directory(self.downloads)
        (self.downloads / "a.txt").write_text("same content", encoding="utf-8")
        (self.downloads / "b.txt").write_text("same content", encoding="utf-8")

        intent = {"goal": "Find duplicates", "target_folder_hint": "downloads", "requires_approval": False}
        plan = [
            {"id": 1, "description": "Find duplicate files", "tool": "find_duplicate_files", "params": {"folder": str(self.downloads)}},
        ]
        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "create_execution_plan", return_value=plan):
            res = workflow.run_agent_workflow("Find duplicate files in my Downloads folder.", selected_directory=str(self.downloads))
            self.assertEqual(res["status"], "completed")
            self.assertEqual(res["tasks"][0]["output"]["duplicate_group_count"], 1)
            # Duplicate files are never deleted automatically
            self.assertTrue((self.downloads / "a.txt").exists())
            self.assertTrue((self.downloads / "b.txt").exists())

    def test_3_create_react_parking_system(self) -> None:
        intent = {"goal": "Create React project", "target_folder_hint": "workspace", "requires_approval": False}
        plan = [
            {"id": 1, "description": "Create React project Parking_System", "tool": "create_project", "params": {"project_name": "Parking_System", "project_type": "react_auth", "location": str(self.workspace)}},
        ]
        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "create_execution_plan", return_value=plan):
            res = workflow.run_agent_workflow("Create a React project named Parking_System.", selected_directory=str(self.workspace))
            self.assertEqual(res["status"], "completed")
            self.assertTrue((self.workspace / "Parking_System" / "package.json").exists())
            self.assertTrue((self.workspace / "Parking_System" / "src" / "pages" / "LoginPage.jsx").exists())

    def test_4_find_pdfs_in_college_and_generate_report(self) -> None:
        _paths.register_approved_directory(self.college)
        pdf_file = self.college / "syllabus.pdf"
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((72, 72), "CS101 Syllabus: Algorithms and Data Structures.")
            doc.save(pdf_file)

        intent = {"goal": "Summarize college PDFs", "target_folder_hint": "custom", "requires_approval": False}
        plan = [
            {"id": 1, "description": "Find and summarize PDFs", "tool": "find_and_summarize_pdfs", "params": {"folder": str(self.college)}},
        ]
        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "create_execution_plan", return_value=plan), \
             patch.object(pdf_tools, "_generate_gemini_summary", return_value="Summary of CS101 syllabus."):
            res = workflow.run_agent_workflow("Find all PDF files in my college folder and generate a report.", selected_directory=str(self.college))
            self.assertEqual(res["status"], "completed")
            self.assertTrue(Path(res["report_path"]).exists())

    def test_5_organize_documents_and_create_summary_report(self) -> None:
        _paths.register_approved_directory(self.documents)
        (self.documents / "essay.txt").write_text("Essay text", encoding="utf-8")

        intent = {"goal": "Organize documents", "target_folder_hint": "documents", "requires_approval": True}
        plan = [
            {"id": 1, "description": "Organize documents", "tool": "organize_folder", "params": {"folder": str(self.documents)}},
            {"id": 2, "description": "Generate summary report", "tool": "generate_file_report", "params": {"folder": str(self.documents)}},
        ]
        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "create_execution_plan", return_value=plan):
            res = workflow.run_agent_workflow("Organize my documents and create a summary report.", selected_directory=str(self.documents), approved=True)
            self.assertEqual(res["status"], "completed")
            self.assertTrue((self.documents / "Documents" / "essay.txt").exists())
            self.assertTrue(Path(res["report_path"]).exists())

    def test_6_list_folders_on_desktop_returns_actual_folders_and_agent_response(self) -> None:
        _paths.register_approved_directory(self.desktop)
        (self.desktop / "Work").mkdir()
        (self.desktop / "Projects").mkdir()
        (self.desktop / "readme.txt").write_text("hi", encoding="utf-8")

        intent = {"goal": "List Desktop folders", "target_folder_hint": "desktop", "requires_approval": False}
        plan = [
            {"id": 1, "description": "Scan Desktop directory", "tool": "scan_directory", "params": {"folder": str(self.desktop)}},
        ]
        with patch.object(workflow, "understand_intent", return_value=intent), \
             patch.object(workflow, "create_execution_plan", return_value=plan), \
             patch.object(workflow, "synthesize_agent_response", side_effect=lambda instruction, selected_directory, tasks, verifications=None: f"Folders: {tasks[0]['output']['folder_names']}"):
            res = workflow.run_agent_workflow("Name the folders which are present on desktop", selected_directory=str(self.desktop))
            self.assertEqual(res["status"], "completed")
            scan_out = res["tool_results"][0]["output"]
            self.assertEqual(scan_out["total_folders"], 2)
            self.assertEqual(scan_out["folder_names"], ["Projects", "Work"])
            self.assertIn("Projects", res["agent_response"])
            self.assertIn("Work", res["agent_response"])


if __name__ == "__main__":
    unittest.main()
