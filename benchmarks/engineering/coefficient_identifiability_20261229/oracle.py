"""Oracle-only sensitivity experiments after the closed training log."""

import itertools
import math

from algebra import identity
from dataset import check
from polish import evaluator, parse, render, same


def ordering(t):
    """Deduplicate commutative swaps. Keep add/subtract order and literal positions."""
    if t[0] in ("p", "x"):
        return t
    child = [ordering(c) for c in t[1:]]
    if t[0] == "*":
        child.sort()
    return (t[0], *child)


def group(seq):
    # At every split put the first indexed factor on the left.
    if len(seq) == 1:
        yield seq[0]
        return
    for mask in range((1 << (len(seq) - 1)) - 1):
        a, b = [seq[0]], []
        for j, c in enumerate(seq[1:]):
            (a if mask & (1 << j) else b).append(c)
        for l in group(a):
            for r in group(b):
                yield ("*", l, r)


def factors(t):
    return factors(t[1]) + factors(t[2]) if t[0] == "*" else [t]


def layouts(t):
    if t[0] in ("p", "x"):
        return [t]
    product = t[0] == "*"
    parts = factors(t) if product else t[1:]
    check(len(parts) <= 4, "control factors")
    out = {ordering(t): t}
    for seq in itertools.product(*(layouts(c) for c in parts)):
        for v in group(seq) if product else [(t[0], *seq)]:
            out.setdefault(ordering(v), v)
    check(len(out) <= 135, "control layouts")
    return list(out.values())


def edits(p):
    for shared in (False, True):
        groups = {}
        for i, k in enumerate(p):
            if k != 0:
                groups.setdefault(abs(k) if shared else i, []).append(i)
        for g in groups.values():
            for direction in [-1, 1]:
                q = list(p)
                for i in g:
                    q[i] = (
                        math.copysign(math.nextafter(abs(p[i]), direction * math.inf), p[i])
                        if shared
                        else math.nextafter(p[i], direction * math.inf)
                    )
                yield ("coupled" if shared else "single"), g, direction, q


def controls(case, target, points, witness_for):
    t, p = parse(target)
    fn = evaluator(t)
    ref = [fn(x, p) for x in points]

    def diffs(f):
        ys = [f(x) for x in points]
        return [
            sum(not same(u, v) for u, v in zip(ys, y, strict=True))
            for y in [ref, [x[3] for x in points]]
        ]

    base = diffs(lambda x: fn(x, p))
    items = []
    for mode, group_ids, direction, q in edits(p):
        changes = diffs(lambda x, q=q: fn(x, q))
        expr = render(t, q)
        hit = {"type": mode, "ids": group_ids, "direction": direction, "diff": changes}
        if 0 in changes:
            hit["expr"] = expr
            hit["identity"] = identity(target, expr)
            if not hit["identity"]:
                hit["witness"] = witness_for(case, target, expr)
        items.append(hit)
    orders = []
    for z in layouts(t)[1:]:
        expr = render(z, p)
        check(identity(target, expr), "regrouping changed real function")
        test = evaluator(z)
        orders.append({"expression": expr, "diff": diffs(lambda x, test=test: test(x, p))})
    offset = 2.0**-80
    expr = f"({target}) + {offset!r}"
    check(not identity(expr, target), "offset")
    return {
        "case": case,
        "law_label_diffs": base[1],
        "neighbors": items,
        "orders": orders,
        "offset": {
            "diff": diffs(lambda x: fn(x, p) + offset),
            "witness": witness_for(case, target, expr),
        },
    }


def summarize(data):
    out = {
        "laws": len(data),
        "law_label_diffs": sum(v["law_label_diffs"] for v in data),
        "offset_label_matches": sum(v["offset"]["diff"][1] == 0 for v in data),
    }
    for mode in ("single", "coupled"):
        group = [h for v in data for h in v["neighbors"] if h["type"] == mode]
        out[mode] = {
            "tested": len(group),
            "multi_literal": sum(len(h["ids"]) > 1 for h in group),
            "unchanged": sum(h["diff"][0] == 0 for h in group),
            "label_matches": sum(h["diff"][1] == 0 for h in group),
            "min_changed": min(h["diff"][0] for h in group),
        }
    z = [h for v in data for h in v["orders"]]
    out["orders"] = {
        "tested": len(z),
        "changed": sum(h["diff"][0] > 0 for h in z),
        "all_rows_changed_total": sum(h["diff"][0] for h in z),
        "eligible_laws": sum(bool(v["orders"]) for v in data),
        "laws_changed": sum(any(h["diff"][0] for h in v["orders"]) for v in data),
    }
    return out
