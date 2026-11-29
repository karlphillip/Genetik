#!/usr/bin/env python3
"""Pinned descriptor stages for rank-aware fallback synthetic and target runs."""
import argparse
import ast
import csv
import hashlib
import json
import math
import pathlib
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
from pipeline_stage import BENCHMARK, EVALUATION_INPUTS, canonical, digest, execute_search, expression_value, read, write


def records(paths):
    result = []
    for path in paths:
        value = read(path)
        result.extend(value if isinstance(value, list) else [value])
    return result


RUN_BINDING = ("run_id", "control_id", "method", "seed")


def sinusoid_family(expression):
    """Recognize a separable expression built from sin/cos of affine x0 terms."""
    tree = ast.parse(expression, mode="eval")
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id in ("sin", "cos")]
    if not calls:
        return False
    for call in calls:
        if len(call.args) != 1 or not _is_affine_input(call.args[0]):
            return False

    class ReplaceTrig(ast.NodeTransformer):
        def visit_Call(self, node):
            if isinstance(node.func, ast.Name) and node.func.id in ("sin", "cos"):
                return ast.copy_location(ast.Name(id="_trig_atom", ctx=ast.Load()), node)
            return self.generic_visit(node)

    reduced = ReplaceTrig().visit(tree)
    return not any(isinstance(node, ast.Name) and node.id == "x0" for node in ast.walk(reduced))


