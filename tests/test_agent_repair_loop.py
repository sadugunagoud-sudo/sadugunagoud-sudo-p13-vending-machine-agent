"""Unit tests for the P13 Vending Machine FSM Agent repair loop and logging."""

import json
import tempfile
import unittest
from pathlib import Path

from src.agent import VendingMachineFSMAgent
from src.hand_designs import load_task_set
from src.llm_client import FaultInjectionTestProvider, extract_json_object
from src.logger import RunLogger
from src.models import ErrorCategory


class TestAgentRepairLoop(unittest.TestCase):
    def test_extract_json_with_fences(self) -> None:
        txt = "Here is the design:\n```json\n{\"price\": 15, \"coins\": [5, 10]}\n```"
        obj = extract_json_object(txt)
        self.assertEqual(obj, {"price": 15, "coins": [5, 10]})

    def test_repair_succeeds_within_3_attempts_and_logs(self) -> None:
        task = load_task_set()[0]  # T01
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            logger = RunLogger(tmp_path / "logs")
            provider = FaultInjectionTestProvider(
                initial_fault=ErrorCategory.OVERPAYMENT_MISHANDLED,
                repairs_needed=2,
            )
            agent = VendingMachineFSMAgent(
                provider=provider,
                logger=logger,
                max_repair_attempts=3,
                artifact_dir=tmp_path / "artifacts",
            )
            res = agent.run_task(task, run_index=1)
            self.assertFalse(res.initial_passed)
            self.assertTrue(res.final_passed)
            self.assertEqual(res.repair_attempts_used, 2)
            self.assertEqual(res.total_ai_calls, 3)
            self.assertEqual(res.initial_error_category, ErrorCategory.OVERPAYMENT_MISHANDLED.value)
            self.assertEqual(res.agent_gate_count, res.hand_gate_count)
            self.assertEqual(res.agent_ff_count, res.hand_ff_count)

            # Check log file and artifacts written
            lines = (tmp_path / "logs" / "agent_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 3)
            first_log = json.loads(lines[0])
            self.assertEqual(first_log["task_id"], "T01")
            self.assertEqual(first_log["attempt_label"], "initial")
            self.assertTrue((tmp_path / "artifacts" / "T01_run1_state_diagram.svg").exists())

    def test_repair_stops_at_max_3_attempts(self) -> None:
        task = load_task_set()[3]  # T04
        with tempfile.TemporaryDirectory() as tmp:
            logger = RunLogger(Path(tmp) / "logs")
            provider = FaultInjectionTestProvider(
                initial_fault=ErrorCategory.NOT_RESET_AFTER_RELEASE,
                repairs_needed=4,  # Cannot succeed within 3 repairs
            )
            agent = VendingMachineFSMAgent(provider=provider, logger=logger, max_repair_attempts=3)
            res = agent.run_task(task, run_index=1)
            self.assertFalse(res.initial_passed)
            self.assertFalse(res.final_passed)
            self.assertEqual(res.repair_attempts_used, 3)
            self.assertEqual(res.total_ai_calls, 4)


if __name__ == "__main__":
    unittest.main()
