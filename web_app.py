"""Local Interactive Web Dashboard for Team 17 — P13 Vending Machine FSM Agent.

Pure Python standard library HTTP server (zero external dependencies) providing
one-click execution of all P13 verification, fault-repair, live Gemini API,
interactive coin-by-coin gate simulation, and presentation document views.
"""

from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.agent import VendingMachineFSMAgent
from src.circuit_builder import build_gate_level_fsm, simulate_synthesized_sequence
from src.diagram import generate_state_diagram_svg, generate_waveform_svg
from src.hand_designs import build_hand_state_table, load_task_set
from src.llm_client import FaultInjectionTestProvider, create_provider
from src.logger import RunLogger
from src.models import ErrorCategory, StepTrace
from src.reference_model import VendingReferenceModel
from src.run_experiments import run_hand_baseline_verification

PROJECT_ROOT = Path(__file__).resolve().parent
WEB_DIR = PROJECT_ROOT / "web"


def _read_json_if_exists(path: Path) -> Any:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _read_literature_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _task_map():
    return {t.task_id: t for t in load_task_set(PROJECT_ROOT / "tasks" / "task_set_p13.json")}


def build_overview_payload() -> Dict[str, Any]:
    tasks = [t.to_dict() for t in load_task_set(PROJECT_ROOT / "tasks" / "task_set_p13.json")]
    baselines = _read_json_if_exists(PROJECT_ROOT / "results" / "hand_baseline_summary.json") or []
    faults = _read_json_if_exists(PROJECT_ROOT / "results" / "fault_injection_results.json") or {}
    live = _read_json_if_exists(PROJECT_ROOT / "results" / "live_experiments" / "live_results_summary.json")
    lit = _read_literature_csv(PROJECT_ROOT / "docs" / "02_literature_table.csv")
    chart_svg_path = PROJECT_ROOT / "results" / "figures" / "gate_count_comparison.svg"
    chart_svg = chart_svg_path.read_text(encoding="utf-8") if chart_svg_path.exists() else ""

    return {
        "team": {
            "team_number": 17,
            "project_id": "P13",
            "project_title": "Vending Machine FSM Agent",
            "college": "Dayananda Sagar Academy of Technology and Management",
            "department": "Department of Electronics and Communication Engineering",
            "members": [
                {
                    "name": "Sadashiv Gunagoud",
                    "roll": "1DT25EC113",
                    "role": "Gate-Level Simulator, Reference Oracle, Completeness Checker & Exhaustive Tester",
                    "modules": "src/simulator.py, src/reference_model.py, src/coin_generator.py, src/tester.py, src/state_table_checker.py",
                    "share": "25%",
                },
                {
                    "name": "Mohammad Fayaz",
                    "roll": "1DT25EC083",
                    "role": "Quine-McCluskey Minimizer, Gate Circuit Builder, Hand Baselines & Benchmark Task Suite",
                    "modules": "src/minimizer.py, src/circuit_builder.py, src/hand_designs.py, tasks/task_set_p13.json",
                    "share": "25%",
                },
                {
                    "name": "Nandish K",
                    "roll": "1DT25EC088",
                    "role": "Diagnostic Repair Agent, Multi-Provider LLM Client, Fault-Injection Suite & Live Benchmarking",
                    "modules": "src/llm_client.py, src/agent.py, src/logger.py, src/fault_benchmark.py, src/run_experiments.py, run_all.py",
                    "share": "25%",
                },
                {
                    "name": "Manoj TN",
                    "roll": "1DT25EC081",
                    "role": "Interactive Web Dashboard, SVG Diagrams/Waveforms, 14-Paper Literature Survey, IEEE Paper & Slides",
                    "modules": "web_app.py, web/index.html, index.html, src/diagram.py, src/build_docs.py, docs/, paper/",
                    "share": "25%",
                },
            ],
            "github_url": "https://github.com/sadugunagoud-sudo/sadugunagoud-sudo-p13-vending-machine-agent",
        },
        "env_has_gemini_key": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "tasks": tasks,
        "baselines": baselines,
        "faults": faults,
        "live": live,
        "literature": lit,
        "gate_chart_svg": chart_svg,
    }


