#!/usr/bin/env python3
"""Synthetic-only budget tuner for a future rational-initializer study."""
import argparse
import csv
import hashlib
import json
import ast
import subprocess
from pathlib import Path

STUDY = Path(__file__).resolve().parents[2]
APPROVED_FIXTURE = STUDY / "rehearsal" / "qualification-training.csv"
APPROVED_SHA256 = "a8d6678d31ecc870158de09636bc2b8041bf9cba12de54bc0b38e9f94f1d2328"
REPO = STUDY.parents[1]
BINARY = REPO / "out" / "rational-initializer-selected-model-20261203" / "genetik-study"


class FixtureRejected(ValueError):
    pass


def symbolic_expression(source: str):
    import sympy as sp
    x = sp.Symbol("x0", real=True)
    tree = ast.parse(source, mode="eval")
    divisors = []

    def convert(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return sp.Rational(ast.get_source_segment(source, node))
        if isinstance(node, ast.Name) and node.id == "x0":
            return x
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = convert(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            if isinstance(node.op, ast.Div):
                divisors.append(right)
                return left / right
        raise ValueError(f"unsupported expression node: {ast.dump(node)}")

    return x, convert(tree.body), divisors


def prove_source_divisors_valid(source: str):
    import sympy as sp
    x, _, divisors = symbolic_expression(source)
    minima = []
    for divisor in divisors:
        poly = sp.Poly(divisor, x)
        candidates = [-1, 1]
        candidates += [point for point in sp.solve(sp.diff(poly.as_expr(), x), x)
                       if point.is_real and -1 <= point <= 1]
        vals = [sp.simplify(poly.as_expr().subs(x, point)) for point in candidates]
        if any(value == 0 for value in vals) or sp.solve(poly.as_expr(), x):
            roots = [root for root in sp.solve(poly.as_expr(), x)
                     if root.is_real and -1 <= root <= 1]
            if roots:
                raise RuntimeError(f"source divisor has a zero in [-1,1]: {divisor}")
        minimum = min(abs(value) for value in vals)
        minima.append(str(minimum))
    return minima


def run_fixture(fixture: Path, initializer_work: int, runner=subprocess.run):
    """Run only the pinned synthetic fixture; reject before any child spawn."""
    fixture = fixture.resolve(strict=True)
    if fixture != APPROVED_FIXTURE.resolve(strict=True):
        raise FixtureRejected("fixture path is not the approved synthetic fixture")
    digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
    if digest != APPROVED_SHA256:
        raise FixtureRejected(f"approved synthetic fixture hash mismatch: {digest}")
    with fixture.open(newline="", encoding="ascii") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 31 or set(rows[0]) != {"x0", "y"}:
        raise FixtureRejected("approved fixture must contain exactly 31 x0,y rows")
    if not BINARY.is_file():
        raise FileNotFoundError(f"study binary not found: {BINARY}")

    child = runner([str(BINARY), "selected", "90501", str(fixture),
                    str(initializer_work), "120", "3000"],
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                   stderr=subprocess.PIPE, check=False)
    if child.returncode != 0:
        raise RuntimeError(f"synthetic search failed ({child.returncode}): "
                           f"{child.stderr.decode('utf-8', 'replace')}")
    result = json.loads(child.stdout)
    if result.get("initializer_status") != "resource_limit":
        raise RuntimeError("synthetic fixture did not reach initializer ResourceLimit")
    if not result.get("admitted") or not result.get("fitter_selected_equation"):
        raise RuntimeError("synthetic fixture did not produce an admissible fitter model")
    x, fitted, _ = symbolic_expression(result["fitter_selected_equation"])
    reduced_denominator = __import__("sympy").denom(__import__("sympy").cancel(fitted))
    if not reduced_denominator.has(x):
        raise RuntimeError("synthetic selected model has no nonconstant denominator after cancellation")
    result["reduced_denominator_depends_on_x"] = True
    result["source_divisor_min_abs_on_minus1_1"] = prove_source_divisors_valid(
        result["fitter_selected_equation"])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--initializer-work", type=int, default=3800)
    args = parser.parse_args()
    try:
        result = run_fixture(args.fixture, args.initializer_work)
    except FixtureRejected as error:
        print(json.dumps({"status": "fixture_rejected", "search_started": False,
                          "reason": str(error)}, sort_keys=True))
        return 2
    print(json.dumps({"status": "synthetic_qualified", "search_started": True,
                      "initializer_work_cap": args.initializer_work,
                      "initializer_status": result["initializer_status"],
                      "initializer_detail": result.get("initializer_detail"),
                      "initializer_work_units": result.get("initializer_work_units"),
                      "admitted": result.get("admitted"),
                      "reduced_denominator_depends_on_x": result["reduced_denominator_depends_on_x"],
                      "source_divisor_min_abs_on_minus1_1": result["source_divisor_min_abs_on_minus1_1"],
                      "fitter_selected_equation": result["fitter_selected_equation"],
                      "equation": result.get("equation")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
