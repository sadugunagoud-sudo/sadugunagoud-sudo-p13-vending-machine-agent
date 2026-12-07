# Individual Contribution Statement — Project P13: Vending Machine FSM Agent

**Programme:** Digital Electronics — Agentic AI Mini Project Programme  
**Project:** P13 — Vending Machine FSM Agent  
**Team:** Team 17 — Dayananda Sagar Academy of Technology and Management  
**Repository:** https://github.com/sadugunagoud-sudo/sadugunagoud-sudo-p13-vending-machine-agent  
**Submission Milestone:** Final Review (4 Marks — Individual Contribution Rubric)

---

## Team Contribution Matrix

| Member | Primary Modules & Deliverables Owned | Verification & Viva Responsibilities | Contribution Share |
| --- | --- | --- | :---: |
| **Sadashiv Gunagoud (`1DT25EC113`)** | `src/simulator.py`, `src/reference_model.py`, `src/coin_generator.py`, `src/tester.py`, `src/state_table_checker.py`, `tests/test_simulator.py`, `tests/test_reference_and_tester.py` | Hand-wrote and validated the arithmetic oracle, cycle-accurate Mealy gate-level simulator, netlist DAG validator, completeness checker, and 5-class error taxonomy classifier. Explains Mealy vs. Moore timing and independent verification coverage in reviews and viva. | 25% |
| **Mohammad Fayaz (`1DT25EC083`)** | `src/minimizer.py`, `src/circuit_builder.py`, `src/hand_designs.py`, `tasks/task_set_p13.json`, `tests/test_minimizer.py`, `tests/test_circuit_builder.py` | Implemented exact Quine-McCluskey minimization with don't-cares, gate-level DFF synthesis, all 10 canonical hand-designed Mealy baselines (`T01`–`T10`), and the pre-registered 10-task benchmark suite. Explains K-map/QM gate savings and unused-state don't-care tradeoffs in viva. | 25% |
| **Nandish K (`1DT25EC088`)** | `src/llm_client.py`, `src/agent.py`, `src/logger.py`, `src/fault_benchmark.py`, `src/run_experiments.py`, `run_all.py`, `tests/test_agent_repair_loop.py` | Built and validated the multi-provider AI Model API client, bounded 3-attempt diagnostic repair loop, deterministic fault-injection suite (`F01`–`F06`), 30-trial Gemini benchmark pipeline, CLI runner, and JSONL audit logger. Runs live CLI demos and explains repair-loop convergence in viva. | 25% |
| **Manoj TN (`1DT25EC081`)** | `web_app.py`, `web/index.html`, `index.html`, `src/diagram.py`, `src/build_docs.py`, `tests/test_web_app.py`, `docs/01..10`, `paper/ieee_conference_paper.tex`, `paper/references.bib` | Developed the interactive local & GitHub Pages web dashboard, SVG state-diagram/waveform/chart generators, automated HTML/PDF builder, 14-paper literature review & novelty analysis, IEEE paper, and review presentations. Explains literature gaps, waveform evidence, and web simulator in viva. | 25% |

---

## Member Sign-Off

- **Sadashiv Gunagoud (`1DT25EC113`) Signature:** _______________________  Date: `__/__/2026`
- **Mohammad Fayaz (`1DT25EC083`) Signature:** _______________________  Date: `__/__/2026`
- **Nandish K (`1DT25EC088`) Signature:** _______________________  Date: `__/__/2026`
- **Manoj TN (`1DT25EC081`) Signature:** _______________________  Date: `__/__/2026`
