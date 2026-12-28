"""Small, sufficient equality test for the archived two-term grammar over the reals.

Literals denote the exact rational values of parsed doubles. The key deliberately
retains every function call, including calls multiplied by zero. No division,
log/sqrt inversion, cancellation of terms or transcendental approximation.
"""
import ast
from fractions import Fraction
import math
import struct

ONE = Fraction(1)


def ordered(rows):
    if len(rows) > 32:
        raise ValueError('expansion limit')
    return tuple(sorted(rows))


def multiply(rows, scale):
    return ordered([(factors, coefficient*scale) for factors, coefficient in rows])


def form(s):
    if not isinstance(s, str) or not 1 <= len(s) <= 4096:
        raise ValueError('input size')
    root = ast.parse(s, mode='eval').body
    if sum(1 for _ in ast.walk(root)) > 96:
        raise ValueError('syntax limit')

    def visit(t):
        if isinstance(t, ast.Constant) and type(t.value) in (float, int):
            x = float(t.value)
            if not math.isfinite(x):
                raise ValueError('nonfinite')
            return (((), Fraction(x)),)
        if isinstance(t, ast.Name) and t.id in ('x0', 'x1', 'x2'):
            return ((((t.id, ()),), ONE),)
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, (ast.USub, ast.UAdd)):
            return multiply(visit(t.operand), -1 if isinstance(t.op, ast.USub) else 1)
        if isinstance(t, ast.BinOp):
            left, right = visit(t.left), visit(t.right)
            if isinstance(t.op, (ast.Add, ast.Sub)):
                return ordered(left + multiply(right, -1 if isinstance(t.op, ast.Sub) else 1))
            if isinstance(t.op, ast.Mult):
                if len(left)*len(right) > 32:
                    raise ValueError('product limit')
                return ordered([(tuple(sorted(a+b)), u*v) for a, u in left for b, v in right])
        if (isinstance(t, ast.Call) and isinstance(t.func, ast.Name) and len(t.args)==1
                and not t.keywords and t.func.id in ('sin','cos','exp','log','sqrt')):
            fn, arg = t.func.id, visit(t.args[0])
            sign = ONE
            if fn in ('sin','cos') and arg[0][1] < 0:
                arg = multiply(arg, -1)
                if fn == 'sin':
                    sign = -ONE
            return ((((fn, arg),), sign),)
        raise ValueError('unsupported syntax')
    return visit(root)


def signature(key):
    # Compare monomials by their complete operator and variable structure.
    # An ambiguous coefficient alignment is deliberately left unsupported.
    rows = []
    for factors, value in key:
        pieces = []
        for name, argument in factors:
            shape, slots = signature(argument)
            pieces.append(((name, shape), slots))
        pieces.sort(key=lambda t: t[0])
        if len(set(piece[0] for piece in pieces)) != len(pieces):
            raise ValueError('ambiguous factor alignment')
        rows.append((tuple(s for s,_ in pieces), (value,)+tuple(x for _,vs in pieces for x in vs)))
    rows.sort(key=lambda t: t[0])
    if len({s for s,_ in rows}) != len(rows):
        raise ValueError('ambiguous term alignment')
    return tuple(s for s,_ in rows), tuple(x for _,vs in rows for x in vs)


def steps(x, y):
    def index(v):
        f = float(v)
        if not math.isfinite(f) or Fraction(f) != v:
            raise ValueError('non-binary64 coefficient')
        rank = struct.unpack('>Q', struct.pack('>d', abs(f)))[0]
        return -rank if f < 0 else rank
    return abs(index(x)-index(y))


def diagnostic(candidate, target):
    key, goal = form(candidate), form(target)
    intercept = [v for factors,v in key if not factors]
    extra = bool(intercept) and not any(not f for f,v in goal)
    core = tuple((f,v) for f,v in key if f or not extra)
    shape, x = signature(core)
    other, y = signature(goal)
    aligned = shape == other
    row = dict(full_key_equal=key==goal, core_shape=aligned, extra_offset=extra,
               offset=float(intercept[0]) if extra else 0., core_key_equal=core==goal)
    if aligned:
        pairs = list(zip(x, y, strict=True))
        row.update(max_abs_error=float(max(abs(u-v) for u,v in pairs)),
                   max_steps=max(steps(u,v) for u,v in pairs))
    return row
