#!/usr/bin/env python3
"""Independently evaluate the saved equation and recompute assessment error."""
import argparse
import ast
import csv
import hashlib
import json
import math
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def evaluate(node, values):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, values)
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -evaluate(node.operand, values)
    if isinstance(node, ast.BinOp):
        left, right = evaluate(node.left, values), evaluate(node.right, values)
        if isinstance(node.op, ast.Add): return left + right
        if isinstance(node.op, ast.Sub): return left - right
        if isinstance(node.op, ast.Mult): return left * right
        if isinstance(node.op, ast.Div): return left / right
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin":
        return math.sin(evaluate(node.args[0], values))
    raise ValueError(f"unsupported expression node: {ast.dump(node)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("assessment", type=Path)
    parser.add_argument("training", type=Path)
    parser.add_argument("score", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidate_rows = json.loads(args.candidate.read_bytes())
    score_rows = json.loads(args.score.read_bytes())
    if len(candidate_rows) != 1 or len(score_rows) != 1:
        raise ValueError("expected one saved candidate and one campaign score")
    equation = candidate_rows[0]["equation"]
    expression = ast.parse(equation, mode="eval")
    with args.assessment.open(newline="") as stream:
        assessed = list(csv.DictReader(stream))
    with args.training.open(newline="") as stream:
        trained = list(csv.DictReader(stream))
    predictions = [evaluate(expression, {f"x{i}": float(row[f"x{i}"]) for i in range(5)}) for row in assessed]
    labels = [float(row["y"]) for row in assessed]
    mse = sum((p-y)**2 for p, y in zip(predictions, labels)) / len(labels)
    scale = max(1.0, math.sqrt(sum(float(row["y"])**2 for row in trained) / len(trained)))
    normalized_rmse = math.sqrt(mse) / scale
    saved = score_rows[0]
    if len(assessed) != 256 or not math.isclose(mse, saved["heldout_mse"], rel_tol=1e-13, abs_tol=1e-13):
        raise ValueError("independent MSE does not match the saved campaign score")
    if not math.isclose(normalized_rmse, saved["heldout_normalized_rmse"], rel_tol=1e-13, abs_tol=1e-13):
        raise ValueError("independent normalized RMSE does not match the saved campaign score")
    result = {"status": "independent_recomputation_passed", "rows": len(assessed),
        "equation": equation, "mse": mse, "normalized_rmse": normalized_rmse,
        "campaign_mse": saved["heldout_mse"], "campaign_normalized_rmse": saved["heldout_normalized_rmse"],
        "assessment_sha256": sha(args.assessment), "training_sha256": sha(args.training),
        "candidate_file_sha256": sha(args.candidate), "score_file_sha256": sha(args.score)}
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
