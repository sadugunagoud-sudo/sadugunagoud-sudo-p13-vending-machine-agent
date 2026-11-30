"""Python Gate-Level Digital Circuit Simulator and Netlist Validator.

Starter-template-compatible sequential & combinational gate-level simulator.
Implements synchronous Mealy FSM timing:
  1. Combinational logic evaluates from current flip-flop outputs Q(t) and primary inputs X(t).
  2. Primary Mealy outputs Z(t) = f_out(Q(t), X(t)) are sampled before the clock edge.
  3. On the rising clock edge, flip-flops latch next-state inputs into Q(t+1).
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple

from .models import CircuitMetrics, FlipFlopSpec, GateSpec, Netlist

SUPPORTED_GATES = {"NOT", "BUF", "AND", "OR", "NAND", "NOR", "XOR", "XNOR"}
SUPPORTED_FFS = {"DFF", "JKFF", "TFF"}


class NetlistError(ValueError):
    """Raised when a gate-level netlist fails structural validation."""


def evaluate_gate(gate_type: str, input_vals: List[int]) -> int:
    """Evaluate a single logic gate on binary (0/1) inputs."""
    g = gate_type.upper()
    if g == "NOT":
        if len(input_vals) != 1:
            raise NetlistError(f"NOT gate expects 1 input, got {len(input_vals)}")
        return 1 - input_vals[0]
    if g == "BUF":
        if len(input_vals) != 1:
            raise NetlistError(f"BUF gate expects 1 input, got {len(input_vals)}")
        return input_vals[0]
    if not input_vals:
        raise NetlistError(f"{g} gate expects at least 1 input")
    if g == "AND":
        return 1 if all(v == 1 for v in input_vals) else 0
    if g == "OR":
        return 1 if any(v == 1 for v in input_vals) else 0
    if g == "NAND":
        return 0 if all(v == 1 for v in input_vals) else 1
    if g == "NOR":
        return 0 if any(v == 1 for v in input_vals) else 1
    if g == "XOR":
        acc = 0
        for v in input_vals:
            acc ^= v
        return acc
    if g == "XNOR":
        acc = 0
        for v in input_vals:
            acc ^= v
        return 1 - acc
    raise NetlistError(f"Unsupported gate type: {gate_type}")


def validate_netlist(netlist: Netlist) -> Tuple[List[GateSpec], Dict[str, int]]:
    """Validate structural integrity of a netlist and return topologically sorted gates + depths.

    Checks:
      - Supported gate and flip-flop types
      - Unique signal drivers (no multiply-driven nets)
      - All gate inputs, flip-flop inputs, and primary outputs are driven
      - Combinational DAG is acyclic (no unclocked combinational feedback loops)
    """
    driven_sources: Dict[str, str] = {}

    for inp in netlist.primary_inputs:
        if inp in driven_sources:
            raise NetlistError(f"Signal '{inp}' declared multiple times")
        driven_sources[inp] = "primary_input"

    for cname, cval in netlist.constants.items():
        if cval not in (0, 1):
            raise NetlistError(f"Constant '{cname}' must be 0 or 1, got {cval}")
        if cname in driven_sources:
            raise NetlistError(f"Constant '{cname}' conflicts with existing signal")
        driven_sources[cname] = "constant"

    for ff in netlist.flip_flops:
        ff_type = ff.ff_type.upper()
        if ff_type not in SUPPORTED_FFS:
            raise NetlistError(f"Unsupported flip-flop type '{ff.ff_type}' on '{ff.name}'")
        if ff.q_output in driven_sources:
            raise NetlistError(f"Flip-flop Q output '{ff.q_output}' already driven")
        driven_sources[ff.q_output] = f"ff:{ff.name}"
        if ff.q_bar_output:
            if ff.q_bar_output in driven_sources:
                raise NetlistError(f"Flip-flop Q_bar output '{ff.q_bar_output}' already driven")
            driven_sources[ff.q_bar_output] = f"ff:{ff.name}"

    gate_by_output: Dict[str, GateSpec] = {}
    for gate in netlist.gates:
        gtype = gate.gate_type.upper()
        if gtype not in SUPPORTED_GATES:
            raise NetlistError(f"Unsupported gate type '{gate.gate_type}' on '{gate.name}'")
        if gtype in ("NOT", "BUF") and len(gate.inputs) != 1:
            raise NetlistError(f"Gate '{gate.name}' ({gtype}) requires exactly 1 input")
        if gtype not in ("NOT", "BUF") and len(gate.inputs) < 1:
            raise NetlistError(f"Gate '{gate.name}' ({gtype}) has no inputs")
        if gate.output in driven_sources:
            raise NetlistError(f"Signal '{gate.output}' has multiple drivers")
        driven_sources[gate.output] = f"gate:{gate.name}"
        gate_by_output[gate.output] = gate

    # Check all gate inputs are driven
    for gate in netlist.gates:
        for sig in gate.inputs:
            if sig not in driven_sources:
                raise NetlistError(f"Gate '{gate.name}' has floating/unconnected input '{sig}'")

    # Check all flip-flop inputs are driven
    for ff in netlist.flip_flops:
        ff_type = ff.ff_type.upper()
        required = {"DFF": ("D",), "JKFF": ("J", "K"), "TFF": ("T",)}[ff_type]
        for pin in required:
            if pin not in ff.inputs:
                raise NetlistError(f"Flip-flop '{ff.name}' ({ff_type}) missing pin '{pin}'")
            sig = ff.inputs[pin]
            if sig not in driven_sources:
                raise NetlistError(f"Flip-flop '{ff.name}' pin '{pin}' unconnected signal '{sig}'")

    # Check all primary outputs are driven
    for out in netlist.primary_outputs:
        if out not in driven_sources:
            raise NetlistError(f"Primary output '{out}' is not driven by any gate, FF, or input")

    # Topological sort over gates (Kahn's algorithm) & depth calculation
    indegree: Dict[str, int] = {}
    dependents: Dict[str, List[str]] = defaultdict(list)
    signal_depth: Dict[str, int] = {}

    for sig, src in driven_sources.items():
        if src == "primary_input" or src == "constant" or src.startswith("ff:"):
            signal_depth[sig] = 0

    for gate in netlist.gates:
        deps_on_gates = [sig for sig in set(gate.inputs) if sig in gate_by_output]
        indegree[gate.output] = len(deps_on_gates)
        for sig in deps_on_gates:
            dependents[sig].append(gate.output)

    queue: deque[str] = deque([out for out, deg in indegree.items() if deg == 0])
    sorted_gates: List[GateSpec] = []

    while queue:
        out_sig = queue.popleft()
        gate = gate_by_output[out_sig]
        sorted_gates.append(gate)
        max_in_depth = max(signal_depth[sig] for sig in gate.inputs)
        signal_depth[out_sig] = max_in_depth + 1
        for dep_out in dependents[out_sig]:
            indegree[dep_out] -= 1
            if indegree[dep_out] == 0:
                queue.append(dep_out)

    if len(sorted_gates) != len(netlist.gates):
        raise NetlistError("Combinational feedback loop detected in gate netlist")

    return sorted_gates, signal_depth


def compute_circuit_metrics(netlist: Netlist) -> CircuitMetrics:
    """Calculate structural hardware cost metrics (FF count, gate count, fan-in, depth)."""
    sorted_gates, signal_depth = validate_netlist(netlist)
    breakdown: Dict[str, int] = {}
    total_inputs = 0
    max_fan_in = 0
    for g in sorted_gates:
        gtype = g.gate_type.upper()
        breakdown[gtype] = breakdown.get(gtype, 0) + 1
        fan_in = len(g.inputs)
        total_inputs += fan_in
        if fan_in > max_fan_in:
            max_fan_in = fan_in

    max_depth = max(signal_depth.values(), default=0)
    return CircuitMetrics(
        flip_flop_count=len(netlist.flip_flops),
        gate_count=len(sorted_gates),
        gate_breakdown=breakdown,
        total_gate_inputs=total_inputs,
        max_fan_in=max_fan_in,
        combinational_depth=max_depth,
    )


class GateLevelSimulator:
    """Cycle-accurate Python gate-level simulator for sequential and combinational netlists."""

    def __init__(self, netlist: Netlist):
        self.netlist = netlist
        self.sorted_gates, self.signal_depth = validate_netlist(netlist)
        self.ff_state: Dict[str, int] = {}
        self.reset()

    def reset(self) -> None:
        """Reset all flip-flops to their configured reset values."""
        self.ff_state = {ff.name: int(ff.reset_val) & 1 for ff in self.netlist.flip_flops}

    def get_state_bits(self) -> Dict[str, int]:
        """Return a mapping of Q output signal name -> current bit value (0 or 1)."""
        return {ff.q_output: self.ff_state[ff.name] for ff in self.netlist.flip_flops}

    def get_state_tuple(self) -> Tuple[int, ...]:
        """Return ordered tuple of flip-flop Q values."""
        return tuple(self.ff_state[ff.name] for ff in self.netlist.flip_flops)

    def set_state_tuple(self, bits: Tuple[int, ...]) -> None:
        """Explicitly set flip-flop state bits (useful for unused-state recovery tests)."""
        if len(bits) != len(self.netlist.flip_flops):
            raise ValueError(f"Expected {len(self.netlist.flip_flops)} state bits, got {len(bits)}")
        for ff, bit in zip(self.netlist.flip_flops, bits):
            self.ff_state[ff.name] = int(bit) & 1

    def evaluate_combinational(self, inputs: Dict[str, int]) -> Dict[str, int]:
        """Compute all combinational node values given current FF state Q(t) and inputs X(t)."""
        signals: Dict[str, int] = {}
        for cname, cval in self.netlist.constants.items():
            signals[cname] = cval

        for pin in self.netlist.primary_inputs:
            if pin not in inputs:
                raise KeyError(f"Missing primary input '{pin}'")
            val = int(inputs[pin])
            if val not in (0, 1):
                raise ValueError(f"Primary input '{pin}' must be 0 or 1, got {val}")
            signals[pin] = val

        for ff in self.netlist.flip_flops:
            q_val = self.ff_state[ff.name]
            signals[ff.q_output] = q_val
            if ff.q_bar_output:
                signals[ff.q_bar_output] = 1 - q_val

        for gate in self.sorted_gates:
            in_vals = [signals[s] for s in gate.inputs]
            signals[gate.output] = evaluate_gate(gate.gate_type, in_vals)

        return signals

    def step(self, inputs: Dict[str, int]) -> Tuple[Dict[str, int], Tuple[int, ...], Tuple[int, ...]]:
        """Execute one clock cycle.

        Returns:
          (primary_outputs, state_before_clock, state_after_clock)
        """
        state_before = self.get_state_tuple()
        signals = self.evaluate_combinational(inputs)
        outputs = {out: signals[out] for out in self.netlist.primary_outputs}

        next_ff_state: Dict[str, int] = {}
        for ff in self.netlist.flip_flops:
            q_curr = self.ff_state[ff.name]
            ftype = ff.ff_type.upper()
            if ftype == "DFF":
                q_next = signals[ff.inputs["D"]]
            elif ftype == "TFF":
                t_val = signals[ff.inputs["T"]]
                q_next = (1 - q_curr) if t_val else q_curr
            elif ftype == "JKFF":
                j_val = signals[ff.inputs["J"]]
                k_val = signals[ff.inputs["K"]]
                if j_val == 0 and k_val == 0:
                    q_next = q_curr
                elif j_val == 0 and k_val == 1:
                    q_next = 0
                elif j_val == 1 and k_val == 0:
                    q_next = 1
                else:
                    q_next = 1 - q_curr
            else:
                raise NetlistError(f"Unsupported FF type: {ff.ff_type}")
            next_ff_state[ff.name] = q_next

        self.ff_state = next_ff_state
        state_after = self.get_state_tuple()
        return outputs, state_before, state_after