def _is_affine_input(node):
    if isinstance(node, ast.Name):
        return node.id == "x0"
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _is_affine_input(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        return _is_affine_input(node.left) and _is_affine_input(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return ((_is_constant_expression(node.left) and _is_affine_input(node.right)) or
                (_is_constant_expression(node.right) and _is_affine_input(node.left)))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _is_affine_input(node.left) and _is_constant_expression(node.right)
    return False


def _is_constant_expression(node):
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _is_constant_expression(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        return _is_constant_expression(node.left) and _is_constant_expression(node.right)
    return False


def manifest_bindings(manifest):
    runs = manifest["runs"]
    by_id = {row["run_id"]: row for row in runs}
    if len(by_id) != len(runs):
        raise ValueError("manifest contains duplicate run IDs")
    return by_id


def unique_by_run_id(rows, expected_ids, label, *, allow_missing=False):
    by_id = {}
    for row in rows:
        run_id = row.get("run_id")
        if run_id in by_id:
            raise ValueError(f"duplicate {label} run ID: {run_id}")
        by_id[run_id] = row
    unexpected = set(by_id) - set(expected_ids)
    missing = set(expected_ids) - set(by_id)
    if unexpected or (missing and not allow_missing):
        raise ValueError(f"{label} run IDs differ from manifest; missing={sorted(missing)}, "
                         f"unexpected={sorted(unexpected)}")
    return by_id


def require_binding(row, expected, label):
    actual = {key: row.get(key) for key in RUN_BINDING}
    wanted = {key: expected[key] for key in RUN_BINDING}
    if actual != wanted:
        raise ValueError(f"{label} manifest binding mismatch: expected {wanted}, got {actual}")


def read_rows(path):
    path = pathlib.Path(path)
    content = path.read_bytes()
    if content.lstrip().startswith(b"{"):
        data = json.loads(content)
        rows = [{"x": row["x"] if "x" in row else row["inputs"][0],
                 "expected": row["expected"]} for row in data["rows"]]
        return rows, digest(content), data.get("id", path.name)
    with path.open(newline="", encoding="utf-8") as stream:
        rows = [{"x": float(row.get("x", row.get("x0"))), "expected": float(row["y"])}
                for row in csv.DictReader(stream)]
    return rows, digest(content), path.name


def to_csv(rows, directory, name):
    path = pathlib.Path(directory) / (name + ".csv")
    with path.open("w", encoding="utf-8") as stream:
        stream.write("x0,y\n")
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
    training_csv = pathlib.Path(temporary) / (run["run_id"] + ".csv")
    if controls:
        control = controls[run["control_id"]]
        source = pathlib.Path(control["training"]["path"])
    else:
        source = pathlib.Path(run["training_data_path"])
    rows, training_sha, artifact_id = read_rows(source)
    to_csv(rows, temporary, run["run_id"])
    training_csv = pathlib.Path(temporary) / (run["run_id"] + ".csv")
    expected_sha = run.get("training_sha256", training_sha)
    if expected_sha != training_sha:
        raise ValueError("training artifact checksum mismatch")
    model = execute_search(run["method"], run["seed"], training_csv,
                           run.get("internal_wall_seconds", 114.0), run.get("population"),
                           run.get("external_wall_timeout_seconds"))
    result = {
        **{key: run[key] for key in ("run_id", "control_id", "method", "seed")},
        "training_artifact": run.get("training_artifact", artifact_id),
        "training_sha256": training_sha,
        "equation": model["equation"],
        "search_stop": model.get("stop"),
        "training_mse": model["training_mse"],
        "work": {key: model[key] for key in (
            "candidate_evaluations", "training_loss_attempts", "lm_objective_evaluations",
            "lm_jacobian_evaluations", "lm_arithmetic", "selector_evaluations",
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
    if args.training_data:
        if len(manifest.get("runs", [])) != 1:
            raise ValueError("campaign runner invocation must bind exactly one run")
        run = manifest["runs"][0]
        training_path = pathlib.Path(args.training_data)
        if digest(training_path.read_bytes()) != run["training_sha256"]:
            raise ValueError("training bundle differs from the frozen run manifest")
        run["training_data_path"] = str(training_path.resolve())
    synthetic = bool(manifest.get("preflight_id"))
    with tempfile.TemporaryDirectory(prefix="genetik-rank-fallback-") as temporary:
        output = [candidate_for(run, controls, temporary, synthetic) for run in manifest["runs"]]
    write(args.candidate_output, output)


def verifier(args):
    manifest = read(args.manifest)
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    candidates = records(args.candidate_output)
    runs = manifest_bindings(manifest)
    candidates_by_id = unique_by_run_id(candidates, set(runs), "candidate")
    receipts = []
    with tempfile.TemporaryDirectory(prefix="genetik-rank-verify-") as temporary:
        for run_id, run in runs.items():
            candidate = candidates_by_id[run_id]
            require_binding(candidate, run, "candidate")
            training_path = (pathlib.Path(controls[run["control_id"]]["training"]["path"])
                             if controls else pathlib.Path(run["training_data_path"]))
            training_rows, training_sha, artifact_id = read_rows(training_path)
            artifact_id = run.get("training_artifact", artifact_id)
            if candidate["training_sha256"] != training_sha or candidate["training_artifact"] != artifact_id:
                raise ValueError("candidate training identity mismatch")
            errors = [expression_value(candidate["equation"], row["x"]) - row["expected"]
                      for row in training_rows]
            mse = sum(value * value for value in errors) / len(errors)
            if not math.isclose(mse, candidate["training_mse"], rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError("independent training verification disagrees with candidate MSE")
            receipts.append({
                **{key: run[key] for key in RUN_BINDING},
                "candidate_sha256": digest(canonical(candidate)),
                "status": "verified",
            })
    write(args.verified_output, receipts)


def scorer(args):
    manifest = read(args.manifest)
    controls = {row["id"]: row for row in manifest.get("controls", [])}
    assessment_bundle = read(args.assessment_bundle).get("controls", {}) if args.assessment_bundle else None
    if isinstance(assessment_bundle, list):
        assessment_bundle = {row["id"]: row for row in assessment_bundle}
    runs = manifest_bindings(manifest)
    candidates = unique_by_run_id(records(args.candidate_output), set(runs), "candidate")
    receipts = unique_by_run_id(read(args.verified_output), set(runs), "receipt")
    scores = []
    for run in manifest["runs"]:
        candidate, receipt = candidates[run["run_id"]], receipts[run["run_id"]]
        require_binding(candidate, run, "candidate")
        require_binding(receipt, run, "receipt")
        if receipt.get("status") != "verified":
            raise ValueError("scorer requires a verified candidate receipt")
        if receipt["candidate_sha256"] != digest(canonical(candidate)):
            raise ValueError("scorer candidate receipt mismatch")
        assessment = controls.get(run["control_id"], {}).get("assessment")
        declared_id = run.get("assessment_artifact") or (assessment or {}).get("id")
        declared_sha = run.get("assessment_sha256") or (assessment or {}).get("sha256")
        if assessment_bundle is not None:
            bundled = assessment_bundle.get(run["control_id"])
            if not isinstance(bundled, dict):
                raise ValueError("assessment bundle is missing the run control")
            if (bundled.get("id") != declared_id or bundled.get("sha256") != declared_sha):
                raise ValueError("assessment bundle identity mismatch")
            assessment = {**(assessment or {}), **bundled}
        elif assessment is None:
            assessment = {"path": args.assessment_data or run.get("assessment_data_path"),
                          "id": declared_id,
                          "sha256": declared_sha}
        if not isinstance(assessment, dict) or not assessment.get("path"):
            raise ValueError("scorer has no assessment input for this run")
        if assessment.get("id") != declared_id or assessment.get("sha256") != declared_sha:
            raise ValueError("assessment input identity differs from the run declaration")
        rows, assessment_sha, _ = read_rows(assessment["path"])
        artifact_id = assessment["id"]
        if assessment_sha != declared_sha:
            raise ValueError("assessment artifact identity mismatch")
        predictions = [expression_value(candidate["equation"], row["x"]) for row in rows]
        if not all(math.isfinite(value) for value in predictions):
            raise ValueError("invalid held-out candidate prediction")
        squared = [(prediction - row["expected"]) ** 2 for prediction, row in zip(predictions, rows)]
        mse = sum(squared) / len(squared)
        rms = math.sqrt(sum(row["expected"] ** 2 for row in rows) / len(rows))
        train_path = (controls[run["control_id"]]["training"]["path"] if controls
                      else run["training_data_path"])
        train_rows, _, _ = read_rows(train_path)
        normalized_rmse = math.sqrt(mse) / max(rms, float.fromhex("0x1.0p-1022"))
        target_rms = math.sqrt(sum(row["expected"] ** 2 for row in train_rows) / len(train_rows))
        family = sinusoid_family(candidate["equation"])
        threshold = 1e-6 * max(1.0, target_rms)
        binding = {key: run[key] for key in RUN_BINDING}
        score = {
            **binding,
            "binding_sha256": digest(canonical(binding)),
            "assessment_artifact": artifact_id,
            "assessment_sha256": assessment_sha,
            "checked_observations": len(rows),
            "predictions": predictions,
            "equation": candidate["equation"],
            "heldout_mse": mse,
            "heldout_normalized_rmse": normalized_rmse,
            "recovered": math.sqrt(mse) <= threshold,
            "sinusoid_family_recovery": family,
            "training_mse": candidate["training_mse"],
            "candidate_evaluations": candidate["work"]["candidate_evaluations"],
            "training_loss_attempts": candidate["work"]["training_loss_attempts"],
            "lm_objective_evaluations": candidate["work"]["lm_objective_evaluations"],
            "lm_jacobian_evaluations": candidate["work"]["lm_jacobian_evaluations"],
            "lm_arithmetic": candidate["work"]["lm_arithmetic"],
            "selector_evaluations": candidate["work"]["selector_evaluations"],
            "ordinary_singular_stops": candidate["work"]["ordinary_singular_stops"],
            "fallback_attempts": candidate["work"]["fallback_attempts"],
            "fits_improved": candidate["work"]["fits_improved"],
            "stop": candidate.get("search_stop", candidate.get("stop")),
            "process_cpu_seconds": candidate["process_cpu_seconds"],
            "process_wall_seconds": candidate["process_wall_seconds"],
            # Exact synthetic agreement is distinct from the task's D7
            # numerical recovery threshold and uses these independently
            # evaluated values, never runner-supplied predictions.
            "exact": predictions == [row["expected"] for row in rows],
            "fallback_attempts": candidate["work"]["fallback_attempts"],
            "fits_improved": candidate["work"]["fits_improved"],
            "process_cpu_seconds": candidate["process_cpu_seconds"],
            "process_wall_seconds": candidate["process_wall_seconds"],
        }
        scores.append(score)
    write(args.scores_output, scores)


def aggregator(args):
    manifest = read(args.manifest)
    scores = records(args.scores_input)
    runs = manifest_bindings(manifest)
    by_id = unique_by_run_id(scores, set(runs), "score", allow_missing=True)
    for run_id, score in by_id.items():
        require_binding(score, runs[run_id], "score")
        expected_binding = {key: runs[run_id][key] for key in RUN_BINDING}
        if score.get("binding_sha256") != digest(canonical(expected_binding)):
            raise ValueError("aggregator score binding digest mismatch")
    tasks = {}
    for row in scores:
        summary = tasks.setdefault(row["control_id"], {"runs": [], "recovered": 0,
                                                        "fallback_attempts": 0, "fits_improved": 0})
        summary["runs"].append(row)
        summary["recovered"] += int(row["recovered"])
        summary["fallback_attempts"] += row["fallback_attempts"]
        summary["fits_improved"] += row["fits_improved"]
    pairs = {}
    for run in manifest["runs"]:
        pairs.setdefault((run["control_id"], run["seed"]), {})
    for run in manifest["runs"]:
        row = by_id.get(run["run_id"])
        if row is not None:
            pairs.setdefault((run["control_id"], run["seed"]), {})[run["method"]] = row
    paired = {}
    incomplete_pairs = []
    for (control_id, seed), arms in sorted(pairs.items()):
        if set(arms) != {"ordinary_lm", "ordinary_lm_rank_fallback"}:
            expected_arms = {run["method"] for run in manifest["runs"]
                             if run["control_id"] == control_id and run["seed"] == seed}
            incomplete_pairs.append({"control_id": control_id, "seed": seed,
                                     "present_methods": sorted(arms),
                                     "missing_methods": sorted(expected_arms - set(arms)),
                                     "status": "incomplete"})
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
            "run_bindings": [
                {key: ordinary[key] for key in RUN_BINDING},
                {key: fallback[key] for key in RUN_BINDING},
            ],
            "ordinary_recovered": ordinary["recovered"],
            "fallback_recovered": fallback["recovered"],
            "ordinary_mse": ordinary["heldout_mse"],
            "fallback_mse": fallback["heldout_mse"],
            "ordinary_equation": ordinary["equation"],
            "fallback_equation": fallback["equation"],
            "final_winner_changed": ordinary["equation"] != fallback["equation"],
        })
    complete = len(by_id) == len(manifest["runs"])
    report = {
        "preflight_id": manifest.get("preflight_id"),
        "assessment_source": "synthetic" if manifest.get("preflight_id") else "heldout_after_freeze",
        "run_count": len(manifest["runs"]),
        "scored_run_count": len(scores),
        "exact_run_count": sum(row["exact"] for row in scores),
        "per_control": {key: {"run_count": len(value["runs"]),
                               "exact_run_count": sum(row["exact"] for row in value["runs"])}
                         for key, value in tasks.items()},
        "status": "passed" if complete else "incomplete",
        "run_ids": [row["run_id"] for row in manifest["runs"]],
        "run_bindings": [{key: row[key] for key in ("run_id", "control_id", "method", "seed")}
                         for row in manifest["runs"]],
        "tasks": tasks,
        "paired_recovery": paired,
        "incomplete_pairs": incomplete_pairs,
    }
    write(args.report_output, report)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("runner", "verifier", "scorer", "aggregator"))
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--candidate-output", nargs="*")
    parser.add_argument("--training-data")
    parser.add_argument("--assessment-data")
    parser.add_argument("--assessment-bundle")
    parser.add_argument("--verified-output")
    parser.add_argument("--scores-input", nargs="+")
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
