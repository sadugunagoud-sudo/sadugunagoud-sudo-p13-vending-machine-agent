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
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/files/../run_all.py")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
