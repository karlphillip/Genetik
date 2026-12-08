#!/usr/bin/env python3
"""Run one bounded synthetic representative through runner and all campaign assessment stages."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/missed_law_successor_experiment_20261208"
STAGE = ROOT / "research/missed_law_search_diagnosis_20261206/revision_02/source/bounded_stage.py"
TASKSET = Path("/usr/bin/taskset")
PYTHON = Path("/usr/bin/python3.12")
ADAPTER_SHA256 = "66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f"
TASKSET_SHA256 = "ddd2f16366b29b9887de9185059ceb085fa3fd3952a685047255bca02d6b5c25"
TRAIN_SHA256 = "dd17fa4273d3fa93836a84ed8c0263c0cf23e98a74fd1ed64d65a08321716971"
ASSESSMENT_SHA256 = "35780291691f79f864ef0eb64d249f761d7a571c4936e564570d67c9630d16b0"
RUN_ID = "synthetic-successor-representative-20261208"
CONTROL_ID = "synthetic-non-target-five-input"
SEED = 202612061
SUPERVISOR_CPU_SECONDS = 8
SUPERVISOR_WALL_SECONDS = 3
MAX_ADDRESS_SPACE_BYTES = 536870912
MAX_OUTPUT_BYTES = 16777216
MAX_FILE_BYTES = 1073741824

sys.path.insert(0, str(ROOT))
from scripts.bounded_process import run_bounded_process


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def write_json(path, value):
    Path(path).write_bytes(canonical(value) + b"\n")


def json_default(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)


def measurement(result, parent_wall):
    names = ("status", "returncode", "wall_seconds", "target_wall_seconds",
             "supervisor_wall_seconds", "total_invocation_wall_seconds", "cpu_seconds",
             "target_cpu_seconds", "supervisor_cpu_seconds", "supervisor_cpu_is_lower_bound",
             "worker_process_tree_cpu_seconds", "peak_process_group_rss_bytes",
             "process_group_rss_available", "harness_diagnostic")
    return {**{name: result.get(name) for name in names},
            "parent_observed_wall_seconds": parent_wall}


def invoke(output, adapter, stage_name, manifest, output_file, workdir, *,
           max_cpu_seconds, max_wall_seconds, extra=()):
    workdir.mkdir(parents=True, exist_ok=False)
    command = [str(TASKSET), "-c", "0", str(PYTHON), "-B", str(STAGE), stage_name,
               "--manifest", str(manifest), "--workdir", str(workdir),
               "--output", str(output_file)]
    command.extend(str(value) for value in extra)
    env = {**os.environ, "GENETIK_SEARCH_ADAPTER": str(adapter),
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C", "LC_ALL": "C"}
    limits = {"max_cpu_seconds": max_cpu_seconds, "max_wall_seconds": max_wall_seconds,
              "supervisor_cpu_seconds": SUPERVISOR_CPU_SECONDS,
              "max_address_space_bytes": MAX_ADDRESS_SPACE_BYTES,
              "max_stdin_bytes": 65536, "max_output_bytes": MAX_OUTPUT_BYTES,
              "max_file_bytes": MAX_FILE_BYTES}
    start = time.monotonic()
    result = run_bounded_process(command, b"", env, output, limits)
    parent_wall = time.monotonic() - start
    result_path = output / f"bounded-result-{stage_name}.json"
    result_path.write_text(json.dumps(result, sort_keys=True, indent=2, default=json_default) + "\n")
    if result.get("status") != "completed" or result.get("returncode") != 0:
        raise RuntimeError(f"{stage_name} failed: {result.get('status')}: {result.get('harness_diagnostic')}")
    return {"name": stage_name, "command": command, "limits": limits,
            "result_file": str(result_path.relative_to(output)),
            "measurement": measurement(result, parent_wall)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", required=True, type=Path)
    parser.add_argument("--output-directory", required=True, type=Path)
    parser.add_argument("--core", type=int, default=0)
    args = parser.parse_args()
    adapter = args.adapter.resolve(strict=True)
    if sha(adapter) != ADAPTER_SHA256:
        raise ValueError(f"qualified adapter hash mismatch: {sha(adapter)}")
    if sha(TASKSET) != TASKSET_SHA256:
        raise ValueError("taskset executable hash changed")
    if not PYTHON.is_file() or sha(PYTHON) != "a7d56a8a764faf7bbf5c164055a48fd072be52287bdeb523a9e07b2042f4e7e1":
        raise ValueError("pinned Python runtime is missing or changed")
    if args.core != 0:
        raise ValueError("frozen representative configuration binds CPU 0")

    training_source = STUDY / "inputs/synthetic-train.csv"
    assessment_source = STUDY / "inputs/synthetic-assessment.csv"
    if sha(training_source) != TRAIN_SHA256 or sha(assessment_source) != ASSESSMENT_SHA256:
        raise ValueError("frozen synthetic fixture identity changed")
    output = args.output_directory.resolve()
    try:
        output.relative_to(ROOT)
    except ValueError:
        pass
    else:
        raise ValueError("synthetic run output must be outside the source worktree")
    if output.exists():
        raise FileExistsError(f"refusing to reuse synthetic output directory: {output}")
    output.mkdir(parents=True)
    (output / "inputs").mkdir()
    training = output / "inputs/synthetic-train.csv"
    assessment = output / "inputs/synthetic-assessment.csv"
    shutil.copyfile(training_source, training)
    shutil.copyfile(assessment_source, assessment)

    capture = output / "capture"
    capture.mkdir()
    runner_manifest = output / "runner-manifest.json"
    run = {"run_id": RUN_ID, "control_id": CONTROL_ID, "method": "ordinary_lm_trace",
           "seed": SEED, "training_artifact": "synthetic-training",
           "training_path": str(training), "training_sha256": sha(training),
           "capture": {"trace_path": str(capture / "trace.jsonl"),
                       "snapshot_path": str(capture / "snapshots.jsonl")}}
    runner = {"mode": "campaign", "runs": [run]}
    write_json(runner_manifest, runner)
    candidate_output = output / "candidate-outputs.json"
    measurements = []
    measurements.append(invoke(output, adapter, "runner", runner_manifest, candidate_output,
                               output / "work/runner", max_cpu_seconds=117,
                               max_wall_seconds=117))

    candidates = json.loads(candidate_output.read_bytes())
    if len(candidates) != 1:
        raise ValueError("runner did not create its one candidate export")
    candidate = candidates[0]
    if (candidate.get("run_id") != RUN_ID or candidate.get("adapter_status") != "completed"
            or candidate.get("search_stop") != "cancelled"
            or float(candidate.get("adapter_wall_seconds", 0.0)) < 109.0):
        raise ValueError("representative search did not reach its frozen graceful-stop outcome")

    verifier_output = output / "verified-receipts.json"
    measurements.append(invoke(output, adapter, "verifier", runner_manifest, verifier_output,
        output / "work/verifier", max_cpu_seconds=60, max_wall_seconds=90,
        extra=("--candidate-output", candidate_output)))
    verified = json.loads(verifier_output.read_bytes())
    if (len(verified) != 1 or verified[0].get("status") != "verified"
            or verified[0].get("candidate_sha256") != hashlib.sha256(canonical(candidate)).hexdigest()):
        raise ValueError("campaign verifier did not bind the synthetic candidate export")

    scorer_manifest = output / "scorer-manifest.json"
    assessment_ref = {"id": "synthetic-assessment", "path": str(assessment), "sha256": sha(assessment)}
    scorer_control = {"id": CONTROL_ID,
                      "training": {"id": "synthetic-training", "path": str(training), "sha256": sha(training)},
                      "assessment": assessment_ref}
    scorer_run = {**run, "assessment_artifact": assessment_ref["id"],
                  "assessment_sha256": assessment_ref["sha256"]}
    write_json(scorer_manifest, {"controls": [scorer_control], "runs": [scorer_run]})
    assessment_bundle = output / "assessment-bundle.json"
    write_json(assessment_bundle, {"datasets": {CONTROL_ID: assessment_ref}})
    score_output = output / "scores.json"
    measurements.append(invoke(output, adapter, "scorer", scorer_manifest, score_output,
        output / "work/scorer", max_cpu_seconds=117, max_wall_seconds=180,
        extra=("--candidate-output", candidate_output,
               "--verified-receipts", verifier_output,
               "--assessment-bundle", assessment_bundle)))
    scores = json.loads(score_output.read_bytes())
    if (len(scores) != 1 or scores[0].get("run_id") != RUN_ID
            or scores[0].get("assessment_artifact") != assessment_ref["id"]
            or not math.isfinite(float(scores[0].get("heldout_mse", math.nan)))
            or scores[0].get("heldout_rows") != 256):
        raise ValueError("campaign scorer did not score the frozen synthetic assessment set")

    aggregator_manifest = output / "aggregator-manifest.json"
    write_json(aggregator_manifest, {"runs": [scorer_run]})
    aggregate_output = output / "aggregate.json"
    measurements.append(invoke(output, adapter, "aggregator", aggregator_manifest, aggregate_output,
        output / "work/aggregator", max_cpu_seconds=20, max_wall_seconds=30,
        extra=("--scores-input", score_output)))
    aggregate = json.loads(aggregate_output.read_bytes())
    if (aggregate.get("run_count") != 1 or aggregate.get("scored_run_count") != 1
            or len(aggregate.get("scores", [])) != 1):
        raise ValueError("campaign aggregator did not accept the verified score")

    tracked = [training, assessment, runner_manifest, candidate_output,
               verifier_output, scorer_manifest, assessment_bundle, score_output,
               aggregator_manifest, aggregate_output, capture / "trace.jsonl",
               capture / "snapshots.jsonl"]
    hashes = {str(path.relative_to(output)): sha(path) for path in tracked}
    trace_rows = sum(1 for _ in (capture / "trace.jsonl").open())
    snapshot_rows = sum(1 for _ in (capture / "snapshots.jsonl").open())
    result = {"status": "passed", "synthetic_only": True,
              "target_searches": 0, "live_ledger_writes": 0,
              "configuration": {"core": args.core, "seed": SEED,
                  "worker_cpu_seconds": 117, "supervisor_cpu_seconds": SUPERVISOR_CPU_SECONDS,
                  "worker_wall_seconds": 117, "outer_hard_wall_seconds": 120,
                  "internal_graceful_stop_seconds": 110,
                  "startup_included_in_worker_wall": True},
              "run_id": RUN_ID, "candidate": candidate,
              "candidate_export_sha256": hashes["candidate-outputs.json"],
              "verifier_receipt": verified[0], "score": scores[0], "aggregate": aggregate,
              "capture": {"trace_records": trace_rows, "snapshot_records": snapshot_rows,
                          "trace_sha256": hashes["capture/trace.jsonl"],
                          "snapshots_sha256": hashes["capture/snapshots.jsonl"]},
              "stages": measurements, "artifact_sha256": hashes}
    write_json(output / "synthetic-result.json", result)
    result["synthetic_result_sha256"] = sha(output / "synthetic-result.json")
    print(json.dumps({"output_directory": str(output),
                      "status": result["status"],
                      "run_id": RUN_ID,
                      "candidate_export_sha256": result["candidate_export_sha256"],
                      "synthetic_result_sha256": result["synthetic_result_sha256"],
                      "stage_statuses": [m["measurement"]["status"] for m in measurements]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
