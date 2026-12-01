"""Unit tests for the local interactive web dashboard (web_app.py)."""

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from web_app import P13WebHandler


class TestP13WebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), P13WebHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _get(self, path: str):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")

    def _post(self, path: str, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_index_and_overview_routes(self) -> None:
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("Team 17", html)

        status, raw = self._get("/api/overview")
        self.assertEqual(status, 200)
        overview = json.loads(raw)
        self.assertEqual(len(overview["tasks"]), 10)
        self.assertEqual(len(overview["baselines"]), 10)
        self.assertGreaterEqual(len(overview["literature"]), 14)

    def test_task_details_and_coin_simulator(self) -> None:
        status, raw = self._get("/api/task-details?task_id=T02")
        self.assertEqual(status, 200)
        details = json.loads(raw)
        self.assertEqual(details["task"]["task_id"], "T02")
        self.assertIn("CHG0", details["equations_with_dc"])

        status, sim = self._post("/api/simulate-step", {"task_id": "T02", "sequence": [10, 10]})
        self.assertEqual(status, 200)
        self.assertTrue(sim["all_match"])
        self.assertEqual(sim["steps"][-1]["gate_release"], 1)
        self.assertEqual(sim["steps"][-1]["gate_change"], 5)
        self.assertEqual(sim["current_state"], "S0")

    def test_demo_repair_endpoint(self) -> None:
        status, res = self._post(
            "/api/demo-repair",
            {"task_id": "T02", "fault": "output_one_clock_late", "repairs_needed": 1},
        )
        self.assertEqual(status, 200)
        self.assertFalse(res["initial_passed"])
        self.assertTrue(res["final_passed"])
        self.assertEqual(res["initial_error"], "output_one_clock_late")
        self.assertEqual(res["repair_attempts_used"], 1)

    def test_blocks_path_traversal_on_files_route(self) -> None:
        for bad_path in ("/files/../run_all.py", "/docs/../../run_all.py", "/src/agent.py"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._get(bad_path)
            self.assertEqual(ctx.exception.code, 404)

    def test_relative_doc_routes_and_static_github_pages_bundle(self) -> None:
        from pathlib import Path
        import re

        status, svg = self._get("/results/figures/T01_state_diagram.svg")
        self.assertEqual(status, 200)
        self.assertIn("<svg", svg)

        root_index = Path(__file__).resolve().parent.parent / "index.html"
        self.assertTrue(root_index.is_file(), "Root index.html for GitHub Pages must exist")
        html = root_index.read_text(encoding="utf-8")
        m = re.search(
            r'<script id="static-p13-data" type="application/json">(.*?)</script>',
            html,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(m)
        bundle = json.loads(m.group(1))
        self.assertEqual(len(bundle["overview"]["tasks"]), 10)
        self.assertEqual(len(bundle["task_details"]), 10)
        self.assertEqual(len(bundle["demo_repairs"]), 50)
        self.assertFalse(bundle["overview"]["env_has_gemini_key"])
        self.assertGreaterEqual(bundle["unit_tests"]["tests_run"], 22)


if __name__ == "__main__":
    unittest.main()
