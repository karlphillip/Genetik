"""Receipt binding, infrastructure classification, and aggregate timing coverage."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assess


def write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")
    return path


class ExecutionBindings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.train = self.root / "train.csv"
        self.train.write_text("x0,y\n0,0\n1,1\n", encoding="utf-8")
        self.digest = hashlib.sha256(self.train.read_bytes()).hexdigest()
        self.run = {"run_id": "r-A", "task": "t", "task_family": "recent",
                    "configuration": "A", "seed": 7, "training_artifact": "train",
                    "training_sha256": self.digest, "training_path": str(self.train),
                    "assessment_artifact": "assessment", "assessment_sha256": "a" * 64,
                    "dimensions": 1, "training_rows": 2, "grammar_family": "recent"}
        binding = {"run_id": "r-A", "task": "t", "framework": "Genetik",
                   "configuration": "A", "protocol_seed": 7, "framework_seed": 7,
                   "framework_seed_mapping": "protocol_seed unchanged",
                   "training_artifact": "train", "training_sha256": self.digest}
        self.candidate = {"run_id": "r-A", "task": "t", "framework": "Genetik",
            "configuration": "A", "config": "A", "seed": 7, "framework_seed": 7,
            "framework_seed_mapping": "protocol_seed unchanged",
            "protocol_binding": binding, "training_artifact": "train",
            "training_sha256": self.digest, "expression": "x0",
            "native_training_predictions": [0.0, 1.0], "training_mse": 0.0,
            "adapter_cpu_seconds": 1.25, "adapter_elapsed_seconds": 1.5,
            "dispatch_status": "completed", "adapter_exit_code": 0}

    def tearDown(self):
        self.tmp.cleanup()

    def verify(self, candidate=None, *, status="completed"):
        candidate = candidate or self.candidate
        run_root = self.root / "protocol" / "runs" / self.run["run_id"]
        candidate_path = self.root / "candidates" / self.run["run_id"] / "candidate.json"
        write(candidate_path, candidate)
        output_path = write(run_root / "outputs.json", candidate)
        digest = hashlib.sha256(output_path.read_bytes()).hexdigest()
        write(run_root / "receipt.json", {"run_id": self.run["run_id"], "status": status,
            "worker_process_tree_cpu_seconds": 2.5, "charged_cpu_seconds": 2.8,
            "target_wall_seconds": 3.0, "charged_wall_seconds": 3.4,
            "output_slots": {"candidate_outputs": {"path": str(output_path), "sha256": digest}}})
        matrix = write(self.root / "matrix.json", {"runs": [self.run]})
        output = self.root / "verified.jsonl"
        assess.verify({"matrix_path": str(matrix), "candidate_root": str(candidate_path.parent.parent),
                       "protocol_root": str(self.root / "protocol"), "output_path": str(output)})
        return json.loads(output.read_text().splitlines()[0])

    def test_candidate_claims_and_receipt_cpu_elapsed_are_bound(self):
        row = self.verify()
        self.assertEqual(row["verification_status"], "verified")
        self.assertEqual(row["process_tree_cpu_seconds"], 2.5)
        self.assertEqual(row["charged_cpu_seconds"], 2.8)
        self.assertEqual(row["elapsed_seconds"], 3.0)
        self.assertEqual(row["adapter_cpu_seconds"], 1.25)

    def test_wrong_protocol_seed_and_configuration_are_execution_failures(self):
        for field, value in (("seed", 8), ("configuration", "B"), ("config", "B")):
            candidate = dict(self.candidate, **{field: value})
            with self.subTest(field=field):
                self.assertEqual(self.verify(candidate)["verification_status"],
                                 "execution_binding_failure")

    def test_receipt_identity_and_framework_seed_mapping_are_bound(self):
        row = self.verify()
        receipt = self.root / "protocol" / "runs" / "r-A" / "receipt.json"
        payload = json.loads(receipt.read_text())
        payload["run_id"] = "different-run"
        write(receipt, payload)
        output = self.root / "verified-receipt-mismatch.jsonl"
        assess.verify({"matrix_path": str(self.root / "matrix.json"),
            "candidate_root": str(self.root / "candidates"),
            "protocol_root": str(self.root / "protocol"), "output_path": str(output)})
        self.assertEqual(json.loads(output.read_text()) ["verification_status"],
                         "execution_binding_failure")
        candidate = dict(self.candidate)
        candidate.pop("framework_seed_mapping")
        self.assertEqual(self.verify(candidate)["verification_status"],
                         "execution_binding_failure")

    def test_outer_timeout_without_candidate_is_scored_as_search_timeout(self):
        self.verify(status="timed_out")
        candidate_path = self.root / "candidates" / "r-A" / "candidate.json"
        candidate_path.unlink()
        output_path = self.root / "protocol" / "runs" / "r-A" / "outputs.json"
        output_path.unlink()
        receipt_path = self.root / "protocol" / "runs" / "r-A" / "receipt.json"
        receipt = json.loads(receipt_path.read_text())
        receipt["output_slots"] = {}
        write(receipt_path, receipt)
        output = self.root / "outer-timeout.jsonl"
        assess.verify({"matrix_path": str(self.root / "matrix.json"),
            "candidate_root": str(self.root / "candidates"),
            "protocol_root": str(self.root / "protocol"), "output_path": str(output)})
        row = json.loads(output.read_text().splitlines()[0])
        self.assertEqual(row["execution_integrity_status"], "verified_timeout_without_export")
        self.assertEqual(row["verification_status"], "search_timeout")

    def test_receipt_candidate_hash_mismatch_is_not_mathematical_failure(self):
        self.verify()
        candidate_path = self.root / "candidates" / "r-A" / "candidate.json"
        candidate = json.loads(candidate_path.read_text())
        candidate["expression"] = "0"
        write(candidate_path, candidate)
        matrix = self.root / "matrix.json"
        output = self.root / "verified-again.jsonl"
        assess.verify({"matrix_path": str(matrix), "candidate_root": str(candidate_path.parent.parent),
                       "protocol_root": str(self.root / "protocol"), "output_path": str(output)})
        row = json.loads(output.read_text().splitlines()[0])
        self.assertEqual(row["verification_status"], "execution_binding_failure")
        self.assertIn("inconsistent", row["execution_integrity_status"])

    def test_assessment_hash_mismatch_raises_integrity_error_before_scoring(self):
        row = self.verify()
        verified = write(self.root / "verified.jsonl", row)
        assessment = self.root / "assessment.csv"
        assessment.write_text("x0,y\n0.5,0.5\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "assessment artifact integrity mismatch"):
            assess.score({"verified_path": str(verified), "tasks": [{"task": "t",
                "training_path": str(self.train), "assessment_path": str(assessment),
                "assessment_sha256": "0" * 64, "assessment_artifact": "assessment"}],
                "output_path": str(self.root / "scores.json")})

    def test_aggregate_reports_adapter_cpu_and_direct_BC_framework_pairs(self):
        rows = []
        for config in ("A", "B", "C", "PySR", "PyOperon"):
            rows.append({"task": "t", "seed": 7, "configuration": config,
                "primary_recovery": config in {"B", "PySR"}, "heldout_mse": 0.0,
                "normalized_rmse": 0.0, "recovered_historical_nrmse": False,
                "recovered_recent_mse": True, "verification_status": "verified",
                "process_tree_cpu_seconds": None, "charged_cpu_seconds": None,
                "elapsed_seconds": None, "adapter_cpu_seconds": 2.0,
                "startup_seconds": 0.2, "search_and_fit_seconds": 1.5,
                "export_seconds": 0.3,
                "adapter_record": {"initializer_status": "success" if config == "C" else None}})
        out = self.root / "aggregate.json"
        score_lines = self.root / "scores.jsonl"
        score_lines.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        report = assess.aggregate_rows(rows, out)
        summary = next(x for x in report["workload_summary"] if x["configuration"] == "B")
        self.assertEqual(summary["median_adapter_cpu_seconds"], 2.0)
        comparisons = {(x["baseline"], x["candidate"]) for x in report["paired_comparisons"]}
        self.assertIn(("B", "PySR"), comparisons)
        self.assertIn(("C", "PyOperon"), comparisons)


if __name__ == "__main__":
    unittest.main()
