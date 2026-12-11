#!/usr/bin/env python3
"""Frozen bounded-program entrypoint for PySR search and assessment stages."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent


def synthetic_stage(stage: str, manifest_path: Path, workdir: Path) -> None:
    manifest = json.loads(manifest_path.read_text())
    runs = manifest["runs"]
    bindings = [{key: row[key] for key in ("run_id", "control_id", "method", "seed")} for row in runs]
    controls = {control["id"]: control for control in manifest.get("controls", [])}
    if stage == "aggregator" and not controls:
        controls = {control_id: {"id": control_id}
                    for control_id in dict.fromkeys(row["control_id"] for row in runs)}
    candidate_path = workdir / "candidate-outputs.json"
    verified_path = workdir / "verified-receipts.json"
    scores_path = workdir / "independent-scores.json"
    if stage == "runner":
        outputs = []
        for run in runs:
            control = controls[run["control_id"]]
            training_path = Path(control["training"]["path"])
            training = json.loads(training_path.read_text())
            training_sha = __import__("hashlib").sha256(training_path.read_bytes()).hexdigest()
            # The synthetic preflight fixtures are deliberately fixed, distinct,
            # and independent from the PMLB target rows.
            if run["control_id"] == "feynman_I_13_12":
                equation, predictions = "x0*2", [-2.0, 0.0, 2.0]
            else:
                equation, predictions = "x0*x0", [9.0, 1.0, 4.0]
            outputs.append({
                **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
                "training_artifact": control["training"]["id"],
                "training_sha256": training_sha,
                "equation": equation,
                "predictions": predictions,
                "synthetic_training_rows": len(training["rows"]),
            })
        candidate_path.write_text(json.dumps(outputs, sort_keys=True) + "\n")
    elif stage == "verifier":
        outputs = json.loads(candidate_path.read_text())
        by_id = {row["run_id"]: row for row in outputs}
        if set(by_id) != {row["run_id"] for row in runs}:
            raise ValueError("synthetic verifier candidate run set mismatch")
        verified = []
        for run in runs:
            output = by_id[run["run_id"]]
            verified.append({
                **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
                "candidate_sha256": __import__("hashlib").sha256(
                    json.dumps(output, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "status": "verified",
            })
        verified_path.write_text(json.dumps(verified, sort_keys=True) + "\n")
    elif stage == "scorer":
        outputs = {row["run_id"]: row for row in json.loads(candidate_path.read_text())}
        verified = {row["run_id"]: row for row in json.loads(verified_path.read_text())}
        scores = []
        for run in runs:
            control = controls[run["control_id"]]
            assess_path = Path(control["assessment"]["path"])
            assessment = json.loads(assess_path.read_text())
            output = outputs[run["run_id"]]
            expected = [float(row["expected"]) for row in assessment["rows"]]
            if output["predictions"] != expected:
                raise ValueError(f"synthetic scorer mismatch for {run['run_id']}")
            scores.append({
                **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
                "assessment_artifact": control["assessment"]["id"],
                "assessment_sha256": control["assessment"]["sha256"],
                "checked_observations": len(expected),
                "exact": True,
            })
        scores_path.write_text(json.dumps(scores, sort_keys=True) + "\n")
    elif stage == "aggregator":
        scores = json.loads(scores_path.read_text())
        report = {
            "preflight_id": manifest["preflight_id"],
            "assessment_source": "synthetic",
            "run_count": len(runs),
            "scored_run_count": len(scores),
            "exact_run_count": sum(bool(row["exact"]) for row in scores),
            "per_control": {
                control_id: {
                    "run_count": sum(row["control_id"] == control_id for row in scores),
                    "exact_run_count": sum(row["control_id"] == control_id and row["exact"] for row in scores),
                }
                for control_id in controls
            },
            "status": "passed",
            "run_ids": [row["run_id"] for row in runs],
            "run_bindings": bindings,
        }
        (workdir / "scientific-report.json").write_text(json.dumps(report, sort_keys=True) + "\n")
    else:
        raise ValueError(f"unknown synthetic stage {stage}")
    status = {"status": "passed", "preflight_id": manifest["preflight_id"], "run_bindings": bindings}
    (workdir / f"{stage}.status.json").write_text(json.dumps(status, sort_keys=True) + "\n")
    if stage == "aggregator" and manifest["preflight_id"] == "pysr-deadline-screen-20261210":
        # Exercise the actual six-slot assessment entry point during the
        # synthetic pipeline qualification. It checks hashes and matrix order,
        # while intentionally hashing (not parsing) held-out rows.
        from assessment import main as assess_main
        proof = workdir / "actual-six-slot-assessment-preflight.json"
        assess_main(["preflight", "--protocol", str(STUDY / "protocol.json"),
                     "--output", str(proof)])


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True, choices=("search", "verify", "score", "aggregate", "synthetic-preflight"))
    parser.add_argument("--stage", choices=("runner", "verifier", "scorer", "aggregator"))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--task")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--run-id")
    parser.add_argument("--training", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--qualification", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {0})
    if args.phase == "synthetic-preflight":
        if not args.stage or args.manifest is None or args.workdir is None:
            raise ValueError("synthetic stage requires --stage, --manifest, and --workdir")
        synthetic_stage(args.stage, args.manifest, args.workdir)
    elif args.phase == "search":
        if not all((args.run_id, args.task, args.seed is not None, args.training, args.output_dir)):
            raise ValueError("search requires run ID, task, seed, training CSV and output directory")
        runtime_python = os.environ["PYSR_PYTHON"]
        runner = HERE / "capture_runner.py"
        target_argv = [runtime_python, str(runner), "--run-id", args.run_id,
                       "--task", args.task, "--seed", str(args.seed),
                       "--training", str(args.training), "--output-dir", str(args.output_dir),
                       "--internal-timeout-seconds", "110"]
        if args.qualification:
            target_argv.append("--qualification")
        os.execve(runtime_python, target_argv, os.environ.copy())
    elif args.phase == "verify":
        from assessment import main as assess_main
        assess_main(["verify", "--protocol", str(HERE.parent / "protocol.json"),
                     "--output", str(HERE.parent / "outputs/assessment/verified-captures.json")])
    elif args.phase == "score":
        from assessment import main as assess_main
        protocol_path = HERE.parent / "protocol.json"
        program = json.loads(protocol_path.read_text())["program_package_dir"]
        assess_main(["score", "--program-dir", program,
                     "--output", str(HERE.parent / "outputs/assessment/scores.json")])
    else:
        from assessment import main as assess_main
        assess_main(["aggregate", "--scores", str(HERE.parent / "outputs/assessment/scores.json"),
                     "--output", str(HERE.parent / "outputs/assessment/results.json")])


if __name__ == "__main__":
    main()
