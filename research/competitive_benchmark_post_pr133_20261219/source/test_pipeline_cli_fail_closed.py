"""CLI-level qualification gates must fail closed on missing or misbound exports."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pipeline_stage
from test_pipeline_qualification import write


class QualificationCliFailClosed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.train = self.root / "train.json"
        self.assess = self.root / "assess.json"
        write(self.train, {"rows": [{"inputs": [0.0], "expected": 0.0},
                                    {"inputs": [1.0], "expected": 0.0}]})
        write(self.assess, {"rows": [{"inputs": [0.5], "expected": 0.0}]})
        self.manifest = {"preflight_id": "cli-contract", "qualification": True,
            "expected_run_count": 1,
            "controls": [{"id": "ctrl", "training": {"id": "train", "path": str(self.train),
                         "sha256": pipeline_stage.sha(self.train)},
                         "assessment": {"id": "assessment", "path": str(self.assess),
                         "sha256": pipeline_stage.sha(self.assess)}}],
            "runs": [{"run_id": "ctrl-A-seed-9", "control_id": "ctrl", "method": "A",
                      "task": "ctrl", "task_family": "recent", "configuration": "A",
                      "seed": 9, "training_artifact": "train",
                      "assessment_artifact": "assessment"}]}
        self.manifest_path = write(self.root / "manifest.json", self.manifest)
        self.candidate_path = self.root / "candidate.json"
        self.output = self.root / "output.json"
        self._cli("runner", "--manifest", self.manifest_path, "--output", self.candidate_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _cli(self, stage, *args, succeeds=True):
        command = [sys.executable, str(HERE / "pipeline_stage.py"), stage,
                   "--manifest", str(self.manifest_path), *map(str, args)]
        result = subprocess.run(command, text=True, capture_output=True)
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def _verify(self, candidates, succeeds=False):
        path = write(self.root / "candidates.json", candidates)
        return self._cli("verifier", "--candidate-output", path, "--output", self.output,
                         succeeds=succeeds)

    def test_valid_cli_qualification_passes_and_missing_candidate_fails(self):
        candidates = json.loads(self.candidate_path.read_text())
        self._verify(candidates, succeeds=True)
        self._verify([], succeeds=False)

    def test_timed_out_candidate_without_expression_fails_qualification(self):
        candidates = json.loads(self.candidate_path.read_text())
        candidates[0]["expression"] = None
        candidates[0]["dispatch_status"] = "timed_out"
        self._verify(candidates)

    def test_wrong_protocol_seed_and_configuration_fail_through_cli(self):
        for field, value in (("seed", 10), ("configuration", "B"), ("config", "B")):
            candidates = json.loads(self.candidate_path.read_text())
            candidates[0][field] = value
            with self.subTest(field=field):
                self._verify(candidates)

    def test_production_qualification_manifest_accepts_single_adapter_configuration_claim(self):
        # prepare_program.py's frozen qualification manifest sets
        # qualification=true and the public field `configuration`. PySR and
        # PyOperon do not emit the redundant legacy `config` alias.
        manifest = {"qualification": True, "runs": [{"run_id": "qual-pysr",
            "task": "qualification_historical", "task_family": "historical",
            "configuration": "PySR", "seed": 31, "framework": "PySR",
            "training_path": str(self.root / "train.csv"),
            "training_artifact": "train", "training_sha256": "training-digest"}]}
        run = manifest["runs"][0]
        (self.root / "train.csv").write_text("x0,y\n0,0\n1,0\n", encoding="utf-8")
        import hashlib
        run["training_sha256"] = hashlib.sha256((self.root / "train.csv").read_bytes()).hexdigest()
        candidate = {"run_id": "qual-pysr", "task": "qualification_historical",
            "framework": "PySR", "configuration": "PySR", "seed": 31,
            "framework_seed": 31, "framework_seed_mapping": "protocol_seed modulo 2**32",
            "training_artifact": "train", "training_sha256": run["training_sha256"],
            "expression": "0", "native_training_predictions": [0.0, 0.0],
            "protocol_binding": {"run_id": "qual-pysr", "task": "qualification_historical",
                "framework": "PySR", "configuration": "PySR", "protocol_seed": 31,
                "framework_seed": 31, "framework_seed_mapping": "protocol_seed modulo 2**32",
                "training_artifact": "train", "training_sha256": run["training_sha256"]}}
        candidate_path = write(self.root / "qual-candidates.json", [candidate])
        manifest_path = write(self.root / "qual-manifest.json", manifest)
        self.manifest_path = manifest_path
        self._cli("verifier", "--candidate-output", candidate_path,
                  "--output", self.root / "qual-verified.json", succeeds=True)
        # The alternate claim is still exact and accepted; disagreement or no
        # claim remains rejected by the same frozen manifest.
        candidate["config"] = "wrong"
        bad = write(self.root / "qual-bad-candidates.json", [candidate])
        self._cli("verifier", "--candidate-output", bad,
                  "--output", self.root / "qual-bad.json", succeeds=False)

    def _ordinary_campaign(self):
        train = self.root / "ordinary-train.csv"
        assessment = self.root / "ordinary-assessment.csv"
        train.write_text("x0,y\n0,0\n1,1\n", encoding="utf-8")
        assessment.write_text("x0,y\n0.5,0.5\n", encoding="utf-8")
        import hashlib
        digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        run = {"run_id": "ordinary-A", "task": "ordinary", "task_family": "recent",
            "configuration": "A", "seed": 11, "training_path": str(train),
            "training_artifact": "ordinary-training", "training_sha256": digest(train),
            "assessment_artifact": "ordinary-assessment", "assessment_sha256": digest(assessment)}
        candidate = {"run_id": run["run_id"], "task": run["task"], "framework": "Genetik",
            "configuration": "A", "config": "A", "seed": 11, "expression": "x0",
            "candidate_status": "available", "dispatch_status": "completed",
            "native_training_predictions": [0.0, 1.0], "adapter_cpu_seconds": 1.25,
            "adapter_elapsed_seconds": 1.5, "import_startup_seconds": 0.1,
            "search_and_fit_seconds": 0.9, "export_seconds": 0.2,
            "initializer_called": False, "initializer_status": "not_enabled"}
        candidate_path = write(self.root / "ordinary-candidates.json", [candidate])
        manifest_path = write(self.root / "ordinary-manifest.json", {"runs": [run]})
        bundle_path = write(self.root / "ordinary-bundle.json", {"datasets": {"ordinary": {
            "id": run["assessment_artifact"], "path": str(assessment),
            "sha256": run["assessment_sha256"]}}})
        return run, candidate_path, manifest_path, bundle_path

    def test_ordinary_campaign_integrity_mismatches_fail_cli_not_math_score(self):
        run, candidate_path, manifest_path, bundle_path = self._ordinary_campaign()
        self.manifest_path = manifest_path
        verified_path = self.root / "ordinary-verified.json"
        self._cli("verifier", "--candidate-output", candidate_path,
                  "--output", verified_path)
        candidates = json.loads(candidate_path.read_text())
        # Tampering after verification is an evidence-integrity failure.
        candidates[0]["expression"] = "0"
        tampered = write(self.root / "ordinary-tampered.json", candidates)
        self._cli("scorer", "--candidate-output", tampered,
                  "--verified-receipts", verified_path,
                  "--assessment-bundle", bundle_path,
                  "--output", self.root / "ordinary-scores.json", succeeds=False)
        # An assessment digest mismatch is likewise fatal to the campaign,
        # including ordinary manifests without a preflight_id.
        broken_run = dict(run, assessment_sha256="0" * 64)
        broken_manifest = write(self.root / "ordinary-broken-manifest.json", {"runs": [broken_run]})
        self.manifest_path = broken_manifest
        self._cli("scorer", "--candidate-output", candidate_path,
                  "--verified-receipts", verified_path,
                  "--assessment-bundle", bundle_path,
                  "--output", self.root / "ordinary-broken-scores.json", succeeds=False)

    def test_ordinary_cli_timing_reaches_aggregate(self):
        run, candidate_path, manifest_path, bundle_path = self._ordinary_campaign()
        self.manifest_path = manifest_path
        verified_path = self.root / "ordinary-timing-verified.json"
        self._cli("verifier", "--candidate-output", candidate_path,
                  "--output", verified_path)
        # Actual receipt shape written by bounded_process/research_execution,
        # copied from the disposable receipt into the scorer's bound record.
        candidates = json.loads(candidate_path.read_text())
        candidates[0].update({"process_tree_cpu_seconds": 1.7,
            "charged_cpu_seconds": 2.0, "elapsed_seconds": 2.1,
            "charged_elapsed_seconds": 2.4})
        candidate_path = write(self.root / "ordinary-timing-candidates.json", candidates)
        # Re-verify after binding timing fields so candidate hash remains exact.
        self._cli("verifier", "--candidate-output", candidate_path,
                  "--output", verified_path)
        scored_path = self.root / "ordinary-timing-scores.json"
        import hashlib
        execution_receipt = write(self.root / "ordinary-outer-receipt.json", {
            "protocol_sha256": "a" * 64, "run_id": run["run_id"],
            "invocation_id": "bounded-invocation-1", "status": "completed",
            "worker_process_tree_cpu_seconds": 1.8, "charged_cpu_seconds": 2.1,
            "target_wall_seconds": 2.2, "charged_wall_seconds": 2.5,
            "peak_process_group_rss_bytes": 33_554_432,
            "output_slots": {"candidate_outputs": {"sha256": hashlib.sha256(
                candidate_path.read_bytes()).hexdigest()}}})
        self._cli("scorer", "--candidate-output", candidate_path,
            "--verified-receipts", verified_path, "--assessment-bundle", bundle_path,
            "--execution-receipts", execution_receipt,
            "--output", scored_path)
        score = json.loads(scored_path.read_text())[0]
        self.assertEqual(score["process_tree_cpu_seconds"], 1.8)
        self.assertEqual(score["charged_cpu_seconds"], 2.1)
        self.assertEqual(score["adapter_cpu_seconds"], 1.25)
        self.assertEqual(score["startup_seconds"], 0.1)
        self.assertEqual(score["search_and_fit_seconds"], 0.9)
        self.assertEqual(score["export_seconds"], 0.2)
        self.assertEqual(score["initializer_status"], "not_enabled")
        aggregate_path = self.root / "ordinary-timing-aggregate.json"
        self._cli("aggregator", "--scores-input", scored_path, "--output", aggregate_path)
        report = json.loads(aggregate_path.read_text())
        summary = next(x for x in report["workload_summary"] if x["configuration"] == "A")
        self.assertEqual(summary["median_process_tree_cpu_seconds"], 1.8)
        self.assertEqual(summary["median_adapter_cpu_seconds"], 1.25)

    def test_outer_costs_include_unsuccessful_searches(self):
        import hashlib
        run, candidates, manifest, bundle = self._ordinary_campaign()
        self.manifest_path = manifest
        base = json.loads(candidates.read_text())[0]
        verified = self.root / "verified.json"
        scores = self.root / "scores.json"
        receipts, paths, runs = [], [], []
        for i, changes in enumerate((
            {},
            {"expression": None, "dispatch_status": "timed_out", "candidate_status": "missing_export"},
            {"native_training_predictions": [0.0, 5.0]},
        )):
            identity = {"run_id": f"ordinary-{i}", "seed": 11 + i}
            runs.append({**run, **identity})
            path = write(self.root / f"result-{i}.json", {**base, **identity, **changes})
            paths.append(path)
            receipts.append(write(self.root / f"receipt-{i}.json", {
                "protocol_sha256": "a" * 64, "run_id": identity["run_id"],
                "invocation_id": f"invocation-{i}", "status": "completed",
                "worker_process_tree_cpu_seconds": 1.8, "charged_cpu_seconds": 2.1,
                "target_wall_seconds": 2.2, "charged_wall_seconds": 2.5,
                "output_slots": {"candidate_outputs": {
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}}}))
        write(manifest, {"runs": runs})
        self._cli("verifier", "--candidate-output", *paths, "--output", verified)
        args = ("--candidate-output", *paths, "--verified-receipts", verified,
                "--assessment-bundle", bundle, "--execution-receipts", *receipts,
                "--output", scores)
        self._cli("scorer", *args)
        rows = json.loads(scores.read_text())
        self.assertEqual([r["verification_status"] for r in rows],
                         ["verified", "missing_export", "inconsistent_export"])
        for row in rows:
            self.assertEqual(row.get("process_tree_cpu_seconds"), 1.8)
            self.assertEqual(row.get("charged_cpu_seconds"), 2.1)
            self.assertEqual(row.get("elapsed_seconds"), 2.2)
        aggregate = self.root / "aggregate.json"
        self._cli("aggregator", "--scores-input", scores, "--output", aggregate)
        summary = next(r for r in json.loads(aggregate.read_text())["workload_summary"]
                       if r["configuration"] == "A")
        self.assertAlmostEqual(summary["recovery_per_process_cpu_second"], 1 / 5.4)
        bad = json.loads(receipts[1].read_text())
        bad["output_slots"]["candidate_outputs"]["sha256"] = "0" * 64
        write(receipts[1], bad)
        self._cli("scorer", *args, succeeds=False)

    def test_process_rate_requires_complete_process_cpu(self):
        from assess import aggregate_rows
        for second in (None, 0, -1):
            rows = [{"task": "t", "seed": i, "configuration": "A",
                     "primary_recovery": i == 0, "process_tree_cpu_seconds": cpu,
                     "adapter_cpu_seconds": 1.25, "verification_status": "verified"}
                    for i, cpu in enumerate((1.8, second))]
            report = aggregate_rows(rows, self.root / "incomplete.json")
            summary = next(r for r in report["workload_summary"] if r["configuration"] == "A")
            self.assertIsNone(summary["recovery_per_process_cpu_second"])

    def test_preflight_scorer_binds_each_run_to_its_own_assessment(self):
        # This follows the production fixture contract with two distinct
        # training/assessment associations. The last control is deliberately
        # distinct so a leaked loop-local `dataset` is visible.
        controls = []
        runs = []
        for task, train_y, assess_y in (("first", [0.0, 0.0], [0.0]),
                                        ("last", [2.0, 2.0], [2.0])):
            train = self.root / f"{task}-training.json"
            assess = self.root / f"{task}-assessment.json"
            write(train, {"control_id": task, "role": "training", "rows": [
                {"inputs": [0.0], "expected": train_y[0]},
                {"inputs": [1.0], "expected": train_y[1]}]})
            write(assess, {"control_id": task, "role": "assessment", "rows": [
                {"inputs": [0.5], "expected": assess_y[0]}]})
            controls.append({"id": task,
                "training": {"id": f"{task}-training", "path": str(train),
                             "sha256": pipeline_stage.sha(train)},
                "assessment": {"id": f"{task}-assessment", "path": str(assess),
                               "sha256": pipeline_stage.sha(assess)}})
            runs.append({"run_id": f"{task}-A-17", "control_id": task,
                "method": "A", "seed": 17, "training_artifact": f"{task}-training",
                "assessment_artifact": f"{task}-assessment"})
        manifest = {"preflight_id": "two-assessment-bindings", "qualification": True,
                    "expected_run_count": 2, "controls": controls, "runs": runs}
        self.manifest_path = write(self.root / "preflight-manifest.json", manifest)
        candidate_path = self.root / "preflight-candidates.json"
        verified_path = self.root / "preflight-verified.json"
        score_path = self.root / "preflight-scores.json"
        self._cli("runner", "--manifest", self.manifest_path, "--output", candidate_path)
        self._cli("verifier", "--candidate-output", candidate_path,
                  "--output", verified_path)
        bundle = write(self.root / "preflight-assessment-bundle.json", {"controls": controls})
        self._cli("scorer", "--candidate-output", candidate_path,
            "--verified-receipts", verified_path, "--assessment-bundle", bundle,
            "--output", score_path)
        scores = json.loads(score_path.read_text())
        self.assertEqual({row["task"]: row["assessment_artifact"] for row in scores},
                         {"first": "first-assessment", "last": "last-assessment"})
        self.assertEqual({row["task"]: row["predictions"] for row in scores},
                         {"first": [0.0], "last": [0.0]})

    def test_unexpected_candidate_identity_fails_through_cli(self):
        candidates = json.loads(self.candidate_path.read_text())
        extra = dict(candidates[0], run_id="unexpected-run")
        candidates.append(extra)
        self._verify(candidates)

    def test_assessment_hash_mismatch_fails_cli_scoring_as_integrity_error(self):
        candidates = json.loads(self.candidate_path.read_text())
        receipts = self.root / "receipts.json"
        pipeline_stage.verifier(type("Args", (), {"output": str(self.output),
            "candidate_output": [str(self.candidate_path)]})(), self.manifest)
        write(receipts, json.loads(self.output.read_text()))
        broken = json.loads(self.manifest_path.read_text())
        broken["controls"][0]["assessment"]["sha256"] = "0" * 64
        self.manifest_path = write(self.root / "broken-manifest.json", broken)
        bundle = write(self.root / "bundle.json", {"controls": broken["controls"]})
        self._cli("scorer", "--candidate-output", self.candidate_path,
                  "--verified-receipts", receipts, "--assessment-bundle", bundle,
                  "--output", self.root / "scores.json", succeeds=False)


if __name__ == "__main__":
    unittest.main()
