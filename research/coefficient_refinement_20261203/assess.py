#!/usr/bin/env python3
"""Independent semantic and numerical assessment of frozen fit records."""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED = {
    (task, mode)
    for task in ("rational", "rational_plus_sine")
    for mode in ("ordinary_all", "fixed_denominator", "fallback_all")
}
NUMBER = r"(?<![A-Za-z0-9_])[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
NUMBER_RE = re.compile(NUMBER)
SKELETON = "(((# + (# * x0)) + (# * powi(x0,#))) / (# + (# * x0)))"


def rows(structural, n, heldout):
    out = []
    for i in range(n):
        x = -1 + 2 * (i + 0.5) / n if heldout else -1 + 2 * i / (n - 1)
        y = (0.8 - 0.3 * x + 0.2 * x * x) / (1 + 0.25 * x)
        if structural:
            y += 0.2 * math.sin(2 * x)
        out.append((x, y))
    return out


def eval_coefs(cs, x):
    a, b, c, d, e = cs
    return ((a + b * x) + c * (x * x)) / (d + e * x)


def validate_equation(record):
    """Bind every operator and literal, including powi's integer exponent."""
    equation = record["equation"]
    tokens = NUMBER_RE.findall(equation)
    skeleton = NUMBER_RE.sub("#", equation).replace("(#)", "#")
    if skeleton != SKELETON:
        raise ValueError(f"equation does not match frozen rational topology: {equation}")
    if len(tokens) != 6:
        raise ValueError(f"expected six numeric terminals, found {len(tokens)}")
    if tokens[3] != "2":
        raise ValueError(f"powi exponent must be integer literal 2, got {tokens[3]!r}")
    literals = [float(token) for token in tokens]
    coefficients = record["coefficients"]
    if len(coefficients) != 5:
        raise ValueError("coefficient vector must contain exactly five values")
    equation_coefficients = literals[:3] + literals[4:]
    if equation_coefficients != coefficients:
        raise ValueError("equation coefficient literals do not match returned coefficients")

    # The source tree has one original divisor d+e*x. A linear function is
    # strictly nonzero on the closed interval iff its endpoint values have
    # the same strict sign. This also catches roots between any sampled rows.
    d, e = coefficients[3:]
    left, right = d - e, d + e
    if left == 0 or right == 0 or (left < 0) != (right < 0):
        raise ValueError(f"original divisor has a zero on [-1,1]: endpoints {left}, {right}")
    return min(abs(left), abs(right))


def validate_records(records):
    fits = [r for r in records if r.get("kind") == "fit"]
    counts = {}
    for record in fits:
        key = (record.get("task"), record.get("mode"))
        counts[key] = counts.get(key, 0) + 1
    if set(counts) != EXPECTED or any(count != 1 for count in counts.values()):
        missing = sorted(EXPECTED - set(counts))
        unexpected = sorted(set(counts) - EXPECTED)
        duplicates = sorted(key for key, count in counts.items() if count != 1)
        raise ValueError(f"fit rows must be exactly the six expected combinations; missing={missing}, unexpected={unexpected}, non_unique={duplicates}")

    checks = []
    for r in fits:
        dmin = validate_equation(r)
        tr = rows(r["task"] == "rational_plus_sine", 31, False)
        te = rows(r["task"] == "rational_plus_sine", 32, True)
        cs = r["coefficients"]
        tm = sum((eval_coefs(cs, x) - y) ** 2 for x, y in tr) / len(tr)
        hm = sum((eval_coefs(cs, x) - y) ** 2 for x, y in te) / len(te)
        rms = math.sqrt(sum(y * y for _, y in tr) / len(tr))
        scale = max(1, rms)
        if not math.isclose(tm, r["training_mse"], rel_tol=2e-12, abs_tol=1e-25):
            raise ValueError(f"{r['task']}/{r['mode']} training score mismatch")
        if not math.isclose(hm, r["heldout_mse"], rel_tol=2e-12, abs_tol=1e-25):
            raise ValueError(f"{r['task']}/{r['mode']} held-out score mismatch")
        if not math.isclose(math.sqrt(hm) / scale, r["heldout_normalized_rmse"], rel_tol=2e-12, abs_tol=1e-25):
            raise ValueError(f"{r['task']}/{r['mode']} normalized score mismatch")
        checks.append((r, tm, hm, math.sqrt(hm) / scale, dmin))
    return checks


def render(checks):
    print('| Task | Fit mode | Native LM stop | Public fit stop | Training MSE (recomputed) | Held-out normalized RMSE | Original divisor min | Work (loss / Jacobian / math ops) |')
    print('|---|---|---|---|---:|---:|---:|---:|')
    for r, tm, hm, norm, dmin in sorted(checks, key=lambda row: (row[0]["task"], row[0]["mode"])):
        print(f"| {r['task']} | {r['mode']} | {r['native_lm_stop']} | {r['fit_stop']} | {tm:.12g} | {norm:.12g} | {dmin:.8g} | {r['loss_attempts']} / {r['jacobian_evaluations']} / {r['math_operations']} |")
    print(f"Independent equation, divisor, and score checks passed: {len(checks)}/6.")
    print("Every original linear divisor has endpoint values with the same strict sign; its minimum absolute value is shown.")


def main(path=None):
    source = Path(path) if path else HERE / "results.jsonl"
    records = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
    render(validate_records(records))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
