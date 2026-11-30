"""Shared data models for the P13 Vending Machine FSM Agent."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any


class ErrorCategory(str, Enum):
    """Error taxonomy defined in the P13 programme specification."""

    NONE = "none"
    MISSING_TRANSITIONS = "missing_transitions"
    WRONG_TOTAL_RELEASE = "wrong_total_release"
    NOT_RESET_AFTER_RELEASE = "not_reset_after_release"
    OVERPAYMENT_MISHANDLED = "overpayment_mishandled"
    OUTPUT_ONE_CLOCK_LATE = "output_one_clock_late"
    CHANGE_RETURN_ERROR = "change_return_error"
    INVALID_STATE_TABLE = "invalid_state_table"
    SIMULATOR_MISMATCH = "simulator_mismatch"


@dataclass(frozen=True)
class GateSpec:
    """A combinational logic gate in a gate-level netlist."""

    name: str
    gate_type: str  # NOT, BUF, AND, OR, NAND, NOR, XOR, XNOR
    inputs: Tuple[str, ...]
    output: str


@dataclass(frozen=True)
class FlipFlopSpec:
    """A sequential flip-flop element in a gate-level netlist."""

    name: str
    ff_type: str  # DFF, JKFF, TFF
    inputs: Dict[str, str]  # e.g. {"D": "d0"} or {"J": "j0", "K": "k0"} or {"T": "t0"}
    q_output: str
    q_bar_output: Optional[str] = None
    reset_val: int = 0


@dataclass
class CircuitMetrics:
    """Structural hardware cost metrics for a gate-level circuit."""

    flip_flop_count: int
    gate_count: int
    gate_breakdown: Dict[str, int]
    total_gate_inputs: int
    max_fan_in: int
    combinational_depth: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Netlist:
    """Complete gate-level synchronous sequential circuit netlist."""

    name: str
    primary_inputs: List[str]
    primary_outputs: List[str]
    flip_flops: List[FlipFlopSpec]
    gates: List[GateSpec]
    constants: Dict[str, int] = field(default_factory=dict)  # e.g. {"CONST_0": 0, "CONST_1": 1}
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "primary_inputs": list(self.primary_inputs),
            "primary_outputs": list(self.primary_outputs),
            "flip_flops": [asdict(ff) for ff in self.flip_flops],
            "gates": [
                {
                    "name": g.name,
                    "gate_type": g.gate_type,
                    "inputs": list(g.inputs),
                    "output": g.output,
                }
                for g in self.gates
            ],
            "constants": dict(self.constants),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class Transition:
    """One Mealy transition entry for (present_state, coin_input)."""

    next_state: str
    release: int
    change: int = 0


@dataclass
class StateTable:
    """Mealy Finite-State Machine specification for a vending machine."""

    name: str
    price: int
    coins: List[int]
    has_change_return: bool
    states: List[str]
    reset_state: str
    # transitions[present_state][coin_value] -> Transition
    transitions: Dict[str, Dict[int, Transition]]
    state_balances: Dict[str, int] = field(default_factory=dict)
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "price": self.price,
            "coins": list(self.coins),
            "has_change_return": self.has_change_return,
            "states": list(self.states),
            "reset_state": self.reset_state,
            "state_balances": dict(self.state_balances),
            "description": self.description,
            "transitions": {
                st: {
                    str(coin): {
                        "next_state": tr.next_state,
                        "release": tr.release,
                        "change": tr.change,
                    }
                    for coin, tr in edges.items()
                }
                for st, edges in self.transitions.items()
            },
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StateTable":
        transitions: Dict[str, Dict[int, Transition]] = {}
        raw_trans = data.get("transitions", {})
        for st, edges in raw_trans.items():
            transitions[str(st)] = {}
            if not isinstance(edges, dict):
                continue
            for coin_key, tr_data in edges.items():
                try:
                    coin_val = int(coin_key)
                except (TypeError, ValueError):
                    continue
                if isinstance(tr_data, dict):
                    transitions[str(st)][coin_val] = Transition(
                        next_state=str(tr_data.get("next_state", "")),
                        release=int(tr_data.get("release", 0)),
                        change=int(tr_data.get("change", 0)),
                    )
        raw_balances = data.get("state_balances", {})
        state_balances = {str(k): int(v) for k, v in raw_balances.items()} if isinstance(raw_balances, dict) else {}
        return cls(
            name=str(data.get("name", "vending_fsm")),
            price=int(data["price"]),
            coins=[int(c) for c in data["coins"]],
            has_change_return=bool(data.get("has_change_return", False)),
            states=[str(s) for s in data.get("states", [])],
            reset_state=str(data.get("reset_state", "")),
            transitions=transitions,
            state_balances=state_balances,
            description=str(data.get("description", "")),
        )


@dataclass
class VendingTask:
    """One benchmark task from the fixed P13 task set."""

    task_id: str
    title: str
    request_text: str
    price: int
    coins: List[int]
    has_change_return: bool
    max_seq_len: int = 5
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VendingTask":
        return cls(
            task_id=str(data["task_id"]),
            title=str(data["title"]),
            request_text=str(data["request_text"]),
            price=int(data["price"]),
            coins=[int(c) for c in data["coins"]],
            has_change_return=bool(data["has_change_return"]),
            max_seq_len=int(data.get("max_seq_len", 5)),
            notes=str(data.get("notes", "")),
        )


@dataclass
class StepTrace:
    """Single clock-cycle comparison between candidate design and reference."""

    step_index: int
    coin: int
    present_state: str
    expected_balance_before: int
    expected_release: int
    actual_release: int
    expected_change: int
    actual_change: int
    expected_balance_after: int
    actual_next_state: str


@dataclass
class TestReport:
    """Outcome of exhaustive verification against the hand-written reference model."""

    passed: bool
    total_sequences_tested: int
    total_steps_tested: int
    error_category: ErrorCategory
    summary: str
    failing_sequence: Optional[List[int]] = None
    failing_step_index: Optional[int] = None
    trace: List[StepTrace] = field(default_factory=list)
    equivalence_verified: bool = False
    checker_issues: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "total_sequences_tested": self.total_sequences_tested,
            "total_steps_tested": self.total_steps_tested,
            "error_category": self.error_category.value,
            "summary": self.summary,
            "failing_sequence": self.failing_sequence,
            "failing_step_index": self.failing_step_index,
            "trace": [asdict(t) for t in self.trace],
            "equivalence_verified": self.equivalence_verified,
            "checker_issues": list(self.checker_issues),
        }
