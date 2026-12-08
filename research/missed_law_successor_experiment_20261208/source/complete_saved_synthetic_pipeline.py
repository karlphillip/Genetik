#!/usr/bin/env python3
"""Run only verifier, scorer, and aggregator on a saved synthetic candidate."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "research/missed_law_successor_experiment_20261208"
STAGE = ROOT / "research/missed_law_search_diagnosis_20261206/revision_02/source/bounded_stage.py"
TASKSET = Path("/usr/bin/taskset")
PYTHON = Path("/usr/bin/python3.12")
ADAPTER_SHA256 = "66a84703a4e16c4d5a23398128844bcfff5e412acaeb18c06d9490bccd9b1a0f"
TASKSET_SHA256 = "ddd2f16366b29b9887de9185059ceb085fa3fd3952a685047255bca02d6b5c25"
RUN_ID = "synthetic-successor-representative-20261208"
CONTROL_ID = "synthetic-non-target-five-input"
SEED = 202612061
SUPERVISOR_CPU_SECONDS = 8
sys.path.insert(0, str(ROOT))
from scripts.bounded_process import run_bounded_process


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def write(path, value):
    Path(path).write_bytes(canonical(value) + b"\n")


def json_default(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)


def invoke(output, adapter, stage_name, manifest, output_file, workdir, *, max_cpu, max_wall, extra=()):
    workdir.mkdir(parents=True, exist_ok=False)
    command = [str(TASKSET), "-c", "0", str(PYTHON), "-B", str(STAGE), stage_name,
               "--manifest", str(manifest), "--workdir", str(workdir), "--output", str(output_file)]
    command.extend(str(value) for value in extra)
    env = {**os.environ, "GENETIK_SEARCH_ADAPTER": str(adapter), "OMP_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C", "LC_ALL": "C"}
    limits = {"max_cpu_seconds": max_cpu, "max_wall_seconds": max_wall,
              "supervisor_cpu_seconds": SUPERVISOR_CPU_SECONDS,
              "max_address_space_bytes": 536870912, "max_stdin_bytes": 65536,
              "max_output_bytes": 16777216, "max_file_bytes": 1073741824}
    before = time.monotonic()
    result = run_bounded_process(command, b"", env, output, limits)
    parent_wall = time.monotonic() - before
    result_path = output / f"bounded-result-{stage_name}.json"
    result_path.write_text(json.dumps(result, sort_keys=True, indent=2, default=json_default) + "\n")
    if result.get("status") != "completed" or result.get("returncode") != 0:
        raise RuntimeError(f"{stage_name}: {result.get('status')}: {result.get('harness_diagnostic')}")
    keep = ("status", "returncode", "wall_seconds", "target_wall_seconds", "supervisor_wall_seconds",
            "total_invocation_wall_seconds", "cpu_seconds", "target_cpu_seconds", "supervisor_cpu_seconds",
            "supervisor_cpu_is_lower_bound", "worker_process_tree_cpu_seconds", "peak_process_group_rss_bytes",
            "process_group_rss_available", "harness_diagnostic")
    return {"name": stage_name, "limits": limits,
            "result_file": result_path.name,
            "measurement": {**{k: result.get(k) for k in keep}, "parent_observed_wall_seconds": parent_wall}}


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: complete_saved_synthetic_pipeline.py ADAPTER OUTPUT_DIRECTORY")
    adapter = Path(sys.argv[1]).resolve(strict=True)
    output = Path(sys.argv[2]).resolve(strict=True)
    if sha(adapter) != ADAPTER_SHA256 or sha(TASKSET) != TASKSET_SHA256:
        raise ValueError("pinned adapter or taskset hash mismatch")
    if sha(PYTHON) != "a7d56a8a764faf7bbf5c164055a48fd072be52287bdeb523a9e07b2042f4e7e1":
        raise ValueError("pinned Python runtime mismatch")
    if output.is_relative_to(ROOT):
        raise ValueError("saved synthetic outputs must remain outside source tree")
    candidate_path = output / "candidate-outputs.json"
    candidate_rows = json.loads(candidate_path.read_bytes())
    if len(candidate_rows) != 1:
        raise ValueError("saved runner did not export exactly one candidate")
    candidate = candidate_rows[0]
    runner_result = json.loads((output / "bounded-result-runner.json").read_text())
    if (runner_result.get("status") != "completed" or runner_result.get("returncode") != 0
            or candidate.get("run_id") != RUN_ID or candidate.get("seed") != SEED
            or candidate.get("control_id") != CONTROL_ID or candidate.get("search_stop") != "cancelled"
            or candidate.get("trace_dropped") != 0 or candidate.get("trace_records", 0) <= 0
            or candidate.get("adapter_wall_seconds", 0) < 109):
        raise ValueError("runner receipt/export does not demonstrate the frozen graceful-stop run")
    trace = output / "capture/trace.jsonl"
    snapshots = output / "capture/snapshots.jsonl"
    trace_count = sum(1 for _ in trace.open())
    snapshot_count = sum(1 for _ in snapshots.open())
    if trace_count != candidate["trace_records"]:
        raise ValueError("trace file count does not match candidate record")

    training = output / "inputs/synthetic-train.csv"
    assessment = output / "inputs/synthetic-assessment.csv"
    run = {"run_id": RUN_ID, "control_id": CONTROL_ID, "method": "ordinary_lm_trace",
           "seed": SEED, "training_artifact": "synthetic-training", "training_path": str(training),
           "training_sha256": sha(training), "capture": {"trace_path": str(trace), "snapshot_path": str(snapshots)}}
    runner_manifest = output / "runner-manifest.json"
    # Bind the verifier to the exact one-row training-only manifest used for the search.
    write(runner_manifest, {"mode": "campaign", "runs": [run]})
    verified_path = output / "verified-receipts-r02.json"
    measures = [invoke(output, adapter, "verifier", runner_manifest, verified_path,
                       output / "work-verifier-r02", max_cpu=60, max_wall=90,
                       extra=("--candidate-output", candidate_path))]
    verified = json.loads(verified_path.read_bytes())
    if len(verified) != 1 or verified[0].get("status") != "verified":
        raise ValueError("campaign verifier did not verify candidate")

    assessment_ref = {"id": "synthetic-assessment", "path": str(assessment), "sha256": sha(assessment)}
    control = {"id": CONTROL_ID,
               "training": {"id": "synthetic-training", "path": str(training), "sha256": sha(training)},
               "assessment": assessment_ref}
    scorer_run = {**run, "assessment_artifact": assessment_ref["id"],
                  "assessment_sha256": assessment_ref["sha256"]}
    scorer_manifest = output / "scorer-manifest.json"
    write(scorer_manifest, {"controls": [control], "runs": [scorer_run]})
    bundle = output / "assessment-bundle.json"
    write(bundle, {"datasets": {CONTROL_ID: assessment_ref}})
    scores_path = output / "scores-r02.json"
    measures.append(invoke(output, adapter, "scorer", scorer_manifest, scores_path,
        output / "work-scorer-r02", max_cpu=117, max_wall=180,
        extra=("--candidate-output", candidate_path, "--verified-receipts", verified_path,
               "--assessment-bundle", bundle)))
    scores = json.loads(scores_path.read_bytes())
    if len(scores) != 1 or scores[0].get("heldout_rows") != 256 or not math.isfinite(scores[0].get("heldout_mse", math.nan)):
        raise ValueError("scorer did not score all 256 independent synthetic rows")
    aggregator_manifest = output / "aggregator-manifest.json"
    write(aggregator_manifest, {"runs": [scorer_run]})
    aggregate_path = output / "aggregate-r02.json"
    measures.append(invoke(output, adapter, "aggregator", aggregator_manifest, aggregate_path,
        output / "work-aggregator-r02", max_cpu=20, max_wall=30, extra=("--scores-input", scores_path)))
    aggregate = json.loads(aggregate_path.read_bytes())
    if aggregate.get("run_count") != 1 or aggregate.get("scored_run_count") != 1:
        raise ValueError("aggregator did not accept the scored synthetic run")

    names = ["inputs/synthetic-train.csv", "inputs/synthetic-assessment.csv", "runner-manifest.json",
             "candidate-outputs.json", "bounded-result-runner.json", "verified-receipts-r02.json",
             "scorer-manifest.json", "assessment-bundle.json", "scores-r02.json", "aggregator-manifest.json",
             "aggregate-r02.json", "capture/trace.jsonl", "capture/snapshots.jsonl"]
    hashes = {name: sha(output / name) for name in names}
    result = {"status": "passed", "synthetic_only": True, "target_searches": 0,
              "live_ledger_writes": 0, "candidate": candidate,
              "candidate_export_sha256": hashes["candidate-outputs.json"],
              "runner": runner_result,
              "capture": {"trace_records": trace_count, "snapshot_records": snapshot_count,
                          "trace_sha256": hashes["capture/trace.jsonl"],
                          "snapshots_sha256": hashes["capture/snapshots.jsonl"]},
              "verifier_receipt": verified[0], "score": scores[0], "aggregate": aggregate,
              "postprocessing_stages": measures, "artifact_sha256": hashes,
              "note": "The first orchestration attempt stopped after runner export because its wrapper expected an adapter_status field absent by design from campaign exports. The durable bounded result and candidate are preserved; this continuation reused that candidate without rerunning search."}
    write(output / "synthetic-result.json", result)
    result["synthetic_result_sha256"] = sha(output / "synthetic-result.json")
    print(json.dumps({"status": result["status"], "output_directory": str(output),
        "candidate_export_sha256": result["candidate_export_sha256"],
        "synthetic_result_sha256": result["synthetic_result_sha256"],
        "postprocessing": [x["measurement"]["status"] for x in measures]}, sort_keys=True))


if __name__ == "__main__":
    main()
