# P13 Verification Evidence & Hand-Design Baselines

Generated directly from `src/hand_designs.py`, `src/minimizer.py`, `src/simulator.py`, and `src/tester.py`.

## 1. Summary Table Across All 10 Benchmark Tasks

| Task | Price | Coins | Change | States | FFs | Gates (w/ DC) | Gates (no DC) | Max Fan-In | Depth | Sequences Tested | Result |
| --- | ---: | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| T01 | 15 | [5, 10] | No | 3 | 2 | 9 | 10 | 3 | 3 | 62 | PASS |
| T02 | 15 | [5, 10] | Yes | 3 | 2 | 10 | 11 | 3 | 3 | 62 | PASS |
| T03 | 20 | [5, 10] | No | 4 | 2 | 13 | 13 | 3 | 3 | 62 | PASS |
| T04 | 20 | [5, 10] | Yes | 4 | 2 | 14 | 14 | 3 | 3 | 62 | PASS |
| T05 | 15 | [10, 20] | No | 2 | 1 | 4 | 4 | 2 | 2 | 62 | PASS |
| T06 | 15 | [10, 20] | Yes | 2 | 1 | 6 | 6 | 2 | 2 | 62 | PASS |
| T07 | 20 | [10, 20] | No | 2 | 1 | 4 | 4 | 2 | 2 | 62 | PASS |
| T08 | 20 | [10, 20] | Yes | 2 | 1 | 5 | 5 | 2 | 2 | 62 | PASS |
| T09 | 15 | [0, 5, 10] | No | 3 | 2 | 15 | 15 | 3 | 3 | 363 | PASS |
| T10 | 20 | [0, 5, 10] | Yes | 4 | 2 | 17 | 17 | 4 | 3 | 363 | PASS |

## 2. Quine-McCluskey Optimization Chart

![Gate Count Comparison](figures/gate_count_comparison.svg)

## 3. Fault-Injection & Repair-Loop Validation (Software Self-Test)

| Case | Task | Seeded Fault | Diagnosed Initial Error | Match | Repairs Used | Final Pass | Expected |
| --- | --- | --- | --- | :---: | ---: | :---: | :---: |
| F01 | T01 | `missing_transitions` | `missing_transitions` | YES | 1 | PASS | PASS |
| F02 | T01 | `wrong_total_release` | `wrong_total_release` | YES | 1 | PASS | PASS |
| F03 | T03 | `not_reset_after_release` | `not_reset_after_release` | YES | 2 | PASS | PASS |
| F04 | T06 | `overpayment_mishandled` | `overpayment_mishandled` | YES | 2 | PASS | PASS |
| F05 | T02 | `output_one_clock_late` | `output_one_clock_late` | YES | 3 | PASS | PASS |
| F06 | T04 | `overpayment_mishandled` | `overpayment_mishandled` | YES | 3 | FAIL | FAIL |

## 4. Detailed Per-Task State Tables, Equations & State Diagrams

### T01: P15_C5_10_NoChange

