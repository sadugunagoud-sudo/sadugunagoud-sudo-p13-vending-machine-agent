# Fixed Task Set & Metrics Plan — Project P13 (Vending Machine FSM Agent)

**Document Purpose:** Timeline Phase 2 Deliverable (Section 2 & Section 5 — Fixed Protocol)  
**Rule Compliance:** Task set and metrics are fixed **before** AI testing; every request is executed **3 independent times**; both **AI Alone (Attempt 0)** and **Full Agent (up to 3 repair attempts)** are compared against **Hand-Designed Baselines**.

---

## 1. Fixed 10-Task Benchmark Suite (`tasks/task_set_p13.json`)

| Task ID | Item Price | Accepted Coins | Change Return (Extension) | Idle `0` Input | Minimal States | Required FFs | Total Sequences ($\le 5$ coins) |
| --- | ---: | --- | :---: | :---: | ---: | ---: | ---: |
| **T01** | 15 | `{5, 10}` | No | No | 3 (`S0, S5, S10`) | 2 | 62 |
| **T02** | 15 | `{5, 10}` | Yes | No | 3 (`S0, S5, S10`) | 2 | 62 |
| **T03** | 20 | `{5, 10}` | No | No | 4 (`S0, S5, S10, S15`) | 2 | 62 |
| **T04** | 20 | `{5, 10}` | Yes | No | 4 (`S0, S5, S10, S15`) | 2 | 62 |
| **T05** | 15 | `{10, 20}` | No | No | 2 (`S0, S10`) | 1 | 62 |
| **T06** | 15 | `{10, 20}` | Yes | No | 2 (`S0, S10`) | 1 | 62 |
| **T07** | 20 | `{10, 20}` | No | No | 2 (`S0, S10`) | 1 | 62 |
| **T08** | 20 | `{10, 20}` | Yes | No | 2 (`S0, S10`) | 1 | 62 |
| **T09** | 15 | `{0, 5, 10}` | No | Yes | 3 (`S0, S5, S10`) | 2 | 363 |
| **T10** | 20 | `{0, 5, 10}` | Yes | Yes | 4 (`S0, S5, S10, S15`) | 2 | 363 |

* **Combinational Test Depth:** For 2-coin alphabets, $\sum_{k=1}^{5} 2^k = 62$ sequences ($248$ total coin clock cycles per run). For 3-input alphabets with idle `0`, $\sum_{k=1}^{5} 3^k = 363$ sequences ($1,629$ total coin clock cycles per run).
* **Overpayment Coverage:** Every task contains reachable coin sequences whose cumulative balance strictly exceeds `price` (e.g., `10+10=20` on `P15`, `5+10+10=25` on `P20`, `20` on `P15`, `10+20=30` on `P15/P20`).

---

## 2. Evaluation Metrics (Pre-Registered)

1. **First-Attempt Pass Rate (`AI Alone`)**: Percentage of the $10 \times 3 = 30$ runs passing all exhaustive sequences on Attempt 0 (before any tester feedback).
2. **Post-Repair Pass Rate (`Full Agent`)**: Percentage of the 30 runs passing within $\le 3$ repair attempts.
3. **Repair Efficiency**: Mean repair attempts used ($0$ to $3$) among passing runs and per-iteration recovery curve (Attempt 0 vs Repair 1 vs Repair 2 vs Repair 3).
4. **Hardware Cost vs. Hand Design**:
   - Flip-flop count (`DFF` count)
   - Gate count (`AND`, `OR`, `NOT`, `BUF` total from Quine-McCluskey minimization)
   - Total gate inputs (literal wiring cost) and maximum fan-in
   - Quine-McCluskey **with don't-cares** vs. **without don't-cares** comparison
5. **Failure Taxonomy Counts (PDF Page 14)**:
   - `wrong_total_release` — item released before or after reaching target price
   - `not_reset_after_release` — machine remains in a non-`S0` state after vending
   - `overpayment_mishandled` — wrong release, reset, or change amount when `total > price`
   - `output_one_clock_late` — Moore-style registered delay instead of immediate Mealy output
   - `missing_transitions` — incomplete `(state, coin)` entries caught by the state-table checker
   - `change_return_error` / `invalid_state_table` — malformed JSON or exact-price change mismatch

---

## 3. Experimental Protocol
1. Run `python run_all.py verify-baselines` to record all 10 hand-designed baselines and verify 100% equivalence between `StateTable`, synthesized `Netlist`, `GateLevelSimulator`, and `VendingReferenceModel`.
2. Run `python run_all.py benchmark --provider <provider> --model <model> --runs 3` to execute all 30 live trials with automated JSONL logging (`logs/`) and report generation (`results/live_experiments/`).
3. Record **all** runs honestly (including negative results and unrecovered failures after 3 repair attempts) without cherry-picking.
