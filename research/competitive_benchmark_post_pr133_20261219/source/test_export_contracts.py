"""Synthetic-only unit checks for the independent export boundary."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from capture_pysr_hof import capture
from independent_eval import complexity, evaluate, read_csv


class ExportContracts(unittest.TestCase):
    def test_strict_supported_operators_and_invalid_domains(self):
        x = np.asarray([[0.2, 0.4], [0.5, 0.7]], dtype=np.float64)
        out = evaluate("sin(x0) + sqrt(x1^2 + 0.25)", x)
        np.testing.assert_array_equal(out, np.sin(x[:, 0]) + np.sqrt(x[:, 1]**2 + .25))
        with self.assertRaises(ValueError):
            evaluate("log(x0)", np.asarray([[-1.0]]))
        with self.assertRaises(ValueError):
            evaluate("pow(x0, x1)", x)

    def test_hof_row_is_hash_bound_and_deadline_qualified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            train = root / "train.csv"
            train.write_text("x0,y\n0,1\n1,2\n", encoding="utf-8")
            out = root / "out" / "trial"
            out.mkdir(parents=True)
            hof = out / "hall_of_fame.csv"
            hof.write_text("complexity,loss,equation\n3,0,x0 + 1\n", encoding="utf-8")
            launch = out.parent / "launch.json"
            launch_ns = hof.stat().st_mtime_ns - 1_000_000
            launch.write_text(json.dumps({"run_id": "trial", "launch_epoch_ns": launch_ns}), encoding="utf-8")
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps({"status": "timed_out", "run_id": "trial"}), encoding="utf-8")
            result = capture("trial", "synthetic", 1, train, out.parent, receipt, launch, .01)
            self.assertEqual(result["status"], "captured")
            self.assertAlmostEqual(result["training_mse_independent"], 0.0)
            self.assertEqual(result["process_status"], "timed_out")
            self.assertEqual(result["hof_sha256"], __import__("hashlib").sha256(hof.read_bytes()).hexdigest())
            launch.write_text(json.dumps({"run_id": "trial", "launch_epoch_ns": hof.stat().st_mtime_ns - 20_000_000}), encoding="utf-8")
            result = capture("trial", "synthetic", 1, train, out.parent, receipt, launch, .01)
            self.assertEqual(result["status"], "invalid_export")

    def test_hof_missing_schema_or_malformed_equation_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            train = root / "train.csv"
            train.write_text("x0,y\n0,1\n1,2\n", encoding="utf-8")
            output = root / "out" / "trial"
            output.mkdir(parents=True)
            hof = output / "hall_of_fame.csv"
            launch = output.parent / "launch.json"
            launch.write_text(json.dumps({"run_id": "trial", "launch_epoch_ns": 1}), encoding="utf-8")
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps({"status": "completed", "run_id": "trial"}), encoding="utf-8")
            hof.write_text("complexity,loss,other\n3,0,x0+1\n", encoding="utf-8")
            result = capture("trial", "synthetic", 1, train, output.parent, receipt, launch, 10.0)
            self.assertEqual(result["status"], "invalid_export")
            hof.write_text("complexity,loss,equation\n3,0,bad(\n", encoding="utf-8")
            hof.touch()
            result = capture("trial", "synthetic", 1, train, output.parent, receipt, launch, 10.0)
            self.assertEqual(result["status"], "invalid_export")

    def test_complexity_definition_is_stable(self):
        nodes, depth, operators = complexity("sin(x0) + x1*x1")
        self.assertEqual(nodes, 6)
        self.assertGreaterEqual(depth, 3)
        self.assertEqual(operators["sin"], 1)


if __name__ == "__main__":
    unittest.main()
