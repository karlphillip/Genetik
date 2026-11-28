#!/usr/bin/env python3
"""Pinned descriptor stages for rank-aware fallback synthetic and target runs."""
import argparse
import csv
import hashlib
import json
import math
import pathlib
import tempfile

from pipeline_stage import BENCHMARK, EVALUATION_INPUTS, canonical, digest, execute_search, expression_value, read, write


def records(paths):
    result = []
    for path in paths:
        value = read(path)
        result.extend(value if isinstance(value, list) else [value])
    return result


def read_rows(path):
    path = pathlib.Path(path)
    content = path.read_bytes()
    if path.suffix == ".json":
        data = json.loads(content)
        return data["rows"], digest(content), data.get("id", path.name)
    with path.open(newline="", encoding="utf-8") as stream:
        rows = [{"x": float(row["x"]), "expected": float(row["y"])} for row in csv.DictReader(stream)]
    return rows, digest(content), path.name


def to_csv(rows, directory, name):
    path = pathlib.Path(directory) / (name + ".csv")
    with path.open("w", encoding="utf-8") as stream:
        stream.write("x,y\n")
        for row in rows:
            stream.write(f"{row['x']},{row['expected']}\n")
    return path


def training_for(run, controls, temporary):
    control = controls.get(run["control_id"], {})
    training = control.get("training")
    if training:
        path = pathlib.Path(training["path"])
        rows, sha, _ = read_rows(path)
        return path if path.suffix != ".json" else to_csv(rows, temporary, run["run_id"]), rows, sha, training["id"]
    path = pathlib.Path(run["training_data_path"])
    rows, sha, artifact = read_rows(path)
    if sha != run["training_data_sha256"]:
        raise ValueError("training artifact checksum mismatch")
    if run.get("training_artifact") and artifact != run["training_artifact"] and path.name != run["training_artifact"]:
        # Target manifests identify the logical artifact separately from its filename.
        artifact = run["training_artifact"]
    return path, rows, sha, artifact


def candidate_for(run, controls, temporary, synthetic):
    training_csv, training_rows, training_sha, artifact_id = training_for(run, controls, temporary)
    model = execute_search(run["method"], run["seed"], training_csv)
    result = {
        **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
        "training_artifact": artifact_id,
        "training_sha256": training_sha,
        "equation": model["equation"],
        "training_mse": model["training_mse"],
        "work": {key: model[key] for key in (
            "candidate_evaluations", "objective_calls", "lm_arithmetic", "selector_evaluations",
            "ordinary_singular_stops", "fallback_attempts", "fits_improved")},
        "process_cpu_seconds": model["cpu_seconds"],
        "process_wall_seconds": model["wall_seconds"],
    }
    if synthetic:
        result["predictions"] = [expression_value(result["equation"], x)
                                 for x in EVALUATION_INPUTS[run["control_id"]]]
    return result


def runner(args):
    manifest = read(args.manifest)
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    synthetic = bool(manifest.get("preflight_id"))
    with tempfile.TemporaryDirectory(prefix="genetik-rank-fallback-") as temporary:
        output = [candidate_for(run, controls, temporary, synthetic) for run in manifest["runs"]]
    write(args.candidate_output, output)


