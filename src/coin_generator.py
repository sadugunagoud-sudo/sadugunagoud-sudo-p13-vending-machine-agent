"""Exhaustive Coin-Sequence Generator for P13 Verification.

Generates all coin sequences up to length N (default N=5 per PDF Page 14)
plus targeted edge-case sequences for overpayment and repeated dispense cycles.
"""

from __future__ import annotations

from itertools import product
from typing import Iterable, List


def generate_coin_sequences(coins: Iterable[int], max_length: int = 5) -> List[List[int]]:
    """Return every non-empty coin sequence of length 1..max_length in length-first order."""
    coin_list = sorted(set(int(c) for c in coins))
    if max_length < 1:
        return []
    sequences: List[List[int]] = []
    for length in range(1, max_length + 1):
        for seq in product(coin_list, repeat=length):
            sequences.append(list(seq))
    return sequences


def count_coin_sequences(num_coins: int, max_length: int = 5) -> int:
    """Return exact number of non-empty sequences up to max_length."""
    return sum(num_coins**k for k in range(1, max_length + 1))
