"""Unit tests for AutoPilot AI tools."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz

from tools import _paths, file_tools, pdf_tools, project_tools, verification


class TestAutoPilotTools(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.workspace = self.root / "workspace"
        self.reports = self.root / "reports"
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.reports.mkdir(parents=True, exist_ok=True)

        self.patchers = [
            patch.object(_paths, "WORKSPACE_DIR", self.workspace),
            patch.object(_paths, "REPORTS_DIR", self.reports),
            patch.object(verification, "WORKSPACE_DIR", self.workspace),
            patch.object(verification, "REPORTS_DIR", self.reports),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self) -> None:
        for p in self.patchers:
            p.stop()
        self.temp_dir.cleanup()

    def test_path_traversal_blocked(self) -> None:
        result = file_tools.scan_workspace_folder("../outside")
        self.assertEqual(result["status"], "error")
        self.assertIn("Access denied", result["error"])

    def test_file_organizer_requires_confirmation_and_handles_duplicates(self) -> None:
        target = self.workspace / "inbox"
        target.mkdir()
        (target / "notes.txt").write_text("hello", encoding="utf-8")
        (target / "script.py").write_text("print('hi')", encoding="utf-8")
        (target / "photo.png").write_bytes(b"\x89PNG\r\n")
        (target / "archive.zip").write_bytes(b"PK")

        # Pre-existing file in Documents/ to test duplicate filename handling
        docs_dir = target / "Documents"
        docs_dir.mkdir()
        (docs_dir / "notes.txt").write_text("existing", encoding="utf-8")

        preview = file_tools.organize_folder("inbox", confirm=False)
        self.assertEqual(preview["status"], "confirmation_required")
        self.assertTrue(preview["requires_confirmation"])
        self.assertTrue((target / "notes.txt").exists())

        executed = file_tools.organize_folder("inbox", confirm=True)
        self.assertEqual(executed["status"], "success")
        self.assertEqual(len(executed["moved_files"]), 4)
        self.assertTrue((docs_dir / "notes (1).txt").exists())
        self.assertTrue((target / "Code" / "script.py").exists())
        self.assertTrue((target / "Images" / "photo.png").exists())
        self.assertTrue((target / "Others" / "archive.zip").exists())

        ver_folders = verification.verify_folders_created(executed["created_folders"])
        self.assertTrue(ver_folders["verified"])
        ver_moves = verification.verify_files_moved(executed["moved_files"])
        self.assertTrue(ver_moves["verified"])

    def test_pdf_scanned_and_summarized(self) -> None:
        # Empty-page PDF (simulates scanned/image-only PDF without text)
        scanned_pdf = self.workspace / "scanned.pdf"
        with fitz.open() as doc:
            doc.new_page()
            doc.save(scanned_pdf)

        scanned_res = pdf_tools.extract_pdf_text("scanned.pdf")
        self.assertEqual(scanned_res["status"], "no_extractable_text")

        # Text PDF
        text_pdf = self.workspace / "sample.pdf"
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((72, 72), "AutoPilot AI automates multi-step workflows.")
            doc.save(text_pdf)

        with patch.object(pdf_tools, "_generate_gemini_summary", return_value="Mocked summary."):
            summary_res = pdf_tools.summarize_pdf("sample.pdf", report_format="md")

        self.assertEqual(summary_res["status"], "success")
        ver_report = verification.verify_reports_generated([summary_res["report_path"]])
        self.assertTrue(ver_report["verified"])

    def test_project_creator_python_flask_and_react(self) -> None:
        py_res = project_tools.create_project("demo-cli", "python")
        self.assertEqual(py_res["status"], "success")
        ver_py = verification.verify_project_files(
            py_res["project_path"], py_res["created_files"]
        )
        self.assertTrue(ver_py["verified"])

        flask_res = project_tools.create_project("demo-web", "flask")
        self.assertEqual(flask_res["status"], "success")
        ver_flask = verification.verify_project_files(
            flask_res["project_path"], flask_res["created_files"]
        )
        self.assertTrue(ver_flask["verified"])

        react_res = project_tools.create_project("ReactTest", "React Web Application", "workspace")
        self.assertEqual(react_res["status"], "success")
        ver_react = verification.verify_project_files(
            react_res["project_path"], react_res["created_files"]
        )
        self.assertTrue(ver_react["verified"])

        path_err = project_tools.create_project("C:/Users/Test/ReactTest", "React Web Application")
        self.assertEqual(path_err["status"], "error")

        # Approved custom directory (simulating Browse Folder)
        custom_dir = self.root / "College" / "Projects"
        custom_dir.mkdir(parents=True)
        _paths.register_approved_directory(custom_dir)
        custom_res = project_tools.create_project("Parking_System", "python", str(custom_dir))
        self.assertEqual(custom_res["status"], "success")
        self.assertTrue((custom_dir / "Parking_System" / "main.py").exists())
        self.assertTrue((custom_dir / "Parking_System" / "requirements.txt").exists())
        self.assertTrue((custom_dir / "Parking_System" / "README.md").exists())
        ver_custom = verification.verify_project_files(
            custom_res["project_path"], custom_res["created_files"]
        )
        self.assertTrue(ver_custom["verified"])

        # Unapproved arbitrary directory must be blocked
        unapproved_dir = self.root / "Unapproved"
        unapproved_dir.mkdir()
        unapproved_res = project_tools.create_project("BlockedApp", "python", str(unapproved_dir))
        self.assertEqual(unapproved_res["status"], "error")

        dup_res = project_tools.create_project("demo-web", "flask")
        self.assertEqual(dup_res["status"], "error")

    def test_extract_llm_text_handles_gemini_content_blocks(self) -> None:
        blocks = [
            {"type": "thinking", "thinking": "internal thought"},
            {"type": "text", "text": "Clean summary text.", "extras": {"signature": "abc"}},
        ]
        self.assertEqual(pdf_tools.extract_llm_text(blocks), "Clean summary text.")
        self.assertEqual(pdf_tools.extract_llm_text("  Plain string  "), "Plain string")

    def test_report_tags_written_and_parsed(self) -> None:
        res = pdf_tools.generate_report(
            title="Test Tagged Report",
            content="Body content here.",
            filename_stem="tagged_test",
            report_format="md",
            tags=["PDF Summary", "Gemini 2.5"],
            report_type="pdf-summary",
            status="completed",
            metadata={"Pages": 3},
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["tags"], ["pdf-summary", "completed", "gemini-2-5"])

        written = Path(res["report_path"]).read_text(encoding="utf-8")
        self.assertIn("**Tags:** `pdf-summary` `completed` `gemini-2-5`", written)
        parsed = pdf_tools.parse_report_metadata(written, fallback_title="tagged_test")
        self.assertEqual(parsed["title"], "Test Tagged Report")
        self.assertEqual(parsed["report_type"], "pdf-summary")
        self.assertEqual(parsed["status"], "completed")
        self.assertEqual(parsed["tags"], ["pdf-summary", "completed", "gemini-2-5"])

    def test_file_report_includes_duplicate_tags(self) -> None:
        target = self.workspace / "dup_check"
        target.mkdir()
        (target / "a.txt").write_text("same", encoding="utf-8")
        (target / "b.txt").write_text("same", encoding="utf-8")

        res = file_tools.generate_file_report("dup_check", include_duplicates=True)
        self.assertEqual(res["status"], "success")
        self.assertIn("file-report", res["tags"])
        self.assertIn("duplicates", res["tags"])


if __name__ == "__main__":
    unittest.main()