def verifier(args):
    manifest = read(args.manifest)
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    candidates = records(args.candidate_output)
    expected = {row["run_id"] for row in manifest["runs"]}
    if {row["run_id"] for row in candidates} != expected:
        raise ValueError("candidate run set differs from verifier manifest")
    receipts = []
    with tempfile.TemporaryDirectory(prefix="genetik-rank-verify-") as temporary:
        for candidate in candidates:
            run = next(row for row in manifest["runs"] if row["run_id"] == candidate["run_id"])
            _, training_rows, training_sha, artifact_id = training_for(run, controls, temporary)
            if candidate["training_sha256"] != training_sha or candidate["training_artifact"] != artifact_id:
                raise ValueError("candidate training identity mismatch")
            errors = [expression_value(candidate["equation"], row["x"]) - row["expected"]
                      for row in training_rows]
            mse = sum(value * value for value in errors) / len(errors)
            if not math.isclose(mse, candidate["training_mse"], rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError("independent training verification disagrees with candidate MSE")
            receipts.append({
                **{key: candidate[key] for key in ("run_id", "control_id", "method", "seed")},
                "candidate_sha256": digest(canonical(candidate)),
                "status": "verified",
            })
    write(args.verified_output, receipts)


def scorer(args):
    manifest = read(args.manifest)
    controls = {row["id"]: row for row in manifest["controls"]}
    candidates = {row["run_id"]: row for row in records(args.candidate_output)}
    receipts = {row["run_id"]: row for row in read(args.verified_output)}
    scores = []
    for run in manifest["runs"]:
        candidate, receipt = candidates[run["run_id"]], receipts[run["run_id"]]
        if receipt["candidate_sha256"] != digest(canonical(candidate)):
            raise ValueError("scorer candidate receipt mismatch")
        assessment = controls[run["control_id"]]["assessment"]
        rows, assessment_sha, _ = read_rows(assessment["path"])
        artifact_id = assessment["id"]
        if assessment_sha != assessment["sha256"]:
            raise ValueError("assessment artifact identity mismatch")
        predictions = [expression_value(candidate["equation"], row["x"]) for row in rows]
        squared = [(prediction - row["expected"]) ** 2 for prediction, row in zip(predictions, rows)]
        mse = sum(squared) / len(squared)
        score = {
            **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
            "assessment_artifact": artifact_id,
            "assessment_sha256": assessment_sha,
            "checked_observations": len(rows),
            "predictions": predictions,
            "equation": candidate["equation"],
            "heldout_mse": mse,
            "recovered": mse <= 1e-12,
            "exact": all(prediction == row["expected"] for prediction, row in zip(predictions, rows)),
            "fallback_attempts": candidate["work"]["fallback_attempts"],
            "fits_improved": candidate["work"]["fits_improved"],
            "process_cpu_seconds": candidate["process_cpu_seconds"],
            "process_wall_seconds": candidate["process_wall_seconds"],
        }
        scores.append(score)
    write(args.scores_output, scores)


def aggregator(args):
    manifest = read(args.manifest)
    scores = read(args.scores_input)
    by_id = {row["run_id"]: row for row in scores}
    tasks = {}
    for row in scores:
        summary = tasks.setdefault(row["control_id"], {"runs": [], "recovered": 0,
                                                        "fallback_attempts": 0, "fits_improved": 0})
        summary["runs"].append(row)
        summary["recovered"] += int(row["recovered"])
        summary["fallback_attempts"] += row["fallback_attempts"]
        summary["fits_improved"] += row["fits_improved"]
    pairs = {}
    for row in scores:
        pairs.setdefault((row["control_id"], row["seed"]), {})[row["method"]] = row
    paired = {}
    for (control_id, seed), arms in sorted(pairs.items()):
        if set(arms) != {"ordinary_lm", "ordinary_lm_rank_fallback"}:
            continue
        ordinary = arms["ordinary_lm"]
        fallback = arms["ordinary_lm_rank_fallback"]
        task = paired.setdefault(control_id, {"gains": 0, "ties": 0, "losses": 0, "seeds": []})
        if fallback["recovered"] and not ordinary["recovered"]:
            task["gains"] += 1
        elif ordinary["recovered"] and not fallback["recovered"]:
            task["losses"] += 1
        else:
            task["ties"] += 1
        task["seeds"].append({
            "seed": seed,
            "ordinary_recovered": ordinary["recovered"],
            "fallback_recovered": fallback["recovered"],
            "ordinary_mse": ordinary["heldout_mse"],
            "fallback_mse": fallback["heldout_mse"],
            "ordinary_equation": ordinary["equation"],
            "fallback_equation": fallback["equation"],
            "final_winner_changed": ordinary["equation"] != fallback["equation"],
        })
    report = {
        "preflight_id": manifest.get("preflight_id"),
        "assessment_source": "synthetic" if manifest.get("preflight_id") else "heldout_after_freeze",
        "run_count": len(manifest["runs"]),
        "scored_run_count": len(scores),
        "exact_run_count": sum(row["exact"] for row in scores),
        "per_control": {key: {"run_count": len(value["runs"]),
                               "exact_run_count": sum(row["exact"] for row in value["runs"])}
                         for key, value in tasks.items()},
        "status": "passed" if len(by_id) == len(manifest["runs"]) else "failed",
        "run_ids": [row["run_id"] for row in manifest["runs"]],
        "run_bindings": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                         for row in manifest["runs"]],
        "tasks": tasks,
        "paired_recovery": paired,
    }
    write(args.report_output, report)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("runner", "verifier", "scorer", "aggregator"))
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--candidate-output", nargs="*")
    parser.add_argument("--training-data")
    parser.add_argument("--verified-output")
    parser.add_argument("--scores-input")
    parser.add_argument("--scores-output")
    parser.add_argument("--report-output")
    parser.add_argument("--candidate-file")
    parser.add_argument("--verified-file")
    # Output paths are explicit so the supervisor can bind them to receipt slots.
    parser.add_argument("--output")
    args = parser.parse_args()
    if args.stage == "runner":
        if not args.output:
            parser.error("runner needs --output")
        args.candidate_output = args.output
        runner(args)
    elif args.stage == "verifier":
        if not args.candidate_output or not args.output:
            parser.error("verifier needs --candidate-output and --output")
        args.verified_output = args.output
        verifier(args)
    elif args.stage == "scorer":
        if not args.candidate_output or not args.verified_output or not args.output:
            parser.error("scorer needs candidate, verifier and output files")
        args.scores_output = args.output
        scorer(args)
    else:
        if not args.scores_input or not args.output:
            parser.error("aggregator needs --scores-input and --output")
        args.report_output = args.output
        aggregator(args)


if __name__ == "__main__":
    main()
