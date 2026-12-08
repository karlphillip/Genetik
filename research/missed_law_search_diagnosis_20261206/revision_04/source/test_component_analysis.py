import importlib.util
import json
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("component_analysis", HERE / "component_analysis.py")
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class ComponentMatcherTests(unittest.TestCase):
    def archived_before_equation(self, run_id, sequence):
        path = analysis.CAPTURES / run_id / "trace.jsonl"
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["sequence"] == sequence:
                self.assertEqual(row["type"], "fit")
                return row["before_equation"]
        self.fail(f"missing archived trace row {run_id} sequence {sequence}")

    def test_archived_false_negative_seed061_sequence3617(self):
        # At reviewed baseline 8367e05 the legacy variable/operator/size filters
        # skipped this subtree; x1/(x2*x1) simplifies to the target 1/x2.
        equation = self.archived_before_equation("feynman_I_13_12-202612061", 3617)
        self.assertIn("x1 / (x2 * x1)", equation)
        self.assertIn("reciprocal_x2", analysis.match_expression(equation, "I.13.12")["exact_components"])

    def test_archived_false_negative_seed063_sequence294(self):
        # At reviewed baseline 8367e05 the legacy filters skipped this subtree;
        # (x4/x3)/x4 simplifies to 1/x3 and has safe original divisors on [1,5]^5.
        equation = self.archived_before_equation("feynman_I_13_12-202612063", 294)
        self.assertIn("(x4 / x3) / x4", equation)
        self.assertIn("reciprocal_x3", analysis.match_expression(equation, "I.13.12")["exact_components"])

    def test_six_capture_reciprocal_earliest_prefit_sequences(self):
        result = analysis.regenerate_results()
        expected = {
            202612061: {"reciprocal_x3": 457, "reciprocal_x2": 3617},
            202612062: {"reciprocal_x3": 1854, "reciprocal_x2": 2114},
            202612063: {"reciprocal_x3": 294, "reciprocal_x2": 1617},
        }
        for run in result["runs"]:
            if run["law"] != "I.13.12":
                continue
            for component, sequence in expected[run["seed"]].items():
                support = run["earliest_support_by_component"].get(component)
                self.assertIsNotNone(support, (run["seed"], component))
                self.assertEqual(support["kind"], "trace_before")
                self.assertEqual(support["matches"]["exact_components"], [component])
                self.assertEqual(support["sequence"], sequence)
                self.assertEqual(support["kind"], "trace_before")
                self.assertEqual(support["matches"]["exact_components"], [component])

    def test_sine_terms_cancel_even_without_a_division(self):
        row = analysis.match_expression("x1 + sin(x4) - sin(x4)", "I.12.11")
        self.assertIn("x1", row["exact_components"])

    def test_witness_respects_sine_canonicalization(self):
        law = "I.13.12"
        name = "prefactor_x4_x0_x1"
        target = analysis.component_targets(law)[name]
        for zero in ("sin(0)", "sin(-x2) + sin(x2)"):
            equation = f"x4 * ((x0 + 1) * x1 - x1 + {zero})"
            with self.subTest(zero=zero):
                self.assertFalse(analysis.exact_rational_witness(equation, target))
                self.assertIn(name, analysis.match_expression(equation, law)["exact_components"])

    def test_unresolved_comparison_always_reaches_rational_cancellation(self):
        target = analysis.X[1]
        examples = (
            ("x1 + x2 - x2", analysis.sp.Add(analysis.X[1], analysis.X[2],
                                               -analysis.X[2], evaluate=False)),
            ("x1 + sin(x4) - sin(x4)", analysis.sp.Add(
                analysis.X[1], analysis.sp.sin(analysis.X[4]),
                -analysis.sp.sin(analysis.X[4]), evaluate=False)),
        )
        for source_text, value in examples:
            with self.subTest(source_text=source_text):
                analysis.matching_targets.cache_clear()
                with mock.patch.object(analysis, "exact_rational_witness", return_value=False), \
                        mock.patch.object(analysis.sp, "cancel", wraps=analysis.sp.cancel) as cancel:
                    matches = analysis.matching_targets(value, "I.12.11", ("x1",), source_text)
                self.assertIn("x1", matches)
                cancel.assert_called()

    def test_generated_seed061_sequence552_keeps_cancelled_x1_support(self):
        result = analysis.regenerate_results()
        run = next(r for r in result["runs"] if r["run_id"] == "feynman_I_12_11-202612061")
        observation = next(o for o in run["components_together_in_one_expression"]
                           if o.get("sequence") == 552)
        self.assertEqual(observation["matches"]["exact_support_subtrees"]["x1"],
                         "x0 * x1 / x0")
        self.assertIn("x1", observation["matches"]["exact_components"])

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
