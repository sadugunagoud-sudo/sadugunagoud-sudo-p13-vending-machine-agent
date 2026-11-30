"""Unit tests for the Python gate-level simulator and netlist validator."""

import unittest

from src.models import FlipFlopSpec, GateSpec, Netlist
from src.simulator import GateLevelSimulator, NetlistError, compute_circuit_metrics


class TestGateLevelSimulator(unittest.TestCase):
    def test_combinational_gates_and_metrics(self) -> None:
        net = Netlist(
            name="comb_demo",
            primary_inputs=["A", "B"],
            primary_outputs=["Y_AND", "Y_XOR", "Y_NAND"],
            flip_flops=[],
            gates=[
                GateSpec("g1", "AND", ("A", "B"), "Y_AND"),
                GateSpec("g2", "XOR", ("A", "B"), "Y_XOR"),
                GateSpec("g3", "NOT", ("Y_AND",), "Y_NAND"),
            ],
        )
        metrics = compute_circuit_metrics(net)
        self.assertEqual(metrics.flip_flop_count, 0)
        self.assertEqual(metrics.gate_count, 3)
        self.assertEqual(metrics.max_fan_in, 2)
        self.assertEqual(metrics.combinational_depth, 2)

        sim = GateLevelSimulator(net)
        out, _, _ = sim.step({"A": 1, "B": 1})
        self.assertEqual(out, {"Y_AND": 1, "Y_XOR": 0, "Y_NAND": 0})
        out, _, _ = sim.step({"A": 1, "B": 0})
        self.assertEqual(out, {"Y_AND": 0, "Y_XOR": 1, "Y_NAND": 1})

    def test_mealy_timing_and_dff(self) -> None:
        # Simple Mealy toggle detector: output Z = Q & X, next D = Q ^ X
        net = Netlist(
            name="mealy_dff",
            primary_inputs=["X"],
            primary_outputs=["Z"],
            flip_flops=[FlipFlopSpec("FF0", "DFF", {"D": "D0"}, "Q0", reset_val=0)],
            gates=[
                GateSpec("g_z", "AND", ("Q0", "X"), "Z"),
                GateSpec("g_d", "XOR", ("Q0", "X"), "D0"),
            ],
        )
        sim = GateLevelSimulator(net)
        # Cycle 0: Q0=0, X=1 -> Z=0 (immediately), Q0 latches to 1
        out0, bef0, aft0 = sim.step({"X": 1})
        self.assertEqual((out0["Z"], bef0, aft0), (0, (0,), (1,)))
        # Cycle 1: Q0=1, X=1 -> Z=1 (Mealy immediate output), Q0 latches to 0
        out1, bef1, aft1 = sim.step({"X": 1})
        self.assertEqual((out1["Z"], bef1, aft1), (1, (1,), (0,)))

    def test_jkff_and_tff(self) -> None:
        net = Netlist(
            name="jk_t_demo",
            primary_inputs=["IN"],
            primary_outputs=["Q_JK", "Q_T"],
            flip_flops=[
                FlipFlopSpec("JK0", "JKFF", {"J": "IN", "K": "CONST_1"}, "Q_JK", reset_val=0),
                FlipFlopSpec("T0", "TFF", {"T": "IN"}, "Q_T", reset_val=0),
            ],
            gates=[],
            constants={"CONST_1": 1},
        )
        sim = GateLevelSimulator(net)
        _, _, aft = sim.step({"IN": 1})
        self.assertEqual(aft, (1, 1))
        _, _, aft = sim.step({"IN": 1})
        self.assertEqual(aft, (0, 0))

    def test_rejects_floating_input(self) -> None:
        net = Netlist(
            name="floating",
            primary_inputs=["A"],
            primary_outputs=["Y"],
            flip_flops=[],
            gates=[GateSpec("g1", "AND", ("A", "MISSING_PIN"), "Y")],
        )
        with self.assertRaises(NetlistError):
            GateLevelSimulator(net)

    def test_rejects_combinational_loop(self) -> None:
        net = Netlist(
            name="comb_loop",
            primary_inputs=["A"],
            primary_outputs=["N2"],
            flip_flops=[],
            gates=[
                GateSpec("g1", "AND", ("A", "N2"), "N1"),
                GateSpec("g2", "OR", ("N1", "A"), "N2"),
            ],
        )
        with self.assertRaises(NetlistError):
            GateLevelSimulator(net)


if __name__ == "__main__":
    unittest.main()
