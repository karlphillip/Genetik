#!/usr/bin/env python3
"""Independent frozen-model evaluator; it has no reference target formula."""
import ast
import csv
import math
from pathlib import Path


def load_rows(path_or_bytes):
    if isinstance(path_or_bytes, bytes):
        rows = list(csv.DictReader(path_or_bytes.decode("ascii").splitlines()))
    else:
        with Path(path_or_bytes).open(newline="", encoding="ascii") as stream:
            rows = list(csv.DictReader(stream))
    return [(float(row["x0"]), float(row["y"])) for row in rows]


def evaluate(tree, x):
    if isinstance(tree, ast.Constant) and isinstance(tree.value, (int, float)):
        return float(tree.value)
    if isinstance(tree, ast.Name) and tree.id == "x": return x
    if isinstance(tree, ast.UnaryOp) and isinstance(tree.op, ast.USub): return -evaluate(tree.operand, x)
    if isinstance(tree, ast.Call) and isinstance(tree.func, ast.Name) and tree.func.id == "sin" and len(tree.args) == 1:
        return math.sin(evaluate(tree.args[0], x))
    if isinstance(tree, ast.Call) and isinstance(tree.func, ast.Name) and tree.func.id == "powi" and len(tree.args) == 2:
        exponent = evaluate(tree.args[1], x)
        if not exponent.is_integer(): raise ValueError("noninteger powi exponent")
        return math.pow(evaluate(tree.args[0], x), int(exponent))
    if isinstance(tree, ast.BinOp):
        left, right = evaluate(tree.left, x), evaluate(tree.right, x)
        if isinstance(tree.op, ast.Add): return left + right
        if isinstance(tree.op, ast.Sub): return left - right
        if isinstance(tree.op, ast.Mult): return left * right
        if isinstance(tree.op, ast.Div): return left / right
    raise ValueError("unsupported frozen expression syntax")


def expression_tree(equation):
    return ast.parse(equation.replace("x0", "x"), mode="eval").body


def interval(node):
    """Conservative interval bounds on x in [-1, 1]; None means not proved."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return (float(node.value), float(node.value))
    if isinstance(node, ast.Name) and node.id == "x": return (-1.0, 1.0)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        child = interval(node.operand)
        return None if child is None else (-child[1], -child[0])
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sin": return (-1.0, 1.0)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "powi" and len(node.args) == 2:
        base, exponent = interval(node.args[0]), interval(node.args[1])
        if base is None or exponent is None or exponent[0] != exponent[1] or int(exponent[0]) != exponent[0]: return None
        n = int(exponent[0]); lo, hi = base
        if n < 0 and lo <= 0 <= hi: return None
        vals = [lo ** n, hi ** n]
        if n > 0 and n % 2 == 0 and lo <= 0 <= hi: vals.append(0.0)
        if not all(math.isfinite(v) for v in vals): return None
        return (min(vals), max(vals))
    if not isinstance(node, ast.BinOp): return None
    a, b = interval(node.left), interval(node.right)
    if a is None or b is None: return None
    if isinstance(node.op, ast.Add): return (a[0] + b[0], a[1] + b[1])
    if isinstance(node.op, ast.Sub): return (a[0] - b[1], a[1] - b[0])
    if isinstance(node.op, ast.Mult):
        if ast.dump(node.left) == ast.dump(node.right):
            lo, hi = a
            return (0.0 if lo <= 0 <= hi else min(lo * lo, hi * hi), max(lo * lo, hi * hi))
        products = (a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1])
        return (min(products), max(products))
    if isinstance(node.op, ast.Div):
        if b[0] <= 0 <= b[1]: return None
        quotients = (a[0]/b[0], a[0]/b[1], a[1]/b[0], a[1]/b[1])
        return (min(quotients), max(quotients))
    return None


def divisor_domain(tree):
    divisors = []
    def collect(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div): divisors.append(node.right)
        for child in ast.iter_child_nodes(node): collect(child)
    collect(tree)
    if not divisors: return {"status": "valid_proven", "divisor_count": 0, "sampled_points": 0}
    xs = [-1.0 + 2.0 * i / 20000.0 for i in range(20001)]
    all_proved = True
    for divisor in divisors:
        bounds = interval(divisor)
        if bounds is not None and (bounds[1] < 0 or bounds[0] > 0): continue
        all_proved = False
        for x in xs:
            try: value = evaluate(divisor, x)
            except (ArithmeticError, ValueError, OverflowError):
                return {"status": "invalid_sampled", "divisor_count": len(divisors), "sampled_points": len(xs)}
            if not math.isfinite(value) or abs(value) <= 1e-13:
                return {"status": "invalid_sampled", "divisor_count": len(divisors), "sampled_points": len(xs)}
    return {"status": "valid_proven" if all_proved else "uncertain",
            "divisor_count": len(divisors), "sampled_points": len(xs)}


def assess(equation, train_path, heldout_bytes, public_predictions=None):
    train, heldout = load_rows(train_path), load_rows(heldout_bytes)
    train_rms = math.sqrt(sum(y*y for _, y in train) / len(train))
    tree = expression_tree(equation)
    errors = [evaluate(tree, x) - y for x, y in heldout]
    rmse = math.sqrt(sum(error*error for error in errors) / len(errors))
    normalized = rmse / max(1.0, train_rms)
    return {"heldout_rows": len(heldout), "training_target_rms": train_rms,
            "heldout_rmse": rmse, "normalized_rmse": normalized,
            "recovered": normalized <= 1e-6, "domain": divisor_domain(tree),
            "training_prediction_check": compare_public_predictions(equation, train_path, public_predictions),
            "metric": "held-out RMSE / max(1, training-target RMS)"}


def compare_public_predictions(equation, train_path, public_predictions):
    train = load_rows(train_path)
    if not isinstance(public_predictions, list) or len(public_predictions) != len(train):
        return {"rows_compared": 0, "mismatches": None, "maximum_absolute_difference": None,
                "status": "missing_or_wrong_length"}
    tree = expression_tree(equation)
    differences = [abs(evaluate(tree, x) - float(prediction))
                   for (x, _), prediction in zip(train, public_predictions)]
    mismatches = sum(difference > 1e-12 for difference in differences)
    return {"rows_compared": len(differences), "mismatches": mismatches,
            "maximum_absolute_difference": max(differences, default=0.0),
            "status": "matched" if mismatches == 0 else "mismatch"}
