"""Hand-Designed Canonical Mealy Vending Machine Baselines for All 10 Tasks.

Provides the team's independently constructed textbook state tables and
gate-level hand baselines for comparing gate count, flip-flop count,
and fan-in against AI-generated designs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .models import StateTable, Transition, VendingTask


def build_hand_state_table(task: VendingTask) -> StateTable:
    """Construct the canonical minimized Mealy StateTable for a vending task by hand."""
    # Determine minimal reachable balances < price using textbook BFS
    balances = [0]
    seen = {0}
    idx = 0
    sorted_coins = sorted(task.coins)
    while idx < len(balances):
        b = balances[idx]
        idx += 1
        for c in sorted_coins:
            nxt = b + c
            if 0 <= nxt < task.price and nxt not in seen:
                seen.add(nxt)
                balances.append(nxt)
    balances.sort()

    states = [f"S{b}" for b in balances]
    state_balances = {f"S{b}": b for b in balances}
    transitions: Dict[str, Dict[int, Transition]] = {}

    for b in balances:
        st_name = f"S{b}"
        transitions[st_name] = {}
        for c in sorted_coins:
            total = b + c
            if total >= task.price:
                chg = (total - task.price) if task.has_change_return else 0
                transitions[st_name][c] = Transition(
                    next_state="S0",
                    release=1,
                    change=chg,
                )
            else:
                transitions[st_name][c] = Transition(
                    next_state=f"S{total}",
                    release=0,
                    change=0,
                )

    return StateTable(
        name=f"hand_{task.task_id}_{task.title}",
        price=task.price,
        coins=sorted_coins,
        has_change_return=task.has_change_return,
        states=states,
        reset_state="S0",
        transitions=transitions,
        state_balances=state_balances,
        description=f"Hand-crafted canonical minimal Mealy FSM for {task.task_id}: {task.title}",
    )


def load_task_set(json_path: Path | str | None = None) -> List[VendingTask]:
    """Load the fixed 10-task benchmark suite from JSON."""
    if json_path is None:
        json_path = Path(__file__).resolve().parent.parent / "tasks" / "task_set_p13.json"
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    return [VendingTask.from_dict(item) for item in data["tasks"]]
