"""State-Table Completeness and Structural Checker for P13 Mealy FSMs."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import List, Set

from .models import StateTable


@dataclass
class CheckerResult:
    """Result of static state-table validation prior to simulation."""

    valid: bool
    has_missing_transitions: bool
    issues: List[str]
    warnings: List[str]
    reachable_states: List[str]


def check_state_table(
    table: StateTable,
    expected_coins: List[int] | None = None,
    require_change_field: bool | None = None,
) -> CheckerResult:
    """Validate that a Mealy vending machine state table is structurally complete and consistent."""
    issues: List[str] = []
    warnings: List[str] = []
    has_missing = False

    if not table.states:
        issues.append("State list 'states' is empty.")
        return CheckerResult(False, True, issues, warnings, [])

    if len(set(table.states)) != len(table.states):
        issues.append("Duplicate state names found in 'states'.")

    if not table.reset_state:
        issues.append("Missing 'reset_state'.")
    elif table.reset_state not in table.states:
        issues.append(f"reset_state '{table.reset_state}' is not in declared states {table.states}.")

    coins_to_check = sorted(set(expected_coins if expected_coins is not None else table.coins))
    if not coins_to_check:
        issues.append("No coin inputs specified.")
    elif expected_coins is not None and sorted(set(table.coins)) != coins_to_check:
        issues.append(
            f"Declared coins {sorted(set(table.coins))} do not match expected coins {coins_to_check}."
        )

    state_set: Set[str] = set(table.states)
    for st in table.states:
        if st not in table.transitions:
            has_missing = True
            issues.append(f"State '{st}' has no transitions defined.")
            continue
        edges = table.transitions[st]
        for coin in coins_to_check:
            if coin not in edges:
                has_missing = True
                issues.append(f"Missing transition for state '{st}' on coin input {coin}.")
                continue
            tr = edges[coin]
            if tr.next_state not in state_set:
                issues.append(
                    f"Transition ({st}, coin={coin}) targets unknown next_state '{tr.next_state}'."
                )
            if tr.release not in (0, 1):
                issues.append(
                    f"Transition ({st}, coin={coin}) has invalid release={tr.release} (must be 0 or 1)."
                )
            if tr.change < 0:
                issues.append(
                    f"Transition ({st}, coin={coin}) has negative change={tr.change}."
                )
            if require_change_field is False and tr.change != 0:
                issues.append(
                    f"Transition ({st}, coin={coin}) specifies non-zero change={tr.change} "
                    "for a no-change-return machine."
                )

    # Check reachability from reset_state
    reachable: List[str] = []
    if table.reset_state in state_set:
        seen: Set[str] = {table.reset_state}
        q: deque[str] = deque([table.reset_state])
        while q:
            curr = q.popleft()
            reachable.append(curr)
            for coin in coins_to_check:
                tr = table.transitions.get(curr, {}).get(coin)
                if tr and tr.next_state in state_set and tr.next_state not in seen:
                    seen.add(tr.next_state)
                    q.append(tr.next_state)
        unreachable = [s for s in table.states if s not in seen]
        if unreachable:
            warnings.append(f"Unreachable states from '{table.reset_state}': {unreachable}")

    return CheckerResult(
        valid=len(issues) == 0,
        has_missing_transitions=has_missing,
        issues=issues,
        warnings=warnings,
        reachable_states=reachable,
    )
