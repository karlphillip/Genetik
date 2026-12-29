"""Bounded post-fit feasibility probe. Only the incumbent and training rows enter solve()."""

import ast
import itertools
import json
import math
import sys

import mpmath as mp

from dataset import check


# Tree leaves reference a constant occurrence, not a coefficient class.
def parse(text):
    values = []

    def visit(t):
        if isinstance(t, ast.Name) and t.id in ("x0", "x1", "x2"):
            return ("x", int(t.id[1]))
        if isinstance(t, (ast.Constant, ast.UnaryOp)):
            value = ast.literal_eval(t)
            check(
                type(value) in (float, int) and math.isfinite(value) and abs(value) <= 2,
                "invalid literal",
            )
            values.append(float(value))
            return ("p", len(values) - 1)
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and t.func.id in ("sin", "cos", "exp")
            and len(t.args) == 1
            and not t.keywords
        ):
            return (t.func.id, visit(t.args[0]))
        if isinstance(t, ast.BinOp) and type(t.op) in (ast.Add, ast.Sub, ast.Mult):
            return (
                {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(t.op)],
                visit(t.left),
                visit(t.right),
            )
        raise ValueError("outside grammar")

    root = visit(ast.parse(text, mode="eval").body)
    check(1 <= len(values) <= 6, "literal count")
    return root, tuple(values)


def render(t, p):
    k = t[0]
    if k == "x":
        return f"x{t[1]}"
    if k == "p":
        value = p[t[1]]
        return f"({value!r})" if value < 0 else repr(value)
    if k in ("sin", "cos", "exp"):
        return k + "(" + render(t[1], p) + ")"
    return "(" + render(t[1], p) + " " + k + " " + render(t[2], p) + ")"


def evaluator(t):
    k = t[0]
    if k == "x":
        return lambda x, p: x[t[1]]
    if k == "p":
        return lambda x, p: p[t[1]]
    f = evaluator(t[1])
    if len(t) == 2:
        fn = getattr(math, k)
        return lambda x, p: fn(f(x, p))
    g = evaluator(t[2])
    if k == "*":
        return lambda x, p: f(x, p) * g(x, p)
    if k == "+":
        return lambda x, p: f(x, p) + g(x, p)
    return lambda x, p: f(x, p) - g(x, p)


def remove_small(t, values):
    # The archived candidates have only plus, product and total unary functions.
    # Eliminate a small additive term by proposing zero for its multiplier.
    if t[0] == "p":
        return None if abs(values[t[1]]) < 1e-8 else t
    if t[0] == "x":
        return t
    parts = [remove_small(c, values) for c in t[1:]]
    if None in parts:
        if t[0] == "*":
            return None
        check(t[0] == "+", "unsupported zero expression")
        return parts[0] or parts[1]
    return (t[0], *parts)


def compact(t, p):
    order = []

    def rebuild(node):
        k = node[0]
        if k == "p":
            order.append(node[1])
            return ("p", len(order) - 1)
        if k == "x":
            return node
        return (k, *(rebuild(c) for c in node[1:]))

    root = rebuild(t)
    return root, tuple(p[j] for j in order)


def forms(t):
    # Retain original first. At a three-factor product, each choice of
    # the first multiplicative pair represents an evaluation order.
    if t[0] in ("x", "p"):
        return (t,)
    out = {t: None}
    for parts in itertools.product(*(forms(c) for c in t[1:])):
        k = t[0]
        out[k, *parts] = None
        if k == "*" and any(c[0] == "*" for c in parts):
            check(sum(c[0] == "*" for c in parts) == 1, "larger product")
            branch, other = parts if parts[0][0] == "*" else parts[::-1]
            a, b = branch[1:]
            check(a[0] != "*" and b[0] != "*", "larger product")
            out["*", ("*", a, other), b] = None
            out["*", ("*", b, other), a] = None
    check(len(out) <= 27, "association bound")
    return tuple(out)


def classes(p, shared):
    groups = []
    for i, v in enumerate(p):
        for g in groups:
            if shared and abs(abs(p[g[0]]) - abs(v)) <= 1e-7:
                g.append(i)
                break
        else:
            groups.append([i])
    return groups


def unpack(q, mapping):
    return tuple(sign * q[j] for j, sign in mapping)


