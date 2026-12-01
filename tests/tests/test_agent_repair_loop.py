"""Unit tests for the P13 Vending Machine FSM Agent repair loop and logging."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.agent import VendingMachineFSMAgent
from src.hand_designs import load_task_set
from src.llm_client import FaultInjectionTestProvider, GeminiProvider, extract_json_object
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

    def test_gemini_provider_falls_back_to_vertex_express_on_404(self) -> None:
        provider = GeminiProvider(model_name="gemini-2.5-flash", api_key="  AQ.TestKey123  ")
        self.assertEqual(provider.api_key, "AQ.TestKey123")

        seen_urls = []
        seen_headers = []

        def fake_post(url: str, payload: dict, headers: dict, **kwargs):
            seen_urls.append(url)
            seen_headers.append(headers)
            if "generativelanguage.googleapis.com" in url:
                raise RuntimeError("HTTP 404 from generativelanguage: Not Found")
            return {
                "modelVersion": "gemini-2.5-flash",
                "candidates": [{"content": {"parts": [{"text": '{"states": ["S0"]}'}]}}],
            }

        with (
            patch("src.llm_client._http_post_json", side_effect=fake_post),
            patch("src.llm_client._http_get_json", return_value={}),
        ):
            resp = provider.generate("sys", [{"role": "user", "content": "hi"}])

        self.assertEqual(resp.parsed_json, {"states": ["S0"]})
        self.assertTrue(any("aiplatform.googleapis.com" in u for u in seen_urls))
        self.assertEqual(seen_headers[0]["x-goog-api-key"], "AQ.TestKey123")

    def test_gemini_provider_switches_model_on_503_unavailable(self) -> None:
        provider = GeminiProvider(model_name="gemini-2.5-flash", api_key="AQ.TestKey123")

        def fake_post(url: str, payload: dict, headers: dict, **kwargs):
            if "gemini-3.8-flash" in url or "gemini-2.5-flash" in url:
                raise RuntimeError("HTTP 503 from generativelanguage: UNAVAILABLE")
            return {
                "modelVersion": "gemini-3.6-flash",
                "candidates": [{"content": {"parts": [{"text": '{"states": ["S0"]}'}]}}],
            }

        models_payload = {
            "models": [
                {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.6-flash", "supportedGenerationMethods": ["generateContent"]},
            ]
        }
        with (
            patch("src.llm_client._http_post_json", side_effect=fake_post),
            patch("src.llm_client._http_get_json", return_value=models_payload),
        ):
            resp = provider.generate("sys", [{"role": "user", "content": "hi"}])

        self.assertEqual(resp.model_name, "gemini-3.6-flash")
        self.assertEqual(resp.parsed_json, {"states": ["S0"]})


if __name__ == "__main__":
    unittest.main()