- **Request:** Design a Mealy vending machine FSM that accepts 5-unit and 10-unit coins, dispenses the item as soon as the inserted total reaches at least 15 units, resets to 0 after dispensing, and does not return change.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10'}` | **Coin Encoding:** `{'5': '0', '10': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 9 gates ({'NOT': 3, 'AND': 4, 'OR': 2}), 17 gate inputs, max fan-in 3, depth 3
- **Cost (no Don't-Cares):** 10 gates, 21 gate inputs

| Present State | Coin = 5 (Next / Rel) | Coin = 10 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S5 / 0 | S10 / 0 |
| S5 | S10 / 0 | S0 / 1 |
| S10 | S0 / 1 | S0 / 1 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (Q0 & ~X0) | (~Q1 & ~Q0 & X0)`
- `D0 = ~Q1 & ~Q0 & ~X0`
- `REL = Q1 | (Q0 & X0)`

![T01 State Diagram](figures/T01_state_diagram.svg)

### T02: P15_C5_10_WithChange

- **Request:** Design a Mealy vending machine FSM for an item priced at 15 units that accepts 5 and 10 unit coins, releases the item at 15 or more units, returns any excess change (such as 5 units on a 20-unit total), and resets to 0 after release.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10'}` | **Coin Encoding:** `{'5': '0', '10': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 10 gates ({'NOT': 3, 'AND': 5, 'OR': 2}), 19 gate inputs, max fan-in 3, depth 3
- **Cost (no Don't-Cares):** 11 gates, 24 gate inputs

| Present State | Coin = 5 (Next / Rel, Chg) | Coin = 10 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S5 / 0, 0 | S10 / 0, 0 |
| S5 | S10 / 0, 0 | S0 / 1, 0 |
| S10 | S0 / 1, 0 | S0 / 1, 5 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (Q0 & ~X0) | (~Q1 & ~Q0 & X0)`
- `D0 = ~Q1 & ~Q0 & ~X0`
- `REL = Q1 | (Q0 & X0)`
- `CHG0 = Q1 & X0`

![T02 State Diagram](figures/T02_state_diagram.svg)

### T03: P20_C5_10_NoChange

- **Request:** Build a Mealy finite-state machine for a 20-unit vending machine accepting 5 and 10 unit coins. Release the item when total inserted is 20 units or above, with no change returned, and reset immediately after dispensing.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10', 'S15': '11'}` | **Coin Encoding:** `{'5': '0', '10': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 13 gates ({'NOT': 3, 'AND': 7, 'OR': 3}), 26 gate inputs, max fan-in 3, depth 3
- **Cost (no Don't-Cares):** 13 gates, 26 gate inputs

| Present State | Coin = 5 (Next / Rel) | Coin = 10 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S5 / 0 | S10 / 0 |
| S5 | S10 / 0 | S15 / 0 |
| S10 | S15 / 0 | S0 / 1 |
| S15 | S0 / 1 | S0 / 1 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (~Q1 & X0) | (~Q1 & Q0) | (Q1 & ~Q0 & ~X0)`
- `D0 = (~Q0 & ~X0) | (~Q1 & Q0 & X0)`
- `REL = (Q1 & X0) | (Q1 & Q0)`

![T03 State Diagram](figures/T03_state_diagram.svg)

### T04: P20_C5_10_WithChange

- **Request:** Create a Mealy vending machine FSM with an item cost of 20 units accepting 5 and 10 unit coins. When at least 20 units are inserted, release the item immediately, output the excess change (5 units if 25 inserted), and reset to the initial state.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10', 'S15': '11'}` | **Coin Encoding:** `{'5': '0', '10': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 14 gates ({'NOT': 3, 'AND': 8, 'OR': 3}), 29 gate inputs, max fan-in 3, depth 3
- **Cost (no Don't-Cares):** 14 gates, 29 gate inputs

| Present State | Coin = 5 (Next / Rel, Chg) | Coin = 10 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S5 / 0, 0 | S10 / 0, 0 |
| S5 | S10 / 0, 0 | S15 / 0, 0 |
| S10 | S15 / 0, 0 | S0 / 1, 0 |
| S15 | S0 / 1, 0 | S0 / 1, 5 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (~Q1 & X0) | (~Q1 & Q0) | (Q1 & ~Q0 & ~X0)`
- `D0 = (~Q0 & ~X0) | (~Q1 & Q0 & X0)`
- `REL = (Q1 & X0) | (Q1 & Q0)`
- `CHG0 = Q1 & Q0 & X0`

![T04 State Diagram](figures/T04_state_diagram.svg)

### T05: P15_C10_20_NoChange

- **Request:** Design a Mealy FSM vending machine priced at 15 units that accepts 10-unit and 20-unit coins, releases the item whenever accumulated coins reach or exceed 15 units without returning change, and resets on release.
- **State Encoding:** `{'S0': '0', 'S10': '1'}` | **Coin Encoding:** `{'10': '0', '20': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 1 DFFs, 4 gates ({'NOT': 2, 'OR': 1, 'AND': 1}), 6 gate inputs, max fan-in 2, depth 2
- **Cost (no Don't-Cares):** 4 gates, 6 gate inputs

| Present State | Coin = 10 (Next / Rel) | Coin = 20 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S10 / 0 | S0 / 1 |
| S10 | S0 / 1 | S0 / 1 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D0 = ~Q0 & ~X0`
- `REL = X0 | Q0`

![T05 State Diagram](figures/T05_state_diagram.svg)

### T06: P15_C10_20_WithChange

- **Request:** Design a Mealy vending machine FSM for a 15-unit item accepting 10-unit and 20-unit coins. Release the item immediately upon reaching 15 or more units, output exact excess change (5 units on 20 total, 15 units on 30 total), and return to the 0-balance state.
- **State Encoding:** `{'S0': '0', 'S10': '1'}` | **Coin Encoding:** `{'10': '0', '20': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 1 DFFs, 6 gates ({'NOT': 2, 'OR': 2, 'AND': 2}), 10 gate inputs, max fan-in 2, depth 2
- **Cost (no Don't-Cares):** 6 gates, 10 gate inputs

| Present State | Coin = 10 (Next / Rel, Chg) | Coin = 20 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S10 / 0, 0 | S0 / 1, 5 |
| S10 | S0 / 1, 5 | S0 / 1, 15 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D0 = ~Q0 & ~X0`
- `REL = X0 | Q0`
- `CHG1 = Q0 & X0`
- `CHG0 = X0 | Q0`

![T06 State Diagram](figures/T06_state_diagram.svg)

### T07: P20_C10_20_NoChange

- **Request:** Build a Mealy vending machine controller for a 20-unit product accepting 10 and 20 unit coins. Dispense the item on reaching at least 20 units without change return, resetting to idle state right after dispensing.
- **State Encoding:** `{'S0': '0', 'S10': '1'}` | **Coin Encoding:** `{'10': '0', '20': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 1 DFFs, 4 gates ({'NOT': 2, 'OR': 1, 'AND': 1}), 6 gate inputs, max fan-in 2, depth 2
- **Cost (no Don't-Cares):** 4 gates, 6 gate inputs

| Present State | Coin = 10 (Next / Rel) | Coin = 20 (Next / Rel) |
| --- | --- | --- |
| **S0 (reset)** | S10 / 0 | S0 / 1 |
| S10 | S0 / 1 | S0 / 1 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D0 = ~Q0 & ~X0`
- `REL = X0 | Q0`

![T07 State Diagram](figures/T07_state_diagram.svg)

### T08: P20_C10_20_WithChange

- **Request:** Design a Mealy vending machine FSM for a 20-unit item accepting 10-unit and 20-unit coins, dispensing the item at 20 or more units, returning 10 units of change on a 30-unit overpayment, and resetting after release.
- **State Encoding:** `{'S0': '0', 'S10': '1'}` | **Coin Encoding:** `{'10': '0', '20': '1'}`
- **Verification:** PASS: Verified all 62 coin sequences (258 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 1 DFFs, 5 gates ({'NOT': 2, 'OR': 1, 'AND': 2}), 8 gate inputs, max fan-in 2, depth 2
- **Cost (no Don't-Cares):** 5 gates, 8 gate inputs

| Present State | Coin = 10 (Next / Rel, Chg) | Coin = 20 (Next / Rel, Chg) |
| --- | --- | --- |
| **S0 (reset)** | S10 / 0, 0 | S0 / 1, 0 |
| S10 | S0 / 1, 0 | S0 / 1, 10 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D0 = ~Q0 & ~X0`
- `REL = X0 | Q0`
- `CHG0 = Q0 & X0`

![T08 State Diagram](figures/T08_state_diagram.svg)

### T09: P15_C0_5_10_Idle_NoChange

- **Request:** Design a synchronous Mealy vending machine FSM priced at 15 units with three input conditions per clock cycle: no coin (0), 5-unit coin (5), or 10-unit coin (10). Hold the balance on 0, release the item at 15 or more units without change return, and reset after release.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10'}` | **Coin Encoding:** `{'0': '00', '5': '01', '10': '10'}`
- **Verification:** PASS: Verified all 363 coin sequences (1641 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 15 gates ({'AND': 8, 'NOT': 4, 'OR': 3}), 32 gate inputs, max fan-in 3, depth 3
- **Cost (no Don't-Cares):** 15 gates, 44 gate inputs

| Present State | Coin = 0 (Next / Rel) | Coin = 5 (Next / Rel) | Coin = 10 (Next / Rel) |
| --- | --- | --- | --- |
| **S0 (reset)** | S0 / 0 | S5 / 0 | S10 / 0 |
| S5 | S5 / 0 | S10 / 0 | S0 / 1 |
| S10 | S10 / 0 | S0 / 1 | S0 / 1 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (Q0 & X0) | (~Q1 & ~Q0 & X1) | (Q1 & ~X1 & ~X0)`
- `D0 = (Q0 & ~X1 & ~X0) | (~Q1 & ~Q0 & X0)`
- `REL = (Q0 & X1) | (Q1 & X0) | (Q1 & X1)`

![T09 State Diagram](figures/T09_state_diagram.svg)

### T10: P20_C0_5_10_Idle_WithChange

- **Request:** Design a synchronous Mealy vending machine FSM priced at 20 units supporting no coin (0), 5-unit coin (5), and 10-unit coin (10) inputs. Retain balance when 0 is applied, release the item immediately at 20 or more units with excess change return (5 units on 25 total), and reset to 0 after dispensing.
- **State Encoding:** `{'S0': '00', 'S5': '01', 'S10': '10', 'S15': '11'}` | **Coin Encoding:** `{'0': '00', '5': '01', '10': '10'}`
- **Verification:** PASS: Verified all 363 coin sequences (1641 clock steps) against hand-written reference model and gate-level simulator.
- **Cost (w/ Don't-Cares):** 2 DFFs, 17 gates ({'NOT': 4, 'AND': 10, 'OR': 3}), 40 gate inputs, max fan-in 4, depth 3
- **Cost (no Don't-Cares):** 17 gates, 46 gate inputs

| Present State | Coin = 0 (Next / Rel, Chg) | Coin = 5 (Next / Rel, Chg) | Coin = 10 (Next / Rel, Chg) |
| --- | --- | --- | --- |
| **S0 (reset)** | S0 / 0, 0 | S5 / 0, 0 | S10 / 0, 0 |
| S5 | S5 / 0, 0 | S10 / 0, 0 | S15 / 0, 0 |
| S10 | S10 / 0, 0 | S15 / 0, 0 | S0 / 1, 0 |
| S15 | S15 / 0, 0 | S0 / 1, 0 | S0 / 1, 5 |

**Minimized Boolean Equations (Quine-McCluskey with Don't-Cares):**
- `D1 = (~Q1 & X1) | (~Q1 & Q0 & X0) | (Q1 & ~X1 & ~X0) | (Q1 & ~Q0 & X0)`
- `D0 = (~Q0 & X0) | (Q0 & ~X1 & ~X0) | (~Q1 & Q0 & ~X0)`
- `REL = (Q1 & X1) | (Q1 & Q0 & X0)`
- `CHG0 = Q1 & Q0 & X1`

![T10 State Diagram](figures/T10_state_diagram.svg)
