"""Gate-Level Circuit Builder for P13 Mealy Vending Machine FSMs.

Synthesizes any valid Mealy StateTable into a structural Netlist (D flip-flops
plus minimized AND/OR/NOT gates) using the Quine-McCluskey minimizer.
Also provides a clean wrapper to run coin sequences directly on GateLevelSimulator.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from .minimizer import MinimizedSOP, minimize_sop
from .models import CircuitMetrics, FlipFlopSpec, GateSpec, Netlist, StateTable
from .simulator import GateLevelSimulator, compute_circuit_metrics


@dataclass
class SynthesizedFSM:
    """Bundled synthesized gate-level netlist, Boolean equations, and encoding tables."""

    state_table: StateTable
    netlist: Netlist
    metrics: CircuitMetrics
    state_to_bits: Dict[str, Tuple[int, ...]]
    bits_to_state: Dict[Tuple[int, ...], str]
    coin_to_bits: Dict[int, Tuple[int, ...]]
    input_vars: List[str]
    state_vars: List[str]
    change_unit: int
    change_bit_width: int
    equations: Dict[str, MinimizedSOP]

    def encode_coin(self, coin: int) -> Dict[str, int]:
        bits = self.coin_to_bits[coin]
        return {var: bit for var, bit in zip(self.input_vars, bits)}

    def decode_outputs(self, raw_outputs: Dict[str, int]) -> Tuple[int, int]:
        rel = raw_outputs["REL"]
        if not self.state_table.has_change_return or self.change_bit_width == 0:
            return rel, 0
        units = 0
        for idx in range(self.change_bit_width):
            bit_val = raw_outputs[f"CHG{self.change_bit_width - 1 - idx}"]
            units = (units << 1) | bit_val
        return rel, units * self.change_unit

    def decode_state(self, state_bits: Tuple[int, ...]) -> str:
        return self.bits_to_state.get(state_bits, f"UNKNOWN_{''.join(str(b) for b in state_bits)}")


def _bit_width_for_count(count: int) -> int:
    if count <= 1:
        return 1
    return math.ceil(math.log2(count))


def _encode_states(table: StateTable) -> Tuple[Dict[str, Tuple[int, ...]], Dict[Tuple[int, ...], str], int]:
    """Assign binary codes with reset_state fixed to all-zeros (00...0)."""
    ordered_states = [table.reset_state] + [s for s in table.states if s != table.reset_state]
    n_ff = _bit_width_for_count(len(ordered_states))
    s2b: Dict[str, Tuple[int, ...]] = {}
    b2s: Dict[Tuple[int, ...], str] = {}
    for idx, st in enumerate(ordered_states):
        bits = tuple((idx >> (n_ff - 1 - b)) & 1 for b in range(n_ff))
        s2b[st] = bits
        b2s[bits] = st
    return s2b, b2s, n_ff


def _encode_coins(coins: List[int]) -> Tuple[Dict[int, Tuple[int, ...]], List[str]]:
    sorted_coins = sorted(set(coins))
    n_in = _bit_width_for_count(len(sorted_coins))
    in_vars = [f"X{n_in - 1 - i}" for i in range(n_in)]
    c2b: Dict[int, Tuple[int, ...]] = {}
    for idx, coin in enumerate(sorted_coins):
        bits = tuple((idx >> (n_in - 1 - b)) & 1 for b in range(n_in))
        c2b[coin] = bits
    return c2b, in_vars


def _compute_change_encoding(table: StateTable) -> Tuple[int, int]:
    """Return (change_unit_gcd, change_bit_width)."""
    if not table.has_change_return:
        return 1, 0
    nonzero_changes: Set[int] = set()
    for st in table.states:
        for coin in table.coins:
            tr = table.transitions[st][coin]
            if tr.change > 0:
                nonzero_changes.add(tr.change)
    if not nonzero_changes:
        return 1, 0
    unit = math.gcd(*nonzero_changes)
    max_units = max(c // unit for c in nonzero_changes)
    width = max(1, max_units.bit_length())
    return unit, width


def build_gate_level_fsm(
    table: StateTable,
    use_dont_cares: bool = True,
    name_suffix: str = "",
) -> SynthesizedFSM:
    """Synthesize a Mealy StateTable into a gate-level Netlist via Quine-McCluskey minimization."""
    s2b, b2s, n_ff = _encode_states(table)
    c2b, in_vars = _encode_coins(table.coins)
    b2c = {bits: coin for coin, bits in c2b.items()}

    state_vars = [f"Q{n_ff - 1 - i}" for i in range(n_ff)]
    all_vars = state_vars + in_vars
    n_vars = len(all_vars)

    change_unit, chg_width = _compute_change_encoding(table)
    chg_vars = [f"CHG{chg_width - 1 - i}" for i in range(chg_width)]

    next_state_vars = [f"D{n_ff - 1 - i}" for i in range(n_ff)]
    target_names = next_state_vars + ["REL"] + chg_vars

    minterms: Dict[str, List[int]] = {t: [] for t in target_names}
    dont_cares: List[int] = []

    for row_idx in range(1 << n_vars):
        s_bits = tuple((row_idx >> (n_vars - 1 - i)) & 1 for i in range(n_ff))
        c_bits = tuple((row_idx >> (len(in_vars) - 1 - j)) & 1 for j in range(len(in_vars)))

        if s_bits not in b2s or c_bits not in b2c:
            if use_dont_cares:
                dont_cares.append(row_idx)
            # If not using don't-cares, unused rows default to 0 (transition to reset_state, REL=0, CHG=0)
            continue

        present_state = b2s[s_bits]
        coin = b2c[c_bits]
        tr = table.transitions[present_state][coin]
        ns_bits = s2b[tr.next_state]

        for i, d_var in enumerate(next_state_vars):
            if ns_bits[i] == 1:
                minterms[d_var].append(row_idx)

        if tr.release == 1:
            minterms["REL"].append(row_idx)

        if table.has_change_return and chg_width > 0:
            chg_units = tr.change // change_unit
            for i, chg_var in enumerate(chg_vars):
                bit_val = (chg_units >> (chg_width - 1 - i)) & 1
                if bit_val == 1:
                    minterms[chg_var].append(row_idx)

    # Run Quine-McCluskey minimization for every next-state & output function
    equations: Dict[str, MinimizedSOP] = {}
    for target in target_names:
        equations[target] = minimize_sop(all_vars, minterms[target], dont_cares)

    # Convert minimized SOP equations into a shared gate-level netlist
    gates: List[GateSpec] = []
    constants: Dict[str, int] = {}
    inverted_signals: Dict[str, str] = {}
    gate_counter = 0

    def ensure_constant(val: int) -> str:
        cname = f"CONST_{val}"
        constants[cname] = val
        return cname

    def get_inverted(var: str) -> str:
        if var not in inverted_signals:
            inv_name = f"{var}_n"
            gates.append(GateSpec(name=f"NOT_{var}", gate_type="NOT", inputs=(var,), output=inv_name))
            inverted_signals[var] = inv_name
        return inverted_signals[var]

    def next_gate_id(prefix: str) -> str:
        nonlocal gate_counter
        gate_counter += 1
        return f"{prefix}_{gate_counter}"

    # Emit gates for each target signal
    target_drivers: Dict[str, str] = {}
    for target in target_names:
        sop = equations[target]
        if sop.constant_value is not None:
            const_sig = ensure_constant(sop.constant_value)
            # Use BUF to drive distinct named target signal cleanly
            gates.append(GateSpec(name=next_gate_id(f"BUF_{target}"), gate_type="BUF", inputs=(const_sig,), output=target))
            target_drivers[target] = target
            continue

        term_signals: List[str] = []
        for idx, imp in enumerate(sop.implicants):
            lits: List[str] = []
            for ch, var in zip(imp.pattern, all_vars):
                if ch == "1":
                    lits.append(var)
                elif ch == "0":
                    lits.append(get_inverted(var))
            if not lits:
                term_signals.append(ensure_constant(1))
            elif len(lits) == 1:
                term_signals.append(lits[0])
            else:
                if len(sop.implicants) == 1:
                    and_out = target
                else:
                    and_out = f"{target}_p{idx}"
                gates.append(
                    GateSpec(
                        name=next_gate_id(f"AND_{target}"),
                        gate_type="AND",
                        inputs=tuple(lits),
                        output=and_out,
                    )
                )
                term_signals.append(and_out)

        if len(term_signals) == 1:
            if term_signals[0] != target:
                gates.append(
                    GateSpec(
                        name=next_gate_id(f"BUF_{target}"),
                        gate_type="BUF",
                        inputs=(term_signals[0],),
                        output=target,
                    )
                )
        else:
            gates.append(
                GateSpec(
                    name=next_gate_id(f"OR_{target}"),
                    gate_type="OR",
                    inputs=tuple(term_signals),
                    output=target,
                )
            )
        target_drivers[target] = target

    flip_flops = [
        FlipFlopSpec(
            name=f"FF_{i}",
            ff_type="DFF",
            inputs={"D": next_state_vars[i]},
            q_output=state_vars[i],
            reset_val=0,
        )
        for i in range(n_ff)
    ]

    netlist = Netlist(
        name=f"{table.name}{name_suffix}",
        primary_inputs=list(in_vars),
        primary_outputs=["REL"] + chg_vars,
        flip_flops=flip_flops,
        gates=gates,
        constants=constants,
        metadata={
            "price": table.price,
            "coins": list(table.coins),
            "has_change_return": table.has_change_return,
            "use_dont_cares": use_dont_cares,
            "state_encoding": {st: "".join(str(b) for b in bits) for st, bits in s2b.items()},
            "coin_encoding": {str(c): "".join(str(b) for b in bits) for c, bits in c2b.items()},
            "change_unit": change_unit,
        },
    )
    metrics = compute_circuit_metrics(netlist)
    return SynthesizedFSM(
        state_table=table,
        netlist=netlist,
        metrics=metrics,
        state_to_bits=s2b,
        bits_to_state=b2s,
        coin_to_bits=c2b,
        input_vars=in_vars,
        state_vars=state_vars,
        change_unit=change_unit,
        change_bit_width=chg_width,
        equations=equations,
    )


def simulate_synthesized_sequence(
    synth: SynthesizedFSM,
    coin_seq: List[int],
) -> List[Tuple[str, int, int, str]]:
    """Run a coin sequence on the gate-level Python simulator.

    Returns list of (present_state, release, change, next_state) per coin.
    """
    sim = GateLevelSimulator(synth.netlist)
    results: List[Tuple[str, int, int, str]] = []
    for coin in coin_seq:
        in_bits = synth.encode_coin(coin)
        raw_out, state_before, state_after = sim.step(in_bits)
        rel, chg = synth.decode_outputs(raw_out)
        results.append(
            (
                synth.decode_state(state_before),
                rel,
                chg,
                synth.decode_state(state_after),
            )
        )
    return results
