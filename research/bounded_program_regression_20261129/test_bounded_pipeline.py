#!/usr/bin/env python3
"""Synthetic command-line regression for the exact bounded pipeline stages."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import argparse
from contextlib import nullcontext

HERE = pathlib.Path(__file__).resolve().parent
STAGE = HERE / "bounded_stage.py"
COMMANDS = []


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def write(path, value):
    path.write_text(encode(value) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(stage, manifest, *args, success=True):
    result = subprocess.run(
        [sys.executable, str(STAGE), stage, "--manifest", str(manifest),
         *map(str, args)], capture_output=True, text=True, check=False,
    )
    if (result.returncode == 0) != success:
        raise AssertionError(f"{stage} exit={result.returncode}: {result.stderr}")
    COMMANDS.append({"argv": [sys.executable, str(STAGE), stage, "--manifest", str(manifest),
                              *map(str, args)], "exit_code": result.returncode})
    return result


def main():
    sys.path.insert(0, str(HERE))
    from bounded_stage import sinusoid_family
    assert sinusoid_family("sin(2*x0 - 1) + cos((-3)*x0)")
    assert not sinusoid_family("sin(x0) + x0")
    assert not sinusoid_family("sin(x0*x0)")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=pathlib.Path)
    parser.add_argument("--benchmark", type=pathlib.Path)
    args = parser.parse_args()
    if args.benchmark:
        import os
        os.environ["GENETIK_RANK_FALLBACK_BENCHMARK"] = str(args.benchmark.resolve())
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        context = nullcontext(args.output_dir.resolve())
    else:
        context = tempfile.TemporaryDirectory(prefix="genetik-bounded-synthetic-")
    with context as location:
        root = pathlib.Path(location)
        # These fixtures are generated here and do not reference the target study data.
        training = root / "synthetic-affine-training.json"
        quadratic_training = root / "synthetic-quadratic-training.json"
        assessment = root / "synthetic-affine-assessment.json"
        quadratic_assessment = root / "synthetic-quadratic-assessment.json"
        write(training, {"id": "synthetic-affine-training",
                         "rows": [{"x": x, "expected": x} for x in (-2, -1, 0, 1, 2)]})
        write(quadratic_training, {"id": "synthetic-quadratic-training",
                         "rows": [{"x": x, "expected": x*x} for x in (-2, -1, 0, 1, 2)]})
        write(assessment, {"id": "synthetic-affine-assessment",
                           "rows": [{"x": x, "expected": x} for x in (-2, 0, 2)]})
        write(quadratic_assessment, {"id": "synthetic-quadratic-assessment",
                           "rows": [{"x": x, "expected": x*x} for x in (-3, -1, 2)]})
        methods = ("ordinary_lm", "ordinary_lm_rank_fallback")
        run_specs = [(control, method, seed, artifact) for control, seed, artifact in (
            ("affine", 93091, "synthetic-affine-training"),
            ("quadratic", 93091, "synthetic-quadratic-training")) for method in methods]
        runs = [{"run_id": f"synthetic-{control}-{method}-{seed}", "control_id": control,
                 "method": method, "seed": seed, "training_artifact": artifact,
                 # This command-line contract tests stage wiring, not deadline
                 # capture. Keep its search bounded; the separate frozen v19
                 # qualification exercises the full 114-second cancellation.
                 "internal_wall_seconds": 2.0,
                 "population": 4 if control == "affine" else 8}
                for control, method, seed, artifact in run_specs]
        manifest_data = {
            "preflight_id": "rank-fallback-bounded-regression-synthetic-only",
            "controls": [
                {"id": "affine", "training": {"id": "synthetic-affine-training", "path": str(training)}},
                {"id": "quadratic", "training": {"id": "synthetic-quadratic-training", "path": str(quadratic_training)}},
            ],
            "runs": runs,
        }
        manifest = root / "manifest.json"
        write(manifest, manifest_data)
        assert "assessment" not in encode(manifest_data).lower()

        candidates = root / "candidates.json"
        invoke("runner", manifest, "--output", candidates)
        valid_candidates = read(candidates)
        assert len(valid_candidates) == 4
        assert {row["method"] for row in valid_candidates} == {
            "ordinary_lm", "ordinary_lm_rank_fallback"}
        assert all(row["equation"] != "0" for row in valid_candidates)

        receipts = root / "receipts.json"
        invoke("verifier", manifest, "--candidate-output", candidates, "--output", receipts)
        verified = read(receipts)
        assert len(verified) == 4 and all(row["status"] == "verified" for row in verified)

        # Campaign scorer uses the builder's manifest shape: a run list with no
        # top-level controls. Assessment data arrives only through its bound bundle.
        campaign_runs = []
        assessment_entries = {
            "affine": (assessment, "synthetic-affine-assessment"),
            "quadratic": (quadratic_assessment, "synthetic-quadratic-assessment"),
        }
        training_entries = {"affine": training, "quadratic": quadratic_training}
        for run in runs:
            assessment_path, assessment_id = assessment_entries[run["control_id"]]
            training_path = training_entries[run["control_id"]]
            campaign_runs.append({**run, "training_data_path": str(training_path),
                "assessment_data_path": str(assessment_path), "training_sha256": sha(training_path),
                "assessment_artifact": assessment_id, "assessment_sha256": sha(assessment_path)})
        campaign_manifest = root / "campaign-manifest.json"
        write(campaign_manifest, {"runs": campaign_runs})
        assert "controls" not in read(campaign_manifest)
        scores = root / "scores.json"
        assessment_bundle = root / "assessment-bundle.json"
        write(assessment_bundle, {"controls": {
            "affine": {"id":"synthetic-affine-assessment", "path":str(assessment), "sha256":sha(assessment)},
            "quadratic": {"id":"synthetic-quadratic-assessment", "path":str(quadratic_assessment), "sha256":sha(quadratic_assessment)},
        }})
        invoke("scorer", campaign_manifest, "--candidate-output", candidates,
               "--verified-output", receipts, "--assessment-bundle", assessment_bundle,
               "--output", scores)
        score_rows = read(scores)
        assert len(score_rows) == 4
        assert all(row["run_id"] in {run["run_id"] for run in runs} for row in score_rows)
        wrong_bundle = root / "quadratic-for-affine-bundle.json"
        substituted = read(assessment_bundle)
        substituted["controls"]["affine"] = substituted["controls"]["quadratic"]
        write(wrong_bundle, substituted)
        unpublished = root / "substituted-scores.json"
        invoke("scorer", campaign_manifest, "--candidate-output", candidates,
               "--verified-output", receipts, "--assessment-bundle", wrong_bundle,
               "--output", unpublished, success=False)
        assert not unpublished.exists()
        altered_bytes = root / "changed-affine-assessment.json"
        write(altered_bytes, {"id": "synthetic-affine-assessment",
                              "rows": [{"x": x, "expected": x + 0.25} for x in (-2, 0, 2)]})
        changed_bundle = root / "changed-bytes-bundle.json"
        changed = read(assessment_bundle)
        changed["controls"]["affine"]["path"] = str(altered_bytes)
        write(changed_bundle, changed)
        unpublished_bytes = root / "changed-bytes-scores.json"
        invoke("scorer", campaign_manifest, "--candidate-output", candidates,
               "--verified-output", receipts, "--assessment-bundle", changed_bundle,
               "--output", unpublished_bytes, success=False)
        assert not unpublished_bytes.exists()

        report_path = root / "paired-report.json"
        invoke("aggregator", manifest, "--scores-input", scores, "--output", report_path)
        report = read(report_path)
        # Both actual executable outputs recover the held-out identity fixture.
        assert all(row["exact"] for row in score_rows)
        assert all(row["stop"] is not None for row in score_rows)
        assert report["exact_run_count"] == 4
        assert report["paired_recovery"]["affine"]["gains"] == 0
        assert report["paired_recovery"]["affine"]["ties"] == 1
        assert report["paired_recovery"]["affine"]["losses"] == 0
        assert report["paired_recovery"]["quadratic"]["gains"] == 0
        assert report["paired_recovery"]["quadratic"]["ties"] == 1
        assert report["paired_recovery"]["quadratic"]["losses"] == 0
        assert all(row["heldout_mse"] == 0.0 for row in score_rows)
        assert report["incomplete_pairs"] == [] and report["status"] == "passed"

        # A correct training fit with a deliberately wrong assessment equation
        # must fail independent exactness and numerical recovery.
        wrong = dict(valid_candidates[0], equation="(x0 + 1)")
        wrong["predictions"] = [value + 1 for value in wrong["predictions"]]
        wrong_candidates = root / "wrong-prediction.json"
        write(wrong_candidates, [wrong])
        wrong_manifest = root / "wrong-manifest.json"
        wrong_run = dict(campaign_runs[0])
        write(wrong_manifest, {"runs":[wrong_run]})
        wrong_receipts = root / "wrong-receipts.json"
        # Independently verify the altered expression's training score (this
        # identity fixture is y=x; x+1 has training MSE 1, not the original 0).
        wrong["training_mse"] = 1.0
        write(wrong_candidates, [wrong])
        invoke("verifier", wrong_manifest, "--candidate-output", wrong_candidates,
               "--output", wrong_receipts)
        wrong_scores = root / "wrong-scores.json"
        invoke("scorer", wrong_manifest, "--candidate-output", wrong_candidates,
               "--verified-output", wrong_receipts, "--assessment-bundle", assessment_bundle,
               "--output", wrong_scores)
        wrong_score = read(wrong_scores)[0]
        assert wrong_score["exact"] is False and wrong_score["recovered"] is False

        # Assessment identity is checked before freeze against the canonical bundle.
        sys.path.insert(0, str(HERE))
        from prepare_acceptance import validate_assessment_bindings
        binding_bundle = read(assessment_bundle)
        assert validate_assessment_bindings(campaign_runs, binding_bundle)
        mismatched_run = dict(campaign_runs[0], assessment_artifact="other-assessment")
        try:
            validate_assessment_bindings([mismatched_run], binding_bundle)
        except ValueError:
            pass
        else:
            raise AssertionError("pre-freeze assessment mismatch was accepted")
        # Correct run IDs and scores do not excuse swapped method labels.
        swapped = [dict(row) for row in valid_candidates]
        swapped[0]["method"], swapped[1]["method"] = swapped[1]["method"], swapped[0]["method"]
        swapped_file = root / "swapped.json"
        write(swapped_file, swapped)
        rejected_receipt = root / "swapped-receipts.json"
        invoke("verifier", manifest, "--candidate-output", swapped_file,
               "--output", rejected_receipt, success=False)
        assert not rejected_receipt.exists()

        duplicate_file = root / "duplicate.json"
        write(duplicate_file, valid_candidates + [valid_candidates[0]])
        invoke("verifier", manifest, "--candidate-output", duplicate_file,
               "--output", root / "duplicate-receipts.json", success=False)

        missing_file = root / "missing-arm.json"
        write(missing_file, valid_candidates[:1])
        invoke("verifier", manifest, "--candidate-output", missing_file,
               "--output", root / "missing-receipts.json", success=False)

        # Aggregation preserves binding and explicitly reports a one-arm pair.
        incomplete_scores = root / "incomplete-scores.json"
        write(incomplete_scores, score_rows[:1])
        incomplete_report_path = root / "incomplete-report.json"
        invoke("aggregator", manifest, "--scores-input", incomplete_scores,
               "--output", incomplete_report_path)
        incomplete_report = read(incomplete_report_path)
        assert incomplete_report["status"] == "incomplete"
        assert incomplete_report["incomplete_pairs"] == [
            {"control_id": "affine", "seed": 93091,
             "present_methods": ["ordinary_lm"],
             "missing_methods": ["ordinary_lm_rank_fallback"], "status": "incomplete"},
            {"control_id": "quadratic", "seed": 93091,
             "present_methods": [],
             "missing_methods": ["ordinary_lm", "ordinary_lm_rank_fallback"], "status": "incomplete"},
        ]
        from pipeline_stage import BENCHMARK
        write(root / "pipeline-commands.json", COMMANDS)
        write(root / "rehearsal-record.json", {
            "synthetic_only": True,
            "training_fixture_sha256": sha(training),
            "assessment_fixture_sha256": {"affine": sha(assessment), "quadratic": sha(quadratic_assessment)},
            "runner_sha256": sha(STAGE),
            "shared_pipeline_helper_sha256": sha(HERE / "pipeline_stage.py"),
            "benchmark_executable_path": str(BENCHMARK.resolve()),
            "benchmark_executable_sha256": sha(BENCHMARK),
            "expected_paired_counts": {"affine": {"gains": 0, "ties": 1, "losses": 0},
                                       "quadratic": {"gains": 0, "ties": 1, "losses": 0}},
            "negative_cases": ["wrong_assessment_prediction", "swapped_assessment_artifact",
                               "assessment_bytes_changed", "swapped_arm_labels",
                               "duplicate_candidate", "missing_arm"],
        })
        print(json.dumps({
            "status": "passed",
            "synthetic_only": True,
            "runner_executable": str(BENCHMARK.resolve()),
            "run_ids": [row["run_id"] for row in runs],
            "equations": {row["method"]: row["equation"] for row in valid_candidates},
            "heldout_mse": {row["run_id"]: row["heldout_mse"] for row in score_rows},
            "paired_recovery": report["paired_recovery"],
            "negative_cases": ["wrong_assessment_prediction", "assessment_bundle_mismatch", "swapped_labels", "duplicate_candidate", "missing_arm"],
            "incomplete_pairs": incomplete_report["incomplete_pairs"],
        }, sort_keys=True))


if __name__ == "__main__":
    main()
