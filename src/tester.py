"""Independent Tester and Error Classifier for P13 Vending Machine FSMs.

IMPORTANT (Programme Rule 3 / Page 2):
Written independently by hand to verify candidate designs (both state table and
synthesized gate-level circuit) against the hand-written VendingReferenceModel
across all coin sequences up to length 5.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .circuit_builder import SynthesizedFSM, build_gate_level_fsm, simulate_synthesized_sequence
from .coin_generator import generate_coin_sequences
from .models import ErrorCategory, StateTable, StepTrace, TestReport, VendingTask
from .reference_model import VendingReferenceModel
from .simulator import NetlistError
from .state_table_checker import check_state_table


def _simulate_state_table(table: StateTable, seq: List[int]) -> List[Tuple[str, int, int, str]]:
    """Step directly through a Mealy StateTable for a coin sequence."""
    curr = table.reset_state
    out: List[Tuple[str, int, int, str]] = []
    for coin in seq:
        tr = table.transitions[curr][coin]
        out.append((curr, tr.release, tr.change, tr.next_state))
        curr = tr.next_state
    return out


def _classify_failure(
    table: StateTable,
    task: VendingTask,
    failing_seq: List[int],
    failing_idx: int,
    trace: List[StepTrace],
    state_to_balance: Dict[str, int],
) -> Tuple[ErrorCategory, str]:
    """Classify the root cause into the P13 error taxonomy (PDF Page 14)."""
    step = trace[failing_idx]
    total_at_step = step.expected_balance_before + step.coin

    # 1. Check if an earlier release failed to reset back to reset_state
    for prev in trace[:failing_idx]:
        if prev.expected_release == 1 and prev.actual_release == 1 and prev.actual_next_state != table.reset_state:
            return (
                ErrorCategory.NOT_RESET_AFTER_RELEASE,
                f"Machine released at step {prev.step_index} (coin={prev.coin}) but moved to "
                f"'{prev.actual_next_state}' instead of reset_state '{table.reset_state}'.",
            )

    if step.expected_release == 1 and step.actual_release == 1 and step.actual_next_state != table.reset_state:
        return (
            ErrorCategory.NOT_RESET_AFTER_RELEASE,
            f"Machine released at step {failing_idx} (total={total_at_step}) but next_state was "
            f"'{step.actual_next_state}' instead of reset_state '{table.reset_state}'.",
        )

    # 2. Check Moore-style "output one clock late"
    # Occurs when exp_release == 1, act_release == 0, and next_state unconditionally outputs release=1
    if step.expected_release == 1 and step.actual_release == 0:
        nxt_edges = table.transitions.get(step.actual_next_state, {})
        if nxt_edges and all(tr.release == 1 for tr in nxt_edges.values()):
            return (
                ErrorCategory.OUTPUT_ONE_CLOCK_LATE,
                f"Output is one clock late (Moore-style delay): at step {failing_idx} total reached "
                f"{total_at_step} >= {task.price}, expected immediate Mealy release=1, got 0, "
                f"and state '{step.actual_next_state}' outputs release=1 on the following clock.",
            )
        # Also check if a prior step entered a delayed release state
        if failing_idx > 0 and trace[failing_idx - 1].expected_release == 1 and trace[failing_idx - 1].actual_release == 0:
            if step.expected_release == 0 and step.actual_release == 1:
                return (
                    ErrorCategory.OUTPUT_ONE_CLOCK_LATE,
                    f"Output one clock late: release occurred at step {failing_idx} instead of step {failing_idx - 1}.",
                )

    # 3. Check overpayment mishandling (total strictly exceeds price)
    if total_at_step > task.price:
        if step.actual_release != step.expected_release:
            return (
                ErrorCategory.OVERPAYMENT_MISHANDLED,
                f"Overpayment mishandled at step {failing_idx}: balance {step.expected_balance_before} + "
                f"coin {step.coin} = {total_at_step} > {task.price}, expected release=1, got {step.actual_release}.",
            )
        if step.actual_change != step.expected_change:
            return (
                ErrorCategory.OVERPAYMENT_MISHANDLED,
                f"Overpayment change mishandled at step {failing_idx}: total={total_at_step}, "
                f"expected change={step.expected_change}, got {step.actual_change}.",
            )

    # 4. Change return error on exact or general vend
    if step.actual_release == step.expected_release and step.actual_change != step.expected_change:
        return (
            ErrorCategory.CHANGE_RETURN_ERROR,
            f"Change return mismatch at step {failing_idx}: expected change={step.expected_change}, got {step.actual_change}.",
        )

    # 5. State reset mismatch when non-release transition jumps wrongly to reset or wrong state
    if step.expected_balance_after == 0 and step.actual_next_state != table.reset_state:
        return (
            ErrorCategory.NOT_RESET_AFTER_RELEASE,
            f"State did not reset to '{table.reset_state}' after release at step {failing_idx}.",
        )

    # 6. General wrong total release (early or late release)
    return (
        ErrorCategory.WRONG_TOTAL_RELEASE,
        f"Item released at wrong total at step {failing_idx}: balance_before={step.expected_balance_before}, "
        f"coin={step.coin} (total={total_at_step}, price={task.price}), "
        f"expected release={step.expected_release} (change={step.expected_change}), "
        f"got release={step.actual_release} (change={step.actual_change}).",
    )


def verify_vending_design(
    table: StateTable,
    task: VendingTask,
    use_dont_cares: bool = True,
) -> Tuple[TestReport, Optional[SynthesizedFSM]]:
    """Exhaustively verify a candidate StateTable and its synthesized gate-level Netlist.

    Checks:
      1. State-table completeness & validity (state_table_checker)
      2. Quine-McCluskey synthesis & gate-level netlist validation
      3. Exhaustive coin sequences up to task.max_seq_len against VendingReferenceModel
      4. Equivalence between StateTable execution and GateLevelSimulator execution
    """
    checker = check_state_table(
        table,
        expected_coins=task.coins,
        require_change_field=task.has_change_return,
    )
    if not checker.valid:
        cat = (
            ErrorCategory.MISSING_TRANSITIONS
            if checker.has_missing_transitions
            else ErrorCategory.INVALID_STATE_TABLE
        )
        return (
            TestReport(
                passed=False,
                total_sequences_tested=0,
                total_steps_tested=0,
                error_category=cat,
                summary="; ".join(checker.issues),
                checker_issues=checker.issues,
            ),
            None,
        )

    try:
        synth = build_gate_level_fsm(table, use_dont_cares=use_dont_cares)
    except (NetlistError, ValueError, KeyError) as exc:
        return (
            TestReport(
                passed=False,
                total_sequences_tested=0,
                total_steps_tested=0,
                error_category=ErrorCategory.INVALID_STATE_TABLE,
                summary=f"Circuit synthesis/validation failed: {exc}",
                checker_issues=[str(exc)],
            ),
            None,
        )

    ref = VendingReferenceModel(
        price=task.price,
        valid_coins=task.coins,
        has_change_return=task.has_change_return,
    )
    sequences = generate_coin_sequences(task.coins, max_length=task.max_seq_len)

    state_to_balance: Dict[str, int] = {table.reset_state: 0}
    total_steps = 0

    for seq_idx, seq in enumerate(sequences, start=1):
        ref_steps = ref.run_sequence(seq)
        tab_steps = _simulate_state_table(table, seq)
        gate_steps = simulate_synthesized_sequence(synth, seq)

        trace: List[StepTrace] = []
        mismatch_idx: Optional[int] = None
        state_consistency_error: Optional[str] = None
        sim_equiv_error: Optional[str] = None

        for i, (r_res, t_res, g_res) in enumerate(zip(ref_steps, tab_steps, gate_steps)):
            total_steps += 1
            t_state, t_rel, t_chg, t_next = t_res
            g_state, g_rel, g_chg, g_next = g_res

            if (t_state, t_rel, t_chg, t_next) != (g_state, g_rel, g_chg, g_next):
                sim_equiv_error = (
                    f"Gate simulator diverged from state table at step {i}: "
                    f"table={t_res}, gate_sim={g_res}"
                )

            step_trace = StepTrace(
                step_index=i,
                coin=r_res.coin,
                present_state=g_state,
                expected_balance_before=r_res.balance_before,
                expected_release=r_res.release,
                actual_release=g_rel,
                expected_change=r_res.change,
                actual_change=g_chg,
                expected_balance_after=r_res.balance_after,
                actual_next_state=g_next,
            )
            trace.append(step_trace)

            if mismatch_idx is None:
                if g_rel != r_res.release or g_chg != r_res.change:
                    mismatch_idx = i
                elif r_res.release == 1 and g_next != table.reset_state:
                    mismatch_idx = i
                    state_consistency_error = (
                        f"After item release at step {i}, next_state was '{g_next}' instead of "
                        f"reset_state '{table.reset_state}'."
                    )
                else:
                    # Verify each FSM state maps consistently to one canonical balance
                    if g_next in state_to_balance:
                        if state_to_balance[g_next] != r_res.balance_after:
                            mismatch_idx = i
                            state_consistency_error = (
                                f"State aliasing error at step {i}: state '{g_next}' was previously "
                                f"balance {state_to_balance[g_next]}, now reached with balance {r_res.balance_after}."
                            )
                    else:
                        state_to_balance[g_next] = r_res.balance_after

        if sim_equiv_error is not None:
            return (
                TestReport(
                    passed=False,
                    total_sequences_tested=seq_idx,
                    total_steps_tested=total_steps,
                    error_category=ErrorCategory.SIMULATOR_MISMATCH,
                    summary=sim_equiv_error,
                    failing_sequence=seq,
                    failing_step_index=mismatch_idx,
                    trace=trace,
                    equivalence_verified=False,
                ),
                synth,
            )

        if mismatch_idx is not None:
            if state_consistency_error and trace[mismatch_idx].actual_release == trace[mismatch_idx].expected_release:
                if trace[mismatch_idx].expected_balance_after == 0 and trace[mismatch_idx].actual_next_state != table.reset_state:
                    cat = ErrorCategory.NOT_RESET_AFTER_RELEASE
                    summary = state_consistency_error
                else:
                    cat = ErrorCategory.WRONG_TOTAL_RELEASE
                    summary = state_consistency_error
            else:
                cat, summary = _classify_failure(
                    table=table,
                    task=task,
                    failing_seq=seq,
                    failing_idx=mismatch_idx,
                    trace=trace,
                    state_to_balance=state_to_balance,
                )

            return (
                TestReport(
                    passed=False,
                    total_sequences_tested=seq_idx,
                    total_steps_tested=total_steps,
                    error_category=cat,
                    summary=summary,
                    failing_sequence=seq,
                    failing_step_index=mismatch_idx,
                    trace=trace,
                    equivalence_verified=True,
                ),
                synth,
            )

    return (
        TestReport(
            passed=True,
            total_sequences_tested=len(sequences),
            total_steps_tested=total_steps,
            error_category=ErrorCategory.NONE,
            summary=(
                f"PASS: Verified all {len(sequences)} coin sequences ({total_steps} clock steps) "
                "against hand-written reference model and gate-level simulator."
            ),
            equivalence_verified=True,
        ),
        synth,
    )
