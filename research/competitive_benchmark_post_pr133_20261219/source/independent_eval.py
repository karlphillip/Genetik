"""Small strict NumPy evaluator for exported benchmark expressions."""
from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np


def read_csv(path: str | Path):
    import csv
    with Path(path).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or "y" not in rows[0]:
        raise ValueError("empty or malformed dataset")
    names = [name for name in rows[0] if name != "y"]
    if names != [f"x{i}" for i in range(len(names))]:
        raise ValueError("input columns must be ordered x0,...,xN")
    x = np.asarray([[float(row[name]) for name in names] for row in rows], dtype=np.float64)
    y = np.asarray([float(row["y"]) for row in rows], dtype=np.float64)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("dataset contains nonfinite values")
    return x, y


def evaluate(expression: str, x: np.ndarray) -> np.ndarray:
    """Evaluate only the frozen arithmetic/unary grammar; no protected ops."""
    tree = ast.parse(expression.replace("^", "**"), mode="eval")
    allowed_bin = (ast.Add, ast.Sub, ast.Mult, ast.Div)

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = float(node.value)
            if not math.isfinite(value):
                raise ValueError("nonfinite constant")
            return np.full(len(x), value, dtype=np.float64)
        if isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
            index = int(node.id[1:])
            if index >= x.shape[1]:
                raise ValueError("variable outside input schema")
            return x[:, index]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = visit(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return left + right
            if isinstance(node.op, ast.Sub): return left - right
            if isinstance(node.op, ast.Mult): return left * right
            if isinstance(node.op, ast.Div): return left / right
            if isinstance(node.op, ast.Pow):
                if not isinstance(node.right, ast.Constant) or type(node.right.value) not in (int, float):
                    raise ValueError("only literal powers are supported by the independent evaluator")
                return np.power(left, right)
            raise ValueError("binary operator outside frozen grammar")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1 and not node.keywords:
            value = visit(node.args[0])
            operations = {"sin": np.sin, "cos": np.cos, "exp": np.exp,
                          "log": np.log, "sqrt": np.sqrt}
            if node.func.id not in operations:
                raise ValueError("unary operator outside frozen grammar")
            return operations[node.func.id](value)
        raise ValueError("expression syntax outside frozen grammar")

    with np.errstate(all="ignore"):
        result = np.asarray(visit(tree), dtype=np.float64)
    if result.shape != (len(x),) or not np.isfinite(result).all():
        raise ValueError("expression has invalid/nonfinite predictions on this split")
    return result


def validate_expression(expression: str, grammar_family: str,
                        max_abs_constant: float = 8.0) -> None:
    """Check the frozen operator and terminal grammar before evaluation."""
    if grammar_family in ("historical", "feynman"):
        unary = {"sin"}
    elif grammar_family == "recent":
        unary = {"sin", "cos", "exp", "log", "sqrt"}
    else:
        raise ValueError(f"unknown grammar family {grammar_family!r}")
    allowed_binary = (ast.Add, ast.Sub, ast.Mult, ast.Div)
    tree = ast.parse(expression.replace("^", "**"), mode="eval")

    def visit(node):
        if isinstance(node, ast.Expression):
            visit(node.body)
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = float(node.value)
            if not math.isfinite(value) or abs(value) > max_abs_constant:
                raise ValueError("expression constant is outside the configured finite range")
        elif isinstance(node, ast.Name) and node.id.startswith("x") and node.id[1:].isdigit():
            return
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            visit(node.operand)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, allowed_binary):
            visit(node.left); visit(node.right)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in unary and len(node.args) == 1 and not node.keywords):
            visit(node.args[0])
        else:
            raise ValueError("expression contains syntax or operators outside the frozen grammar")

    visit(tree)


def complexity(expression: str) -> tuple[int, int, dict[str, int]]:
    tree = ast.parse(expression.replace("^", "**"), mode="eval")
    def walk(node):
        if isinstance(node, ast.Constant) or (isinstance(node, ast.Name) and node.id.startswith("x")):
            return 1, 1
        if isinstance(node, ast.UnaryOp):
            count, depth = walk(node.operand)
            return count + 1, depth + 1
        if isinstance(node, ast.BinOp):
            lc, ld = walk(node.left); rc, rd = walk(node.right)
            return lc + rc + 1, max(ld, rd) + 1
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            count, depth = walk(node.args[0])
            return count + 1, depth + 1
        raise ValueError("unsupported node while counting expression complexity")
    node_count, depth = walk(tree.body)
    operators = {}
    for node in ast.walk(tree):
        name = (type(node).__name__.lower() if isinstance(node, ast.operator)
                else node.func.id if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                else None)
        if name:
            operators[name] = operators.get(name, 0) + 1
    return node_count, depth, operators
