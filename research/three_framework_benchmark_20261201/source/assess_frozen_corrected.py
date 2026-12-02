#!/usr/bin/env python3
"""Additive, bounded retrospective assessment of the frozen benchmark winners."""
import ast
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import sympy as sp

ROOT = Path(__file__).resolve().parents[1]
# Both sides of every symbolic comparison are built from this one symbol.
X = sp.Symbol("x0", real=True)
TARGETS = {
    "rational": (1 + sp.Rational(7, 10) * X)
    / (2 - sp.Rational(3, 10) * X + sp.Rational(2, 5) * X**2),
    "mixed": (1 + sp.Rational(7, 10) * X)
    / (2 - sp.Rational(3, 10) * X + sp.Rational(2, 5) * X**2)
    + sp.Rational(35, 100) * sp.sin(sp.Rational(14, 10) * X - sp.Rational(2, 10)),
}
BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a**b,
}
SYM_FUNCS = {"sin": sp.sin, "exp": sp.exp, "log": sp.log, "ln": sp.log}
NUMPY_FUNCS = {"sin": np.sin, "exp": np.exp, "log": np.log, "ln": np.log}
PREDICTION_RTOL = 2e-7
PREDICTION_ATOL = 2e-7


def read_csv(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    names = [name for name in rows[0] if name != "y"]
    x = np.asarray([[float(row[name]) for name in names] for row in rows])
    y = np.asarray([float(row["y"]) for row in rows])
    return x, y


def node_count(node):
    if isinstance(node, ast.Expression):
        return node_count(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return 1
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        return 1
    # A signed numeric literal is one terminal under the frozen rule.
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        if isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float):
            return 1
        return 1 + node_count(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in BINOPS:
        return 1 + node_count(node.left) + node_count(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in NUMPY_FUNCS and len(node.args) == 1 and not node.keywords:
            return 1 + node_count(node.args[0])
        if node.func.id == "powi" and len(node.args) == 2 and not node.keywords:
            return 1 + node_count(node.args[0]) + node_count(node.args[1])
    raise ValueError(f"unsupported expression for node count: {ast.dump(node)}")


def symbolic(node, source_divisors, literal_operators):
    if isinstance(node, ast.Expression):
        return symbolic(node.body, source_divisors, literal_operators)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return sp.Rational(str(node.value))
    if isinstance(node, ast.Name) and node.id == "x0":
        return X
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = symbolic(node.operand, source_divisors, literal_operators)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in BINOPS:
        literal_operators.add(type(node.op).__name__)
        left = symbolic(node.left, source_divisors, literal_operators)
        right = symbolic(node.right, source_divisors, literal_operators)
        if isinstance(node.op, ast.Div):
            source_divisors.append((node.right, right))
        return BINOPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in SYM_FUNCS and len(node.args) == 1 and not node.keywords:
            literal_operators.add(node.func.id)
            return SYM_FUNCS[node.func.id](symbolic(node.args[0], source_divisors, literal_operators))
        if node.func.id == "powi" and len(node.args) == 2 and not node.keywords:
            literal_operators.add("powi")
            exponent = sp.Rational(str(ast.literal_eval(node.args[1])))
            if exponent.q != 1:
                raise ValueError("powi exponent is not an integer")
            return symbolic(node.args[0], source_divisors, literal_operators) ** int(exponent)
    raise ValueError(f"unsupported symbolic syntax: {ast.dump(node)}")


def evaluate(node, x):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return np.full(len(x), float(node.value))
    if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
        return x[:, int(node.id[1:])]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = evaluate(node.operand, x)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in BINOPS:
        return BINOPS[type(node.op)](evaluate(node.left, x), evaluate(node.right, x))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in NUMPY_FUNCS and len(node.args) == 1 and not node.keywords:
            return NUMPY_FUNCS[node.func.id](evaluate(node.args[0], x))
        if node.func.id == "powi" and len(node.args) == 2 and not node.keywords:
            return evaluate(node.args[0], x) ** float(ast.literal_eval(node.args[1]))
    raise ValueError(f"unsupported evaluation syntax: {ast.dump(node)}")


def check_domain(source_divisors):
    details = []
    uncertain = False
    invalid = False
    for source_node, divisor in source_divisors:
        try:
            poly = sp.Poly(divisor, X)
            roots = poly.count_roots(sp.Rational(-1), sp.Rational(1))
            status = "root_on_closed_domain" if roots else "polynomial_root_free"
            invalid |= bool(roots)
            details.append({"divisor": ast.unparse(source_node), "status": status})
        except (sp.PolynomialError, ValueError, TypeError):
            uncertain = True
            details.append({"divisor": ast.unparse(source_node), "status": "uncertain_nonpolynomial"})
    status = "invalid" if invalid else ("uncertain" if uncertain else ("valid" if details else "valid_no_divisors"))
    return {"status": status, "source_divisors": details}


def parse_assess(expr, task):
    tree = ast.parse(expr.replace("^", "**"), mode="eval")
    divs, literal_ops = [], set()
    candidate = symbolic(tree, divs, literal_ops)
    domain = check_domain(divs)
    try:
        rational = bool(candidate.is_rational_function(X))
    except (AttributeError, NotImplementedError, ValueError):
        rational = False
    exact_identity = bool(sp.cancel(candidate - TARGETS[task]) == 0)
    exact_target_proved = exact_identity and domain["status"] in ("valid", "valid_no_divisors")
    return tree, candidate, domain, literal_ops, rational, exact_identity, exact_target_proved


def self_tests():
    exact_target = "(1 + 0.7*x0)/(2 - 0.3*x0 + 0.4*powi(x0,2))"
    _, _, domain, _, rational, identity, proved = parse_assess(exact_target, "rational")
    assert rational and identity and proved and domain["status"] == "valid"
    other_rational = "(1+x0)/(2+x0)"
    _, _, _, _, rational, identity, proved = parse_assess(other_rational, "rational")
    assert rational and not identity and not proved
    # Cancellation gives the target algebraically, but the original denominator
    # has a hole at x0=1 and therefore cannot be certified as the same function.
    hole = f"(({exact_target})*(x0-1))/(x0-1)"
    _, _, domain, _, rational, identity, proved = parse_assess(hole, "rational")
    assert rational and identity and not proved and domain["status"] == "invalid"
    return {
        "one_shared_sympy_symbol": True,
        "exact_rational_target": "rational and exact; source domain certified",
        "different_rational_function": "rational; not exact target",
        "cancellable_source_domain_hole": "algebraically equal after cancellation; rejected as exact because x0=1 is excluded",
    }


def native_prediction_check(record, tree, train_x):
    adapter = record.get("adapter", {})
    # Genetik's rational-control adapter uses the public-model field; PySR and
    # PyOperon use public_predictions. Keep both schemas explicit.
    predictions = adapter.get("public_model_predictions")
    prediction_field = "public_model_predictions"
    if predictions is None:
        predictions = adapter.get("public_predictions")
        prediction_field = "public_predictions"
    if predictions is None:
        return {"status": "unavailable", "reason": "no saved native prediction vector"}
    exported = np.asarray(evaluate(tree, train_x), dtype=np.float64)
    native = np.asarray(predictions, dtype=np.float64)
    if exported.shape != native.shape:
        return {"status": "mismatch", "row_count": len(exported), "native_row_count": len(native)}
    delta = np.abs(exported - native)
    allowance = PREDICTION_ATOL + PREDICTION_RTOL * np.abs(native)
    bad = np.flatnonzero(delta > allowance).astype(int).tolist()
    return {
        "status": "mismatch" if bad else "match",
        "rows": int(len(native)),
        "mismatching_zero_based_rows": bad,
        "mismatch_count": len(bad),
        "maximum_absolute_difference": float(delta.max(initial=0.0)),
        "native_prediction_field": prediction_field,
        "tolerance": {"rtol": PREDICTION_RTOL, "atol": PREDICTION_ATOL},
    }


def native_prediction_regression():
    frozen_path = ROOT / "outputs/frozen-winners.jsonl"
    records = [json.loads(line) for line in frozen_path.read_text().splitlines() if line]
    control = next(
        row for row in records
        if row["task"] == "rational" and row["framework"] == "Genetik"
        and row["method"] == "rational_control"
    )
    tree = ast.parse(control["expression"].replace("^", "**"), mode="eval")
    train_x, _ = read_csv(ROOT / "inputs/rational-training.csv")
    check = native_prediction_check(control, tree, train_x)
    assert check["native_prediction_field"] == "public_model_predictions"
    assert check["status"] == "match"
    assert check["rows"] == 96 and check["mismatch_count"] == 0
    assert check["maximum_absolute_difference"] == 0.0
    # Retain the other adapter schema and distinguish missing vectors from
    # supplied vectors that disagree.
    alternate = dict(control)
    alternate["adapter"] = {"public_predictions": control["adapter"]["public_model_predictions"]}
    assert native_prediction_check(alternate, tree, train_x)["status"] == "match"
    missing = dict(control)
    missing["adapter"] = {}
    assert native_prediction_check(missing, tree, train_x)["status"] == "unavailable"
    mismatching = dict(control)
    mismatching["adapter"] = {"public_model_predictions": [0.0] * 96}
    assert native_prediction_check(mismatching, tree, train_x)["status"] == "mismatch"
    return check


def assess(record, historical):
    result = dict(record)
    expr = record.get("expression")
    if not expr:
        result["corrected_assessment"] = {"status": "missing_candidate"}
        return result
    try:
        tree, candidate, domain, literal_ops, rational, identity, exact_proved = parse_assess(expr, record["task"])
        x_train, y_train = read_csv(ROOT / "inputs" / f"{record['task']}-training.csv")
        x_test, y_test = read_csv(ROOT / "inputs" / f"{record['task']}-heldout.csv")
        with np.errstate(all="ignore"):
            pred_train = np.asarray(evaluate(tree, x_train), dtype=np.float64)
            pred_test = np.asarray(evaluate(tree, x_test), dtype=np.float64)
            pred_grid = np.asarray(evaluate(tree, np.linspace(-1, 1, 10001).reshape(-1, 1)), dtype=np.float64)
        finite = bool(np.isfinite(pred_train).all() and np.isfinite(pred_test).all())
        rmse = float(np.sqrt(np.mean((pred_test - y_test) ** 2))) if finite else None
        train_rms = float(np.sqrt(np.mean(y_train**2)))
        normalized = rmse / max(1.0, train_rms) if rmse is not None else None
        family = "exact_target_structure" if exact_proved else ("rational_function_demonstrated" if rational else "not_demonstrated_rational_function")
        result["corrected_assessment"] = {
            "status": "scored",
            "heldout_rmse": rmse,
            "training_target_rms": train_rms,
            "heldout_normalized_rmse_rmse_over_max_1_training_rms": normalized,
            "recovered": bool(normalized is not None and normalized <= 1e-6),
            "threshold": 1e-6,
            "common_expression_nodes_signed_numeric_literal_is_one_terminal": node_count(tree),
            "domain": domain,
            "whole_domain_prediction_validity": "sampled_finite_on_10001_points" if np.isfinite(pred_grid).all() and domain["status"] in ("valid", "valid_no_divisors") else ("invalid" if domain["status"] == "invalid" or not np.isfinite(pred_grid).all() else "uncertain"),
            "exact_equivalence": "proved" if exact_proved else ("algebraic_identity_but_source_domain_differs" if identity else "not_proved"),
            "literal_operator_presence": {
                "operators": sorted(literal_ops),
                "division_present": "Div" in literal_ops,
                "sin_present": "sin" in literal_ops,
            },
            "demonstrated_structure": {
                "complete_expression_is_rational_function_of_x0": rational,
                "classification": family,
            },
            "historical_assessor_classification": historical.get("assessment", {}).get("structural_recovery", {}).get("classification", "unavailable"),
            "native_prediction_comparison": native_prediction_check(record, tree, x_train),
        }
    except Exception as exc:
        result["corrected_assessment"] = {"status": "unscorable", "error": f"{type(exc).__name__}: {exc}"}
    return result


def pair_decisions(rows, assessment_key):
    def norm(row):
        return row.get(assessment_key, {}).get("heldout_normalized_rmse_rmse_over_max_1_training_rms")

    search = [row for row in rows if row.get("method") == "ordinary_search"]
    controls = {row["task"]: row for row in rows if row.get("method") == "rational_control"}
    paired = {}
    control_comparison = {}
    for task in ("rational", "mixed"):
        paired[task] = {}
        frameworks = ("Genetik", "PySR", "PyOperon")
        for i, left in enumerate(frameworks):
            for right in frameworks[i + 1 :]:
                counts = {"better": 0, "tied": 0, "worse": 0, "incomplete": 0}
                for seed in (98231, 98232, 98233):
                    a = next(r for r in search if r["task"] == task and r["framework"] == left and r["seed"] == seed)
                    b = next(r for r in search if r["task"] == task and r["framework"] == right and r["seed"] == seed)
                    x, y = norm(a), norm(b)
                    if x is None or y is None:
                        counts["incomplete"] += 1
                    elif math.isclose(x, y, rel_tol=1e-12, abs_tol=1e-15):
                        counts["tied"] += 1
                    elif x < y:
                        counts["better"] += 1
                    else:
                        counts["worse"] += 1
                paired[task][f"{left}_vs_{right}"] = counts
        ctl = norm(controls[task])
        counts = {"better": 0, "tied": 0, "worse": 0, "incomplete": 0}
        for row in (r for r in search if r["task"] == task):
            value = norm(row)
            if value is None or ctl is None:
                counts["incomplete"] += 1
            elif math.isclose(value, ctl, rel_tol=1e-12, abs_tol=1e-15):
                counts["tied"] += 1
            elif value < ctl:
                counts["better"] += 1
            else:
                counts["worse"] += 1
        control_comparison[task] = counts
    return paired, control_comparison


def main():
    tests = self_tests()
    native_regression = native_prediction_regression()
    frozen_path = ROOT / "outputs/frozen-winners.jsonl"
    old_assessment_path = ROOT / "outputs/assessment-bounded-v2.jsonl"
    frozen = [json.loads(line) for line in frozen_path.read_text().splitlines() if line]
    old = [json.loads(line) for line in old_assessment_path.read_text().splitlines() if line]
    old_by_key = {(row["task"], row["framework"], row["seed"], row["method"]): row for row in old}
    rows = [
        assess(
            row,
            old_by_key[(row["task"], row["framework"], row["seed"], row["method"])],
        )
        for row in frozen
    ]
    score_checks = []
    for historical, corrected in zip(old, rows):
        previous = historical.get("assessment", {}).get("heldout_normalized_rmse_rmse_over_max_1_training_rms")
        revised = corrected.get("corrected_assessment", {}).get("heldout_normalized_rmse_rmse_over_max_1_training_rms")
        if previous is not None or revised is not None:
            if previous is None or revised is None or not math.isclose(previous, revised, rel_tol=0.0, abs_tol=1e-15):
                raise AssertionError(f"frozen score changed for {(corrected['task'], corrected['framework'], corrected['seed'])}")
            score_checks.append({"task": corrected["task"], "framework": corrected["framework"], "seed": corrected["seed"], "absolute_difference": abs(previous - revised)})
    old_pairs, old_control_pairs = pair_decisions(old, "assessment")
    new_pairs, new_control_pairs = pair_decisions(rows, "corrected_assessment")
    if old_pairs != new_pairs or old_control_pairs != new_control_pairs:
        raise AssertionError("a paired decision changed from the saved assessment")
    output = ROOT / "outputs/assessment-corrected-v1.jsonl"
    output.write_text("".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in rows))
    print(json.dumps({
        "rows": len(rows),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "frozen_winners_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "historical_assessment_sha256": hashlib.sha256(old_assessment_path.read_bytes()).hexdigest(),
        "corrected_assessment_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "self_tests": tests,
        "native_prediction_regression": native_regression,
        "score_checks_within_1e-15": len(score_checks),
        "paired_decisions_unchanged": True,
        "paired_comparisons": new_pairs,
        "control_comparisons": new_control_pairs,
        "output": str(output),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
