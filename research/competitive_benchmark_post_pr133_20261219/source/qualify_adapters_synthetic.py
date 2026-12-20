#!/usr/bin/env python3
"""Disposable end-to-end adapter qualification on synthetic data only.

This drives the same production runner, verifier, scorer, and aggregator
entrypoints used by the frozen program.  It does not read campaign data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import os

HERE = Path(__file__).resolve().parent
PIPELINE = HERE / "pipeline_stage.py"
REPO = HERE.parents[2]
BOUNDED_RECORDS: list[dict] = []
BOUNDED_LIMITS: dict | None = None
BOUNDED_MEMORY_BYTES = 512 * 1024 * 1024
BOUNDED_SUPERVISOR_CPU_SECONDS = 3


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def synthetic_rows(family: str, dimensions: int, offset: float, count: int = 24):
    rows = []
    for i in range(count):
        z = 2.0 * (i + offset) / max(1, count - 1) - 1.0
        x = [z] + [((i * (j * 7 + 11) + 3 * j) % 23) / 11.0 - 1.0
                   for j in range(1, dimensions)]
        if family == "historical":
            y = 0.25 + 0.5 * x[0]
        elif family == "recent":
            y = math.sin(x[0]) + 0.2 * x[1]
        else:
            y = x[0] * x[1] + 0.1 * x[2] * x[3] * math.sin(x[4])
        rows.append((x, y))
    return rows


def write_csv(path: Path, dimensions: int, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([*(f"x{i}" for i in range(dimensions)), "y"])
        for x, y in rows:
            w.writerow([*(format(v, ".17g") for v in x), format(y, ".17g")])


def stage(name: str, manifest: Path, output: Path, extra=(), *, allow_failure=False) -> dict | None:
    cmd = [sys.executable, str(PIPELINE), name, "--manifest", str(manifest),
           *extra, "--output", str(output)]
    environment = {**os.environ, "PYTHONNOUSERSITE": "1"}
    if BOUNDED_LIMITS is None:
        result = subprocess.run(cmd, check=False, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=600, env=environment)
        if result.returncode:
            if allow_failure:
                return {"status": "nonzero_exit", "returncode": result.returncode,
                        "stderr": result.stderr, "stdout": result.stdout}
            raise RuntimeError(f"production {name} stage failed ({result.returncode}): "
                               f"{result.stderr[-2000:]} {result.stdout[-2000:]}")
        return {"status": "completed", "returncode": result.returncode}
    sys.path.insert(0, str(REPO / "scripts"))
    from bounded_process import run_bounded_process
    allowed = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    if not allowed:
        raise RuntimeError("bounded synthetic qualification requires observable CPU affinity")
    bounded_argv = ["/usr/bin/taskset", "-c", str(allowed[0]), *cmd]
    limits = {"max_address_space_bytes": BOUNDED_MEMORY_BYTES,
              "max_cpu_seconds": BOUNDED_LIMITS[0], "max_wall_seconds": BOUNDED_LIMITS[1],
              "max_output_bytes": 16 * 1024 * 1024, "max_stdin_bytes": 65536,
              "max_file_bytes": 1024 * 1024 * 1024,
              "supervisor_cpu_seconds": BOUNDED_SUPERVISOR_CPU_SECONDS}
    result = run_bounded_process(bounded_argv, b"", environment, REPO, limits)
    record = {key: result.get(key) for key in (
        "status", "returncode", "cpu_seconds", "target_cpu_seconds", "supervisor_cpu_seconds",
        "wall_seconds", "target_wall_seconds", "supervisor_wall_seconds",
        "peak_process_group_rss_bytes", "estimated_combined_peak_rss_bytes",
        "memory_limit_reached", "cpu_limit_reached", "timed_out", "harness_diagnostic")}
    record.update({"stage": name, "output": str(output), "argv": bounded_argv,
                   "affinity_cpu": allowed[0], "address_space_limit_bytes": limits["max_address_space_bytes"]})
    BOUNDED_RECORDS.append(record)
    write_json(output.with_suffix(output.suffix + ".bounded.json"), record)
    if result.get("status") != "completed" or result.get("returncode") != 0:
        details = result.get("stderr", b"").decode("utf-8", errors="replace")[-2000:]
        if allow_failure:
            return record
        raise RuntimeError(f"bounded production {name} stage failed: {record}; {details}")
    return record


def run(root: Path, runtime: dict, search_seconds: int, process_seconds: int,
        representative_sizes: bool = False):
    global BOUNDED_LIMITS, BOUNDED_SUPERVISOR_CPU_SECONDS
    out = root / "adapter-runs"
    dimensions = {"historical": 1, "recent": 2, "feynman": 5}
    row_counts = ({"historical": 128, "recent": 128, "feynman": 512}
                  if representative_sizes else {"historical": 24, "recent": 24, "feynman": 24})
    tasks, configs, runs, candidate_rows = [], ("A", "B", "C", "PySR", "PyOperon"), [], []
    output_paths = []
    for family, dims in dimensions.items():
        task = f"synthetic_{family}"
        train = root / "data" / f"{task}-training.csv"
        assessment = root / "data" / f"{task}-assessment.csv"
        write_csv(train, dims, synthetic_rows(family, dims, 0.0, row_counts[family]))
        write_csv(assessment, dims, synthetic_rows(family, dims, 0.5, max(7, row_counts[family] // 4)))
        tasks.append({"task": task, "training_path": str(train),
                      "assessment_path": str(assessment)})
        for config in configs:
            run_id = f"{task}-{config.lower()}"
            fw = "Genetik" if config in ("A", "B", "C") else config
            profile = {"Genetik": (30, 40, 36, 3), "PySR": (135, 205, 198, 8),
                       "PyOperon": (65, 90, 83, 8)}[fw]
            effective_process_seconds = profile[2] if BOUNDED_LIMITS is not None else process_seconds
            manifest = {"kind": "search", "run_id": run_id, "task": task,
                "task_family": family, "framework": fw, "configuration": config,
                "config": config, "seed": 20261219 + len(runs),
                "training_path": str(train), "training_sha256": sha(train),
                "training_artifact": f"{task}-training",
                "dimensions": dims, "training_rows": row_counts[family], "grammar_family": family,
                "operon_symbols": ("add,sub,mul,div,sin" if family in ("historical", "feynman")
                                   else "add,sub,mul,div,sin,cos,exp,log,sqrt"),
                "search_seconds": search_seconds, "process_seconds": effective_process_seconds,
                "output_directory": str(out / run_id), "runtime": runtime}
            manifest_path = root / "manifests" / f"{run_id}.json"
            write_json(manifest_path, manifest)
            candidate_path = root / "candidates" / f"{run_id}.json"
            if BOUNDED_LIMITS is not None:
                BOUNDED_LIMITS = profile[:2]
                BOUNDED_SUPERVISOR_CPU_SECONDS = profile[3]
            stage_result = stage("runner", manifest_path, candidate_path,
                                 allow_failure=BOUNDED_LIMITS is not None)
            if candidate_path.is_file():
                candidate = json.loads(candidate_path.read_text())
            else:
                mapped_seed = manifest["seed"] if fw == "Genetik" else manifest["seed"] % (2**32)
                candidate = {"run_id": run_id, "task": task, "framework": fw,
                    "configuration": config, "config": config, "seed": manifest["seed"],
                    "framework_seed": mapped_seed,
                    "framework_seed_mapping": "protocol_seed modulo 2**32" if fw != "Genetik" else "protocol_seed unchanged",
                    "training_artifact": manifest["training_artifact"],
                    "training_sha256": manifest["training_sha256"],
                    "protocol_binding": {"run_id": run_id, "task": task, "framework": fw,
                        "configuration": config, "protocol_seed": manifest["seed"],
                        "framework_seed": mapped_seed,
                        "framework_seed_mapping": "protocol_seed modulo 2**32" if fw != "Genetik" else "protocol_seed unchanged",
                        "training_artifact": manifest["training_artifact"],
                        "training_sha256": manifest["training_sha256"]},
                    "candidate_status": "missing_export", "dispatch_status": "bounded_stage_failed",
                    "bounded_stage_status": (stage_result or {}).get("status"), "expression": None}
                write_json(candidate_path, candidate)
            runs.append({"run_id": run_id, "task": task, "task_family": family,
                "configuration": config, "seed": manifest["seed"], "training_path": str(train),
                "training_sha256": sha(train), "training_artifact": f"{task}-training",
                "assessment_artifact": f"{task}-assessment", "assessment_sha256": sha(assessment),
                "dimensions": dims, "training_rows": row_counts[family], "grammar_family": family})
            candidate_rows.append(candidate)
            output_paths.append(candidate_path)

    run_manifest = root / "manifests" / "verify.json"
    # This runtime matrix records real adapter outcomes; it is not the
    # deterministic 255-binding synthetic protocol gate.  Let production
    # verification classify missing/invalid exports so later adapters and
    # the scorer/aggregator still execute.
    write_json(run_manifest, {"runs": runs})
    candidate_bundle = root / "candidates-all.json"
    write_json(candidate_bundle, candidate_rows)
    verified = root / "verified.json"
    stage("verifier", run_manifest, verified,
          ("--candidate-output", str(candidate_bundle)))
    verify_rows = json.loads(verified.read_text())
    if len(verify_rows) != len(runs):
        raise RuntimeError("production verifier omitted a run identity")

    assessment_bundle = root / "assessment-bundle.json"
    write_json(assessment_bundle, {"datasets": {row["task"]: {
        "id": f"{row['task']}-assessment", "path": row["assessment_path"],
        "sha256": sha(Path(row["assessment_path"]))} for row in tasks}})
    score_manifest = root / "manifests" / "score.json"
    write_json(score_manifest, {"runs": [{**r, "assessment_path": next(
        t["assessment_path"] for t in tasks if t["task"] == r["task"])} for r in runs]})
    scores = root / "scores.json"
    stage("scorer", score_manifest, scores,
          ("--candidate-output", str(candidate_bundle), "--verified-receipts", str(verified),
           "--assessment-bundle", str(assessment_bundle)))
    score_rows = json.loads(scores.read_text())
    if len(score_rows) != len(runs):
        raise RuntimeError("production scorer omitted a run identity")
    aggregate = root / "aggregate.json"
    aggregate_manifest = root / "manifests" / "aggregate.json"
    write_json(aggregate_manifest, {})
    stage("aggregator", aggregate_manifest, aggregate,
          ("--scores-input", str(scores),))
    report = json.loads(aggregate.read_text())
    return report, verify_rows, score_rows


def run_known_control(root: Path):
    """Use a known equation only as a deterministic scoring-pipeline control."""
    family_dims = (("historical", 1), ("recent", 2), ("feynman", 5))
    runs, candidates, tasks = [], [], []
    expression = "0.25 + 0.5*x0"
    from independent_eval import evaluate
    for family, dims in family_dims:
        task = f"known_{family}"
        xtrain = [[float(i) / 5.0 - 1.0] + [float(j) / 7.0 - 0.5 for j in range(1, dims)]
                  for i in range(12)]
        xassess = [[float(i) / 9.0 - 0.7] + [float(j) / 6.0 - 0.4 for j in range(1, dims)]
                   for i in range(7)]
        train = root / "known" / f"{task}-training.csv"
        assessment = root / "known" / f"{task}-assessment.csv"
        write_csv(train, dims, [(x, 0.25 + 0.5*x[0]) for x in xtrain])
        write_csv(assessment, dims, [(x, 0.25 + 0.5*x[0]) for x in xassess])
        run_id = f"{task}-known"
        runs.append({"run_id": run_id, "task": task, "task_family": family,
            "configuration": "A", "seed": 1, "training_path": str(train),
            "training_sha256": sha(train), "training_artifact": f"{task}-training",
            "assessment_artifact": f"{task}-assessment", "assessment_sha256": sha(assessment),
            "dimensions": dims, "training_rows": 12, "grammar_family": family})
        pred = evaluate(expression, __import__("numpy").asarray(xtrain))
        candidates.append({"run_id": run_id, "task": task, "task_family": family,
            "configuration": "A", "seed": 1, "expression": expression,
            "candidate_status": "available", "dispatch_status": "completed",
            "native_training_predictions": pred.tolist()})
        tasks.append({"task": task, "training_path": str(train),
                      "assessment_path": str(assessment)})
    run_manifest = root / "known" / "verify.json"
    write_json(run_manifest, {"runs": runs})
    candidate_bundle = root / "known" / "candidates.json"
    write_json(candidate_bundle, candidates)
    verified = root / "known" / "verified.json"
    stage("verifier", run_manifest, verified, ("--candidate-output", str(candidate_bundle)))
    assessment_bundle = root / "known" / "assessment-bundle.json"
    write_json(assessment_bundle, {"datasets": {row["task"]: {
        "id": next(r["assessment_artifact"] for r in runs if r["task"] == row["task"]),
        "path": row["assessment_path"], "sha256": sha(Path(row["assessment_path"]))}
        for row in tasks}})
    score_manifest = root / "known" / "score.json"
    write_json(score_manifest, {"runs": [{**r, "assessment_path": next(
        t["assessment_path"] for t in tasks if t["task"] == r["task"])} for r in runs]})
    scores = root / "known" / "scores.json"
    stage("scorer", score_manifest, scores,
          ("--candidate-output", str(candidate_bundle), "--verified-receipts", str(verified),
           "--assessment-bundle", str(assessment_bundle)))
    rows = json.loads(scores.read_text())
    if len(rows) != 3 or any(r["heldout_mse"] != 0.0 for r in rows):
        raise RuntimeError("known-equation assessment control did not score exactly")
    aggregate_manifest = root / "known" / "aggregate.json"
    write_json(aggregate_manifest, {"tasks": [row["task"] for row in tasks],
                                    "configurations": ["A", "B", "C", "PySR", "PyOperon"]})
    aggregate = root / "known" / "aggregate-report.json"
    stage("aggregator", aggregate_manifest, aggregate, ("--scores-input", str(scores),))
    return json.loads(aggregate.read_text()), rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--runtime", required=True, type=Path,
                        help="explicit runtime manifest; all binaries/projects are pinned by path")
    parser.add_argument("--search-seconds", type=int, default=45)
    parser.add_argument("--process-seconds", type=int, default=55)
    parser.add_argument("--bounded", action="store_true",
                        help="run production stages through the repository bounded process supervisor")
    parser.add_argument("--address-space-mib", type=int, default=512,
                        help="disposable bounded-stage RLIMIT_AS (default: frozen 512 MiB)")
    parser.add_argument("--representative-sizes", action="store_true",
                        help="use synthetic 128-row historical/recent and 512-row Feynman-shaped inputs")
    args = parser.parse_args()
    runtime = json.loads(args.runtime.read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    global BOUNDED_LIMITS, BOUNDED_MEMORY_BYTES, BOUNDED_SUPERVISOR_CPU_SECONDS
    if args.bounded:
        BOUNDED_LIMITS = (360, 420)
    if args.address_space_mib < 512:
        raise SystemExit("qualification address-space limit may not be below the frozen 512 MiB")
    BOUNDED_MEMORY_BYTES = args.address_space_mib * 1024 * 1024
    report, verified, scores = run(args.output, runtime, args.search_seconds, args.process_seconds,
                                   representative_sizes=args.representative_sizes)
    known, known_rows = run_known_control(args.output)
    summary = {"schema": 1, "synthetic_only": True, "actual_search_runs": len(verified),
        "actual_search_all_verified": all(row["status"] == "verified" for row in verified),
        "actual_search_all_assessment_scored": all(row["heldout_status"] == "scored" for row in scores),
        "known_equation_exact_runs": len(known_rows), "known_equation_all_exact": all(
            row["heldout_mse"] == 0.0 for row in known_rows),
        "miniature_report": report, "known_equation_report": known,
        "bounded_execution": {"enabled": args.bounded,
            "stage_count": len(BOUNDED_RECORDS),
            "all_stages_completed": all(row.get("status") == "completed" for row in BOUNDED_RECORDS),
            "charged_cpu_seconds": sum(float(row.get("cpu_seconds") or 0) for row in BOUNDED_RECORDS),
            "elapsed_seconds": sum(float(row.get("wall_seconds") or 0) for row in BOUNDED_RECORDS),
            "address_space_limit_bytes": BOUNDED_MEMORY_BYTES if args.bounded else None,
            "max_supervisor_cpu_seconds": BOUNDED_SUPERVISOR_CPU_SECONDS if args.bounded else None,
            "representative_training_rows": {"historical": 128, "recent": 128, "feynman": 512}
                if args.representative_sizes else {"historical": 24, "recent": 24, "feynman": 24},
            "stages": BOUNDED_RECORDS},
        "adapter_rows": [{"task": row["task"], "configuration": row["configuration"],
            "framework": row["framework"], "status": row["dispatch_status"],
            "verified": next(v["status"] for v in verified if v["run_id"] == row["run_id"]),
            "heldout_mse": next(s["heldout_mse"] for s in scores if s["run_id"] == row["run_id"]),
            "cpu_seconds": row.get("adapter_cpu_seconds"),
            "elapsed_seconds": row.get("adapter_elapsed_seconds"),
            "initializer_called": row.get("initializer_called"),
            "initializer_status": row.get("initializer_status"),
            "constructed_expressions": row.get("constructed_expressions")}
            for row in run_json_candidates(args.output)]}
    write_json(args.output / "qualification-report.json", summary)
    print(json.dumps({"output": str(args.output), "actual_search_runs": len(verified),
                      "all_verified": summary["actual_search_all_verified"],
                      "all_assessment_scored": summary["actual_search_all_assessment_scored"],
                      "known_exact": summary["known_equation_all_exact"]}, sort_keys=True))
    if not (summary["actual_search_all_verified"] and
            summary["actual_search_all_assessment_scored"] and
            summary["known_equation_all_exact"]):
        raise SystemExit("one or more adapter qualification outcomes failed; see qualification-report.json")


def run_json_candidates(root: Path):
    for path in sorted((root / "candidates").glob("*.json")):
        if path.name.endswith(".bounded.json"):
            continue
        yield json.loads(path.read_text())


if __name__ == "__main__":
    main()
