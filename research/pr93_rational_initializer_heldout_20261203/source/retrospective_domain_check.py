#!/usr/bin/env python3
"""Offline interval refinement of original-tree divisor checks only."""
import ast
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def interval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        value = float(node.value)
        return (value, value)
    if isinstance(node, ast.Name) and node.id == "x": return (-1.0, 1.0)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        child = interval(node.operand)
        return None if child is None else (-child[1], -child[0])
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        child = interval(node.args[0])
        if child is not None and child[0] == child[1]:
            value = math.sin(child[0])
            return (value, value)
        return (-1.0, 1.0)
    if not isinstance(node, ast.BinOp): return None
    left, right = interval(node.left), interval(node.right)
    if left is None or right is None: return None
    if isinstance(node.op, ast.Add): return (left[0] + right[0], left[1] + right[1])
    if isinstance(node.op, ast.Sub): return (left[0] - right[1], left[1] - right[0])
    if isinstance(node.op, ast.Mult):
        if ast.dump(node.left) == ast.dump(node.right):
            lo, hi = left
            return (0.0 if lo <= 0 <= hi else min(lo*lo, hi*hi), max(lo*lo, hi*hi))
        products = (left[0]*right[0], left[0]*right[1], left[1]*right[0], left[1]*right[1])
        return (min(products), max(products))
    if isinstance(node.op, ast.Div):
        if right[0] <= 0 <= right[1]: return None
        values = (left[0]/right[0], left[0]/right[1], left[1]/right[0], left[1]/right[1])
        return (min(values), max(values))
    return None


def classify(equation):
    tree = ast.parse(equation.replace("x0", "x"), mode="eval").body
    divisors = []
    def collect(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div): divisors.append(node.right)
        for child in ast.iter_child_nodes(node): collect(child)
    collect(tree)
    checks = []
    for divisor in divisors:
        bounds = interval(divisor)
        if bounds is not None and (bounds[1] < 0 or bounds[0] > 0):
            proof = "conservative interval excludes zero"
        elif (isinstance(divisor, ast.Call) and isinstance(divisor.func, ast.Name)
              and divisor.func.id == "sin" and len(divisor.args) == 1
              and isinstance(divisor.args[0], ast.Constant)
              and isinstance(divisor.args[0].value, (int, float))
              and float(divisor.args[0].value) != 0.0):
            # A finite binary64 literal is an exact rational number. A
            # nonzero rational cannot be an integer multiple of irrational pi.
            proof = "sin of a nonzero exact binary64 literal is nonzero"
        else:
            proof = "uncertain"
        checks.append({"source_divisor": ast.unparse(divisor), "interval": bounds, "proof": proof})
    status = "valid_proven" if all(check["proof"] != "uncertain" for check in checks) else "uncertain"
    return {"status": status, "divisor_count": len(divisors), "checks": checks,
            "rule": "preserve each original source-level divisor; certify by a zero-excluding interval or exact nonzero-literal sine rule"}


def main():
    runs = ROOT / "frozen/runs"
    rows = []
    for task in ("A", "B"):
        scored = json.loads((runs / f"score-task-{task}/stdout.bin").read_bytes())
        for row in scored["rows"]:
            if not row.get("equation"):
                revised = {"status": "not_assessed", "intervals": []}
            else:
                revised = classify(row["equation"])
            rows.append({"run_id": row["run_id"], "task": task,
                         "historical_frozen_domain_status": row.get("domain", {}).get("status"),
                         "retrospective_domain": revised,
                         "heldout_normalized_rmse_unchanged": row.get("normalized_rmse")})
    output = {"kind": "additive_offline_original_divisor_assessment",
              "source_commit": "819977365d3144e45dfba835247efb87f8e88d73",
              "inputs": "frozen scorer rows and frozen model outputs only",
              "no_search_or_fit": True, "rows": rows}
    path = ROOT / "results/retrospective-domain-assessment-v2.json"
    path.write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"output": str(path), "rows": len(rows),
                      "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, sort_keys=True))


if __name__ == "__main__": main()