def build_task_details_payload(task_id: str) -> Dict[str, Any]:
    tmap = _task_map()
    if task_id not in tmap:
        raise ValueError(f"Unknown task_id: {task_id}")
    task = tmap[task_id]
    table = build_hand_state_table(task)
    synth_dc = build_gate_level_fsm(table, use_dont_cares=True)
    synth_ndc = build_gate_level_fsm(table, use_dont_cares=False)

    fig_svg_path = PROJECT_ROOT / "results" / "figures" / f"{task_id}_state_diagram.svg"
    svg_diagram = (
        fig_svg_path.read_text(encoding="utf-8")
        if fig_svg_path.exists()
        else generate_state_diagram_svg(table, title=f"{task.task_id}: {task.title}")
    )

    c_low = min(c for c in task.coins if c > 0)
    c_high = max(task.coins)
    sample_seq = [c_low, c_high, c_high, c_high, c_low]
    sim_res = simulate_coin_sequence(task_id, sample_seq)

    return {
        "task": task.to_dict(),
        "state_table": table.to_dict(),
        "state_encoding": synth_dc.netlist.metadata["state_encoding"],
        "coin_encoding": synth_dc.netlist.metadata["coin_encoding"],
        "state_vars": list(synth_dc.state_vars),
        "input_vars": list(synth_dc.input_vars),
        "change_unit": synth_dc.change_unit,
        "change_bit_width": synth_dc.change_bit_width,
        "equations_with_dc": {k: v.expression for k, v in synth_dc.equations.items()},
        "equations_no_dc": {k: v.expression for k, v in synth_ndc.equations.items()},
        "metrics_with_dc": synth_dc.metrics.to_dict(),
        "metrics_no_dc": synth_ndc.metrics.to_dict(),
        "state_diagram_svg": svg_diagram,
        "sample_waveform_svg": sim_res["waveform_svg"],
    }


def simulate_coin_sequence(task_id: str, sequence: List[int]) -> Dict[str, Any]:
    tmap = _task_map()
    if task_id not in tmap:
        raise ValueError(f"Unknown task_id: {task_id}")
    task = tmap[task_id]
    clean_seq = [int(c) for c in sequence]
    for c in clean_seq:
        if c not in task.coins:
            raise ValueError(f"Coin {c} is not accepted by {task_id} (allowed: {task.coins})")

    table = build_hand_state_table(task)
    synth = build_gate_level_fsm(table, use_dont_cares=True)
    ref = VendingReferenceModel(task.price, task.coins, task.has_change_return)

    ref_steps = ref.run_sequence(clean_seq)
    gate_steps = simulate_synthesized_sequence(synth, clean_seq)

    rows: List[Dict[str, Any]] = []
    trace_objs: List[StepTrace] = []
    all_match = True
    for i, (r, g) in enumerate(zip(ref_steps, gate_steps)):
        st_bef, rel, chg, st_aft = g
        matched = (rel == r.release) and (chg == r.change)
        if not matched:
            all_match = False
        q_bef = "".join(str(b) for b in synth.state_to_bits.get(st_bef, ()))
        q_aft = "".join(str(b) for b in synth.state_to_bits.get(st_aft, ()))
        rows.append(
            {
                "step": i,
                "coin": r.coin,
                "state_before": st_bef,
                "q_before": q_bef,
                "balance_before": r.balance_before,
                "gate_release": rel,
                "gate_change": chg,
                "ref_release": r.release,
                "ref_change": r.change,
                "state_after": st_aft,
                "q_after": q_aft,
                "balance_after": r.balance_after,
                "oracle_match": matched,
            }
        )
        trace_objs.append(
            StepTrace(
                step_index=i,
                coin=r.coin,
                present_state=st_bef,
                expected_balance_before=r.balance_before,
                expected_release=r.release,
                actual_release=rel,
                expected_change=r.change,
                actual_change=chg,
                expected_balance_after=r.balance_after,
                actual_next_state=st_aft,
            )
        )

    wave_svg = generate_waveform_svg(trace_objs, title=f"{task_id} Gate Simulation Waveform: {clean_seq}") if trace_objs else ""
    current_state = rows[-1]["state_after"] if rows else table.reset_state
    current_q = rows[-1]["q_after"] if rows else "".join(str(b) for b in synth.state_to_bits[table.reset_state])
    current_bal = rows[-1]["balance_after"] if rows else 0

    return {
        "task_id": task_id,
        "sequence": clean_seq,
        "all_match": all_match,
        "current_state": current_state,
        "current_q_bits": current_q,
        "current_balance": current_bal,
        "steps": rows,
        "waveform_svg": wave_svg,
        "metrics": synth.metrics.to_dict(),
    }


