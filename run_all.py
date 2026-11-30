"""Unified CLI entrypoint for P13 Vending Machine FSM Agent."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

from src.agent import VendingMachineFSMAgent
from src.hand_designs import load_task_set
from src.llm_client import FaultInjectionTestProvider, create_provider
from src.logger import RunLogger
from src.models import ErrorCategory
from src.run_experiments import run_hand_baseline_verification, run_live_experiments


def cmd_test() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(Path(__file__).resolve().parent / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def cmd_verify_baselines() -> int:
    root = Path(__file__).resolve().parent
    rows = run_hand_baseline_verification(root)
    print(f"[OK] Verified all {len(rows)} hand baselines + fault-injection self-tests.")
    print(f"     Results written to: {root / 'results'}")
    return 0


def cmd_demo_repair(task_id: str, fault: str) -> int:
    root = Path(__file__).resolve().parent
    tasks = {t.task_id: t for t in load_task_set(root / "tasks" / "task_set_p13.json")}
    if task_id not in tasks:
        print(f"Unknown task_id '{task_id}'. Available: {list(tasks.keys())}", file=sys.stderr)
        return 2
    fault_cat = ErrorCategory(fault)
    provider = FaultInjectionTestProvider(initial_fault=fault_cat, repairs_needed=1)
    logger = RunLogger(root / "logs" / "demo")
    agent = VendingMachineFSMAgent(provider=provider, logger=logger, max_repair_attempts=3)
    res = agent.run_task(tasks[task_id], run_index=1)
    print(f"=== P13 Repair Demo ({task_id}, seeded fault={fault_cat.value}) ===")
    print(f"Initial pass : {res.initial_passed} (diagnosed: {res.initial_error_category})")
    print(f"Final pass   : {res.final_passed} (repairs used: {res.repair_attempts_used}/3)")
    print(f"Gate cost    : Agent={res.agent_ff_count} FFs, {res.agent_gate_count} gates | Hand={res.hand_ff_count} FFs, {res.hand_gate_count} gates")
    return 0 if res.final_passed else 1


def cmd_run_single(task_id: str, provider_name: str, model: str | None, api_key: str | None, base_url: str | None) -> int:
    root = Path(__file__).resolve().parent
    tasks = {t.task_id: t for t in load_task_set(root / "tasks" / "task_set_p13.json")}
    if task_id not in tasks:
        print(f"Unknown task_id '{task_id}'.", file=sys.stderr)
        return 2
    provider = create_provider(provider_name, model_name=model, api_key=api_key, base_url=base_url)
    logger = RunLogger(root / "logs" / "single_runs")
    agent = VendingMachineFSMAgent(
        provider=provider,
        logger=logger,
        max_repair_attempts=3,
        artifact_dir=root / "results" / "single_runs",
    )
    res = agent.run_task(tasks[task_id], run_index=1)
    print(f"Task {task_id} | Model: {res.model_name} ({res.model_version})")
    print(f"AI Alone Pass: {res.initial_passed} | Full Agent Pass: {res.final_passed} | Repairs Used: {res.repair_attempts_used}")
    print(f"Cost: {res.agent_ff_count} FFs, {res.agent_gate_count} gates (Hand: {res.hand_ff_count} FFs, {res.hand_gate_count} gates)")
    return 0 if res.final_passed else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="P13 Vending Machine FSM Agent CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("test", help="Run full unit test suite")
    sub.add_parser("verify-baselines", help="Verify all 10 hand designs, QM minimization, and fault-injection tests")

    demo_p = sub.add_parser("demo-repair", help="Run offline deterministic fault-injection repair demonstration")
    demo_p.add_argument("--task", default="T01", help="Task ID (T01..T10)")
    demo_p.add_argument(
        "--fault",
        default="overpayment_mishandled",
        choices=[
            "missing_transitions",
            "wrong_total_release",
            "not_reset_after_release",
            "overpayment_mishandled",
            "output_one_clock_late",
        ],
    )

    run_p = sub.add_parser("run-task", help="Run the P13 agent on a single task using an AI Model API")
    run_p.add_argument("--task", default="T01")
    run_p.add_argument("--provider", required=True, choices=["gemini", "openai", "anthropic", "ollama"])
    run_p.add_argument("--model", default=None)
    run_p.add_argument("--api-key", default=None)
    run_p.add_argument("--base-url", default=None)

    bench_p = sub.add_parser("benchmark", help="Run fixed-protocol 10-task x N-run AI benchmark")
    bench_p.add_argument("--provider", required=True, choices=["gemini", "openai", "anthropic", "ollama"])
    bench_p.add_argument("--model", default=None)
    bench_p.add_argument("--runs", type=int, default=3)
    bench_p.add_argument("--api-key", default=None)
    bench_p.add_argument("--base-url", default=None)

    args = parser.parse_args()
    root = Path(__file__).resolve().parent

    try:
        if args.command == "test":
            sys.exit(cmd_test())
        elif args.command == "verify-baselines":
            sys.exit(cmd_verify_baselines())
        elif args.command == "demo-repair":
            sys.exit(cmd_demo_repair(args.task, args.fault))
        elif args.command == "run-task":
            sys.exit(cmd_run_single(args.task, args.provider, args.model, args.api_key, args.base_url))
        elif args.command == "benchmark":
            summary = run_live_experiments(root, args.provider, args.model, args.runs, args.api_key, args.base_url)
            print(f"Benchmark done: AI alone={summary['ai_alone_pass_rate_pct']}%, Full agent={summary['full_agent_pass_rate_pct']}%")
    except (RuntimeError, ValueError) as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
