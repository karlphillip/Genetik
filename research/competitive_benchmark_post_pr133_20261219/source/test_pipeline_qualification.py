"""Production pipeline contracts on deterministic, independent synthetic fixtures."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pipeline_stage
import dispatch


def write(path: Path, value) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")
    return path


class ProductionPipelineQualification(unittest.TestCase):
    def test_adapter_preflight_accepts_success_and_documented_resource_fallback(self):
        successful = {"initializer_called": True, "initializer_status": "success",
                      "constructed_expressions": 2, "initializer_work_units": 12,
                      "initializer_fallback": False}
        fallback = {"initializer_called": True, "initializer_status": "resource_limit",
                    "constructed_expressions": 0, "initializer_work_units": 1,
                    "initializer_fallback": True}
        self.assertEqual(dispatch._validate_initializer_preflight(successful), "success")
        self.assertEqual(dispatch._validate_initializer_preflight(fallback), "resource_limit")
        for invalid in ({**fallback, "initializer_fallback": False},
                        {**fallback, "constructed_expressions": 1},
                        {**successful, "initializer_called": False}):
            with self.assertRaises(ValueError):
                dispatch._validate_initializer_preflight(invalid)

    def test_initializer_success_and_bounded_fallback_are_explicit(self):
        successful = {"initializer_called": True, "initializer_status": "success",
                      "constructed_expressions": 2, "initializer_work_units": 12,
                      "initializer_fallback": False}
        fallback = {"initializer_called": True, "initializer_status": "resource_limit",
                    "constructed_expressions": 0, "initializer_work_units": 1,
                    "initializer_fallback": True}
        self.assertEqual(pipeline_stage._validate_constructive_initializer_record(successful), "success")
        self.assertEqual(pipeline_stage._validate_constructive_initializer_record(fallback), "resource_limit")
        for bad in (
            {**fallback, "initializer_called": False},
            {**fallback, "constructed_expressions": 1},
            {**fallback, "initializer_fallback": False},
            {**successful, "constructed_expressions": 0},
            {**successful, "initializer_fallback": True},
            {**fallback, "initializer_work_units": -1},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pipeline_stage._validate_constructive_initializer_record(bad)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inputs = self.root / "inputs"
        self.work = self.root / "work"
        self.work.mkdir()
        self.train = write(self.inputs / "train.json", {
            "rows": [{"inputs": [0.0], "expected": 0.0},
                     {"inputs": [1.0], "expected": 0.0},
                     {"inputs": [2.0], "expected": 0.0},
                     {"inputs": [3.0], "expected": 0.0}]})
        self.assessment = write(self.inputs / "assessment.json", {
            "rows": [{"inputs": [0.5], "expected": 0.0},
                     {"inputs": [1.5], "expected": 0.0},
                     {"inputs": [2.5], "expected": 0.0}]})
        training_hash = pipeline_stage.sha(self.train)
        assessment_hash = pipeline_stage.sha(self.assessment)
        self.run = {"run_id": "control-A-seed-1", "control_id": "control",
                    "method": "A", "seed": 1, "training_artifact": "training",
                    "assessment_artifact": "assessment"}
        self.base = {"schema": 1, "preflight_id": "test-preflight",
                     "expected_run_count": 1, "controls": [{
                         "id": "control", "training": {"id": "training", "path": str(self.train),
                             "sha256": training_hash},
                         "assessment": {"id": "assessment", "path": str(self.assessment),
                             "sha256": assessment_hash}}],
                     "runs": [self.run]}

    def tearDown(self):
        self.temp.cleanup()

    def stage(self, stage, manifest, **kwargs):
        manifest_path = write(self.root / f"{stage}-manifest.json", manifest)
        output = self.root / f"{stage}-output.json"
        args = SimpleNamespace(manifest=str(manifest_path), output=str(output), **kwargs)
        getattr(pipeline_stage, stage)(args, manifest)
        return output

    def run_pipeline(self, candidate_mutator=None, run_mutator=None):
        runner_manifest = {**self.base, "runs": [dict(self.run)]}
        candidate_path = self.stage("runner", runner_manifest)
        candidates = json.loads(candidate_path.read_text())
        if candidate_mutator:
            candidate_mutator(candidates[0])
            write(candidate_path, candidates)
        verifier_manifest = {**self.base, "runs": [dict(self.run)]}
        if run_mutator:
            run_mutator(verifier_manifest["runs"][0])
        receipt_path = self.stage("verifier", verifier_manifest,
                                  candidate_output=[str(candidate_path)])
        scorer_manifest = {**self.base, "runs": [dict(self.run)]}
        scorer_path = self.stage(
            "scorer", scorer_manifest, candidate_output=[str(candidate_path)],
            verified_receipts=[str(receipt_path)],
            assessment_bundle=str(write(self.root / "assessment-bundle.json",
                                        {"controls": self.base["controls"]})))
        return candidates, json.loads(receipt_path.read_text()), json.loads(scorer_path.read_text())

    def test_exact_results_are_independently_recomputed_on_distinct_splits(self):
        candidates, receipts, scores = self.run_pipeline()
        self.assertEqual(len(candidates[0]["predictions"]), 4)
        self.assertEqual(scores[0]["checked_observations"], 3)
        self.assertTrue(receipts[0]["status"] == "verified")
        self.assertTrue(scores[0]["exact"])
        self.assertEqual(scores[0]["predictions"], [0.0, 0.0, 0.0])

    def test_incorrect_training_prediction_count_is_rejected(self):
        _, receipts, _ = self.run_pipeline(
            lambda row: row.update(public_training_predictions=[0.0]))
        self.assertEqual(receipts[0]["status"], "inconsistent_export")

    def test_incorrect_training_prediction_value_is_rejected(self):
        _, receipts, _ = self.run_pipeline(
            lambda row: row.update(public_training_predictions=[1.0, 1.0, 1.0, 1.0]))
        self.assertEqual(receipts[0]["status"], "inconsistent_export")

    def test_pyoperon_printed_equation_must_match_native_predictions(self):
        _, receipts, _ = self.run_pipeline(
            lambda row: row.update(expression="x0", native_training_predictions=[0.0] * 4))
        self.assertEqual(receipts[0]["status"], "inconsistent_export")

    def test_expression_exports_must_obey_the_family_grammar(self):
        from independent_eval import validate_expression
        validate_expression("cos(x0)", "recent")
        for expression in ("cos(x0)", "x0 ** x1", "x0 ** 2", "log(x0)", "sqrt(x0)"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                validate_expression(expression, "historical")

    def test_missing_and_duplicate_candidate_run_identity_are_rejected(self):
        manifest = {**self.base, "runs": [dict(self.run)]}
        candidates = [{"run_id": self.run["run_id"], "expression": "0"}]
        with tempfile.TemporaryDirectory() as d:
            candidate_path = write(Path(d) / "candidate.json", [])
            args = SimpleNamespace(manifest=str(write(Path(d) / "manifest.json", manifest)),
                                   candidate_output=[str(candidate_path)], output=str(Path(d) / "out.json"))
            with self.assertRaisesRegex(ValueError, "identities"):
                pipeline_stage.verifier(args, manifest)
            write(candidate_path, candidates + candidates)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                pipeline_stage.verifier(args, manifest)

    def test_incorrect_training_association_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "artifact association"):
            self.run_pipeline(run_mutator=lambda run: run.update(training_artifact="wrong"))

    def test_candidate_hash_mismatch_cannot_be_scored(self):
        candidates, receipts, _ = self.run_pipeline()
        candidates[0]["expression"] = "x0"
        candidate_path = write(self.root / "changed-candidate.json", candidates)
        scorer_manifest = {**self.base, "runs": [dict(self.run)]}
        receipts_path = write(self.root / "receipt.json", receipts)
        args = SimpleNamespace(
            manifest=str(write(self.root / "scorer-manifest.json", scorer_manifest)),
            candidate_output=[str(candidate_path)], verified_receipts=[str(receipts_path)],
            assessment_bundle=str(write(self.root / "assessment-bundle.json",
                                        {"controls": self.base["controls"]})),
            output=str(self.root / "scores.json"))
        pipeline_stage.scorer(args, scorer_manifest)
        self.assertEqual(json.loads(Path(args.output).read_text())[0]["heldout_status"],
                         "invalid_on_assessment")

    def test_assessment_identity_and_observation_count_are_bound(self):
        _, receipts, scores = self.run_pipeline()
        self.assertEqual(scores[0]["checked_observations"], len(scores[0]["predictions"]))
        bad_bundle = {"controls": [{"id": "control", "assessment": {
            "id": "wrong", "path": str(self.assessment), "sha256": pipeline_stage.sha(self.assessment)}}]}
        candidate_path = write(self.root / "candidate.json", [{"run_id": self.run["run_id"],
            "control_id": "control", "method": "A", "seed": 1, "task": "control",
            "task_family": "recent", "configuration": "A", "expression": "0"}])
        args = SimpleNamespace(manifest=str(write(self.root / "scorer-manifest.json", self.base)),
            candidate_output=[str(candidate_path)],
            verified_receipts=[str(write(self.root / "receipt.json", receipts))],
            assessment_bundle=str(write(self.root / "bad-assessment-bundle.json", bad_bundle)),
            output=str(self.root / "scores.json"))
        with self.assertRaisesRegex(ValueError, "misassociated"):
            pipeline_stage.scorer(args, self.base)

    def test_malformed_export_is_classified_and_zero_exact_aggregate_fails(self):
        _, receipts, scores = self.run_pipeline(lambda row: row.update(expression="bad("))
        self.assertEqual(receipts[0]["status"], "invalid_export")
        scores[0].update({"heldout_status": "scored", "checked_observations": 1,
                          "predictions": [1.0], "exact": False,
                          "exact_assessment_match": False})
        aggregate_manifest = {"preflight_id": "test-preflight", "expected_run_count": 1,
                              "runs": [self.run]}
        args = SimpleNamespace(manifest=str(write(self.root / "aggregate.json", aggregate_manifest)),
            scores_input=[str(write(self.root / "scores.json", scores))],
            output=str(self.root / "report.json"))
        scores[0]["checked_observations"] = 0
        write(Path(args.scores_input[0]), scores)
        with self.assertRaisesRegex(ValueError, "observation count"):
            pipeline_stage.aggregator(args, aggregate_manifest)
        scores[0]["checked_observations"] = 1
        for field, wrong in (("control_id", "wrong-control"), ("task", "wrong-task"),
                             ("method", "wrong-method"), ("seed", 99)):
            original = scores[0][field]
            scores[0][field] = wrong
            write(Path(args.scores_input[0]), scores)
            with self.assertRaisesRegex(ValueError, "score binding"):
                pipeline_stage.aggregator(args, aggregate_manifest)
            scores[0][field] = original
        write(Path(args.scores_input[0]), scores)
        with self.assertRaisesRegex(ValueError, "inexact"):
            pipeline_stage.aggregator(args, aggregate_manifest)

    def test_runner_uses_only_hash_bound_manifest_training_path(self):
        training_csv = self.root / "nonconstant-training.csv"
        training_csv.write_text("x0,y\n0,0.25\n1,0.75\n2,1.25\n", encoding="utf-8")
        manifest = {"kind": "search", "framework": "Genetik", "config": "A",
                    "seed": 7, "task": "synthetic", "grammar_family": "historical",
                    "run_id": "runner-path-contract", "training_path": str(training_csv),
                    "training_sha256": pipeline_stage.sha(training_csv),
                    "output_directory": str(self.root / "runner-output")}
        manifest_path = write(self.root / "runner-manifest.json", manifest)
        output = self.root / "runner-result.json"
        def fake_search(config):
            path = Path(config["output_directory"]) / "candidate.json"
            write(path, {"run_id": config["run_id"], "expression": "x0"})
        with patch("dispatch.search", side_effect=fake_search) as search:
            pipeline_stage.runner(SimpleNamespace(manifest=str(manifest_path),
                                                   output=str(output)), manifest)
        passed = search.call_args.args[0]
        self.assertEqual(passed["training_path"], str(training_csv.resolve()))
        self.assertEqual(passed["training_sha256"], pipeline_stage.sha(training_csv))

    def test_runner_rejects_missing_or_mismatched_training_identity(self):
        training_csv = self.root / "train.csv"
        training_csv.write_text("x0,y\n0,0\n1,1\n", encoding="utf-8")
        for field, value, message in (("training_path", None, "must bind"),
                                      ("training_sha256", None, "must bind"),
                                      ("training_sha256", "0" * 64, "hash mismatch")):
            manifest = {"kind": "search", "framework": "Genetik", "config": "A",
                        "seed": 7, "task": "synthetic", "grammar_family": "historical",
                        "run_id": "runner-invalid-binding", "training_path": str(training_csv),
                        "training_sha256": pipeline_stage.sha(training_csv),
                        "output_directory": str(self.root / "runner-output")}
            manifest[field] = value
            manifest_path = write(self.root / f"bad-{field}.json", manifest)
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, message):
                pipeline_stage.runner(SimpleNamespace(manifest=str(manifest_path),
                                                       output=str(self.root / "out.json")), manifest)


if __name__ == "__main__":
    unittest.main()
