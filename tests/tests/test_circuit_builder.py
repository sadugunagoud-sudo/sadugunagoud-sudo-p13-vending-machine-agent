"""Unit tests for gate-level synthesis and don't-care optimization."""

import unittest

from src.hand_designs import build_hand_state_table, load_task_set
from src.tester import verify_vending_design


class TestCircuitBuilder(unittest.TestCase):
    def test_dont_care_optimization_never_increases_cost(self) -> None:
        tasks = load_task_set()
        for task in tasks:
            table = build_hand_state_table(task)
            rep_dc, synth_dc = verify_vending_design(table, task, use_dont_cares=True)
            rep_ndc, synth_ndc = verify_vending_design(table, task, use_dont_cares=False)
            self.assertTrue(rep_dc.passed and rep_ndc.passed)
            assert synth_dc is not None and synth_ndc is not None
            self.assertLessEqual(
                synth_dc.metrics.total_gate_inputs,
                synth_ndc.metrics.total_gate_inputs,
                f"{task.task_id}: don't-cares should not worsen total gate inputs",
            )


if __name__ == "__main__":
    unittest.main()
