"""Exact Quine-McCluskey Boolean Logic Minimizer with Don't-Care Support.

Used both for:
  1. Synthesizing minimized gate-level SOP circuits from Mealy state tables.
  2. Computing exact gate counts & literal counts with vs. without don't-cares.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Set, Tuple


@dataclass(frozen=True)
class Implicant:
    """Binary implicant cube where '-' represents an eliminated literal."""

    pattern: str
    minterms: frozenset[int]

    def literal_count(self) -> int:
        return sum(1 for ch in self.pattern if ch != "-")

    def covers(self, minterm_bits: str) -> bool:
        return all(p == "-" or p == b for p, b in zip(self.pattern, minterm_bits))

    def to_expr(self, var_names: List[str]) -> str:
        lits: List[str] = []
        for ch, name in zip(self.pattern, var_names):
            if ch == "1":
                lits.append(name)
            elif ch == "0":
                lits.append(f"~{name}")
        return " & ".join(lits) if lits else "1"


@dataclass
class MinimizedSOP:
    """Minimized Sum-of-Products result for a single Boolean output."""

    var_names: List[str]
    implicants: List[Implicant]
    constant_value: int | None  # 0 or 1 if tautology/contradiction, else None
    expression: str
    literal_count: int
    and_gate_count: int
    or_gate_count: int


def _count_ones(bits: str) -> int:
    return bits.count("1")


def _combine_patterns(p1: str, p2: str) -> str | None:
    diff_idx = -1
    for i, (c1, c2) in enumerate(zip(p1, p2)):
        if c1 != c2:
            if c1 == "-" or c2 == "-" or diff_idx != -1:
                return None
            diff_idx = i
    if diff_idx == -1:
        return None
    return p1[:diff_idx] + "-" + p1[diff_idx + 1 :]


def generate_prime_implicants(num_vars: int, ones_and_dc: Iterable[int]) -> List[Implicant]:
    """Generate all prime implicants via tabular Quine-McCluskey merging."""
    terms = sorted(set(ones_and_dc))
    if not terms:
        return []

    groups: Dict[int, List[Implicant]] = {}
    for m in terms:
        b = format(m, f"0{num_vars}b")
        groups.setdefault(_count_ones(b), []).append(Implicant(b, frozenset([m])))

    primes: Dict[str, Implicant] = {}
    while groups:
        next_groups: Dict[int, Dict[str, Implicant]] = {}
        used: Set[str] = set()
        sorted_keys = sorted(groups.keys())
        for k in sorted_keys:
            if k + 1 not in groups:
                continue
            for imp1 in groups[k]:
                for imp2 in groups[k + 1]:
                    merged = _combine_patterns(imp1.pattern, imp2.pattern)
                    if merged is not None:
                        used.add(imp1.pattern)
                        used.add(imp2.pattern)
                        merged_m = imp1.minterms | imp2.minterms
                        ones_cnt = _count_ones(merged)
                        if merged not in next_groups.setdefault(ones_cnt, {}):
                            next_groups[ones_cnt][merged] = Implicant(merged, merged_m)

        for k in sorted_keys:
            for imp in groups[k]:
                if imp.pattern not in used:
                    primes[imp.pattern] = imp

        groups = {k: list(v.values()) for k, v in next_groups.items() if v}

    return list(primes.values())


def _select_exact_minimum_cover(
    uncovered: Set[int],
    candidates: List[Implicant],
) -> List[Implicant]:
    """Branch-and-bound exact minimum-cost cover (minimizes gate count then literal count)."""
    if not uncovered:
        return []

    # Prune candidates covering no uncovered minterms and perform dominance reduction
    active = [imp for imp in candidates if imp.minterms & uncovered]
    best_solution: List[Implicant] | None = None
    best_cost: Tuple[int, int] | None = None

    def cost_of(sol: List[Implicant]) -> Tuple[int, int]:
        return (len(sol), sum(imp.literal_count() for imp in sol))

    def search(rem: Set[int], chosen: List[Implicant]) -> None:
        nonlocal best_solution, best_cost
        if not rem:
            c = cost_of(chosen)
            if best_cost is None or c < best_cost:
                best_cost = c
                best_solution = list(chosen)
            return

        if best_cost is not None and len(chosen) >= best_cost[0]:
            return

        # Pick the uncovered minterm covered by the fewest active implicants (MRV heuristic)
        target = min(rem, key=lambda m: sum(1 for imp in active if m in imp.minterms))
        covering = [imp for imp in active if target in imp.minterms]
        # Prefer larger coverage / fewer literals first
        covering.sort(key=lambda imp: (-len(imp.minterms & rem), imp.literal_count(), imp.pattern))

        for imp in covering:
            if imp in chosen:
                continue
            new_rem = rem - imp.minterms
            chosen.append(imp)
            search(new_rem, chosen)
            chosen.pop()

    search(set(uncovered), [])
    return best_solution or []


def minimize_sop(
    var_names: List[str],
    minterms: Iterable[int],
    dont_cares: Iterable[int] = (),
) -> MinimizedSOP:
    """Minimize a Boolean function specified by minterms and don't-cares using Quine-McCluskey."""
    num_vars = len(var_names)
    m_set = set(minterms)
    dc_set = set(dont_cares) - m_set

    if not m_set:
        return MinimizedSOP(
            var_names=list(var_names),
            implicants=[],
            constant_value=0,
            expression="0",
            literal_count=0,
            and_gate_count=0,
            or_gate_count=0,
        )

    if len(m_set | dc_set) == (1 << num_vars):
        return MinimizedSOP(
            var_names=list(var_names),
            implicants=[Implicant("-" * num_vars, frozenset(m_set | dc_set))],
            constant_value=1,
            expression="1",
            literal_count=0,
            and_gate_count=0,
            or_gate_count=0,
        )

    primes = generate_prime_implicants(num_vars, m_set | dc_set)

    # Map each required minterm -> prime implicants covering it
    coverage: Dict[int, List[Implicant]] = {
        m: [p for p in primes if m in p.minterms] for m in sorted(m_set)
    }

    essential: List[Implicant] = []
    essential_patterns: Set[str] = set()
    covered: Set[int] = set()

    for m, cov_list in coverage.items():
        if len(cov_list) == 1:
            epi = cov_list[0]
            if epi.pattern not in essential_patterns:
                essential.append(epi)
                essential_patterns.add(epi.pattern)
                covered |= epi.minterms

    remaining = m_set - covered
    non_essential = [p for p in primes if p.pattern not in essential_patterns]
    extra = _select_exact_minimum_cover(remaining, non_essential)

    chosen = sorted(essential + extra, key=lambda imp: (imp.literal_count(), imp.pattern))
    if len(chosen) == 1 and chosen[0].literal_count() == 0:
        return MinimizedSOP(
            var_names=list(var_names),
            implicants=chosen,
            constant_value=1,
            expression="1",
            literal_count=0,
            and_gate_count=0,
            or_gate_count=0,
        )

    expr = " | ".join(f"({imp.to_expr(var_names)})" if imp.literal_count() > 1 and len(chosen) > 1 else imp.to_expr(var_names) for imp in chosen)
    literal_count = sum(imp.literal_count() for imp in chosen)
    and_gates = sum(1 for imp in chosen if imp.literal_count() > 1)
    or_gates = 1 if len(chosen) > 1 else 0

    return MinimizedSOP(
        var_names=list(var_names),
        implicants=chosen,
        constant_value=None,
        expression=expr,
        literal_count=literal_count,
        and_gate_count=and_gates,
        or_gate_count=or_gates,
    )


def evaluate_sop(sop: MinimizedSOP, assignment: Dict[str, int]) -> int:
    """Evaluate a MinimizedSOP directly on a variable assignment dictionary."""
    if sop.constant_value is not None:
        return sop.constant_value
    for imp in sop.implicants:
        match = True
        for ch, var in zip(imp.pattern, sop.var_names):
            if ch == "1" and assignment[var] != 1:
                match = False
                break
            if ch == "0" and assignment[var] != 0:
                match = False
                break
        if match:
            return 1
    return 0
