"""Independent arithmetic verification of the retained fits, no search (optional SymPy)."""

import ast
import csv
import gzip
import json
import math
import operator
import sys
from pathlib import Path

import sympy as sp

from fixtures import function, rows
from run import check, final


def exact(expr):
    def visit(t):
        if isinstance(t, ast.Constant) and type(t.value) in (float, int):
            return sp.Rational(*float(t.value).as_integer_ratio())
        if isinstance(t, ast.Name) and t.id in ("x0", "x1", "x2"):
            return sp.Symbol(t.id, real=True)
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub):
            return -visit(t.operand)
        if isinstance(t, ast.BinOp):
            return {ast.Mult: operator.mul, ast.Add: operator.add, ast.Sub: operator.sub}[
                type(t.op)
            ](visit(t.left), visit(t.right))
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and len(t.args) == 1
            and not t.keywords
        ):
            return {"sin": sp.sin, "cos": sp.cos, "exp": sp.exp}[t.func.id](
                sp.expand(visit(t.args[0]), power_exp=False)
            )
        raise ValueError("unsupported symbol")

    return visit(ast.parse(expr, mode="eval").body)


def crosscheck(directory, audit):
    def read(name):
        return [
            json.loads(s)
            for s in gzip.decompress((directory / (name + ".jsonl.gz")).read_bytes()).splitlines()
        ]

    with (audit / "per_case.csv").open() as f:
        outcomes = {(int(r["case"]), r["arm"]): int(r["proof"]) for r in csv.DictReader(f)}
    additional = []
    total, proved, errors, values, max_diff = 0, 0, 0, 0, 0.0
    for r, s in zip(read("runs"), read("scores"), strict=True):
        check(r["case"] == s["case"], "association")
        target = exact(r["target"])
        data = []
        for split in ("train", "interpolation", "outside", "boundary"):
            data.append(
                [
                    list(map(float, row.split()))
                    for row in rows(r["case"], r["target"], split).splitlines()
                ]
            )
        for k, output in s["scores"].items():
            expression = output["expression"]
            check(expression == final(r["runs"][k]), "candidate")
            expected = outcomes[(r["case"], k)]
            difference = exact(expression) - target
            restricted = sp.expand(difference, power_exp=False) == 0
            check(restricted == bool(expected), ("restricted disagreement", r["case"], k))
            equal = sp.expand(difference) == 0
            check(not expected or equal, ("missing proof", r["case"], k))
            if equal and not expected:
                additional.append(
                    {"case": r["case"], "arm": k, "target": r["target"], "expression": expression}
                )
            total += 1
            proved += int(equal)
            f = function(expression)
            for block, m in zip(data, output["mse"], strict=True):
                loss = 0.0
                for row in block:
                    delta = f(row[:3]) - row[3]
                    loss += delta * delta
                loss /= len(block)
                values += 1
                errors += int(loss != m)
                max_diff = max(max_diff, abs(loss - m))
                check(
                    math.isfinite(loss) and (loss <= 1e-24) == (m <= 1e-24), "split classification"
                )
    print(
        json.dumps(
            {
                "sympy": sp.__version__,
                "physical_returns": total,
                "expanded_proofs": proved,
                "additional": additional,
                "restricted_proofs": proved - len(additional),
                "score_values": values,
                "score_differences": errors,
                "largest_difference": max_diff,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    crosscheck(Path(sys.argv[1]), Path(sys.argv[2]))
