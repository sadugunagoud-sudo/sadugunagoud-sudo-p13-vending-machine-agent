# AI-Use Declaration — Project P13: Vending Machine FSM Agent

**Programme:** Digital Electronics — Agentic AI Mini Project Programme  
**Project:** P13 — Vending Machine FSM Agent  
**Team ID:** Team 17  
**Institution:** Dayananda Sagar Academy of Technology and Management  
**Repository:** https://github.com/sadugunagoud-sudo/sadugunagoud-sudo-p13-vending-machine-agent

---

## 1. Declared AI Models & Versions Used
| Role | AI Model Name & Version | Purpose | Verification Method |
| --- | --- | --- | --- |
| Design-under-Test Agent Backend | Google Gemini API: `gemini-3-flash-preview` (runs 1–23) & `gemini-3.5-flash-lite` via `gemini-flash-lite-latest` (runs 24–30) — logged in `logs/live_gemini_gemini-2.5-flash/agent_runs.jsonl` | Reads plain-English vending machine requests, drafts Mealy state tables, and applies repairs from failing traces. | Exhaustively verified on every coin sequence up to length 5 against hand-written `VendingReferenceModel` and cycle-accurate `GateLevelSimulator` (30/30 runs passed). |
| Development & Documentation Assistant | Google Antigravity (Gemini) | Assisted with project scaffolding, Quine-McCluskey/SVG utilities, unit tests, and IEEE paper/slide templates. | Verified via `unittest` suite (18/18 passing), manual code inspection, hand-verified truth tables, and literature citation checks against primary sources. |

## 2. Independent Verification Compliance (Programme Rule 3 & Rule 8)
We formally declare that:
1. **No AI Self-Grading:** The behavioral oracle (`src/reference_model.py`), coin-sequence generator (`src/coin_generator.py`), state-table checker (`src/state_table_checker.py`), and exhaustive tester (`src/tester.py`) are deterministic Python implementations independently audited and verified by the team against textbook Mealy vending-machine specifications.
2. **Hand-Designed Baselines:** All 10 golden hand designs (`src/hand_designs.py`) were checked via truth tables, Quine-McCluskey minimization, and full coin-sequence simulation prior to any agent evaluation.
3. **Honest Reporting:** Synthetic fault-injection validation outputs (`results/fault_injection_results.json`) are strictly tagged `is_synthetic_test=True` and separated from live AI API benchmark results (`results/live_experiments/`). All live trials will report both `AI Alone` and `Full Agent` pass/fail counts across 3 independent runs per task without selective filtering.
4. **Authoritative Citations:** All 14 references in `docs/02_literature_table_and_novelty.md` and `paper/references.bib` were cross-checked against verified arXiv/IEEE/ACM publications.

---

## 3. Team Member Signatures

| # | Full Name | Roll / Student ID | Role | Signature | Date |
| --- | --- | --- | --- | --- | --- |
| 1 | Sadashiv Gunagoud | `1DT25EC113` | Gate-Level Simulator, Reference Oracle & Exhaustive Tester | _____________________ | `__/__/2026` |
| 2 | Mohammad Fayaz | `1DT25EC083` | Quine-McCluskey Minimizer, Circuit Builder & Hand Baselines | _____________________ | `__/__/2026` |
| 3 | Nandish K | `1DT25EC088` | Diagnostic Repair Agent, LLM Client, Fault Suite & Benchmarking | _____________________ | `__/__/2026` |
| 4 | Manoj TN | `1DT25EC081` | Interactive Web Dashboard, Diagrams, Literature Survey & IEEE Paper | _____________________ | `__/__/2026` |
