#!/usr/bin/env python3
"""Exercise the corrected adapter and all assessment stages on synthetic data."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REVISION = HERE.parent
STUDY = REVISION.parent
STAGE = HERE / "bounded_stage.py"
ADAPTER = Path(os.environ["GENETIK_SEARCH_ADAPTER"]).resolve()
OUTPUT = Path(os.environ.get("GENETIK_SYNTHETIC_QUALIFICATION_OUTPUT",
                            REVISION / "outputs/synthetic-qualification" )).resolve()
BINDING = ("run_id", "control_id", "method", "seed")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_bytes(canonical(value) + b"\n")


def rows(xs):
    return [{"inputs": [x, 0.0, 0.0, 0.0, 0.0], "expected": x} for x in xs]


def independent_eval(text, inputs):
    root = ast.parse(text, mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
            return inputs[int(node.id[1:])]
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return float(node.value)
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            if isinstance(node.op, ast.Div): return left / right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin" and len(node.args) == 1:
            return math.sin(visit(node.args[0]))
        raise ValueError(f"unsupported expression node: {type(node).__name__}")

    value = visit(root)
    if not math.isfinite(value):
        raise ValueError("nonfinite model prediction")
    return value


def invoke(stage, manifest, output, workdir, **extra):
    Path(workdir).mkdir(parents=True,exist_ok=True)
    command = [sys.executable, str(STAGE), stage, "--manifest", str(manifest),
               "--workdir", str(workdir), "--output", str(output)]
    for key, value in extra.items():
        command.extend(("--" + key.replace("_", "-"), str(value)))
    subprocess.run(command, check=True, env={**os.environ, "GENETIK_SEARCH_ADAPTER": str(ADAPTER),
                   "PYTHONDONTWRITEBYTECODE": "1"}, timeout=180)


def main():
    if OUTPUT.exists():
        raise SystemExit(f"refusing to overwrite synthetic evidence: {OUTPUT}")
    OUTPUT.mkdir(parents=True)
    inputs = OUTPUT / "inputs"
    inputs.mkdir()
    control_specs = {
        "synthetic-a": ([-2.0, -1.0, 0.0, 1.0, 2.0], [-1.5, 0.5, 1.5]),
        "synthetic-b": ([-3.0, -1.0, 1.0, 3.0], [-2.5, 0.5, 4.0]),
    }
    controls_runner, controls_scorer, runs = [], [], []
    for control_id, (train_x, assess_x) in control_specs.items():
        train_path = inputs / f"{control_id}-training.json"
        assess_path = inputs / f"{control_id}-assessment.json"
        write(train_path, {"control_id": control_id, "role": "training", "rows": rows(train_x)})
        write(assess_path, {"control_id": control_id, "role": "assessment", "rows": rows(assess_x)})
        train = {"id": control_id + "-training", "path": str(train_path.resolve()), "sha256": sha(train_path)}
        assess = {"id": control_id + "-assessment", "path": str(assess_path.resolve()), "sha256": sha(assess_path)}
        controls_runner.append({"id": control_id, "training": train})
        controls_scorer.append({"id": control_id, "training": train, "assessment": assess})
        for seed in (810001, 810002):
            runs.append({"run_id": f"{control_id}-{seed}", "control_id": control_id,
                         "method": "ordinary_lm_synthetic", "seed": seed,
                         "training_artifact": train["id"], "training_sha256": train["sha256"]})

    runner_manifest = OUTPUT / "runner-manifest.json"
    write(runner_manifest, {"preflight_id": "revision-02-synthetic", "controls": controls_runner, "runs": runs})
    runner_output = OUTPUT / "candidate-outputs.json"
    invoke("runner", runner_manifest, runner_output, OUTPUT / "runner-work")

    verified = OUTPUT / "verified-receipts.json"
    invoke("verifier", runner_manifest, verified, OUTPUT / "verifier-work",
           candidate_output=runner_output)

    scorer_manifest = OUTPUT / "scorer-manifest.json"
    scorer_runs = []
    for run in runs:
        control = next(c for c in controls_scorer if c["id"] == run["control_id"])
        scorer_runs.append({**run, "assessment_artifact": control["assessment"]["id"],
                            "assessment_sha256": control["assessment"]["sha256"]})
    write(scorer_manifest, {"preflight_id": "revision-02-synthetic", "controls": controls_scorer,
                           "runs": scorer_runs})
    assessment_bundle = OUTPUT / "assessment-bundle.json"
    write(assessment_bundle, {"datasets": {c["id"]: c["assessment"] for c in controls_scorer}})
    scores = OUTPUT / "scores.json"
    invoke("scorer", scorer_manifest, scores, OUTPUT / "scorer-work",
           candidate_output=runner_output, verified_receipts=verified,
           assessment_bundle=assessment_bundle)

    aggregate_manifest = OUTPUT / "aggregate-manifest.json"
    write(aggregate_manifest, {"preflight_id": "revision-02-synthetic", "runs": scorer_runs})
    aggregate = OUTPUT / "aggregate.json"
    invoke("aggregator", aggregate_manifest, aggregate, OUTPUT / "aggregator-work",
           scores_input=scores)

    candidate_rows = json.loads(runner_output.read_text())
    receipt_rows = json.loads(verified.read_text())
    score_rows = json.loads(scores.read_text())
    assert len(candidate_rows) == len(receipt_rows) == len(score_rows) == len(runs)
    controls = {c["id"]: c for c in controls_scorer}
    independent = []
    for run, candidate, receipt, score in zip(scorer_runs, candidate_rows, receipt_rows, score_rows):
        assert all(candidate[k] == run[k] for k in BINDING)
        assert candidate["equation"] != "0"
        assert receipt["candidate_sha256"] == hashlib.sha256(canonical(candidate)).hexdigest()
        control = controls[run["control_id"]]
        train_rows = json.loads(Path(control["training"]["path"]).read_text())["rows"]
        assess_rows = json.loads(Path(control["assessment"]["path"]).read_text())["rows"]
        train_pred = [independent_eval(candidate["equation"], row["inputs"]) for row in train_rows]
        assess_pred = [independent_eval(candidate["equation"], row["inputs"]) for row in assess_rows]
        train_mse = sum((p - r["expected"]) ** 2 for p, r in zip(train_pred, train_rows)) / len(train_rows)
        assess_mse = sum((p - r["expected"]) ** 2 for p, r in zip(assess_pred, assess_rows)) / len(assess_rows)
        zero_mse = sum(r["expected"] ** 2 for r in assess_rows) / len(assess_rows)
        assert math.isclose(train_mse, candidate["training_mse"], rel_tol=1e-10, abs_tol=1e-12)
        assert math.isclose(assess_mse, score["heldout_mse"], rel_tol=1e-10, abs_tol=1e-12)
        assert score["equation"] == candidate["equation"]
        assert len(score["predictions"]) == len(assess_pred)
        assert all(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)
                   for a, b in zip(score["predictions"], assess_pred))
        assert zero_mse > 0.0, "zero model unexpectedly passes the nonconstant fixture"
        independent.append({"run_id": run["run_id"], "equation": candidate["equation"],
            "training_mse": train_mse, "assessment_mse": assess_mse,
            "zero_model_assessment_mse": zero_mse, "zero_model_fails": True,
            "adapter_candidate_evaluations": candidate["candidate_evaluations"]})
    report = {"status": "passed", "fixture": "y=x0, five anonymous inputs; held-out x0 values disjoint",
              "run_count": len(runs), "independent_recomputations": independent,
              "pipeline_artifacts": {p.name: sha(p) for p in
                  (runner_output, verified, scores, aggregate)}}
    write(OUTPUT / "independent-recomputation.json", report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
