"""Unit tests for the hand-written reference model, coin generator, checker, and tester."""

import unittest

from src.coin_generator import count_coin_sequences, generate_coin_sequences
from src.hand_designs import build_hand_state_table, load_task_set
from src.llm_client import inject_fault_into_table
from src.models import ErrorCategory
from src.reference_model import VendingReferenceModel
from src.state_table_checker import check_state_table
from src.tester import verify_vending_design


class TestReferenceAndTester(unittest.TestCase):
    def test_reference_model_overpay_and_reset(self) -> None:
        ref = VendingReferenceModel(price=15, valid_coins=[5, 10], has_change_return=True)
        res = ref.run_sequence([10, 10, 5, 10, 5])
        # Step 0: 0+10=10 (rel=0, chg=0, bal=10)
        # Step 1: 10+10=20 >= 15 (rel=1, chg=5, bal=0)
        # Step 2: 0+5=5 (rel=0, chg=0, bal=5)
        # Step 3: 5+10=15 >= 15 (rel=1, chg=0, bal=0)
        # Step 4: 0+5=5 (rel=0, chg=0, bal=5)
        self.assertEqual([(r.release, r.change, r.balance_after) for r in res], [
            (0, 0, 10),
            (1, 5, 0),
            (0, 0, 5),
            (1, 0, 0),
            (0, 0, 5),
        ])

    def test_coin_sequence_generator_counts(self) -> None:
        seqs_2 = generate_coin_sequences([5, 10], max_length=5)
        self.assertEqual(len(seqs_2), count_coin_sequences(2, 5))
        self.assertEqual(len(seqs_2), 62)

        seqs_3 = generate_coin_sequences([0, 5, 10], max_length=5)
        self.assertEqual(len(seqs_3), count_coin_sequences(3, 5))
        self.assertEqual(len(seqs_3), 363)

    def test_all_10_hand_baselines_pass_exhaustively(self) -> None:
        tasks = load_task_set()
        self.assertEqual(len(tasks), 10)
        for task in tasks:
            table = build_hand_state_table(task)
            chk = check_state_table(table, expected_coins=task.coins, require_change_field=task.has_change_return)
            self.assertTrue(chk.valid, f"{task.task_id} checker failed: {chk.issues}")
            report, synth = verify_vending_design(table, task, use_dont_cares=True)
            self.assertTrue(report.passed, f"{task.task_id} tester failed: {report.summary}")
            self.assertTrue(report.equivalence_verified)
            self.assertIsNotNone(synth)

    def test_error_diagnosis_for_all_five_fault_classes(self) -> None:
        tasks = {t.task_id: t for t in load_task_set()}
        cases = [
            ("T01", ErrorCategory.MISSING_TRANSITIONS),
            ("T01", ErrorCategory.WRONG_TOTAL_RELEASE),
            ("T03", ErrorCategory.NOT_RESET_AFTER_RELEASE),
            ("T06", ErrorCategory.OVERPAYMENT_MISHANDLED),
            ("T02", ErrorCategory.OUTPUT_ONE_CLOCK_LATE),
        ]
        for tid, fault in cases:
            task = tasks[tid]
            canonical = build_hand_state_table(task)
            faulty = inject_fault_into_table(canonical, fault)
            report, _ = verify_vending_design(faulty, task)
            self.assertFalse(report.passed)
            self.assertEqual(report.error_category, fault, f"Expected {fault}, got {report.error_category}: {report.summary}")


if __name__ == "__main__":
    unittest.main()
