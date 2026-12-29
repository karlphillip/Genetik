"""Restricted checker from full_ninth_20261229, plus its SymPy cross-check."""

import ast
import operator
from collections import Counter
from fractions import Fraction
from functools import lru_cache

import sympy as sp


# A polynomial is a sorted tuple of (commutative monomial, rational coefficient).
# Each function call is an atom tagged by its argument's canonical polynomial.
# The grammar has only total real operators. Never simplify log or sqrt here.
def clean(p):
    return tuple(sorted((k, v) for k, v in p.items() if v))


def neg(p):
    return tuple((k, -v) for k, v in p)


def poly(t):
    if isinstance(t, ast.Constant) and type(t.value) in (float, int):
        return clean({(): Fraction(float(t.value))})
    if isinstance(t, ast.Name) and t.id in ("x0", "x1", "x2"):
        return ((((t.id, ()),), Fraction(1)),)
    if isinstance(t, ast.UnaryOp) and isinstance(t.op, ast.USub):
        return neg(poly(t.operand))
    if isinstance(t, ast.BinOp):
        a, b = poly(t.left), poly(t.right)
        if isinstance(t.op, (ast.Add, ast.Sub)):
            out = Counter(dict(a))
            out.update(dict(b if isinstance(t.op, ast.Add) else neg(b)))
            return clean(out)
        if isinstance(t.op, ast.Mult):
            out = Counter()
            for u, cu in a:
                for v, cv in b:
                    out[tuple(sorted(u + v))] += cu * cv
            return clean(out)
    if (
        isinstance(t, ast.Call)
        and isinstance(t.func, ast.Name)
        and t.func.id in ("sin", "cos", "exp")
        and len(t.args) == 1
        and not t.keywords
    ):
        a = poly(t.args[0])
        op = t.func.id
        flip = op in ("sin", "cos") and neg(a) < a
        arg = neg(a) if flip else a
        sign = -1 if flip and op == "sin" else 1
        return ((((op, arg),), Fraction(sign)),)
    raise ValueError("unsupported canonical operator")


@lru_cache(maxsize=8192)
def canonical(text):
    return poly(ast.parse(text, mode="eval").body)


def support(p):
    return tuple(
        sorted(tuple(sorted((op, support(arg)) for op, arg in term)) for term, _ in p if term)
    )


@lru_cache(maxsize=8192)
def identity(a, b):
    try:
        return canonical(a) == canonical(b)
    except ValueError:
        return False


@lru_cache(maxsize=8192)
def shape(text):
    try:
        return support(canonical(text))
    except ValueError:
        return ()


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
