"""Post-hoc coefficient-magnitude audit for fresh selected expressions.

This diagnostic never controls search or model selection. It matches normalized
operator/variable skeletons, then reports the best assignment of coefficient
magnitudes. See JETSON_REPORT.md for the deliberately limited interpretation.
"""
from __future__ import annotations

import ast
import csv
import itertools
import json
import math
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path


def flatten(node: ast.AST, operator: type[ast.operator]) -> list[ast.AST]:
    out: list[ast.AST] = []

    def visit(part: ast.AST) -> None:
        if isinstance(part, ast.BinOp) and isinstance(part.op, operator):
            visit(part.left)
            visit(part.right)
        else:
            out.append(part)

    visit(node)
    return out


def normalized(node: ast.AST) -> tuple[object, list[float]]:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        value = float(node.value)
        return ("number",), [value]
    if isinstance(node, ast.Name):
        return ("variable", node.id), []
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1:
        key, values = normalized(node.args[0])
        return ("function", node.func.id, key), values
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, (ast.UAdd, ast.USub)) and isinstance(node.operand, ast.Constant):
            value = float(node.operand.value)
            return ("number",), [value if isinstance(node.op, ast.UAdd) else -value]
        key, values = normalized(node.operand)
        if isinstance(node.op, ast.USub):
            return ("negative", key), [-value for value in values]
        return ("unary", key), values
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mult)):
        operator = type(node.op)
        parts = flatten(node, operator)
        children = []
        values: list[float] = []
        for part in parts:
            if operator is ast.Add and isinstance(part, ast.Constant) and abs(float(part.value)) < 1e-12:
                continue
            key, numbers = normalized(part)
            children.append(key)
            values.extend(numbers)
        tag = "add" if operator is ast.Add else "multiply"
        return (tag, tuple(sorted(children, key=repr))), values
    if isinstance(node, ast.BinOp):
        left, a = normalized(node.left)
        right, b = normalized(node.right)
        tag = type(node.op).__name__
        return (tag, left, right), a + b
    raise ValueError(f"unsupported AST: {ast.dump(node)}")


def best_magnitude_mismatch(target: list[float], candidate: list[float]) -> float | None:
    a = [abs(x) for x in target if abs(x) >= 1e-12]
    b = [abs(x) for x in candidate if abs(x) >= 1e-12]
    if len(a) != len(b):
        return None
    n = len(a)

    @lru_cache(maxsize=None)
    def assign(i: int, used: int) -> float:
        if i == n:
            return 0.0
        answer = math.inf
        for j in range(n):
            if used & (1 << j):
                continue
            delta = abs(a[i] - b[j]) / max(a[i], 1e-300)
            answer = min(answer, max(delta, assign(i + 1, used | (1 << j))))
        return answer

    return assign(0, 0)


def main(path: Path) -> None:
    rows = list(csv.DictReader(path.open(), delimiter="\t"))
    result = {}
    for arm in "XSHC":
        errors = []
        matched = 0
        for row in rows:
            if row["arm"] != arm or row["expression"] == ".":
                continue
            target_key, target_values = normalized(ast.parse(row["target"], mode="eval").body)
            expression_key, expression_values = normalized(ast.parse(row["expression"], mode="eval").body)
            if target_key != expression_key:
                continue
            error = best_magnitude_mismatch(target_values, expression_values)
            if error is not None:
                matched += 1
                errors.append(error)
        errors.sort()
        result[arm] = {
            "skeleton_matches": matched,
            "datasets": sum(row["arm"] == arm for row in rows),
            "relative_magnitude_mismatch_le_1e-12": sum(x <= 1e-12 for x in errors),
            "relative_magnitude_mismatch_le_1e-8": sum(x <= 1e-8 for x in errors),
            "median_max_relative_magnitude_mismatch": errors[len(errors) // 2] if errors else None,
            "max_relative_magnitude_mismatch": max(errors) if errors else None,
            "interpretation": "post-hoc best permutation of coefficient magnitudes; not proof or labelled coefficient correspondence",
        }
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: coefficient_audit.py fresh/scores.tsv")
    main(Path(sys.argv[1]))
