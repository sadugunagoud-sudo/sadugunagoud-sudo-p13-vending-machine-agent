# Review 1 Presentation (5 Slides) — Project P13: Vending Machine FSM Agent

**Team 17:** Sadashiv Gunagoud (`1DT25EC113`), Mohammad Fayaz (`1DT25EC083`), Nandish K (`1DT25EC088`), Manoj TN (`1DT25EC081`)  
*Formatted printable slides & PDF:* [05_review1_presentation.html](05_review1_presentation.html) | [05_review1_presentation.pdf](05_review1_presentation.pdf)  
*Format (PDF Section 3):* 10 minutes presentation (5 slides) + 5 minutes Q&A.

---

## Slide 1: P13 Vending Machine FSM Agent — Problem, Goal & Team Contributions
- Coin vending controllers are classic **Mealy FSMs** where outputs (`release`, `change`) depend on accumulated balance state and incoming coin input.
- Goal: Build an AI agent in pure Python (no HDL) that turns plain-English requests into verified gate-level circuits, repairing errors in $\le 3$ attempts.
- Targets all 5 classic vending FSM errors: wrong total release, missing reset after release, overpayment mishandling, output one clock late (Moore delay), and missing transitions.
- **Team 17 (25% Each):**
  - **Sadashiv Gunagoud (`1DT25EC113`):** Gate-Level Simulator, Hand Reference Oracle, Exhaustive Tester & Completeness Checker
  - **Mohammad Fayaz (`1DT25EC083`):** Quine-McCluskey Minimizer, Circuit Builder, 10 Hand Baselines & Task Suite
  - **Nandish K (`1DT25EC088`):** Diagnostic Repair Agent, Multi-Provider LLM Client, Fault-Injection Suite & Benchmarking
  - **Manoj TN (`1DT25EC081`):** Interactive Web Dashboard, SVG Diagrams/Waveforms, 14-Paper Survey, IEEE Paper & Slides

## Slide 2: Literature Gap (14 Prior Works) & Project Novelty
- RTL generators (`Chip-Chat`, `VeriGen`, `RTLCoder`) & benchmarks (`VerilogEval`, `RTLLM`, `LLM-FSM`) require Verilog/EDA toolchains inaccessible to pre-HDL students.
- Repair agents (`AutoChip`, `RTLFixer`, `VerilogCoder`) use raw HDL logs or sampled checks; `AssertLLM`/`VeriAssist` let AI write checks.
- **P13 Novelty:** Pure-Python gate-level Mealy synthesis via Quine-McCluskey with don't-care cost analysis, verified exhaustively against a strictly hand-written arithmetic reference model (`<=5` coins) with 5-category trace feedback.

## Slide 3: System Architecture & Independent Verification
- Flow: `Request -> AI Model API -> State-Table Checker -> QM Circuit Builder -> Python Gate Simulator -> Independent Tester vs Reference Model -> (<=3 Repairs) -> Cost & Diagram Report`.
- `src/reference_model.py` and `src/tester.py` are written strictly by hand so AI never marks its own work.

## Slide 4: Baseline Correctness (Verified Hand Reference & T01)
- Canonical `T01` (Price 15, Coins `{5, 10}`, No Change): 3 states (`S0, S5, S10`), 2 DFFs.
- Quine-McCluskey with unused-state `11` don't-care yields `REL = Q1 | (Q0 & X0)` (9 gates / 17 inputs vs. 10 gates / 21 inputs without don't-cares).
- Verified across all 62 coin sequences (258 clock steps): **PASS**.

## Slide 5: Fixed 10-Task Protocol, Metrics & Timeline Plan
- Pre-registered `T01`–`T10`: Prices `{15, 20}`, Coins `{5, 10}`, `{10, 20}`, `{0, 5, 10}`, 5 without and 5 with change return (extension).
- 3 independent runs per task (30 runs total), comparing **AI Alone** vs **Full Agent** vs **Hand Baselines**.
- Metrics: Pass@1, repaired pass rate, mean repair iterations, FF/gate counts, fan-in, and 5-category error distribution.
