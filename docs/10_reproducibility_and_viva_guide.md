# Reproducibility Guide & Viva Preparation — Project P13

## 1. Peer Reproducibility Verification Checklist
Per Section 2 (*Finalization and evaluation: reproducibility check by another team*) and Section 5 (*Public repository*), another team can reproduce every result in under 2 minutes with Python 3.10+ and **zero external pip packages**:

```powershell
# 1. Enter project root
cd p13_vending_machine_agent

# 2. Run all 16 automated unit tests (simulator, QM minimizer, reference oracle, tester, repair loop)
python3 run_all.py test

# 3. Verify all 10 hand-designed baselines, generate SVG diagrams, waveforms, & fault-injection suite
python3 run_all.py verify-baselines

# 4. Run an offline deterministic repair demo for any of the 5 P13 error modes
python3 run_all.py demo-repair --task T01 --fault overpayment_mishandled
python3 run_all.py demo-repair --task T02 --fault output_one_clock_late

# 5. Run live AI benchmark (3 independent runs x 10 tasks = 30 trials) with Instructor AI API key
$env:GEMINI_API_KEY="your-api-key"
python3 run_all.py benchmark --provider gemini --model gemini-2.5-flash --runs 3
```

*(Note on Windows PowerShell: if `python` points to the Microsoft Store alias, invoke your installed Python path directly, e.g. `python3` or `C:\Users\sadashiv\AppData\Local\Python\bin\python3.exe`.)*

---

## 2. ExpectedViva Q&A Guide (Review 1, Review 2 & Final Viva)

1. **Why is a Mealy machine better than a Moore machine for a coin-operated vending machine?**
   - In a Mealy machine, `release` and `change` depend on both current state $Q(t)$ and current coin input $X(t)$, allowing immediate dispensing on the clock cycle the threshold is met and saving states (e.g., 3 states `S0, S5, S10` instead of 4+ Moore states for price 15). A Moore conversion causes the classic **"output one clock late"** bug.
2. **How do you ensure the AI is not grading its own work?**
   - `src/reference_model.py` is a pure integer balance accumulator written by hand with zero AI calls, zero netlists, and zero state tables. Every candidate circuit is simulated cycle-by-cycle in `GateLevelSimulator` over all 62 (or 363) sequences up to length 5 and checked step-by-step against `VendingReferenceModel`.
3. **Why test all coin sequences up to length 5?**
   - With smallest non-zero coin $5$ and max price $20$, $4$ coins reach $20$, and length $5$ guarantees covering multi-cycle reset behavior (vending once, resetting to `S0`, and inserting additional coins in a second transaction) as well as all overpayment paths and idle-hold sequences.
4. **How does your Python simulator model Mealy timing without Verilog?**
   - In `GateLevelSimulator.step()`, combinational logic (`AND/OR/NOT/BUF/XOR/NAND/NOR/XNOR`) evaluates from `Q(t)` and `X(t)` to sample `REL(t)` and `CHG(t)` *before* `DFF` flip-flops latch `D(t)` into `Q(t+1)`.
5. **How much hardware does Quine-McCluskey with don't-cares save?**
   - Unused binary state encodings (e.g., `11` in 3-state machines `T01, T02, T09`) and unused 2-bit coin encodings (`11` in 3-input `T09, T10`) become don't-cares (`-`), shrinking combinational logic cost: for example, `T01` drops from **10 gates / 21 gate inputs** without don't-cares to **9 gates / 17 gate inputs** with don't-cares (`REL` shrinks from `(Q1 & ~Q0) | (~Q1 & Q0 & X0)` to `Q1 | (Q0 & X0)`), and `T09` drops from **44 gate inputs** to **32 gate inputs** (a 27.3% literal wiring reduction).
6. **What happens if unused state `11` is entered due to noise when minimized with don't-cares?**
   - Our simulator initializes all `DFF`s to `reset_val=0` (`S0`). Comparing with vs. without don't-cares highlights the engineering tradeoff: don't-cares reduce combinational gate count, whereas zero-filling unused encodings (`use_dont_cares=False`) forces unused state `11` to self-recover to `S0` with `REL=0` at the cost of extra gates.
7. **What happens when the AI cannot fix a bug within 3 attempts?**
   - Per Programme Rule 2 & Rule 5, the repair loop strictly terminates after 3 repair calls (4 total API calls), marks the run as `FAIL`, records the final error category in `logs/agent_runs.jsonl`, and reports it honestly in the reliability metrics.