def linearize(root, mapping):
    # Reverse accumulation shares one derivative column for each tied class.
    def visit(t):
        k = t[0]
        if k == "p":
            j, s = mapping[t[1]]

            def literal(x, q):
                def backward(a, g):
                    g[j] += s * a

                return q[j] * s, backward

            return literal
        if k == "x":
            return lambda x, q: (x[t[1]], lambda a, g: None)
        left = visit(t[1])
        if len(t) == 2:

            def unary(x, q):
                y, b = left(x, q)
                v = getattr(mp, k)(y)
                slope = mp.cos(y) if k == "sin" else -mp.sin(y) if k == "cos" else v
                return v, lambda a, g: b(a * slope, g)

            return unary
        right = visit(t[2])

        def op(x, q):
            u, l = left(x, q)
            v, r = right(x, q)
            if k == "*":
                return u * v, lambda a, g: (l(a * v, g), r(a * u, g))
            sign = 1 if k == "+" else -1
            return u + v * sign, lambda a, g: (l(a, g), r(sign * a, g))

        return op

    return visit(root)


def polish(t, p, groups, rows):
    mapping = [None] * len(p)
    for j, g in enumerate(groups):
        for i in g:
            mapping[i] = (j, 1 if p[i] >= 0 else -1)
    with mp.workdps(40):
        points = [tuple(map(mp.mpf, row)) for row in rows]
        q = [sum(abs(mp.mpf(p[i])) for i in g) / len(g) for g in groups]
        model = linearize(t, mapping)
        for _ in range(3):
            a = []
            b = []
            for row in points:
                pred, back = model(row, q)
                grad = [mp.mpf(0) for _ in q]
                back(mp.mpf(1), grad)
                a.append(grad)
                b.append(row[3] - pred)
            delta, _ = mp.qr_solve(mp.matrix(a), mp.matrix(b))
            q = [v + step for v, step in zip(q, delta, strict=True)]
            check(all(mp.isfinite(v) and 0 < v < 2 for v in q), "polish bound")
    return tuple(map(float, q)), mapping


def neighbors(v):
    lo = math.nextafter(v, -math.inf)
    hi = math.nextafter(v, math.inf)
    return (v, lo, hi, math.nextafter(lo, -math.inf), math.nextafter(hi, math.inf))


def same(a, b):
    return a == b and (a != 0 or math.copysign(1.0, a) == math.copysign(1.0, b))


def scan(root, starts, groups, rows, layouts):
    q, mapping = polish(root, starts, groups, rows)
    center = unpack(q, mapping)
    variants = [evaluator(form) for form in layouts]
    candidates = checks = 0
    hits = []
    for sample in itertools.product(*map(neighbors, q)):
        p = unpack(sample, mapping)
        if max(map(abs, p)) > 2:
            continue
        for layout, fn in enumerate(variants):
            candidates += 1
            for row in rows:
                checks += 1
                check(checks <= 5000000, "prediction bound")
                if not same(fn(row, p), row[3]):
                    break
            else:
                hits.append({"p": p, "order": layout, "expr": render(layouts[layout], p)})
                check(len(hits) <= 256, "ambiguity overflow")
    return {
        "groups": groups,
        "center": center,
        "checks": checks,
        "candidates": candidates,
        "hits": hits,
    }


def pick(hits, original):
    # Equal parameter vectors across product orderings count as one real expression.
    distinct = len({tuple(h["p"]) for h in hits})
    if distinct == 1:
        return hits[0]["expr"], "matched"
    return original, ("ambiguous" if distinct else "miss")


def policies(original, independent, tied):
    all_ind = independent["hits"]
    fixed = [h for h in all_ind if h["order"] == 0]
    center = [h for h in fixed if tuple(h["p"]) == tuple(independent["center"])]
    return {
        k: pick(values, original)
        for k, values in {
            "P": center,
            "I": fixed,
            "A": all_ind,
            "U": all_ind + tied["hits"],
        }.items()
    }


def solve(original, rows):
    check(
        len(rows) == 128 and all(len(r) == 4 and all(map(math.isfinite, r)) for r in rows),
        "training shape",
    )
    t, values = parse(original)
    f = evaluator(t)
    exact = sum(same(f(row, values), row[3]) for row in rows)
    if exact == 128:
        return {"exact": exact, "choices": {k: (original, "keep") for k in "PIAU"}}
    base, p = compact(remove_small(t, values), values)
    layouts = forms(base)
    groups = classes(p, True)
    independent = scan(base, p, classes(p, False), rows, layouts)
    tied = (
        scan(base, p, groups, rows, layouts)
        if len(groups) < len(p)
        else {"hits": [], "checks": 0, "candidates": 0}
    )
    return {
        "exact": exact,
        "layouts": len(layouts),
        "pruned": len(values) - len(p),
        "ind": independent,
        "tied": tied,
        "choices": policies(original, independent, tied),
    }


if __name__ == "__main__":
    data = json.load(sys.stdin)
    check(set(data) == {"expression", "rows"}, "unexpected input")
    print(json.dumps(solve(original=data["expression"], rows=data["rows"]), allow_nan=False))
