#!/usr/bin/env python3
"""Read-only interval check of frozen winners at one declared point per task."""
from __future__ import annotations

import ast
import argparse
import json
import pathlib
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
PRECISION = 512
BITS = 128
SCALE = 1 << BITS


def outward(lo, hi):
    return Fraction((lo * SCALE).__floor__(), SCALE), Fraction(-((-hi * SCALE).__floor__()), SCALE)


def interval_add(a, b):
    return outward(a[0] + b[0], a[1] + b[1])


def interval_sub(a, b):
    return outward(a[0] - b[1], a[1] - b[0])


def interval_mul(a, b):
    v = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return outward(min(v), max(v))


def interval_div(a, b):
    if b[0] <= 0 <= b[1]:
        raise ZeroDivisionError("divisor enclosure contains zero at assessment point")
    # Keep every endpoint quotient exact until selecting the extrema. Rounding
    # a reciprocal first can widen unnecessarily and can alter later products.
    quotients = (a[0] / b[0], a[0] / b[1], a[1] / b[0], a[1] / b[1])
    return outward(min(quotients), max(quotients))


def sin_point_enclosure(x: Fraction) -> tuple[Fraction, Fraction]:
    """Maclaurin enclosure using Lagrange remainder and |sin derivatives|<=1."""
    point = (x, x)
    term = point
    acc = (Fraction(0), Fraction(0))
    for k in range(PRECISION // 2):
        acc = interval_add(acc, term)
        denominator = ((2 * k + 2) * (2 * k + 3),) * 2
        term = interval_div(interval_mul(interval_mul(term, point), point), denominator)
        term = (-term[1], -term[0])
    magnitude = (abs(x), abs(x))
    remainder = abs(x) ** (PRECISION + 1) / _factorial(PRECISION + 1)
    return outward(acc[0] - remainder, acc[1] + remainder)


_FACTORIALS = [1]
for _i in range(1, PRECISION + 2):
    _FACTORIALS.append(_FACTORIALS[-1] * _i)


def _factorial(n: int) -> int:
    return _FACTORIALS[n]


def sin_interval(x):
    mid = (x[0] + x[1]) / 2
    radius = (x[1] - x[0]) / 2
    lo, hi = sin_point_enclosure(mid)
    return outward(max(Fraction(-1), lo - radius), min(Fraction(1), hi + radius))


def evaluate(node, env):
    if isinstance(node, ast.Expression):
        return evaluate(node.body, env)
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is int:
        z = Fraction(node.value)
        return z, z
    if isinstance(node, ast.Constant) and type(node.value) is float:
        # Expression literals have the exact binary64 value parsed by Python.
        z = Fraction.from_float(node.value)
        return z, z
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        a = evaluate(node.operand, env)
        return a if isinstance(node.op, ast.UAdd) else (-a[1], -a[0])
    if isinstance(node, ast.BinOp):
        a, b = evaluate(node.left, env), evaluate(node.right, env)
        if isinstance(node.op, ast.Add):
            return interval_add(a, b)
        if isinstance(node.op, ast.Sub):
            return interval_sub(a, b)
        if isinstance(node.op, ast.Mult):
            return interval_mul(a, b)
        if isinstance(node.op, ast.Div):
            return interval_div(a, b)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id == "sin" and len(node.args) == 1:
            return sin_interval(evaluate(node.args[0], env))
        if node.func.id == "powi" and len(node.args) == 2:
            base = evaluate(node.args[0], env)
            exponent = ast.literal_eval(node.args[1])
            if type(exponent) is not int:
                raise ValueError("powi exponent is not an integer literal")
            if exponent < 0 and base[0] <= 0 <= base[1]:
                raise ZeroDivisionError("negative integer power contains zero")
            if exponent == 0:
                return Fraction(1), Fraction(1)
            if exponent < 0:
                positive = evaluate(ast.Call(func=node.func, args=[node.args[0], ast.Constant(-exponent)], keywords=[]), env)
                return interval_div((Fraction(1), Fraction(1)), positive)
            vals = (base[0] ** exponent, base[1] ** exponent)
            if exponent % 2 == 0 and base[0] <= 0 <= base[1]:
                return outward(Fraction(0), max(vals))
            return outward(min(vals), max(vals))
    raise ValueError(f"unsupported expression node: {ast.dump(node)}")


def target(task):
    half = (Fraction(1, 2), Fraction(1, 2))
    if task == "A":
        x = half
        return interval_add(
            interval_add(
                (Fraction(3, 5), Fraction(3, 5)),
                interval_div(
                    interval_mul((Fraction(11, 10), Fraction(11, 10)), x),
                    interval_add((Fraction(1), Fraction(1)), interval_mul((Fraction(1, 5), Fraction(1, 5)), x)),
                ),
            ),
            interval_mul((Fraction(7, 20), Fraction(7, 20)), sin_interval(interval_add(interval_mul((Fraction(2), Fraction(2)), x), (Fraction(1, 4), Fraction(1, 4))))),
        )
    x0 = x1 = half
    return interval_add(
        interval_add(interval_mul((Fraction(9, 20), Fraction(9, 20)), interval_mul(x0, x1)), interval_mul((Fraction(3, 5), Fraction(3, 5)), sin_interval(x0))),
        interval_mul((Fraction(1, 4), Fraction(1, 4)), (Fraction(1, 4), Fraction(1, 4))),
    )


def decimal_pair(iv):
    return [str(iv[0]), str(iv[1])]


def regression_sin_half_alternating_series():
    """Check sin(1/2) using exact rational consecutive partial sums.

    Through degree 511 the next term is positive. The exact alternating-series
    theorem places sin(1/2) between that partial sum and the partial sum plus
    (1/2)^513/513!. This catches both an omitted-power and factorial error in
    the Lagrange remainder without relying on floating-point sine.
    """
    x = Fraction(1, 2)
    partial = sum(((-1) ** k) * x ** (2 * k + 1) / _factorial(2 * k + 1)
                  for k in range(PRECISION // 2))
    next_term = x ** (PRECISION + 1) / _factorial(PRECISION + 1)
    exact_lower, exact_upper = partial, partial + next_term
    actual = sin_point_enclosure(x)
    if not (actual[0] <= exact_lower < exact_upper <= actual[1]):
        raise SystemExit("sin(1/2) enclosure fails exact rational alternating-series bounds")
    # The historic v3 remainder was x^514/513!, strictly less than the next
    # positive term, so this exact assertion fails for that implementation.
    return {"input": "1/2", "partial_sum_degree": PRECISION - 1,
            "next_term": str(next_term), "alternating_series_bounds": [str(exact_lower), str(exact_upper)],
            "enclosure": [str(actual[0]), str(actual[1])], "passed": True}


def assess_rows():
    historical = json.loads((ROOT / "evidence/v1/independent-assessment.json").read_text())
    out = []
    for row in historical["scores"]:
        task = row["task"]
        env = {"x0": (Fraction(1, 2), Fraction(1, 2))}
        if task == "B":
            env["x1"] = (Fraction(1, 2), Fraction(1, 2))
        try:
            candidate = evaluate(ast.parse(row["equation"], mode="eval"), env)
            difference = interval_sub(candidate, target(task))
            nonzero = difference[0] > 0 or difference[1] < 0
            result = "proved_nonzero_difference" if nonzero else "difference_interval_contains_zero"
            record = {
                "status": result,
                "candidate_interval": decimal_pair(candidate),
                "target_interval": decimal_pair(target(task)),
                "candidate_minus_target_interval": decimal_pair(difference),
            }
        except Exception as exc:  # Fail closed for a hole or unsupported operator.
            record = {
                "status": "not_defined_or_not_assessable_at_point",
                "candidate_interval": None,
                "target_interval": decimal_pair(target(task)),
                "candidate_minus_target_interval": None,
                "reason": f"{type(exc).__name__}: {exc}",
            }
        out.append({"task": task, "method": row["method"], "seed": row["seed"], **record})
    if len(out) != 16 or any(r["status"] != "proved_nonzero_difference" for r in out):
        raise SystemExit("expected a proved nonzero point difference for all 16 frozen winners")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    sine_regression = regression_sin_half_alternating_series()
    destination = args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({
        "assessment_source": "additive exact-rational interval evaluation; binary64 source literals interpreted as their exact dyadic values",
        "method": "128-bit outward-rounded dyadic intervals; division evaluates all four rational endpoint quotients exactly before outward rounding; sin uses 256 Taylor terms and remainder |x|^513/513!, with input-radius inflation",
        "sin_half_exact_alternating_series_regression": sine_regression,
        "claim_scope": "Each frozen equation differs from its generating formula at the stated point. This does not classify complete structural recovery or finite-grid numerical recovery.",
        "rows": assess_rows(),
    }, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "passed", "rows": 16, "proved_nonzero_differences": 16,
                      "sin_half_exact_alternating_series_regression": True}))


if __name__ == "__main__":
    main()
