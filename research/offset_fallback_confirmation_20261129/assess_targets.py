#!/usr/bin/env python3
"""Independent held-out assessor for the frozen two-task sinusoid study."""
import ast
import csv
import hashlib
import json
import math
import pathlib
import sys

TARGETS = {
    "task_A": lambda x: 1.7 * math.sin(1.25 * x - 0.4),
    "task_B": lambda x: 0.8 + 1.7 * math.sin(1.25 * x - 0.4),
}


def read_rows(path):
    with pathlib.Path(path).open(newline="") as stream:
        return [{"x": float(r["x"]), "y": float(r["y"])} for r in csv.DictReader(stream)]


def is_constant(node):
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return is_constant(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        return is_constant(node.left) and is_constant(node.right)
    return False


def is_affine(node):
    if isinstance(node, ast.Name):
        return node.id == "x0"
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return is_affine(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        return is_affine(node.left) and is_affine(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return ((is_constant(node.left) and is_affine(node.right)) or
                (is_constant(node.right) and is_affine(node.left)))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return is_affine(node.left) and is_constant(node.right)
    return False


def family_classification(equation):
    try:
        tree = ast.parse(equation, mode="eval")
    except (SyntaxError, TypeError):
        return "uncertain"
    trig = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id in ("sin", "cos")]
    if not trig:
        return "not_recognized"
    if any(len(n.args) != 1 or not is_affine(n.args[0]) for n in trig):
        return "uncertain"

    class ReplaceTrig(ast.NodeTransformer):
        def visit_Call(self, node):
            if isinstance(node.func, ast.Name) and node.func.id in ("sin", "cos"):
                return ast.copy_location(ast.Name(id="_trig_atom", ctx=ast.Load()), node)
            return self.generic_visit(node)

    reduced = ReplaceTrig().visit(tree)
    if any(isinstance(n, ast.Name) and n.id == "x0" for n in ast.walk(reduced)):
        return "uncertain"
    return "recognized"


def evaluate(text, x):
    root = ast.parse(text, mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression): return visit(node.body)
        if isinstance(node, ast.Name) and node.id == "x0": return x
        if isinstance(node, ast.Constant) and type(node.value) in (int, float): return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return a + b
            if isinstance(node.op, ast.Sub): return a - b
            if isinstance(node.op, ast.Mult): return a * b
            return a / b
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1:
            value = visit(node.args[0])
            if node.func.id == "sin": return math.sin(value)
            if node.func.id == "cos": return math.cos(value)
            if node.func.id in ("log", "ln"): return math.log(value)
            if node.func.id == "exp": return math.exp(value)
        raise ValueError("equation is outside the frozen grammar")

    return visit(root)


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: assess_targets.py CANDIDATES.json TRAINING_DIR ASSESSMENT_DIR")
    candidates = json.loads(pathlib.Path(sys.argv[1]).read_text())
    training_dir, assessment_dir = map(pathlib.Path, sys.argv[2:])
    results = []
    for candidate in candidates:
        task = candidate["control_id"]
        equation = candidate.get("equation")
        row = {k: candidate.get(k) for k in ("run_id", "control_id", "method", "seed")}
        row["equation"] = equation
        row["process_status"] = candidate.get("process_status", "completed")
        for key in ("candidate_evaluations", "ordinary_singular_stops", "fallback_attempts", "fits_improved",
                    "process_cpu_seconds", "process_wall_seconds"):
            row[key] = candidate.get(key, candidate.get("work", {}).get(key))
        if not isinstance(equation, str):
            row.update({"heldout_normalized_rmse": None, "threshold_pass": False,
                        "structural_classification": "uncertain"})
            results.append(row)
            continue
        train = read_rows(training_dir / f"{task}-training.csv")
        assess = read_rows(assessment_dir / f"{task}-assessment.csv")
        predictions = [evaluate(equation, r["x"]) for r in assess]
        rmse = math.sqrt(sum((p-r["y"])**2 for p, r in zip(predictions, assess)) / len(assess))
        target_rms = math.sqrt(sum(r["y"]**2 for r in train) / len(train))
        norm = rmse / max(1.0, target_rms)
        row.update({"heldout_normalized_rmse": norm, "threshold_pass": norm <= 1e-6,
                    "structural_classification": family_classification(equation)})
        results.append(row)
    print(json.dumps({"assessor": "independent-clean-heldout-v1", "rows": results}, sort_keys=True))


if __name__ == "__main__":
    main()