def run_unit_tests_action() -> Dict[str, Any]:
    buf = io.StringIO()
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(PROJECT_ROOT / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(stream=buf, verbosity=2)
    result = runner.run(suite)
    return {
        "passed": result.wasSuccessful(),
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "output": buf.getvalue(),
        "command": "C:\\Users\\sadashiv\\AppData\\Local\\Python\\bin\\python3.exe run_all.py test",
    }


def run_demo_repair_action(
    task_id: str,
    fault_name: str,
    repairs_needed: int = 1,
    log_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    tmap = _task_map()
    if task_id not in tmap:
        raise ValueError(f"Unknown task_id: {task_id}")
    task = tmap[task_id]
    fault_cat = ErrorCategory(fault_name)
    provider = FaultInjectionTestProvider(initial_fault=fault_cat, repairs_needed=repairs_needed)
    logger = RunLogger(log_dir or (PROJECT_ROOT / "logs" / "web_demo"))
    agent = VendingMachineFSMAgent(provider=provider, logger=logger, max_repair_attempts=3)
    res = agent.run_task(task, run_index=1)

    svg = generate_state_diagram_svg(res.final_state_table, title=f"{task.task_id} Repaired FSM") if res.final_state_table else ""
    return {
        "command": f"C:\\Users\\sadashiv\\AppData\\Local\\Python\\bin\\python3.exe run_all.py demo-repair --task {task_id} --fault {fault_name}",
        "task_id": task.task_id,
        "request_text": task.request_text,
        "seeded_fault": fault_name,
        "initial_passed": res.initial_passed,
        "final_passed": res.final_passed,
        "initial_error": res.initial_error_category,
        "repair_attempts_used": res.repair_attempts_used,
        "total_ai_calls": res.total_ai_calls,
        "hand_ff_count": res.hand_ff_count,
        "hand_gate_count": res.hand_gate_count,
        "agent_ff_count": res.agent_ff_count,
        "agent_gate_count": res.agent_gate_count,
        "attempts": [
            {
                "attempt_number": a.attempt_number,
                "attempt_label": a.attempt_label,
                "passed": a.passed,
                "error_category": a.error_category,
                "failure_summary": a.failure_summary,
                "failing_sequence": a.failing_sequence,
                "flip_flop_count": a.flip_flop_count,
                "gate_count": a.gate_count,
            }
            for a in res.attempt_logs
        ],
        "state_table": res.final_state_table.to_dict() if res.final_state_table else None,
        "state_diagram_svg": svg,
    }


def run_live_gemini_action(task_id: str, api_key: Optional[str]) -> Dict[str, Any]:
    tmap = _task_map()
    if task_id not in tmap:
        raise ValueError(f"Unknown task_id: {task_id}")
    task = tmap[task_id]
    key_clean = (api_key or "").strip() or None
    provider = create_provider("gemini", model_name="gemini-2.5-flash", api_key=key_clean)
    logger = RunLogger(PROJECT_ROOT / "logs" / "single_runs")
    agent = VendingMachineFSMAgent(
        provider=provider,
        logger=logger,
        max_repair_attempts=3,
        artifact_dir=PROJECT_ROOT / "results" / "single_runs",
    )
    res = agent.run_task(task, run_index=1)
    svg = generate_state_diagram_svg(res.final_state_table, title=f"{task.task_id} ({res.model_version})") if res.final_state_table else ""
    equations = {k: v.expression for k, v in res.final_synth.equations.items()} if res.final_synth else {}
    return {
        "command": f"C:\\Users\\sadashiv\\AppData\\Local\\Python\\bin\\python3.exe run_all.py run-task --task {task_id} --provider gemini",
        "task_id": task_id,
        "request_text": task.request_text,
        "provider": res.provider,
        "model_name": res.model_name,
        "model_version": res.model_version,
        "initial_passed": res.initial_passed,
        "final_passed": res.final_passed,
        "repair_attempts_used": res.repair_attempts_used,
        "hand_ff_count": res.hand_ff_count,
        "hand_gate_count": res.hand_gate_count,
        "agent_ff_count": res.agent_ff_count,
        "agent_gate_count": res.agent_gate_count,
        "equations": equations,
        "state_table": res.final_state_table.to_dict() if res.final_state_table else None,
        "state_diagram_svg": svg,
        "attempts": [
            {
                "attempt_label": a.attempt_label,
                "passed": a.passed,
                "error_category": a.error_category,
                "failure_summary": a.failure_summary,
                "latency_ms": a.latency_ms,
            }
            for a in res.attempt_logs
        ],
    }


def _collect_unittest_names() -> List[str]:
    """List discovered unit tests cleanly without executing them recursively."""
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(PROJECT_ROOT / "tests"), pattern="test_*.py")
    names: List[str] = []

    def _walk(node: unittest.TestSuite | unittest.TestCase) -> None:
        if isinstance(node, unittest.TestSuite):
            for child in node:
                _walk(child)
        else:
            names.append(node.id())

    _walk(suite)
    return names


STATIC_FAULT_MODES = (
    "output_one_clock_late",
    "overpayment_mishandled",
    "not_reset_after_release",
    "wrong_total_release",
    "missing_transitions",
)


def build_static_bundle() -> Dict[str, Any]:
    """Build self-contained static JSON bundle for GitHub Pages / offline hosting."""
    overview = build_overview_payload()
    overview["env_has_gemini_key"] = False

    task_ids = [t["task_id"] for t in overview["tasks"]]
    task_details = {tid: build_task_details_payload(tid) for tid in task_ids}

    demo_repairs: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_log_dir = Path(tmp_dir)
        for tid in task_ids:
            for fault_name in STATIC_FAULT_MODES:
                entry = run_demo_repair_action(tid, fault_name, repairs_needed=1, log_dir=tmp_log_dir)
                # Strip redundant large SVG string; browser renders SVG cleanly from state_table
                entry.pop("state_diagram_svg", None)
                demo_repairs[f"{tid}:{fault_name}"] = entry

    test_names = _collect_unittest_names()
    return {
        "overview": overview,
        "task_details": task_details,
        "demo_repairs": demo_repairs,
        "unit_tests": {
            "tests_run": len(test_names),
            "test_names": test_names,
        },
    }


def export_static_site(template_path: Optional[Path] = None) -> Path:
    """Embed fresh static bundle into web/index.html and sync root index.html for GitHub Pages."""
    src_html_path = template_path or (WEB_DIR / "index.html")
    html_text = src_html_path.read_text(encoding="utf-8")

    marker_start = '<script id="static-p13-data" type="application/json">'
    marker_end = "</script>"
    s_idx = html_text.find(marker_start)
    if s_idx == -1:
        raise ValueError(f"Missing {marker_start} placeholder in {src_html_path}")
    e_idx = html_text.find(marker_end, s_idx + len(marker_start))
    if e_idx == -1:
        raise ValueError(f"Missing closing {marker_end} for static-p13-data in {src_html_path}")

    bundle_json = json.dumps(build_static_bundle(), separators=(",", ":")).replace("<", "\\u003c")
    updated_html = html_text[: s_idx + len(marker_start)] + bundle_json + html_text[e_idx:]

    root_index = PROJECT_ROOT / "index.html"
    web_index = WEB_DIR / "index.html"
    root_index.write_text(updated_html, encoding="utf-8")
    web_index.write_text(updated_html, encoding="utf-8")
    return root_index


class P13WebHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the P13 dashboard and verification APIs."""

    server_version = "P13VendingAgentWeb/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy per-request console clutter while keeping errors visible
        return

    def _send_json(self, payload: Any, status: int = 200) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, data: bytes, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}

    def _serve_project_file(self, rel_part: str) -> None:
        clean_rel = urllib.parse.unquote(rel_part).lstrip("/")
        target = (PROJECT_ROOT / clean_rel).resolve()
        allowed_roots = [
            (PROJECT_ROOT / "docs").resolve(),
            (PROJECT_ROOT / "paper").resolve(),
            (PROJECT_ROOT / "results").resolve(),
            (PROJECT_ROOT / "logs").resolve(),
            (PROJECT_ROOT / "tasks").resolve(),
        ]
        if not any(target.is_relative_to(ar) for ar in allowed_roots) or not target.is_file():
            self._send_json({"error": "File not found"}, status=404)
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix.lower() in (".md", ".jsonl", ".bib", ".tex", ".csv"):
            ctype = "text/plain; charset=utf-8"
        elif target.suffix.lower() == ".svg":
            ctype = "image/svg+xml"
        self._send_bytes(target.read_bytes(), ctype or "application/octet-stream")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            if path in ("/", "/index.html"):
                root_html = PROJECT_ROOT / "index.html"
                html_path = root_html if root_html.exists() else (WEB_DIR / "index.html")
                self._send_bytes(html_path.read_bytes(), "text/html; charset=utf-8")
                return

            if path == "/web/index.html":
                self._send_bytes((WEB_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
                return

            if path == "/api/overview":
                self._send_json(build_overview_payload())
                return

            if path == "/api/task-details":
                qs = urllib.parse.parse_qs(parsed.query)
                task_id = qs.get("task_id", ["T01"])[0]
                self._send_json(build_task_details_payload(task_id))
                return

            if path.startswith("/files/"):
                self._serve_project_file(path[len("/files/") :])
                return

            if any(path.startswith(prefix) for prefix in ("/docs/", "/paper/", "/results/", "/logs/", "/tasks/")):
                self._serve_project_file(path)
                return

            self._send_json({"error": f"Unknown route: {path}"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=400)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
            if path == "/api/run-tests":
                self._send_json(run_unit_tests_action())
                return

            if path == "/api/verify-baselines":
                rows = run_hand_baseline_verification(PROJECT_ROOT)
                faults = _read_json_if_exists(PROJECT_ROOT / "results" / "fault_injection_results.json")
                self._send_json(
                    {
                        "command": "C:\\Users\\sadashiv\\AppData\\Local\\Python\\bin\\python3.exe run_all.py verify-baselines",
                        "verified_count": len(rows),
                        "baselines": rows,
                        "faults": faults,
                    }
                )
                return

            if path == "/api/demo-repair":
                task_id = str(body.get("task_id", "T02"))
                fault = str(body.get("fault", "output_one_clock_late"))
                repairs_needed = int(body.get("repairs_needed", 1))
                self._send_json(run_demo_repair_action(task_id, fault, repairs_needed))
                return

            if path == "/api/simulate-step":
                task_id = str(body.get("task_id", "T02"))
                seq = body.get("sequence", [])
                self._send_json(simulate_coin_sequence(task_id, seq))
                return

            if path == "/api/run-live-gemini":
                task_id = str(body.get("task_id", "T01"))
                api_key = body.get("api_key")
                self._send_json(run_live_gemini_action(task_id, api_key))
                return

            if path == "/api/rebuild-docs":
                from src.build_docs import main as build_docs_main
                build_docs_main()
                self._send_json({"ok": True, "message": "Rebuilt IEEE Paper PDF and all presentation PDFs."})
                return

            self._send_json({"error": f"Unknown route: {path}"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=400)


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer((host, port), P13WebHandler)
    url = f"http://{host}:{port}"
    print(f"============================================================")
    print(f"  Team 17 - P13 Vending Machine FSM Web Dashboard Running!")
    print(f"  Open in browser: {url}")
    print(f"  Press Ctrl+C in this window to stop the server.")
    print(f"============================================================", flush=True)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping P13 web dashboard...")
    finally:
        server.server_close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Start the P13 Vending Machine FSM Web Dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--build-pages", action="store_true", help="Build static root index.html for GitHub Pages and exit")
    args = parser.parse_args()
    if args.build_pages:
        out = export_static_site()
        print(f"Built self-contained GitHub Pages site: {out} ({out.stat().st_size} bytes)")
    else:
        run_server(host=args.host, port=args.port, open_browser=not args.no_browser)
