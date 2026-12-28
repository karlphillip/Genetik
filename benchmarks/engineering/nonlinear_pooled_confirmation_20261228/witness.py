"""One-sided interval counterexamples for real-function equation identity.

This module never proves equality. It marks an expression disproved only when
outward-rounded enclosures are disjoint at a finite binary64 point where both
expressions are defined. See README.md for semantics and limitations.
"""
import ast
import argparse
import json
import math
import operator
import sys
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

BITS = 192
Q = 1 << BITS


class Unknown(Exception):
    pass


def ceil_ratio(a, b):
    return -((-a) // b)


@dataclass(frozen=True)
class I:
    lo: int
    hi: int

    def __post_init__(self):
        if self.lo > self.hi or max(abs(self.lo), abs(self.hi)).bit_length() > 4096:
            raise Unknown("interval out of range")

    @classmethod
    def rational(cls, a, b=1):
        return cls(a * Q // b, ceil_ratio(a * Q, b))

    @classmethod
    def literal(cls, x):
        if type(x) not in (int, float) or not math.isfinite(float(x)):
            raise Unknown("finite numeric literal expected")
        return cls.rational(*float(x).as_integer_ratio())

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __add__(self, b):
        return I(self.lo + b.lo, self.hi + b.hi)

    def __sub__(self, b):
        return self + (-b)

    def __mul__(self, b):
        corners = [x * y for x, y in product((self.lo, self.hi), (b.lo, b.hi))]
        return I(min(corners) // Q, ceil_ratio(max(corners), Q))

    def __truediv__(self, b):
        if b.lo <= 0 <= b.hi:
            raise Unknown("denominator includes zero")
        corners = list(product((self.lo, self.hi), (b.lo, b.hi)))
        return I(min(x * Q // y for x, y in corners),
                 max(ceil_ratio(x * Q, y) for x, y in corners))

    def widen(self, a, b):
        radius = ceil_ratio(a * Q, b)
        return I(self.lo - radius, self.hi + radius)

    def div_positive(self, k):
        return I(self.lo // k, ceil_ratio(self.hi, k))


ONE = I(Q, Q)
ZERO = I(0, 0)
TWO = I(2 * Q, 2 * Q)


def sqrt(x):
    if x.lo < 0:
        raise Unknown("sqrt domain")
    return I(math.isqrt(x.lo * Q), math.isqrt(x.hi * Q) + 1)


def reduced(x):
    k = max(0, (max(abs(x.lo), abs(x.hi)) - 1).bit_length() - BITS)
    if k > 32:
        raise Unknown("large argument")
    return x.div_positive(1 << k), k


def exp(x):
    t, k = reduced(x)
    s = ONE
    for j in range(48, 0, -1):
        s = ONE + (s * t).div_positive(j)
    s = s.widen(3, math.factorial(49))
    for _ in range(k):
        s = s * s
    return s


def trig(x, cosine):
    t, k = reduced(x)
    minus_square = -(t * t)
    s = c = ONE
    for j in range(48, 0, -2):
        s = ONE + (s * minus_square).div_positive(j * (j + 1))
        c = ONE + (c * minus_square).div_positive(j * (j - 1))
    s = (s * t).widen(1, math.factorial(50))
    c = c.widen(1, math.factorial(49))
    for _ in range(k):
        s, c = TWO * s * c, c * c - s * s
    return c if cosine else s


def log_mantissa(a, b):
    z = I.rational(a - b, a + b)
    square = z * z
    total = ZERO
    for j in range(127, 0, -2):
        total = I.rational(1, j) + square * total
    return (TWO * z * total).widen(3, 3 ** 129)


LOG2 = log_mantissa(2, 1)


def log_endpoint(n):
    k = n.bit_length() - 1
    return log_mantissa(n, 1 << k) + I.rational(k - BITS) * LOG2


def log(x):
    if x.lo <= 0:
        raise Unknown("log domain")
    return I(log_endpoint(x.lo).lo, log_endpoint(x.hi).hi)


FUNCS = {"sin": lambda x: trig(x, False), "cos": lambda x: trig(x, True),
         "sqrt": sqrt, "exp": exp, "log": log}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
       ast.Mult: operator.mul, ast.Div: operator.truediv}


def parse(text):
    if not isinstance(text, str) or len(text) > 8192:
        raise Unknown("invalid expression length")
    root = ast.parse(text, mode="eval").body
    if sum(1 for _ in ast.walk(root)) > 1024:
        raise Unknown("expression too large")
    return root


def evaluate(t, env):
    if isinstance(t, ast.Name) and t.id in env:
        return env[t.id]
    if isinstance(t, ast.Constant):
        return I.literal(t.value)
    if isinstance(t, ast.UnaryOp) and isinstance(t.op, (ast.UAdd, ast.USub)):
        val = evaluate(t.operand, env)
        return -val if isinstance(t.op, ast.USub) else val
    if isinstance(t, ast.BinOp) and type(t.op) in OPS:
        return OPS[type(t.op)](evaluate(t.left, env), evaluate(t.right, env))
    if (isinstance(t, ast.Call) and isinstance(t.func, ast.Name) and
            t.func.id in FUNCS and len(t.args) == 1 and not t.keywords):
        return FUNCS[t.func.id](evaluate(t.args[0], env))
    raise Unknown("unsupported syntax or variable")


def points(box):
    if not isinstance(box, list) or not 1 <= len(box) <= 64:
        raise Unknown("expected an interval for each independent variable")
    bounds = []
    for lo, hi in box:
        if type(lo) not in (int, float) or type(hi) not in (int, float):
            raise Unknown("invalid box")
        a, b = Fraction(float(lo)), Fraction(float(hi))
        if a >= b:
            raise Unknown("empty box")
        bounds.append((a, b))
    for j in range(16):
        coords = [float(a + (b - a) * Fraction(1 + ((7*j + 5*i + 2*i*j) % 16), 17))
                  for i, (a, b) in enumerate(bounds)]
        if all(a < x < b for x, (a, b) in zip(coords, bounds)):
            yield coords


def check(row):
    row_id = row.get("id", "") if isinstance(row, dict) else ""
    if not isinstance(row, dict):
        return {"id": row_id, "status": "unresolved", "reason": "invalid record",
                "points_evaluated": 0}
    try:
        target, candidate = parse(row["target"]), parse(row["expression"])
        tested = 0
        for x in points(row["box"]):
            env = {"x" + str(i): I.literal(v) for i, v in enumerate(x)}
            try:
                a, b = evaluate(target, env), evaluate(candidate, env)
            except Unknown:
                continue
            tested += 1
            if a.hi < b.lo or b.hi < a.lo:
                return {"id": row["id"], "status": "disproved",
                        "point_hex": [v.hex() for v in x], "scale_bits": BITS,
                        "target_bounds": [str(a.lo), str(a.hi)],
                        "candidate_bounds": [str(b.lo), str(b.hi)]}
        return {"id": row["id"], "status": "unresolved",
                "reason": "no separation" if tested else "no supported evaluation",
                "points_evaluated": tested}
    except (Unknown, ValueError, SyntaxError, RecursionError, OverflowError, TypeError, KeyError) as err:
        return {"id": row_id, "status": "unresolved", "reason": str(err),
                "points_evaluated": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=argparse.FileType("r"), default=sys.stdin)
    for line_number, line in enumerate(parser.parse_args().input, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as err:
            raise SystemExit(f"invalid JSON on line {line_number}: {err}") from err
        print(json.dumps(check(row), allow_nan=False))


if __name__ == "__main__":
    main()
