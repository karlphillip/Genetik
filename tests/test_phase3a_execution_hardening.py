"""Synthetic regressions for Phase 3A adapter binding and downstream admission."""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "benchmarks/engineering/phase3a_execution_infrastructure_recovery_20270101/runtime/stage_pipeline.py"
sys.path.insert(0, str(ROOT / "scripts"))
import research_execution

SPEC = importlib.util.spec_from_file_location("phase3a_stage_pipeline", STAGE)
assert SPEC and SPEC.loader
stage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class Phase3AExecutionHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.training = b"1 2\n0 0\n1 1\n"
        self.training_sha = digest(self.training)
        self.configuration = {"schema": 2, "solver": "pair", "mode": "normal",
                              "objective": "unweighted_mse", "dimensions": 1,
                              "training_rows": 2}
        self.configuration_id = "phase3a-engineering-v2:pair:normal"
        self.run = {"run_id": "synthetic-run", "control_id": "control-1",
                    "dataset_id": "dataset-1", "method": "pair", "seed": 9,
                    "protocol_seed": 9, "solver_mode": "normal",
                    "configuration_id": self.configuration_id,
                    "adapter_effective_configuration": self.configuration,
                    "adapter_effective_configuration_sha256": digest(stage.canonical(self.configuration)),
                    "training_artifact_id": "training-1", "training_sha256": self.training_sha,
                    "training_path": str(self.root / "training.txt"), "dimensions": 1,
                    "training_rows": 2,
                    "process_limits": {"max_cpu_seconds": 2, "max_wall_seconds": 5,
                        "supervisor_cpu_seconds": 3, "max_address_space_bytes": 512 * 1024 * 1024,
                        "max_stdin_bytes": 4096, "max_output_bytes": 65536,
                        "max_file_bytes": 1024 * 1024}}
        self.controls = [{"id": "control-1",
            "training": {"id": "training-1", "sha256": self.training_sha,
                         "path": str(self.root / "training.txt")},
            "assessment": {"id": "assessment-1", "sha256": "", "path": ""}}]
        (self.root / "training.txt").write_bytes(self.training)
        self.adapter = self.root / "synthetic-native-adapter"
        config_literal = repr(self.configuration)
        self.adapter.write_text(f'''#!/usr/bin/env python3
import hashlib,json,os,sys
solver,fixture,seed,claimed,mode,run_id=sys.argv[1:]
raw=sys.stdin.buffer.read()
config={config_literal}
value={{"schema":2,"run_id":run_id,"solver":solver,
 "configuration_id":"{self.configuration_id}","effective_configuration":config,
 "fixture_id":fixture,"training_sha256":claimed,"seed":int(seed),
 "dimensions":1,"training_rows":2,"eligible":True,"attempted":True,
 "execution_completed":True,"effective_cpu_affinity":sorted(os.sched_getaffinity(0)),
 "eligibility_reason":"","native_status":"none","native_detail":"",
 "native_admitted":True,"candidate_returned":True,"candidate_grammar_valid":True,
 "resource_refusal":False,"failure_class":"none","cancellation_contract":"",
 "native_training_mse":0.0,"export_consistent":True,"common_rescore_valid":True,
 "common_training_mse":0.0,"nodes":1,"depth":1,"expression":"x0",
 "native_work":{{"evaluations":1}},"process_cpu_seconds":0.001,"elapsed_seconds":0.002}}
assert hashlib.sha256(raw).hexdigest()==claimed
print(json.dumps(value,separators=(",",":")))
''')
        self.adapter.chmod(0o755)
        self.rescorer = self.root / "rescore.py"
        self.rescorer.write_text("""#!/usr/bin/env python3
import json,sys
lines=sys.stdin.buffer.read().decode().splitlines(); rows=[list(map(float,x.split())) for x in lines[1:]]
p=[r[0] for r in rows]; y=[r[-1] for r in rows]
print(json.dumps({"valid":True,"round_trip":True,"grammar_valid":True,"expression":"x0","nodes":1,"depth":1,"predictions":p,"mse":sum((a-b)**2 for a,b in zip(p,y))/len(y),"disposition":"valid"}))
""")
        self.rescorer.chmod(0o755)

    def invoke_stage(self, *args):
        result = subprocess.run([sys.executable, "-B", str(STAGE), *map(str, args)],
                                cwd=ROOT,
                                env={**os.environ, "PYTHONPATH": str(ROOT / "scripts") + os.pathsep +
                                     os.environ.get("PYTHONPATH", "")},
                                text=True, capture_output=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_strict_json_comparison_does_not_conflate_scalar_types_recursively(self):
        self.assertTrue(stage.same_json({"x": [1, 1.5, True]}, {"x": [1, 1.5, True]}))
        for left, right in ((1, True), (1, 1.0), (False, 0),
                            ({"x": [1]}, {"x": [1.0]})):
            with self.subTest(left=left, right=right):
                self.assertFalse(stage.same_json(left, right))
                self.assertFalse(research_execution._same_json_value_with_types(left, right))

    def test_native_export_schema_accepts_configuration_object_and_rejects_type_mutations(self):
        expected = {"schema": 2, "run_id": self.run["run_id"], "solver": "pair",
                    "configuration_id": self.configuration_id,
                    "effective_configuration": self.configuration, "fixture_id": "dataset-1",
                    "training_sha256": self.training_sha, "seed": 9, "dimensions": 1,
                    "training_rows": 2, "eligible": True, "attempted": True,
                    "execution_completed": True, "effective_cpu_affinity": [0],
                    "eligibility_reason": "", "native_status": "none", "native_detail": "",
                    "native_admitted": True, "candidate_returned": True,
                    "candidate_grammar_valid": True, "resource_refusal": False,
                    "failure_class": "none", "cancellation_contract": "",
                    "native_training_mse": 0.0, "export_consistent": True,
                    "common_rescore_valid": True, "common_training_mse": 0.0,
                    "nodes": 1, "depth": 1, "expression": "x0",
                    "native_work": {"evaluations": 1}, "process_cpu_seconds": 0.001,
                    "elapsed_seconds": 0.002}
        self.assertTrue(stage.adapter_export_matches(expected, self.run, self.training_sha, 0))
        for field, value in (("seed", 9.0), ("dimensions", True), ("training_rows", 2.0),
                             ("schema", True), ("candidate_returned", 1),
                             ("eligible", 1), ("effective_configuration", json.dumps(self.configuration)),
                             ("effective_configuration", {**self.configuration, "dimensions": 1.0})):
            bad = dict(expected); bad[field] = value
            with self.subTest(field=field, value=value):
                self.assertFalse(stage.adapter_export_matches(bad, self.run, self.training_sha, 0))
        for required in ("run_id", "solver", "effective_configuration", "candidate_returned"):
            bad = dict(expected); bad.pop(required)
            with self.subTest(missing=required):
                self.assertFalse(stage.adapter_export_matches(bad, self.run, self.training_sha, 0))

    def test_real_runner_verifier_scorer_and_aggregator_use_native_export_and_training_bundle(self):
        assessment_path = self.root / "assessment.json"
        assessment = {"dataset_id": "dataset-1", "target_expression": "x0",
                      "interpolation": [{"inputs": [0.0], "expected": 0.0},
                                        {"inputs": [1.0], "expected": 1.0}],
                      "extrapolation": [{"inputs": [2.0], "expected": 2.0}],
                      "probes": [{"inputs": [-1.0], "expected": -1.0}]}
        assessment_raw = (json.dumps(assessment, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assessment_path.write_bytes(assessment_raw)
        self.controls[0]["assessment"] = {"id": "assessment-1", "sha256": digest(assessment_raw),
                                           "path": str(assessment_path)}
        self.run["assessment_artifact_id"] = "assessment-1"
        self.run["assessment_sha256"] = digest(assessment_raw)
        self.run["assessment_path"] = str(assessment_path)
        manifest = {"protocol_id": "synthetic-native-schema-v1", "runs": [self.run],
                    "controls": self.controls, "assessment_source": "synthetic"}
        manifest_path = self.root / "manifest.json"
        manifest_path.write_text(json.dumps(manifest))
        bundle = {"schema": "genetik-fdi-training-bundle-v1", "artifacts": [{
            "id": "training-1", "sha256": self.training_sha,
            "content_base64": base64.b64encode(self.training).decode()}]}
        bundle_path = self.root / "training-bundle.json"
        bundle_path.write_text(json.dumps(bundle))
        candidates = self.root / "candidates.json"
        verified = self.root / "verified.json"
        scores = self.root / "scores.json"
        report = self.root / "report.json"
        cpu = min(os.sched_getaffinity(0))

        self.invoke_stage("--stage", "runner", "--manifest", manifest_path,
                          "--candidate-output", candidates, "--training-bundle", bundle_path,
                          "--adapter", self.adapter, "--cpu", cpu)
        candidate = json.loads(candidates.read_text())[0]
        self.assertEqual(candidate["binding_status"], "verified")
        self.assertIs(type(candidate["effective_configuration"]), dict)
        self.assertEqual(candidate["scheduled_control_id"], "control-1")
        self.assertEqual(candidate["runner_disposition"]["target_launch_status"], "confirmed_launched")

        self.invoke_stage("--stage", "verifier", "--manifest", manifest_path,
                          "--candidate-outputs", candidates, "--verified-output", verified,
                          "--rescorer", self.rescorer)
        self.assertEqual(json.loads(verified.read_text())[0]["status"], "verified")
        self.invoke_stage("--stage", "scorer", "--manifest", manifest_path,
                          "--candidate-outputs", candidates, "--verified-receipts", verified,
                          "--assessment-bundle", assessment_path, "--scores-output", scores,
                          "--rescorer", self.rescorer)
        self.assertEqual(json.loads(scores.read_text())[0]["mathematical_identity"],
                         "proved_same_serialized_expression")
        self.invoke_stage("--stage", "aggregator", "--manifest", manifest_path,
                          "--scores-input", scores, "--report-output", report)
        aggregate = json.loads(report.read_text())
        self.assertEqual(aggregate["run_count"], 1)
        self.assertEqual(aggregate["exact_run_count"], 1)

    def test_training_bundle_rejects_mismatched_control_association(self):
        wrong = dict(self.run)
        wrong["control_id"] = "different-control"
        manifest_path = self.root / "wrong-control-manifest.json"
        manifest_path.write_text(json.dumps({"protocol_id": "wrong-control-v1", "runs": [wrong],
                                             "controls": self.controls}))
        bundle = {"schema": "genetik-fdi-training-bundle-v1", "artifacts": [{
            "id": "training-1", "sha256": self.training_sha,
            "content_base64": base64.b64encode(self.training).decode()}]}
        bundle_path = self.root / "wrong-control-bundle.json"
        bundle_path.write_text(json.dumps(bundle))
        result = subprocess.run([sys.executable, "-B", str(STAGE), "--stage", "runner",
                                 "--manifest", str(manifest_path), "--candidate-output",
                                 str(self.root / "wrong-control-output.json"), "--training-bundle",
                                 str(bundle_path), "--adapter", str(self.adapter), "--cpu",
                                 str(min(os.sched_getaffinity(0)))], cwd=ROOT, text=True,
                                capture_output=True, timeout=5, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no authenticated training control", result.stderr)

    def test_valid_adapter_json_followed_by_wrapper_exit_9_is_fatal(self):
        wrapper = self.root / "adapter-exit-9"
        wrapper.write_text(f"#!/bin/sh\n{self.adapter} \"$@\"\nexit 9\n")
        wrapper.chmod(0o755)
        manifest_path = self.root / "exit-9-manifest.json"
        manifest_path.write_text(json.dumps({"protocol_id": "exit-9-v1", "require_execution_receipts": True,
                                             "runs": [self.run], "controls": self.controls}))
        bundle_path = self.root / "exit-9-bundle.json"
        bundle_path.write_text(json.dumps({"schema": "genetik-fdi-training-bundle-v1", "artifacts": [{
            "id": "training-1", "sha256": self.training_sha,
            "content_base64": base64.b64encode(self.training).decode()}]}))
        candidate_path = self.root / "exit-9-output.json"
        self.invoke_stage("--stage", "runner", "--manifest", manifest_path,
                          "--candidate-output", candidate_path, "--training-bundle", bundle_path,
                          "--adapter", wrapper, "--cpu", min(os.sched_getaffinity(0)))
        candidate = json.loads(candidate_path.read_text())[0]
        self.assertIs(type(candidate["candidate_returned"]), bool)
        self.assertEqual(candidate["runner_disposition"]["status"], "nonzero_exit")
        self.assertEqual(candidate["runner_disposition"]["returncode"], 9)
        self.assertEqual(candidate["runner_disposition"]["target_launch_status"], "confirmed_launched")
        self.assertIsNone(candidate["export_parse_error"])
        self.assertEqual(candidate["binding_status"], "verified")
        with self.assertRaisesRegex(ValueError, "fatal or unknown runner disposition"):
            stage.verifier({"protocol_id": "exit-9-v1", "require_execution_receipts": True,
                            "runs": [self.run], "controls": self.controls}, self.root,
                           self.rescorer, candidate_paths=[candidate_path],
                           verified_output=self.root / "exit-9-verified.json")

    def test_final_target_infrastructure_failure_cannot_reach_assessment_or_aggregate(self):
        run = dict(self.run)
        campaign_manifest = {"protocol_id": "fatal-final-run-v1", "require_execution_receipts": True,
                             "runs": [run], "controls": self.controls}
        candidate = {"run_id": run["run_id"], "training_sha256": self.training_sha,
                     "runner_disposition": {"status": "harness_error", "returncode": None,
                                            "stdin_delivery_complete": False,
                                            "harness_diagnostic": "synthetic supervisor failure"},
                     "export_parse_error": "missing_output", "binding_status": "not_parseable",
                     "candidate_returned": False}
        candidate_path = self.root / "fatal-final-candidate.json"
        candidate_path.write_text(json.dumps([candidate]))
        with self.assertRaisesRegex(ValueError, "fatal or unknown runner disposition"):
            stage.verifier(campaign_manifest, self.root, self.rescorer,
                           candidate_paths=[candidate_path],
                           verified_output=self.root / "fatal-final-verified.json")

        # Also defend the publication boundary against a forged or stale
        # assessment artifact that contains an infrastructure failure row.
        score_path = self.root / "fatal-final-score.json"
        score_path.write_text(json.dumps([{"run_id": run["run_id"], "status": "execution_failed",
                                           "exact": False}]))
        with self.assertRaisesRegex(ValueError, "refuses an infrastructure or evidence-integrity failure"):
            stage.aggregator(campaign_manifest, self.root, scores_input=score_path,
                             report_output=self.root / "should-not-exist-report.json")
        self.assertFalse((self.root / "should-not-exist-report.json").exists())

    def test_legitimate_target_resource_refusal_remains_an_accounted_outcome(self):
        run = dict(self.run)
        campaign_manifest = {"protocol_id": "target-timeout-v1", "require_execution_receipts": True,
                             "runs": [run], "controls": self.controls}
        candidate = {"run_id": run["run_id"], "training_sha256": self.training_sha,
                     "runner_disposition": {"status": "timed_out", "returncode": -15,
                                            "stdin_delivery_complete": True,
                                            "target_launch_status": "confirmed_launched"},
                     "export_parse_error": "missing_output", "binding_status": "not_parseable",
                     "candidate_returned": False}
        candidate_path = self.root / "target-timeout-candidate.json"
        candidate_path.write_text(json.dumps([candidate]))
        verified_path = self.root / "target-timeout-verified.json"
        stage.verifier(campaign_manifest, self.root, self.rescorer,
                       candidate_paths=[candidate_path], verified_output=verified_path)
        self.assertEqual(json.loads(verified_path.read_text())[0]["status"], "target_resource_limit")

    def _authenticated_receipt_fixture(self, *, returncode=0, input_seed=9,
                                       output_candidate_returned=True, slot_candidate_returned=None):
        training_path = self.root / "auth-training.txt"
        training_path.write_bytes(self.training)
        run = {"run_id": "auth-run", "control_id": "auth-control", "dataset_id": "auth-data",
               "method": "pair", "protocol_seed": 9, "solver_mode": "normal",
               "configuration_id": "config", "configuration_sha256": "c" * 64,
               "adapter_effective_configuration_sha256": "d" * 64,
               "training_artifact_id": "auth-training", "training_sha256": self.training_sha,
               "execution_phase_id": "campaign"}
        control = {"id": "auth-control", "training": {"id": "auth-training", "sha256": self.training_sha},
                   "assessment": {"id": "assessment", "sha256": "e" * 64, "path": "/unused"}}
        manifest = {"protocol_id": "auth-protocol", "require_execution_receipts": True,
                    "runs": [run], "controls": [control]}
        bound_run = dict(run); bound_run["protocol_seed"] = input_seed
        bound_manifest = {"protocol_id": "auth-protocol", "runs": [bound_run]}
        manifest_bytes = stage.canonical(bound_manifest) + b"\n"
        training_bundle = {"schema": "genetik-fdi-training-bundle-v1", "artifacts": [{
            "id": "auth-training", "sha256": self.training_sha,
            "content_base64": base64.b64encode(self.training).decode()}]}
        bundle_bytes = stage.canonical(training_bundle) + b"\n"
        manifest_file = self.root / "auth-run-manifest.json"; manifest_file.write_bytes(manifest_bytes)
        bundle_file = self.root / "auth-training-bundle.json"; bundle_file.write_bytes(bundle_bytes)
        output = {"run_id": "auth-run", "candidate_returned": output_candidate_returned,
                  "expression": "x0" if output_candidate_returned else None}
        output_file = self.root / "auth-candidate-output.json"
        slot_output = dict(output)
        if slot_candidate_returned is not None:
            slot_output["candidate_returned"] = slot_candidate_returned
        output_file.write_bytes(stage.canonical([slot_output]) + b"\n")
        receipt = {"protocol_sha256": "a" * 64, "run_id": "auth-run", "stage_id": "runner",
                   "stdin_sha256": digest(b""), "stdin_delivery_complete": True,
                   "input_slot_hashes": {"run_manifest": digest(manifest_bytes),
                                         "training_bundle": digest(bundle_bytes)},
                   "input_slot_paths": {"run_manifest": str(manifest_file),
                                        "training_bundle": str(bundle_file)},
                   "output_slots": {"candidate_outputs": {"path": str(output_file),
                                                             "sha256": digest(output_file.read_bytes())}},
                   "status": "completed", "returncode": returncode, "invocation_id": "inv-auth",
                   "phase_id": "campaign", "worker_process_tree_cpu_seconds": 0.1,
                   "charged_cpu_seconds": 0.2, "charged_wall_seconds": 0.3}
        receipt_file = self.root / "gate-receipt.json"; receipt_file.write_text(json.dumps(receipt))
        return manifest, {"auth-run": output}, [receipt_file]

    def test_authenticated_receipt_rejects_bool_return_code_and_nested_type_changes(self):
        manifest, outputs, receipts = self._authenticated_receipt_fixture(returncode=0)
        self.assertEqual(set(stage.authenticate_execution_receipts(manifest, outputs, receipts)), {"auth-run"})
        receipt = json.loads(receipts[0].read_text()); receipt["returncode"] = False
        receipts[0].write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "campaign pipeline stage did not complete successfully"):
            stage.authenticate_execution_receipts(manifest, outputs, receipts)

        manifest, outputs, receipts = self._authenticated_receipt_fixture(input_seed=9.0)
        with self.assertRaisesRegex(ValueError, "protocol_seed differs"):
            stage.authenticate_execution_receipts(manifest, outputs, receipts)

        manifest, outputs, receipts = self._authenticated_receipt_fixture(
            output_candidate_returned=True, slot_candidate_returned=1)
        with self.assertRaisesRegex(ValueError, "candidate output slot differs"):
            stage.authenticate_execution_receipts(manifest, outputs, receipts)


if __name__ == "__main__":
    unittest.main()
