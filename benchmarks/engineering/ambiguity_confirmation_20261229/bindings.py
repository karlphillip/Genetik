"""Bind complete start trees to the library before algebraic simplification."""

import ast
import math
from functools import lru_cache

from dataset import HERE, check, digest


def check_source(path, expected):
    check(digest((HERE / path).read_bytes()) == expected, "changed " + path)


def literal(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        node = node.operand
    check(
        isinstance(node, ast.Constant)
        and type(node.value) in (float, int)
        and math.isfinite(node.value)
        and abs(node.value) <= 1.99,
        "seed coefficient",
    )


@lru_cache(maxsize=1300)
def term(expr):
    return ast.dump(ast.parse(expr, mode="eval").body)


def bind_start(expr, primary, side, omit):
    def split(t, op):
        check(isinstance(t, ast.BinOp) and isinstance(t.op, op), "seed operator")
        return t.left, t.right

    def scaled(node, expected):
        value, basis = split(node, ast.Mult)
        literal(value)
        check(ast.dump(basis) == term(expected), "seed term differs from library")

    t = ast.parse(expr, mode="eval").body
    if not omit:
        t, bias = split(t, ast.Add)
        literal(bias)
    if side is not None:
        t, partner = split(t, ast.Add)
        scaled(partner, side)
    scaled(t, primary)


class Library(list):
    def __init__(self, expressions, shapes):
        super().__init__(shapes)
        self.main = expressions["main"]
        self.side = expressions["side"] + [None]

    def bind(self, index, expr, omit):
        i, j = divmod(index, 46)
        check(0 <= i < len(self.main), "library index")
        bind_start(expr, self.main[i], self.side[j], omit)
