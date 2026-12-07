import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("component_analysis", HERE / "component_analysis.py")
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class ComponentMatcherTests(unittest.TestCase):
    def test_both_frozen_formulas(self):
        a = analysis.match_expression("x4*x0*x1*(1/x3 - 1/x2)", "I.13.12")
        self.assertEqual(set(a["exact_components"]), {"prefactor_x4_x0_x1", "reciprocal_x3", "reciprocal_x2", "ordered_inverse_difference"})
        b = analysis.match_expression("x0*(x1 + x2*x3*sin(x4))", "I.12.11")
        self.assertEqual(set(b["exact_components"]), {"outer_x0", "x1", "sin_x4", "product_x2_x3_sin_x4", "sum_x1_plus_product"})

    def test_simplified_subtree_and_original_divisors(self):
        row = analysis.match_expression("x2/(x2*x3)", "I.13.12")
        self.assertIn("reciprocal_x3", row["exact_components"])
        unsafe = analysis.match_expression("((x2-3)/(x2*(x2-3)))", "I.13.12")
        self.assertNotIn("reciprocal_x2", unsafe["exact_components"])
        self.assertTrue(any(x["component"] == "reciprocal_x2" and x["source_divisors"] != "valid"
                            for x in unsafe["unsafe_simplified_component_subtrees"]))

    def test_archived_reciprocal_examples_are_shape_only(self):
        # Captured at I.13.12 seed 202612062, sequence 1460.
        row = analysis.match_expression("(x0 + ((x2 + (-4.1213620641591744)) * ((1.2655028994807171 / x2) + x3)))", "I.13.12")
        self.assertNotIn("reciprocal_x2", row["exact_components"])
        self.assertIn("reciprocal_denominator_shape", row["loose_structural_shapes"])
        archived = analysis.match_expression("((5.8488413925470528*x2)/((-2.6519652757865115-5.8865125270051415)*sin(sin(sin(x2))*((x0-x2)/x2))))", "I.13.12")
        self.assertIn("reciprocal_denominator_shape", archived["loose_structural_shapes"])

    def test_reversed_inverse_difference_is_not_exact(self):
        row = analysis.match_expression("1/x2 - 1/x3", "I.13.12")
        self.assertNotIn("ordered_inverse_difference", row["exact_components"])
        self.assertIn("inverse_difference_shape", row["loose_structural_shapes"])

    def test_extra_factor_is_not_exact_prefactor(self):
        row = analysis.match_expression("x4*x0*(x1*x2)", "I.13.12")
        self.assertNotIn("prefactor_x4_x0_x1", row["exact_components"])
        self.assertIn("prefactor_factors_with_possible_extras", row["loose_structural_shapes"])

    def test_elapsed_order_beats_source_grouping_seed061(self):
        root = analysis.CAPTURES / "feynman_I_13_12-202612061"
        timeline = analysis.observations(root, "I.13.12")
        i_trace = next(i for i, r in enumerate(timeline) if r["kind"] == "trace_before" and r["sequence"] == 300)
        i_snap = next(i for i, r in enumerate(timeline) if r["kind"] == "snapshot_leader" and r["generation"] == 2)
        self.assertLess(i_trace, i_snap)
        self.assertAlmostEqual(timeline[i_trace]["elapsed_seconds"], 2.887106)
        self.assertAlmostEqual(timeline[i_snap]["elapsed_seconds"], 3.80763)

    def test_equal_elapsed_has_deterministic_source_and_record_order(self):
        rows = [
            {"elapsed_seconds": 1.0, "phase_rank": 2, "sequence": None, "generation": 1, "candidate_index": 0},
            {"elapsed_seconds": 1.0, "phase_rank": 1, "sequence": 4, "generation": 1},
            {"elapsed_seconds": 1.0, "phase_rank": 0, "sequence": 4, "generation": 1},
            {"elapsed_seconds": 1.0, "phase_rank": 2, "sequence": None, "generation": 0, "candidate_index": 0},
        ]
        ordered = analysis.sort_observations(rows)
        self.assertEqual([(r["phase_rank"], r.get("sequence"), r.get("generation")) for r in ordered],
                         [(0, 4, 1), (1, 4, 1), (2, None, 0), (2, None, 1)])


if __name__ == "__main__":
    unittest.main()
