#!/usr/bin/env python3
"""Score already-frozen training-selected models with pinned native tools."""
import argparse
import ast
import csv
import importlib.util
import json
import math
import resource
import subprocess
import time
from pathlib import Path


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def controls(seed, family, target):
    def number(node):
        require(isinstance(node, ast.Constant) and type(node.value) in (int, float),
                f"nonliteral target coefficient {seed}")
        value = float(node.value)
        require(math.isfinite(value), f"nonfinite target coefficient {seed}")
        return value

    def add(a, b):
        require(isinstance(a, ast.BinOp) and isinstance(a.op, ast.Add),
                f"unexpected target sum {seed}")
        return a.left, a.right, b

    def weighted_call(node, name):
        require(isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult),
                f"unexpected weighted target term {seed}")
        coeff, call = node.left, node.right
        require(isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and
                call.func.id == name and len(call.args) == 1, f"unexpected {name} target {seed}")
        return number(coeff), call.args[0]

    def shifted_variable(node, name, shift):
        require(isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add),
                f"unexpected shifted target input {seed}")
        require(isinstance(node.left, ast.Name) and node.left.id == name and
                math.isclose(number(node.right), shift, rel_tol=0.0, abs_tol=0.0),
                f"unexpected shift in target {seed}")

    if family == "log_radical":
        root = ast.parse(target, mode="eval").body
        require(isinstance(root, ast.BinOp) and isinstance(root.op, ast.Add),
                f"unexpected log target sum {seed}")
        first, second, _ = add(root.left, None)
        a, arg0 = weighted_call(first, "log")
        b, arg1 = weighted_call(second, "sqrt")
        shifted_variable(arg0, "x0", 1.1); shifted_variable(arg1, "x1", 1.2)
        c = number(root.right)
        return [("wrong_affine", f"({a:.17g})*(x0+1.1)+({b:.17g})*(x1+1.2)+({c:.17g})"),
                ("wrong_unshifted_affine", f"({a:.17g})*x0+({b:.17g})*x1+({c:.17g})")]
    root = ast.parse(target, mode="eval").body
    require(isinstance(root, ast.BinOp) and isinstance(root.op, ast.Add),
            f"unexpected exp target sum {seed}")
    first, second = root.left, root.right
    a, arg = weighted_call(first, "exp")
    require(isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Mult) and
            isinstance(arg.right, ast.Name) and arg.right.id == "x1", f"unexpected exp argument {seed}")
    inner = arg.left
    require(isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.Mult) and
            isinstance(inner.right, ast.Name) and inner.right.id == "x0", f"unexpected exp argument {seed}")
    b = number(inner.left)
    c, sinarg = weighted_call(second, "sin")
    require(isinstance(sinarg, ast.BinOp) and isinstance(sinarg.op, ast.Mult) and
            isinstance(sinarg.right, ast.Name) and sinarg.right.id == "x2", f"unexpected sin argument {seed}")
    d = number(sinarg.left)
    return [("wrong_linearized_exp", f"({a:.17g})*(1+({b:.17g})*x0*x1)+({c:.17g})*sin(({d:.17g})*x2)")]


