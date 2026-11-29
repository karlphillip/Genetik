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
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=pathlib.Path)
    args = parser.parse_args()
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        context = nullcontext(args.output_dir.resolve())
    else:
        context = tempfile.TemporaryDirectory(prefix="genetik-bounded-synthetic-")
    with context as location:
        root = pathlib.Path(location)
        # These fixtures are generated here and do not reference the target study data.
        training = root / "synthetic-training.json"
        assessment = root / "synthetic-assessment.json"
        write(training, {"id": "synthetic-affine-training",
                         "rows": [{"x": x, "expected": x} for x in (-2, -1, 0, 1, 2)]})
        write(assessment, {"id": "synthetic-affine-assessment",
                           "rows": [{"x": x, "expected": x} for x in (-2, 0, 2)]})
        runs = [
            {"run_id": f"synthetic-affine-{method}-101", "control_id": "affine",
             "method": method, "seed": 101, "training_artifact": "synthetic-affine-training",
             "assessment_artifact": "synthetic-affine-assessment"}
            for method in ("ordinary_lm", "ordinary_lm_rank_fallback")
        ]
        manifest_data = {
            "preflight_id": "rank-fallback-bounded-regression-synthetic-only",
            "controls": [{"id": "affine",
                          "training": {"id": "synthetic-affine-training", "path": str(training)},
                          "assessment": {"id": "synthetic-affine-assessment",
                                         "path": str(assessment), "sha256": sha(assessment)}}],
            "runs": runs,
        }
        manifest = root / "manifest.json"
        write(manifest, manifest_data)

        candidates = root / "candidates.json"
        invoke("runner", manifest, "--output", candidates)
        valid_candidates = read(candidates)
        assert len(valid_candidates) == 2
        assert {row["method"] for row in valid_candidates} == {
            "ordinary_lm", "ordinary_lm_rank_fallback"}
        assert all(row["equation"] != "0" for row in valid_candidates)

        receipts = root / "receipts.json"
        invoke("verifier", manifest, "--candidate-output", candidates, "--output", receipts)
        verified = read(receipts)
        assert len(verified) == 2 and all(row["status"] == "verified" for row in verified)

        scores = root / "scores.json"
        invoke("scorer", manifest, "--candidate-output", candidates,
               "--verified-output", receipts, "--output", scores)
        score_rows = read(scores)
        assert len(score_rows) == 2
        assert all(row["run_id"] in {run["run_id"] for run in runs} for row in score_rows)

        report_path = root / "paired-report.json"
        invoke("aggregator", manifest, "--scores-input", scores, "--output", report_path)
        report = read(report_path)
        # Both actual executable outputs recover the held-out identity fixture.
        assert report["paired_recovery"]["affine"]["gains"] == 0
        assert report["paired_recovery"]["affine"]["ties"] == 1
        assert report["paired_recovery"]["affine"]["losses"] == 0
        assert report["incomplete_pairs"] == [] and report["status"] == "passed"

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
        assert incomplete_report["incomplete_pairs"] == [{
            "control_id": "affine", "seed": 101,
            "present_methods": ["ordinary_lm"],
            "missing_methods": ["ordinary_lm_rank_fallback"],
            "status": "incomplete",
        }]
        from pipeline_stage import BENCHMARK
        write(root / "pipeline-commands.json", COMMANDS)
        write(root / "rehearsal-record.json", {
            "synthetic_only": True,
            "training_fixture_sha256": sha(training),
            "assessment_fixture_sha256": sha(assessment),
            "runner_sha256": sha(STAGE),
            "shared_pipeline_helper_sha256": sha(HERE / "pipeline_stage.py"),
            "benchmark_executable_path": str(BENCHMARK.resolve()),
            "benchmark_executable_sha256": sha(BENCHMARK),
            "expected_paired_counts": {"gains": 0, "ties": 1, "losses": 0},
            "negative_cases": ["swapped_arm_labels", "duplicate_candidate", "missing_arm"],
        })
        print(json.dumps({
            "status": "passed",
            "synthetic_only": True,
            "runner_executable": str((HERE.parents[2] / "out/rank-aware-fallback-admission/genetik-rank-fallback").resolve()),
            "run_ids": [row["run_id"] for row in runs],
            "equations": {row["method"]: row["equation"] for row in valid_candidates},
            "heldout_mse": {row["method"]: row["heldout_mse"] for row in score_rows},
            "paired_recovery": report["paired_recovery"]["affine"],
            "negative_cases": ["swapped_labels", "duplicate_candidate", "missing_arm"],
            "incomplete_pair": incomplete_report["incomplete_pairs"][0],
        }, sort_keys=True))


if __name__ == "__main__":
    main()
