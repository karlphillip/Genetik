"""Read-only diagnostic of previously published expression trees. No model evaluation."""
import ast
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "equation_discovery_20261221" / "results"
HASHES = {
    "runs": "6d0c15d049d91581c433e37c0693ab5cac8b135af33e92e23e8c969c4d13fba5",
    "stages": "cfb5fb448f82ed9b9d2375514aff1e54ca409ba2677325d0979e88604ba90de5",
}
BINARY = {ast.Add: 2, ast.Sub: 3, ast.Mult: 4, ast.Div: 5}
UNARY = {"log": 6, "sin": 7, "cos": 8, "exp": 9, "sqrt": 10}
STAGES = ("raw_initial", "generation_zero_prepared", "generation_zero_best",
          "evolution_best", "final_returned")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(name):
    path = SOURCE / (name + ".tsv")
    check(hashlib.sha256(path.read_bytes()).hexdigest() == HASHES[name], name)
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def verified_witnesses():
    path = SOURCE / "witnesses.jsonl"
    digest = "329291de0879447731409199f7d4c716a97d4963dd3289568abf2a0715ea9a28"
    check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "witnesses")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    result = {r["id"]: r for r in rows}
    check(len(result) == len(rows) == 128, "unique witnesses")
    return result


def inspect(text, expected_key=None):
    """Return syntactic unary argument variable sets and joint affine slot count."""
    tokens, signatures = [], []

    def walk(node):
        if isinstance(node, ast.Name) and re.fullmatch(r"x[0-9]+", node.id):
            tokens.append("0:" + node.id)
            return frozenset([node.id]), 0
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            check(isinstance(node.operand, ast.Constant), text)
            node = node.operand
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            tokens.append("1:c")
            return frozenset(), 1
        if isinstance(node, ast.BinOp):
            left, a = walk(node.left)
            right, b = walk(node.right)
            op = BINARY[type(node.op)]
            tokens.append(str(op) + ":")
            # Product: optimize either factor, freezing the other. Freeze divisors.
            return left | right, (a + b if op in (2, 3) else max(a, b) if op == 4 else a)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            check(len(node.args) == 1 and not node.keywords, text)
            variables, _ = walk(node.args[0])
            tokens.append(str(UNARY[node.func.id]) + ":")
            signatures.append((node.func.id, variables))
            return variables, 0
        raise ValueError(text)

    _, count = walk(ast.parse(text, mode="eval").body)
    if expected_key is not None:
        check(";".join(tokens) + ";" == expected_key, ("structure key", text, expected_key))
    return signatures, count


def matches(required, found):
    return tuple(any(op == wanted and inputs <= variables for op, variables in found)
                 for wanted, inputs in required)


def controls():
    req, width = inspect("1.0*sin(2.0*x0*x1) + 3.0*cos(x2)")
    check(width == 2, "outer coefficients")
    check(matches(req, inspect("cos(x2) + sin(x0+x1+x2)")[0]) == (True, True), "superset")
    check(matches(req, inspect("sin(x0)+sin(x1)+cos(1.0)")[0]) == (False, False), "split")
    check(inspect("(1.0*x0+2.0)*(3.0*x1+4.0)/(5.0*x0)")[1] == 2, "product and divisor")
    check(inspect("1.0*x0 - 1.0*x0")[1] == 2, "slots, not rank")
    try:
        inspect("sin(x0)", "0:x0;8:;")
    except ValueError:
        return
    raise ValueError("missed deliberately wrong operator ID")


def main():
    controls()
    runs, stages = read("runs"), read("stages")
    selected, required = {}, {}
    witnesses = verified_witnesses()
    for row in runs:
        if row["arm"] not in ("A", "B", "C"):
            continue
        name = row["workload"]
        req, _ = inspect(row["target_equation"], row["target_structure_key"])
        check(req == required.setdefault(name, req), name)
        check(len(set(op for op, _ in req)) == len(req), "repeated target function")
        key = "-".join(row[k] for k in ("workload", "arm", "dataset_seed", "cpu_budget_s"))
        check(key not in selected, key)
        selected[key] = row
        wid = "/".join(row[k] for k in ("workload", "arm", "cpu_budget_s", "dataset_seed"))
        witness = witnesses[wid]
        check(witness["status"] == "disproved", wid)
        lo, hi = map(int, witness["candidate_bounds"])
        a, b = map(int, witness["target_bounds"])
        check(lo <= hi and a <= b and (hi < a or b < lo), wid)
    check((len(runs), len(stages), len(selected)) == (128, 15541, 96), "input counts")
    coverage = defaultdict(list)
    widths = {}
    total = 0
    for row in stages:
        key, stage = row["run_id"], row["stage"]
        if stage not in STAGES or key not in selected:
            continue
        info = selected[key]
        found, width = inspect(row["expression"], row["expression_structure_key"])
        total += 1
        if stage == "final_returned":
            check(info["expression"] == row["expression"] and key not in widths, key)
            widths[key] = width
        if math.isfinite(float(row["training_mse"])):
            coverage[key, stage].append(matches(required[info["workload"]], found))
    check(widths.keys() == selected.keys(), "missing final")
    print("A/B/C runs", len(selected), "stage expressions checked", total)
    print("disjoint archived witness intervals", len(selected))
    print("family stage runs component_hits pooled_hits same_tree_hits")
    count = hits = loose_total = slots = 0
    for name, req in required.items():
        if not req:
            continue
        keys = [k for k, r in selected.items() if r["workload"] == name]
        check(len(keys) == 12, name)
        print(name, " ".join(op + "(" + ",".join(sorted(v)) + ")" for op, v in req))
        for stage in STAGES:
            pools = [coverage[k, stage] for k in keys]
            check(all(pools), (name, stage))
            per_run = [tuple(map(any, zip(*pool))) for pool in pools]
            counts = ",".join(str(sum(values)) for values in zip(*per_run))
            print(name, stage, len(keys), counts, sum(map(all, per_run)),
                  sum(any(map(all, pool)) for pool in pools))
        loose = sum(max(float(selected[k][col]) for col in ("training_mse", "interpolation_mse"))
                    <= 1e-4 for k in keys)
        joint = sum(widths[k] >= 2 for k in keys)
        count += len(keys)
        hits += sum(all(coverage[k, "final_returned"][0]) for k in keys)
        loose_total += loose
        slots += joint
        print(name, "final_affine_slots_ge_2", joint,
              "joint_mse_le_1e-4", loose)


    check(total == 15441 and count == 60, "coverage")
    print("unary targets", count, "final_same_tree", hits,
          "final_affine_slots_ge_2", slots, "joint_mse_le_1e-4", loose_total)


if __name__ == "__main__":
    main()