def witness_module(path):
    spec = importlib.util.spec_from_file_location("pinned_interval_witness", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def selected_training_mse(row, arm):
    key = "d_training_mse" if arm == "D" else arm.lower() + "_selected_training_mse"
    return float(row[key])


def score(selected, guard, domain_batch, witness_path, out):
    out.mkdir(parents=True, exist_ok=False)
    models = []
    for row in selected:
        seed, family, target = int(row["seed"]), row["family"], row["target"]
        for arm in ("D", "P", "R"):
            expr = row[arm.lower() + "_expression"]
            if expr:
                models.append({"candidate_id": f"{seed}/{arm}", "seed": seed, "family": family,
                               "kind": "selected", "arm": arm, "target": target,
                               "expression": expr, "train_from_selection": selected_training_mse(row, arm)})
        for name, expr in controls(seed, family, target):
            models.append({"candidate_id": f"{seed}/{name}", "seed": seed, "family": family,
                           "kind": "negative_control", "arm": name, "target": target,
                           "expression": expr, "train_from_selection": None})
    manifest_path = out / "candidate-manifest.tsv"
    fields = ("candidate_id", "seed", "family", "kind", "arm", "target", "expression",
              "train_from_selection")
    with manifest_path.open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(models)

    input_path = out / "native-score-input.tsv"
    with input_path.open("x") as f:
        for x in models:
            f.write(f'{x["seed"]}\t{x["expression"]}\n')
    start_cpu = time.process_time()
    start_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    start_wall = time.monotonic()
    with input_path.open("rb") as inp, (out/"native-scores.tsv").open("x") as stdout, (out/"native-scores.stderr").open("x") as stderr:
        proc = subprocess.run([str(guard), "--score"], stdin=inp, stdout=stdout,
                              stderr=stderr, check=False)
    require(proc.returncode == 0, f"native score failed: {proc.returncode}")
    after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    native_cpu = (after_child.ru_utime + after_child.ru_stime - start_child.ru_utime - start_child.ru_stime)
    native_elapsed = time.monotonic() - start_wall
    native_supervisor_cpu = time.process_time() - start_cpu
    scores = []
    lines = (out/"native-scores.tsv").read_text().splitlines()
    require(len(lines) == len(models), f"native row count {len(lines)} != {len(models)}")
    for model, line in zip(models, lines, strict=True):
        f = line.split("\t")
        require(len(f) == 6 and int(f[0]) == model["seed"], "native binding")
        vals = [float(x) for x in f[1:5]]
        for v in vals:
            require((math.isfinite(v) and v >= 0) or (math.isinf(v) and v > 0), "bad native score")
        row = dict(model)
        row.update({"mse_train": vals[0], "mse_interpolation": vals[1], "mse_wide": vals[2],
                    "mse_outside": vals[3], "outside_rows": int(f[5])})
        if model["kind"] == "selected" and model["train_from_selection"] is not None:
            delta = vals[0] - model["train_from_selection"]
            row["training_score_delta"] = delta
            require(math.isclose(vals[0], model["train_from_selection"], rel_tol=2e-14, abs_tol=1e-300),
                    f"native training score differs from selected fit {model['candidate_id']}: {delta}")
        else:
            row["training_score_delta"] = None
        scores.append(row)

    domain_in = out / "domain-input.tsv"
    with domain_in.open("x") as f:
        for x in models:
            f.write(f'{x["seed"]}\t{x["target"]}\t{x["expression"]}\n')
    start_cpu = time.process_time(); start_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    start_wall = time.monotonic()
    with domain_in.open("rb") as inp, (out/"domain-check.tsv").open("x") as stdout, (out/"domain-check.stderr").open("x") as stderr:
        proc = subprocess.run([str(domain_batch)], stdin=inp, stdout=stdout, stderr=stderr, check=False)
    require(proc.returncode == 0, f"domain batch failed: {proc.returncode}")
    after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    domain_cpu = after_child.ru_utime + after_child.ru_stime - start_child.ru_utime - start_child.ru_stime
    domain_elapsed = time.monotonic() - start_wall
    domain_supervisor_cpu = time.process_time() - start_cpu
    domain = (out/"domain-check.tsv").read_text().splitlines()
    require(len(domain) == len(models) + 1 and domain[0] == "seed\tvalid\tchecked", "domain rows")
    for index, (model, line) in enumerate(zip(models, domain[1:], strict=True)):
        f = line.split("\t")
        require(len(f) == 3 and int(f[0]) == model["seed"], "domain identity")
        model["boundary_valid"] = f[1] == "1"
        model["boundary_checked"] = int(f[2])
        scores[index]["boundary_valid"] = model["boundary_valid"]
        scores[index]["boundary_checked"] = model["boundary_checked"]

    module = witness_module(witness_path)
    witness_rows = []
    start_witness_cpu = time.process_time(); start_witness_wall = time.monotonic()
    for index, x in enumerate(models):
        box = [[0.02, 2.5], [0.02, 2.5]] if x["family"] == "log_radical" else [[-1.44, 1.44]] * 3
        result = module.check({"id": x["candidate_id"], "target": x["target"],
                               "expression": x["expression"], "box": box})
        witness_rows.append({"candidate_id": x["candidate_id"], "status": result["status"],
                             "reason": result.get("reason", ""),
                             "points_evaluated": result.get("points_evaluated", 0),
                             "point_hex": result.get("point_hex", [])})
        x["witness"] = result["status"]
        scores[index]["witness"] = result["status"]
    witness_cpu = time.process_time() - start_witness_cpu
    witness_elapsed = time.monotonic() - start_witness_wall

    def json_value(v):
        if isinstance(v, float) and not math.isfinite(v):
            return "infinity" if v > 0 else "-infinity" if v < 0 else "nan"
        return v
    with (out/"scored-candidates.jsonl").open("x") as f:
        for x in scores:
            f.write(json.dumps({k: json_value(v) for k, v in x.items()},
                               sort_keys=True, allow_nan=False) + "\n")
    with (out/"witnesses.jsonl").open("x") as f:
        for x in witness_rows:
            f.write(json.dumps(x, sort_keys=True, allow_nan=False) + "\n")
    totals = {"native_score_child_cpu_s": native_cpu, "native_score_supervisor_cpu_s": native_supervisor_cpu,
              "native_score_elapsed_s": native_elapsed, "domain_child_cpu_s": domain_cpu,
              "domain_supervisor_cpu_s": domain_supervisor_cpu, "domain_elapsed_s": domain_elapsed,
              "witness_cpu_s": witness_cpu, "witness_elapsed_s": witness_elapsed,
              "model_count": len(models), "selected_count": sum(x["kind"] == "selected" for x in models),
              "control_count": sum(x["kind"] == "negative_control" for x in models)}
    (out/"scoring-totals.json").write_text(json.dumps(totals, indent=2, sort_keys=True,
                                                         allow_nan=False) + "\n")
    return models, totals


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selected", type=Path, required=True)
    p.add_argument("--guard", type=Path, required=True)
    p.add_argument("--domain-batch", type=Path, required=True)
    p.add_argument("--witness", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    score(read(a.selected), a.guard.resolve(), a.domain_batch.resolve(), a.witness.resolve(), a.out.resolve())
