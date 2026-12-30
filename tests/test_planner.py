"""Unit tests for Pydantic structured output in agent/planner.py."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agent import planner


class TestPlannerStructuredOutput(unittest.TestCase):
    def test_understand_intent_valid_structured_output(self) -> None:
        intent_obj = planner.IntentSchema(
            intent="create_project",
            goal="Create a React project named first_project.",
            target_folder_hint="workspace",
            target_directory=None,
            project_name="first_project",
            project_type="react",
            required_tools=["create_project"],
            requires_approval=False,
        )
        fake_structured = MagicMock()
        fake_structured.invoke.return_value = {
            "raw": SimpleNamespace(content="{...}"),
            "parsed": intent_obj,
            "parsing_error": None,
        }
        fake_llm = MagicMock()
        fake_llm.with_structured_output.return_value = fake_structured

        with patch.object(planner, "_get_llm", return_value=fake_llm):
            res = planner.understand_intent("Create a React project named first_project.")

        self.assertEqual(res["intent"], "create_project")
        self.assertEqual(res["project_name"], "first_project")
        self.assertEqual(res["project_type"], "react")
        self.assertEqual(res["required_tools"], ["create_project"])

    def test_understand_intent_logs_raw_on_invalid_json(self) -> None:
        fake_structured = MagicMock()
        fake_structured.invoke.return_value = {
            "raw": SimpleNamespace(content="{'intent': 'create_project'}"),
            "parsed": None,
            "parsing_error": ValueError("Expecting property name enclosed in double quotes"),
        }
        fake_llm = MagicMock()
        fake_llm.with_structured_output.return_value = fake_structured

        with patch.object(planner, "_get_llm", return_value=fake_llm), \
             self.assertLogs(planner.logger, level="ERROR") as logs:
            with self.assertRaises(RuntimeError) as ctx:
                planner.understand_intent("Create a React project named first_project.")

        self.assertIn("invalid structured intent", str(ctx.exception))
        self.assertTrue(any("{'intent': 'create_project'}" in msg for msg in logs.output))

    def test_create_execution_plan_filters_none_params(self) -> None:
        plan_obj = planner.ExecutionPlanSchema(
            steps=[
                planner.PlanStepSchema(
                    id=1,
                    description="Create React project first_project",
                    tool="create_project",
                    params=planner.PlanStepParams(
                        project_name="first_project",
                        project_type="react",
                        location="workspace",
                    ),
                )
            ]
        )
        fake_structured = MagicMock()
        fake_structured.invoke.return_value = {
            "raw": SimpleNamespace(content="{...}"),
            "parsed": plan_obj,
            "parsing_error": None,
        }
        fake_llm = MagicMock()
        fake_llm.with_structured_output.return_value = fake_structured

        with patch.object(planner, "_get_llm", return_value=fake_llm):
            steps = planner.create_execution_plan("Create a React project named first_project.")

        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0]["tool"], "create_project")
        self.assertEqual(
            steps[0]["params"],
            {"project_name": "first_project", "project_type": "react", "location": "workspace"},
        )


if __name__ == "__main__":
    unittest.main()
