"""Unit tests for the exact Quine-McCluskey Boolean minimizer."""

import unittest

from src.minimizer import evaluate_sop, minimize_sop


class TestQuineMcCluskeyMinimizer(unittest.TestCase):
    def test_p13_release_with_and_without_dont_cares(self) -> None:
        # T01 release output: vars (Q1, Q0, X), minterms {3,4,5}, don't cares {6,7}
        vars_ = ["Q1", "Q0", "X"]
        sop_dc = minimize_sop(vars_, minterms=[3, 4, 5], dont_cares=[6, 7])
        sop_nodc = minimize_sop(vars_, minterms=[3, 4, 5], dont_cares=[])

        # With don't-cares: Q1 | (Q0 & X) -> 3 literals, 1 AND + 1 OR
        self.assertEqual(sop_dc.literal_count, 3)
        self.assertLess(sop_dc.literal_count, sop_nodc.literal_count)

        for m in range(6):
            bits = {"Q1": (m >> 2) & 1, "Q0": (m >> 1) & 1, "X": m & 1}
            expected = 1 if m in {3, 4, 5} else 0
            self.assertEqual(evaluate_sop(sop_dc, bits), expected)
            self.assertEqual(evaluate_sop(sop_nodc, bits), expected)

    def test_cyclic_core_exact_cover(self) -> None:
        # Classic cyclic function without essential prime implicants
        vars_ = ["A", "B", "C"]
        minterms = [0, 1, 2, 5, 6, 7]
        sop = minimize_sop(vars_, minterms=minterms)
        self.assertEqual(len(sop.implicants), 3)
        for m in range(8):
            bits = {"A": (m >> 2) & 1, "B": (m >> 1) & 1, "C": m & 1}
            self.assertEqual(evaluate_sop(sop, bits), 1 if m in minterms else 0)

    def test_constant_zero_and_one(self) -> None:
        vars_ = ["A", "B"]
        sop0 = minimize_sop(vars_, minterms=[])
        sop1 = minimize_sop(vars_, minterms=[0, 1, 2], dont_cares=[3])
        self.assertEqual(sop0.constant_value, 0)
        self.assertEqual(sop1.constant_value, 1)


if __name__ == "__main__":
    unittest.main()
