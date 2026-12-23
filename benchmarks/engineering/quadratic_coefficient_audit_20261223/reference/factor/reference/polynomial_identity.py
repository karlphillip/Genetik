#!/usr/bin/env python3
"""Exact real-polynomial support/equality checks for recorded expressions.

Each parsed binary64 literal is converted to its exact rational value. This
proves equality of the represented real polynomials; it does not prove that
binary64 expression evaluation has identical rounding at every input.
"""
import ast
import csv
import fractions
import itertools
import pathlib
import sys

Fraction = fractions.Fraction


def add(a, b, sign=1):
    out = dict(a)
    for powers, value in b.items():
        out[powers] = out.get(powers, Fraction(0)) + sign * value
        if not out[powers]:
            del out[powers]
    return out


def multiply(a, b):
    out = {}
    for pa, ca in a.items():
        for pb, cb in b.items():
            powers = tuple(x + y for x, y in zip(pa, pb))
            out[powers] = out.get(powers, Fraction(0)) + ca * cb
            if not out[powers]:
                del out[powers]
    return out


def constant(value, dimensions):
    return {(0,) * dimensions: value} if value else {}


def parse_polynomial(text, dimensions):
    try:
        root = ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError):
        return None

    def visit(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            value = Fraction.from_float(float(node.value)) if isinstance(node.value, float) else Fraction(node.value)
            return constant(value, dimensions)
        if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
            index = int(node.id[1:])
            if index >= dimensions:
                return None
            powers = [0] * dimensions
            powers[index] = 1
            return {tuple(powers): Fraction(1)}
        if isinstance(node, ast.UnaryOp):
            value = visit(node.operand)
            if value is None:
                return None
            if isinstance(node.op, ast.UAdd):
                return value
            if isinstance(node.op, ast.USub):
                return {power: -coefficient for power, coefficient in value.items()}
            return None
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if left is None or right is None:
                return None
            if isinstance(node.op, ast.Add):
                return add(left, right)
            if isinstance(node.op, ast.Sub):
                return add(left, right, -1)
            if isinstance(node.op, ast.Mult):
                return multiply(left, right)
            if isinstance(node.op, ast.Div):
                if len(right) != 1 or next(iter(right)) != (0,) * dimensions:
                    return None
                divisor = next(iter(right.values()))
                if not divisor:
                    return None
                return {power: coefficient / divisor for power, coefficient in left.items()}
            if isinstance(node.op, ast.Pow):
                if len(right) != 1 or next(iter(right)) != (0,) * dimensions:
                    return None
                exponent = next(iter(right.values()))
                if exponent.denominator != 1 or exponent < 0 or exponent > 8:
                    return None
                result = constant(Fraction(1), dimensions)
                for _ in range(int(exponent)):
                    result = multiply(result, left)
                return result
            return None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id.lower() in {"pow", "powi"} and len(node.args) == 2:
            base, exponent = visit(node.args[0]), visit(node.args[1])
            if base is None or exponent is None or len(exponent) != 1 or next(iter(exponent)) != (0,) * dimensions:
                return None
            value = next(iter(exponent.values()))
            if value.denominator != 1 or value < 0 or value > 8:
                return None
            result = constant(Fraction(1), dimensions)
            for _ in range(int(value)):
                result = multiply(result, base)
            return result
        return None

    return visit(root)


def classify(target, candidate):
    if target is None or candidate is None:
        return "unresolved_nonpolynomial"
    if target == candidate:
        return "proved_exact_real_polynomial_equality"
    ts, cs = set(target), set(candidate)
    if ts == cs:
        return "correct_polynomial_support_coefficient_difference"
    if ts.issubset(cs):
        return "target_support_plus_extra_terms"
    if cs.issubset(ts):
        return "target_support_missing_terms"
    return "different_polynomial_support"


def main(path):
    with open(path, newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    print("workload\tarm\tdataset_seed\ttarget_class\tgeneration0_class\tfinal_class\t"
          "target_terms\tgeneration0_terms\tfinal_terms\tfinal_nodes\tfinal_train_mse\tinterpolation_mse")
    for row in rows:
        if not row["workload"].startswith("poly") and row["workload"] != "sparsepoly8":
            continue
        dimensions = max((int(name[1:]) for name in __import__("re").findall(r"\bx\d+\b", row["target_equation"])), default=-1) + 1
        target = parse_polynomial(row["target_equation"], dimensions)
        generation0_text = row.get("generation0_best", row.get("generation0_best_expression", ""))
        generation0 = parse_polynomial(generation0_text, dimensions)
        final = parse_polynomial(row["final_expression"], dimensions)
        print(row["workload"], row["arm"], row["dataset_seed"], classify(target, target),
              classify(target, generation0), classify(target, final), len(target or {}),
              len(generation0 or {}), len(final or {}), row.get("nodes", row.get("node_count", "")), row["final_train_mse"],
              row["interpolation_mse"], sep="\t")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: polynomial_identity.py development.tsv")
    main(sys.argv[1])
