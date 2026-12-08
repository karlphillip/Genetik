import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

STUDY = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("prepare_corrected_assessment", STUDY / "source/prepare_corrected_assessment.py")
wrapper = load("check_runner_export", STUDY / "source/check_runner_export.py")
entry = load("run_saved_candidate_corrected_assessment", STUDY / "source/run_saved_candidate_corrected_assessment.py")


class AssessmentFixtureTests(unittest.TestCase):
    def test_old_fixture_exposes_247_overlaps_and_new_fixture_is_disjoint(self):
        train = STUDY / "inputs/synthetic-train.csv"
        old = STUDY / "inputs/synthetic-assessment.csv"
        with tempfile.TemporaryDirectory() as temp:
            corrected = Path(temp) / "corrected.csv"
            fixture.write(corrected)
            result = fixture.validate(train, old, corrected)
        self.assertEqual(result["historical_train_assessment_overlap"], 247)
        self.assertEqual(result["corrected_assessment_rows"], 256)
        self.assertEqual(result["corrected_assessment_unique_tuples"], 256)
        self.assertEqual(result["corrected_train_assessment_overlap"], 0)

    def test_campaign_export_completion_comes_from_bounded_receipt(self):
        case = STUDY / "outputs/synthetic-case-01"
        result = wrapper.check(case / "candidate-outputs.json", case / "bounded-result-runner.json",
                               expected_run_id="synthetic-successor-representative-20261208")
        self.assertEqual(result["receipt_status"], "completed")
        self.assertEqual(result["search_stop"], "cancelled")

    def test_corrected_entrypoint_routes_archived_export_through_all_assessment_stages(self):
        case = STUDY / "outputs/synthetic-case-01"
        assessment = STUDY / "inputs/synthetic-assessment-corrected.csv"
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            adapter = temp / "adapter-placeholder"
            adapter.write_bytes(b"not executed by the injected pipeline")
            output = temp / "fresh-output"
            reached = []

            def pipeline_runner(command, outdir):
                self.assertIn("complete_saved_synthetic_pipeline.py", command[2])
                train = outdir / "inputs/synthetic-train.csv"
                assessment = outdir / "inputs/synthetic-assessment.csv"
                capture = outdir / "capture"
                run = {"run_id": "synthetic-successor-representative-20261208",
                       "control_id": "synthetic-non-target-five-input", "method": "ordinary_lm_trace",
                       "seed": 202612061, "training_artifact": "synthetic-training",
                       "training_path": str(train),
                       "training_sha256": hashlib.sha256(train.read_bytes()).hexdigest(),
                       "capture": {"trace_path": str(capture / "trace.jsonl"),
                                   "snapshot_path": str(capture / "snapshots.jsonl")}}
                def write(path, value):
                    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
                runner_manifest = outdir / "runner-manifest-test.json"
                write(runner_manifest, {"mode": "campaign", "runs": [run]})
                stage_cli = STUDY.parents[1] / "research/missed_law_search_diagnosis_20261206/revision_02/source/bounded_stage.py"
                env = {**os.environ, "GENETIK_SEARCH_ADAPTER": "/dev/null", "PYTHONDONTWRITEBYTECODE": "1"}
                def stage(name, manifest, output_path, extra=()):
                    subprocess.run([sys.executable, "-B", str(stage_cli), name, "--manifest", str(manifest),
                                    "--workdir", str(outdir / f"work-{name}-test"), "--output", str(output_path),
                                    *map(str, extra)], env=env, check=True, capture_output=True)
                    reached.append(name)
                candidate = outdir / "candidate-outputs.json"
                verified_path = outdir / "verified-test.json"
                stage("verifier", runner_manifest, verified_path,
                      ("--candidate-output", candidate))
                assessment_ref = {"id": "synthetic-assessment", "path": str(assessment),
                                  "sha256": hashlib.sha256(assessment.read_bytes()).hexdigest()}
                control_id = "synthetic-non-target-five-input"
                scorer_run = {**run, "assessment_artifact": assessment_ref["id"],
                              "assessment_sha256": assessment_ref["sha256"]}
                scorer_manifest = outdir / "scorer-manifest-test.json"
                write(scorer_manifest, {"controls": [{"id": control_id,
                    "training": {"id": "synthetic-training", "path": str(train),
                                 "sha256": run["training_sha256"]}, "assessment": assessment_ref}],
                    "runs": [scorer_run]})
                bundle = outdir / "assessment-bundle-test.json"
                write(bundle, {"datasets": {control_id: assessment_ref}})
                scores_path = outdir / "scores-test.json"
                stage("scorer", scorer_manifest, scores_path,
                      ("--candidate-output", candidate, "--verified-receipts", verified_path,
                       "--assessment-bundle", bundle))
                aggregator_manifest = outdir / "aggregator-manifest-test.json"
                write(aggregator_manifest, {"runs": [scorer_run]})
                aggregate_path = outdir / "aggregate-test.json"
                stage("aggregator", aggregator_manifest, aggregate_path,
                      ("--scores-input", scores_path))
                scores = json.loads(scores_path.read_bytes())
                self.assertEqual(len(scores), 1)
                result = {
                    "status": "passed",
                    "candidate_export_sha256": entry.EXPECTED_CANDIDATE_SHA256,
                    "postprocessing_stages": [{"name": name, "measurement": {"status": "completed"}}
                                               for name in reached],
                    "score": scores[0],
                }
                (outdir / "synthetic-result.json").write_text(__import__("json").dumps(result))

            result = entry.run(case / "candidate-outputs.json", case / "bounded-result-runner.json",
                               case, assessment, adapter, output, pipeline_runner=pipeline_runner)
            self.assertEqual(reached, ["verifier", "scorer", "aggregator"])
            self.assertEqual(result["completed_stages"], reached)
            self.assertEqual(result["runner_export_check"]["receipt_status"], "completed")
            self.assertEqual((output / "inputs/synthetic-assessment.csv").read_bytes(), assessment.read_bytes())
            self.assertEqual((output / "candidate-outputs.json").read_bytes(),
                             (case / "candidate-outputs.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
