"""Bind complete start trees to the library before algebraic simplification."""

import ast
import math
import subprocess
from functools import lru_cache

from run import HERE, check, digest

ORIGINAL = "e4b65599f4e7a60c6cc6f065929bcf6502435f68"
ORIGINAL_ANALYSIS = "316adffacb2fd5e5ea1da17f22a8bfecc9768b098318d75daf383388cf1e6042"


def check_source(path, expected):
    source = (HERE / path).read_bytes()
    if path == "analyze.py" and expected == ORIGINAL_ANALYSIS:
        # The panel manifest binds the initial pre-analysis script. Read its
        # exact historical bytes without checking it out or executing it.
        source = subprocess.check_output(
            [
                "git",
                "show",
                ORIGINAL + ":benchmarks/engineering/structural_confirmation_20261229/analyze.py",
            ],
            cwd=HERE,
        )
    check(digest(source) == expected, "changed " + path)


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

    def bind(self, index, expr, arm, slot):
        i, j = divmod(index, 46)
        check(0 <= i < len(self.main), "library index")
        omit = (arm == "Z" and slot >= 2) or (arm == "H" and slot >= 5)
        bind_start(expr, self.main[i], self.side[j], omit)
