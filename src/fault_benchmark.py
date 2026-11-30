"""Deterministic Fault-Injection & Repair-Loop Validation Suite.

Verifies that the hand-written checker, gate-level simulator, tester, and
3-attempt repair loop accurately detect, classify, and resolve all five
common FSM errors listed in the P13 specification (PDF Page 14).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .agent import VendingMachineFSMAgent
from .hand_designs import load_task_set
from .llm_client import FaultInjectionTestProvider
from .logger import RunLogger
from .models import ErrorCategory


FAULTS_TO_VALIDATE = [
    ("T01", ErrorCategory.MISSING_TRANSITIONS, 1),
    ("T01", ErrorCategory.WRONG_TOTAL_RELEASE, 1),
    ("T03", ErrorCategory.NOT_RESET_AFTER_RELEASE, 2),
    ("T06", ErrorCategory.OVERPAYMENT_MISHANDLED, 2),
    ("T02", ErrorCategory.OUTPUT_ONE_CLOCK_LATE, 3),
    ("T04", ErrorCategory.OVERPAYMENT_MISHANDLED, 4),  # Exceeds 3-repair cap -> must report FAIL
]


def run_fault_injection_validation(output_dir: Path | str, log_dir: Path | str) -> Dict[str, Any]:
    """Run all fault-injection cases and verify exact classification and repair-cap behavior."""
    tasks_by_id = {t.task_id: t for t in load_task_set()}
    logger = RunLogger(log_dir)
    if logger.jsonl_path.exists():
        logger.jsonl_path.unlink()
    cases: List[Dict[str, Any]] = []

    all_assertions_ok = True
    for idx, (task_id, fault_cat, repairs_needed) in enumerate(FAULTS_TO_VALIDATE, start=1):
        task = tasks_by_id[task_id]
        provider = FaultInjectionTestProvider(initial_fault=fault_cat, repairs_needed=repairs_needed)
        agent = VendingMachineFSMAgent(provider=provider, logger=logger, max_repair_attempts=3)
        res = agent.run_task(task, run_index=idx)

        expected_pass = repairs_needed <= 3
        diag_matched = res.initial_error_category == fault_cat.value
        cap_matched = res.final_passed == expected_pass
        if not (diag_matched and cap_matched):
            all_assertions_ok = False

        cases.append(
            {
                "case_id": f"F{idx:02d}",
                "task_id": task_id,
                "injected_fault": fault_cat.value,
                "diagnosed_initial_error": res.initial_error_category,
                "diagnosis_exact_match": diag_matched,
                "repairs_needed_config": repairs_needed,
                "repair_attempts_used": res.repair_attempts_used,
                "total_ai_calls": res.total_ai_calls,
                "initial_passed": res.initial_passed,
                "final_passed": res.final_passed,
                "expected_final_passed": expected_pass,
                "repair_cap_respected": cap_matched,
                "first_failing_sequence": res.attempt_logs[0].failing_sequence,
                "failure_summary": res.attempt_logs[0].failure_summary,
            }
        )

    summary = {
        "note": "Deterministic software fault-injection validation (NOT live LLM benchmark data).",
        "total_cases": len(cases),
        "all_assertions_passed": all_assertions_ok,
        "cases": cases,
    }
    out_path = Path(output_dir) / "fault_injection_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
