#!/usr/bin/env python3
"""Synthetic regressions for the r08 assessment-only path."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
R07_SOURCE = HERE.parents[1] / "revision_07/source"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(R07_SOURCE))

from supplemental_assessment import (  # noqa: E402
    availability_fields, bounded_symbolic_check, normalized_score,
    read_csv, symbolic_cache_key, validate_saved_runner_receipts,
)
from verify_assessment import (  # noqa: E402
    build as build_saved_assessment, validate_classification_partition,
)


class SupplementalAssessmentTests(unittest.TestCase):
    def test_returned_export_and_captured_equation_availability_are_independent(self):
        value = availability_fields(False, True)
        self.assertFalse(value["returned_runner_export_available"])
        self.assertTrue(value["eligible_captured_equations_available"])

    def test_normalization_uses_training_targets_and_reports_mse(self):
        mse, nrmse, scale = normalized_score([2.0, 3.0], [1.0, 3.0], [2.0, 2.0])
        self.assertEqual(mse, 0.5)
        self.assertAlmostEqual(nrmse, (0.5 ** 0.5) / 2.0)
        self.assertEqual(scale, 2.0)

    def test_frozen_csv_y_target_column_is_read(self):
        rows = ["x0,x1,x2,x3,x4,y", "1,2,3,4,5,6"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.csv"
            path.write_text("\n".join(rows) + "\n")
            x, y = read_csv(path)
        self.assertEqual(x, [[1.0, 2.0, 3.0, 4.0, 5.0]])
        self.assertEqual(y, [6.0])

    def test_frozen_inverse_distance_law_is_proved_with_valid_source_divisors(self):
        result = bounded_symbolic_check(
            "feynman_I_13_12", "x4*x0*x1*(1/x3 - 1/x2)", 2.0)
        self.assertEqual(result["source_divisor_status"], "valid")
        self.assertEqual(result["symbolic_equivalence"], "proved")
        self.assertEqual(result["exact_discovery_status"], "proved")

    def test_frozen_multiplicative_sine_law_is_proved(self):
        result = bounded_symbolic_check(
            "feynman_I_12_11", "x0*(x1 + x2*x3*sin(x4))", 2.0)
        self.assertEqual(result["source_divisor_status"], "valid")
        self.assertEqual(result["symbolic_equivalence"], "proved")

    def test_invalid_source_divisor_cannot_be_an_exact_witness(self):
        result = bounded_symbolic_check(
            "feynman_I_13_12", "x4*x0*x1*(1/x3 - 1/x2) + 0/(x1-3)", 2.0)
        self.assertEqual(result["source_divisor_status"], "invalid")
        self.assertEqual(result["exact_discovery_status"], "invalid_source_divisor")

    def test_symbolic_cache_requires_matching_task_domain_and_expression(self):
        expression = "x0*(x1 + x2*x3*sin(x4))"
        self.assertEqual(symbolic_cache_key("feynman_I_12_11", expression),
                         symbolic_cache_key("feynman_I_12_11", expression))
        self.assertNotEqual(symbolic_cache_key("feynman_I_12_11", expression),
                            symbolic_cache_key("feynman_I_13_12", expression))
        self.assertNotEqual(symbolic_cache_key("feynman_I_12_11", expression),
                            symbolic_cache_key("feynman_I_12_11", expression + "+0"))

    def test_assessment_cli_scores_before_exact_stage(self):
        source = (HERE / "supplemental_assessment.py").read_text()
        self.assertIn('elif args.stage == "assessment":\n        score_selected(args)\n        assess_exact(args)', source)
        self.assertIn('INVENTORY_FILE = REVISION / "inputs/verified-captures.binding.json"', source)

    def test_receipt_inventory_preserves_nine_pipeline_receipts_and_six_searches(self):
        records = [{"run_id": "synthetic-pysr-capture-qual-prospective-20261211-r07"},
                   {"run_id": "campaign-verifier"}, {"run_id": "campaign-scorer"}]
        records.extend([{"run_id": f"{task}-{seed}"} for task in
                        ("feynman_I_13_12", "feynman_I_12_11") for seed in
                        (202612061, 202612062, 202612063)])
        validate_saved_runner_receipts(records)
        with self.assertRaises(ValueError):
            validate_saved_runner_receipts(records[:-1])

    def test_archived_assessment_has_six_separate_export_and_capture_outcomes(self):
        result = build_saved_assessment()
        self.assertEqual(len(result["slots"]), 6)
        self.assertEqual(result["exact_assessment"]["slot_level_exact_discovery"], "6/6")
        self.assertEqual(result["exact_assessment"]["slot_level_numerical_recovery_at_1e-6"], "6/6")
        self.assertEqual(result["exact_assessment"]["classification_counts"], {
            "proved": 13, "disproved": 403, "unresolved": 8, "inspected": 424,
        })
        self.assertEqual(result["pinned_runtime_source_evidence"]["symbolic_regression_git_tree_sha1"],
                         "8e0d7abcac61502142da0e66ee500eef27df49be")
        for row in result["slots"]:
            self.assertEqual(row["termination_status"], "timed_out")
            self.assertFalse(row["returned_runner_export_available"])
            self.assertTrue(row["eligible_captured_equations_available"])
            self.assertEqual(row["exact_discovery"], "proved")

    def test_symbolic_classifications_must_partition_inspected_pool(self):
        validate_classification_partition(13, 403, 8, 424)
        with self.assertRaisesRegex(ValueError, "do not sum"):
            validate_classification_partition(13, 403, 12, 424)


if __name__ == "__main__":
    unittest.main()
