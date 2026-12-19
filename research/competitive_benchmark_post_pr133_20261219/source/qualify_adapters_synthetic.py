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

HERE = Path(__file__).resolve().parent
PIPELINE = HERE / "pipeline_stage.py"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def synthetic_rows(family: str, dimensions: int, offset: float):
    rows = []
    for i in range(24):
        z = (i + offset) / 12.0 - 1.0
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


def stage(name: str, manifest: Path, output: Path, extra=()) -> None:
    cmd = [sys.executable, str(PIPELINE), name, "--manifest", str(manifest),
           *extra, "--output", str(output)]
    result = subprocess.run(cmd, check=False, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=600,
                            env={**os.environ, "PYTHONNOUSERSITE": "1"})
    if result.returncode:
        raise RuntimeError(f"production {name} stage failed ({result.returncode}): "
                           f"{result.stderr[-2000:]} {result.stdout[-2000:]}")


def run(root: Path, runtime: dict, search_seconds: int, process_seconds: int):
    out = root / "adapter-runs"
    dimensions = {"historical": 1, "recent": 2, "feynman": 5}
    tasks, configs, runs, candidate_rows = [], ("A", "B", "C", "PySR", "PyOperon"), [], []
    output_paths = []
    for family, dims in dimensions.items():
        task = f"synthetic_{family}"
        train = root / "data" / f"{task}-training.csv"
        assessment = root / "data" / f"{task}-assessment.csv"
        write_csv(train, dims, synthetic_rows(family, dims, 0.0))
        write_csv(assessment, dims, synthetic_rows(family, dims, 0.5))
        tasks.append({"task": task, "training_path": str(train),
                      "assessment_path": str(assessment)})
        for config in configs:
            run_id = f"{task}-{config.lower()}"
            fw = "Genetik" if config in ("A", "B", "C") else config
            manifest = {"kind": "search", "run_id": run_id, "task": task,
                "task_family": family, "framework": fw, "configuration": config,
                "config": config, "seed": 20261219 + len(runs),
                "training_path": str(train), "training_sha256": sha(train),
                "dimensions": dims, "training_rows": 24, "grammar_family": family,
                "operon_symbols": ("add,sub,mul,div,sin" if family in ("historical", "feynman")
                                   else "add,sub,mul,div,sin,cos,exp,log,sqrt"),
                "search_seconds": search_seconds, "process_seconds": process_seconds,
                "output_directory": str(out / run_id), "runtime": runtime}
            manifest_path = root / "manifests" / f"{run_id}.json"
            write_json(manifest_path, manifest)
            candidate_path = root / "candidates" / f"{run_id}.json"
            stage("runner", manifest_path, candidate_path)
            candidate = json.loads(candidate_path.read_text())
            runs.append({"run_id": run_id, "task": task, "task_family": family,
                "configuration": config, "seed": manifest["seed"], "training_path": str(train),
                "training_sha256": sha(train), "training_artifact": f"{task}-training",
                "assessment_artifact": f"{task}-assessment", "assessment_sha256": sha(assessment),
                "dimensions": dims, "training_rows": 24, "grammar_family": family})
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
    args = parser.parse_args()
    runtime = json.loads(args.runtime.read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    report, verified, scores = run(args.output, runtime, args.search_seconds, args.process_seconds)
    known, known_rows = run_known_control(args.output)
    summary = {"schema": 1, "synthetic_only": True, "actual_search_runs": len(verified),
        "actual_search_all_verified": all(row["status"] == "verified" for row in verified),
        "actual_search_all_assessment_scored": all(row["heldout_status"] == "scored" for row in scores),
        "known_equation_exact_runs": len(known_rows), "known_equation_all_exact": all(
            row["heldout_mse"] == 0.0 for row in known_rows),
        "miniature_report": report, "known_equation_report": known,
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
        yield json.loads(path.read_text())


if __name__ == "__main__":
    main()
