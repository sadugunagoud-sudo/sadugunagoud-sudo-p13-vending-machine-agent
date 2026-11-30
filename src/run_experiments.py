"""Fixed-Protocol Experiment & Baseline Verification Runner for P13."""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from .agent import AgentRunResult, VendingMachineFSMAgent
from .circuit_builder import build_gate_level_fsm
from .diagram import (
    format_state_table_markdown,
    generate_gate_comparison_chart_svg,
    generate_mermaid_state_diagram,
    generate_state_diagram_svg,
    generate_waveform_svg,
)
from .fault_benchmark import run_fault_injection_validation
from .hand_designs import build_hand_state_table, load_task_set
from .llm_client import create_provider
from .logger import RunLogger
from .models import StepTrace
from .reference_model import VendingReferenceModel
from .tester import verify_vending_design


def run_hand_baseline_verification(project_root: Path) -> List[Dict[str, Any]]:
    """Verify all 10 hand-crafted baselines, compare QM with vs without don't-cares, and generate figures."""
    tasks = load_task_set(project_root / "tasks" / "task_set_p13.json")
    results_dir = project_root / "results"
    figures_dir = results_dir / "figures"
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    rows: List[Dict[str, Any]] = []
    evidence_md_parts: List[str] = [
        "# P13 Verification Evidence & Hand-Design Baselines",
        "",
        "Generated directly from `src/hand_designs.py`, `src/minimizer.py`, `src/simulator.py`, and `src/tester.py`.",
        "",
        "## 1. Summary Table Across All 10 Benchmark Tasks",
        "",
        "| Task | Price | Coins | Change | States | FFs | Gates (w/ DC) | Gates (no DC) | Max Fan-In | Depth | Sequences Tested | Result |",
        "| --- | ---: | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]

    detailed_sections: List[str] = []

    for task in tasks:
        table = build_hand_state_table(task)
        report_dc, synth_dc = verify_vending_design(table, task, use_dont_cares=True)
        report_nodc, synth_nodc = verify_vending_design(table, task, use_dont_cares=False)

        if not (report_dc.passed and report_nodc.passed and synth_dc and synth_nodc):
            raise RuntimeError(f"Hand baseline failed on {task.task_id}: {report_dc.summary}")

        # Emit SVG state diagram
        svg_diagram = generate_state_diagram_svg(table, title=f"{task.task_id}: {task.title}")
        (figures_dir / f"{task.task_id}_state_diagram.svg").write_text(svg_diagram, encoding="utf-8")

        # Emit sample simulation timing waveform SVG for a representative sequence including overpayment
        c_low = min(c for c in task.coins if c > 0)
        c_high = max(task.coins)
        sample_seq = [c_low, c_high, c_high, c_high, c_low]
        ref = VendingReferenceModel(task.price, task.coins, task.has_change_return)
        ref_trace = ref.run_sequence(sample_seq)
        from .circuit_builder import simulate_synthesized_sequence
        sim_trace = simulate_synthesized_sequence(synth_dc, sample_seq)
        wave_steps = [
            StepTrace(
                step_index=i,
                coin=r.coin,
                present_state=g[0],
                expected_balance_before=r.balance_before,
                expected_release=r.release,
                actual_release=g[1],
                expected_change=r.change,
                actual_change=g[2],
                expected_balance_after=r.balance_after,
                actual_next_state=g[3],
            )
            for i, (r, g) in enumerate(zip(ref_trace, sim_trace))
        ]
        if task.task_id in ("T01", "T02", "T06", "T10"):
            wave_svg = generate_waveform_svg(wave_steps, title=f"{task.task_id} Timing Waveform: seq={sample_seq}")
            (figures_dir / f"{task.task_id}_waveform.svg").write_text(wave_svg, encoding="utf-8")

        m_dc = synth_dc.metrics
        m_nodc = synth_nodc.metrics
        row = {
            "task_id": task.task_id,
            "title": task.title,
            "price": task.price,
            "coins": task.coins,
            "has_change": task.has_change_return,
            "num_states": len(table.states),
            "flip_flops": m_dc.flip_flop_count,
            "gates_with_dc": m_dc.gate_count,
            "gates_no_dc": m_nodc.gate_count,
            "gate_breakdown_with_dc": m_dc.gate_breakdown,
            "total_inputs_with_dc": m_dc.total_gate_inputs,
            "total_inputs_no_dc": m_nodc.total_gate_inputs,
            "max_fan_in": m_dc.max_fan_in,
            "depth": m_dc.combinational_depth,
            "sequences_tested": report_dc.total_sequences_tested,
            "steps_tested": report_dc.total_steps_tested,
            "passed": report_dc.passed,
            "equations_with_dc": {k: v.expression for k, v in synth_dc.equations.items()},
            "equations_no_dc": {k: v.expression for k, v in synth_nodc.equations.items()},
            "state_encoding": synth_dc.netlist.metadata["state_encoding"],
            "coin_encoding": synth_dc.netlist.metadata["coin_encoding"],
        }
        rows.append(row)

        evidence_md_parts.append(
            f"| {task.task_id} | {task.price} | {task.coins} | {'Yes' if task.has_change_return else 'No'} | "
            f"{len(table.states)} | {m_dc.flip_flop_count} | {m_dc.gate_count} | {m_nodc.gate_count} | "
            f"{m_dc.max_fan_in} | {m_dc.combinational_depth} | {report_dc.total_sequences_tested} | PASS |"
        )

        eq_lines = "\n".join(f"- `{k} = {v}`" for k, v in row["equations_with_dc"].items())
        detailed_sections.extend(
            [
                f"### {task.task_id}: {task.title}",
                "",
                f"- **Request:** {task.request_text}",
                f"- **State Encoding:** `{row['state_encoding']}` | **Coin Encoding:** `{row['coin_encoding']}`",
                f"- **Verification:** {report_dc.summary}",
                f"- **Cost (w/ Don't-Cares):** {m_dc.flip_flop_count} DFFs, {m_dc.gate_count} gates ({m_dc.gate_breakdown}), "
                f"{m_dc.total_gate_inputs} gate inputs, max fan-in {m_dc.max_fan_in}, depth {m_dc.combinational_depth}",
                f"- **Cost (no Don't-Cares):** {m_nodc.gate_count} gates, {m_nodc.total_gate_inputs} gate inputs",
                "",
                format_state_table_markdown(table),
                "",
                "**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**",
                eq_lines,
                "",
                f"![{task.task_id} State Diagram](figures/{task.task_id}_state_diagram.svg)",
                "",
            ]
        )

    # Save JSON and CSV summaries
    (results_dir / "hand_baseline_summary.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    with (results_dir / "hand_baseline_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        fieldnames = [
            "task_id", "title", "price", "coins", "has_change", "num_states",
            "flip_flops", "gates_with_dc", "gates_no_dc", "total_inputs_with_dc",
            "total_inputs_no_dc", "max_fan_in", "depth", "sequences_tested", "steps_tested", "passed"
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r[k] for k in fieldnames})

    # Generate gate comparison chart
    chart_svg = generate_gate_comparison_chart_svg(rows)
    (figures_dir / "gate_count_comparison.svg").write_text(chart_svg, encoding="utf-8")

    # Also run fault injection validation and embed into evidence report
    fault_summary = run_fault_injection_validation(results_dir, project_root / "logs" / "fault_validation")

    evidence_md_parts.extend([
        "",
        "## 2. Quine-McCluskey Optimization Chart",
        "",
        "![Gate Count Comparison](figures/gate_count_comparison.svg)",
        "",
        "## 3. Fault-Injection & Repair-Loop Validation (Software Self-Test)",
        "",
        "| Case | Task | Seeded Fault | Diagnosed Initial Error | Match | Repairs Used | Final Pass | Expected |",
        "| --- | --- | --- | --- | :---: | ---: | :---: | :---: |",
    ])
    for c in fault_summary["cases"]:
        evidence_md_parts.append(
            f"| {c['case_id']} | {c['task_id']} | `{c['injected_fault']}` | `{c['diagnosed_initial_error']}` | "
            f"{'YES' if c['diagnosis_exact_match'] else 'NO'} | {c['repair_attempts_used']} | "
            f"{'PASS' if c['final_passed'] else 'FAIL'} | {'PASS' if c['expected_final_passed'] else 'FAIL'} |"
        )
    evidence_md_parts.extend(["", "## 4. Detailed Per-Task State Tables, Equations & State Diagrams", ""])
    evidence_md_parts.extend(detailed_sections)

    (results_dir / "verification_evidence.md").write_text("\n".join(evidence_md_parts), encoding="utf-8")
    return rows


def run_live_experiments(
    project_root: Path,
    provider_name: str,
    model_name: str | None,
    runs_per_task: int = 3,
    api_key: str | None = None,
    base_url: str | None = None,
) -> Dict[str, Any]:
    """Run the full fixed protocol (AI alone vs Full Agent, N runs per task) against a real AI Model API."""
    provider = create_provider(provider_name, model_name=model_name, api_key=api_key, base_url=base_url)
    tasks = load_task_set(project_root / "tasks" / "task_set_p13.json")
    out_dir = project_root / "results" / "live_experiments"
    fig_dir = out_dir / "figures"
    log_dir = project_root / "logs" / f"live_{provider.provider_name}_{provider.model_name.replace('/', '_')}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    logger = RunLogger(log_dir)
    agent = VendingMachineFSMAgent(
        provider=provider,
        logger=logger,
        max_repair_attempts=3,
        artifact_dir=fig_dir,
    )

    run_records: List[Dict[str, Any]] = []
    error_counts: Dict[str, int] = {}
    total_planned = len(tasks) * runs_per_task
    idx_counter = 0

    for task in tasks:
        for run_idx in range(1, runs_per_task + 1):
            idx_counter += 1
            print(f"[{idx_counter}/{total_planned}] Running {task.task_id} (run {run_idx}/{runs_per_task})...", flush=True)
            res: AgentRunResult = agent.run_task(task, run_index=run_idx)
            print(
                f"   -> AI Alone: {'PASS' if res.initial_passed else 'FAIL'} | "
                f"Full Agent: {'PASS' if res.final_passed else 'FAIL'} "
                f"(repairs={res.repair_attempts_used}, err={res.initial_error_category})",
                flush=True,
            )
            time.sleep(1.5)
            if not res.initial_passed:
                error_counts[res.initial_error_category] = error_counts.get(res.initial_error_category, 0) + 1
            run_records.append(
                {
                    "task_id": task.task_id,
                    "run_index": run_idx,
                    "provider": res.provider,
                    "model_name": res.model_name,
                    "model_version": res.model_version,
                    "initial_passed": res.initial_passed,
                    "final_passed": res.final_passed,
                    "repair_attempts_used": res.repair_attempts_used,
                    "total_ai_calls": res.total_ai_calls,
                    "initial_error": res.initial_error_category,
                    "final_error": res.final_error_category,
                    "hand_ff": res.hand_ff_count,
                    "hand_gates": res.hand_gate_count,
                    "agent_ff": res.agent_ff_count,
                    "agent_gates": res.agent_gate_count,
                }
            )

    total_runs = len(run_records)
    init_passes = sum(1 for r in run_records if r["initial_passed"])
    final_passes = sum(1 for r in run_records if r["final_passed"])

    summary = {
        "provider": provider.provider_name,
        "model_name": provider.model_name,
        "runs_per_task": runs_per_task,
        "total_runs": total_runs,
        "ai_alone_pass_count": init_passes,
        "ai_alone_pass_rate_pct": round(100.0 * init_passes / max(total_runs, 1), 2),
        "full_agent_pass_count": final_passes,
        "full_agent_pass_rate_pct": round(100.0 * final_passes / max(total_runs, 1), 2),
        "initial_error_breakdown": error_counts,
        "runs": run_records,
    }
    (out_dir / "live_results_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write Markdown summary table ready to drop into report/paper
    md_lines = [
        f"# Live Experiment Results ({provider.provider_name} / {provider.model_name})",
        "",
        f"- **Total runs:** {total_runs} ({len(tasks)} tasks x {runs_per_task} runs)",
        f"- **AI Alone (1st attempt) Pass Rate:** {init_passes}/{total_runs} ({summary['ai_alone_pass_rate_pct']}%)",
        f"- **Full Agent (<=3 repairs) Pass Rate:** {final_passes}/{total_runs} ({summary['full_agent_pass_rate_pct']}%)",
        "",
        "| Task | Run | AI Alone | Full Agent | Repairs Used | Initial Error | Agent FF / Gates | Hand FF / Gates |",
        "| --- | ---: | :---: | :---: | ---: | --- | --- | --- |",
    ]
    for r in run_records:
        md_lines.append(
            f"| {r['task_id']} | {r['run_index']} | {'PASS' if r['initial_passed'] else 'FAIL'} | "
            f"{'PASS' if r['final_passed'] else 'FAIL'} | {r['repair_attempts_used']} | "
            f"`{r['initial_error']}` | {r['agent_ff']} / {r['agent_gates']} | {r['hand_ff']} / {r['hand_gates']} |"
        )
    (out_dir / "live_results_table.md").write_text("\n".join(md_lines), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="P13 Vending Machine FSM Experiment Runner")
    sub = parser.add_subparsers(dest="mode", required=True)

    sub.add_parser("baseline", help="Verify all 10 hand baselines, QM costs, and fault-injection suite")

    live_p = sub.add_parser("live", help="Run fixed-protocol AI alone vs Full Agent benchmark via AI API")
    live_p.add_argument("--provider", required=True, choices=["gemini", "openai", "anthropic", "ollama"])
    live_p.add_argument("--model", default=None, help="Model name/version")
    live_p.add_argument("--runs", type=int, default=3, help="Runs per task (default: 3 per Rule 5)")
    live_p.add_argument("--api-key", default=None, help="Optional API key (otherwise read from env)")
    live_p.add_argument("--base-url", default=None, help="Optional OpenAI-compatible or Ollama base URL")

    args = parser.parse_args()
    project_root = Path(__file__).resolve().parent.parent

    if args.mode == "baseline":
        rows = run_hand_baseline_verification(project_root)
        print(f"Verified {len(rows)} hand baselines and generated evidence in results/.")
    elif args.mode == "live":
        summary = run_live_experiments(
            project_root=project_root,
            provider_name=args.provider,
            model_name=args.model,
            runs_per_task=args.runs,
            api_key=args.api_key,
            base_url=args.base_url,
        )
        print(
            f"Completed {summary['total_runs']} runs: "
            f"AI Alone={summary['ai_alone_pass_rate_pct']}%, "
            f"Full Agent={summary['full_agent_pass_rate_pct']}%"
        )


if __name__ == "__main__":
    main()
