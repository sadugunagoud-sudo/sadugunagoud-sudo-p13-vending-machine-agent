# Project P13: Vending Machine FSM Agent

**Digital Electronics — Agentic AI Mini Project Programme (Team 17)**  
**Team Members:** Sadashiv Gunagoud (`1DT25EC113`), Mohammad Fayaz (`1DT25EC083`), Nandish K (`1DT25EC088`), Manoj TN (`1DT25EC081`)  
**Institution:** Dayananda Sagar Academy of Technology and Management  
**Repository:** https://github.com/sadugunagoud-sudo/sadugunagoud-sudo-p13-vending-machine-agent  

Pure-Python, HDL-free Mealy Finite-State Machine synthesis, gate-level simulation, independent reference verification, and 3-attempt diagnostic repair agent.

---

## 1. Quick Start (Zero External Dependencies)
Requires **Python 3.10+** (standard library only; no `pip install` needed).

### Interactive Presentation Website (Local + GitHub Pages)
- **Local Interactive Dashboard:** Double-click `start_website.bat` (or run `python3 web_app.py`) to open `http://127.0.0.1:8765`, featuring live unit test execution, baseline verification, 3-attempt fault-repair demos, live Gemini agent runs, interactive gate simulation, and submission PDFs.
- **GitHub Pages (Static Web Version):** Opening root `index.html` via GitHub Pages (`https://sadugunagoud-sudo.github.io/sadugunagoud-sudo-p13-vending-machine-agent/`) runs the interactive gate simulator, 50 fault-repair traces, 30/30 Gemini benchmark data, diagrams, and documents directly in the browser. (Rebuild root `index.html` after data updates with `python3 web_app.py --build-pages`.)

### Command-Line Interface
```powershell
cd C:\Users\sadashiv\.gemini\antigravity\scratch\p13_vending_machine_agent

# 1. Run all 23 automated unit tests
python3 run_all.py test

# 2. Verify all 10 hand-designed baselines, QM gate counts & fault-injection self-tests
python3 run_all.py verify-baselines

# 3. Run an offline deterministic repair demonstration (all 5 P13 error modes supported)
python3 run_all.py demo-repair --task T01 --fault overpayment_mishandled
python3 run_all.py demo-repair --task T02 --fault output_one_clock_late

# 4. Run live AI benchmark (10 tasks x 3 runs = 30 trials) using Instructor AI API
$env:GEMINI_API_KEY="<your-api-key>"
python3 run_all.py benchmark --provider gemini --model gemini-2.5-flash --runs 3

# 5. Rebuild IEEE conference paper PDF and review slide decks
python3 -m src.build_docs
```

*(Supported AI providers via `--provider`: `gemini`, `openai` [or any OpenAI-compatible `--base-url`], `anthropic`, `ollama`.)*

---

## 2. Repository Structure
| Path | Purpose |
| --- | --- |
| `tasks/task_set_p13.json` | Fixed 10-task benchmark (`T01`–`T10`: prices 15/20, coins {5,10}/{10,20}/{0,5,10}, with/without change return) |
| `src/simulator.py` | Gate-level Python simulator (AND, OR, NOT, NAND, NOR, XOR, XNOR, BUF + D/JK/T flip-flops) & netlist DAG validator |
| `src/minimizer.py` | Exact Quine-McCluskey minimizer with don't-care optimization & exact minimum cover |
| `src/circuit_builder.py` | Synthesizes any valid Mealy `StateTable` into a minimized D-FF + logic-gate `Netlist` |
| `src/reference_model.py` | **Hand-written** arithmetic reference oracle (`VendingReferenceModel`, zero AI logic) |
| `src/coin_generator.py` | Exhaustive coin-sequence generator up to length 5 (`62` for 2-coin, `363` for 3-input) |
| `src/state_table_checker.py` | Static checker detecting missing transitions, invalid states, and output errors |
| `src/tester.py` | Independent tester verifying state tables + gate simulator vs. reference model and classifying 5 fault classes |
| `src/hand_designs.py` | Hand-crafted canonical Mealy baselines for `T01`–`T10` |
| `src/diagram.py` | Generates Markdown tables, Mermaid diagrams, pure-SVG state diagrams, waveforms & charts |
| `src/llm_client.py` | Multi-provider AI Model API client + deterministic fault-injection test harness |
| `src/agent.py` | Autonomous P13 agent with bounded 3-attempt diagnostic repair loop |
| `src/logger.py` | JSONL audit logger recording model name, version, attempts, gate/FF counts, and traces |
| `src/run_experiments.py` | Fixed-protocol runner for baselines, fault-injection validation, and 3-run live AI benchmarks |
| `src/build_docs.py` | Generates IEEE paper PDF, Review 1/2/Final presentation PDFs, and 1-page problem statement PDF |
| `tests/` | 23 automated unit tests (`unittest`) |
| `index.html` | Self-contained static interactive dashboard for GitHub Pages (synced with `web/index.html`) |
| `results/` | Verified baseline CSV/JSON summaries, fault-injection report, and SVG diagrams/waveforms |
| `docs/` | All programme deliverables (problem statement, 14-paper literature table, slides, AI declaration, contributions) |
| `paper/` | IEEE Conference Paper (`ieee_conference_paper.tex`, `references.bib`, `P13_IEEE_Conference_Paper.pdf`) |

---

## 3. Programme Rules & Verification Integrity
- **Independent Checking:** `src/reference_model.py` and `src/tester.py` are written strictly by hand without AI grading itself.
- **Fixed Protocol:** `tasks/task_set_p13.json` is locked prior to testing; every task runs 3 independent times with max 3 repair attempts.
- **Honest Reporting:** Synthetic fault-injection validation (`results/fault_injection_results.json`) is explicitly tagged `is_synthetic_test=True` and never mixed with live LLM evaluation results.
