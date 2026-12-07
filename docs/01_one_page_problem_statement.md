# One-Page Problem Statement — Project P13: Vending Machine FSM Agent

**Programme:** Digital Electronics — Agentic AI Mini Project Programme  
**Project ID & Title:** P13 — Vending Machine FSM Agent  
**Team:** Team 17 — Sadashiv Gunagoud (`1DT25EC113`), Mohammad Fayaz (`1DT25EC083`), Nandish K (`1DT25EC088`), Manoj TN (`1DT25EC081`)  
**College:** Dayananda Sagar Academy of Technology and Management  
**Block Type:** Finite-State Machine (Mealy Sequential Logic)  
**Implementation Stack:** Pure Python + Gate-Level Sequential Simulator + Quine-McCluskey Minimizer (No HDL/Verilog required)

---

## 1. Problem Statement
A coin-operated vending machine is a canonical Mealy finite-state machine (FSM) whose dispense (`release`) and excess `change` outputs depend on both the accumulated state (prior balance) and the current coin input. Translating plain-English specifications (varying prices, coin denominations, and change-return rules) into a bug-free digital circuit is error-prone when left to one-shot generative AI: models routinely release items at the wrong total, fail to reset to `S0` after dispensing, mishandle overpayment, omit transitions, or insert a Moore-style one-clock output delay.

This project develops an autonomous **Vending Machine FSM Agent** that converts a natural-language specification into a verified gate-level Mealy circuit without requiring Verilog or VHDL. The agent pairs an AI Model API with an independently hand-written Python reference model, a state-table completeness checker, an exact Quine-McCluskey minimizer, a cycle-accurate gate-level Python simulator, and an exhaustive coin-sequence tester inside a bounded 3-attempt diagnostic repair loop.

## 2. Objectives
1. Generate a Mealy state diagram and complete state transition table from a plain-English request.
2. Handle all coin sequences up to length 5, including exact payment, overpayment, and change-return extensions.
3. Verify every candidate design (both state table and synthesized gate-level netlist) independently against a hand-written Python reference model.
4. Automatically diagnose failures by category and feed the first failing coin sequence and step trace back to the AI within a strict cap of 3 repair attempts.
5. Synthesize minimized D-flip-flop + combinational gate netlists via Quine-McCluskey minimization and report flip-flop count, gate count, and max fan-in against hand-crafted baselines.

## 3. System Architecture & Verification Loop
```text
Plain-English Request (Price, Coins, Change Return)
   │
   ▼
[AI Model API] ──(1st attempt = AI Alone baseline)──► Mealy State Table + State Diagram
   │                                                          │
   │                                                          ▼
   │                                              [State-Table Checker] (missing transitions, schema)
   │                                                          │
   │                                                          ▼
   │                                              [Circuit Builder + Quine-McCluskey]
   │                                                          │ (D-FFs + AND/OR/NOT netlist)
   │                                                          ▼
   │                                              [Python Gate-Level Simulator]
   │                                                          │
   │                                                          ▼
   └──◄──(Repair <=3x: failing seq + trace + category)── [Independent Tester vs Hand Reference Model]
                                                              │ (All <=5-coin sequences pass)
                                                              ▼
                                                  Verified Circuit + Cost Report + Run Log
```

## 4. Fixed Experimental Protocol & Evaluation Metrics
- **Task Set (Fixed Prior to Testing):** 10 variations spanning prices `{15, 20}`, coin pairs `{5, 10}` and `{10, 20}`, explicit idle `0`-coin hold variants, and both without and with change return (extension).
- **Repeated Trials:** Each task is executed 3 independent times comparing **AI Alone (Attempt 0)** against **Full Agent ($\le 3$ repairs)** and **Hand-Designed Baselines**.
- **Metrics:** First-attempt pass rate, post-repair pass rate, average repair iterations, flip-flop count, gate count (with vs. without don't-cares), max fan-in, combinational depth, and error-taxonomy frequency.
