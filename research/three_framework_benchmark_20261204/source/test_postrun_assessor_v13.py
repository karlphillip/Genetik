"""Offline post-run regressions for frozen exports and scorer field aliases."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
ASSESS_PATH = Path(__file__).with_name("assess_postrun_v13.py")
spec = importlib.util.spec_from_file_location("study_assess", ASSESS_PATH)
assess = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assess)


class PostrunAssessorRegression(unittest.TestCase):
    def test_saved_failing_pysr_sinusoid_evaluates_numerically(self):
        study = Path(__file__).resolve().parents[1]
        run_id = "sinusoidal-pysr-84126001"
        prior_rows = [json.loads(line) for line in (study / "outputs/final-v10/frozen-winners.jsonl").read_text().splitlines()]
        prior = next(row for row in prior_rows if row["run_id"] == run_id)
        self.assertIn("TypeError:", prior["native_result"]["capture_error"])
        frozen_rows = [json.loads(line) for line in (study / "outputs/final-v3/frozen-winners.jsonl").read_text().splitlines()]
        saved = next(row for row in frozen_rows if row["run_id"] == run_id)
        expression = saved["expression"]
        x = np.asarray([[-1.0], [-0.5], [0.0], [0.5], [1.0]], dtype=float)
        _, symbolic, predict = assess.parse(expression, ("x0",))
        values = predict(x)
        self.assertTrue(np.issubdtype(np.asarray(values).dtype, np.number))
        self.assertTrue(np.isfinite(values).all())
        self.assertEqual(symbolic.has(__import__("sympy").sin), True)
        # Independent direct NumPy transcription of the saved expression.
        expected = ((np.sin(x[:, 0] * 2.0999999960705655 + 0.3500000009090198) - 0.27046218009625006) * 0.900000000414911) + 0.04341596130101609
        np.testing.assert_allclose(values, expected, rtol=0, atol=1e-15)


    def test_null_capture_time_is_missing_not_a_freeze_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "synthetic-pysr-timeout"
            run.mkdir()
            (run / "receipt.json").write_text('{"synthetic":true}\n')
            (run / "stdout.bin").write_bytes(b"synthetic timeout record")
            config = {
                "run_ids": ["synthetic-pysr-timeout"],
                "run_metadata": {
                    "synthetic-pysr-timeout": {
                        "task": "synthetic",
                        "framework": "PySR",
                        "seed": 1,
                        "method": "ordinary_search",
                    }
                },
                "output_path": str(root / "winners.jsonl"),
            }
            row = {
                "run_id": "synthetic-pysr-timeout",
                "framework": "PySR",
                "expression": None,
                "capture_elapsed_seconds": None,
                "capture_error": "synthetic unavailable capture clock",
            }
            with patch.object(assess, "read_run", return_value=(
                run,
                {"status": "timed_out", "target_wall_seconds": 120.0, "returncode": -9},
                row,
            )):
                result = assess.freeze_winners(config, root)
            saved = json.loads((root / "winners.jsonl").read_text())
            self.assertEqual(result["winner_rows"], 1)
            self.assertFalse(saved["equation_saved_by_deadline"])
            self.assertIsNone(saved["expression"])
            self.assertIsNone(saved["native_result"]["capture_elapsed_seconds"])

    def test_control_metadata_does_not_enter_search_standings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "synthetic-control"
            run.mkdir()
            (run / "receipt.json").write_text('{"synthetic":true}\n')
            (run / "stdout.bin").write_bytes(b"synthetic control record")
            config = {
                "run_ids": ["synthetic-control"],
                "run_metadata": {
                    "synthetic-control": {
                        "kind": "control", "task": "rational",
                        "framework": "GenetikRationalControl", "seed": 0,
                    }
                },
                "output_path": str(root / "control-winner.jsonl"),
            }
            with patch.object(assess, "read_run", return_value=(
                run, {"status": "completed", "target_wall_seconds": 1.0},
                {"run_id": "synthetic-control", "expression": None,
                 "capture_elapsed_seconds": None},
            )):
                assess.freeze_winners(config, root)
            saved = json.loads((root / "control-winner.jsonl").read_text())
            self.assertEqual(saved["method"], "rational_control")

    def test_control_equation_alias_is_frozen_from_completed_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "synthetic-control"
            run.mkdir()
            (run / "receipt.json").write_text('{"synthetic":true}\n')
            (run / "stdout.bin").write_bytes(b"synthetic completed control record")
            config = {
                "run_ids": ["synthetic-control"],
                "run_metadata": {"synthetic-control": {
                    "kind": "control", "task": "rational",
                    "framework": "GenetikRationalControl", "seed": 0,
                }},
                "output_path": str(root / "control-winner.jsonl"),
            }
            row = {"run_id": "synthetic-control", "equation": "x0",
                   "capture_elapsed_seconds": 0.05,
                   "public_model_predictions": [0.0, 1.0]}
            with patch.object(assess, "read_run", return_value=(
                run, {"status": "completed", "target_wall_seconds": 0.2}, row,
            )):
                assess.freeze_winners(config, root)
            saved = json.loads((root / "control-winner.jsonl").read_text())
            self.assertEqual(saved["method"], "rational_control")
            self.assertTrue(saved["equation_saved_by_deadline"])
            self.assertEqual(saved["expression"], "x0")

    def test_control_public_model_predictions_alias_is_compared(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train = root / "train.csv"
            heldout = root / "heldout.csv"
            train.write_text("x0,y\n-1,-1\n0,0\n1,1\n")
            heldout.write_text("x0,y\n-0.5,-0.5\n0.5,0.5\n")
            row = {"task": "rational", "framework": "GenetikRationalControl",
                   "seed": 0, "method": "rational_control", "expression": "x0",
                   "native_result": {"public_model_predictions": [-1.0, 0.0, 1.0]}}
            scored = assess.score_record(row, train, heldout)
            check = scored["training_public_prediction_check"]
            self.assertEqual(check["rows_compared"], 3)
            self.assertEqual(check["mismatches"], 0)
            self.assertEqual(check["maximum_absolute_difference"], 0.0)

    def test_native_genetik_powi_export_evaluates_as_integer_power(self):
        _, _, predict = assess.parse("(1 + 2*x0) / (2 + powi(x0,2))", ("x0",))
        x = np.asarray([[-1.0], [0.0], [1.0]])
        np.testing.assert_array_equal(predict(x), np.asarray([-1/3, 0.5, 1.0]))

    def test_multivariate_polynomial_divisor_assessment_is_supported(self):
        tree, _, _ = assess.parse("1 / (3 + x0 + x1)", ("x0", "x1"))
        divisor = next(assess.source_divisors(tree))
        result = assess.poly_domain_status(divisor, 2)
        self.assertEqual(result["status"], "valid")

    def test_signed_numeric_literal_is_one_terminal(self):
        tree, _, _ = assess.parse("x0 + (-2)", ("x0",))
        self.assertEqual(assess.common_node_count(tree), 3)
        power_tree, _, _ = assess.parse("powi(x0,2)", ("x0",))
        self.assertEqual(assess.common_node_count(power_tree), 3)

    def test_rendered_nodes_match_assessment_and_reject_wrong_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scorecard.md"
            row = {"task": "polynomial", "framework": "Genetik", "seed": 84126001,
                   "common_expression_nodes_signed_numeric_literal_is_one_terminal": 3}
            header = '| Task | Seed | Framework | Nodes | Process status |\n|---|---:|---|---:|---|\n'
            path.write_text(header + '| polynomial | 84126001 | Genetik | 3 | completed |\n')
            self.assertEqual(assess.verify_rendered_nodes(path, [row])["status"], "passed")
            path.write_text(header + '| polynomial | 84126001 | Genetik | 4 | completed |\n')
            check = assess.verify_rendered_nodes(path, [row])
            self.assertEqual(check["status"], "failed")

    def test_synthetic_aggregation_creates_nested_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assessment = root / "assessment.jsonl"
            rows = []
            for task in assess.TASKS:
                for framework in assess.FRAMEWORKS:
                    for seed in assess.SEEDS:
                        rows.append({
                            "task": task, "framework": framework, "seed": seed,
                            "method": "ordinary_search", "process_status": "completed",
                            "expression": "x0", "recovered": False,
                            "normalized_heldout_rmse_rmse_over_max_1_training_target_rms": 1.0,
                            "native_result": {}, "domain_validity": "uncertain",
                            "structural_equivalence_with_original_domain": "uncertain",
                        })
            for task in ("rational", "mixed"):
                rows.append({
                    "task": task, "framework": "GenetikRationalControl", "seed": 0,
                    "method": "rational_control", "process_status": "completed",
                    "expression": None, "recovered": False,
                    "normalized_heldout_rmse_rmse_over_max_1_training_target_rms": None,
                    "native_result": {}, "process_tree_cpu_seconds": 1,
                    "total_elapsed_seconds": 1,
                })
            assessment.write_text("".join(json.dumps(row) + "\n" for row in rows))
            scorecard = root / "nested" / "scorecard.md"
            aggregate = root / "nested" / "aggregate.json"
            result = assess.aggregate({
                "assessment_path": str(assessment), "base_sha": "0" * 40,
                "scorecard_path": str(scorecard), "aggregate_path": str(aggregate),
            })
            self.assertEqual(result["status"], "passed")
            self.assertTrue(scorecard.is_file())
            self.assertTrue(aggregate.is_file())

    def test_frozen_seed_matrix_matches_campaign(self):
        self.assertEqual(assess.SEEDS, (84126001, 84126002, 84126003, 84126004))

    def test_cpu_uses_complete_bounded_process_group(self):
        value, source = assess.process_group_cpu_seconds({
            "process_group_cpu_seconds": 91.84,
            "worker_process_tree_cpu_seconds": 5.27,
            "target_cpu_seconds": 91.84,
        })
        self.assertEqual(value, 91.84)
        self.assertEqual(source, "bounded process-group CPU")
        self.assertEqual(assess.process_group_cpu_seconds({"target_cpu_seconds": 2.5})[0], 2.5)

    def test_synthetic_sinusoid_with_numeric_constants_has_float_predictions(self):
        _, _, predict = assess.parse("sin(x0 + 0.125)", ("x0",))
        x = np.asarray([[-1.0], [0.0], [1.0]], dtype=float)
        np.testing.assert_array_equal(predict(x), np.sin(x[:, 0] + 0.125))


if __name__ == "__main__":
    unittest.main()
