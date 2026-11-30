"""P13 Vending Machine FSM Agent with 3-Attempt Diagnostic Repair Loop.

Workflow (PDF Page 14):
  1. Read the plain-English request (price, coin values, change return).
  2. Prompt AI Model API to draft the Mealy state diagram & state table.
  3. Run state-table checker for missing transitions and structural errors.
  4. Synthesize gate-level circuit via Quine-McCluskey and simulate all coin sequences
     up to length 5 against the hand-written reference model.
  5. On failure, send the failing coin sequence + expected vs. actual trace back to
     the AI up to 3 repair attempts.
  6. Report pass/fail (initial vs. repaired), attempts used, flip-flop & gate counts vs. hand design.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .circuit_builder import SynthesizedFSM
from .diagram import (
    format_state_table_markdown,
    generate_mermaid_state_diagram,
    generate_state_diagram_svg,
)
from .hand_designs import build_hand_state_table
from .llm_client import BaseAIProvider, LLMResponse
from .logger import AttemptLogEntry, RunLogger
from .models import ErrorCategory, StateTable, TestReport, VendingTask
from .tester import verify_vending_design

SYSTEM_PROMPT = """You are a Digital Electronics assistant designing a Mealy Finite-State Machine (FSM) for a coin-operated vending machine.
Output ONLY a valid JSON object matching this exact schema (no extra prose outside JSON):
{
  "name": "short_fsm_name",
  "price": <int>,
  "coins": [<int>, ...],
  "has_change_return": <true|false>,
  "states": ["S0", ...],
  "reset_state": "S0",
  "state_balances": {"S0": 0, ...},
  "state_diagram_summary": "Brief description of Mealy states and transitions",
  "transitions": {
    "S0": {
      "<coin_value_as_string>": {"next_state": "<state>", "release": <0|1>, "change": <int>}
    }
  }
}

Critical Mealy FSM Rules:
1. Outputs ("release" and "change") are Mealy outputs produced IMMEDIATELY on the transition where total_inserted >= price (NOT one clock cycle later!).
2. Immediately when "release" is 1, "next_state" MUST return to "reset_state" (balance 0) so the next customer starts cleanly.
3. If total_inserted > price (overpayment):
   - "release" MUST still be 1 and "next_state" MUST return to "reset_state".
   - If "has_change_return" is true, "change" = total_inserted - price.
   - If "has_change_return" is false, "change" MUST be 0.
