#!/usr/bin/env python3
"""Run archived candidate assessment with the corrected fixture; never searches."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

STUDY = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
CASE = STUDY / "outputs/synthetic-case-01"
PIPELINE = STUDY / "source/complete_saved_synthetic_pipeline.py"
EXPECTED_CANDIDATE_SHA256 = "1a6bf70895f7cafaa25e9651061e1682e7fcee140d7188b6a35dde8d0a15dc69"
EXPECTED_ASSESSMENT_SHA256 = "5528328ac43bb7cba0bbb4e249c17d497bf0f0dc3427b5aaaa97804646fa9682"
EXPECTED_RUN_ID = "synthetic-successor-representative-20261208"
STAGES = ("verifier", "scorer", "aggregator")
sys.path.insert(0, str(STUDY / "source"))
from check_runner_export import check as check_runner_export


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(candidate, runner_receipt, source_case, assessment, adapter, output, *, pipeline_runner=None):
    candidate, runner_receipt = Path(candidate).resolve(strict=True), Path(runner_receipt).resolve(strict=True)
    source_case, assessment = Path(source_case).resolve(strict=True), Path(assessment).resolve(strict=True)
    adapter, output = Path(adapter).resolve(strict=True), Path(output).resolve()
    # This validates campaign export fields and runner completion independently.
    export_check = check_runner_export(candidate, runner_receipt, expected_run_id=EXPECTED_RUN_ID)
    if sha(candidate) != EXPECTED_CANDIDATE_SHA256:
        raise ValueError("archived candidate hash mismatch")
    if sha(assessment) != EXPECTED_ASSESSMENT_SHA256:
        raise ValueError("corrected assessment hash mismatch")
    if output.is_relative_to(ROOT):
        raise ValueError("fresh run output must remain outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    (output / "inputs").mkdir()
    (output / "capture").mkdir()
    # Preserve the selected historical candidate and its successful receipt.
    (output / "candidate-outputs.json").write_bytes(candidate.read_bytes())
    (output / "bounded-result-runner.json").write_bytes(runner_receipt.read_bytes())
    (output / "runner-export-check.json").write_text(json.dumps(export_check, sort_keys=True, indent=2) + "\n")
    for name in ("trace.jsonl", "snapshots.jsonl"):
        (output / "capture" / name).write_bytes((source_case / "capture" / name).read_bytes())
    (output / "inputs/synthetic-train.csv").write_bytes((STUDY / "inputs/synthetic-train.csv").read_bytes())
    (output / "inputs/synthetic-assessment.csv").write_bytes(assessment.read_bytes())

    command = [sys.executable, "-B", str(PIPELINE), str(adapter), str(output)]
    if pipeline_runner is None:
        subprocess.run(command, check=True)
    else:
        pipeline_runner(command, output)
    result_path = output / "synthetic-result.json"
    if not result_path.is_file():
        raise ValueError("assessment pipeline returned without its result record")
    result = json.loads(result_path.read_bytes())
    if result.get("status") != "passed" or result.get("candidate_export_sha256") != EXPECTED_CANDIDATE_SHA256:
        raise ValueError("saved candidate assessment did not pass the pipeline")
    completed = [stage["name"] for stage in result.get("postprocessing_stages", [])
                 if stage.get("measurement", {}).get("status") == "completed"]
    # The current pinned pipeline result schema may use a compact stage summary.
    if not completed:
        completed = [stage for stage in result.get("completed_stages", []) if stage in STAGES]
    if completed != list(STAGES):
        raise ValueError(f"expected completed stages {STAGES}; observed {completed}")
    if result.get("score", {}).get("assessment_sha256") != EXPECTED_ASSESSMENT_SHA256:
        raise ValueError("pipeline did not score the corrected assessment fixture")
    return {"status": "passed", "synthetic_only": True, "target_searches": 0,
            "live_admission": False, "live_ledger_writes": 0,
            "runner_export_check": export_check, "candidate_sha256": sha(candidate),
            "assessment_sha256": sha(assessment), "completed_stages": completed,
            "score": result["score"], "output_directory": str(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=CASE / "candidate-outputs.json")
    parser.add_argument("--runner-receipt", type=Path, default=CASE / "bounded-result-runner.json")
    parser.add_argument("--source-case", type=Path, default=CASE)
    parser.add_argument("--assessment", type=Path, default=STUDY / "inputs/synthetic-assessment-corrected.csv")
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    result = run(args.candidate, args.runner_receipt, args.source_case, args.assessment,
                 args.adapter, args.output_directory)
    output = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.result:
        args.result.write_text(output)
    print(output, end="")


if __name__ == "__main__":
    main()
