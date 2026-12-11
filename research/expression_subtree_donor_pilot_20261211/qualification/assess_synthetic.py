#!/usr/bin/env python3
"""Independent held-out score and lineage integrity check for the saved CLI run."""
import ast
import csv
import json
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
QUAL = pathlib.Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"


def evaluate(node, x):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if isinstance(node, ast.Name) and node.id == "x0":
        return x
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -evaluate(node.operand, x)
    if isinstance(node, ast.BinOp):
        left, right = evaluate(node.left, x), evaluate(node.right, x)
        if isinstance(node.op, ast.Add): return left + right
        if isinstance(node.op, ast.Sub): return left - right
        if isinstance(node.op, ast.Mult): return left * right
        if isinstance(node.op, ast.Div): return left / right
    raise ValueError(f"unsupported candidate syntax: {ast.dump(node)}")


def main():
    log = (QUAL / "cli-run.log").read_text()
    expression = re.search(r"^nodes=\d+ depth=\d+ expression=(.*)$", log, re.M).group(1)
    training_mse = float(re.search(r"training_mse=([0-9.eE+-]+)", log).group(1))
    cli_mse = float(re.search(r"evaluation_file=.*? mse=([0-9.eE+-]+)", log).group(1))
    tree = ast.parse(expression, mode="eval")
    errors = []
    with (FIXTURES / "qualification.csv").open(newline="") as stream:
        training_targets = [float(row["y"]) for row in csv.DictReader(stream)]
    target_rms = math.sqrt(math.fsum(value * value for value in training_targets) / len(training_targets))
    with (FIXTURES / "qualification-heldout.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            prediction = evaluate(tree, float(row["x0"]))
            errors.append((prediction - float(row["y"])) ** 2)
    independent_mse = math.fsum(errors) / len(errors)
    if not math.isclose(independent_mse, cli_mse, rel_tol=1e-12, abs_tol=1e-24):
        raise SystemExit(f"held-out MSE mismatch: CLI={cli_mse} independent={independent_mse}")
    records = [json.loads(line) for line in (QUAL / "cli-lineage.jsonl").read_text().splitlines()]
    proposed = {r["candidate_id"] for r in records if r["stage"] == "donor_child_proposed"}
    scored = {r["candidate_id"] for r in records if r["stage"] == "scored" and r["fitness_state"] == "valid"}
    committed = {r["candidate_id"] for r in records if r["stage"] == "committed"}
    selected = [r for r in records if r["stage"] == "final_selected"]
    if not proposed or not (proposed & scored & committed) or not selected:
        raise SystemExit("donor lineage did not reach scoring, commitment, and final selection")
    result = {
        "expression": expression,
        "training_mse": training_mse,
        "heldout_rows": len(errors),
        "cli_heldout_mse": cli_mse,
        "independent_heldout_mse": independent_mse,
        "training_target_rms": target_rms,
        "heldout_nrmse": math.sqrt(independent_mse) / max(1.0, target_rms),
        "donor_proposals": len(proposed),
        "donor_ids_scored": len(proposed & scored),
        "donor_ids_committed": len(proposed & committed),
        "final_selected_candidate_id": selected[-1]["candidate_id"],
        "lineage_records": len(records),
        "lineage_dropped": 0,
    }
    (QUAL / "independent-assessment.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
