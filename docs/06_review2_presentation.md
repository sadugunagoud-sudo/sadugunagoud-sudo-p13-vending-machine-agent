# Review 2 Presentation (8 Slides) — Project P13: Vending Machine FSM Agent

*Formatted printable slides & PDF:* [06_review2_presentation.html](06_review2_presentation.html) | [06_review2_presentation.pdf](06_review2_presentation.pdf)  
*Format (PDF Section 3):* 10 minutes presentation + 5 minutes Q&A + Live demo of the agent, results table, and draft sections.

---

- **Slides 1–3:** Recap of Problem, 14-Paper Literature Gap & Novelty, and Closed-Loop Architecture.
- **Slide 4:** All 10 Hand-Designed Baselines (`T01`–`T10`) Verified 100% (62–363 sequences; 258–1,641 clock steps per task).
- **Slide 5:** Quine-McCluskey Don't-Care Savings Chart & Cycle-by-Cycle Mealy Waveform (`T02`: immediate `REL=1, CHG=5` on overpayment).
- **Slide 6:** Fault-Injection Validation (`F01`–`F06`): 6/6 exact root-cause classification across all 5 error modes + strict 3-repair cap enforcement.
- **Slide 7:** Live Demo Commands (`run_all.py test`, `demo-repair`, `benchmark`) & Preliminary Status.
- **Slide 8:** Automated Test Coverage (16/16 passing), Zero-Dependency Reproducibility, and Structured JSONL Logging.
