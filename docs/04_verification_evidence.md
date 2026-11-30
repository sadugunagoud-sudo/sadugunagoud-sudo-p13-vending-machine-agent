# Verification Evidence Pack — Project P13: Vending Machine FSM Agent

**Checklist Item:** *Verification evidence (tester output, truth tables or simulation screenshots)*

This document links directly to the machine-verified outputs produced by `run_all.py test` and `run_all.py verify-baselines`:

1. **Automated Unit Test Suite (`16/16` tests passing):** Verified simulator gates & D/JK/T flip-flops, Mealy timing semantics, DAG & floating-pin checks, exact Quine-McCluskey minimization, arithmetic reference oracle, coin-sequence counts (`62` and `363`), all 10 hand baselines, all 5 fault diagnoses, and the 3-attempt repair loop cap.
2. **Full Baseline & Truth-Table Verification Report:** [results/verification_evidence.md](../results/verification_evidence.md)
3. **Structured Machine Summaries:**
   - [results/hand_baseline_summary.json](../results/hand_baseline_summary.json)
   - [results/hand_baseline_summary.csv](../results/hand_baseline_summary.csv)
   - [results/fault_injection_results.json](../results/fault_injection_results.json)
4. **Visual State Diagrams & Timing Waveforms (`results/figures/`):**
   - State diagrams for all 10 tasks: `T01_state_diagram.svg` through `T10_state_diagram.svg`
   - Cycle-by-cycle timing waveforms (showing clock, coin bus, state transitions, immediate Mealy `REL`, and `CHG` return): `T01_waveform.svg`, `T02_waveform.svg`, `T06_waveform.svg`, `T10_waveform.svg`
   - Quine-McCluskey Gate Count Chart: [results/figures/gate_count_comparison.svg](../results/figures/gate_count_comparison.svg)
5. **Run Logs (`logs/`):**
   - Deterministic fault-injection validation log: [logs/fault_validation/agent_runs.jsonl](../logs/fault_validation/agent_runs.jsonl)
   - Live AI API logs are written to `logs/live_<provider>_<model>/agent_runs.jsonl` when `run_all.py benchmark` is executed.
