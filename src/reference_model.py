"""Hand-Written Independent Reference Model for P13 Vending Machine FSM.

IMPORTANT (Programme Rule 3 / Page 2):
The reference model is written purely by hand using direct arithmetic balance tracking
(no AI calls, no gate-level netlist logic, no state-table lookup) so that it acts
as an independent oracle for verification.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Tuple


@dataclass(frozen=True)
class ReferenceStepResult:
    """Expected behavior of the vending machine for a single coin clock cycle."""

    coin: int
    balance_before: int
    release: int
    change: int
    balance_after: int


class VendingReferenceModel:
    """Independent arithmetic reference model for a Mealy coin-operated vending machine."""

    def __init__(self, price: int, valid_coins: Iterable[int], has_change_return: bool = False):
        if price <= 0:
            raise ValueError(f"Price must be positive, got {price}")
        self.price = int(price)
        self.valid_coins = tuple(sorted(set(int(c) for c in valid_coins)))
        if not self.valid_coins:
            raise ValueError("valid_coins must not be empty")
        self.has_change_return = bool(has_change_return)
        self.balance = 0

    def reset(self) -> None:
        """Reset accumulated balance to zero."""
        self.balance = 0

    def step(self, coin: int) -> ReferenceStepResult:
        """Process one coin event and return expected Mealy outputs and post-coin balance."""
        coin = int(coin)
        if coin not in self.valid_coins:
            raise ValueError(f"Invalid coin {coin}; expected one of {self.valid_coins}")

        bal_before = self.balance
        new_total = bal_before + coin

        if new_total >= self.price:
            release = 1
            change = (new_total - self.price) if self.has_change_return else 0
            bal_after = 0  # Machine resets immediately upon dispensing
        else:
            release = 0
            change = 0
            bal_after = new_total

        self.balance = bal_after
        return ReferenceStepResult(
            coin=coin,
            balance_before=bal_before,
            release=release,
            change=change,
            balance_after=bal_after,
        )

    def run_sequence(self, coins: Iterable[int]) -> List[ReferenceStepResult]:
        """Reset machine and evaluate a full sequence of coin inputs."""
        self.reset()
        return [self.step(c) for c in coins]

    def reachable_balances(self) -> List[int]:
        """Compute all canonical balance values strictly less than price reachable from 0."""
        seen = {0}
        frontier = [0]
        while frontier:
            b = frontier.pop(0)
            for c in self.valid_coins:
                nxt = b + c
                if 0 <= nxt < self.price and nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        return sorted(seen)