4. Every state in "states" MUST have a transition entry for EVERY coin in "coins" (including 0 if 0 is in "coins").
"""


def _build_initial_prompt(task: VendingTask) -> str:
    return (
        f"Task ID: {task.task_id}\n"
        f"Request: {task.request_text}\n\n"
        f"Specification details:\n"
        f"- Item price: {task.price} units\n"
        f"- Accepted coin inputs: {task.coins}\n"
        f"- Change return required: {'YES' if task.has_change_return else 'NO (change must always be 0)'}\n\n"
        f"Draft the complete Mealy FSM state table as a single JSON object."
    )


def _build_repair_prompt(
    task: VendingTask,
    report: TestReport,
    previous_json: Optional[Dict[str, Any]],
) -> str:
    lines = [
        f"Your previous Mealy FSM design for {task.task_id} FAILED verification.",
        f"Diagnosed Error Category: {report.error_category.value}",
        f"Failure Summary: {report.summary}",
    ]
    if report.checker_issues:
        lines.append("State-Table Checker Issues:")
        for iss in report.checker_issues:
            lines.append(f"  - {iss}")

    if report.failing_sequence is not None:
        lines.append(f"\nFirst Failing Coin Sequence: {report.failing_sequence}")
        if report.failing_step_index is not None:
            lines.append(f"Failed at step index: {report.failing_step_index}")
        lines.append("Step-by-step trace (expected vs actual):")
        for tr in report.trace:
            lines.append(
                f"  step={tr.step_index}: state={tr.present_state}, coin={tr.coin}, "
                f"bal_before={tr.expected_balance_before} -> "
                f"EXPECTED(release={tr.expected_release}, change={tr.expected_change}, bal_after={tr.expected_balance_after}) | "
                f"ACTUAL(release={tr.actual_release}, change={tr.actual_change}, next_state={tr.actual_next_state})"
            )

    if previous_json is not None:
        lines.append("\nFix the JSON state table above and return ONLY the corrected complete JSON object.")
    else:
        lines.append("\nYour previous reply was not valid JSON matching the schema. Return ONLY the valid JSON object.")
    return "\n".join(lines)


@dataclass
class AgentRunResult:
    """Complete result of running the P13 agent (AI alone + up to 3 repair loops) on one task."""

    task: VendingTask
    run_index: int
    provider: str
    model_name: str
    model_version: str
    is_synthetic_test: bool
    initial_passed: bool
    final_passed: bool
    repair_attempts_used: int  # 0..3
    total_ai_calls: int        # 1..4
    initial_error_category: str
    final_error_category: str
    error_history: List[str]
    hand_ff_count: int
    hand_gate_count: int
    hand_max_fan_in: int
    agent_ff_count: Optional[int]
    agent_gate_count: Optional[int]
    agent_max_fan_in: Optional[int]
    final_state_table: Optional[StateTable] = None
    final_synth: Optional[SynthesizedFSM] = None
    final_report: Optional[TestReport] = None
    attempt_logs: List[AttemptLogEntry] = field(default_factory=list)


class VendingMachineFSMAgent:
    """Autonomous P13 Agent: drafts Mealy FSM, verifies against reference model, repairs <=3 times."""

    def __init__(
        self,
        provider: BaseAIProvider,
        logger: Optional[RunLogger] = None,
        max_repair_attempts: int = 3,
        artifact_dir: Optional[Path | str] = None,
    ):
        self.provider = provider
        self.logger = logger
        self.max_repair_attempts = max_repair_attempts
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None

    def run_task(self, task: VendingTask, run_index: int = 1) -> AgentRunResult:
        # Compute hand-designed baseline metrics for gate/FF comparison
        hand_table = build_hand_state_table(task)
        hand_report, hand_synth = verify_vending_design(hand_table, task, use_dont_cares=True)
        if not hand_report.passed or hand_synth is None:
            raise RuntimeError(f"Hand baseline failed verification on {task.task_id}: {hand_report.summary}")

        hand_ff = hand_synth.metrics.flip_flop_count
        hand_gates = hand_synth.metrics.gate_count
        hand_fan_in = hand_synth.metrics.max_fan_in

        messages: List[Dict[str, str]] = [{"role": "user", "content": _build_initial_prompt(task)}]

        attempt_logs: List[AttemptLogEntry] = []
        error_history: List[str] = []
        initial_passed = False
        final_passed = False
        initial_error = ErrorCategory.NONE.value
        final_error = ErrorCategory.NONE.value
        repair_used = 0

        best_table: Optional[StateTable] = None
        best_synth: Optional[SynthesizedFSM] = None
        best_report: Optional[TestReport] = None
        last_model_name = self.provider.model_name
        last_model_ver = self.provider.model_version

        for attempt_idx in range(self.max_repair_attempts + 1):
            label = "initial" if attempt_idx == 0 else f"repair_{attempt_idx}"
            if attempt_idx > 0:
                repair_used = attempt_idx

            resp: LLMResponse = self.provider.generate(
                system_prompt=SYSTEM_PROMPT,
                messages=messages,
                task=task,
                attempt_idx=attempt_idx,
            )
            last_model_name = resp.model_name
            last_model_ver = resp.model_version

            parsed = resp.parsed_json
            table: Optional[StateTable] = None
            synth: Optional[SynthesizedFSM] = None

            if parsed is None:
                report = TestReport(
                    passed=False,
                    total_sequences_tested=0,
                    total_steps_tested=0,
                    error_category=ErrorCategory.INVALID_STATE_TABLE,
                    summary="AI output did not contain a parseable JSON state table.",
                    checker_issues=["Failed to parse JSON object from AI response."],
                )
            else:
                try:
                    # Normalize required fields from task if AI omitted metadata keys
                    normalized = dict(parsed)
                    normalized.setdefault("name", f"ai_{task.task_id}")
                    normalized.setdefault("price", task.price)
                    normalized.setdefault("coins", task.coins)
                    normalized.setdefault("has_change_return", task.has_change_return)
                    table = StateTable.from_dict(normalized)
                    report, synth = verify_vending_design(table, task, use_dont_cares=True)
                except (KeyError, TypeError, ValueError) as exc:
                    report = TestReport(
                        passed=False,
                        total_sequences_tested=0,
                        total_steps_tested=0,
                        error_category=ErrorCategory.INVALID_STATE_TABLE,
                        summary=f"Malformed state-table fields: {exc}",
                        checker_issues=[str(exc)],
                    )

            ff_cnt = synth.metrics.flip_flop_count if synth else None
            gate_cnt = synth.metrics.gate_count if synth else None
            fan_in = synth.metrics.max_fan_in if synth else None

            entry = AttemptLogEntry(
                timestamp_utc=RunLogger.now_iso(),
                task_id=task.task_id,
                request_text=task.request_text,
                run_index=run_index,
                attempt_number=attempt_idx,
                attempt_label=label,
                provider=resp.provider,
                model_name=resp.model_name,
                model_version=resp.model_version,
                is_synthetic_test=resp.is_synthetic_test,
                checker_valid=not report.checker_issues,
                passed=report.passed,
                error_category=report.error_category.value,
                failure_summary=report.summary,
                failing_sequence=report.failing_sequence,
                flip_flop_count=ff_cnt,
                gate_count=gate_cnt,
                max_fan_in=fan_in,
                hand_ff_count=hand_ff,
                hand_gate_count=hand_gates,
                latency_ms=round(resp.latency_ms, 2),
            )
            attempt_logs.append(entry)
            if self.logger:
                self.logger.log_attempt(entry)

            error_history.append(report.error_category.value)
            if attempt_idx == 0:
                initial_passed = report.passed
                initial_error = report.error_category.value
            final_error = report.error_category.value
            best_table = table
            best_synth = synth
            best_report = report

            if report.passed:
                final_passed = True
                break

            if attempt_idx < self.max_repair_attempts:
                messages.append({"role": "assistant", "content": resp.raw_text})
                messages.append({"role": "user", "content": _build_repair_prompt(task, report, parsed)})

        # Optionally emit diagram artifacts on pass
        if self.artifact_dir and final_passed and best_table is not None:
            self.artifact_dir.mkdir(parents=True, exist_ok=True)
            tag = f"{task.task_id}_run{run_index}"
            (self.artifact_dir / f"{tag}_state_diagram.svg").write_text(
                generate_state_diagram_svg(best_table, title=f"{task.task_id} ({last_model_name})"),
                encoding="utf-8",
            )
            (self.artifact_dir / f"{tag}_state_table.md").write_text(
                format_state_table_markdown(best_table) + "\n\n```mermaid\n" + generate_mermaid_state_diagram(best_table) + "\n```\n",
                encoding="utf-8",
            )

        return AgentRunResult(
            task=task,
            run_index=run_index,
            provider=self.provider.provider_name,
            model_name=last_model_name,
            model_version=last_model_ver,
            is_synthetic_test=self.provider.is_synthetic_test,
            initial_passed=initial_passed,
            final_passed=final_passed,
            repair_attempts_used=repair_used,
            total_ai_calls=len(attempt_logs),
            initial_error_category=initial_error,
            final_error_category=final_error,
            error_history=error_history,
            hand_ff_count=hand_ff,
            hand_gate_count=hand_gates,
            hand_max_fan_in=hand_fan_in,
            agent_ff_count=best_synth.metrics.flip_flop_count if best_synth else None,
            agent_gate_count=best_synth.metrics.gate_count if best_synth else None,
            agent_max_fan_in=best_synth.metrics.max_fan_in if best_synth else None,
            final_state_table=best_table,
            final_synth=best_synth,
            final_report=best_report,
            attempt_logs=attempt_logs,
        )
